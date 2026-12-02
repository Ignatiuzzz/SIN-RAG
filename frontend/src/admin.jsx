import React, { useEffect, useState } from "react";
import {
  Activity,
  BookOpen,
  ChevronLeft,
  Eye,
  FileCheck2,
  LockKeyhole,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { Layout, Brand } from "./layout";
import { api } from "./api";

export function Login({ onSuccess }) {
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [show, setShow] = useState(false);
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    const form = Object.fromEntries(new FormData(e.target));
    try {
      await api("session");
      const session = await api("login", "POST", form);
      onSuccess(session);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="login">
      <aside>
        <Brand />
        <div>
          <h2>
            Una base documental
            <br />
            <em>confiable y vigente.</em>
          </h2>
          <p>
            Gestiona las fuentes oficiales que respaldan las respuestas y
            supervisa su indexación.
          </p>
          <ul>
            <li>
              <FileCheck2 /> Control de versiones y vigencia
            </li>
            <li>
              <Activity /> Seguimiento del procesamiento
            </li>
            <li>
              <ShieldCheck /> Trazabilidad de operaciones
            </li>
          </ul>
        </div>
        <small>Prototipo académico · Administración documental</small>
      </aside>
      <section>
        <a className="back" href="#/">
          <ChevronLeft size={15} /> Volver a las consultas
        </a>
        <form onSubmit={submit} className="panel loginform">
          <span className="tileicon">
            <LockKeyhole />
          </span>
          <h2>Acceso administrativo</h2>
          <p>Inicia sesión para gestionar el corpus documental.</p>
          <label>
            Correo electrónico
            <input
              name="email"
              autoComplete="username"
              type="email"
              required
              placeholder="administrador@ejemplo.com"
            />
          </label>
          <label>
            Contraseña
            <div className="password">
              <input
                name="password"
                autoComplete="current-password"
                type={show ? "text" : "password"}
                required
              />
              <button
                type="button"
                aria-label="Mostrar u ocultar contraseña"
                onClick={() => setShow(!show)}
              >
                <Eye size={17} />
              </button>
            </div>
          </label>
          {error && (
            <p role="alert" className="feedback">
              {error}
            </p>
          )}
          <button className="primary" disabled={busy}>
            {busy ? "Ingresando…" : "Ingresar al panel"}
          </button>
          <a href="#/">Acceder a la consulta pública</a>
        </form>
      </section>
    </div>
  );
}

const date = (v) => new Date(v).toLocaleString("es-BO");
const Status = ({ value }) => (
  <span
    className={
      "status " +
      (value === "completado" || value === "vigente"
        ? "good"
        : value === "fallido"
          ? "bad"
          : "")
    }
  >
    {value}
  </span>
);

function Editor({ mode, doc, version, onSave, working, onClose }) {
  if (!mode) return null;
  const isNew = mode === "nuevo",
    isDoc = mode === "metadatos",
    isFile = isNew || mode === "archivo";
  const names = {
    nuevo: "Nuevo documento",
    metadatos: "Editar documento",
    archivo: "Agregar versión",
    version: "Editar versión",
  };
  function submit(e) {
    e.preventDefault();
    const fields = new FormData(e.target);
    const url = isNew
      ? "documents"
      : isDoc
        ? "documents/" + doc.id
        : mode === "archivo"
          ? "documents/" + doc.id + "/versions"
          : "versions/" + version.id;
    onSave(
      url,
      isFile ? "POST" : "PATCH",
      isFile ? fields : Object.fromEntries(fields),
      "Cambios guardados.",
      true,
    );
  }
  return (
    <form className="panel editor" onSubmit={submit}>
      <div className="row">
        <h3>{names[mode]}</h3>
        <button type="button" onClick={onClose}>
          Cerrar
        </button>
      </div>
      {!isNew && <p>{doc.title}</p>}
      {(isNew || isDoc) && (
        <>
          <label>
            Título
            <input
              name="title"
              required
              maxLength={200}
              defaultValue={doc?.title}
            />
          </label>
          <label>
            Identificador o norma
            <input
              name="identifier"
              required
              maxLength={100}
              defaultValue={doc?.identifier}
            />
          </label>
          <label>
            Tipo
            <select name="kind" defaultValue={doc?.kind || "Guía"}>
              {["Ley", "RND", "Decreto", "Guía", "Otro"].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
        </>
      )}
      {!isDoc && (
        <>
          <label>
            Fecha de edición, si consta
            <input
              name="edition_date"
              placeholder="AAAA, AAAA-MM o AAAA-MM-DD"
              defaultValue={mode === "version" ? version.edition_date : ""}
            />
          </label>
          <label>
            Etiqueta de versión
            <input
              name="label"
              maxLength={80}
              placeholder="Edición o fecha del documento"
              defaultValue={mode === "version" ? version.label : ""}
              required
            />
          </label>
          <label>
            URL de la fuente oficial
            <input
              name="official_url"
              type="url"
              placeholder="https://"
              defaultValue={mode === "version" ? version.official_url : ""}
              required
            />
          </label>
        </>
      )}
      {isFile && (
        <>
          <label>
            Archivo PDF
            <input
              name="file"
              type="file"
              accept="application/pdf,.pdf"
              required
            />
          </label>
          <small>
            Hasta 24 MiB. La nueva versión quedará pendiente de confirmación de
            vigencia.
          </small>
        </>
      )}
      <button className="primary" disabled={working}>
        Guardar {isNew || isDoc ? "documento" : "versión"}
      </button>
    </form>
  );
}

export function Admin({ route, onExit, onExpired }) {
  const [docs, setDocs] = useState([]),
    [report, setReport] = useState({ events: [], jobs: [] }),
    [info, setInfo] = useState(""),
    [working, setWorking] = useState(false),
    [loaded, setLoaded] = useState(false);
  const [selected, select] = useState(null),
    [mode, setMode] = useState(""),
    [filter, setFilter] = useState(""),
    [condition, setCondition] = useState("todas");
  const [kind, setKind] = useState(""),
    [indexStatus, setIndexStatus] = useState("");
  const [eventDay, setEventDay] = useState(""),
    [eventAction, setEventAction] = useState(""),
    [eventDocument, setEventDocument] = useState("");
  const auditRows = report.events.filter(
    (e) =>
      (!eventDay ||
        new Date(e.created).toLocaleDateString("sv-SE", {
          timeZone: "America/La_Paz",
        }) === eventDay) &&
      (!eventAction || e.action === eventAction) &&
      (!eventDocument ||
        e.detail.toLowerCase().includes(eventDocument.toLowerCase())),
  );
  const section =
    route === "#/supervision"
      ? "super"
      : route === "#/auditoria"
        ? "audit"
        : "docs";
  const versions = docs.flatMap((doc) =>
    doc.versions.map((version) => ({ doc, version })),
  );
  const selection = versions.find((x) => x.version.id === selected),
    doc = selection?.doc,
    version = selection?.version;
  async function refresh() {
    try {
      const [documents, data] = await Promise.all([
        api("documents"),
        api("supervision"),
      ]);
      setDocs(documents);
      setReport(data);
      setLoaded(true);
    } catch (e) {
      if (e.status === 403 && !e.csrfRejected) onExpired();
      else setInfo(e.message);
    }
  }
  useEffect(() => {
    refresh();
  }, [route]);
  useEffect(() => {
    if (
      !versions.some(({ version: v }) =>
        ["pendiente", "procesando"].includes(v.status),
      )
    )
      return;
    const t = setInterval(refresh, 4000);
    return () => clearInterval(t);
  }, [docs]);
  async function save(path, method, data, success, close = false) {
    setWorking(true);
    try {
      await api(path, method, data);
      setInfo(success);
      if (close) setMode("");
      await refresh();
    } catch (e) {
      setInfo(e.message);
      if (e.status === 403 && !e.csrfRejected) onExpired();
      else await refresh();
    } finally {
      setWorking(false);
    }
  }
  function process(v) {
    save(
      "versions/" + v.id + "/process",
      "POST",
      {},
      "Solicitud registrada. El estado se actualizará durante el procesamiento.",
    );
  }
  const rows = versions.filter(
    ({ doc: d, version: v }) =>
      (d.title + " " + d.identifier + " " + v.label)
        .toLocaleLowerCase()
        .includes(filter.toLocaleLowerCase()) &&
      (!kind || d.kind === kind) &&
      (!indexStatus || v.status === indexStatus) &&
      (condition === "todas" || (condition === "vigentes") === v.current),
  );
  const editor = (type, id = null) => {
    select(id);
    setMode(type);
    setInfo("");
  };
  return (
    <Layout
      admin
      title={
        section === "docs" ? "Corpus documental" : "Supervisión y trazabilidad"
      }
      section="Panel administrativo"
      active={section}
      onExit={() => onExit().catch((e) => setInfo(e.message))}
      actions={
        <a href="#/" className="textbtn">
          <BookOpen size={16} /> Consultas públicas
        </a>
      }
    >
      <section className="adminbody">
        <div className="row introhead">
          <div>
            <h2>
              {section === "docs"
                ? "Gestión documental"
                : section === "super"
                  ? "Estado del corpus documental"
                  : "Auditoría administrativa"}
            </h2>
            <p>
              {section === "docs"
                ? "Registra fuentes oficiales, revisa sus versiones y confirma su vigencia."
                : section === "super"
                  ? "Supervisa las tareas de indexación y sus resultados."
                  : "Consulta las acciones y los intentos registrados en el corpus."}
            </p>
          </div>
          <button
            className={section === "docs" ? "primary" : "secondary"}
            onClick={() => (section === "docs" ? editor("nuevo") : refresh())}
          >
            {section === "docs" ? <Plus size={16} /> : <RefreshCw size={16} />}{" "}
            {section === "docs" ? "Nuevo documento" : "Actualizar"}
          </button>
        </div>
        {info && (
          <p role="status" className="feedback">
            {info}
          </p>
        )}
        {section === "docs" ? (
          <div className="docgrid">
            <div className="panel">
              <div className="row">
                <h3>
                  Documentos del corpus <small>{docs.length}</small>
                </h3>
              </div>
              <div className="filters">
                <label className="search">
                  <Search size={16} />
                  <input
                    aria-label="Buscar documentos"
                    placeholder="Buscar por título o identificador"
                    value={filter}
                    onChange={(e) => setFilter(e.target.value)}
                  />
                </label>
                <select
                  aria-label="Filtrar por vigencia"
                  value={condition}
                  onChange={(e) => setCondition(e.target.value)}
                >
                  <option value="todas">Todas las versiones</option>
                  <option value="vigentes">Vigentes</option>
                  <option value="otras">No vigentes</option>
                </select>
                <select
                  aria-label="Tipo documental"
                  value={kind}
                  onChange={(e) => setKind(e.target.value)}
                >
                  <option value="">Todos los tipos</option>
                  {["Ley", "RND", "Decreto", "Guía", "Otro"].map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
                <select
                  aria-label="Estado del índice"
                  value={indexStatus}
                  onChange={(e) => setIndexStatus(e.target.value)}
                >
                  <option value="">Todos los estados</option>
                  {[
                    "sin procesar",
                    "pendiente",
                    "procesando",
                    "completado",
                    "fallido",
                  ].map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
              </div>
              <div className="scrolltable">
                <table>
                  <thead>
                    <tr>
                      <th>Documento</th>
                      <th>Versión</th>
                      <th>Vigencia</th>
                      <th>Indexación</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map(({ doc: d, version: v }) => (
                      <tr key={v.id}>
                        <td>
                          <strong>{d.title}</strong>
                          <small>
                            {d.identifier} · {d.kind}
                          </small>
                        </td>
                        <td>
                          {v.label}
                          <small>{v.edition_date}</small>
                        </td>
                        <td>
                          <Status
                            value={v.current ? "vigente" : "no vigente"}
                          />
                        </td>
                        <td>
                          <Status
                            value={
                              v.model_changed ? "requiere reindexar" : v.status
                            }
                          />
                        </td>
                        <td>
                          <button onClick={() => editor("detalle", v.id)}>
                            Ver
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {!rows.length && (
                <p className="empty">
                  {!loaded
                    ? "Cargando documentos…"
                    : docs.length
                      ? "Sin coincidencias."
                      : "El corpus está vacío. Carga el primer PDF oficial para comenzar."}
                </p>
              )}
            </div>
            {mode === "detalle" && version ? (
              <aside className="panel editor">
                <h3>{doc.title}</h3>
                <p>
                  {doc.identifier} · {version.label}
                </p>
                <a href={version.official_url} target="_blank" rel="noreferrer">
                  Abrir fuente oficial
                </a>
                <Status value={version.current ? "vigente" : "no vigente"} />
                <p>{version.error}</p>
                <button
                  className="secondary"
                  onClick={() => editor("metadatos", version.id)}
                >
                  Editar metadatos
                </button>
                <button
                  className="secondary"
                  onClick={() => editor("version", version.id)}
                >
                  Editar versión
                </button>
                <button
                  className="secondary"
                  onClick={() => editor("archivo", version.id)}
                >
                  Agregar versión
                </button>
                <button
                  className="secondary"
                  disabled={working}
                  onClick={() => {
                    if (
                      window.confirm(
                        version.current
                          ? "¿Retirar esta versión de las consultas?"
                          : "¿Confirmas la vigencia de esta edición? Reemplazará a la vigente del mismo documento y se enviará a indexación.",
                      )
                    )
                      save(
                        "versions/" + version.id,
                        "PATCH",
                        { current: !version.current },
                        "Vigencia actualizada.",
                      );
                  }}
                >
                  {version.current ? "Retirar vigencia" : "Confirmar vigencia"}
                </button>
                <button
                  className="primary"
                  disabled={
                    working ||
                    !version.current ||
                    (version.status === "completado" && !version.model_changed)
                  }
                  onClick={() => process(version)}
                >
                  {version.status === "fallido"
                    ? "Reintentar procesamiento"
                    : "Procesar versión"}
                </button>
              </aside>
            ) : mode ? (
              <Editor
                key={mode + "-" + selected}
                mode={mode}
                doc={doc}
                version={version}
                working={working}
                onSave={save}
                onClose={() => setMode("")}
              />
            ) : (
              <aside className="panel hint">
                <span className="tileicon">
                  <FileCheck2 />
                </span>
                <h3>Control documental</h3>
                <p>
                  Selecciona una versión para revisar sus metadatos, confirmar
                  su vigencia o iniciar la indexación.
                </p>
              </aside>
            )}
          </div>
        ) : (
          <>
            {section === "super" && (
              <>
                <div className="stats">
                  {[
                    [
                      "Versiones vigentes",
                      versions.filter((x) => x.version.current).length,
                    ],
                    [
                      "Vigentes indexadas",
                      versions.filter(
                        (x) =>
                          x.version.current &&
                          x.version.status === "completado" &&
                          !x.version.model_changed,
                      ).length,
                    ],
                    [
                      "En proceso",
                      versions.filter((x) =>
                        ["pendiente", "procesando"].includes(x.version.status),
                      ).length,
                    ],
                    [
                      "Último intento fallido",
                      versions.filter((x) => x.version.status === "fallido")
                        .length,
                    ],
                  ].map(([label, n]) => (
                    <div className="panel" key={label}>
                      <small>{label}</small>
                      <b>{n}</b>
                    </div>
                  ))}
                </div>
                <div className="panel">
                  <h3>Procesamiento e indexación</h3>
                  <div className="scrolltable">
                    <table>
                      <thead>
                        <tr>
                          <th>Documento</th>
                          <th>Estado</th>
                          <th>Última actualización</th>
                          <th>Resultado</th>
                        </tr>
                      </thead>
                      <tbody>
                        {report.jobs.map((j) => (
                          <tr key={j.id}>
                            <td>
                              {j.title}
                              <small>
                                {j.version} · intento {j.id}
                              </small>
                            </td>
                            <td>
                              <Status value={j.status} />
                            </td>
                            <td>{date(j.updated)}</td>
                            <td>
                              {j.error}
                              {j.status === "fallido" &&
                                versions.some(
                                  (x) =>
                                    x.version.id === j.version_id &&
                                    x.version.status === "fallido" &&
                                    x.version.current,
                                ) && (
                                  <button
                                    disabled={working}
                                    onClick={() =>
                                      process({ id: j.version_id })
                                    }
                                  >
                                    Reintentar
                                  </button>
                                )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {!report.jobs.length && (
                    <p className="empty">Todavía no se registraron intentos.</p>
                  )}
                </div>
              </>
            )}
            <div className="panel events">
              <h3>
                {section === "super"
                  ? "Actividad administrativa reciente"
                  : "Operaciones registradas"}
              </h3>
              {section === "audit" && (
                <div className="filters">
                  <label>
                    Fecha (Bolivia)
                    <input
                      type="date"
                      value={eventDay}
                      onChange={(e) => setEventDay(e.target.value)}
                    />
                  </label>
                  <label>
                    Operación
                    <select
                      value={eventAction}
                      onChange={(e) => setEventAction(e.target.value)}
                    >
                      <option value="">Todas</option>
                      {[...new Set(report.events.map((e) => e.action))].map(
                        (a) => (
                          <option key={a}>{a}</option>
                        ),
                      )}
                    </select>
                  </label>
                  <label>
                    Documento o detalle
                    <input
                      value={eventDocument}
                      onChange={(e) => setEventDocument(e.target.value)}
                      placeholder="Buscar en operaciones"
                    />
                  </label>
                </div>
              )}
              <div className="scrolltable">
                <table>
                  <thead>
                    <tr>
                      <th>Momento</th>
                      <th>Responsable</th>
                      <th>Acción</th>
                      <th>Detalle</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(section === "super"
                      ? report.events.slice(0, 6)
                      : auditRows
                    ).map((e, i) => (
                      <tr key={i}>
                        <td>{date(e.created)}</td>
                        <td>{e.actor}</td>
                        <td>{e.action}</td>
                        <td>{e.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {section === "super" && <a href="#/auditoria">Ver auditoría</a>}
            </div>
          </>
        )}
      </section>
    </Layout>
  );
}
