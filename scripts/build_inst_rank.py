"""每日三大法人買賣超排行(個股、ETF 分開)-> data/inst_rank.json,大盤頁「三大法人動向」用
來源:fetch_chips.py 已抓好的每日法人快取(證交所 T86＋櫃買)＋官網當日行情(名稱、收盤、漲跌、均價)
days: [{d, otc, stk:[[代號,收盤,漲跌%,均價,外資,投信,自營,合計]...], etf:[...]}](新到舊,最多 20 日);單位張,金額=張數×當日均價(估算)
每天只留「任一法人、張數或金額」買賣超前 20 名的聯集;已算好的日期直接沿用,不重抓
"""
import json, os, re, sys, time, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_history as fh, fetch_chips as fc, quotes as Q
OUT = os.path.join(fh.DATA, "inst_rank.json"); TOP, KEEP = 20, 20
KIND = lambda c: "etf" if re.match(r"^00\d{2,4}[A-Z]?$", c) else "stk" if re.match(r"^([1-9]\d{3}[A-Z]?|91\d{4})$", c) else None   # 權證、ETN 不列

def num(x):
    try: return float(Q._clean(x))
    except ValueError: return None

def px_day(d):
    """某日全市場 {代號: [名稱, 收盤, 漲跌%, 均價]},另回傳是否含上櫃"""
    out = {}
    def add(c, n, cl, ch, vol, amt):
        if not c: return
        pv = cl - ch if cl is not None and ch is not None else None
        out[c] = [n, cl, round(ch / pv * 100, 2) if pv else None, round(amt / vol, 2) if amt and vol else cl]
    j = Q._json(f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={d:%Y%m%d}&type=ALLBUT0999&response=json") or {}
    for t in j.get("tables") or []:
        if "證券代號" not in (t.get("fields") or []): continue
        F = {k: i for i, k in enumerate(t["fields"])}
        for r in t.get("data") or []:
            ch = num(r[F["漲跌價差"]]); s = -1 if "-" in Q._clean(r[F["漲跌(+/-)"]]) else 1
            if "X" in re.sub(r"<[^>]+>", "", str(r[F["漲跌(+/-)"]])): ch = None             # 除權息當天官方不比價
            add(Q._clean(r[F["證券代號"]]), Q._clean(r[F["證券名稱"]]), num(r[F["收盤價"]]), ch * s if ch is not None else None, num(r[F["成交股數"]]), num(r[F["成交金額"]]))
    time.sleep(3); n0 = len(out)
    j = Q._json(f"https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes?date={d:%Y}%2F{d:%m}%2F{d:%d}&id=&response=json", 180) or {}
    if str(j.get("date") or "") == f"{d:%Y%m%d}":
        for t in (j.get("tables") or [])[:1]:
            F = {k.replace(" ", ""): i for i, k in enumerate(t.get("fields") or [])}
            for r in t.get("data") or []:
                add(Q._clean(r[F["代號"]]), Q._clean(r[F["名稱"]]), num(r[F["收盤"]]), num(r[F["漲跌"]]), num(r[F["成交股數"]]), num(r[F["成交金額(元)"]]))
    time.sleep(2)
    return out, n0 > 500 and len(out) - n0 > 500

def main():
    try: old = json.load(open(OUT))
    except Exception: old = {}
    done = {x["d"]: x for x in old.get("days", []) if x.get("otc")}; names = old.get("n", {}); days = []
    for f in sorted((f for f in os.listdir(fc.RAW) if re.match(r"inst_\d{8}\.json$", f)), reverse=True)[:KEEP]:
        d = dt.datetime.strptime(f[5:13], "%Y%m%d").date(); k = d.isoformat()
        if k in done: days.append(done[k]); continue
        I = json.load(open(os.path.join(fc.RAW, f))); P, ok = px_day(d)
        if len(P) < 500: print("  行情還沒有,略過", k); continue
        rec = dict(d=k, otc=bool(ok and "5347" in I), stk=[], etf=[])
        for kind in ("stk", "etf"):
            A = [(c, v, P.get(c)) for c, v in I.items() if KIND(c) == kind]; use = set()
            for i in range(4):
                for w in (lambda x: x[1][i], lambda x: x[1][i] * ((x[2] or [0, 0, 0, 0])[3] or 0)):
                    B = sorted(A, key=w)
                    use |= {x[0] for x in B[:TOP] if w(x) < 0} | {x[0] for x in B[-TOP:] if w(x) > 0}
            for c, v, p in A:
                if c not in use: continue
                p = p or [c, None, None, None]; names[c] = p[0]; rec[kind].append([c, p[1], p[2], p[3]] + v)
            rec[kind].sort(key=lambda r: -r[7])
        days.append(rec); print(f"  {k}: 個股 {len(rec['stk'])}、ETF {len(rec['etf'])} 檔,上櫃{'有' if rec['otc'] else '尚未公布'}")
    if not days: print("沒有法人資料,沿用上一版"); return
    used = {r[0] for x in days for r in x["stk"] + x["etf"]}
    fh.save(OUT, dict(updated=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), n={c: names[c] for c in sorted(used) if c in names}, days=days))
    print("inst_rank.json:", len(days), "日,最新", days[0]["d"])

if __name__ == "__main__": main()
