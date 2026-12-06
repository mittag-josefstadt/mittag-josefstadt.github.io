// Liefert die Seite nur mit Passwort aus (Cloudflare-Worker).
// Ohne gültiges Anmelde-Cookie gibt es keine einzige Datei – nur die Anmeldeseite und robots.txt.
// Secrets des Workers (nicht im Repository): PASSWORD (das Passwort), COOKIE_KEY (zufälliger Schlüssel).
// Bindung LOGIN_LIMIT: Bremse gegen Ausprobieren (Versuche je IP-Adresse und Minute).
import INDEX from "./index.html";
import IMPRESSUM from "./impressum.html";
import MENUS from "./menus.json.txt";
import STREETS from "./streets.json.txt";
import LEAVES from "./blaetter.webp";

const FILES = {
  "/": [INDEX, "text/html; charset=utf-8"],
  "/index.html": [INDEX, "text/html; charset=utf-8"],
  "/impressum.html": [IMPRESSUM, "text/html; charset=utf-8"],
  "/menus.json": [MENUS, "application/json; charset=utf-8"],
  "/streets.json": [STREETS, "application/json; charset=utf-8"],
  "/blaetter.webp": [LEAVES, "image/webp"],
};
const COOKIE = "mj_login";
const DAYS = 90;
const BASE_HEADERS = {
  "X-Robots-Tag": "noindex, nofollow",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Cache-Control": "private, no-store",
};

const encoder = new TextEncoder();

function respond(body, status = 200, headers = {}) {
  return new Response(body, { status, headers: { ...BASE_HEADERS, ...headers } });
}

