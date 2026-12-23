"""每天保存估價位置 -> data/val_hist.json(累計檔,不要手改、不要刪;以後驗證「便宜＋轉強」用)
每個交易日每檔股票存一個字:0 便宜、1 合理、2 偏貴、3 昂貴、- 當天沒成交或沒有估價;第 n 個字對應 codes 第 n 檔,
codes 只會往後加,舊日期的字串比較短＝後面的股票當時還沒收錄。
位置＝當天官方收盤價(data/breadth/raw)對照當天的便宜/合理/昂貴價(stk_screen.json),規則和 build_stock_pages.valuation 相同。
不直接抄 stk_screen 的「區間」:白天更新時上市已是今天、上櫃可能還是昨天,會混到兩天。
存過的日子不再改(只有當天重跑會覆蓋);漏跑最多自動補最近 5 天。
2026-11-24～12-22 由 git 歷史補建,其中 12-15 以前用 12-16 修正股利錯誤後的估價線。完整的每日估價線在 stk_screen.json 的 git 歷史裡。
"""
import json, os, sys, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_history as fh
RAW = os.path.join(fh.DATA, "breadth", "raw"); OUT = os.path.join(fh.DATA, "val_hist.json"); SCR = os.path.join(fh.DATA, "stk_screen.json")
NOTE = "0 便宜、1 合理、2 偏貴、3 昂貴、- 沒成交或沒估價;第 n 個字對應 codes 第 n 檔"

def bands(scr): return {r[0]: r[6:9] for r in scr["stocks"] if all(r[6:9])}

def zone(p, b): return "0" if p <= b[0] else "1" if p <= b[1] else "2" if p <= b[2] else "3"

def put(J, day, close, B):
    """存一天;回傳有位置的檔數(太少＝資料不完整,不存)"""
    ok = {c: zone(close[c], b) for c, b in B.items() if close.get(c)}
    if len(ok) < 1500: return 0
    have = set(J["codes"]); J["codes"] += sorted(c for c in ok if c not in have)
    J["d"][day] = "".join(ok.get(c, "-") for c in J["codes"])
    return len(ok)

def todo(J, days, today):
    """要存的日子:比已存最後一天新的(最多 5 天),加上當天重跑"""
    last = max(J["d"], default="")
    if not last: return days[-1:]
    return [d for d in days if d > last or d == last == today][-5:]

def main():
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).strftime("%Y-%m-%d")
    days = sorted(f[:10] for f in os.listdir(RAW) if f.endswith(".json")) if os.path.isdir(RAW) else []
    if not days: print("沒有收盤價快取,略過估價位置"); return
    J = json.load(open(OUT)) if os.path.exists(OUT) else dict(updated="", note=NOTE, codes=[], d={})   # 讀不出來就讓它報錯,不要用空的蓋掉累計
    B = bands(json.load(open(SCR))); done = []
    for d in todo(J, days, today):
        n = put(J, d, json.load(open(os.path.join(RAW, d + ".json")))["c"], B)
        if n: done.append(f"{d} {n} 檔")
        else: print("收盤或估價檔數不足,先不存", d)
    if done: J["updated"] = today; J["d"] = dict(sorted(J["d"].items())); fh.save(OUT, J)
    print("val_hist.json:", "、".join(done) or "沒有新的交易日", f"｜累計 {len(J['d'])} 天")

if __name__ == "__main__":
    main()
