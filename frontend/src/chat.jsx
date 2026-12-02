import React, { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  BookOpen,
  CalendarDays,
  FileText,
  Info,
  MessageSquareText,
  ShieldCheck,
  Volume2,
  Square,
  X,
} from "lucide-react";
import { api } from "./api";
import { Layout } from "./layout";
import { Voice } from "./voice";

const suggestions = [
  [
    FileText,
    "Ventas de combustible",
    "¿Qué modalidades de facturación se usan para las ventas de combustible en el RCV?",
  ],
  [
    BookOpen,
    "Registro de Compras y Ventas",
    "¿Dónde se descarga el formato del Registro de Compras y Ventas?",
  ],
  [
    CalendarDays,
    "Consolidación del RCV",
    "¿Qué constancia se obtiene después de consolidar las compras y ventas del RCV?",
  ],
];
const labels = {
  extractivo: "Evidencia documental",
  generado: "Orientación fundamentada",
  aclaracion: "Solicitud de aclaración",
  sin_evidencia: "Respaldo insuficiente",
  fuera_de_alcance: "Alcance del servicio",
};
function Sources({ sources }) {
  return sources.map((s, i) => (
    <article className="source" key={s.id}>
      <FileText size={17} />
      <strong>
        [{i + 1}] {s.title}
      </strong>
      <small>
        {s.norm} · {s.version} · pág. {s.page}
        {s.article ? " · " + s.article : ""}
      </small>
      <a
        href={s.url.split("#")[0] + "#page=" + s.page}
        target="_blank"
        rel="noreferrer"
      >
        Revisar fuente oficial <ArrowUpRight size={14} />
      </a>
    </article>
  ));
}

