import React, { useEffect, useRef, useState } from "react";
import { Mic, Square } from "lucide-react";
import { api } from "./api";

export function Voice({ enabled, onText, onNotice, disabled }) {
  const [state, setState] = useState("idle");
  const live = useRef(true),
    recorder = useRef(null),
    timer = useRef(null),
    req = useRef(null);
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
      clearTimeout(timer.current);
      req.current?.abort();
      if (recorder.current?.state === "recording") recorder.current.stop();
      recorder.current?.stream.getTracks().forEach((t) => t.stop());
    };
  }, []);
  async function toggle() {
    if (state === "recording") {
      recorder.current.stop();
      return;
    }
    if (!enabled) {
      onNotice(
        "La transcripción requiere un proveedor de voz configurado. Puedes escribir tu consulta.",
      );
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      onNotice(
        "Este navegador requiere acceso seguro y soporte de MediaRecorder.",
      );
      return;
    }
    let stream;
    try {
      setState("requesting");
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!live.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const rec = new MediaRecorder(stream),
        parts = [];
      recorder.current = rec;
      rec.ondataavailable = (e) => {
        if (e.data.size) parts.push(e.data);
      };
      rec.onstop = async () => {
        clearTimeout(timer.current);
        stream.getTracks().forEach((t) => t.stop());
        if (!live.current) return;
        setState("sending");
        try {
          const data = new FormData();
          data.append(
            "audio",
            new Blob(parts, { type: rec.mimeType }),
            "consulta",
          );
          req.current = new AbortController();
          const result = await api(
            "transcribe",
            "POST",
            data,
            req.current.signal,
          );
          if (live.current) {
            onText(result.text);
            onNotice("Revisa y corrige la transcripción antes de enviarla.");
          }
        } catch (e) {
          if (live.current) onNotice(e.message);
        } finally {
          if (live.current) setState("idle");
        }
      };
      rec.start();
      setState("recording");
      onNotice("Grabando. Detén la grabación para revisar el texto.");
      timer.current = setTimeout(() => {
        if (rec.state === "recording") rec.stop();
      }, 60000);
    } catch (e) {
      stream?.getTracks().forEach((t) => t.stop());
      if (live.current) {
        setState("idle");
        onNotice(
          e.name === "NotAllowedError"
            ? "El navegador no concedió acceso al micrófono."
            : "No se pudo iniciar la grabación.",
        );
      }
    }
  }
  return (
    <button
      type="button"
      className="textbtn"
      disabled={disabled || state === "requesting" || state === "sending"}
      onClick={toggle}
    >
      {state === "recording" ? <Square size={16} /> : <Mic size={17} />}
      {
        {
          idle: "Consultar con voz",
          recording: "Detener grabación",
          requesting: "Esperando permiso…",
          sending: "Transcribiendo…",
        }[state]
      }
    </button>
  );
}