async function hmac(key, text) {
  const imported = await crypto.subtle.importKey("raw", encoder.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return new Uint8Array(await crypto.subtle.sign("HMAC", imported, encoder.encode(text)));
}

function equal(a, b) {
  return a.byteLength === b.byteLength && crypto.subtle.timingSafeEqual(a, b);
}

const hex = (bytes) => [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");

// Signaturschlüssel hängt auch vom Passwort ab: neues Passwort = alle bisherigen Anmeldungen ungültig.
const signingKey = (env) => env.COOKIE_KEY + "\u0000" + env.PASSWORD;

async function makeCookie(env) {
  const expires = Math.floor(Date.now() / 1000) + DAYS * 86400;
  const signature = hex(await hmac(signingKey(env), `v1.${expires}`));
  return `${COOKIE}=v1.${expires}.${signature}; Max-Age=${DAYS * 86400}; Path=/; HttpOnly; Secure; SameSite=Lax`;
}

async function loggedIn(request, env) {
  const cookies = request.headers.get("Cookie") || "";
  const match = cookies.match(new RegExp(`(?:^|;\\s*)${COOKIE}=v1\\.(\\d{1,12})\\.([0-9a-f]{64})(?:;|$)`));
  if (!match || Number(match[1]) < Date.now() / 1000) return false;
  const expected = await hmac(signingKey(env), `v1.${match[1]}`);
  const given = new Uint8Array(match[2].match(/../g).map((pair) => parseInt(pair, 16)));
  return equal(expected, given);
}

async function passwordCorrect(given, env) {
  // Zeitkonstanter Vergleich: beide Werte erst auf gleiche Länge bringen (HMAC), dann vergleichen.
  const key = env.COOKIE_KEY;
  const a = await hmac(key, String(given || "").normalize("NFC"));
  const b = await hmac(key, String(env.PASSWORD).normalize("NFC"));
  return equal(a, b);
}

function loginPage(message = "", status = 401) {
  const note = message ? `<p class="note" role="alert">${message}</p>` : "";
  const html = `<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="theme-color" content="#f7f8f3">
<title>Anmelden – Mittagsmenüs</title>
<style>
  :root { color-scheme: light }
  html, body { margin: 0; background: #f7f8f3; color: #444; font: 16px/1.5 Arial, Helvetica, sans-serif }
  main { max-width: 360px; margin: 0 auto; padding: 18vh 22px 40px }
  h1 { font-size: 22px; color: #3f5f0c; margin: 0 0 6px }
  p { margin: 0 0 18px; color: #666; font-size: 14px }
  label { display: block; font-size: 14px; margin-bottom: 6px }
  input { box-sizing: border-box; width: 100%; font-size: 17px; padding: 11px 12px; border: 1px solid #c9cfbd; border-radius: 6px; background: #fff }
  input:focus { outline: 2px solid #3f5f0c; outline-offset: 1px }
  button { margin-top: 14px; width: 100%; font-size: 16px; padding: 11px; border: 0; border-radius: 6px; background: #3f5f0c; color: #fff; cursor: pointer }
  .note { color: #a33a1f; margin: 14px 0 0 }
</style>
</head>
<body>
<main>
  <h1>Mittagsmenüs</h1>
  <p>Bitte das Passwort eingeben. Die Anmeldung bleibt ${DAYS} Tage gespeichert.</p>
  <form method="post" action="/login">
    <label for="password">Passwort</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required autofocus>
    <button type="submit">Anmelden</button>
    ${note}
  </form>
</main>
</body>
</html>`;
  return respond(html, status, { "Content-Type": "text/html; charset=utf-8" });
}

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Zweite Bremse im Speicher des Workers: höchstens 5 Fehlversuche je IP-Adresse in 10 Minuten.
const FAILURES = new Map();
const WINDOW = 10 * 60 * 1000;
function tooMany(ip) {
  const entry = FAILURES.get(ip);
  return Boolean(entry && Date.now() - entry.start < WINDOW && entry.count >= 5);
}
function failed(ip) {
  const now = Date.now();
  if (FAILURES.size > 5000) FAILURES.clear();
  const entry = FAILURES.get(ip);
  if (!entry || now - entry.start >= WINDOW) FAILURES.set(ip, { start: now, count: 1 });
  else entry.count += 1;
}

async function login(request, env) {
  const ip = request.headers.get("CF-Connecting-IP") || "unbekannt";
  if (tooMany(ip)) return loginPage("Zu viele Fehlversuche. Bitte in zehn Minuten erneut versuchen.", 429);
  if (env.LOGIN_LIMIT) {
    const { success } = await env.LOGIN_LIMIT.limit({ key: ip });
    if (!success) return loginPage("Zu viele Versuche. Bitte eine Minute warten.", 429);
  }
  let password = "";
  try {
    password = (await request.formData()).get("password");
  } catch {
    return loginPage("Bitte das Passwort eingeben.", 400);
  }
  if (!env.PASSWORD || !env.COOKIE_KEY || !(await passwordCorrect(password, env))) {
    failed(ip);
    await pause(1200); // Bremse: jeder Fehlversuch dauert
    return loginPage("Das Passwort stimmt nicht.");
  }
  return respond(null, 303, { Location: "/", "Set-Cookie": await makeCookie(env) });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;
    if (path === "/robots.txt") {
      return respond("User-agent: *\nDisallow: /\n", 200, { "Content-Type": "text/plain; charset=utf-8" });
    }
    if (path === "/login" && request.method === "POST") return login(request, env);
    if (path === "/logout") {
      return respond(null, 303, { Location: "/", "Set-Cookie": `${COOKIE}=; Max-Age=0; Path=/; HttpOnly; Secure; SameSite=Lax` });
    }
    if (request.method !== "GET" && request.method !== "HEAD") return respond("Nicht erlaubt", 405, { Allow: "GET, HEAD" });
    if (!env.PASSWORD || !env.COOKIE_KEY || !(await loggedIn(request, env))) {
      if (path === "/" || path === "/login" || path.endsWith(".html")) return loginPage();
      return respond("Anmeldung erforderlich", 401, { "Content-Type": "text/plain; charset=utf-8" });
    }
    if (path === "/login") return respond(null, 303, { Location: "/" });
    const file = FILES[path];
    if (!file) return respond("Nicht gefunden", 404, { "Content-Type": "text/plain; charset=utf-8" });
    return respond(request.method === "HEAD" ? null : file[0], 200, { "Content-Type": file[1] });
  },
};
