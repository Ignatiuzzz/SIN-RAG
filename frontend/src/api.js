let csrf = "";

export async function api(path, method = "GET", data, signal) {
  try {
    return await request(path, method, data, signal);
  } catch (error) {
    if (method === "GET" || !error.staleCsrf || signal?.aborted) throw error;
    // Django rejected this write before executing the view. Refresh and retry it once.
    await request("session", "GET", undefined, signal);
    return request(path, method, data, signal);
  }
}

async function request(path, method, data, signal) {
  const headers = { Accept: "application/json" };
  const form = data instanceof FormData;
  if (data && !form) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    // Login rotates this cookie in all tabs, including tabs with an older masked token.
    headers["X-CSRFToken"] = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)?.[1] || csrf;
  }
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
    const csrfRejected = res.status === 403 && /^CSRF Failed:/i.test(body.detail || "");
    const error = new Error(csrfRejected
      ? "No se pudo validar la solicitud con la sesión actual. Recarga la página y vuelve a intentarlo."
      : msg ||
        (res.status === 403
          ? "La sesión ha caducado. Vuelve a iniciar sesión."
          : "No se pudo completar la solicitud."),
    );
    error.status = res.status;
    error.csrfRejected = csrfRejected;
    error.staleCsrf = csrfRejected && /^CSRF Failed: CSRF (?:token|cookie)\b/i.test(body.detail);
    throw error;
  }
  if (body.csrf) csrf = body.csrf;
  return body;
}
