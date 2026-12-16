"""大盤總表一覽 -> data/board.json
加權指數、櫃買指數、成交金額、漲跌家數、站上 200 日線比例、大盤本益比、外資買賣超、融資餘額、台指期(一般盤＋夜盤)
"""
import json, os, sys, time, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_history as fh, shares
DATA = fh.DATA; UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}   # 2026-12 起期交所 OpenAPI 沒帶 Accept 會回 HTML 說明頁
L = lambda n, d=None: json.load(open(os.path.join(DATA, n))) if os.path.exists(os.path.join(DATA, n)) else d
N = lambda x: float(str(x).replace(",", "").replace("%", "")) if str(x).replace(",", "").replace("%", "").replace("-", "", 1).replace(".", "", 1).isdigit() else None
def get(u):
    for k in range(3):                                   # 下載到一半斷線(IncompleteRead)就重試
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read())
        except Exception as e: print("  失敗", u[:70], e); time.sleep(2 * (k + 1))
    return None
def pct(hist, v):
    h = [x for x in hist if x is not None]
    return round(sum(1 for x in h if x <= v) / len(h) * 100) if h and v is not None else None

def main():
    B = {}
    m = L("market.json"); R = [dict(zip(m["cols"], r)) for r in m["rows"]]; last, prev = R[-1], R[-2]
    hi = max(r["tx"] for r in R)
    B["taiex"] = dict(v=last["tx"], chg=round(last["tx"] - prev["tx"], 2), pct=round((last["tx"] / prev["tx"] - 1) * 100, 2), fromHi=round((last["tx"] / hi - 1) * 100, 1), d=last["d"], spark=[r["tx"] for r in R[-60:]])
    # 櫃買指數
    t = get("https://www.tpex.org.tw/openapi/v1/tpex_index")
    if t:
        a, b = t[-1], t[-2] if len(t) > 1 else None
        cl, ch = N(a["Close"]), N(a["Change"])
        B["otc"] = dict(v=cl, chg=ch, pct=round(ch / (cl - ch) * 100, 2) if cl and ch is not None else None, d=a["Date"], mtd=round((cl / N(t[0]["Open"]) - 1) * 100, 1) if N(t[0]["Open"]) else None, spark=[N(x["Close"]) for x in t])
    # 上市成交金額(近兩個月算 20 日平均)
    today = dt.date.today(); vals = []
    for mm in (today.replace(day=1) - dt.timedelta(days=1), today):
        j = get(f"https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?date={mm:%Y%m}01&response=json")
        for r in (j or {}).get("data", []): vals.append((r[0], N(r[2]) / 1e8 if N(r[2]) else None))
    vals = [v for v in vals if v[1]]
    if vals:
        v = vals[-1][1]; avg = sum(x[1] for x in vals[-21:-1]) / max(1, len(vals[-21:-1]))
        iso = lambda t: f"{int(t.split('/')[0]) + 1911}-{t.split('/')[1]}-{t.split('/')[2]}"
        # 開盤檢查表「預估量」的基準:近 5 個交易日 09:10～09:25 每分鐘累積成交金額(億,證交所 MI_5MINS);抓過的沿用上一版
        oldp = ((L("board.json") or {}).get("turn") or {}).get("pace") or {}; pace = {}
        for x in vals[-5:]:
            d = iso(x[0]); pace[d] = oldp.get(d)
            if not pace[d]:
                j = get(f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_5MINS?date={d.replace('-', '')}&response=json") or {}
                pace[d] = {r[0][:2] + r[0][3:5]: round(N(r[7]) / 100) for r in j.get("data", []) if r[0].endswith(":00") and "09:10:00" <= r[0] <= "09:25:00" and N(r[7])}
                time.sleep(1.5)
        B["turn"] = dict(v=round(v), avg20=round(avg), ratio=round(v / avg, 2) if avg else None, spark=[round(x[1]) for x in vals[-40:]],
                         d=iso(vals[-1][0]), prev=round(vals[-2][1]) if len(vals) > 1 else None, hist=[[iso(x[0]), round(x[1])] for x in vals[-21:]], pace={k: p for k, p in pace.items() if p})
    # 漲跌家數、站上 200 日線
    br = L("breadth.json")
    if br:
        rows = [dict(zip(br["cols"], r)) for r in br["rows"]]; x = rows[-1]
        B["breadth"] = dict(adv=x["adv"], dec=x["dec"], lu=x["lu"], ld=x["ld"], d=x["d"], mh=x.get("mhN"), ml=x.get("mlN"))   # mh/ml=創月新高/新低家數
        a2 = [r["a200"] for r in rows]
        B["a200"] = dict(v=x["a200"], pct=pct(a2, x["a200"]), spark=a2[-60:], years=round(len(rows) / 250))
    try:
        # 大盤本益比(上市櫃全部公司:總市值 ÷ 近四季稅後淨利),與自己歷年比較
        F = L("fund/fundamentals.json")["companies"]; ys = sorted({y for f in F.values() for y in f.get("y", {})}, key=int); FIX = shares.par_fix(F)
        MC = shares.par_fix(F, mcap=True)
        cap = sum((f["px"] or 0) * (MC.get(c) or f["ttm"]["cap"] * 100) for c, f in F.items() if f.get("px") and f.get("ttm") and f["ttm"].get("cap") and f["ttm"].get("niP") is not None)
        def capY(c, f, y):   # 歷年市值:非 10 元面額用 年底股價 ÷ 當年 EPS × 淨利(股數隨面額變動,不能用股本換算)
            d = f["y"][y]
            if c in FIX and d.get("eps"): return f["pxY"][y] / d["eps"] * d["niP"] * 1000
            return f["pxY"][y] * d["cap"] * 100
        ni = sum(f["ttm"]["niP"] * 1000 for f in F.values() if f.get("px") and f.get("ttm") and f["ttm"].get("cap") and f["ttm"].get("niP") is not None)
        hist = []
        for y in ys:
            c = sum(capY(k, f, y) for k, f in F.items() if f.get("pxY", {}).get(y) and f["y"].get(y, {}).get("cap") and f["y"][y].get("niP") is not None)
            n = sum(f["y"][y]["niP"] * 1000 for f in F.values() if f.get("pxY", {}).get(y) and f["y"].get(y, {}).get("cap") and f["y"][y].get("niP") is not None)
            if n > 0: hist.append(round(c / n, 1))
        pe = round(cap / ni, 1) if ni > 0 else None
        B["pe"] = dict(v=pe, pct=pct(hist, pe), hist=hist, years=f"{ys[0]}～{ys[-1]}", lo=min(hist) if hist else None, hi=max(hist) if hist else None)
    except Exception as e:                            # 財報檔不存在(快速模式、雲端快取尚未建立)→ 沿用上一版本益比
        print("  本益比沿用上一版:", e); B["pe"] = (L("board.json") or {}).get("pe")
    # 外資、融資(上市)
    B["foreign"] = dict(v=last["fi"], d5=round(sum(r["fi"] for r in R[-5:] if r["fi"] is not None), 1), spark=[r["fi"] for r in R[-20:]])
    I = (L("inst.json") or {}).get("twse")          # 三大法人統一來源:inst.json(比 market.json 早更新,收盤後就有)
    if I and I.get("d") and I["d"] >= last["d"].replace("-", ""):
        B["foreign"] = dict(v=I["fi"], d5=I["fi5"], spark=I.get("fiH") or B["foreign"]["spark"], d=I["d"])
    RM = [r for r in R if r.get("mAmt") is not None]   # 融資 21:30 才公布:用最近一筆有資料的那天
    if len(RM) >= 2: B["margin"] = dict(v=RM[-1]["mAmt"], chg=round(RM[-1]["mAmt"] - RM[-2]["mAmt"], 1), d=RM[-1]["d"], spark=[r["mAmt"] for r in RM[-60:]])
    # 台指期:一般盤＋夜盤(近月)
    f = get("https://openapi.taifex.com.tw/v1/DailyMarketReportFut")
    if f:
        tx = [x for x in f if x.get("Contract") == "TX" and x.get("ContractMonth(Week)", "").isdigit()]
        if tx:
            near = min({x["ContractMonth(Week)"] for x in tx})
            def sess(name):
                x = next((y for y in tx if y["ContractMonth(Week)"] == near and y["TradingSession"] == name), None)
                return None if not x else dict(last=N(x["Last"]), chg=N(x["Change"]), pct=N(x["%"]), hi=N(x["High"]), lo=N(x["Low"]), op=N(x["Open"]), vol=N(x["Volume"]), oi=N(x["OpenInterest"]), d=x["Date"])
            day, night = sess("一般"), sess("盤後")
            same = day and day.get("d") == last["d"].replace("-", "")        # 期交所 openapi 常晚一天才更新:日期不同就不算價差(避免拿前一天期貨比今天現貨)
            B["tx"] = dict(month=near, day=day, night=night, basis=round(day["last"] - last["tx"], 2) if same and day["last"] else None)
            old = (L("board.json") or {}).get("tx") or {}
            if (old.get("day") or {}).get("d", "") > (day or {}).get("d", ""): B["tx"] = old   # 不要用比較舊的資料蓋掉上一版
    if not B.get("tx"):                                  # 期交所這次抓不到:沿用上一版(卡片會標日期)
        old = (L("board.json") or {}).get("tx")
        if old: B["tx"] = old
    # 恐慌度、收錄個股數
    ma = L("market_analysis.json") or {}
    B["fear"] = {k: dict(v=x.get("score"), lv=x.get("level"), prev=x.get("prev")) for k, x in (ma.get("fear") or {}).items() if isinstance(x, dict)}
    sc = L("scores.json")
    B["nStk"] = len(sc["stocks"]) if sc else len(F)
    B["updated"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    fh.save(os.path.join(DATA, "board.json"), B)
    print("board.json:", {k: (v.get("v") if isinstance(v, dict) and "v" in v else "…") for k, v in B.items() if k != "updated"})

if __name__ == "__main__":
    main()
