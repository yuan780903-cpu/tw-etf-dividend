#!/usr/bin/env python3
"""💱 美元兌台幣專區資料 -> data/fx.json
- 匯率:FRED DEXTAUS(紐約聯準銀行中午買價,1983 至今,晚約一週)＋ Yahoo TWD=X 補最近幾天
- 大盤:Yahoo ^TWII 日線(1997/7 起)
- wk:每週最後一個交易日 [日期, 美元兌台幣, 加權指數](全期);dy:近 3 年每日
- moves:匯率或台股「單週」大波動(匯率 ≥1.6%、台股 ≥7%),相鄰 6 週內只留最大一次;對到 EV 歷史事件就附上說明
- yr:每年 台幣升貶 vs 台股漲跌 對照
"""
import json, os, sys, time, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(os.path.dirname(HERE), "data")
_OP = urllib.request.build_opener()          # FRED 遇到瀏覽器 UA 會卡住,用預設 UA
YUA = {"User-Agent": "Mozilla/5.0"}

# 歷史事件(日期=事件發生日;說明寫白話,不寫難以確認的精確數字)
EV = [
 ("1985-09-22", "廣場協議", "美、日、德、英、法同意讓美元貶值，新台幣展開長達數年的大升值，熱錢湧入推升台股與房市。"),
 ("1987-10-19", "黑色星期一", "美股道瓊單日重挫 22.6%，全球股市連鎖崩跌。"),
 ("1990-02-12", "台股泡沫見頂", "台股攻上 12,682 點歷史高點後泡沫破裂，8 個月內跌掉近八成。"),
 ("1995-07-21", "台海飛彈危機", "中國對台灣附近海域試射飛彈，資金外逃，台股、台幣同步重挫。"),
 ("1995-08-01", "國票案、信用合作社擠兌", "台海飛彈危機期間又爆發國票弊案與地方信用合作社擠兌，金融不安，資金外流、台幣走貶。"),
 ("1996-03-08", "台海飛彈危機（第二波）", "總統大選前中國再度試射飛彈，央行與國安基金進場穩定市場。"),
 ("1997-07-02", "亞洲金融風暴", "泰銖崩盤引爆亞洲貨幣危機，韓元、印尼盾等重貶，資金撤出亞洲。"),
 ("1997-10-17", "央行放手讓台幣貶值", "亞洲金融風暴中央行停止護盤，新台幣急貶，台股同步大跌。"),
 ("1998-01-08", "印尼盾崩跌（亞洲金融風暴第二波）", "印尼盾一週內崩跌、亞洲貨幣再度重貶，新台幣跌破 34 元。"),
 ("1998-06-17", "美日聯手干預救日圓", "日圓跌到 8 年新低，美國與日本罕見聯手進場買日圓，亞洲貨幣與股市隨之反彈。"),
 ("1998-08-17", "俄羅斯債務違約", "俄羅斯違約、美國避險基金長期資本（LTCM）瀕臨倒閉，全球資金避險。"),
 ("1998-10-07", "日圓兩天暴升", "避險基金大舉平倉日圓套利部位，日圓兩天狂升，亞洲貨幣跟著走強。"),
 ("1999-07-09", "兩國論", "總統李登輝提出「特殊國與國關係」，兩岸緊張，台股連續重挫。"),
 ("1999-09-21", "九二一大地震", "台灣中部強震，台股停市數日，重新開盤後重挫。"),
 ("2000-03-10", "網路泡沫破裂", "美國那斯達克指數見頂後崩跌，科技股泡沫破裂，台股從萬點一路下跌。"),
 ("2000-03-18", "台灣首次政黨輪替", "總統大選首次政黨輪替，選後股市震盪，國安基金進場護盤。"),
 ("2001-09-11", "美國 911 恐攻", "紐約世貿大樓遭恐攻，美股停市一週，全球股市重挫。"),
 ("2003-04-24", "SARS 疫情", "台灣 SARS 疫情擴大（和平醫院封院），內需與觀光重創，台股短線急跌後反彈。"),
 ("2004-03-22", "三一九槍擊案", "總統大選前發生槍擊案，選後首個交易日台股重挫。"),
 ("2007-08-09", "美國次貸危機", "法國巴黎銀行凍結旗下基金，美國次級房貸問題爆發，全球信用緊縮。"),
 ("2008-09-15", "雷曼兄弟破產（金融海嘯）", "美國第四大投資銀行倒閉，全球金融海嘯，外資大舉賣超、台幣急貶。"),
 ("2008-10-10", "金融海嘯全面擴散", "全球股市與新興市場貨幣同步崩跌，各國聯手降息、注資救銀行。"),
 ("2009-03-18", "美國聯準會擴大量化寬鬆", "聯準會大買美國公債與房貸債券，全球股市自谷底強勁反彈。"),
 ("2010-05-06", "歐債危機／美股閃電崩盤", "希臘債務危機延燒，美股盤中瞬間暴跌近千點。"),
 ("2011-08-05", "美國主權評等遭調降", "標普首次調降美國信用評等，全球股災，資金湧向避險資產。"),
 ("2013-05-22", "縮減購債恐慌", "聯準會主席暗示縮減量化寬鬆，新興市場資金外流、貨幣走貶。"),
 ("2015-08-11", "人民幣突然貶值", "中國人民銀行讓人民幣一次大貶，引發 8 月底全球股災，亞洲貨幣全面走弱。"),
 ("2016-06-24", "英國脫歐公投", "英國公投決定脫離歐盟，英鎊重挫，全球股市單日大跌。"),
 ("2018-03-22", "美中貿易戰開打", "美國宣布對中國商品加徵關稅，貿易戰延燒到 2019 年。"),
 ("2018-10-11", "台股十月股災", "美債殖利率飆升、美股大跌，台股單日重挫 660 點，外資大賣。"),
 ("2020-03-19", "新冠疫情全球股災", "疫情全球大流行，美股多次熔斷，台股跌到 8 千多點後，在各國大撒錢下展開大多頭。"),
 ("2020-03-09", "疫情恐慌＋油價崩跌", "疫情擴散加上沙俄油價戰，美股觸發熔斷，全球股市單週重挫。"),
 ("2021-05-12", "台股盤中重挫逾千點", "美國通膨升溫加上台灣本土疫情爆發，台股盤中一度重挫約 1,400 點。"),
 ("2022-03-16", "聯準會開始暴力升息", "為對抗 40 年來最高通膨，聯準會一年多內升息超過 5 個百分點，美元走強、台幣大貶、台股走空。"),
 ("2022-10-25", "台股落底、台幣貶破 32", "升息與景氣疑慮下台股跌到 1 萬 2 千多點低點，新台幣貶到 32 元以上。"),
 ("2022-11-10", "美國通膨降溫", "美國 CPI 低於預期，市場預期升息放緩，美元大跌，台幣與台股大漲。"),
 ("2023-03-10", "矽谷銀行倒閉", "美國矽谷銀行擠兌倒閉，引發區域銀行危機疑慮。"),
 ("2024-08-05", "日圓套利交易平倉", "日本升息、日圓急升，全球套利資金平倉，台股單日跌 1,807 點，創史上最大點數跌幅。"),
 ("2025-04-07", "美國對等關稅衝擊", "美國宣布對各國課徵對等關稅，台股單日跌逾 2,000 點（近 10%），隨後關稅暫緩大反彈。"),
 ("2025-05-02", "新台幣史上級急升", "壽險業與出口商急拋美元避險、市場傳美方要求亞洲貨幣升值，新台幣兩個交易日大幅升值。"),
]

