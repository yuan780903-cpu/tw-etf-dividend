/* crm-proxy:本站與 CRM 共用的資料代理(2026-12-24 起加防盜用限制)
 * 用法:https://crm-proxy.<子網域>.workers.dev/?url=<urlencoded 目標網址>
 * 三道限制:① 只收自己網站發出的請求(看 Origin) ② 只能抓 HOSTS 列出的網站 ③ 同一個 IP 每分鐘最多 LIMIT 次(wrangler.toml)
 * 要讓新功能抓新的網站 → 把主機名加進 HOSTS 再部署;新網站要用 → 加進 ORIGINS
 * 使用者:本站 index.html(證交所 MIS、Yahoo、鉅亨)、CRM crm/app.js(Google 新聞、Google 地圖短網址)、網站巡檢只打根目錄
 */
const ORIGINS = ["https://yuan780903-cpu.github.io", "http://localhost:8770"];
const HOSTS = ["mis.twse.com.tw", "query1.finance.yahoo.com", "query2.finance.yahoo.com", "tw.stock.yahoo.com", "ess.api.cnyes.com",
  "news.google.com", "www.google.com", "maps.google.com", "maps.app.goo.gl", "goo.gl"];
const UA = "Mozilla/5.0 (compatible; CRMBot/1.0)";     // 和舊版相同,來源網站都接受
export default {
  async fetch(req, env){
    const o = req.headers.get("Origin") || "", ok = ORIGINS.includes(o);
    const cors = {"Access-Control-Allow-Origin": ok ? o : ORIGINS[0], "Access-Control-Allow-Methods": "GET, OPTIONS", "Access-Control-Allow-Headers": "*", "Vary": "Origin"};
    const T = (s, st) => new Response(s, {status: st, headers: {...cors, "Content-Type": "text/plain; charset=utf-8"}});
    if (req.method == "OPTIONS") return new Response(null, {headers: cors});
    if (req.method != "GET") return T("只接受 GET", 405);
    const target = new URL(req.url).searchParams.get("url");
    if (!target) return T("missing url", 400);
    if (!ok) return T("此服務僅供本站使用", 403);
    let t; try { t = new URL(target); } catch (e) { return T("網址格式不對", 400); }
    if (!/^https?:$/.test(t.protocol) || t.port || t.username || !HOSTS.includes(t.hostname)) return T("不在允許的網站清單", 403);
    try { if (env.RL && !(await env.RL.limit({key: req.headers.get("CF-Connecting-IP") || "?"})).success) return T("請求太頻繁，請稍後再試", 429); } catch (e) {}   // 計數器故障時放行,不影響正常使用
    try {
      const r = await fetch(t.href, {headers: {"User-Agent": UA}, redirect: "follow"});
      return new Response(r.body, {status: r.status, headers: {...cors, "Content-Type": r.headers.get("Content-Type") || "text/plain; charset=utf-8"}});
    } catch (e) { return T("代理失敗:" + e.message, 502); }
  },
};
