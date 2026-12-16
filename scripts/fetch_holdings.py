"""步驟3: 每檔ETF持股明細 -> data/holdings/{id}.json
- MoneyDJ: 完整持股清單(名稱/千股/比例/空白/代號),每日更新頁 Basic0007B;沒有資料才退回每週頁 Basic0007a。期貨部位另存 fut
- --daily: 只更新 MoneyDJ 持股,台股 ETF 優先;已經是最新交易日的跳過
- Yahoo股市: 前十大(含代號)、產業/地區比重、資產配置、配息頻率、費用率、規模、追蹤指數、經理公司
可中斷續跑(今天抓過的跳過)。用法: python3 scripts/fetch_holdings.py [--only 0050,00878]
"""
import json, os, re, sys, time, datetime as dt, urllib.request
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__))); import net  # noqa: 帶 cookie 跟隨證交所轉址
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
TODAY = dt.date.today()
FREQ = {"Monthly": "月配", "Quarterly": "季配", "Semi-Annually": "半年配", "Semi-Annual": "半年配", "Annual": "年配", "SemiAnnually": "半年配", "Annually": "年配", "Yearly": "年配"}

def get(url):
    for a in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            if e.code == 404: return ""          # 該網站沒有這檔,不用重試
            print("   重試", a + 1, e); time.sleep(5 * (a + 1))
        except Exception as e:
            print("   重試", a + 1, e); time.sleep(5 * (a + 1))
    return ""

def grab(h, key):
    i = h.find('"' + key + '":')
    if i < 0: return None
    try: return json.JSONDecoder().raw_decode(h[i + len(key) + 3:])[0]
    except Exception: return None

def enclosing(h, key):
    i = h.find('"' + key + '"')
    if i < 0: return {}
    depth, j = 0, i
    while j > 0:
        j -= 1
        if h[j] == "}": depth += 1
        elif h[j] == "{":
            if depth == 0: break
            depth -= 1
    try: return json.JSONDecoder().raw_decode(h[j:])[0]
    except Exception: return {}

num = lambda s: float(s.replace(",", "")) if s and re.match(r"^-?[\d,.]+$", s.strip()) else None

_Y = f"(?:{TODAY.year}|{TODAY.year + 1})"
def is_fut(name, code):
    """期貨部位:代號 .TF、名稱有期貨/FUT,或沒有代號但帶合約年月(2027/03、202703;債券到期日寫成 05/15/2055 不會誤判)"""
    return code.endswith(".TF") or "期貨" in name or (not code and bool(re.search(rf"(?<![\d/]){_Y}/?(?:0[1-9]|1[0-2])(?![\d/])|\bFUT(?:MAR|JUN|SEP|DEC|\s|URES?\s+\d)", name)))
def moneydj(sid):
    """回傳 (持股, 日期, 期貨部位)"""
    strip = lambda s: re.sub(r"<[^>]+>", "", s).replace("&nbsp;", " ").replace("&amp;", "&").strip()
    h = get(f"https://www.moneydj.com/ETF/X/Basic/Basic0007B.xdjhtm?etfid={sid}.TW")
    full, fut = [], []
    for a, b, c in re.findall(r'<td class="col05">(.*?)</td>\s*<td class="col06">(.*?)</td>\s*<td class="col07">(.*?)</td>', h, re.S):
        a = strip(a); m = re.search(r"\(([^()\s]+\.[A-Z]{1,4})\)$", a); code = m.group(1) if m else ""; name = a[:m.start()].strip() if m else a
        w, sh = num(strip(b)), num(strip(c))
        if w is None: continue
        if is_fut(name, code): fut.append([name, w]); continue
        full.append([name, round(sh / 1000, 3) if sh else None, w, "", re.sub(r"\.TWO?$", "", code)])
    date = (re.findall(r"資料日期：([\d/]+)", h) or [""])[0]
    if full or fut: return full, date, fut
    full, date = moneydj_weekly(sid); return full, date, []

