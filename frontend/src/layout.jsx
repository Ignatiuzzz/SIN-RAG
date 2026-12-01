import React from "react";
import {
  MessageSquareText,
  Plus,
  BookOpen,
  CircleHelp,
  ShieldCheck,
  LockKeyhole,
  FileText,
  Activity,
  LogOut,
  History,
  Menu,
  X,
} from "lucide-react";

export function Brand() {
  return (
    <div className="brand">
      <b>OT</b>
      <div>
        <strong>
          Orientación
          <br />
          Tributaria
        </strong>
        <small>Plataforma web</small>
      </div>
    </div>
  );
}

export function Layout({
  admin = false,
  title,
  section,
  active,
  actions,
  children,
  onNew,
  onInfo,
  onExit,
}) {
  const [open, setOpen] = React.useState(false);
  const item = (Icon, name, fn, selected = false) => (
    <button
      className={"navitem " + (selected ? "selected" : "")}
      onClick={() => {
        fn();
        setOpen(false);
      }}
    >
      <Icon size={18} />
      {name}
    </button>
  );
  return (
    <div className="shell">
      {open && (
        <button
          className="shade"
          aria-label="Cerrar menú"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={"sidebar " + (open ? "opened" : "")}>
        <Brand />
        <button
          className="closemenu"
          aria-label="Cerrar menú"
          onClick={() => setOpen(false)}
        >
          <X />
        </button>
        <nav>
          {admin ? (
            <>
              <p>Administración</p>
              {item(
                FileText,
                "Documentación",
                () => (location.hash = "/documentos"),
                active === "docs",
              )}
              {item(
                Activity,
                "Supervisión del corpus",
                () => (location.hash = "/supervision"),
                active === "super",
              )}
              {item(
                History,
                "Auditoría",
                () => (location.hash = "/auditoria"),
                active === "audit",
              )}
            </>
          ) : (
            <>
              <p>Consultas</p>
              {item(
                MessageSquareText,
                "Orientación tributaria",
                () => window.scrollTo({ top: 0, behavior: "smooth" }),
                true,
              )}
              {item(Plus, "Nueva conversación", onNew)}
              <p>Información</p>
              {item(BookOpen, "Régimen General", () =>
                onInfo("Régimen General"),
              )}
              {item(CircleHelp, "Alcance del sistema", () =>
                onInfo("Alcance del sistema"),
              )}
            </>
          )}
        </nav>
        <div className="sidefoot">
          <div className="privacy">
            <LockKeyhole size={17} />
            <span>
              {admin
                ? "Área de uso restringido. Las operaciones se registran para auditoría."
                : "Tu conversación es temporal. Se descarta al cerrar o recargar la página."}
            </span>
          </div>
          {admin
            ? item(LogOut, "Cerrar sesión", onExit)
            : item(
                ShieldCheck,
                "Acceso administrativo",
                () => (location.hash = "/acceso"),
              )}
        </div>
      </aside>
      <main>
        <header className="top">
          <button
            className="menubtn"
            aria-label="Abrir menú"
            onClick={() => setOpen(true)}
          >
            <Menu />
          </button>
          <div>
            <div className="kicker">{section}</div>
            <h1>{title}</h1>
          </div>
          <div className="topactions">{actions}</div>
        </header>
        {children}
      </main>
    </div>
  );
}
