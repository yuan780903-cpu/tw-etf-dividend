"""國內外盤勢快訊 -> data/news.json(只存標題、來源、時間、連結;內文請點原文)
來源:Yahoo 股市 RSS(台股、國際、ETF基金、研究報告)
"""
import json, os, re, sys, html, time, datetime as dt, urllib.request, urllib.parse, email.utils
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fetch_history as fh
FEEDS = {"tw": "tw-market", "intl": "intl-markets", "fund": "funds-news", "res": "research"}
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/124 Safari/537.36"}

def parse(xml):
    out = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        g = lambda t: (re.search(rf"<{t}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{t}>", it, re.S) or [None, ""])[1].strip()
        title, link, pub, desc = html.unescape(g("title")), g("link"), g("pubDate"), g("description")
        src = re.match(r"\s*\[([^\]]{1,20})\]", html.unescape(desc))
        try: ts = int(email.utils.parsedate_to_datetime(pub).timestamp())
        except Exception: ts = 0
        if title and link: out.append(dict(t=title, u=link, s=src.group(1) if src else "Yahoo股市", ts=ts))
    return out

# ---------- 🎤 名師觀點:Google 新聞搜尋投顧／分析師對台股後市的看法,從標題整理出 機構、看多看空、指數目標、看好類股 ----------
VQ = ["投顧董事長 台股 看好", "投顧 看好類股", "投顧 台股 上看", "名師 台股 後市", "分析師 台股 族群 看好", "投顧 台股 保守"]
SECT = ["AI", "CPO", "矽光子", "ABF", "PCB", "散熱", "伺服器", "CoWoS", "先進封裝", "記憶體", "IC設計", "半導體", "電源", "重電", "機器人", "金融", "壽險", "塑化", "傳產", "集團", "高股息", "航運", "鋼鐵", "生技", "營建", "電動車", "低軌衛星", "網通", "被動元件", "光通訊", "軍工", "觀光", "內需", "中小型", "作帳"]
KNOWN = re.compile(r"((?:第一金|中信|中國信託證券|富邦|統一|兆豐|台新|永豐|元大|凱基|群益|國泰|玉山|華南永昌|合庫|康和|福邦|宏遠|元富|國票|新光|摩根|高盛)(?:投顧|投信|證券)?|五大名師)")
ORG = re.compile(r"((?:第一金|中信|富邦|統一|兆豐|台新|永豐|元大|凱基|群益|國泰|玉山|華南|合庫|日盛|康和|福邦|宏遠|元富|國票|新光|華南永昌|摩根|高盛|大華)(?:投顧|投信|證券|期貨)?|[一-龥]{1,4}投顧|五大名師|名師|分析師|法人)")
BULL = re.compile(r"看好|上看|續強|反彈|補漲|上攻|挑戰|多頭|漲聲|樂觀|逢低|布局|大漲|攻|旺|飆|衝|拚|強彈|利多|可以買|必買|有守")
BEAR = re.compile(r"保守|修正|拉回|風險|空頭|謹慎|觀望|賣壓|跌破|泡沫|過熱|減碼|守不住|探底|反轉|小心|悶燒")

