/* etf-data:會員資料服務(2026-12-24 起,第一階段私有化)
 * GET /<檔名>.json  → 要帶 Authorization: Bearer <通行證>;通行證由 etf-member 在登入/驗證時發(HMAC 簽章,12 小時),這裡只驗簽章,不查資料庫
 * 檔案本身是靜態資產(wrangler.toml [assets] 指到 ../data;.assetsignore 排除原始檔),run_worker_first 保證每次都先過這裡的檢查
 * 沒設 DATA_KEY → 一律拒絕(寧可打不開,不要外洩) */
const ORIGINS = ["https://yuan780903-cpu.github.io", "http://localhost:8770"];
const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
let KEY = null, KEYS = "";
async function valid(tok, secret){                         // 通行證格式:<到期秒數>.<帳號 base64url>.<簽章>
  if (!secret || !tok || tok.length > 400) return false;
  const [x, c, s] = tok.split("."); if (!x || !c || !s || !/^\d{10}$/.test(x) || +x * 1000 < Date.now()) return false;
  if (!KEY || KEYS != secret) { KEY = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), {name: "HMAC", hash: "SHA-256"}, false, ["sign"]); KEYS = secret; }
  const w = b64u(await crypto.subtle.sign("HMAC", KEY, new TextEncoder().encode(x + "." + c)));
  if (w.length != s.length) return false; let d = 0; for (let i = 0; i < w.length; i++) d |= w.charCodeAt(i) ^ s.charCodeAt(i); return d == 0;
}
export default {
  async fetch(req, env){
    const o = req.headers.get("Origin") || "", ok = ORIGINS.includes(o);
    const cors = {"Access-Control-Allow-Origin": ok ? o : ORIGINS[0], "Access-Control-Allow-Headers": "Authorization", "Access-Control-Allow-Methods": "GET, OPTIONS", "Access-Control-Max-Age": "86400", "Vary": "Origin"};
    const J = (d, s) => new Response(JSON.stringify(d), {status: s, headers: {...cors, "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"}});
    if (req.method == "OPTIONS") return new Response(null, {headers: cors});
    const u = new URL(req.url);
    if (u.pathname == "/") return J({name: "巴菲遠會員資料服務"}, 200);          // 巡檢用
    if (req.method != "GET") return J({error: "只接受 GET"}, 405);
    if (o && !ok) return J({error: "此服務僅供本站使用"}, 403);
    if (!await valid((req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, ""), env.DATA_KEY)) return J({error: "請先登入會員"}, 401);
    if (!/^\/[\w./-]+\.json$/.test(u.pathname)) return J({error: "沒有這個檔案"}, 404);
    const h = {}; const inm = req.headers.get("If-None-Match"); if (inm) h["If-None-Match"] = inm;
    const r = await env.ASSETS.fetch(new Request(u.origin + u.pathname, {headers: h}));
    if (r.status != 200 && r.status != 304) return J({error: "沒有這個檔案"}, 404);
    const out = new Headers(cors); for (const k of ["ETag", "Content-Type"]) if (r.headers.get(k)) out.set(k, r.headers.get(k));
    out.set("Cache-Control", "private, no-cache"); out.set("X-Content-Type-Options", "nosniff");
    return new Response(r.status == 304 ? null : r.body, {status: r.status, headers: out});
  },
};