def keep_old(old, full, fut=()):
    """新抓到的是空的或少掉一大半 → 多半是來源暫時異常,保留舊資料"""
    n = len(old.get("full") or []); return bool(n) and ((not full and not fut) or (n >= 10 and len(full) < n * .4))

def load_old(path):
    try: return json.load(open(path))
    except Exception: return {}

def is_tw(e, old):
    R = [r for r in old.get("full") or [] if r[2]]; t = sum(r[2] for r in R)
    if t and any(len(r) > 4 and r[4] for r in R): return sum(r[2] for r in R if len(r) > 4 and re.match(r"^\d{4}$", r[4] or "")) / t >= .5
    return e.get("region") == "台股" and e.get("category") != "債券"

def daily(master, budget=900):
    """每日持股:台股 ETF 先抓;台股以最近交易日為準,海外晚一個交易日、一天只試一次"""
    from concurrent.futures import ThreadPoolExecutor
    tx = [r[0].replace("-", "/") for r in json.load(open(os.path.join(DATA, "taiex.json")))[-2:]]; J = []
    for e in master:
        path = os.path.join(DATA, "holdings", e["id"] + ".json"); old = load_old(path); d = old.get("fullDate") or ""
        if not d: continue                                   # 沒有持股資料的(下市、REITs)交給輪流更新
        tw = is_tw(e, old)
        if d >= tx[-1 if tw else 0] or (not tw and old.get("mdj") == TODAY.isoformat()): continue
        J.append((not tw, d, e["id"], path))
    J.sort(); t0 = time.time(); R = dict(new=0, same=0, bad=0, skip=0); print(f"每日持股:待更新 {len(J)} 檔(台股 {sum(not j[0] for j in J)})", flush=True)
    def one(j):
        if time.time() - t0 > budget: R["skip"] += 1; return
        try: full, date, fut = moneydj(j[2])
        except Exception as ex: R["bad"] += 1; print("  失敗", j[2], ex, flush=True); return
        old = load_old(j[3]); old["mdj"] = TODAY.isoformat(); k = "same"
        if keep_old(old, full, fut): k = "bad"; print("  保留舊資料", j[2], len(old.get("full") or []), "→", len(full), flush=True)
        elif date and date > (old.get("fullDate") or ""): old.update(full=full, fullDate=date, fut=fut); k = "new"
        R[k] += 1; json.dump(old, open(j[3], "w"), ensure_ascii=False, separators=(",", ":")); time.sleep(.6)
    with ThreadPoolExecutor(2) as P: list(P.map(one, J))
    print(f"每日持股完成:更新 {R['new']}、沒有更新的資料 {R['same']}、保留舊資料或失敗 {R['bad']}、時間到未處理 {R['skip']},{time.time() - t0:.0f} 秒")

def moneydj_weekly(sid):
    h = get(f"https://www.moneydj.com/ETF/X/Basic/Basic0007a.xdjhtm?etfid={sid}.TW")
    rows = re.findall(r'<td class="col05">(.*?)</td>\s*<td class="col06">(.*?)</td>\s*<td class="col07">(.*?)</td>\s*<td class="col08">(.*?)</td>', h, re.S)
    strip = lambda s: re.sub(r"<[^>]+>", "", s).strip()
    full = [[strip(a), num(strip(b)), num(strip(c)), strip(d)] for a, b, c, d in rows]
    date = (re.findall(r"資料日期：([\d/]+)", h) or [""])[0]
    return full, date