def gnews_url(link):
    """Google 新聞轉址 → 原文網址(先拿簽章,再呼叫 batchexecute)"""
    aid = link.split("/articles/")[1].split("?")[0]
    pg = urllib.request.urlopen(urllib.request.Request("https://news.google.com/rss/articles/" + aid, headers=UA), timeout=20).read().decode("utf-8", "ignore")
    sg, ts = re.search(r'data-n-a-sg="([^"]+)"', pg), re.search(r'data-n-a-ts="([^"]+)"', pg)
    if not (sg and ts): return None
    req = ["Fbv4je", '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],"%s",%s,"%s"]' % (aid, ts.group(1), sg.group(1))]
    r = urllib.request.urlopen(urllib.request.Request("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=("f.req=" + urllib.parse.quote(json.dumps([[req]]))).encode(),
        headers={**UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"}), timeout=20).read().decode("utf-8", "ignore")
    return json.loads(json.loads(r.split("\n\n")[1])[0][2])[1]
TITLES = "董事長|總經理|副總經理|執行副總|總座|董座|首席分析師|首席經濟學家|研究部主管|研究部副總|投資長|協理|經理|分析師|策略長"
PPL = re.compile(r"([一-龥]{2,8}(?:投顧|投信|證券|期貨|金控|銀行))\s*(" + TITLES + r")\s*([一-龥]{2,3})")
PPL2 = re.compile(r"(資深分析師|分析師|名師|操盤手|財經作家|投資達人|股市作家)\s*([一-龥]{2,3})(?=表示|指出|認為|說|分析|建議|提醒|強調|預估|看好|觀察|也|則|，|、)")
SURN = set("陳林黃張李王吳劉蔡楊許鄭謝郭洪曾邱廖賴周徐蘇葉莊呂江何蕭羅高潘簡朱鍾彭游詹胡施沈余趙盧梁顏柯孫魏翁戴范宋方鄧杜傅侯曹薛丁卓阮馬董温唐藍蔣石古紀姚連馮歐程湯黎田康姜白汪鄒尤巫鐘黃涂龔嚴韓袁金童陸夏柳凃邵錢伍倪溫于譚駱熊任甘秦顧毛章史官萬俞雷粘饒張闕凌崔尹孔辛武辜陶段龍韋葛池孟褚殷麥賀賈莫文管關向包丘梅華利裴樊房全佘左花留易喬岳郝聶祝鮑艾冉單閻覃郎樂戚桂胥卜")
ORGN = {"中國信託證券投顧": "中信投顧", "中信證券投顧": "中信投顧", "兆豐國際投顧": "兆豐投顧", "華南永昌投顧": "華南投顧"}
def norm_org(o):
    o = re.split(r"暨|兼|、|及|和|與", o)[-1]
    o = re.sub(r"^(綜合|另外|此外|同時|而|且|其中|包括|如|由|據|對此|不過|今年|明年|首席|經濟學家|總經理|董事長)+", "", o)
    return ORGN.get(o, o)
NOTNAME = re.compile(r"^(表示|指出|認為|今年|明年|台股|市場|建議|預估|分析|也說|則說|看好|強調|提醒|觀察|指|認|說)")
def people(text):
    out, seen = [], set()
    for m in PPL.finditer(text):
        nm = re.sub(r"(表|指|認|說|分|也|則|建|強|預|看|提|觀)$", "", m.group(3)) if len(m.group(3)) == 3 and m.group(3)[-1] in "表指認說分也則建強預看提觀" else m.group(3)
        org = norm_org(m.group(1))
        if len(nm) < 2 or NOTNAME.match(nm) or nm[0] not in SURN or len(org) < 3: continue
        k = nm
        if k not in seen: seen.add(k); out.append(dict(org=org, ttl=m.group(2).replace("總座", "總經理").replace("董座", "董事長"), name=nm))
    if not out:
        for m in PPL2.finditer(text):
            nm = m.group(2)
            if NOTNAME.match(nm) or nm in seen or nm[0] not in SURN: continue
            seen.add(nm); out.append(dict(org="", ttl=m.group(1), name=nm))
    return out[:6]
def article_people(link):
    try:
        u = gnews_url(link) if "news.google.com" in link else link
        if not u: return None, []
        a = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read().decode("utf-8", "ignore")
        t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", a, flags=re.S); t = html.unescape(re.sub(r"<[^>]+>", " ", t)); t = re.sub(r"\s+", " ", t)
        return u, people(t)
    except Exception as e:
        return None, []

def views():
    out, seen = [], set()
    for q in VQ:
        try:
            x = urllib.request.urlopen(urllib.request.Request("https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:7d") + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant", headers=UA), timeout=30).read().decode("utf-8", "ignore")
        except Exception as e: print("名師觀點搜尋失敗", q, e); continue
        for it in re.findall(r"<item>(.*?)</item>", x, re.S):
            g = lambda t: html.unescape((re.search(rf"<{t}>(.*?)</{t}>", it, re.S) or [None, ""])[1]).strip()
            t, link, pub, src = g("title"), g("link"), g("pubDate"), g("source")
            t = re.sub(r"\s+-\s+[^-]{1,20}$", "", t).strip()                       # 拿掉結尾「 - 媒體名」
            t = re.sub(r"\s*-\s*[^-\s]{1,10}$", "", t).strip()                     # 轉載常有第二層「- 股市爆料同學會」「- 日報」
            t = re.sub(r"^[0-9A-Z]{3,6}\s*\S{1,8}\s*-\s*", "", t)                   # 拿掉 CMoney 轉載的「TWA00 加權指數 - 」
            t = re.sub(r"\.{3}$|\s*\|.*$", "", t).strip()
            if not re.search(r"台股|大盤|加權|萬點|族群|類股|後市|選後", t): continue
            m = KNOWN.search(t) or ORG.search(t)
            if not m: continue
            key = re.sub(r"[^\w]", "", t)[:14]
            if key in seen: continue
            seen.add(key)
            try: ts = int(email.utils.parsedate_to_datetime(pub).timestamp())
            except Exception: ts = 0
            if ts < time.time() - 7 * 86400: continue      # 只收一週內(沒有日期的也不收)
            tgt = []
            for a, b, c in re.findall(r"(?:上看|挑戰|衝|上攻|測|站上|高點|迎|看)\s*(\d{1,2})(?:\.(\d))?\s*萬\s*(\d)?", t): tgt.append(int(a) * 10000 + int(b or c or 0) * 1000)
            tgt += [int(x) for x in re.findall(r"(?:上看|挑戰|衝|上攻|測|站上|高點|迎)\s*(\d{5})\s*點", t)] + [int(x) * 1000 for x in re.findall(r"(\d{2})\s*K", t)]
            tgt = [x for x in tgt if 20000 <= x <= 90000]
            secs = [x for x in SECT if x.lower() in t.lower()]
            b, r = len(BULL.findall(t)), len(BEAR.findall(t))
            org = "中信投顧" if "中國信託" in m.group(1) else m.group(1)
            out.append(dict(t=t, u=link, s=src or "Google 新聞", ts=ts, org=org, tgt=max(tgt) if tgt else None, sec=secs, tone=1 if b > r else -1 if r > b else 0))
    named = lambda v: 0 if re.search(r"投顧|投信|證券|名師", v["org"]) else 1     # 具名投顧、名師排前面
    out.sort(key=lambda v: (named(v), -v["ts"]))
    res = []
    for v in out[:45]:                               # 讀原文找出「單位＋職稱＋姓名」;找不到具體人名的不列(避免只寫「名師」「法人」)
        u, ppl = article_people(v["u"]); time.sleep(.4)
        ppl = [x for x in ppl if x["org"]]                                      # 一定要有確切單位名稱
        for x in ppl: x["org"] = re.sub(r"^.*的", "", x["org"]) or x["org"]      # 「萬點的摩爾投顧」→「摩爾投顧」
        if not ppl: continue
        if u: v["u"] = u
        hit = [x for x in ppl if x["org"] and (x["org"][:2] in v["t"])]          # 標題提到的單位排第一
        ppl = hit + [x for x in ppl if x not in hit]
        v["ppl"] = ppl; p0 = ppl[0]
        v["org"] = (p0["org"] + p0["ttl"] + " " + p0["name"]).strip() + (f" 等 {len(ppl)} 位" if len(ppl) > 1 else "")
        res.append(v)
    return res[:30]

def main():
    res = {}
    for k, cat in FEEDS.items():
        try:
            xml = urllib.request.urlopen(urllib.request.Request(f"https://tw.stock.yahoo.com/rss?category={cat}", headers=UA), timeout=30).read().decode("utf-8", "ignore")
            res[k] = parse(xml)[:40]
        except Exception as e:
            print("news", k, "失敗", e); res[k] = []
    try: vw = views()
    except Exception as e: vw = (json.load(open(os.path.join(fh.DATA, "news.json"))) or {}).get("views", []) if os.path.exists(os.path.join(fh.DATA, "news.json")) else []; print("名師觀點失敗,沿用上次", e)
    vw = [v for v in vw if v.get("ts", 0) >= time.time() - 7 * 86400]      # 沿用上次時也不能超過一週
    fh.save(os.path.join(fh.DATA, "news.json"), dict(updated=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), feeds=res, views=vw))
    print("名師觀點:", len(vw), "則")
    print("news.json:", "、".join(f"{k} {len(v)}" for k, v in res.items()))

if __name__ == "__main__":
    main()
