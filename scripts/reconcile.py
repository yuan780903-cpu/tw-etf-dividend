"""✅ 官方數字核對(每次雲端更新最後由 validate.py 呼叫):重新抓官方公布值,逐檔和網站上的數字比對
回傳 [{name 項目, n 比對筆數, bad 不符筆數, status, msg 例子}] → health.json 的 off(網頁「🩺 資料健康」視窗顯示);抓不到官方資料就標「略過」,不算錯"""
import json, os, sys, datetime as dt
import time; os.environ["TZ"] = "Asia/Taipei"; time.tzset()      # 一律用台灣日期(雲端存檔步驟是 UTC,凌晨到 8 點會差一天)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_history as fh, official
DATA = fh.DATA; N = official.N; get = official.get
def L(f):
    try: return json.load(open(os.path.join(DATA, f), encoding="utf-8"))
    except Exception: return None
OUT = []
def rep(name, n, bad, tol=.01, unit="檔"):
    """不符比例 ≤ tol 視為正常(零星差異多半是當天剛公布、來源時間差)"""
    if not n: OUT.append(dict(name=name, n=0, bad=0, status="skip", msg="官方資料暫時抓不到，這次略過")); return
    st = "ok" if len(bad) <= max(0, n * tol) else "warn"
    OUT.append(dict(name=name, n=n, bad=len(bad), status=st, msg=("不符：" + "、".join(bad[:5]) + ("…" if len(bad) > 5 else "")) if bad else "完全相符"))
roc = lambda s: f"{int(s[:-4]) + 1911}-{s[-4:-2]}-{s[-2:]}"

def prices():
    """個股(熱力圖)與 ETF(歷史價)收盤價 vs 證交所、櫃買當日收盤"""
    H = L("heatmap.json") or {}; hm = {x[0]: x[5] for x in H.get("items", [])}; n1 = n2 = 0; b1, b2, stale = [], [], []
    for u, ci, cp in (("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL", "Code", "ClosingPrice"), ("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes", "SecuritiesCompanyCode", "Close")):
        for r in get(u) or []:
            c, p, d = r.get(ci, "").strip(), N(r.get(cp)), str(r.get("Date") or "")
            if not p or not d.isdigit(): continue
            d = roc(d)
            if c in hm and d == H.get("date"):
                n1 += 1
                if hm[c] and abs(hm[c] - p) > .011: b1.append(f"{c} 網站 {hm[c]}／官方 {p}")
            if c.startswith("00"):
                R = L(f"prices/{c}.json"); x = next((r[4] for r in reversed(R or []) if r[0] == d), None)
                if x is not None:
                    n2 += 1
                    if abs(x - p) > .011: b2.append(f"{c} {x}／{p}")
                elif R and (dt.date.fromisoformat(d) - dt.date.fromisoformat(R[-1][0])).days > 4: stale.append(f"{c} 停在 {R[-1][0][5:]}")
    if n1: rep("個股收盤價", n1, b1)
    if n2: rep("ETF 收盤價", n2, b2)
    if n2 and stale: OUT.append(dict(name="ETF 價格落後", n=n2, bad=len(stale), status="warn", msg="、".join(stale[:6])))

def per_share():
    """每股淨值、最近一個完整年度股利(現金+股票)"""
    B = official.bvps(); SD = (L("stock_div.json") or {}).get("stocks", {}); n = 0; bad = []
    for c, v in B.items():
        s = L(f"stk/{c}.json")
        if s and s.get("bpsT") is not None:
            n += 1
            if abs(s["bpsT"] - v) > max(.1, abs(v) * .03): bad.append(f"{c} {s['n']} {s['bpsT']}／{v}")
    rep("每股淨值", n, bad, .02)
    y = str(dt.date.today().year - 1); n = 0; bad = []
    for c, s in SD.items():
        a, D = s["y"].get(y), official.div_total(c, y)
        if not a or D is None: continue
        n += 1
        if a["cash"] + a["stk"] < D - max(.03, .04 * D): bad.append(f"{c} {s['n']} {round(a['cash'] + a['stk'], 2)}／{D}")      # 只抓「少算」;官方因股本變動略低屬正常
    rep(f"{y} 年度股利", n, bad, .02)

