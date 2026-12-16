/* 持股每日健檢的警示檔 -> data/hc_alerts.json(雲端推播 etf-alert 的 hcRun 用)
   判斷規則直接取用 index.html 的 hcData／hcCheck,網頁與推播永遠同一套標準(改規則只改 index.html)
   {d:行情日, cd:法人資料日, n:{代號:名稱}, s:{代號:[[項目,等級,說明],...]}} 只放「要留意／觀察」的警示 */
const fs = require("fs"), path = require("path"), root = path.join(__dirname, ".."), html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const a = html.indexOf("let HCD = null;"), b = html.indexOf("\nfunction hcHold("), c = html.indexOf("function hcCheck("), d = html.indexOf("\nfunction hcNext(");
if ([a, b, c, d].some(x => x < 0)) throw new Error("index.html 找不到健檢規則(hcData／hcCheck 改名了?)");
const load = n => { try { return JSON.parse(fs.readFileSync(path.join(root, "data", n + ".json"), "utf8")); } catch (e) { return null; } };
const getJ = async n => load(n), fmt = (n, d = 0) => n == null || isNaN(n) ? "—" : Number(n).toLocaleString("zh-TW", {minimumFractionDigits: d, maximumFractionDigits: d});
const {hcData, hcCheck} = new Function("getJ", "fmt", html.slice(a, b) + "\n" + html.slice(c, d) + "\nreturn {hcData, hcCheck};")(getJ, fmt);
(async () => {
  const D = await hcData(), td = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10), n = {}, s = {}; let all = 0;
  if (Object.keys(D.ch).length < 1500 || Object.keys(D.sc).length < 1500 || Object.keys(D.etf).length < 300) throw new Error("輸入資料不足,沿用上一版");
  for (const c of new Set([...Object.keys(D.sc), ...Object.keys(D.hm), ...Object.keys(D.etf)])) {
    const r = hcCheck({c, sh: 1000}, D, td); if (!r) continue; all++; n[c] = D.etf[c] ? D.etf[c].name : D.sc[c] ? D.sc[c][0] : D.hm[c][1];
    const w = r.L.filter(x => x.lv == "bad" || x.lv == "warn").map(x => [x.k, x.lv == "bad" ? 1 : 0, x.t]); if (w.length) s[c] = w;
  }
  fs.writeFileSync(path.join(root, "data", "hc_alerts.json"), JSON.stringify({updated: new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 16).replace("T", " "), d: D.d, cd: (load("chips").days || []).slice(-1)[0], n, s}));
  console.log(`hc_alerts.json: 檢查 ${all} 檔,${Object.keys(s).length} 檔有警示,行情日 ${D.d}`);
})().catch(e => { console.error(e); process.exit(1); });
