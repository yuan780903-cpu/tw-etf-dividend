"""大盤(上市)每日成交量歷史 -> data/turnover.json
來源:證交所每日市場成交資訊 FMTQIK(一次一個月,免費免金鑰)。第一次回補到 2021-12,之後每次更新只抓本月+上月,舊資料永遠保留、逐日累積。
rows = [日期, 成交金額(億元), 成交股數(億股), 成交筆數(萬筆), 加權指數]
用法: python3 scripts/fetch_turnover.py
"""
import json, os, sys, time, datetime as dt, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_history as fh
OUT = os.path.join(fh.DATA, "turnover.json"); START = (2021, 12); UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
num = lambda s: float(str(s).replace(",", ""))

def month(y, m):
    """回傳該月資料;抓不到回 None(下次再補)"""
    for k in range(3):
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?date={y}{m:02d}01&response=json", headers=UA), timeout=40).read())
            if j.get("stat") != "OK": return None
            o = []
            for r in j["data"]:
                a, b, c = r[0].split("/"); d = f"{int(a) + 1911}-{b}-{c}"
                if d[:7] != f"{y}-{m:02d}": return None
                if num(r[2]) > 0: o.append([d, round(num(r[2]) / 1e8, 1), round(num(r[1]) / 1e8, 1), round(num(r[3]) / 1e4, 1), num(r[4])])
            return o
        except Exception as e:
            print("  重試", y, m, e); time.sleep(3 * (k + 1))
    return None

def main():
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    R = {r[0]: r for r in old.get("rows", [])}; have = {d[:7] for d in R}
    now = dt.datetime.utcnow() + dt.timedelta(hours=8); y, m = START; miss, n = [], 0
    while (y, m) <= (now.year, now.month):
        age = (now.year - y) * 12 + now.month - m
        if age <= 1 or f"{y}-{m:02d}" not in have:          # 缺的月份(含上次沒抓到的)會自動補
            rows = month(y, m); n += 1
            if rows: R.update({r[0]: r for r in rows})
            elif age > 0: miss.append(f"{y}-{m:02d}")       # 本月第一個交易日收盤前沒資料是正常的
            time.sleep(2)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    rows = [R[d] for d in sorted(R)]
    if not rows: sys.exit("turnover: 沒有資料")
    fh.save(OUT, dict(updated=now.strftime("%Y-%m-%d %H:%M"), d=rows[-1][0], cols=["日期", "成交金額(億)", "成交股數(億股)", "成交筆數(萬)", "加權指數"], rows=rows, miss=miss, src="證交所 每日市場成交資訊"))
    print(f"turnover.json: {len(rows)} 天 {rows[0][0]}～{rows[-1][0]},抓 {n} 個月,缺 {miss or '無'},最新 {rows[-1]}")
    if miss: sys.exit(1)

if __name__ == "__main__": main()