def yahoo(sid, market):
    h = get(f"https://tw.stock.yahoo.com/quote/{sid}.{'TWO' if market == '上櫃' else 'TW'}/holding")
    p = enclosing(h, "divCashFreq")
    ind = grab(h, "investIndustryWeights") or {}
    loc = lambda v: v.get("local") if isinstance(v, dict) else v
    return dict(
        top10=[[x.get("ticker", "").split(".")[0], x.get("name"), num(x.get("weighting"))] for x in (grab(h, "holdingDetail") or []) if isinstance(x, dict)],
        top10Date=((grab(h, "holdingDetail") or [{}])[0] or {}).get("date", ""),
        industry=[[x.get("name"), num(x.get("weighting"))] for x in (ind.get("detail") or []) if isinstance(x, dict)],
        asset={k: num(v) for k, v in (grab(h, "assetAllocation") or {}).items() if k != "date"},
        freqYahoo=FREQ.get(p.get("divCashFreq"), p.get("divCashFreq") or ""),
        fee=p.get("managementfee"), custodian=p.get("custodianfee"),
        aum=num(p.get("totalAssets") or ""), aumDate=p.get("totalAssetsDate"),
        benchmark=p.get("primaryProspectusBenchmark"), issuer=loc(p.get("providerCompanyName")),
        manager=loc(p.get("fundManagerName")), inception=p.get("inceptionDate"), style=p.get("category"),
        investRegion=loc(p.get("investRegion")), premium=(grab(h, "premiumDiscount") or {}).get("daily"))

def fetched(path):
    """上次抓取日期(讀檔內 fetched 欄位;雲端 git checkout 會把檔案修改時間全改成現在,不能用 mtime)"""
    try: return json.load(open(path)).get("fetched") or ""
    except Exception: return ""

def main():
    master = json.load(open(os.path.join(DATA, "etf_master.json")))
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1].split(","); master = [e for e in master if e["id"] in only]
    if "--daily" in sys.argv: return daily(master)
    if "--oldest" in sys.argv:      # 每日輪流:只更新最久沒更新的 N 檔(+指定的新ETF)
        n = int(sys.argv[sys.argv.index("--oldest") + 1])
        extra = sys.argv[sys.argv.index("--ids") + 1].split(",") if "--ids" in sys.argv else []
        mt = lambda e: fetched(os.path.join(DATA, "holdings", e["id"] + ".json"))
        master = [e for e in master if e["id"] in extra] + sorted([e for e in master if e["id"] not in extra], key=mt)[:n]
    ap = os.path.join(DATA, "aum_history.json")
    aum_hist = json.load(open(ap)) if os.path.exists(ap) else {}
    for n, e in enumerate(master, 1):
        path = os.path.join(DATA, "holdings", e["id"] + ".json")
        if fetched(path) == TODAY.isoformat():
            continue
        try:
            old = load_old(path); full, fdate, fut = old.get("full") or [], old.get("fullDate") or "", old.get("fut") or []
            if old.get("mdj") != TODAY.isoformat():          # 今天每日持股已經抓過的就沿用
                nf, nd, nu = moneydj(e["id"]); time.sleep(1)
                if not keep_old(old, nf, nu) and nd >= fdate: full, fdate, fut = nf, nd, nu
            y = yahoo(e["id"], e["market"]); time.sleep(1)
        except Exception as ex:          # 單檔出錯不中斷整批,下次再補
            print(f"[{n}/{len(master)}] {e['id']} 失敗: {ex}", flush=True); continue
        out = dict(id=e["id"], fetched=TODAY.isoformat(), mdj=TODAY.isoformat(), full=full, fullDate=fdate, fut=fut, **y)
        json.dump(out, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
        if y.get("aum"):            # 規模歷史:之後可畫規模成長趨勢
            hst = aum_hist.setdefault(e["id"], [])
            d = (y.get("aumDate") or TODAY.isoformat()).replace("/", "-")
            if not hst or hst[-1][0] != d: hst.append([d, y["aum"]])
            json.dump(aum_hist, open(ap, "w"), separators=(",", ":"))
        print(f"[{n}/{len(master)}] {e['id']} {e['name']} 完整{len(full)}檔 前十{len(y['top10'])} 產業{len(y['industry'])} 頻率:{y['freqYahoo']} 費用:{y['fee']}", flush=True)
    print("全部完成")

if __name__ == "__main__":
    main()
