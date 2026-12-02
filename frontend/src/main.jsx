import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { Chat } from "./chat";
import { Admin, Login } from "./admin";
import "./style.css";

function App() {
  const [route, setRoute] = useState(location.hash),
    [config, setConfig] = useState({}),
    [ready, setReady] = useState(false),
    [error, setError] = useState("");
  async function refresh() {
    try {
      setConfig(await api("session"));
      setError("");
      setReady(true);
    } catch (e) {
      setError("No se pudo conectar con el servidor.");
      setReady(true);
    }
  }
  useEffect(() => {
    refresh();
    const change = () => setRoute(location.hash);
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const privateRoute = [
    "#/acceso",
    "#/documentos",
    "#/supervision",
    "#/auditoria",
  ].includes(route);
  return (
    <>
      {error && (
        <div className="connection" role="alert">
          {error} <button onClick={refresh}>Reintentar</button>
        </div>
      )}
      {privateRoute ? (
        !ready ? (
          <p className="loading">Comprobando la sesión…</p>
        ) : config.admin ? (
          <Admin
            route={route}
            onExit={async () => {
              await api("logout", "POST");
              await refresh();
              location.hash = "/acceso";
            }}
            onExpired={() => {
              setConfig((o) => ({ ...o, admin: false }));
              location.hash = "/acceso";
            }}
          />
        ) : (
          <Login
            onSuccess={(session) => {
              setConfig((previous) => ({ ...previous, ...session }));
              setError("");
              location.hash = "/documentos";
            }}
          />
        )
      ) : (
        <Chat config={config} />
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