def revenue():
    R = L("rev_rank.json") or {}; S = R.get("stocks", {}); n = 0; bad = []
    for u in ("https://openapi.twse.com.tw/v1/opendata/t187ap05_L", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O"):
        for r in get(u) or []:
            c = r.get("公司代號"); ym = str(r.get("資料年月") or ""); k = next((x for x in r if "當月營收" in x), None); a = N(r.get(k)) if k else None
            if c not in S or a is None or not ym.isdigit() or str(int(ym) + 191100) != R.get("ym"): continue
            n += 1
            if abs(S[c][3] - a / 1e5) > max(.02, .005 * abs(S[c][3])): bad.append(f"{c} {S[c][3]}／{a / 1e5:.2f} 億")
    if n: rep("月營收", n, bad)

def etf_div():
    """ETF 除息金額 vs 證交所除權息計算結果(近 100 天);近一年配息重算"""
    t = dt.date.today(); j = get(f"https://www.twse.com.tw/rwd/zh/exRight/TWT49U?startDate={t - dt.timedelta(days=100):%Y%m%d}&endDate={t:%Y%m%d}&response=json") or {}; n = 0; bad = []
    for r in j.get("data") or []:
        y, m, d = r[0].replace("年", "/").replace("月", "/").replace("日", "").split("/"); D = f"{int(y) + 1911}-{m}-{d}"; c = r[1].strip(); v = N(r[5])
        if not c.startswith("00") or v is None or not os.path.exists(os.path.join(DATA, "prices", c + ".json")): continue
        n += 1; x = next((x for x in L(f"dividends/{c}.json") or [] if abs((dt.date.fromisoformat(x["ex"]) - dt.date.fromisoformat(D)).days) <= 3), None)
        if not x: bad.append(f"{c} 缺 {D}")
        elif abs(x["cash"] - v) > .006: bad.append(f"{c} {x['cash']}／{v}")
    rep("ETF 配息金額", n, bad, .01, "筆")
    n = 0; bad = []
    S = L("summary.json") or {}; u = str(S.get("updated") or "")[:10].replace("/", "-"); t = dt.date.fromisoformat(u) if u else t   # 以「總表計算那天」為準:除息當天,總表重算前後的答案不同
    for e in S.get("etfs", []):
        k = e.get("perYear") or 0
        if not k: continue
        end = t.isoformat()
        p = f"dividends/{e['id']}"; a = lambda c0: sum(x["cash"] for x in L(p + ".adj.json") or L(p + ".json") or [] if c0.isoformat() < x["ex"] <= end); n += 1
        if not any(abs(a(t - dt.timedelta(days=q)) - (e.get("ttmCash") or 0)) < .006 for q in (365, 366, 364, 361, 358, 355, 353)): bad.append(f"{e['id']} 網站 {e.get('ttmCash')}")
    rep("ETF 近一年配息（重算）", n, bad)

def market():
    I = (L("inst.json") or {}).get("twse") or {}; b = []; n = 0
    j = get(f"https://www.twse.com.tw/rwd/zh/fund/BFI82U?type=day&dayDate={I.get('d')}&response=json") or {}
    tot = next((N(r[3]) / 1e8 for r in j.get("data") or [] if r[0].startswith("合計")), None)
    if tot is not None:
        n += 1
        if abs(tot - I["tot"]) > .05: b.append(f"三大法人合計 {I['tot']}／{tot:.2f}")
    T = L("turnover.json") or {}; R = (T.get("rows") or [[None] * 5])[-1]
    if R[0]:
        y, m, d = R[0].split("-"); j = get(f"https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?date={y}{m}{d}&response=json") or {}
        x = next((r for r in j.get("data") or [] if r[0] == f"{int(y) - 1911}/{m}/{d}"), None)
        if x:
            n += 1
            if abs(N(x[2]) / 1e8 - R[1]) > 1 or abs(N(x[4]) - R[4]) > .01: b.append(f"成交金額 {R[1]}／{N(x[2]) / 1e8:.1f}")
    rep("大盤成交量與三大法人", n, b, 0, "項")

def upcoming():
    F = (L("calendar.json") or {}).get("fomc") or []; k = sum(1 for d in F if d >= dt.date.today().isoformat())
    OUT.append(dict(name="聯準會會議日期", n=len(F), bad=0 if k else 1, status="ok" if k else "warn", msg=f"還有 {k} 次已排定的會議" if k else "清單已用完，官網還沒抓到新年度"))

def run():
    OUT.clear()
    for f in (prices, per_share, revenue, etf_div, market, upcoming):
        try: f()
        except Exception as e: OUT.append(dict(name=f.__name__, n=0, bad=0, status="skip", msg=f"核對程式出錯：{str(e)[:100]}"))
    return list(OUT)
if __name__ == "__main__":
    for o in run(): print(o)
