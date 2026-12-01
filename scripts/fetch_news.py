"""國內外盤勢快訊 -> data/news.json(只存標題、來源、時間、連結;內文請點原文)
來源:Yahoo 股市 RSS(台股、國際、ETF基金、研究報告)
"""
import json, os, re, sys, html, datetime as dt, urllib.request, urllib.parse, email.utils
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
    return out[:50]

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
    fh.save(os.path.join(fh.DATA, "news.json"), dict(updated=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), feeds=res, views=vw))
    print("名師觀點:", len(vw), "則")
    print("news.json:", "、".join(f"{k} {len(v)}" for k, v in res.items()))

if __name__ == "__main__":
    main()
