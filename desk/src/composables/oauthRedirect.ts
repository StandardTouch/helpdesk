const OAUTH_PREFIX = "/api/method/frappe.integrations.oauth2.";

// ?redirect-to= is honoured only for this site's Frappe OAuth endpoints (the Raven mobile
// app's authorize URL). Frappe sends it as an absolute URL, so compare origin and path.
export function getOauthRedirect(): string {
  const r = new URLSearchParams(window.location.search).get("redirect-to") || "";
  try {
    const u = new URL(r, window.location.origin);
    return u.origin === window.location.origin && u.pathname.startsWith(OAUTH_PREFIX)
      ? u.href
      : "";
  } catch {
    return "";
  }
}