export function Chat({ config }) {
  const [turns, setTurns] = useState([]),
    [draft, setDraft] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false);
  const [selected, select] = useState(-1),
    [info, setInfo] = useState(""),
    [epoch, setEpoch] = useState(0),
    [speaking, setSpeaking] = useState(-1);
  const pending = useRef(),
    input = useRef(),
    historyPane = useRef(),
    dialog = useRef();
  const active = turns.length > 0 || busy;
  useEffect(
    () => () => {
      pending.current?.abort();
      window.speechSynthesis?.cancel();
    },
    [],
  );
  useEffect(() => {
    const history = historyPane.current;
    const latest = history?.lastElementChild;
    if (!latest) return;
    const pane = window.getComputedStyle(history).overflowY === "auto" ? history : history.parentElement;
    pane.scrollTop += latest.getBoundingClientRect().top - pane.getBoundingClientRect().top - 12;
  }, [turns, busy]);
  useEffect(() => {
    if (info) dialog.current?.showModal();
  }, [info]);
  function reset() {
    pending.current?.abort();
    pending.current = null;
    window.speechSynthesis?.cancel();
    setSpeaking(-1);
    setBusy(false);
    setTurns([]);
    setDraft("");
    setNotice("");
    select(-1);
    setEpoch((n) => n + 1);
  }
  async function send(e) {
    e?.preventDefault();
    const question = draft.trim();
    if (question.length < 2 || busy) return;
    setBusy(true);
    setNotice("");
    const controller = new AbortController();
    pending.current = controller;
    try {
      const history = turns
        .slice(-4)
        .map(({ question, mode, subject }) => ({ question, mode, subject }));
      const response = await api(
        "query",
        "POST",
        { question, history },
        controller.signal,
      );
      if (pending.current !== controller) return;
      setTurns((prev) => [...prev, { question, ...response }]);
      select(turns.length);
      setDraft("");
    } catch (err) {
      if (!controller.signal.aborted) setNotice(err.message);
    } finally {
      if (pending.current === controller) setBusy(false);
    }
  }
  function speak(turn, index) {
    const synth = window.speechSynthesis;
    if (!synth) {
      setNotice("La síntesis de voz no está disponible en este navegador.");
      return;
    }
    synth.cancel();
    if (speaking === index) {
      setSpeaking(-1);
      return;
    }
    const content =
      turn.mode === "extractivo"
        ? [turn.answer, ...turn.sources.map((s) => s.text)].join(". ")
        : turn.answer;
    const voice = new SpeechSynthesisUtterance(content);
    voice.lang = "es-BO";
    voice.onend = () => setSpeaking(-1);
    voice.onerror = () => setSpeaking(-1);
    setSpeaking(index);
    synth.speak(voice);
  }
  const composer = (
    <form className="composer" onSubmit={send}>
      <textarea
        aria-label="Consulta tributaria"
        ref={input}
        value={busy ? "" : draft}
        maxLength={1600}
        disabled={busy}
        onChange={(e) => setDraft(e.target.value)}
        placeholder={
          active
            ? "Escribe una pregunta de seguimiento…"
            : "Escribe aquí tu consulta tributaria…"
        }
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send();
          }
        }}
      />
      <div className="composebar">
        <Voice
          key={epoch}
          enabled={config.stt}
          disabled={busy}
          onText={setDraft}
          onNotice={setNotice}
        />
        <button
          className="send"
          type="submit"
          aria-label="Enviar consulta"
          aria-disabled={busy || draft.trim().length < 2}
        >
          <ArrowRight size={20} />
        </button>
      </div>
      {notice && (
        <p role="status" className="feedback">
          {notice}
        </p>
      )}
    </form>
  );
  return (
    <Layout
      title={active ? "Conversación tributaria" : "Nueva consulta"}
      section={
        active ? "Conversación temporal" : "Atención informativa · Bolivia"
      }
      onNew={reset}
      onInfo={setInfo}
      actions={
        <>
          <span className="tag">
            <i />
            {active ? "Consulta activa" : "Régimen General"}
          </span>
          <span className="official">
            <ShieldCheck size={16} /> Fuentes oficiales
          </span>
        </>
      }
    >
      {!active ? (
        <section className="welcome">
          <div className="intro">
            <div className="heroicon">
              <MessageSquareText size={23} />
            </div>
            <h2>
              Tus dudas tributarias,
              <br />
              <em>más fáciles de comprender.</em>
            </h2>
            <p>
              Consulta sobre obligaciones, trámites y procedimientos del Régimen
              General.
              <br className="wide" /> Encuentra orientación acompañada de
              referencias documentales.
            </p>
          </div>
          <div className="examples">
            {suggestions.map(([Icon, title, text]) => (
              <button
                key={title}
                onClick={() => {
                  setDraft(text);
                  input.current.focus();
                }}
              >
                <span className="tileicon">
                  <Icon size={20} />
                </span>
                <strong>{title}</strong>
                <small>{text}</small>
              </button>
            ))}
          </div>
          {composer}
          <p className="footnote">
            <Info size={15} /> Servicio académico de orientación informativa.
            Para atención oficial, consulta al SIN.
          </p>
        </section>
      ) : (
        <div className="conversation">
          <div className="conversation-content">
            <section className="thread" ref={historyPane} aria-label="Historial de la conversación">
              {turns.map((t, i) => (
                <div key={i} className="turn">
                  <div className="question">{t.question}</div>
                  <article className="answer">
                    <h3>{labels[t.mode]}</h3>
                    <p>{t.answer}</p>
                    {t.sources.map((s, n) => (
                      <blockquote key={s.id}>
                        <small>
                          [{n + 1}] {s.norm} · pág. {s.page}
                        </small>
                        {s.text}
                      </blockquote>
                    ))}
                    <div className="answeractions">
                      <button onClick={() => speak(t, i)}>
                        {speaking === i ? (
                          <Square size={15} />
                        ) : (
                          <Volume2 size={16} />
                        )}{" "}
                        {speaking === i ? "Detener" : "Escuchar respuesta"}
                      </button>
                      {t.sources.length > 0 && (
                        <button
                          onClick={() => {
                            select(i);
                            document
                              .getElementById("fuentes")
                              ?.scrollIntoView({ block: "nearest" });
                          }}
                        >
                          <BookOpen size={16} /> Ver fuentes ({t.sources.length})
                        </button>
                      )}
                    </div>
                  </article>
                </div>
              ))}
              {busy && <div className="turn">
                <div className="question">{draft.trim()}</div>
                <p className="feedback" role="status">Consultando las fuentes y preparando la respuesta…</p>
              </div>}
            </section>
            <aside className="sources" id="fuentes">
              <h3>Fuentes relacionadas</h3>
              {turns[selected]?.sources.length ? (
                <Sources sources={turns[selected].sources} />
              ) : (
                <p>{busy ? "Buscando respaldo documental…" : "Esta respuesta no incluye referencias documentales."}</p>
              )}
            </aside>
          </div>
          <div className="followup">{composer}</div>
        </div>
      )}
      <dialog ref={dialog} onClose={() => setInfo("")}>
        <button
          className="dialogclose"
          aria-label="Cerrar"
          onClick={() => dialog.current.close()}
        >
          <X size={20} />
        </button>
        <h2>{info}</h2>
        <p>
          {info === "Régimen General"
            ? "Puedes consultar sobre NIT, facturación, RCV, bancarización, IVA, IT e IUE para contribuyentes PRICO, GRACO y RESTO."
            : "Este prototipo recupera documentación oficial revisada por administración. Excluye RTS, STI y RAU. Las consultas son temporales y el sistema no realiza pagos ni presenta declaraciones."}
        </p>
      </dialog>
    </Layout>
  );
}
