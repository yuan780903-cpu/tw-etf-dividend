"""訊號成績單 -> data/sig_score.json(網頁顯示)、data/sig_state.json(累計用,不要手改)
問題:網站的線型訊號(build_tech.analyze)出現後,5/20/60 個交易日的漲跌,有沒有比全部股票平均好?
算法:訊號「剛出現」那天(前一個交易日不是這個訊號)→ 隔天收盤買進 → h 個交易日後;比較基準=同一段期間全部股票平均
     持有期間單日漲跌超過 11%(分割、減資、除權)的不算;只看股價,不含股利、手續費、稅
每天只補算「剛滿 h 天」的日子,加進累計數(歷史從 2021-03 起,已用完整收盤價算好放在 sig_state.json);
雲端只有近 300 天收盤也夠用,漏跑幾天會自動補上,同一天重跑不會重複加
"""
import json, os, sys, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_history as fh
from build_tech import analyze, RAW
STATE = os.path.join(fh.DATA, "sig_state.json"); OUT = os.path.join(fh.DATA, "sig_score.json")
H = (5, 20, 60); KEYS = ("turn", "up", "hot", "side", "base", "down"); BIN = .1

def new_state(): return dict(last={str(h): "" for h in H}, to="", days=0, codes=[], agg={k: {str(h): [0, 0, 0, 0, 0] for h in H} for k in ("all",) + KEYS},
                             hist={k: {str(h): {} for h in H} for k in ("all",) + KEYS}, y={k: {} for k in ("all",) + KEYS})

def add(st, k, h, day, r, b):
    a = st["agg"][k][str(h)]; x = r - b
    a[0] += 1; a[1] += r; a[2] += r > 0; a[3] += x; a[4] += x > 0
    g = st["hist"][k][str(h)]; q = str(int(max(-100, min(300, r)) // BIN)); g[q] = g.get(q, 0) + 1
    if h == 20:
        y = st["y"][k].setdefault(day[:4], [0, 0, 0, 0]); y[0] += 1; y[1] += r > 0; y[2] += r; y[3] += x

def settle(st, D, P, h, i, sig):
    """第 i 天的訊號,持有 h 天的結果加進累計;P[代號]=每天收盤(沒有就 None);sig(代號,i) -> (當天訊號, 前一個訊號)"""
    R = {}
    for c, p in P.items():
        x, y = p[i + 1], p[i + 1 + h]
        if not x or not y: continue
        last, ok = x, True
        for v in p[i + 2:i + 2 + h]:
            if v:
                if abs(v / last - 1) > .11: ok = False; break
                last = v
        if ok: R[c] = (y / x - 1) * 100
    if not R: return
    b = sum(R.values()) / len(R)
    for c, r in R.items():
        s, pv = sig(c, i)
        if not s: continue
        add(st, "all", h, D[i], r, b)
        if pv and s != pv: add(st, s, h, D[i], r, b)

def median(g, n):
    m = 0
    for q in sorted(g, key=int):
        if m + g[q] >= n / 2: return (int(q) + (n / 2 - m) / g[q]) * BIN
        m += g[q]

def pack(st):
    def one(k):
        o = {}
        for h in map(str, H):
            n, r, w, x, bt = st["agg"][k][h]
            o[h] = dict(n=n, win=round(w / n * 100, 1), avg=round(r / n, 2), med=round(median(st["hist"][k][h], n), 2), ex=round(x / n, 2), beat=round(bt / n * 100, 1))
        o["y"] = {y: [n, round(w / n * 100, 1), round(r / n, 2), round(x / n, 2)] for y, (n, w, r, x) in sorted(st["y"][k].items()) if n >= 300}
        return o
    return dict(updated=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), from_=st["from_"], to=st["to"], days=st["days"], stocks=len(st["codes"]), all=one("all"), s={k: one(k) for k in KEYS})

def load_raw(raw, n=300):
    D, P = [], {}
    for f in sorted(x for x in os.listdir(raw) if x.endswith(".json"))[-n:]:
        c = json.load(open(os.path.join(raw, f)))["c"]
        if len(c) < 1500: print("收盤檔數不足,先不算", f, len(c)); continue
        for k, v in c.items(): P.setdefault(k, [None] * len(D)).append(v)
        D.append(f[:10])
        for p in P.values():
            if len(p) < len(D): p.append(None)
    return D, P

def update(st, D, P):
    memo = {}
    def at(c, j):                                                    # 用當天以前最多 300 個交易日的收盤算訊號
        if (c, j) not in memo:
            a = analyze([v for v in P[c][max(0, j - 299):j + 1] if v]); memo[c, j] = a and a[1]
        return memo[c, j]
    def sig(c, i):
        if not P[c][i]: return None, None                            # 當天沒成交就沒有訊號
        j = i - 1
        while j >= 0 and not P[c][j]: j -= 1
        return at(c, i), at(c, j) if j >= 0 else None
    n = 0
    for h in H:
        todo = [i for i in range(len(D) - 1 - h) if D[i] > st["last"][str(h)]]
        if todo and (todo[0] < 130 or D[todo[0] - 1] != st["last"][str(h)]): sys.exit(f"訊號成績單:{st['last'][str(h)]} 之後的收盤價接不上,不更新")
        for i in todo: settle(st, D, P, h, i, sig); st["last"][str(h)] = D[i]; n += 1
    st["days"] += sum(d > st["to"] for d in D); st["to"] = max(st["to"], D[-1])
    st["codes"] = sorted(set(st["codes"]) | {c for c, p in P.items() if sum(1 for v in p if v) >= 70})
    for a in list(st["agg"].values()):
        for v in a.values(): v[1] = round(v[1], 4); v[3] = round(v[3], 4)
    for a in st["y"].values():
        for v in a.values(): v[2] = round(v[2], 4); v[3] = round(v[3], 4)
    return n

def main():
    if not os.path.isdir(RAW) or not os.path.exists(STATE): print("沒有收盤價快取或累計檔,略過訊號成績單"); return
    D, P = load_raw(RAW)
    if len(D) < 200: print("收盤價天數不足,略過", len(D)); return
    st = json.load(open(STATE)); n = update(st, D, P); o = pack(st)
    fh.save(STATE, st); fh.save(OUT, o)
    print(f"sig_score.json: 補算 {n} 天,資料到 {o['to']},轉強 20 天後和平均比 {o['s']['turn']['20']['ex']:+}%")

if __name__ == "__main__":
    main()
