"""官方每股數字(2026-12-16 全站核對後新增):避免自己用「權益÷股本」推算造成的誤差
  bvps()        {代號: 最新一季每股參考淨值}  證交所/櫃買 資產負債表 OpenAPI(已扣庫藏股)
  hist()        {西元年: {代號: [股價淨值比, 每股股利合計(現金+股票), 股利所屬西元年]}}  每年最後交易日;過去年度只抓一次(快取),"now"=最近交易日
  par()         {代號: 面額}
快取放 data/fund/raw/official.json,抓不到就沿用上一次
"""
import json, os, re, sys, time, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import net  # noqa: F401  證交所 cookie/307
import fetch_history as fh
P = os.path.join(fh.DATA, "fund", "raw", "official.json"); UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
_C = None
def N(x):
    try: return float(str(x).replace(",", "").strip())
    except (TypeError, ValueError): return None
def get(u):
    for k in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8-sig"))
        except Exception as e:
            if k == 2: print("  失敗", u[:90], e)
            time.sleep(2 * (k + 1))
    return None

def day(d):
    """某一天全市場 {代號: [股價淨值比, 每股股利合計, 股利年度]};沒開盤回 {}"""
    out = {}
    j = get(f"https://www.twse.com.tw/rwd/zh/afterTrading/BWIBBU_d?date={d:%Y%m%d}&selectType=ALL&response=json") or {}
    if j.get("data"):
        ix = {k: i for i, k in enumerate(j["fields"])}; px = ix.get("收盤價"); y, yy, pb = ix["殖利率(%)"], ix.get("股利年度"), ix["股價淨值比"]
        for r in j["data"]:
            p, q = N(r[px]) if px is not None else None, N(r[y])
            out[r[0].strip()] = [N(r[pb]), round(p * q / 100, 3) if p and q is not None else None, int(r[yy]) + 1911 if yy is not None and str(r[yy]).isdigit() else None]
    time.sleep(2)
    j = get(f"https://www.tpex.org.tw/www/zh-tw/afterTrading/peQryDate?date={d:%Y/%m/%d}&response=json") or {}
    t = (j.get("tables") or [{}])[0]
    if t.get("data"):
        ix = {k.strip(): i for i, k in enumerate(t["fields"])}
        for r in t["data"]:
            v = str(r[ix["股利年度"]]).strip(); out[str(r[ix["股票代號"]]).strip()] = [N(r[ix["股價淨值比"]]), N(r[ix["每股股利"]]), int(v) + 1911 if v.isdigit() else None]
    time.sleep(2); return out

def load():
    global _C
    if _C is not None: return _C
    c = json.load(open(P)) if os.path.exists(P) else {}
    today = dt.date.today()
    if c.get("at") == today.isoformat() and c.get("bv") and c.get("now"): _C = c; return c
    bv, par = {}, {}
    for m, base in (("L", "https://openapi.twse.com.tw/v1/opendata/"), ("O", "https://www.tpex.org.tw/openapi/v1/mopsfin_")):
        for k in ("ci", "basi", "bd", "fh", "ins", "mim"):
            for r in get(f"{base}t187ap07_{m}_{k}") or []:
                v = N(r.get("每股參考淨值")); i = r.get("公司代號") or r.get("SecuritiesCompanyCode")
                if i and v is not None: bv[i] = v
        for r in get(f"{base}t187ap03_{m}") or []:
            i = r.get("公司代號") or r.get("SecuritiesCompanyCode"); k = next((x for x in r if "面額" in x or "ParValue" in x), None); g = re.search(r"[\d.]+", str(r.get(k) or ""))
            if i and g: par[i] = float(g[0])
    if len(bv) >= 1500: c["bv"] = bv
    if len(par) >= 1500: c["par"] = par
    H = c.setdefault("hist", {})
    for y in range(today.year - 10, today.year):
        if len(H.get(str(y)) or {}) >= 1200: continue
        for k in range(31, 24, -1):
            d = dt.date(y, 12, k)
            if d.weekday() < 5:
                o = day(d)
                if len(o) >= 1200: H[str(y)] = o; print("  官方本淨比", d, len(o)); break
    for k in range(1, 9):                                  # 最近一個有資料的交易日(當天的要傍晚才公布)
        d = today - dt.timedelta(days=k - 1)
        if d.weekday() < 5:
            o = day(d)
            if len(o) >= 1200: c["now"] = o; c["nowD"] = d.isoformat(); break
    c["at"] = today.isoformat(); fh.save(P, c); _C = c
    print(f"official: 淨值 {len(c.get('bv', {}))}、面額 {len(c.get('par', {}))}、年度 {sorted(H)}、最近 {c.get('nowD')}")
    return c

bvps = lambda: load().get("bv", {})
par = lambda: load().get("par", {})
def pb_hist(c): return {y: r[c][0] for y, r in load().get("hist", {}).items() if r.get(c) and r[c][0]}
def div_total(c, y):
    """某股利年度的每股股利合計(現金+股票),官方;沒有回 None"""
    O = load(); last = None
    for k in sorted(O.get("hist", {})) + ["now"]:
        r = (O["now"] if k == "now" else O["hist"][k]).get(c) if (k == "now" and O.get("now")) or k != "now" else None
        if r and r[2] == int(y) and r[1] is not None: last = r[1]      # 同一股利年度取最後一次(較完整)
    return last
if __name__ == "__main__": load()
