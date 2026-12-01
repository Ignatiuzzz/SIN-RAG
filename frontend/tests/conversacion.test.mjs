import assert from "node:assert/strict";
import fs from "node:fs/promises";
import test from "node:test";
import { JSDOM } from "jsdom";
import { createServer } from "vite";

// The only normative response used here was produced by pytest with the actual PDF.
test("Representa las citas recuperadas, reproduce, conserva el seguimiento y reinicia el contexto", async () => {
  const response = JSON.parse(
    await fs.readFile(
      new URL(
        "../../backend/.pytest_cache/official-query.json",
        import.meta.url,
      ),
      "utf8",
    ),
  );
  const [spec] = JSON.parse(
    await fs.readFile(
      new URL("../../corpus/demo.json", import.meta.url),
      "utf8",
    ),
  );
  const dom = new JSDOM('<div id="root"></div>', {
    url: "https://prueba.invalid",
  });
  for (const key of [
    "window",
    "document",
    "navigator",
    "location",
    "HTMLElement",
    "Event",
  ]) {
    Object.defineProperty(globalThis, key, {
      configurable: true,
      value: key === "window" ? dom.window : dom.window[key],
    });
  }
  dom.window.HTMLElement.prototype.scrollIntoView = () => {};
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  const submissions = [],
    played = [];
  globalThis.SpeechSynthesisUtterance = class {
    constructor(text) {
      this.text = text;
    }
  };
  dom.window.speechSynthesis = {
    cancel() {
      played.push("cancel");
    },
    speak(utterance) {
      played.push(utterance.text);
    },
  };
  globalThis.fetch = async (path, options) => {
    assert.equal(path, "/api/query/");
    submissions.push(JSON.parse(options.body));
    return { ok: true, json: async () => response };
  };
  const vite = await createServer({
    server: { middlewareMode: true, hmr: false },
    appType: "custom",
  });
  const { Chat } = await vite.ssrLoadModule("/src/chat.jsx");
  const { act, createElement } = await import("react");
  const { createRoot } = await import("react-dom/client");
  const root = createRoot(document.getElementById("root"));
  const click = async (el) => {
    assert.ok(el);
    await act(async () => el.click());
  };
  const named = (name) =>
    [...document.querySelectorAll("button")].find(
      (b) => b.textContent.trim() === name,
    );
  const submit = () =>
    click(document.querySelector('button[aria-label="Enviar consulta"]'));
  const typeText = async (text) =>
    act(async () => {
      const textarea = document.querySelector("textarea");
      Object.getOwnPropertyDescriptor(
        dom.window.HTMLTextAreaElement.prototype,
        "value",
      ).set.call(textarea, text);
      textarea.dispatchEvent(new Event("input", { bubbles: true }));
    });
  try {
    await act(async () =>
      root.render(createElement(Chat, { config: { stt: false } })),
    );
    await click(named("Consultar con voz"));
    assert.match(document.body.textContent, /requiere un proveedor/);
    await typeText(spec.question);
    await submit();
    assert.equal(submissions[0].history.length, 0);
    assert.match(document.body.textContent, /Evidencia documental/);
    const source = response.sources[0];
    assert.equal(
      document.querySelector(".source a").href,
      source.url + "#page=" + source.page,
    );
    assert.ok(
      document.querySelector("blockquote").textContent.includes(source.text),
    );
    await click(named("Escuchar respuesta"));
    assert.ok(played.at(-1).includes(source.text));
    await click(named("Detener"));
    assert.equal(played.at(-1), "cancel");
    await typeText("¿Cuándo debo presentarlo?");
    await submit();
    assert.equal(submissions.length, 2);
    assert.equal(submissions[1].history[0].question, submissions[0].question);
    await click(named("Nueva conversación"));
    assert.equal(document.querySelectorAll(".source").length, 0);
    await click(document.querySelectorAll(".examples button")[0]);
    await submit();
    assert.deepEqual(submissions[2].history, []);
    assert.equal(
      dom.window.localStorage.length + dom.window.sessionStorage.length,
      0,
    );
    await click(named("Nueva conversación"));
    let released = false;
    const mediaStream = {
      getTracks: () => [
        {
          stop() {
            released = true;
          },
        },
      ],
    };
    dom.window.navigator.mediaDevices = {
      getUserMedia: async () => mediaStream,
    };
    globalThis.MediaRecorder = dom.window.MediaRecorder = class {
      constructor(stream) {
        this.stream = stream;
        this.mimeType = "audio/webm";
        this.state = "inactive";
      }
      start() {
        this.state = "recording";
      }
      stop() {
        this.state = "inactive";
        this.ondataavailable({ data: new Blob(["prueba"]) });
        this.onstop();
      }
    };
    globalThis.fetch = async (path) => {
      assert.equal(path, "/api/transcribe/");
      return {
        ok: true,
        json: async () => ({ text: "Transcripción de prueba para revisar" }),
      };
    };
    await act(async () =>
      root.render(createElement(Chat, { config: { stt: true } })),
    );
    await click(named("Consultar con voz"));
    await click(named("Detener grabación"));
    assert.ok(released);
    assert.equal(
      document.querySelector("textarea").value,
      "Transcripción de prueba para revisar",
    );
    await typeText("Versión corregida");
    assert.equal(submissions.length, 3);
  } finally {
    await act(async () => root.unmount());
    await vite.close();
    dom.window.close();
  }
});