def fred():
    t = _OP.open("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXTAUS&cosd=1983-01-01", timeout=90).read().decode()
    o = {}
    for ln in t.splitlines()[1:]:
        d, v = ln.split(",")
        if v not in ("", "."): o[d] = float(v)
    return o

def yahoo(sym, start):
    p1 = int(dt.datetime.fromisoformat(start).timestamp()); p2 = int(time.time()) + 86400
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1={p1}&period2={p2}&interval=1d"
    r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=YUA), timeout=60).read())["chart"]["result"][0]
    q = r["indicators"]["quote"][0]["close"]; o = {}
    for t, c in zip(r["timestamp"], q):
        if c: o[(dt.datetime.utcfromtimestamp(t) + dt.timedelta(hours=8)).date().isoformat()] = round(c, 4)
    return o

import urllib.parse
def main():
    fx = fred()
    try:                                                    # 最近幾天 FRED 還沒有 → Yahoo TWD=X 補
        last = max(fx); yx = yahoo("TWD=X", (dt.date.fromisoformat(last) - dt.timedelta(days=20)).isoformat())
        for d, v in yx.items():
            if d > last and 20 < v < 50: fx[d] = round(v, 4)
    except Exception as e: print("Yahoo TWD=X 補值失敗", e)
    tx = {}
    for a, b in (("1997-07-01", "2006-12-31"), ("2007-01-01", "2016-12-31"), ("2017-01-01", None)):   # 分段抓,避免 Yahoo 降解析度
        try: tx.update({d: v for d, v in yahoo("^TWII", a).items() if not b or d <= b})
        except Exception as e: print("Yahoo ^TWII 失敗", a, e)
    try:                                                    # 網站自己的大盤歷史(證交所)優先,比較準
        for r in json.load(open(os.path.join(DATA, "market.json")))["rows"]: tx[r[0]] = r[1]
    except Exception: pass
    days = sorted(set(fx) | set(tx)); rows, lf, lt = [], None, None
    for d in days:
        lf = fx.get(d, lf); lt = tx.get(d, lt)
        if lf: rows.append([d, round(lf, 3), round(lt, 2) if lt and d >= "1997-07-01" else None])
    # 週資料:每週最後一筆
    wk = {}
    for r in rows: y, w, _ = dt.date.fromisoformat(r[0]).isocalendar(); wk[(y, w)] = r
    W = [wk[k] for k in sorted(wk)]
    cut = (dt.date.today() - dt.timedelta(days=3 * 366)).isoformat()
    D = [r for r in rows if r[0] >= cut and r[0] in fx]
    # 大波動
    cand = []
    for i in range(1, len(W)):
        p, c = W[i - 1], W[i]
        fp = (c[1] / p[1] - 1) * 100
        tp = (c[2] / p[2] - 1) * 100 if c[2] and p[2] else None
        sc = max(abs(fp) / 1.6, abs(tp) / 7 if tp is not None else 0)
        if sc >= 1: cand.append({"d": c[0], "d0": p[0], "fx0": p[1], "fx1": c[1], "fp": round(fp, 2), "tp": round(tp, 2) if tp is not None else None, "sc": sc})
    cand.sort(key=lambda x: -x["sc"]); keep = []
    for c in cand:
        if all(abs((dt.date.fromisoformat(c["d"]) - dt.date.fromisoformat(k["d"])).days) > 42 for k in keep): keep.append(c)
    for c in keep:
        a, b = dt.date.fromisoformat(c["d0"]) - dt.timedelta(days=4), dt.date.fromisoformat(c["d"]) + dt.timedelta(days=3)
        m = sorted([e for e in EV if a <= dt.date.fromisoformat(e[0]) <= b], key=lambda e: -e[0].count(""))
        m = [e for e in EV if a <= dt.date.fromisoformat(e[0]) <= b][-1:] or m
        if m: c["ev"] = {"d": m[0][0], "t": m[0][1], "why": m[0][2]}
        c["kind"] = "fx" if abs(c["fp"]) / 1.6 >= (abs(c["tp"]) / 7 if c["tp"] is not None else 0) else "tx"
        del c["sc"]
    keep.sort(key=lambda x: x["d"])
    # 每年對照
    yr = []
    for y in range(1984, dt.date.today().year + 1):
        R = [r for r in rows if r[0][:4] == str(y)]
        if len(R) < 20: continue
        P = [r for r in rows if r[0] < f"{y}-01-01"]; s = P[-1] if P else R[0]; e = R[-1]
        twd = (s[1] / e[1] - 1) * 100                         # 台幣升值為正(美元兌台幣變小)
        tpp = (e[2] / s[2] - 1) * 100 if e[2] and s[2] else None
        yr.append({"y": y, "fx0": s[1], "fx1": e[1], "twd": round(twd, 2), "tx": round(tpp, 1) if tpp is not None else None, "hi": max(r[1] for r in R), "lo": min(r[1] for r in R)})
    # 週報酬相關係數(近 10 年):台幣升值 vs 台股漲
    def corr(a, b):
        n = len(a); ma, mb = sum(a) / n, sum(b) / n
        sa = sum((x - ma) ** 2 for x in a) ** .5; sb = sum((x - mb) ** 2 for x in b) ** .5
        return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa and sb else None
    W10 = [w for w in W if w[0] >= (dt.date.today() - dt.timedelta(days=3653)).isoformat() and w[2]]
    rr = [((W10[i - 1][1] / W10[i][1] - 1), (W10[i][2] / W10[i - 1][2] - 1)) for i in range(1, len(W10))]
    cr = corr([x for x, _ in rr], [y for _, y in rr]) if len(rr) > 50 else None
    L = rows[-1]; Lf = [r for r in rows if r[0] in fx]
    def back(days):
        t = (dt.date.fromisoformat(Lf[-1][0]) - dt.timedelta(days=days)).isoformat(); P = [r for r in Lf if r[0] <= t]
        return P[-1][1] if P else None
    last = {"d": Lf[-1][0], "fx": Lf[-1][1], "taiex": L[2], "m1": back(30), "y1": back(365), "y5": back(1826),
            "hi52": max(r[1] for r in Lf if r[0] >= (dt.date.fromisoformat(Lf[-1][0]) - dt.timedelta(days=365)).isoformat()),
            "lo52": min(r[1] for r in Lf if r[0] >= (dt.date.fromisoformat(Lf[-1][0]) - dt.timedelta(days=365)).isoformat()),
            "allhi": max(Lf, key=lambda r: r[1])[:2], "alllo": min(Lf, key=lambda r: r[1])[:2]}
    out = {"updated": (dt.datetime.utcnow() + dt.timedelta(hours=8)).strftime("%Y-%m-%d %H:%M"), "last": last, "corr10": round(cr, 2) if cr is not None else None,
           "wk": W, "dy": D, "moves": keep, "ev": [{"d": a, "t": b, "why": c} for a, b, c in EV], "yr": yr,
           "src": "匯率：美國聯準會 FRED（DEXTAUS，紐約中午買價）＋Yahoo 補最近幾天；台股：證交所／Yahoo 加權指數"}
    json.dump(out, open(os.path.join(DATA, "fx.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"fx.json: 週 {len(W)} 筆、日 {len(D)} 筆、大波動 {len(keep)} 次（對到事件 {sum(1 for k in keep if 'ev' in k)} 次）、最新 {last['d']} {last['fx']}")

if __name__ == "__main__":
    main()
