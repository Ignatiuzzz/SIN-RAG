let csrf = "";

export async function api(path, method = "GET", data, signal) {
  const headers = { Accept: "application/json" };
  const form = data instanceof FormData;
  if (data && !form) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRFToken"] = csrf;
  const res = await fetch("/api/" + path + "/", {
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
    signal,
    body: data == null ? undefined : form ? data : JSON.stringify(data),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      body.detail ||
      Object.entries(body)
        .map(([k, v]) => k + " · " + v)
        .join(" ");
    const error = new Error(
      msg ||
        (res.status === 403
          ? "La sesión ha caducado. Vuelve a iniciar sesión."
          : "No se pudo completar la solicitud."),
    );
    error.status = res.status;
    throw error;
  }
  if (body.csrf) csrf = body.csrf;
  return body;
}
