# -*- coding: utf-8 -*-
r"""
yubai_site.py -- 蘇菲餘白網站版型的唯一來源（C 版：雜誌底＋電影章節，2026-10-12 起）

負責：
  * 每一頁的 <head> 樣式、頁首、頁尾、動態腳本（theme_page）
  * 首頁 index.html 與文章列表 letters/index.html：每次從 letters/*.html 文章頁重新產生（build_indexes）
  * 文章主視覺自動轉 WebP（ensure_webp）
  * 機器可讀層：JSON-LD（文章 BlogPosting／首頁 WebSite+Organization／關於頁 AboutPage+Person，包在
    <!--yubai:ld--> 區塊內，theme_page 每次重產）與 llms.txt（render_llms_txt）
  * YouTube 短影片（2026-10-24 起）：資料只讀 data/videos.json；有對應文章的頁面嵌入影片＋VideoObject，
    另產影片總覽 videos.html 並確保它在 sitemap.xml 裡。改了 videos.json 要再跑一次 apply-theme

被誰呼叫：
  * weekly-linkedin-vocus\scripts\site_publish.py（每篇新文章上架）
  * 手動：python scripts\yubai_site.py apply-theme [--repo <站台 clone>]   # 全站重套版型＋JSON-LD＋llms.txt（可重複執行）
  * 手動：python scripts\yubai_site.py llms [--repo <站台 clone>]          # 只重產 llms.txt

改版型只改這支＋assets/yubai.css／yubai-home.css／yubai.js，不要回頭改各頁 HTML。
"""
from __future__ import annotations

import html
import json
import re
import sys
import urllib.parse
from datetime import date
from pathlib import Path

SITE_URL = "https://sophieyubai.com"
LINE_URL = "https://line.me/R/ti/p/@371arhqu"
YT_CHANNEL = "https://www.youtube.com/channel/UCq-gFBlAjGaeJ6UAzMXzuyw"
FB_PAGE = "https://www.facebook.com/sophieyubai"
IG_URL = "https://www.instagram.com/sophie.beautylab/"   # 2026-11-03 蘇菲同意加入（Google AI 摘要主要引用這個帳號）
THREADS_URL = "https://www.threads.com/@sophie.beautylab"
VOCUS_URL = "https://vocus.cc/salon/sophie-ceo-lab"
TIKTOK_URL = "https://www.tiktok.com/@.su773"
SOCIAL = [LINE_URL, YT_CHANNEL, FB_PAGE, IG_URL, THREADS_URL, VOCUS_URL, TIKTOK_URL]         # Organization／Person 的 sameAs 共用；Threads、方格子 2026-12-26 加（看過沒有本名），TikTok 名稱改成蘇菲餘白後同一天加
BRAND = "蘇菲餘白"
# 對外定位句：首頁、關於頁、llms.txt 三處用字完全一致（2026-10-20 協調員指定）；FB／YouTube 簡介第一句請貼同一句
POSITIONING = ("蘇菲餘白｜十年醫材＋醫美營運的業內人，教你看懂療程背後的儀器與帳。"
               "醫學中心護理師 5 年、心臟醫材 10 年、醫美營運總監。")   # 凱菲 2026-12-26 選的（審56）
ASSET_VER = "20261229a"
FOOTER_NOTE = "內容僅供衛教與消費判斷參考，不取代醫師診療或個別法律意見。"
# 文章列表的主題篩選鈕：（顯示文字, 關鍵字以 | 分隔，比對標題＋摘要）
CHIPS = [
    ("玻尿酸", "玻尿酸|填充|Filler|filler"),
    ("肉毒", "肉毒|Botox"),
    ("電波・音波", "電波|音波|鳳凰|海芙|Thermage|Ultherapy|Morpheus"),
    ("雷射・皮秒", "雷射|皮秒|斑|ILIB"),
    ("再生・膠原", "再生|PN|PRP|外泌體|膠原|舒顏萃|洢蓮絲|Profhilo|晶亮瓷|微晶瓷"),
    ("減重・GLP-1", "GLP|減重|瘦瘦針|體重|肥胖"),
    ("抗老・長壽", "抗老|長壽|老化|更年期|停經|荷爾蒙|骨質|疲勞"),
    ("手術・整形", "手術|隆乳|隆鼻|鼻|拉皮|整形|埋線|麻醉"),
    ("法規・消費", "法規|廣告|合約|預付|分期|消保|話術|價格|低價|個資|偷拍|病歷|同意書|規範"),
]

HOME_CARDS = 6            # 首頁「最新文章」除主打外再列幾篇
WEBP_MAX = 1600

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com" />'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />'
         '<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;1,400;1,500'
         '&amp;family=Noto+Sans+TC:wght@400;500;700&amp;family=Noto+Serif+TC:wght@500;700;900&amp;display=swap" rel="stylesheet" media="print" onload="this.media=&#39;all&#39;" />')
# 字型清單 200 KB，不擋畫面：先用手機內建字顯示，載好再換（2026-12-29 開工單 1-357）

esc = lambda s: html.escape(s, quote=True)  # noqa: E731

# 右下角浮動「領必問清單」：全站每頁都有，跟著捲動（放在 footer 內，重套版型時一起換掉，不會重複）
LINE_FAB = ('<a class="y-line-fab" href="' + LINE_URL + '" rel="noopener" aria-label="加入蘇菲餘白官方 LINE">'
            '<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="currentColor" d="M24 5C12.1 5 2.5 12.8 2.5 22.4c0 8.6 7.6 15.8 17.9 17.2.7.2 1.7.5 1.9 1.1.2.6.1 1.4.1 1.9l-.3 1.8c-.1.6-.4 2.2 1.9 1.2 2.3-1 12.3-7.3 16.8-12.4 3.1-3.4 4.6-6.9 4.6-10.8C45.5 12.8 35.9 5 24 5z"/>'
            '<text x="24" y="26.6" text-anchor="middle" font-size="10" font-weight="700" font-family="Arial, Helvetica, sans-serif" fill="#06C755">LINE</text></svg>'
            '<span>領必問清單</span></a>')


# ---------------------------------------------------------------- 共用區塊

# Google「最愛」按鈕（2026-12-02 凱菲看過示意圖說照做）：官方做法＝頁首載入一行、要放的地方一個標籤；
# 按鈕上的字由 Google 照讀者語言給。官方文件 developers.google.com/search/docs/appearance/favorites
FAV_SCRIPT = '<script async src="https://news.google.com/swg/js/v1/publisher.js"></script>'
FAV_ROW = ('<div class="y-fav"><span>想在 Google 搜尋優先看到蘇菲餘白？</span>'
           '<div google-add-preferred-source-btn data-lang="zh-TW"></div></div>')
FAV_RE = re.compile(r"\s*<!--yubai:fav-->.*?<!--/yubai:fav-->", re.S)


def head_block(p: str, home: bool = False) -> str:
    css = (f'<link rel="stylesheet" href="{p}assets/yubai.css?v={ASSET_VER}" />'
           f'<link rel="stylesheet" href="{p}assets/yubai-home.css?v={HOME_VER}" />' if home else
           f'<link rel="stylesheet" href="{p}assets/styles-v2.css?v=20260503-2" />'
           f'<link rel="stylesheet" href="{p}assets/yubai.css?v={ASSET_VER}" />')
    icons = (f'<meta name="theme-color" content="#7b2f3b" />'
             f'<link rel="icon" href="{p}favicon.ico" sizes="any" />'
             f'<link rel="icon" type="image/png" href="{p}assets/icon-512.png" />'
             f'<link rel="apple-touch-icon" href="{p}assets/apple-touch-icon.png" />'
             f'<link rel="manifest" href="{p}site.webmanifest" />')
    return f"<!--yubai:head-->\n    {icons}\n    {FONTS}\n    {css}\n    {FAV_SCRIPT}\n    <!--/yubai:head-->"


def header_block(p: str) -> str:
    # 手機版（≤900px、有 JS）：連結收進「選單」，LINE 鈕留在頁首；統一指向 canonical 根目錄（./ 或 ../）與 letters/，不連 index.html
    home_href = p if p else "./"
    return (f'<header class="site-header" aria-label="主要導覽">\n'
            f'      <a class="brand" href="{home_href}" aria-label="回到首頁">{BRAND}</a>\n'
            f'      <div class="y-head-r"><nav id="y-nav"><a class="m-hide" href="{p}about.html">關於</a><a href="{p}treatments.html">療程主題</a>'
            f'<a href="{p}letters/">文章</a><a class="m-hide" href="{p}videos.html">影片</a>'
            f'<a class="m-hide" href="{p}faq.html">FAQ</a>'
            f'<a class="m-hide" href="{p}consult.html">諮詢</a></nav>'
            f'<button class="y-menu-btn" type="button" aria-expanded="false" aria-controls="y-nav">選單</button>'
            f'<a class="nav-cta" href="{LINE_URL}" rel="noopener">領必問清單</a></div>\n'
            f'    </header>')


def footer_block(p: str) -> str:
    return (f'<footer class="site-footer y-footer">\n'
            f'      <p class="footer-brand">{BRAND}</p>\n'
            f'      <nav class="footer-nav" aria-label="網站導覽"><a href="{p}about.html">關於</a><a href="{p}treatments.html">療程主題</a>'
            f'<a href="{p}letters/">文章</a><a href="{p}videos.html">影片</a><a href="{p}faq.html">FAQ</a>'
            f'<a href="{p}consult.html">諮詢</a><a href="{p}picks.html">私藏清單</a></nav>\n'
            f'      <p class="footer-links"><a href="{LINE_URL}" rel="noopener">官方 LINE</a>'
            f'<a href="{YT_CHANNEL}" rel="noopener">YouTube</a><a href="{FB_PAGE}" rel="noopener">Facebook</a>'
            f'<a href="{IG_URL}" rel="noopener">Instagram</a>'
            f'<a href="{p}feed.xml">RSS</a>'
            f'<a href="{p}about.html#editorial-policy">編輯原則</a>'
            f'<a href="{p}privacy.html">隱私政策</a></p>\n'
            f'      <p class="fine">{BRAND}｜{FOOTER_NOTE}</p>\n'
            f'      {LINE_FAB}\n'
            f'    </footer>')


# 2026-12-08 統一訪客統計與泛流量再行銷：由 data/analytics.json 集中控管（支援 Cloudflare Web Analytics、GA4、Clarity、Meta Pixel、Google Ads）
CF_BEACON_SRC = "https://static.cloudflareinsights.com/beacon.min.js"
ANALYTICS_RE = re.compile(r"\s*<!--yubai:analytics-->.*?<!--/yubai:analytics-->", re.S)
CF_TOKEN_RE = re.compile(r"[0-9A-Za-z]{20,64}")
GA4_RE = re.compile(r"G-[A-Z0-9]{6,20}")
GADS_RE = re.compile(r"AW-[0-9]{6,20}")
CLARITY_RE = re.compile(r"[0-9A-Za-z]{6,20}")
META_PIXEL_RE = re.compile(r"[0-9]{8,20}")
_ANALYTICS_REPO = Path(__file__).resolve().parent.parent   # 指令列給了 --repo 時在 __main__ 換掉


def _load_analytics_cfg(repo: Path) -> dict:
    f = repo / "data" / "analytics.json"
    if not f.exists():
        return {}
    data = json.loads(f.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _raw_cf_token(repo: Path) -> str:
    """data/analytics.json 原樣的 cf_beacon_token；檔案不在回空字串，壞掉的 JSON 丟 ValueError。"""
    data = _load_analytics_cfg(repo)
    return str(data.get("cf_beacon_token") or "").strip()


def analytics_block(repo: Path | None = None) -> str:
    """全站統計與再行銷代碼；依 data/analytics.json 填寫的 ID 自動組裝，皆空回空字串。"""
    try:
        cfg = _load_analytics_cfg(repo or _ANALYTICS_REPO)
    except ValueError:
        return ""
    parts = []
    cf = str(cfg.get("cf_beacon_token") or "").strip()
    if CF_TOKEN_RE.fullmatch(cf):
        parts.append(f'<script defer src="{CF_BEACON_SRC}" data-cf-beacon=\'{{"token": "{cf}"}}\'></script>')
    ga4 = str(cfg.get("ga4_id") or "").strip()
    gads = str(cfg.get("gads_id") or "").strip()
    gtag_ids = [x for x in (ga4 if GA4_RE.fullmatch(ga4) else "", gads if GADS_RE.fullmatch(gads) else "") if x]
    if gtag_ids:
        primary = gtag_ids[0]
        cfgs = "".join(f"gtag('config','{x}');" for x in gtag_ids)
        parts.append(
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={primary}"></script>'
            f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}"
            f"gtag('js',new Date());{cfgs}</script>"
        )
    clarity = str(cfg.get("clarity_id") or "").strip()
    if CLARITY_RE.fullmatch(clarity):
        parts.append(
            f"<script>(function(c,l,a,r,i,t,y){{c[a]=c[a]||function(){{(c[a].q=c[a].q||[]).push(arguments)}};"
            f"t=l.createElement(r);t.async=1;t.src='https://www.clarity.ms/tag/'+i;"
            f"y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);}})"
            f"(window,document,'clarity','script','{clarity}');</script>"
        )
    pixel = str(cfg.get("meta_pixel_id") or "").strip()
    if META_PIXEL_RE.fullmatch(pixel):
        parts.append(
            f"<script>!function(f,b,e,v,n,t,s){{if(f.fbq)return;n=f.fbq=function(){{n.callMethod?"
            f"n.callMethod.apply(n,arguments):n.queue.push(arguments)}};if(!f._fbq)f._fbq=n;n.push=n;"
            f"n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;"
            f"s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}}"
            f"(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');"
            f"fbq('init','{pixel}');fbq('track','PageView');</script>"
        )
    if not parts:
        return ""
    return "<!--yubai:analytics-->" + "\n    ".join(parts) + "<!--/yubai:analytics-->"


def ensure_analytics(text: str, block: str) -> str:
    """不經過 theme_page／build_indexes 的頁（好物清單等）：統計代碼補上、換新或拿掉；重跑結果不變。"""
    if '<header class="site-header"' not in text:
        return text
    found = ANALYTICS_RE.findall(text)
    if block and len(found) == 1 and found[0].strip() == block:
        return text
    text = ANALYTICS_RE.sub("", text)
    if not block:
        return text
    m = re.search(r'<script src="[^"]*assets/yubai\.js[^"]*" defer></script>', text)
    if m:
        return text[:m.end()] + "\n    " + block + text[m.end():]
    return text.replace("</body>", f"    {block}\n  </body>", 1)


# ---------------------------------------------------------------- 網站地圖帶圖片標記（2026-12-16 凱菲看過試作點頭）

IMG_NS = "http://www.google.com/schemas/sitemap-image/1.1"
_SM_IMG_RE = re.compile(r"[ \t]*<image:image>.*?</image:image>[ \t]*(?:\r?\n)?", re.S)


def page_images(text: str, loc: str) -> list[str]:
    """這一頁正文裡自己網站的圖（絕對網址）。延伸閱讀的小圖、圖示、LINE 圖不算。"""
    m = re.search(r"<main\b.*?</main>", text, re.S)
    t = m.group(0) if m else text
    t = re.sub(r'<(section|aside|div|nav)\b[^>]*class="[^"]*(?:y-related|letter-cta|y-author)[^"]*".*?</\1>', "", t, flags=re.S)
    out = []
    for tag in re.findall(r"<img\b[^>]*>", t):
        s = re.search(r'\bsrc="([^"]+)"', tag)
        if not s or s.group(1).startswith("data:"):
            continue
        u = urllib.parse.urljoin(loc, html.unescape(s.group(1))).split("?")[0].split("#")[0]
        if u.startswith(SITE_URL + "/") and not re.search(r"favicon|apple-touch|icon-512|/line/", u) and u not in out:
            out.append(u)
    return out


def image_sitemap(text: str, repo: Path, extra: dict[str, str] | None = None) -> str:
    """把每一頁的圖寫進網站地圖（可重複執行，結果不變）。extra＝{相對路徑: 還沒寫進硬碟的頁面內容}。頁面不在就不動那一筆。"""
    nl = "\r\n" if "\r\n" in text else "\n"
    text = _SM_IMG_RE.sub("", text)
    if "xmlns:image=" not in text:
        text = re.sub(r"<urlset\b([^>]*)>", lambda m: f'<urlset{m.group(1)} xmlns:image="{IMG_NS}">', text, count=1)

    def add(m: re.Match) -> str:
        loc = html.unescape(m.group(1).strip())
        if not loc.startswith(SITE_URL + "/"):
            return m.group(0)
        rel = loc[len(SITE_URL) + 1:]
        rel = rel + "index.html" if rel == "" or rel.endswith("/") else rel
        page = (extra or {}).get(rel)
        if page is None:
            f = repo / rel
            if not f.is_file():
                return m.group(0)
            page = f.read_text(encoding="utf-8")
        tags = "".join(f"<image:image><image:loc>{html.escape(urllib.parse.quote(u, safe=':/%'))}</image:loc></image:image>{nl}"
                       for u in page_images(page, loc))
        body = m.group(0)[:-len("</url>")].rstrip(" \t")
        if not tags:
            return body + "</url>" if body != m.group(0)[:-len("</url>")] and not body.endswith("\n") else m.group(0)
        return body + ("" if body.endswith("\n") else nl) + tags + "</url>"
    return re.sub(r"<url>\s*<loc>([^<]+)</loc>(?:(?!</url>).)*?</url>", add, text, flags=re.S)


def script_block(p: str) -> str:
    a = analytics_block()
    return f'<script src="{p}assets/yubai.js?v={ASSET_VER}" defer></script>' + (f"\n    {a}" if a else "")


# ---------------------------------------------------------------- 機器可讀層：JSON-LD

LD_RE = re.compile(r"\s*<!--yubai:ld-->.*?<!--/yubai:ld-->", re.S)
LOGO_URL = SITE_URL + "/assets/icon-512.png"
ABOUT_URL = SITE_URL + "/about.html"
AUTHOR_NAME = "蘇菲"
PERSON_ID = ABOUT_URL + "#sophie"
# 只能用 about.html 已經寫出來的事實；不加頭銜、年資、學歷、真名
ABOUT_PERSON_DESC = (POSITIONING + "蘇菲的內容來自醫療、護理、醫療器材銷售與醫美營運現場的長期觀察，"
                     "把醫美療程原理、諮詢流程、常見話術、風險與預算拆開，讓消費者知道下一步該問什麼。")
SITE_DESC = "醫美判斷力與療程諮詢筆記：整理醫美療程、抗老選擇、診所諮詢與消費判斷。"


def _org() -> dict:
    return {"@type": "Organization", "name": BRAND, "url": SITE_URL + "/", "logo": LOGO_URL}


def _person_ref() -> dict:
    return {"@type": "Person", "@id": PERSON_ID, "name": AUTHOR_NAME, "alternateName": BRAND, "url": ABOUT_URL}


def ld_block(objs: list[dict]) -> str:
    """把 JSON-LD 物件包進 <!--yubai:ld--> 標記區塊（小於符號一律轉 unicode 跳脫，不可能提早結束 script 標籤）。"""
    scripts = []
    for o in objs:
        js = json.dumps({"@context": "https://schema.org", **o}, ensure_ascii=False, separators=(",", ":"))
        scripts.append(f'<script type="application/ld+json">{js.replace("<", chr(92) + "u003c")}</script>')
    return "<!--yubai:ld-->\n    " + "\n    ".join(scripts) + "\n    <!--/yubai:ld-->"


def home_ld() -> str:
    return ld_block([
        {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/", "inLanguage": "zh-Hant",
         "description": SITE_DESC, "publisher": _org(),
         "potentialAction": {
             "@type": "SearchAction",
             "target": {"@type": "EntryPoint", "urlTemplate": f"{SITE_URL}/letters/?q={{search_term_string}}"},
             "query-input": "required name=search_term_string",
         }},
        {**_org(), "description": POSITIONING, "sameAs": SOCIAL},
    ])


def _meta_content(text: str, attr: str, name: str) -> str:
    m = re.search(r'<meta\s+' + attr + r'="' + re.escape(name) + r'"\s+content="([^"]*)"', text)
    return html.unescape(m.group(1)).strip() if m else ""


_SITEMAP_CACHE: dict = {}


def _sitemap_lastmod(site_root: Path, url: str) -> str:
    sm = site_root / "sitemap.xml"
    if not sm.exists():
        return ""
    key = (str(sm), sm.stat().st_mtime_ns)
    if key not in _SITEMAP_CACHE:
        t = sm.read_text(encoding="utf-8")
        _SITEMAP_CACHE.clear()
        _SITEMAP_CACHE[key] = dict(re.findall(r"<loc>([^<]*)</loc>\s*<lastmod>([^<]*)</lastmod>", t))
    return _SITEMAP_CACHE[key].get(url, "")


def article_ld(text: str, page_path: Path, site_root: Path) -> list[dict]:
    meta = article_meta(page_path.name, text, site_root)
    if not meta:
        return []
    url = f"{SITE_URL}/letters/{page_path.name}"
    headline = meta["title"] or re.sub(r"[｜|]\s*" + BRAND + r"\s*$", "", _meta_content(text, "property", "og:title"))
    obj = {"@type": "BlogPosting", "headline": headline}
    desc = _meta_content(text, "name", "description")
    if desc:
        obj["description"] = desc
    abstract = answer_text(text)
    if abstract:
        obj["abstract"] = abstract
    # 日期只用頁面自己已有的（article:published_time／檔名日期／頁面顯示日期＝article_meta 同一套）；
    # 都沒有就不放 datePublished，dateModified 退而用 sitemap.xml 的 lastmod，再沒有就整個不放，不編
    pub = meta["date"]
    mod = _meta_content(text, "property", "article:modified_time")[:10]
    lm = _sitemap_lastmod(site_root, url)
    if pub:
        obj["datePublished"] = ld_datetime(pub)
        best_mod = max((d for d in (pub, mod, lm) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or "")), default=pub)
        obj["dateModified"] = ld_datetime(best_mod)
    else:
        best_mod = max((d for d in (mod, lm) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or "")), default="")
        if best_mod:
            obj["dateModified"] = ld_datetime(best_mod)
    img = _meta_content(text, "property", "og:image")
    if img:
        obj["image"] = img if img.startswith("http") else f"{SITE_URL}/{img.lstrip('./')}"
    obj.update({"inLanguage": "zh-Hant", "mainEntityOfPage": {"@type": "WebPage", "@id": url}, "url": url,
                "author": _person_ref(), "publisher": _org()})
    cid = meta.get("col")
    if cid not in COLUMN_PAGES:
        return [obj]
    # 2026-11-04 蘇菲：GEO／AEO 要樹枝狀。文章標出屬於哪個欄目主幹，首頁 → 欄目 → 文章一條路徑
    hub = f"{SITE_URL}/{COLUMN_PAGES[cid][0]}"
    obj["isPartOf"] = {"@type": "CollectionPage", "@id": hub, "url": hub, "name": col_name(cid)}
    return [obj, {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
        {"@type": "ListItem", "position": 2, "name": col_name(cid), "item": hub},
        {"@type": "ListItem", "position": 3, "name": headline, "item": url}]}]


# FAQPage（2026-11-03 蘇菲「我通通都要做」，取代 10/20「不加 FAQPage schema」）：
# 文章「常見問題」小節的每個 H3（問）＋緊接的第一段 <p>（答）→ schema.org FAQPage；沒有問答小節就不加。
# 答案只取第一段：問答之後的結語段落不算答案。文字去標籤、去 HTML 實體，不改內容。
FAQ_SEC_RE = re.compile(r"<h2\b[^>]*>\s*常見問題\s*</h2>(.*?)(?=<h2\b|</article\b|</main\b|$)", re.S)
FAQ_QA_RE = re.compile(r"<h3\b[^>]*>(.*?)</h3>\s*<p\b[^>]*>(.*?)</p>", re.S)


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def faq_ld(text: str, url: str) -> list[dict]:
    m = FAQ_SEC_RE.search(text)
    if not m:
        return []
    qa = []
    for q, a in FAQ_QA_RE.findall(m.group(1)):
        q, a = _plain(q), _plain(a)
        if q and a:
            qa.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
    if not qa:
        return []
    return [{"@type": "FAQPage", "@id": url + "#faq", "url": url, "inLanguage": "zh-Hant", "mainEntity": qa}]


def about_ld(text: str) -> list[dict]:
    desc = _meta_content(text, "name", "description")
    page = {"@type": "AboutPage", "name": "關於蘇菲", "url": ABOUT_URL, "inLanguage": "zh-Hant",
            "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
            "mainEntity": {"@id": PERSON_ID}}
    if desc:
        page["description"] = desc
    person = {"@type": "Person", "@id": PERSON_ID, "name": AUTHOR_NAME, "alternateName": BRAND, "url": ABOUT_URL,
              "image": f"{SITE_URL}/assets/sophie-lib/formal-seated.jpg",
              "description": ABOUT_PERSON_DESC,
              "knowsAbout": ["自費醫美判斷", "光電電波音波療程", "微整形注射與風險評估", "GLP-1 體重管理衛教", "醫療器材法規與診所營運"],
              "sameAs": SOCIAL}
    return [page, person, {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
        {"@type": "ListItem", "position": 2, "name": "關於蘇菲", "item": ABOUT_URL},
    ]}]


TOPIC_FAQ_SEC_RE = re.compile(r"<h2\b[^>]*>\s*FAQ\s*</h2>(.*?)(?=<h2\b|<section\b|</article\b|</main\b|$)", re.S | re.I)
TOPIC_FAQ_QA_RE = re.compile(r"<p[^>]*>\s*<strong>(.*?)</strong>\s*</p>\s*<p[^>]*>(.*?)</p>", re.S)
FAQ_PAGE_QA_RE = re.compile(r"<article\b[^>]*>\s*<h2[^>]*>(.*?)</h2>\s*<p[^>]*>(.*?)</p>\s*</article>", re.S)


def topic_ld(text: str, page_path: Path, root: Path) -> list[dict]:
    rel = f"topics/{page_path.name}"
    url = f"{SITE_URL}/{rel}"
    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
    headline = _plain(h1_m.group(1)) if h1_m else page_path.stem
    desc = _meta_content(text, "name", "description")
    img = _meta_content(text, "property", "og:image")
    label = next((l for l, f, _ in TOPIC_PAGES if f == rel), headline)
    page_obj: dict = {
        "@type": "MedicalWebPage",
        "name": headline,
        "headline": headline,
        "url": url,
        "inLanguage": "zh-Hant",
        "about": {"@type": "MedicalTherapy", "name": label},
        "author": _person_ref(),
        "publisher": _org(),
        "isPartOf": {"@type": "CollectionPage", "name": f"療程主題｜{BRAND}", "url": f"{SITE_URL}/treatments.html"},
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
    }
    if desc:
        page_obj["description"] = desc
    if img:
        page_obj["image"] = img
    pub = _meta_content(text, "property", "article:published_time")[:10]
    if pub:
        page_obj["datePublished"] = ld_datetime(pub)
    lm = _sitemap_lastmod(root, url)
    if lm:
        page_obj["dateModified"] = ld_datetime(lm)
    objs: list[dict] = [
        page_obj,
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "療程主題", "item": f"{SITE_URL}/treatments.html"},
            {"@type": "ListItem", "position": 3, "name": label, "item": url},
        ]},
    ]
    fm = TOPIC_FAQ_SEC_RE.search(text)
    if fm:
        qa = []
        for q, a in TOPIC_FAQ_QA_RE.findall(fm.group(1)):
            q, a = _plain(q), _plain(a)
            if q and a:
                qa.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
        if qa:
            objs.append({"@type": "FAQPage", "@id": url + "#faq", "url": url, "inLanguage": "zh-Hant", "mainEntity": qa})
    return objs


def faq_page_ld(text: str) -> list[dict]:
    url = f"{SITE_URL}/faq.html"
    qa = []
    for q, a in FAQ_PAGE_QA_RE.findall(text):
        q, a = _plain(q), _plain(a)
        if q and a:
            qa.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
    objs: list[dict] = []
    if qa:
        objs.append({"@type": "FAQPage", "@id": url + "#faq", "url": url, "name": f"常見問題｜{BRAND}", "inLanguage": "zh-Hant", "mainEntity": qa})
    objs.append({"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
        {"@type": "ListItem", "position": 2, "name": "常見問題", "item": url},
    ]})
    return objs


def treatments_ld(text: str) -> list[dict]:
    url = f"{SITE_URL}/treatments.html"
    desc = _meta_content(text, "name", "description") or PAGE_DESC["treatments.html"]
    items = [
        {"@type": "ListItem", "position": k + 1, "name": label, "url": f"{SITE_URL}/{rel}"}
        for k, (label, rel, _) in enumerate(TOPIC_PAGES)
    ]
    return [
        {"@type": "CollectionPage", "name": f"療程主題｜{BRAND}", "url": url, "inLanguage": "zh-Hant",
         "description": desc, "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": items}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "療程主題", "item": url},
        ]},
    ]


def consult_ld(text: str) -> list[dict]:
    url = f"{SITE_URL}/consult.html"
    desc = _meta_content(text, "name", "description") or PAGE_DESC["consult.html"]
    return [
        {"@type": "WebPage", "name": f"諮詢整理｜{BRAND}", "url": url, "inLanguage": "zh-Hant",
         "description": desc, "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
         "mainEntity": {
             "@type": "Service",
             "name": "醫美諮詢前問題整理",
             "serviceType": "非醫療診斷之衛教與諮詢問題整理",
             "provider": _org(),
             "areaServed": "TW",
             "url": url,
             "description": desc,
         }},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "諮詢整理", "item": url},
        ]},
    ]


def help_ld(text: str) -> list[dict]:
    url = f"{SITE_URL}/help.html"
    desc = _meta_content(text, "name", "description") or PAGE_DESC["help.html"]
    return [
        {"@type": "WebPage", "name": f"醫美爭議與勞資協助｜{BRAND}", "url": url, "inLanguage": "zh-Hant",
         "description": desc, "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
         "author": _person_ref(), "publisher": _org()},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "出事後先做這幾件事", "item": url},
        ]},
    ]


def ld_for_page(text: str, page_path: Path) -> str:
    """回傳該頁該有的 <!--yubai:ld--> 區塊（全站所有核心頁、主題頁、文章頁皆覆蓋）。"""
    parent = page_path.parent
    in_sub = parent.name in ("letters", "topics")
    root = parent.parent if in_sub else parent
    if not in_sub:
        if page_path.name == "about.html":
            return ld_block(about_ld(text))
        if page_path.name == "faq.html":
            return ld_block(faq_page_ld(text))
        if page_path.name == "treatments.html":
            return ld_block(treatments_ld(text))
        if page_path.name == "consult.html":
            return ld_block(consult_ld(text))
        if page_path.name == "help.html":
            return ld_block(help_ld(text))
    if parent.name == "topics" and page_path.suffix == ".html":
        return ld_block(topic_ld(text, page_path, root))
    if parent.name == "letters" and re.match(r"\d{3}", page_path.name):
        objs = article_ld(text, page_path, root)
        if objs:
            objs += faq_ld(text, f"{SITE_URL}/letters/{page_path.name}")   # 2026-11-03：問答小節 → FAQPage
            objs += [video_ld(v) for v in videos_for(root, f"letters/{page_path.name}")]
        return ld_block(objs) if objs else ""
    return ""


# ---------------------------------------------------------------- 圖片

def ensure_webp(src: Path) -> Path | None:
    """png/jpg 旁邊產生同名 .webp（長邊 ≤1600）；已存在且較新就沿用。沒有 Pillow 就回 None。"""
    if src.suffix.lower() == ".webp":
        return src if src.exists() else None
    if src.suffix.lower() not in (".png", ".jpg", ".jpeg") or not src.exists():
        return None
    dest = src.with_suffix(".webp")
    if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
        return dest
    try:
        from PIL import Image
    except ImportError:
        return None
    # 2026-10-26：webp 長邊超過 WEBP_MAX＝刻意做的高解析版（Retina 用，AI 放大過），不准被 jpg 縮小版蓋掉
    # （git pull 後檔案時間會亂，不能只靠 mtime 判斷）
    if dest.exists():
        with Image.open(dest) as cur:
            if max(cur.size) > WEBP_MAX:
                return dest
    im = Image.open(src).convert("RGB")
    im.thumbnail((WEBP_MAX, WEBP_MAX))
    im.save(dest, "WEBP", quality=80, method=6)
    return dest


IMG_RE = re.compile(r'(<img\b[^>]*?\bsrc=")([^"]+)(")')


_IMG_DIM_CACHE: dict[str, tuple[int, int] | None] = {}


def _img_size(path: Path) -> tuple[int, int] | None:
    key = str(path)
    if key in _IMG_DIM_CACHE:
        return _IMG_DIM_CACHE[key]
    if not path.exists():
        _IMG_DIM_CACHE[key] = None
        return None
    try:
        from PIL import Image
        with Image.open(path) as im:
            sz = (int(im.size[0]), int(im.size[1]))
    except Exception:
        sz = None
    _IMG_DIM_CACHE[key] = sz
    return sz


def ensure_img_attrs(text: str, page_dir: Path, fallback_alt: str = "") -> str:
    """為站內圖片補齊真實 width/height（消除 CLS），並為缺少 alt 的非裝飾圖補上語意 alt（不破壞 <img src=" 前綴）。"""
    def repl(m: re.Match) -> str:
        tag = m.group(0)
        src_m = re.search(r'\b(?:data-)?src="([^"]+)"', tag)
        if not src_m:
            return tag
        src = src_m.group(1)
        out = tag
        # 1) 若為空 alt 且非明確標記為裝飾圖（aria-hidden="true"）且提供 fallback_alt，補上語意 alt
        if fallback_alt and 'aria-hidden="true"' not in out:
            if re.search(r'\balt=""', out):
                out = re.sub(r'\balt=""', f'alt="{esc(fallback_alt)}"', out, count=1)
            elif not re.search(r'\balt=', out):
                out = re.sub(r'\s*/?>$', lambda e: f' alt="{esc(fallback_alt)}"{e.group(0)}', out, count=1)
        # 2) 站內本機圖片若缺 width 或 height，寫入真實像素尺寸於尾端（不影響 <img src=" 的順序）
        if not src.startswith(("http:", "https:", "data:")) and (not re.search(r'\bwidth=', out) or not re.search(r'\bheight=', out)):
            target = (page_dir / urllib.parse.unquote(src.split("?")[0])).resolve()
            sz = _img_size(target)
            if sz:
                w, h = sz
                add = ""
                if not re.search(r'\bwidth=', out):
                    add += f' width="{w}"'
                if not re.search(r'\bheight=', out):
                    add += f' height="{h}"'
                out = re.sub(r'\s*/?>$', lambda e: f'{add}{e.group(0)}', out, count=1)
        return out
    return re.sub(r"<img\b[^>]*>", repl, text)


LAZY_CLIP_RE = re.compile(r'<video autoplay muted loop playsinline preload="metadata" poster="([^"]+)"')
HERO_IMG_RE = re.compile(r'(<figure class="letter-portrait[^"]*">\s*<img )(?![^>]*fetchpriority=)([^>]*?)(\s*/?>)')


def fast_media(text: str, page_dir: Path, make: bool) -> str:
    """文章頁載入順序：主圖最先載；文章裡的循環動畫快捲到才載（yubai.js 補上封面圖和播放），封面圖換成 webp。
    2026-12-29 開工單 1-357：手機慢網路主圖要 7 秒才出現，因為 1.3 MB 的動畫封面 png 和影片一開頁就一起搶網路。可重複執行，結果不變。"""
    def video(m: re.Match) -> str:
        src = m.group(1)
        if not src.startswith(("http:", "https:", "data:")):
            target = (page_dir / urllib.parse.unquote(src.split("?")[0])).resolve()
            if make:
                ensure_webp(target)
            if target.with_suffix(".webp").exists():
                src = re.sub(r"\.(png|jpe?g)$", ".webp", src, flags=re.I)
        return f'<video data-lazy muted loop playsinline preload="none" data-poster="{src}"'
    return HERO_IMG_RE.sub(r'\1\2 fetchpriority="high"\3', LAZY_CLIP_RE.sub(video, text), count=1)


def label_tables(text: str) -> str:
    """文章表格每一格記上自己的欄名（data-l），手機上才能把一列變成一張卡片（樣式在 yubai.css）。
    手機版把表格改成區塊排版，瀏覽器會忘記它是表格，所以補 role，螢幕報讀照樣唸得出第幾列第幾欄。可重複執行，結果不變。"""
    def one(m: re.Match) -> str:
        t = re.sub(r' (?:data-l="[^"]*"|role="(?:table|rowgroup|row|columnheader|cell)")', "", m.group(0))
        head = re.search(r"<thead\b.*?</thead>", t, re.S)
        if not head:
            return t
        names = [_plain(x) for x in re.findall(r"<th\b[^>]*>(.*?)</th>", head.group(0), re.S)]

        def row(r: re.Match) -> str:
            n = iter(range(99))

            def cell(c: re.Match) -> str:
                i = next(n)
                lab = f' data-l="{esc(names[i])}"' if 0 < i < len(names) and "colspan" not in c.group(1) else ""
                return f'<td{c.group(1)} role="cell"{lab}>'
            return re.sub(r"<td\b([^>]*)>", cell, r.group(0))
        t = re.sub(r"<tr\b.*?</tr>", row, t, flags=re.S)
        for a, b in (("table", "table"), ("thead", "rowgroup"), ("tbody", "rowgroup"), ("tr", "row"), ("th", "columnheader")):
            t = re.sub(rf"<{a}(?=[\s>])", f'<{a} role="{b}"', t)
        return t
    m = re.search(r'<article class="letter-body">.*?</article>', text, re.S)
    if not m:
        return text
    return text[:m.start()] + re.sub(r"<table\b.*?</table>", one, m.group(0), flags=re.S) + text[m.end():]


def swap_webp(text: str, page_dir: Path, make: bool) -> str:
    def repl(m: re.Match) -> str:
        src = m.group(2)
        if src.startswith(("http:", "https:", "data:")) or not re.search(r"\.(png|jpe?g)$", src, re.I):
            return m.group(0)
        target = (page_dir / urllib.parse.unquote(src)).resolve()
        webp = target.with_suffix(".webp")
        if make:
            ensure_webp(target)
        if webp.exists():
            return m.group(1) + re.sub(r"\.(png|jpe?g)$", ".webp", src, flags=re.I) + m.group(3)
        return m.group(0)
    return IMG_RE.sub(repl, text)


# ---------------------------------------------------------------- 套版型

def theme_page(text: str, p: str, page_path: Path | None = None, make_webp: bool = False,
               metas: list[dict] | None = None) -> str:
    """把任一頁換成新版型（可重複執行，結果不變）。沒有 site-header 的頁（轉址頁）原樣返回。"""
    if '<header class="site-header"' not in text:
        return text
    # head：拿掉舊樣式連結與上次套的區塊，再放新的
    text = re.sub(r"\s*<!--yubai:head-->.*?<!--/yubai:head-->", "", text, flags=re.S)
    text = re.sub(r'\s*<link rel="stylesheet" href="[^"]*assets/styles(?:-v2)?\.css[^"]*"\s*/?>', "", text)
    text = text.replace("</head>", f"    {head_block(p)}\n  </head>", 1)
    # 頁首、頁尾
    text = re.sub(r'<header class="site-header".*?</header>', lambda _: header_block(p), text, count=1, flags=re.S)
    text = re.sub(r'<footer class="site-footer.*?</footer>', lambda _: footer_block(p), text, count=1, flags=re.S)
    # 動態腳本
    text = re.sub(r'\s*<script src="[^"]*assets/yubai\.js[^"]*" defer></script>', "", text)
    text = ANALYTICS_RE.sub("", text)
    text = text.replace("</body>", f"    {script_block(p)}\n  </body>", 1)
    # 文章／主題頁有電影感頁首：頁首透明
    dark = 'class="letter-masthead' in text

    def body_tag(m: re.Match) -> str:
        cls = re.search(r'class="([^"]*)"', m.group(0))
        classes = [c for c in (cls.group(1).split() if cls else []) if c != "y-dark-top"]
        if dark:
            classes.append("y-dark-top")
        return f'<body class="{" ".join(classes)}">' if classes else "<body>"
    text = re.sub(r"<body[^>]*>", body_tag, text, count=1)
    text = FAV_RE.sub("", text)
    if page_path is not None and page_path.name == "about.html" and page_path.parent.name != "letters":
        i = text.rfind("</main>")
        if i != -1:
            text = (text[:i] + '<!--yubai:fav--><section class="section"><div class="section-inner">'
                    + FAV_ROW + "</div></section><!--/yubai:fav-->\n    " + text[i:])
    if page_path is not None:
        # 統一站內舊連結指向 canonical 根路徑（./、../、letters/），消除 index.html 權重分散
        text = re.sub(r'href="(\./|\.\./)index\.html"', r'href="\1"', text)
        text = re.sub(r'href="(\.\./)?letters/index\.html"', r'href="\1letters/"', text)
        text = label_tables(text)
        text = swap_webp(text, page_path.parent, make_webp)
        text = fast_media(text, page_path.parent, make_webp)
        text = absolute_og(text, page_path)
        text = enhance_page(text, page_path, metas)
        h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        fb_alt = _plain(h1_m.group(1)) if h1_m else BRAND
        text = ensure_img_attrs(text, page_path.parent, fallback_alt=fb_alt)
        # 機器可讀層：先拿掉上次的區塊再放新的（og:image 已是絕對網址之後才產，才抓得到正確圖址）
        text = LD_RE.sub("", text)
        block = ld_for_page(text, page_path)
        if block:
            text = text.replace("</head>", f"    {block}\n  </head>", 1)
    return text


def absolute_og(text: str, page_path: Path) -> str:
    """og:image 用相對路徑時，社群爬蟲抓不到縮圖：一律改成絕對網址。"""
    def repl(m: re.Match) -> str:
        src = m.group(2)
        if src.startswith(("http:", "https:")):
            return m.group(0)
        site_root = page_path.parent if page_path.parent.name not in ("letters", "topics") else page_path.parent.parent
        rel = (page_path.parent / src).resolve().relative_to(site_root.resolve()).as_posix()
        return m.group(1) + f"{SITE_URL}/{rel}" + m.group(3)
    return re.sub(r'(<meta property="og:image" content=")([^"]+)(")', repl, text)


# ---------------------------------------------------------------- 文章資料

def _strip(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


# ---------------------------------------------------------------- 縮圖取景點（2026-11-16 蘇菲：「把文章的縮圖全部都切頭的東西優化完成」）
# 文章頁主視覺有帶 object-position 時照用（人工調過的不動）；沒帶時用人臉偵測算卡片縮圖的取景點：
# 頭頂到下巴整個進框，頭頂上方留一點空。垂直以 3:2 卡片算（首頁卡片、文章列表的主力比例）、水平以最窄的 1:1 卡片算，
# 比它高的卡片框（4:3、1:1）同一個取景點一定也裝得下。
# 結果快取在網站 repo 外（site-publish/thumb_focus_cache.json，不進版控），同一張圖只算一次；
# 偵測不到臉、沒有 OpenCV 或模型檔都回空字串＝維持 CSS 預設（50% 25%），絕不讓上架失敗。
_HERE = Path(__file__).resolve()
FOCUS_CACHE = Path(__import__("os").environ.get("YUBAI_FOCUS_CACHE") or (_HERE.parents[2] / "thumb_focus_cache.json"))
FACE_MODEL = Path(__import__("os").environ.get("YUBAI_FACE_MODEL") or
                  (_HERE.parents[3] / "tools" / "autoedit" / "models" / "face" / "face_detection_yunet_2023mar.onnx"))
FOCUS_V_ASPECT = 3 / 2     # 卡片主力比例（首頁主打與卡片、文章列表；其他卡片都等於或高於 3:2）
FOCUS_H_ASPECT = 1.0       # 最窄的卡片（文章列表的清單模式 1:1）
_FOCUS_MEM: dict | None = None
_FACE_DET = None
_FOCUS_WARNED = False


def focus_unavailable() -> str:
    """臉部偵測用不了的原因（空字串＝可用）；check 與上架 log 都會印，避免縮圖悄悄退回預設取景"""
    try:
        import cv2  # noqa: F401
    except ImportError:
        return "缺 OpenCV（cv2）"
    if not FACE_MODEL.exists():
        return f"缺臉部模型 {FACE_MODEL}"
    return ""


def _focus_store() -> dict:
    global _FOCUS_MEM
    if _FOCUS_MEM is None:
        try:
            raw = json.loads(FOCUS_CACHE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        # 快取只存臉框（偵測最花時間）；取景規則改了照樣用，不必重跑偵測。舊格式（取景字串）丟掉重算
        _FOCUS_MEM = {k: v for k, v in raw.items() if isinstance(v, dict) and "f" in v}
    return _FOCUS_MEM


def _detect_faces(path: Path):
    """回傳 (圖寬, 圖高, [(x, y, w, h, score), ...])；偵測不了回 None"""
    global _FACE_DET, _FOCUS_WARNED
    why = focus_unavailable()
    if why:
        if not _FOCUS_WARNED:
            _FOCUS_WARNED = True
            print(f"[focus] 臉部偵測停用（{why}）：新文章縮圖改用預設取景，可能切到頭", file=sys.stderr)
        return None
    import cv2
    import numpy as np
    img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    H, W = img.shape[:2]
    k = min(1.0, 960 / max(W, H))
    small = cv2.resize(img, (round(W * k), round(H * k))) if k < 1 else img
    if _FACE_DET is None:
        _FACE_DET = cv2.FaceDetectorYN.create(str(FACE_MODEL), "", (320, 320), 0.8, 0.3, 5000)
    _FACE_DET.setInputSize((small.shape[1], small.shape[0]))
    _, faces = _FACE_DET.detect(small)
    out = []
    for f in (faces if faces is not None else []):
        x, y, w, h, sc = float(f[0]) / k, float(f[1]) / k, float(f[2]) / k, float(f[3]) / k, float(f[14])
        if sc >= 0.8 and w >= 0.04 * W:
            out.append((x, y, w, h, sc))
    return W, H, out


def focus_from_faces(W: int, H: int, faces: list) -> str:
    """臉框 → 'X% Y%'（object-position）。沒有臉回空字串。
    規則（2026-11-16 逐張比對 128 張後定案）：
    1. 只看夠大的臉（≥ 最大那張的 25%），背景海報、遠處路人不算。
    2. 以「頭頂最高的那個人」為準：切頭一定是從上面切，最高的頭保住了，其他人的頭也在框內。
    3. 整顆頭（頭髮到下巴）放得進 3:2 卡片：頭頂上方留 4% 空間；放不下但臉放得下（近拍大頭照）：
       下巴以臉框底再多 4% 臉高為準、只留 2% 框高，其餘全給頭頂（11/16 線上讀回：舊規則 21 張頭髮貼齊上緣）；
       臉本身就比框大（特寫）：眼睛放在框高 45%。
    4. 水平以最窄的 1:1 卡片算，對準主臉（面積×信心²最大）。"""
    if not faces:
        return ""
    big = max(f[2] * f[3] for f in faces)
    cred = [f for f in faces if f[2] * f[3] >= 0.25 * big]
    main = max(cred, key=lambda f: f[2] * f[3] * f[4] ** 2)
    t = min(cred, key=lambda f: f[1] - 0.5 * f[3])
    y, h = t[1], t[3]
    head_top, chin, eyes = y - 0.5 * h, y + 1.08 * h, y + 0.42 * h
    V = min(H, W / FOCUS_V_ASPECT)                         # 卡片看得到的高度（原圖像素）
    if H - V < 1:
        py = 50.0
    else:
        m = 0.04 * V
        if chin - head_top + 2 * m <= V:
            s = head_top - m
        elif chin - y + 2 * m <= V:
            s = max(head_top - m, y + 1.04 * h + 0.02 * V - V)
        else:
            s = eyes - 0.45 * V
        py = max(0.0, min(H - V, s)) / (H - V) * 100
    U = min(W, H * FOCUS_H_ASPECT)                         # 1:1 卡片看得到的寬度
    if W - U < 1:
        px = 50.0
    else:
        px = max(0.0, min(W - U, main[0] + main[2] / 2 - U / 2)) / (W - U) * 100
    return f"{round(px)}% {round(py)}%"


def auto_focus(repo: Path, img_rel: str | None) -> str:
    """文章卡片縮圖的取景點（快取）。img_rel＝網址編碼過的 repo 相對路徑。"""
    if not img_rel:
        return ""
    path = repo / urllib.parse.unquote(img_rel)
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    import hashlib
    key = f"{urllib.parse.unquote(img_rel)}|{hashlib.sha1(data).hexdigest()[:16]}"
    store = _focus_store()
    det = store.get(key)
    if det is None:
        try:
            raw = _detect_faces(path)
        except Exception as e:   # 偵測出任何錯都不能讓上架失敗：維持 CSS 預設，不寫快取
            print(f"[focus] {img_rel} 偵測失敗：{e}", file=sys.stderr)
            return ""
        if raw is None:          # 沒有 OpenCV／模型：不寫快取，下次有環境再算
            return ""
        det = {"w": raw[0], "h": raw[1], "f": [list(f) for f in raw[2]]}
        store[key] = det
        try:
            FOCUS_CACHE.write_text(json.dumps(store, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        except OSError:
            pass
    return focus_from_faces(det["w"], det["h"], [tuple(f) for f in det["f"]])


def article_meta(name: str, text: str, repo: Path) -> dict | None:
    m = re.match(r"^(\d{3})", name)
    h1 = re.search(r"<h1>(.*?)</h1>", text, re.S)
    if not m or not h1 or name == "index.html":
        return None
    desc = DESC_RE.search(text)
    date = re.search(r'<meta property="article:published_time" content="(\d{4}-\d{2}-\d{2})', text)
    if not date:
        d2 = re.search(r"(20\d{2})(\d{2})(\d{2})\.html$", name) or re.search(
            r'<span>(20\d{2})\.(\d{2})\.(\d{2})</span>', text)
        date_s = f"{d2.group(1)}-{d2.group(2)}-{d2.group(3)}" if d2 else ""
    else:
        date_s = date.group(1)
    main = text[text.find("<main"):] if "<main" in text else text
    img = re.search(r'<figure class="letter-portrait">\s*<img src="([^"]+)"', main) or re.search(
        r'<img src="([^"]+)"', main)
    img_rel = None
    # 封面取景點：文章主視覺 <img> 帶 style="object-position:X% Y%" 時，卡片縮圖跟著用（頭部偏上的直式照片才不會被切頭）
    fo = re.search(r'<figure class="letter-portrait[^"]*">\s*<img [^>]*?style="object-position:\s*(\d{1,3}% \d{1,3}%)', main)
    if img:
        target = (repo / "letters" / urllib.parse.unquote(img.group(1))).resolve()
        webp = target.with_suffix(".webp")
        use = webp if webp.exists() else target
        try:
            img_rel = urllib.parse.quote(use.relative_to(repo.resolve()).as_posix())
        except ValueError:
            img_rel = None
    title = _strip(h1.group(1))
    body = _strip(_body_region(text))
    cats = _score_cats(title, body)
    col = _column_of(title, body)
    if img_rel is None:
        og = _meta_content(text, "property", "og:image")
        cand = og[len(SITE_URL) + 1:] if og.startswith(SITE_URL + "/") else ""
        if not (cand and (repo / urllib.parse.unquote(cand)).exists()):
            cand = f"assets/{fallback_img(m.group(1))}.jpg"
        target = repo / urllib.parse.unquote(cand)
        webp = target.with_suffix(".webp")
        img_rel = urllib.parse.quote((webp if webp.exists() else target).relative_to(repo).as_posix())
    return {
        "file": name, "issue": m.group(1), "title": title,
        "desc": html.unescape(desc.group(1)) if desc else "", "date": date_s, "img": img_rel,
        "focus": fo.group(1) if fo else auto_focus(repo, img_rel),
        "answer": answer_text(text),
        "tags": _tags_of(text), "cats": cats, "col": col,
    }


_META_CACHE: dict = {}


def collect(repo: Path, extra: dict[str, str] | None = None) -> list[dict]:
    metas = []
    for f in (repo / "letters").glob("*.html"):
        if extra and f.name in extra:
            continue
        st = f.stat()
        key = (str(f), st.st_mtime_ns, st.st_size)
        if key not in _META_CACHE:
            _META_CACHE[key] = article_meta(f.name, f.read_text(encoding="utf-8"), repo)
        if _META_CACHE[key]:
            metas.append(_META_CACHE[key])
    for k, v in (extra or {}).items():
        if a := article_meta(k, v, repo):
            metas.append(a)
    metas.sort(key=lambda a: (a["issue"], a["date"], a["file"]), reverse=True)
    return metas


# ---------------------------------------------------------------- 文章列表

def focus_attr(a: dict) -> str:
    return f' style="object-position:{a["focus"]}"' if a.get("focus") else ""


def render_letters_index(metas: list[dict]) -> str:
    cards = []
    for a in metas:
        img = (f'<figure><img src="../{a["img"]}"{focus_attr(a)} alt="{esc(a["title"])}" loading="lazy" decoding="async" /></figure>'
               if a["img"] else "")
        date = a["date"].replace("-", ".")
        cards.append(
            f'            <article class="letter-item y-card">\n'
            f'              <a href="./{a["file"]}" aria-label="閱讀 {esc(a["title"])}">{img}\n'
            f'                <p class="y-meta">No.{a["issue"]}{" · " + date if date else ""}</p>'
            f'<h3>{html.escape(a["title"], quote=False)}</h3><p class="y-dek">{html.escape(a["desc"], quote=False)}</p>\n'
            f'              </a>\n'
            f'            </article>')
    n = len(metas)
    chips = '<button type="button" data-k="" aria-pressed="true">全部</button>' + "".join(
        f'<button type="button" data-k="{esc(k)}" aria-pressed="false">{label}</button>' for label, k in CHIPS)
    page_url = f"{SITE_URL}/letters/"
    desc = "蘇菲餘白文章庫：每篇只拆一個醫美判斷題，從療程、預算、風險到診所話術，幫你把問題問對。"
    og_img = f"{SITE_URL}/assets/sophie-lib/consult-listen-cup.jpg"
    ld = ld_block([
        {"@type": "CollectionPage", "name": f"《{BRAND}》文章｜醫美判斷力筆記", "url": page_url,
         "inLanguage": "zh-Hant", "description": desc,
         "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
         "author": _person_ref(),
         "mainEntity": {"@type": "ItemList", "numberOfItems": n, "itemListElement": [
             {"@type": "ListItem", "position": k + 1, "url": f"{SITE_URL}/letters/{a['file']}", "name": a["title"]}
             for k, a in enumerate(metas[:30])]}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "文章", "item": page_url},
        ]},
    ])
    return f"""<!doctype html>
<html lang="zh-Hant">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>《蘇菲餘白》文章｜醫美判斷力筆記</title>
    <meta name="description" content="{esc(desc)}" />
    <meta property="og:site_name" content="{BRAND}" />
    <meta property="og:locale" content="zh_TW" />
    <meta property="og:title" content="《蘇菲餘白》文章｜醫美判斷力筆記" />
    <meta property="og:description" content="{esc(desc)}" />
    <meta property="og:type" content="website" />
    <meta property="og:url" content="{page_url}" />
    <meta property="og:image" content="{og_img}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="《蘇菲餘白》文章｜醫美判斷力筆記" />
    <meta name="twitter:description" content="{esc(desc)}" />
    <meta name="twitter:image" content="{og_img}" />
    <link rel="canonical" href="{page_url}" />
    <link rel="alternate" type="application/rss+xml" title="{BRAND}" href="../feed.xml" />
    {head_block("../")}
    {ld}
  </head>
  <body class="y-dark-top">
    {header_block("../")}
    <main>
      <section class="letter-masthead">
        <div class="section-inner letter-masthead-grid">
          <div>
            <p class="eyebrow">Sophie Yubai Journal</p>
            <h1>《蘇菲餘白》</h1>
            <p class="letter-dek">寫給醫美消費者的判斷力文章。每篇只拆一個問題：療程、預算、風險、診所話術，或進諮詢室前該問出口的那句話。</p>
            <div class="hero-actions">
              <a class="button primary" href="{LINE_URL}" rel="noopener">免費領必問清單</a>
              <a class="button secondary" href="#letters">看全部 {n} 篇</a>
            </div>
          </div>
          <figure class="letter-portrait y-hide-m"><img src="../assets/sophie-lib/consult-listen-cup.webp" alt="蘇菲端著咖啡，坐在諮詢室裡聽諮詢者說話" /></figure>
        </div>
      </section>

      <section id="letters" class="section">
        <div class="section-inner">
          <div class="letters-heading">
            <h2>已發佈文章</h2>
            <p>共 {n} 篇，由新到舊排列。慢慢讀，<span class="nowrap">把醫美選擇從焦慮裡拿回來。</span></p>
          </div>
          <div class="y-toolbar">
            <label class="y-search"><span class="sr-only">搜尋文章</span><input type="search" placeholder="搜尋：玻尿酸、電波、價格…" autocomplete="off" /></label>
            <div class="y-chips" role="group" aria-label="主題篩選">{chips}</div>
            <div class="y-view" role="group" aria-label="版面"><button type="button" data-view="list" aria-pressed="false">小圖</button><button type="button" data-view="grid" aria-pressed="false">大圖</button></div>
            <p class="y-count" aria-live="polite"></p>
          </div>
          <div class="letter-list y-cards">
{chr(10).join(cards)}
          </div>
        </div>
      </section>
    </main>
    {footer_block("../")}
    {script_block("../")}
  </body>
</html>
"""


# ---------------------------------------------------------------- 首頁
# 2026-11-24 首頁 A 版「留白肖像」（蘇菲 11/24 選定）：首屏左文字、右邊大照片由下往上揭幕輪播，照片下的字卡同步換經歷；
# 首屏正下方是「療程地圖」：上排五個最常被問的療程，下排三個欄目的全部分類與篇數（點了跳到欄目頁那一段）。
# 樣式 assets/yubai-home.css、動態 assets/yubai-home.js＋assets/vendor/gsap（只有首頁載入，版本號 HOME_VER，不必重套全站）。

HOME_VER = "20261208a"

TOPICS = [  # 編號、標題、一句話、圖、連結、對應 7 問第 2 題的標籤、圖說
    ("01", "鳳凰電波", "會緊，跟會拉不是同一件事。", "t-rf", "topics/thermage.html", "質地", "蘇菲手拿電波手把"),
    ("02", "音波拉提", "先問自己是鬆、凹、脂肪，還是骨架。", "t-hifu", "topics/ultherapy.html", "支撐", "蘇菲雙手各拿一支音波儀器手把"),
    ("03", "玻尿酸填充", "臉不是牆壁，哪裡凹補哪裡，常是變腫的開始。", "t-ha", "topics/hyaluronic-acid.html", "容量", "蘇菲輕觸自己的臉頰"),
    ("04", "肉毒桿菌", "不是把表情關掉，是讓太用力的肌肉小聲一點。", "t-botox", "topics/botox.html", "肌肉動態", "蘇菲指著臉部肌肉模型"),
    ("05", "水光與膚質", "都叫水光，成分、層次與目的可能差很多。", "t-skin", "topics/skinbooster.html", "質地", "蘇菲拿著一瓶保養精華"),
]
VIDEOS = [  # 沒有 data/videos.json 時才用的本機短片
    ("v1", "四十歲一到臉就得送修？"),
    ("v2", "展示品很軟，放進去就一定自然？"),
    ("v3", "拉提還沒做，先被叫去減重？"),
    ("v4", "想要小臉，別連飽滿都刪掉"),
]
QUESTIONS = [
    "我真正想改善的是皮膚、輪廓、比例，還是疲態？",
    "這個療程改善的是質地、支撐、容量，還是肌肉動態？",
    "如果效果不如預期，有沒有修正或等待方案？",
    "恢復期、風險與術後照護，我真的能配合嗎？",
]
FLOATS = [(8, 0, -10), (9, -3, -12), (8.5, -5, -9), (9.5, -2, -12), (8, -6, -10)]   # 每張卡各自的漂浮節奏（秒、起點、幅度 px）
# 首屏 A 版的 4 張照片：檔名、取景點（臉的位置）、替代文字、照片下字卡的那段經歷（{n}＝文章篇數）
HERO_A = [("ha-1", "50% 18%", "蘇菲站在窗邊微笑", "前醫學中心護理師 5 年"),
          ("ha-2", "45% 20%", "蘇菲與心臟醫材專業背景形象照", "心臟醫材 10 年"),
          ("ha-3", "55% 24%", "蘇菲於諮詢室檢視醫美療程資料", "醫美診所營運總監"),
          ("ha-4", "52% 22%", "蘇菲餘白醫美判斷力作者形象照", "{n} 篇醫美判斷長文")]


def home_atlas(metas: list[dict]) -> str:
    """療程地圖下排：三個欄目各自的分類與篇數，點了跳到欄目頁那一段（錨點見 HUB_IDS）。沒有分類的欄目改列最新幾篇。"""
    cols = []
    for k, (cid, (rel, eyebrow, _img, _intro)) in enumerate(COLUMN_PAGES.items()):
        mine = [a for a in metas if a["col"] == cid]
        if HUB_GROUPS.get(cid):
            cnt: dict[str, int] = {}
            for a in mine:
                g = _hub_group(cid, a)
                cnt[g] = cnt.get(g, 0) + 1
            labels = [l for l, _ in HUB_GROUPS[cid]] + ["更多文章"]
            items = "".join(f'<li><a href="{rel}#{HUB_IDS.get(l, "more")}"><span>{html.escape(l, quote=False)}</span><b>{cnt[l]}</b></a></li>'
                            for l in labels if cnt.get(l))
        else:
            items = "".join(f'<li><a href="letters/{a["file"]}"><span>{html.escape(a["title"], quote=False)}</span></a></li>'
                            for a in mine[:4])
        cols.append(f'<article class="atlas-col reveal" style="--d:{k * 90}ms">'
                    f'<p class="atlas-k">{eyebrow}</p>'
                    f'<h4><a href="{rel}">{html.escape(col_name(cid), quote=False)}</a></h4>'
                    f'<ul>{items}</ul>'
                    f'<a class="atlas-all" href="{rel}">看這個欄目的 {len(mine)} 篇 →</a></article>')
    return '<div class="atlas">' + "".join(cols) + "</div>"


def render_home(metas: list[dict], shorts: list[dict] | None = None) -> str:
    h = lambda k: f"assets/home/{k}.webp"  # noqa: E731
    n = len(metas)
    feat, rest = (metas[0], metas[1:1 + HOME_CARDS]) if metas else (None, [])

    def jimg(a):
        return f'<figure><img src="{a["img"]}"{focus_attr(a)} alt="{esc(a["title"])}" loading="lazy" decoding="async" /></figure>' if a["img"] else "<figure></figure>"

    def fl(i):
        dur, dl, amp = FLOATS[i % len(FLOATS)]
        return f'<div class="fl" style="--dur:{dur}s;--delay:{dl}s;--amp:{amp}px">'

    feature = ""
    if feat:
        feature = (f'<a class="feature reveal" href="letters/{feat["file"]}">\n        {jimg(feat)}\n'
                   f'        <div class="feature-body">\n'
                   f'          <p class="meta">No.{feat["issue"]} · {feat["date"].replace("-", ".")} · 最新</p>\n'
                   f'          <h3>{html.escape(feat["title"], quote=False)}</h3>\n'
                   f'          <span class="more">閱讀全文</span>\n        </div>\n      </a>')
    cards = "\n        ".join(
        f'<a class="card reveal" style="--d:{(i % 3) * 80}ms" href="letters/{a["file"]}">\n'
        f'          {jimg(a)}\n          <p class="meta">No.{a["issue"]} · {a["date"].replace("-", ".")}</p>\n'
        f'          <h3>{html.escape(a["title"], quote=False)}</h3>\n        </a>' for i, a in enumerate(rest))
    # 第一張直接載入（最大內容）；其餘三張放 data-src，第一張載完 yubai-home.js 才換上，不跟首屏搶頻寬
    slides = "\n            ".join(
        (f'<img src="{h(k)}" alt="{alt}" style="object-position:{pos}" data-cap="{cap.format(n=n)}" fetchpriority="high" decoding="async" />' if i == 0 else
         f'<img data-src="{h(k)}" alt="{alt}" style="object-position:{pos}" data-cap="{cap.format(n=n)}" decoding="async" />')
        for i, (k, pos, alt, cap) in enumerate(HERO_A))
    title = "".join(f'<span class="ha-c" aria-hidden="true">{c}</span>' for c in BRAND)
    topics = "\n        ".join(
        f'<li class="reveal" style="--d:{i * 80}ms">{fl(i)}\n'
        f'          <a class="tcard" href="{href}">\n'
        f'            <div class="thumb"><img src="{h(k)}" alt="{alt}" width="675" height="1200" loading="lazy" decoding="async" /></div>\n'
        f'            <div class="meta"><span class="num">{num}</span><span class="chip">{chip}</span></div>\n'
        f'            <h3>{t}</h3><p>{d}</p><span class="more">看判斷重點 →</span>\n          </a></div></li>'
        for i, (num, t, d, k, href, chip, alt) in enumerate(TOPICS))
    # 影片：蘇菲本人口播的 YouTube Shorts（data/videos.json，新到舊 4 支）；點了才在原地載入播放器
    if shorts:
        vids = "\n        ".join(
            f'<li class="reveal" style="--d:{i * 70}ms">{fl(i + 1)}<div class="vcard"><div class="vthumb">{yt_player(v)}</div>'
            f'<span>{html.escape(v["title"], quote=False)}</span></div></div></li>'
            for i, v in enumerate([x for x in _videos_sorted(shorts) if not x.get("wide")][:4]))      # 首頁四格是直式的框，橫式長片不放
    else:
        vids = "\n        ".join(
            f'<li class="reveal" style="--d:{i * 70}ms">{fl(i + 1)}<div class="vcard"><div class="vthumb">'
            f'<button class="video" type="button" data-src="assets/video/{k}.mp4" aria-label="播放：{t}">'
            f'<img src="{h(k + "-poster")}" alt="" loading="lazy" /></button></div><span>{t}</span></div></div></li>'
            for i, (k, t) in enumerate(VIDEOS))
    qs = "\n            ".join(
        f'<li><label><input type="checkbox" /><span class="box" aria-hidden="true"></span><span><b>Q{i + 1}</b>{q}</span></label></li>'
        for i, q in enumerate(QUESTIONS))

    return f"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<title>蘇菲餘白｜醫美判斷力與療程諮詢筆記</title>
<meta name="description" content="蘇菲餘白整理醫美療程、抗老選擇、診所諮詢與消費判斷。用 15 年醫療與醫美營運經驗，把複雜療程變成問得出口的問題。" />
<meta property="og:site_name" content="{BRAND}" />
<meta property="og:locale" content="zh_TW" />
<meta property="og:title" content="蘇菲餘白｜醫美判斷力與療程諮詢筆記" />
<meta property="og:description" content="做醫美前，先把療程、預算、風險與診所話術看懂。" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{SITE_URL}/" />
<meta property="og:image" content="{SITE_URL}/assets/og/sophieyubai-share.jpg" />
<meta property="og:image:width" content="1200" />
<meta property="og:image:height" content="630" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="蘇菲餘白｜醫美判斷力與療程諮詢筆記" />
<meta name="twitter:description" content="做醫美前，先把療程、預算、風險與診所話術看懂。" />
<meta name="twitter:image" content="{SITE_URL}/assets/og/sophieyubai-share.jpg" />
<link rel="canonical" href="{SITE_URL}/" />
<link rel="alternate" type="application/rss+xml" title="{BRAND}" href="feed.xml" />
<link rel="sitemap" type="application/xml" href="sitemap.xml" />
{head_block("", home=True)}
<script>(function(){{var d=document.documentElement;if(matchMedia("(prefers-reduced-motion: reduce)").matches)return;try{{if(localStorage.getItem("yubai-motion")==="paused")return}}catch(e){{}}d.classList.add("ha-pre")}})();</script>
{home_ld()}
</head>
<body class="home">
{header_block("")}

<main>
  <section class="hero hero-a" aria-labelledby="hero-t">
    <div class="par ha-ghost" data-depth="-0.08" data-mx="18" aria-hidden="true">餘白</div>
    <div class="hwrap ha-grid">
      <div class="ha-text">
        <p class="eyebrow ha-in">Aesthetic Judgment Notes</p>
        <h1 id="hero-t" class="ha-title" aria-label="{BRAND}"><span class="sr-only">{BRAND}</span>{title}</h1>
        <p class="hero-line ha-in"><span>不是叫你跟風變美，</span><span>而是先看懂療程、預算、風險與診所現場邏輯。</span></p>
        <div class="cta-row ha-in">
          <a class="btn btn-p" href="consult.html">整理我的諮詢問題 <span class="arr" aria-hidden="true">→</span></a>
          <a class="btn btn-s" href="#topics">認識療程主題</a>
        </div>
        <ul class="ha-creds ha-in">
          <li><b><span class="ha-n" data-to="15">15</span><small>年</small></b><span>醫療、心臟醫材、醫美營運</span></li>
          <li><b><span class="ha-n" data-to="{n}">{n}</span><small>篇</small></b><span>醫美判斷長文</span></li>
          <li><b class="word">不取代診療</b><span>只幫你把問題問對</span></li>
        </ul>
      </div>
      <div class="par ha-par" data-depth="0.04" data-mx="-12">
        <div class="ha-frame">
            {slides}
          <p class="ha-cap"><b>蘇菲</b><span class="ha-cl-wrap"><span class="ha-cl">{HERO_A[0][3]}</span></span></p>
          <div class="ha-dots" aria-hidden="true"><i><b></b></i><i><b></b></i><i><b></b></i><i><b></b></i></div>
        </div>
      </div>
    </div>
    <button class="still-btn" type="button" aria-pressed="false">暫停動態</button>
  </section>

  <section class="map" id="topics" aria-labelledby="map-t">
    <div class="hwrap">
      <div class="sec-head">
        <div>
          <p class="eyebrow reveal">Treatment Map</p>
          <h2 id="map-t" class="reveal" style="--d:80ms">{n} 篇，照問題分好類。</h2>
        </div>
        <p class="reveal" style="--d:140ms">先找到自己的問題落在哪一類，再看那一類的判斷重點。上排是最常被問的五個療程，下排是全部文章的分類。</p>
      </div>
      <h3 class="map-sub reveal">最常被問的五個療程<small>卡上的標籤對應 7 問第 2 題：處理的是質地、支撐、容量，還是肌肉動態</small></h3>
      <ul class="cards">
        {topics}
      </ul>
      <h3 class="map-sub reveal">全部文章，三個欄目</h3>
      {home_atlas(metas)}
    </div>
  </section>

  <section class="why" aria-labelledby="why-t">
    <div class="why-bg par" data-depth="0.08" aria-hidden="true"><img src="{h("why-plum")}" alt="" aria-hidden="true" width="1536" height="1024" loading="lazy" decoding="async" /></div>
    <span class="v-big" aria-hidden="true">餘白</span>
    <div class="hwrap">
      <div class="door par" data-depth="-0.06">
        <div class="fl" style="--dur:9s;--amp:-12px;height:100%">
          <div class="arch"><img src="{h("door")}" alt="蘇菲站在診所門口" loading="lazy" decoding="async" /></div>
        </div>
      </div>
      <div>
        <p class="eyebrow reveal">Why</p>
        <h2 id="why-t" class="lines reveal" style="--d:80ms"><span>醫美最貴的成本，</span><span>不一定是價格，</span><span>而是期待值錯置。</span></h2>
        <p class="y-position reveal" style="--d:160ms">{POSITIONING}</p>
        <p class="reveal" style="--d:220ms">這裡不診斷、不替你決定。只把療程邏輯、風險、預算和恢復期拆開，讓你進診間前就知道該問什麼。</p>
      </div>
    </div>
  </section>

  <section class="check" aria-labelledby="qs-t">
    <div class="hwrap">
      <div class="check-photo par" data-depth="0.05">
        <div class="fl" style="--dur:10s;--amp:-10px;height:100%">
          <div class="arch"><img src="{h("checklist")}" alt="蘇菲在諮詢室看資料" loading="lazy" decoding="async" /></div>
        </div>
      </div>
      <div class="check-card par" data-depth="-0.07">
        <div class="list-card fl" style="--dur:8s;--delay:-3s;--amp:-12px">
          <p class="card-k">Consultation Checklist <span class="qs-count" aria-live="polite">0 / {len(QUESTIONS)}</span></p>
          <h2 id="qs-t">醫美消費前，必問的 7 個問題</h2>
          <ol class="qs">
            {qs}
            <li class="lock"><span class="box" aria-hidden="true"></span><span><b>Q5–Q7</b>後 3 題在 LINE：預算怎麼抓、哪些話術聽起來很美其實要小心。</span></li>
          </ol>
          <a class="btn btn-p" href="{LINE_URL}" rel="noopener">加 LINE 領完整清單</a>
        </div>
      </div>
    </div>
  </section>

  <section class="vids" aria-labelledby="v-t">
    <div class="hwrap">
      <div class="sec-head">
        <div>
          <p class="eyebrow reveal">Video Notes</p>
          <h2 id="v-t" class="reveal" style="--d:80ms">一支短片，只拆一個判斷題。</h2>
        </div>
        <a class="btn btn-s reveal" style="--d:140ms" href="videos.html">看全部 YouTube 短影片</a>
      </div>
      <ul class="vrail">
        {vids}
      </ul>
    </div>
  </section>

  <section class="journal" aria-labelledby="j-t">
    <div class="hwrap">
      <div class="sec-head">
        <div>
          <p class="eyebrow reveal">Journal</p>
          <h2 id="j-t" class="reveal" style="--d:80ms">每篇文章，只拆一個醫美判斷題。</h2>
        </div>
      </div>
      {feature}
      <div class="card-grid journal-rail">
        {cards}
      </div>
      <div class="center reveal"><a class="btn btn-s" href="letters/">看全部 {n} 篇文章</a></div>
    </div>
  </section>

  <section class="journal" aria-labelledby="help-t">
    <div class="hwrap">
      <div class="sec-head">
        <div>
          <p class="eyebrow reveal">After Trouble</p>
          <h2 id="help-t" class="reveal" style="--d:80ms">已經出事了，先做這幾件事。</h2>
        </div>
      </div>
      <p class="reveal" style="--d:120ms">做醫美出了問題，或在醫美診所上班遇到勞資爭議：先留證據、先知道官方管道。</p>
      <div class="center reveal"><a class="btn btn-s" href="help.html">看兩種情況各自怎麼開始</a></div>
      <div class="center reveal">{FAV_ROW}</div>
    </div>
  </section>

  <section class="band" aria-labelledby="band-t">
    <div class="band-bg par" data-depth="0.10" aria-hidden="true"><img src="{h("hero-plum")}" alt="" aria-hidden="true" width="1536" height="1024" loading="lazy" decoding="async" /></div>
    <div class="hwrap">
      <p class="eyebrow reveal">Next Step</p>
      <h2 id="band-t" class="lines reveal" style="--d:80ms"><span>把想做的療程，</span><span>先整理成問得出口的問題。</span></h2>
      <ul class="band-items reveal" style="--d:140ms"><li>療程期待校準</li><li>諮詢問題整理</li><li>文章與知識地圖</li></ul>
      <div class="cta-row reveal" style="--d:200ms">
        <a class="btn btn-p" href="{LINE_URL}" rel="noopener">免費領必問清單 <span class="arr" aria-hidden="true">→</span></a>
        <a class="txt-link" href="consult.html">查看諮詢方式</a>
      </div>
    </div>
  </section>
</main>

{footer_block("")}
{script_block("")}
<script src="assets/vendor/gsap-3.12.5.min.js" defer></script>
<script src="assets/yubai-home.js?v={HOME_VER}" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------- 2026-10-26：三個欄目的總覽頁（主題叢集頁）
# 欄目 → 子主題（文章列表篩選鈕的分類）分組，每篇附上「結論」，讓搜尋引擎與 AI 一頁看懂這個欄目涵蓋什麼。
COLUMN_PAGES = {
    "A": ("columns/aesthetic.html", "Column A", "sophie-lib/consult-reading",
          "玻尿酸、肉毒、電波音波、雷射、再生療程與手術，從諮詢前該問什麼、報價和契約怎麼看，到術後出狀況怎麼處理。每篇只拆一個判斷題。"),
    "B": ("columns/glp1.html", "Column B", "sophie-lib/consult-listen-beige",
          "瘦瘦針、口服減重藥、停藥後的體重變化，還有瘦下來之後臉的改變。先弄清楚用藥是為了什麼、副作用怎麼看，再談臉要不要處理。"),
    "C": ("columns/health.html", "Column C", "sophie-lib/formal-seated",
          "血壓、肝指數、骨質、更年期、疫苗與抗老研究。看懂檢查數字代表什麼、什麼時候該回診，不靠單一數字下結論。"),
}
# 欄目頁內的子主題：比對標題（權重高）＋摘要＋結論，取最高分；都沒有就歸「更多文章」。順序＝頁面上的顯示順序
HUB_GROUPS = {
    "A": [("玻尿酸與填充", "玻尿酸|填充|饅化|法令紋|骨膜|RADIESSE|晶亮瓷|超載"),
          ("肉毒", "肉毒|Botox"),
          ("電波、音波、雷射與儀器", "電波|(?<!超)音波|雷射|皮秒|Morpheus|保養儀|美容儀|設備|機器"),
          ("再生、膠原與膚質", "再生|PN|膠原|Profhilo|水光|膚質|幹細胞|肌底"),
          ("手術與整形", "手術|隆乳|隆鼻|整鼻|鼻子|鼻王|整形|線雕|眼袋|麻醉|動刀"),
          ("諮詢、合約與術後保障", "諮詢|報價|價格|成本|費用|預付|契約|合約|分期|廣告|法規|新制|同意書|病歷|術後|保障|消保|低價|偷拍|隱私|停業|直美|資格|藥物|保健品|營養針|風險|權益|新規|自保"),
          ("審美與長期規劃", "自然|審美|塑膠臉|高級|長期|規劃|名人|年齡管理|少女感|判斷|保養型|定期|維護|孫淑媚|黃曉明")],
    "B": [],
    "C": [("血壓、肝指數與健康數字", "血壓|肝指數|脂肪肝|檢查|健檢|疲勞|健康管理"),
          ("循環與心血管", "EECP|ILIB|心血管|循環|血管"),
          ("女性與男性健康", "停經|更年期|骨質|男性|荷爾蒙"),
          ("抗老與長壽研究", "長壽|抗老|抗衰|Klotho|老化|NAD|點滴|維他命"),
          ("疫苗與感染", "疫苗|流感|發燒")],
}
_HUB_RX: dict = {}
HUB_IDS = {"玻尿酸與填充": "filler", "肉毒": "botox", "電波、音波、雷射與儀器": "energy", "再生、膠原與膚質": "regen",
           "手術與整形": "surgery", "諮詢、合約與術後保障": "consumer", "審美與長期規劃": "plan",
           "血壓、肝指數與健康數字": "numbers", "循環與心血管": "heart", "女性與男性健康": "hormone",
           "抗老與長壽研究": "longevity", "疫苗與感染": "vaccine", "更多文章": "more", "全部文章": "all"}


HUB_MISC = "更多文章"   # 分枝的收容格，不是真的分枝：同在這一格不算同分枝


def _hub_group(cid: str, a: dict) -> str:
    rest = (a.get("desc") or "") + (a.get("answer") or "")
    best, best_s = HUB_MISC, 0
    if cid not in _HUB_RX:
        _HUB_RX[cid] = [(l, _kw_rx(k)) for l, k in HUB_GROUPS.get(cid, [])]
    for label, rx in _HUB_RX[cid]:
        s = 5 * len(rx.findall(a["title"])) + min(len(rx.findall(rest)), 4)
        if s > best_s:
            best, best_s = label, s
    return best


def column_url(cid: str, prefix: str = "") -> str:
    return prefix + COLUMN_PAGES[cid][0] if cid in COLUMN_PAGES else ""


def render_column_page(cid: str, metas: list[dict]) -> str:
    rel, eyebrow, img, intro = COLUMN_PAGES[cid]
    name = col_name(cid)
    page_url = f"{SITE_URL}/{rel}"
    mine = [a for a in metas if a["col"] == cid]
    groups: dict[str, list[dict]] = {}
    for a in mine:
        groups.setdefault(_hub_group(cid, a) if HUB_GROUPS.get(cid) else "全部文章", []).append(a)
    labels = [l for l, _ in HUB_GROUPS.get(cid, [])] + [HUB_MISC, "全部文章"]
    order = [l for l in labels if l in groups]
    secs = []
    for label in order:
        items = []
        for a in groups[label]:
            summ = a.get("answer") or a.get("desc") or ""
            items.append(f'              <li><a href="../letters/{a["file"]}">{html.escape(a["title"], quote=False)}</a>'
                         f'<small>No.{a["issue"]} · {a["date"].replace("-", ".")}</small>'
                         + (f'<p>{html.escape(summ, quote=False)}</p>' if summ else "") + "</li>")
        secs.append(f'          <h2 id="{HUB_IDS.get(label, f"g{order.index(label) + 1}")}">{html.escape(label, quote=False)}<span>{len(groups[label])} 篇</span></h2>\n'
                    f'          <ul class="y-hub-list">\n' + "\n".join(items) + "\n          </ul>")
    toc = "".join(f'<a href="#{HUB_IDS.get(l, f"g{k + 1}")}">{html.escape(l, quote=False)}</a>' for k, l in enumerate(order))
    others = "".join(f'<a href="../{COLUMN_PAGES[c][0]}">{html.escape(col_name(c), quote=False)}</a>'
                     for c in COLUMN_PAGES if c != cid)
    desc = f"{BRAND}欄目「{name}」：{intro}"
    og_img = f"{SITE_URL}/assets/{img}.jpg"
    ld = ld_block([
        {"@type": "CollectionPage", "name": f"{name}｜{BRAND}", "url": page_url, "inLanguage": "zh-Hant",
         "description": desc, "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
         "author": _person_ref(),
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(mine), "itemListElement": [
             {"@type": "ListItem", "position": k + 1, "url": f"{SITE_URL}/letters/{a['file']}", "name": a["title"]}
             for k, a in enumerate(mine)]}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "文章", "item": f"{SITE_URL}/letters/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": page_url}]},
    ])
    return f"""<!doctype html>
<html lang="zh-Hant">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{html.escape(name, quote=False)}｜{BRAND}</title>
    <meta name="description" content="{esc(desc)}" />
    <meta property="og:site_name" content="{BRAND}" />
    <meta property="og:locale" content="zh_TW" />
    <meta property="og:title" content="{esc(name)}｜{BRAND}" />
    <meta property="og:description" content="{esc(desc)}" />
    <meta property="og:type" content="website" />
    <meta property="og:url" content="{page_url}" />
    <meta property="og:image" content="{og_img}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="{esc(name)}｜{BRAND}" />
    <meta name="twitter:description" content="{esc(desc)}" />
    <meta name="twitter:image" content="{og_img}" />
    <link rel="canonical" href="{page_url}" />
    {head_block("../")}
    {ld}
  </head>
  <body>
    {header_block("../")}
    <main>
      <section class="page-hero">
        <div class="section-inner page-hero-narrow">
          <p class="eyebrow">{eyebrow}</p>
          <h1>{html.escape(name, quote=False)}</h1>
          <p class="letter-dek">{html.escape(intro, quote=False)}</p>
          <p class="y-hub-count">這個欄目目前 {len(mine)} 篇，由新到舊排列；每篇下面是那篇文章的結論。</p>
          <nav class="y-hub-toc" aria-label="子主題">{toc}</nav>
        </div>
      </section>

      <section class="section">
        <div class="section-inner y-hub">
{chr(10).join(secs)}
          <p class="y-h">其他欄目</p>
          <p class="y-hub-other">{others}<a href="../letters/">看全部文章</a></p>
        </div>
      </section>
    </main>
    {footer_block("../")}
    {script_block("../")}
  </body>
</html>
"""


def build_indexes(repo: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    """回傳 {"letters/index.html": ..., "index.html": ...}；extra＝尚未寫檔的新文章 {檔名: html}。"""
    metas = collect(repo, extra)
    return {
        "letters/index.html": ensure_img_attrs(render_letters_index(metas), repo / "letters"),
        "index.html": ensure_img_attrs(render_home(metas, load_videos(repo)), repo),
        "letters/articles.json": render_articles_json(metas),
        "videos.html": render_videos_page(load_videos(repo), metas),
        "checklist.html": render_checklist_page(),
        **{COLUMN_PAGES[cid][0]: render_column_page(cid, metas) for cid in COLUMN_PAGES},
    }


def render_articles_json(metas: list[dict]) -> str:
    """文章頁底部「繼續看」由 yubai.js 讀這份清單產生；新文章上架只更新這一檔，舊文章頁不用動。"""
    import json
    rows = [{"f": a["file"], "n": a["issue"], "t": a["title"], "d": a["date"], "i": a["img"] or "", **({"p": a["focus"]} if a.get("focus") else {})} for a in metas]
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n"


# ---------------------------------------------------------------- llms.txt

LLMS_SUMMARY = (POSITIONING + "網站以醫美判斷力為核心：蘇菲以醫療、護理、醫療器材銷售與醫美營運現場的長期觀察為底，"
                "把醫美療程原理、診所諮詢流程、常見話術、風險與預算拆開，讓消費者知道下一步該問什麼。"
                "這裡不做診斷，也不取代醫師；內容僅供衛教與消費判斷參考。")
LLMS_NOTE = "網站語言為繁體中文（台灣）。每篇文章只拆一個醫美判斷題；引用請以各頁標示的日期與參考資料為準。"


def _clip(s: str, n: int = 100) -> str:
    s = " ".join(s.split())
    if len(s) <= n:
        return s
    cut = max((s.rfind(c, 0, n) for c in "。！？"), default=-1)
    return s[: cut + 1] if cut >= 30 else s[: n - 2].rstrip("，、；：") + "…"


def _md_text(s: str) -> str:
    return " ".join(s.split()).replace("[", "［").replace("]", "］")


def _page_info(f: Path) -> tuple[str, str]:
    t = f.read_text(encoding="utf-8")
    m = re.search(r"<title>(.*?)</title>", t, re.S)
    title = html.unescape(m.group(1)).strip() if m else f.stem
    title = re.sub(r"\s*[｜|]\s*" + BRAND + r"\s*$", "", title)
    return title, _meta_content(t, "name", "description")


def _llms_line(rel: str, title: str, desc: str) -> str:
    d = _clip(desc)
    return f"- [{_md_text(title)}]({SITE_URL}/{rel})" + (f": {d}" if d else "")


def _llms_sections(repo: Path, out: list[str]) -> None:
    def section(head: str, files: list[Path]) -> None:
        rows = []
        for f in files:
            if not f.exists():
                continue
            rel = f.relative_to(repo).as_posix()
            if rel == "letters/index.html":
                rel = "letters/"
            rows.append((rel, *_page_info(f)))
        if rows:
            out.extend(["", f"## {head}", ""] + [_llms_line(*r) for r in rows])

    section("核心療程主題（Pillar Pages）", [repo / "treatments.html"] + sorted((repo / "topics").glob("*.html")))
    section("三大主題欄目（Topic Hubs）", [repo / v[0] for v in COLUMN_PAGES.values()])
    section("短影片與官方社群", [repo / "videos.html"])
    out.append(f"- [YouTube 頻道]({YT_CHANNEL}): {BRAND}短影片，每支只講一個判斷題")
    out.append(f"- [Instagram @sophie.beautylab]({IG_URL}): {BRAND}的 Instagram，拆解醫美儀器與療程")
    out.append(f"- [Facebook 粉絲專頁]({FB_PAGE}): {BRAND} Facebook 專頁")
    out.append(f"- [官方 LINE @371arhqu]({LINE_URL}): 諮詢前問題整理與清單領取")
    section("諮詢前免費清單", [repo / "checklist-50.html"])
    section("好物清單", [repo / "picks.html"] + sorted((repo / "picks").glob("*.html")))
    section("關於與編輯查證原則", [repo / "about.html", repo / "faq.html", repo / "consult.html", repo / "help.html", repo / "letters" / "index.html"])
    out += [
        f"- [完整文章全集索引 (llms-full.txt)]({SITE_URL}/llms-full.txt): 收錄全站全部文章標題、摘要與永久連結",
        f"- [RSS 訂閱]({SITE_URL}/feed.xml): 文章更新的 RSS feed",
        f"- [Sitemap]({SITE_URL}/sitemap.xml): 全站網址清單",
        "",
    ]


def render_llms_txt(repo: Path, extra: dict[str, str] | None = None) -> str:
    """依 llmstxt.org 規範產出精簡高訊號 llms.txt（核心支柱＋欄目＋最新 20 篇指標文）；全部文章收錄於 llms-full.txt。"""
    metas = collect(repo, extra)
    out = [
        f"# {BRAND}",
        "",
        f"> {LLMS_SUMMARY}",
        "",
        LLMS_NOTE + f" 完整 {len(metas)} 篇文章索引見 {SITE_URL}/llms-full.txt。",
        "",
        f"## 最新指標文章（前 20 篇／共 {len(metas)} 篇）",
        "",
    ]
    for a in metas[:20]:
        out.append(_llms_line(f"letters/{a['file']}", a["title"], a["desc"]))
    _llms_sections(repo, out)
    return "\n".join(out)


def render_llms_full_txt(repo: Path, extra: dict[str, str] | None = None) -> str:
    """完整版 llms-full.txt：收錄全站所有文章＋支柱頁＋欄目＋選品頁，供深度 AI 檢索使用。"""
    metas = collect(repo, extra)
    out = [f"# {BRAND}（完整內容索引）", "", f"> {LLMS_SUMMARY}", "", LLMS_NOTE, "", f"## 全部文章（共 {len(metas)} 篇）", ""]
    for a in metas:
        out.append(_llms_line(f"letters/{a['file']}", a["title"], a["desc"]))
    _llms_sections(repo, out)
    return "\n".join(out)


def write_llms(repo: Path, extra: dict[str, str] | None = None) -> bool:
    changed = False
    for fname, content in (("llms.txt", render_llms_txt(repo, extra)), ("llms-full.txt", render_llms_full_txt(repo, extra))):
        f = repo / fname
        if not f.exists() or f.read_text(encoding="utf-8") != content:
            f.write_text(content, encoding="utf-8", newline="\n")
            changed = True
    return changed


# ---------------------------------------------------------------- 2026-10-20：AEO／內部連結／欄目／補洞
# 全部放在 theme_page 裡自動套用：每篇新文章（site_publish 呼叫 theme_page）與全站重套（apply-theme）都會帶，不是單頁手改。

DESC_RE = re.compile(r'<meta\s+name="description"\s+content="([^"]*)"')
CANON_RE = re.compile(r'<link\s+rel="canonical"')
AEO_RE = re.compile(r"\s*<!--yubai:aeo-->.*?<!--/yubai:aeo-->", re.S)
POS_RE = re.compile(r"\s*<!--yubai:pos-->.*?<!--/yubai:pos-->", re.S)

# 2026-11-29（凱菲點「四條都加，現在改」）：作者欄寫清楚經歷。年資用首頁她 11/24 選定那一版字卡上的（HERO_A）。
AUTHOR_BIO = ("蘇菲，前醫學中心護理師 5 年、心臟醫材 10 年，之後擔任醫美診所營運總監，現在專寫大健康與自費醫美的判斷。"
              "內容僅供衛教與消費判斷參考，不取代醫師診療。")

# 沒有 meta description 的固定頁（主題頁優先用自己的 og:description）
PAGE_DESC = {
    "about.html": "蘇菲餘白不是診所官網，也不是療程銷售頁，而是醫美判斷力網站：把療程原理、諮詢流程、常見話術、風險與預算拆開，讓你知道下一步該問什麼。",
    "treatments.html": "鳳凰電波、音波拉提、玻尿酸、肉毒、水光五個療程主題：每個都從常見誤解開始拆，先問它改善什麼、誰容易失望、諮詢時該問什麼。",
    "faq.html": "蘇菲餘白常見問題：網站定位、諮詢界線、諮詢前要準備什麼，以及療程資訊很多時怎麼不被話術帶走。真正的治療仍需合格醫師面診評估。",
    "help.html": "做醫美出了問題，或在醫美診所上班遇到勞資爭議：兩種情況分開，各自先留什麼證據、從哪裡開始。整理服務由餘白小舖提供，不是律師或醫師的個案意見。",
    "consult.html": "諮詢前先整理四件事：真正困擾、療程期待、風險與限制、診間問句，另附傳訊息前可以先準備的照片與資料清單。",
}

# 五個療程主題頁（網址不動）：（顯示名, 檔案, 關鍵字）——強化 Pillar-Cluster 站內權重回連
TOPIC_PAGES = [
    ("鳳凰電波", "topics/thermage.html", "電波|Thermage|鳳凰|微針電波|Morpheus|緊實|皮鬆|熱能"),
    ("音波拉提", "topics/ultherapy.html", "音波|Ultherapy|Ulthera|海芙|拉提|下垂|嘴邊肉|輪廓線|筋膜"),
    ("玻尿酸", "topics/hyaluronic-acid.html", "玻尿酸|填充|Filler|饅化|法令紋|淚溝|蘋果肌|臉凹|凹陷|晶亮瓷|膠原|再生"),
    ("肉毒", "topics/botox.html", "肉毒|Botox|咀嚼肌|皺眉|抬頭紋|魚尾紋|表情僵"),
    ("水光", "topics/skinbooster.html", "水光|PN|PDRN|Skinbooster|skin booster|外泌體|皮秒|雷射|膚質|毛孔|痘疤"),
]

# 2026-12-20：連結卡片（Threads、FB）會把圖從中間裁成 1.91:1，直式人像會被裁掉頭（她截圖：「直接没有头诶」）；
# 分享圖一律用橫式 1200x630 的 SHARE_IMG（她選方案二：照片＋品牌字），JSON-LD 的人物照照舊。
SHARE_IMG = f"{SITE_URL}/assets/og/sophieyubai-share.jpg"
PAGE_OG_IMG = {
    "about.html": SHARE_IMG,
    "treatments.html": f"{SITE_URL}/assets/sophie-lib/consult-reading.jpg",
    "faq.html": f"{SITE_URL}/assets/sophie-lib/consult-listen-beige.jpg",
    "consult.html": f"{SITE_URL}/assets/sophie-lib/consent-signing.jpg",
    "help.html": f"{SITE_URL}/assets/sophie-lib/consult-listen-cup.jpg",
    "privacy.html": SHARE_IMG,
    "picks.html": f"{SITE_URL}/assets/sophie-portrait-laugh.jpg",
}
SOCIAL_RE = re.compile(r"\s*<!--yubai:social-->.*?<!--/yubai:social-->", re.S)

# 三個欄目（2026-10-20 蘇菲拍板；來源 sophie-agent\topics\columns.json）。
# 歸屬規則：優先讀 sophie-agent\topics\column_keywords.json（另一位 agent 維護；尚未建立時用下面這組標題／內文關鍵字）。
COLUMNS = [
    ("A", "自費醫美怎麼選、術後怎麼顧", "醫美|療程|診所|玻尿酸|肉毒|電波|音波|雷射|皮秒|術後|防曬|填充|拉提|水光|隆乳|隆鼻|整形|預付|合約|廣告|同意書|消保|價格"),
    ("B", "瘦瘦針與身形臉部變化", "GLP|瘦瘦針|減重|減肥|體重|猛健樂|司美|週纜|肥胖|停藥|臉垮|臉凹"),
    ("C", "預防醫學與日常健康數字", "血壓|血糖|脂肪肝|肝指數|疲勞|健康管理|代謝|抗衰|抗老|骨質|更年期|荷爾蒙|預防|健檢|膽固醇|心血管|睡眠|長壽|失智|疫苗|NAD|健康數字"),
]


# 文章自己沒有任何圖片（例如 AEO 模板新文章）時，卡片、og:image、JSON-LD 用的預設圖：同一位蘇菲，依期數輪替
# （圖庫有限，沒圖的文章一多還是會撞圖；根本解法是上架時每篇自帶主視覺）
FALLBACK_IMGS = ["home/hero-clinic", "sophie-lib/consult-listen-beige", "sophie-lib/consult-reading", "sophie-lib/formal-seated",
                 "sophie-lib/consult-listen-cup", "sophie-lib/filler-vials", "sophie-lib/consent-signing"]


def fallback_img(issue: str) -> str:
    """回傳 assets/ 底下的路徑（不含副檔名）。從 093 起算，第一篇沒圖的文章用 hero-clinic（目前沒有其他文章用）。"""
    return FALLBACK_IMGS[(int(issue) - 93) % len(FALLBACK_IMGS)]


def _kw_rx(kw: str) -> re.Pattern:
    # 「腹部超音波」是檢查，不是音波拉提：比對「音波」時排除前面是「超」的情況
    return re.compile(kw.replace("音波", "(?<!超)音波"), re.I)


def _load_columns() -> list[tuple[str, str, re.Pattern]]:
    names = {c[0]: c[1] for c in COLUMNS}
    kws = {c[0]: c[2] for c in COLUMNS}
    topics_dir = Path(__file__).resolve().parent.parent.parent.parent / "topics"
    try:
        cj = json.loads((topics_dir / "columns.json").read_text(encoding="utf-8"))
        for c in cj.get("columns", []):
            if c.get("id") in names and c.get("name"):
                names[c["id"]] = c["name"]
    except (OSError, ValueError):
        pass
    try:
        kj = json.loads((topics_dir / "column_keywords.json").read_text(encoding="utf-8"))
        kj = kj.get("columns", kj) if isinstance(kj, dict) else {}
        for cid, v in kj.items():
            words = v.get("keywords", []) if isinstance(v, dict) else v
            if cid in kws and isinstance(words, list) and words:
                kws[cid] = "|".join(re.escape(w) for w in words if isinstance(w, str) and w)
    except (OSError, ValueError, AttributeError):
        pass
    return [(cid, names[cid], _kw_rx(kws[cid])) for cid, *_ in COLUMNS]


_COLS = _load_columns()
_CAT_RX = [(label, _kw_rx(kw)) for label, kw in CHIPS] + [(l, _kw_rx(k)) for l, _, k in TOPIC_PAGES]
GENERIC_TAGS = {"蘇菲餘白", "醫美", "醫美判斷力", "知情選擇"}


def _body_region(text: str) -> str:
    """文章正文（不含我們自己加的延伸閱讀／署名／結尾 CTA），評分與摘要都只看這一段。"""
    i = text.find('<article class="letter-body">')
    if i < 0:
        return ""
    ends = [x for x in (text.find(m, i) for m in ('<!--yubai:aeo-->', '<p class="hashtag-line">',
                                                   '<section class="letter-cta">', "</article>")) if x >= 0]
    return ANSWER_RE.sub("", VIDEO_RE.sub("", text[i:min(ends)]))


def _tags_of(text: str) -> list[str]:
    m = re.search(r'<p class="hashtag-line">(.*?)</p>', text, re.S)
    return [t for t in re.findall(r"#([^\s#<]+)", m.group(1)) if t not in GENERIC_TAGS] if m else []


def _score_cats(title: str, body: str) -> dict:
    out = {}
    for label, rx in _CAT_RX:
        s = 4 * len(rx.findall(title)) + min(len(rx.findall(body)), 6)
        if s >= 3:
            out[label] = max(out.get(label, 0), s)
    return out


def _column_of(title: str, body: str) -> str:
    """回傳欄目代號；一個欄目關鍵字都沒中回空字串（職場題不屬於任何欄目，不准硬塞 A，article_ld 才不會帶 isPartOf／Breadcrumb）。"""
    best, best_s = "", 0
    for cid, _, rx in _COLS:
        s = 4 * len(rx.findall(title)) + min(len(rx.findall(body)), 8)
        if s > best_s:
            best, best_s = cid, s
    return best


def col_name(cid: str) -> str:
    return next((n for c, n, _ in _COLS if c == cid), "")


def _bigrams(s: str) -> set:
    s = re.sub(r"[^一-鿿A-Za-z0-9]", "", s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def related_for(me: dict, metas: list[dict], n: int = 3) -> list[dict]:
    """延伸閱讀：同欄目優先；欄目內依（共同標籤、共同主題分類、標題用字重疊）排序，不夠 n 篇再從其他欄目補。"""
    tb = _bigrams(me["title"])
    scored = []
    for o in metas:
        if o["file"] == me["file"]:
            continue
        ob = _bigrams(o["title"])
        jac = len(tb & ob) / max(1, len(tb | ob))
        s = 4 * len(set(me["tags"]) & set(o["tags"])) + 3 * len(set(me["cats"]) & set(o["cats"])) + 6 * jac
        if me["col"] == o["col"] and HUB_GROUPS.get(me["col"]) and _hub_group(me["col"], me) == _hub_group(o["col"], o) != HUB_MISC:
            s += 8   # 2026-11-04：同一分枝優先互連
        scored.append((o["col"] != me["col"], -round(s, 4), abs(int(o["issue"]) - int(me["issue"])), o["issue"], o))
    scored.sort(key=lambda x: x[:4])
    return [x[4] for x in scored[:n]]


def _site_root(page_path: Path) -> Path:
    return page_path.parent.parent if page_path.parent.name in ("letters", "topics") else page_path.parent


def make_desc(paras: list[str]) -> str:
    buf = ""
    for p in paras:
        buf += p
        if len(buf) >= 45:
            break
    buf = " ".join(buf.split())
    if len(buf) <= 100:
        return buf
    cut = max((buf.rfind(c, 0, 100) for c in "。！？"), default=-1)
    return buf[: cut + 1] if cut >= 30 else buf[:98].rstrip("，、；：") + "…"


def _body_paras(text: str) -> list[str]:
    out = []
    for m in re.finditer(r"<p>(.*?)</p>", _body_region(text), re.S):
        s = _strip(m.group(1))
        s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s).replace("**", "")
        if len(s) >= 6 and not s.startswith("["):
            out.append(s)
    return out


def ensure_social_meta(text: str, page_path: Path, root: Path) -> str:
    """確保每一頁皆具備完整 Open Graph 與 Twitter Card（缺才補入 <!--yubai:social--> 區塊，可重複執行結果不變）。"""
    text = SOCIAL_RE.sub("", text)
    rel = page_path.resolve().relative_to(root.resolve()).as_posix()
    cm = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', text)
    canon = cm.group(1) if cm else (f"{SITE_URL}/" if rel == "index.html" else (f"{SITE_URL}/letters/" if rel == "letters/index.html" else f"{SITE_URL}/{rel}"))
    tm = re.search(r"<title>(.*?)</title>", text, re.S)
    title = _plain(tm.group(1)) if tm else BRAND
    desc = _meta_content(text, "name", "description") or _meta_content(text, "property", "og:description") or PAGE_DESC.get(rel) or SITE_DESC
    og_title = _meta_content(text, "property", "og:title") or title
    og_desc = _meta_content(text, "property", "og:description") or desc
    og_img = _meta_content(text, "property", "og:image") or PAGE_OG_IMG.get(rel) or SHARE_IMG
    og_type = "article" if (page_path.parent.name in ("letters", "topics", "picks")) else "website"
    tags = []
    if 'property="og:site_name"' not in text:
        tags.append(f'<meta property="og:site_name" content="{BRAND}" />')
    if 'property="og:locale"' not in text:
        tags.append('<meta property="og:locale" content="zh_TW" />')
    if 'property="og:title"' not in text:
        tags.append(f'<meta property="og:title" content="{esc(og_title)}" />')
    if 'property="og:description"' not in text:
        tags.append(f'<meta property="og:description" content="{esc(og_desc)}" />')
    if 'property="og:type"' not in text:
        tags.append(f'<meta property="og:type" content="{og_type}" />')
    if 'property="og:url"' not in text:
        tags.append(f'<meta property="og:url" content="{esc(canon)}" />')
    if 'property="og:image"' not in text:
        tags.append(f'<meta property="og:image" content="{esc(og_img)}" />')
    if 'name="twitter:card"' not in text:
        tags.append('<meta name="twitter:card" content="summary_large_image" />')
    if 'name="twitter:title"' not in text:
        tags.append(f'<meta name="twitter:title" content="{esc(og_title)}" />')
    if 'name="twitter:description"' not in text:
        tags.append(f'<meta name="twitter:description" content="{esc(og_desc)}" />')
    if 'name="twitter:image"' not in text:
        tags.append(f'<meta name="twitter:image" content="{esc(og_img)}" />')
    if not tags:
        return text
    blk = "<!--yubai:social-->\n    " + "\n    ".join(tags) + "\n    <!--/yubai:social-->"
    return text.replace("</head>", f"    {blk}\n  </head>", 1)


def ensure_seo_head(text: str, page_path: Path, root: Path) -> str:
    """補 canonical、meta description、Open Graph 與 Twitter Card（缺才補；已有的不動）。"""
    rel = page_path.resolve().relative_to(root.resolve()).as_posix()
    add = []
    if not CANON_RE.search(text):
        add.append(f'<link rel="canonical" href="{SITE_URL}/{rel}" />')
    if not DESC_RE.search(text):
        desc = PAGE_DESC.get(rel) or _meta_content(text, "property", "og:description")
        if not desc and page_path.parent.name == "letters":
            desc = make_desc(_body_paras(text))
        if desc:
            add.append(f'<meta name="description" content="{esc(desc)}" />')
    if add:
        text = re.sub(r"(</title>)", lambda m: m.group(1) + "".join("\n    " + a for a in add), text, count=1)
    return ensure_social_meta(text, page_path, root)


def fix_md_leftovers(text: str) -> str:
    """正文裡漏出的 markdown：[文字](網址) 轉成可點連結、**粗體** 轉 <strong>、落單的 ** 刪掉。"""
    i = text.find('<article class="letter-body">')
    if i < 0:
        return text
    ends = [x for x in (text.find(m, i) for m in ('<!--yubai:aeo-->', '<section class="letter-cta">', "</article>")) if x >= 0]
    j = min(ends)
    seg = text[i:j]
    seg = re.sub(r'\[([^\[\]<>]+)\]\((https?://[^\s)<>"]+)\)', r'<a href="\2" rel="noopener">\1</a>', seg)
    seg = re.sub(r"\*\*((?:(?!\*\*|</?p>).)+?)\*\*", r"<strong>\1</strong>", seg, flags=re.S)
    seg = seg.replace("**", "")
    return text[:i] + seg + text[j:]


def cta_section() -> str:
    return ('<section class="letter-cta"><h2>延伸整理</h2><p>我會在 LINE 裡用更白話的方式拆，完整文章與延伸整理留在蘇菲餘白網站。</p>\n'
            f'            <ul class="letter-checks"><li>官方 LINE：<a href="{LINE_URL}" rel="noopener">{LINE_URL}</a></li>'
            f'<li>蘇菲餘白網站：<a href="{SITE_URL}/" rel="noopener">{SITE_URL}/</a></li></ul>\n          </section>')


def ensure_cta_links(text: str) -> str:
    """文末 CTA 區塊必須有兩個明文連結（LINE／網站）；2026-10-21 起不放電子報；缺的補在清單最後。"""
    m = re.search(r'<section class="letter-cta">.*?</section>', text, re.S)
    if not m:
        return text
    sec = m.group(0)
    need = [("官方 LINE", LINE_URL), ("蘇菲餘白網站", SITE_URL + "/")]
    add = "".join(f'<li>{lab}：<a href="{u}" rel="noopener">{u}</a></li>' for lab, u in need if f">{u}</a>" not in sec)
    if not add:
        return text
    if "</ul>" in sec:
        sec2 = sec.replace("</ul>", add + "</ul>", 1)
    else:
        # 舊版型（「蘇菲的話」只有一段話加按鈕、沒有連結清單）：正文不動，在按鈕列前插入跟新文章一致的承接句加兩連結清單
        lead = '' if "我會在 LINE" in sec else '<p>我會在 LINE 裡用更白話的方式拆，完整文章與延伸整理留在蘇菲餘白網站。</p>\n              '
        block = (lead + '<ul class="letter-checks">' + add + '</ul>\n              ')
        if '<div class="panel-actions">' in sec:
            sec2 = sec.replace('<div class="panel-actions">', block + '<div class="panel-actions">', 1)
        else:
            sec2 = sec.replace("</section>", block + "</section>", 1)
    return text[:m.start()] + sec2 + text[m.end():]


CTA_LINE_RE = re.compile(r"<!--yubai:ctaline-->.*?<!--/yubai:ctaline-->", re.S)
# 官方 LINE「加入好友的歡迎訊息」已放 checklist.html 圖文訊息（2026-10-24 蘇菲確認）；歡迎訊息若拿掉清單，這行要改回「加入官方 LINE」
CTA_LINE_TEXT = "加入 LINE，領諮詢前必問清單"


def ensure_cta_line_button(text: str) -> str:
    """文末 CTA 是讀完全文、最想行動的位置：沒有 LINE 按鈕就補一顆放在按鈕列最前面（明文連結清單照舊保留）。"""
    text = CTA_LINE_RE.sub("", text)
    m = re.search(r'<section class="letter-cta">.*?</section>', text, re.S)
    if not m:
        return text
    sec = m.group(0)
    if re.search(r'<a class="button[^"]*" href="' + re.escape(LINE_URL), sec):
        return text
    btn = f'<a class="button y-cta-line" href="{LINE_URL}" rel="noopener">{CTA_LINE_TEXT}</a>'
    if '<div class="panel-actions">' in sec:
        sec2 = sec.replace('<div class="panel-actions">', '<div class="panel-actions"><!--yubai:ctaline-->' + btn + "<!--/yubai:ctaline-->", 1)
    else:
        sec2 = sec[:-len("</section>")] + '<!--yubai:ctaline--><div class="panel-actions">' + btn + "</div><!--/yubai:ctaline--></section>"
    return text[:m.start()] + sec2 + text[m.end():]


def _li(href: str, title: str, tail: str = "") -> str:
    return f'<li><a href="{href}">{html.escape(title, quote=False)}</a>{tail}</li>'


def article_aeo_block(me: dict, metas: list[dict], with_cta: bool) -> str:
    order = sorted(metas, key=lambda a: a["issue"])
    idx = next((k for k, a in enumerate(order) if a["file"] == me["file"]), -1)
    prev_a = order[idx - 1] if idx > 0 else None
    next_a = order[idx + 1] if 0 <= idx < len(order) - 1 else None
    skip = {a["file"] for a in (prev_a, next_a) if a}
    rel = related_for(me, [a for a in metas if a["file"] not in skip], 5)   # 靜態 HTML 產出 5 篇相關延伸（對爬蟲與 AI Bot 完全可見）
    topics = [(l, f) for l, f, _ in TOPIC_PAGES if l in me["cats"]]
    topics.sort(key=lambda x: -me["cats"][x[0]])
    topic_line = "".join(f'<a href="../{f}">{l}</a>' for l, f in topics[:2])
    col_part = (f'所屬欄目：<b><a href="{column_url(me["col"], "../")}">{html.escape(col_name(me["col"]), quote=False)}</a></b>'
                if me["col"] in COLUMN_PAGES else "")     # 不屬於欄目的文章不出現空連結
    topic_part = f'<span>相關療程主題：{topic_line}</span>' if topic_line else ""
    meta_line = f'<p class="y-col">{col_part}{topic_part}</p>' if col_part or topic_part else ""
    pn = ""
    if prev_a or next_a:
        pn = ('<nav class="y-pn-static" aria-label="上一篇與下一篇">'
              + (f'<a class="prev" href="./{prev_a["file"]}"><small>← 上一篇</small><b>{html.escape(prev_a["title"], quote=False)}</b></a>' if prev_a else "<span></span>")
              + (f'<a class="next" href="./{next_a["file"]}"><small>下一篇 →</small><b>{html.escape(next_a["title"], quote=False)}</b></a>' if next_a else "<span></span>")
              + "</nav>")
    out = ('<!--yubai:aeo-->\n          '
           f'<aside class="y-author" aria-label="作者"><p class="y-author-name"><span>作者</span><a rel="author" href="../about.html">{BRAND}</a></p>'
           f'<p>{AUTHOR_BIO}</p>{FAV_ROW}</aside>\n          '
           '<nav class="y-related" aria-label="延伸閱讀"><p class="y-h">延伸閱讀</p><ul>'
           + "".join(_li(f"./{a['file']}", a["title"], f"<small>No.{a['issue']}</small>") for a in rel)
           + f'</ul>{meta_line}</nav>\n          {pn}')
    if with_cta:
        out += "\n          " + cta_section()
    return out + "\n          <!--/yubai:aeo-->"


def _cols_html(metas: list[dict], prefix: str) -> str:
    cols = []
    for cid, name, _ in _COLS:
        latest = [a for a in metas if a["col"] == cid][:2]
        cols.append(f'<div><h3><a href="{column_url(cid, prefix)}">{cid}｜{html.escape(name, quote=False)}</a></h3><ul>'
                    + "".join(_li(f"{prefix}letters/{a['file']}", a["title"]) for a in latest) + "</ul></div>")
    return '<p class="y-h">欄目導覽</p><div class="y-cols">' + "".join(cols) + "</div>"


FACE_LAYERS = "臉的老化，是一層一層發生的：每一層找哪種療程"      # 五個療程頁的延伸文章第一條（總PM 2027-01-01）


def topic_aeo_block(label: str, metas: list[dict]) -> str:
    mine = sorted((a for a in metas if label in a["cats"]), key=lambda a: (-a["cats"][label], -int(a["issue"])))[:4]
    rel = ""
    if mine:
        rel = ('<p class="y-h">這個主題的延伸文章</p><ul class="y-list">' + _li("face-aging-layers.html", FACE_LAYERS)
               + "".join(_li(f"../letters/{a['file']}", a["title"], f"<small>No.{a['issue']}</small>") for a in mine) + "</ul>")
    return ('<!--yubai:aeo-->\n      <section class="section y-topic-more"><div class="section-inner">' + rel
            + _cols_html(metas, "../") + '<p class="y-all"><a href="../letters/">看全部文章 →</a></p></div></section>\n      <!--/yubai:aeo-->')


def columns_nav_block(metas: list[dict]) -> str:
    return ('<!--yubai:aeo-->\n      <section class="section y-topic-more"><div class="section-inner">' + _cols_html(metas, "")
            + '<p class="y-all"><a href="letters/">看全部文章 →</a></p></div></section>\n      <!--/yubai:aeo-->')


def enhance_page(text: str, page_path: Path, metas: list[dict] | None) -> str:
    root = _site_root(page_path)
    name = page_path.name
    in_letters = page_path.parent.name == "letters" and re.match(r"\d{3}", name)
    text = AEO_RE.sub("", text)
    text = VIDEO_RE.sub("", text)
    text = ANSWER_RE.sub("", text)
    if in_letters:
        text = fix_md_leftovers(text)
        ans = load_answers(root).get(name)
        if ans:
            text = insert_answer_box(text, ans)
        vids = videos_for(root, f"letters/{name}")
        if vids:
            text = insert_article_video(text, article_video_block(vids))
    text = ensure_seo_head(text, page_path, root)
    if not (in_letters or page_path.parent.name == "topics" or name in ("about.html", "treatments.html")):
        return text
    if metas is None:
        metas = collect(root, {name: text} if in_letters else None)
    if in_letters:
        me = next((a for a in metas if a["file"] == name), None)
        if not me:
            return text
        if not re.search(r'<meta property="og:image"', text):
            og = f'<meta property="og:image" content="{SITE_URL}/assets/{fallback_img(me["issue"])}.jpg" />'
            text = re.sub(r"(</title>)", lambda m: m.group(1) + "\n    " + og, text, count=1)
        if '<section class="letter-cta">' in text:
            text = re.sub(r'\s*<section class="letter-cta">',
                          lambda _: "\n          " + article_aeo_block(me, metas, False) + '\n          <section class="letter-cta">',
                          text, count=1)
            text = ensure_cta_links(text)
        elif "</article>" in text:
            text = re.sub(r"\s*</article>", lambda _: "\n        " + article_aeo_block(me, metas, True) + "\n      </article>",
                          text, count=1)
        text = ensure_cta_line_button(text)
        text = TEMPLATE_SIDEBAR_RE.sub("", text)
    elif page_path.parent.name == "topics":
        label = next((l for l, f, _ in TOPIC_PAGES if f == f"topics/{name}"), None)
        if label and "</main>" in text:
            text = re.sub(r"\s*</main>", lambda _: "\n      " + topic_aeo_block(label, metas) + "\n    </main>", text, count=1)
    elif name == "treatments.html" and "</main>" in text:
        text = re.sub(r"\s*</main>", lambda _: "\n      " + columns_nav_block(metas) + "\n    </main>", text, count=1)
    elif name == "about.html":
        text = POS_RE.sub("", text)
        text = re.sub(r'(<p class="letter-dek">.*?</p>)',
                      lambda m: m.group(1) + f'\n            <!--yubai:pos--><p class="y-position">{POSITIONING}</p><!--/yubai:pos-->',
                      text, count=1, flags=re.S)
    return text


# ---------------------------------------------------------------- 2026-10-24：YouTube 短影片（網站 ↔ 頻道互相導流）
# 資料唯一來源＝data/videos.json（本機上架產線往後追加；欄位說明見 data/README.md）。
# 播放器一律「先放縮圖、點了才換成 youtube-nocookie iframe」（yubai.js），不拖慢首屏、不先載入 YouTube 的追蹤碼。

# 2026-10-26：文章開頭的「結論」框（AEO）：資料在 data/answers.json（{檔名: 結論}），內容只能整理自該篇文章本身。
# 頁面本來就有 y-answer（AEO 模板新文章）就不再加。
ANSWER_RE = re.compile(r"[ \t]*<!--yubai:answer-->.*?<!--/yubai:answer-->\n", re.S)
_ANSWERS_CACHE: dict = {}


def load_answers(root: Path) -> dict:
    f = root / "data" / "answers.json"
    if not f.exists():
        return {}
    key = (str(f), f.stat().st_mtime_ns)
    if key not in _ANSWERS_CACHE:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            print(f"[answers] data/answers.json 不是合法 JSON，先略過：{e}", file=sys.stderr)
            d = {}
        _ANSWERS_CACHE.clear()
        _ANSWERS_CACHE[key] = {k: v.strip() for k, v in d.items() if isinstance(v, str) and v.strip()} if isinstance(d, dict) else {}
    return _ANSWERS_CACHE[key]


def insert_answer_box(text: str, answer: str) -> str:
    tag = '<article class="letter-body">'
    i = text.find(tag)
    if i < 0 or 'class="y-answer"' in text:
        return text
    k = i + len(tag)
    if text[k:k + 1] == "\n":
        k += 1
    block = ('<!--yubai:answer--><aside class="y-answer" aria-label="結論"><p class="y-answer-label">結論</p>'
             f'<p>{html.escape(answer, quote=False)}</p></aside><!--/yubai:answer-->\n')
    return text[:k] + block + text[k:]


# 2026-10-26：011、029–049 的側欄「閱讀重點」是當初寫作範本的內部筆記（「先用真實困擾開場」「LINE CTA 承接互動」），
# 不是文章重點；整段拿掉，側欄只留按鈕（文章開頭已有結論框）
TEMPLATE_SIDEBAR_RE = re.compile(
    r'[ \t]*<p class="path-label">閱讀重點</p>\s*<ol>(?:(?!</ol>).)*承接互動(?:(?!</ol>).)*</ol>\n?', re.S)


def answer_text(text: str) -> str:
    """頁面上結論框的文字（AEO 模板原生的或 answers.json 補的），給 BlogPosting.abstract 用。"""
    m = re.search(r'<aside class="y-answer"[^>]*>(.*?)</aside>', text, re.S)
    if not m:
        return ""
    ps = re.findall(r"<p>(.*?)</p>", m.group(1), re.S)
    return _strip(ps[-1]) if ps else ""


VIDEO_RE = re.compile(r"[ \t]*<!--yubai:video-->.*?<!--/yubai:video-->\n", re.S)   # 整行插入、整行拿掉，重套結果不變
YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_VIDEOS_CACHE: dict = {}


def load_videos(root: Path) -> list[dict]:
    """讀 data/videos.json；格式不對的筆數跳過並在 stderr 提醒，不讓整站重套失敗。"""
    f = root / "data" / "videos.json"
    if not f.exists():
        return []
    key = (str(f), f.stat().st_mtime_ns)
    if key not in _VIDEOS_CACHE:
        try:
            rows = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            print(f"[videos] data/videos.json 不是合法 JSON，先略過影片：{e}", file=sys.stderr)
            rows = []
        out = []
        for v in rows if isinstance(rows, list) else []:
            if not (isinstance(v, dict) and YT_ID_RE.match(str(v.get("id", ""))) and str(v.get("title", "")).strip()):
                print(f"[videos] 略過格式不對的一筆：{v!r}", file=sys.stderr)
                continue
            art = v.get("article") or None
            if art and not (root / art).exists():
                print(f"[videos] {v['id']} 的 article 找不到檔案（{art}），先當作沒有對應文章", file=sys.stderr)
                art = None
            out.append({**v, "title": v["title"].strip(), "article": art,
                        "description": (v.get("description") or "").strip() or v["title"].strip()})
        _VIDEOS_CACHE.clear()
        _VIDEOS_CACHE[key] = out
    return _VIDEOS_CACHE[key]


def videos_for(root: Path, article_rel: str) -> list[dict]:
    return [v for v in load_videos(root) if v["article"] == article_rel]


def yt_watch(vid: str, wide: bool = False) -> str:
    return f"https://www.youtube.com/watch?v={vid}" if wide else f"https://www.youtube.com/shorts/{vid}"


def yt_thumb(vid: str) -> str:
    return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"


def ld_datetime(d: str) -> str:
    """結構化資料的日期一律帶台灣時區（Search Console：uploadDate 缺少時區／datetime 值無效）。
    只有日期就補 T00:00:00+08:00；已經是完整時間就原樣。"""
    return f"{d}T00:00:00+08:00" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or "") else d


def video_ld(v: dict) -> dict:
    """VideoObject；uploadDate 只用 videos.json 的 publishedDate，沒填就不放（不編日期）。"""
    vid = v["id"]
    o = {"@type": "VideoObject", "name": v["title"], "description": v["description"], "thumbnailUrl": yt_thumb(vid)}
    if v.get("publishedDate"):
        o["uploadDate"] = ld_datetime(v["publishedDate"])
    o.update({"embedUrl": f"https://www.youtube.com/embed/{vid}", "contentUrl": yt_watch(vid, bool(v.get("wide"))),
              "inLanguage": "zh-Hant", "publisher": _org()})
    return o


# Shorts 是直式影片：hqdefault（480×360 橫圖）裡真正有畫面的只剩中間約 200px 寬，放大成直式卡片會糊。
# 依序試：Shorts 直式原圖 oar2（1080×1920）→ 高解析橫圖 maxresdefault → hqdefault。
# 2026-11-16 實測：oardefault 對我們的 Shorts 全部 404（一直退回橫圖放大、偏糊），oar2 四支都有，所以換掉。
# 注意：縮圖不存在時 YouTube 不一定回錯誤，常回一張 120×90 的灰色佔位圖，所以載入後也要檢查寬度，≤120 就換下一張。
YT_THUMB_CHAIN = ("oar2", "maxresdefault", "hqdefault")


def yt_player(v: dict) -> str:
    """沒有 JS 時就是一個連到 YouTube 的縮圖連結；有 JS 時點了才在原地載入播放器。"""
    vid = v["id"]
    urls = [f"https://i.ytimg.com/vi/{vid}/{k}.jpg" for k in YT_THUMB_CHAIN]
    fallback = ("var n=(this.dataset.next||'').split(' ').filter(Boolean);"
                "if(n.length){this.src=n.shift();this.dataset.next=n.join(' ')}else{this.onerror=this.onload=null}")
    check = f"if(this.naturalWidth&&this.naturalWidth<=120){{{fallback}}}"
    if v.get("wide"):      # 橫式長片（2026-12-25）：16:9 縮圖，點了到 YouTube 看（原地播放器是直式的框）
        return (f'<a class="y-yt" style="aspect-ratio:16/9;max-width:none" href="{yt_watch(vid, True)}" rel="noopener" aria-label="到 YouTube 看影片：{esc(v["title"])}">'
                f'<img loading="lazy" decoding="async" src="{urls[1]}" data-next="{urls[2]}" onerror="{fallback}" onload="{check}" alt="{esc(v["title"])} 影片縮圖" width="1280" height="720" />'
                f'<span class="y-yt-play" aria-hidden="true"></span></a>')
    return (f'<a class="y-yt" href="{yt_watch(vid)}" data-yt="{vid}" rel="noopener" aria-label="播放影片：{esc(v["title"])}">'
            f'<img loading="lazy" decoding="async" src="{urls[0]}" data-next="{" ".join(urls[1:])}" onerror="{fallback}" onload="{check}" alt="{esc(v["title"])} 短影片縮圖" width="1080" height="1920" />'
            f'<span class="y-yt-play" aria-hidden="true"></span></a>')


def article_video_block(vids: list[dict]) -> str:
    cards = "".join(
        f'<aside class="y-yt-card" aria-label="這篇的短影片">{yt_player(v)}<div class="y-yt-text">'
        f'<p class="y-yt-label">這篇有{"完整影片" if v.get("wide") else "短影片"}版</p><p class="y-yt-title">{html.escape(v["title"], quote=False)}</p>'
        f'<p>先花一點時間看影片，再往下讀完整整理。</p>'
        f'<p class="y-yt-links"><a href="../videos.html">看全部短影片</a><a href="{YT_CHANNEL}" rel="noopener">到 YouTube 頻道</a></p>'
        f'</div></aside>' for v in vids)
    return f"<!--yubai:video-->{cards}<!--/yubai:video-->\n"


def insert_article_video(text: str, block: str) -> str:
    """放在正文第一個小標題（h2／h3）前：開場幾段讀完、正式進入重點之前；正文沒有小標題就放在正文最後。"""
    i = text.find('<article class="letter-body">')
    if i < 0:
        return text
    ends = [x for x in (text.find(m, i) for m in ('<!--yubai:aeo-->', '<p class="hashtag-line">',
                                                   '<section class="letter-cta">', "</article>")) if x >= 0]
    j = min(ends) if ends else len(text)
    hs = [x for x in (text.find(h, i, j) for h in ("<h2", "<h3")) if x >= 0]
    pos = min(hs) if hs else j
    ls = text.rfind("\n", 0, pos) + 1
    if text[ls:pos].strip():
        ls = pos            # 目標不在行首：直接貼在它前面
    return text[:ls] + text[ls:pos] + block + text[ls:]


def _topic_for(topic: str) -> tuple[str, str] | None:
    return next(((l, f) for l, f, kw in TOPIC_PAGES if topic and re.search(kw, topic, re.I)), None)


def _videos_sorted(videos: list[dict]) -> list[dict]:
    # 有上架日期的新到舊；日期相同或都沒填時維持 videos.json 的順序
    return sorted(videos, key=lambda v: v.get("publishedDate") or "", reverse=True)


def render_videos_page(videos: list[dict], metas: list[dict]) -> str:
    titles = {f"letters/{a['file']}": a["title"] for a in metas}
    page_url = f"{SITE_URL}/videos.html"
    cards = []
    for v in _videos_sorted(videos):
        links = []
        if v["article"] and v["article"] in titles:
            links.append(f'<a href="{esc(v["article"])}">完整文章：{html.escape(titles[v["article"]], quote=False)}</a>')
        elif tp := _topic_for(v.get("topic", "")):
            links.append(f'<a href="{tp[1]}">相關療程主題：{tp[0]}</a>')
        links.append(f'<a href="{yt_watch(v["id"], bool(v.get("wide")))}" rel="noopener">在 YouTube 看</a>')
        span = ' style="grid-column:1/-1;max-width:680px"' if v.get("wide") else ""
        cards.append(f'            <article class="y-vid"{span}>\n              {yt_player(v)}\n'
                     f'              <h2>{html.escape(v["title"], quote=False)}</h2>\n'
                     f'              <p>{html.escape(v["description"], quote=False)}</p>\n'
                     f'              <p class="y-yt-links">{"".join(links)}</p>\n            </article>')
    desc = "蘇菲餘白的 YouTube 短影片總覽：一支影片只講一個醫美或健康判斷題，有寫成文章的，影片下面直接附上完整文章。"
    og_img = SHARE_IMG
    ld = ld_block([
        {
            "@type": "CollectionPage", "name": f"{BRAND}短影片", "url": page_url, "inLanguage": "zh-Hant", "description": desc,
            "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
            "mainEntity": {"@type": "ItemList", "itemListElement": [
                {"@type": "ListItem", "position": k + 1, "item": video_ld(v)} for k, v in enumerate(_videos_sorted(videos))]},
        },
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "短影片", "item": page_url},
        ]},
    ]) if videos else ""
    return f"""<!doctype html>
<html lang="zh-Hant">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>短影片｜{BRAND}</title>
    <meta name="description" content="{esc(desc)}" />
    <meta property="og:site_name" content="{BRAND}" />
    <meta property="og:locale" content="zh_TW" />
    <meta property="og:title" content="短影片｜{BRAND}" />
    <meta property="og:description" content="{esc(desc)}" />
    <meta property="og:type" content="website" />
    <meta property="og:url" content="{page_url}" />
    <meta property="og:image" content="{og_img}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="短影片｜{BRAND}" />
    <meta name="twitter:description" content="{esc(desc)}" />
    <meta name="twitter:image" content="{og_img}" />
    <link rel="canonical" href="{page_url}" />
    {head_block("")}
    {ld}
  </head>
  <body>
    {header_block("")}
    <main>
      <section class="page-hero">
        <div class="section-inner page-hero-narrow">
          <p class="eyebrow">Video Notes</p>
          <h1>短影片</h1>
          <p class="letter-dek">一支短片只講一個問題。想看來龍去脈，影片下面有完整文章可以接著讀；新影片會先上 YouTube 頻道。</p>
          <div class="hero-actions">
            <a class="button primary" href="{YT_CHANNEL}" rel="noopener">到 YouTube 頻道</a>
            <a class="button secondary" href="letters/">看全部文章</a>
          </div>
        </div>
      </section>

      <section class="section">
        <div class="section-inner">
          <div class="y-vids">
{chr(10).join(cards)}
          </div>
        </div>
      </section>
    </main>
    {footer_block("")}
    {script_block("")}
  </body>
</html>
"""


# 後 3 題：內容只取自站上已發表的文章（020、059、077、078、079、068、081），不另外加料、不寫價格
CHECKLIST_MORE = [
    ("預算怎麼抓？", "先問這個報價是單次，還是整個療程。總共要做幾次、每次隔多久、之後多久要補一次、回診和術後用品另外算不算錢，全部加起來才是真正的預算。",
     "如果要預付一大筆錢，先看契約寫了什麼：適用範圍、履約保障、退費期限，還有每次做完的消費紀錄。",
     [("醫美諮詢不要先問多少錢，先問這五件事", "letters/020-consultation-questions-before-price.html"),
      ("美容療程預付超過 5 萬，簽約前先問這 3 件事", "letters/077-beauty-prepaid-contract-protection-20260824.html")]),
    ("哪些話聽起來很美，其實要先停下來？", "「今天簽才有這個優惠」、「無息分期、低自備款就能開始」、「唯一、保證、永不復發」。聽到這幾句，先不要當天決定，回家把總價和必要性想清楚再說。",
     "醫療廣告用這些字眼本身就是紅旗；平台上有藍勾勾，也不代表內容合法或有證據。",
     [("診所用「無息分期」招攬病人，可能踩法規紅線", "letters/078-interest-free-installment-medical-solicitation-20260825.html"),
      ("醫療廣告出現「唯一、保證、永不復發」，先停", "letters/079-medical-advertising-red-flags-20260826.html")]),
    ("萬一不如預期，誰負責、怎麼處理？", "付款前先問：術後多久會追蹤、晚上或假日出狀況打給誰、出現不良反應時診所怎麼處理、後續費用誰付。",
     "同時自己先留好三樣東西：病歷與同意書、逐項收費明細、同角度拍的術前術後照片。",
     [("術後保障，為什麼差這麼多？", "letters/068-post-treatment-protection-20260801.html"),
      ("出事前先留 3 樣：病歷、明細、術前術後照片", "letters/081-medical-records-consent-evidence-20260828.html")]),
]


def render_checklist_page() -> str:
    first = "\n".join(
        f'            <li><span>{i + 1:02d}</span><div><h2>{html.escape(q, quote=False)}</h2></div></li>' for i, q in enumerate(QUESTIONS))
    more = "\n".join(
        f'            <li><span>{len(QUESTIONS) + i + 1:02d}</span><div><h2>{html.escape(q, quote=False)}</h2>'
        f'<p>{html.escape(a, quote=False)}</p><p>{html.escape(b, quote=False)}</p>'
        f'<p class="y-ck-read">延伸閱讀：' + "".join(f'<a href="{u}">{html.escape(x, quote=False)}</a>' for x, u in links) + '</p></div></li>'
        for i, (q, a, b, links) in enumerate(CHECKLIST_MORE))
    return f"""<!doctype html>
<html lang="zh-Hant">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>醫美消費前必問的 7 個問題｜{BRAND}</title>
    <meta name="robots" content="noindex" />
    <meta name="description" content="進診間前，把這 7 題問清楚：想改善什麼、療程處理哪一層、不如預期怎麼辦、恢復期能不能配合、預算怎麼抓、哪些話要先停、出事誰負責。" />
    <meta property="og:site_name" content="{BRAND}" />
    <meta property="og:locale" content="zh_TW" />
    <meta property="og:title" content="醫美消費前必問的 7 個問題｜{BRAND}" />
    <meta property="og:description" content="進診間前先問清楚，截圖存著，諮詢時一題一題對。" />
    <meta property="og:type" content="article" />
    <meta property="og:url" content="{SITE_URL}/checklist.html" />
    <meta property="og:image" content="{SITE_URL}/assets/line/checklist-card.jpg" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="醫美消費前必問的 7 個問題｜{BRAND}" />
    <meta name="twitter:description" content="進診間前先問清楚，截圖存著，諮詢時一題一題對。" />
    <meta name="twitter:image" content="{SITE_URL}/assets/line/checklist-card.jpg" />
    <link rel="canonical" href="{SITE_URL}/checklist.html" />
    {head_block("")}
  </head>
  <body>
    {header_block("")}
    <main>
      <section class="page-hero">
        <div class="section-inner page-hero-narrow">
          <p class="eyebrow">Consultation Checklist</p>
          <h1>醫美消費前必問的 7 個問題</h1>
          <p class="letter-dek">進診間前，先把這 7 題問清楚。可以截圖存在手機，諮詢時一題一題對。</p>
        </div>
      </section>
      <section class="section">
        <div class="section-inner page-hero-narrow">
          <ol class="y-ck">
{first}
{more}
          </ol>
          <p class="y-ck-note">這份清單只幫你把問題問對，不取代醫師面診。想把自己的狀況整理成問題，可以直接在 LINE 問蘇菲。</p>
          <div class="hero-actions"><a class="button primary" href="consult.html">看諮詢整理方式</a><a class="button secondary" href="letters/">看全部文章</a></div>
        </div>
      </section>
    </main>
    {footer_block("")}
    {script_block("")}
  </body>
</html>
"""


def ensure_sitemap_entry(repo: Path, rel: str, lastmod: str, bump: bool) -> bool:
    """sitemap.xml 沒有這一頁就補上；bump＝這次內容有變，lastmod 換成今天。回傳有沒有改檔。"""
    sm = repo / "sitemap.xml"
    if not sm.exists():
        return False
    t = sm.read_text(encoding="utf-8")
    loc = f"{SITE_URL}/{rel}"
    m = re.search(r"<loc>" + re.escape(loc) + r"</loc>(\s*<lastmod>)([^<]*)(</lastmod>)", t)
    if m:
        if not bump or m.group(2) == lastmod:
            return False
        t = t[:m.start(2)] + lastmod + t[m.end(2):]
    elif "</urlset>" in t:
        t = t.replace("</urlset>", f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>\n</urlset>", 1)
    else:
        return False
    sm.write_text(t, encoding="utf-8", newline="\n")
    return True


# ---------------------------------------------------------------- 2026-10-26：上架檢查（GitHub Actions 每次 push 自動跑）
# 擋自動上架流程會出的錯：編號撞號、標籤跟內文對不上、禁用字／AI 符號、寫作範本筆記漏到頁面。
# 有 ERROR 就 exit 1（GitHub 會寄信通知）；WARN 只提醒。

FORBIDDEN_WORDS = ["浪潮針"]
AI_SYMBOLS_RE = re.compile(r"[★✨✅❌▶]|\*\*|(?<![&#\w])##")
TEMPLATE_LEAK_RE = re.compile(r"承接互動|不從名詞開場|LINE CTA")
# 網址尾巴是 6 碼亂碼（至少一個數字，免得 decade、facade 這種英文字被當成亂碼）
NOISY_SLUG_RE = re.compile(r"-(?=[0-9a-f]{0,5}[0-9])[0-9a-f]{6}-\d{8}\.html$")
# 2026-11-24 蘇菲：這 7 篇已上線，網址不改（改了會斷掉已收錄的網址與分享出去的連結），提醒只留給新文章
# （145 是產線修好前、11/24 13:54 上架的）
LEGACY_NOISY_SLUGS = frozenset({
    "103-blood-sugar-sophie-note-b7402c-20261102.html", "111-sophie-note-39a799-20261101.html",
    "114-vaccine-sophie-note-0bf33e-20261104.html", "120-sophie-note-6ac147-20261108.html",
    "134-doctor-sophie-note-5986eb-20261119.html", "144-sophie-note-e133cb-20261124.html",
    "145-weight-loss-sophie-note-61e7e5-20261124.html",
})


def check_site(repo: Path) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    why = focus_unavailable()
    if why:
        warns.append(f"文章縮圖臉部取景停用：{why}（新文章會用預設 50% 25%，可能切到頭）")
    seen_issue: dict[str, str] = {}
    seen_img: dict[str, str] = {}
    for f in sorted((repo / "letters").glob("[0-9][0-9][0-9]*.html")):
        text = f.read_text(encoding="utf-8")
        if 'http-equiv="refresh"' in text:          # 001-before：轉址頁
            continue
        name, issue = f.name, f.name[:3]
        if issue in seen_issue:
            errors.append(f"{name}：期數 {issue} 跟 {seen_issue[issue]} 撞號")
        seen_issue.setdefault(issue, name)
        main = text[text.find("<main"):] if "<main" in text else text
        visible = _strip(re.sub(r"<script.*?</script>|<style.*?</style>", " ", main, flags=re.S))
        body = _strip(_body_region(text))
        for w in FORBIDDEN_WORDS:
            if w in text:
                errors.append(f"{name}：出現禁用字「{w}」")
        if AI_SYMBOLS_RE.search(visible):
            errors.append(f"{name}：頁面上有 AI 符號（{AI_SYMBOLS_RE.search(visible).group(0)}）")
        if TEMPLATE_LEAK_RE.search(visible):
            errors.append(f"{name}：寫作範本的內部筆記出現在頁面上（{TEMPLATE_LEAK_RE.search(visible).group(0)}）")
        norm = lambda s: re.sub(r"[\s\-－]", "", s).lower()  # noqa: E731
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        lead = (_strip(h1.group(1)) if h1 else "") + _meta_content(text, "name", "description")
        body_n = norm(lead + re.sub(r"#\S+", "", body))
        for tag in _tags_of(text):
            tn = norm(tag)
            if tn in body_n:
                continue
            # 複合詞（醫美術後＝醫美＋術後）：每兩個字一段，全部找得到才算對；一段都找不到＝跟主題無關
            parts = [tn[k:k + 2] for k in range(0, len(tn), 2)]
            if len(parts) > 1 and len(parts[-1]) == 1:
                parts[-1] = tn[-2:]
            hit = sum(1 for s in parts if s in body_n)
            if hit == 0:
                errors.append(f"{name}：標籤 #{tag} 在內文裡完全找不到，跟文章主題對不上")
            elif hit < len(parts):
                warns.append(f"{name}：標籤 #{tag} 只有部分字詞出現在內文，確認一下是否貼切")
        hl = re.search(r'<p class="hashtag-line">(.*?)</p>', text, re.S)
        if hl and re.findall(r"#[^\s#<]+", hl.group(1)) and not _tags_of(text):
            errors.append(f"{name}：標籤全是通用詞（#蘇菲餘白／#醫美判斷力／#知情選擇…），至少要有一個這篇的主題詞")
        if (NOISY_SLUG_RE.search(name) or "sophie-note" in name) and name not in LEGACY_NOISY_SLUGS:
            warns.append(f"{name}：網址含亂碼或 sophie-note，對 SEO 沒有意義（新文章請用主題英文詞：三位數期號-英文主題詞-YYYYMMDD.html）")
        if 'class="y-answer"' not in text:
            warns.append(f"{name}：沒有結論框（data/answers.json 補一條，或用 AEO 模板）")
        img = re.search(r'<figure class="letter-portrait[^"]*">\s*<img src="([^"]+)"', main)
        if img:
            key = img.group(1).rsplit(".", 1)[0]
            if key in seen_img:
                warns.append(f"{name}：主視覺跟 {seen_img[key]} 用同一張圖")
            seen_img.setdefault(key, name)
        og = _meta_content(text, "property", "og:image")
        if og.startswith(SITE_URL + "/") and not (repo / urllib.parse.unquote(og[len(SITE_URL) + 1:])).exists():
            errors.append(f"{name}：og:image 指到不存在的檔案 {og}")
    try:
        raw_tok = _raw_cf_token(repo)
    except ValueError:
        raw_tok = ""
        errors.append("data/analytics.json 不是合法 JSON")
    if raw_tok and not CF_TOKEN_RE.fullmatch(raw_tok):
        errors.append("data/analytics.json 的 cf_beacon_token 格式不對：只填 token 那串英數字，不要貼整段代碼")
    blk = analytics_block(repo)
    if not blk and not raw_tok:
        warns.append("還沒裝訪客統計：data/analytics.json 的 cf_beacon_token 是空的（Cloudflare 網站分析）")
    for f in sorted(repo.rglob("*.html")):
        if ".git" in f.parts:
            continue
        _t = f.read_text(encoding="utf-8")
        _rel = f.relative_to(repo).as_posix()
        # 2026-11-03 蘇菲「我通通都要做」：有「常見問題」小節的文章頁必須帶 FAQPage（取代 10/20「規定不加」）
        if f.parent.name == "letters" and re.match(r"\d{3}", f.name) and FAQ_SEC_RE.search(_t) and '"FAQPage"' not in _t:
            errors.append(f"{_rel}：有「常見問題」小節但缺 FAQPage 結構化資料（重跑 apply-theme）")
        elif '"FAQPage"' in _t and not (FAQ_SEC_RE.search(_t) or TOPIC_FAQ_SEC_RE.search(_t) or f.name == "faq.html" or f.parent.name == "picks"):
            warns.append(f"{_rel}：有 FAQPage 但找不到問答區塊，確認一下")
        # 訪客統計：有 token 就每頁剛好一段且是最新的；沒有 token 就不能留舊代碼
        if '<header class="site-header"' in _t and f.name != "404.html":
            n = len(ANALYTICS_RE.findall(_t))
            if blk and (n != 1 or blk not in _t):
                errors.append(f"{_rel}：訪客統計代碼缺少、重複或不是最新的 token（重跑 apply-theme）")
            elif not blk and n:
                errors.append(f"{_rel}：data/analytics.json 沒有可用的 token，頁面卻留著統計代碼（重跑 apply-theme）")
    return errors, warns


# ---------------------------------------------------------------- 全站重套

def _picks_index_ld() -> str:
    url = f"{SITE_URL}/picks.html"
    return ld_block([
        {"@type": "CollectionPage", "name": f"蘇菲私藏清單｜{BRAND}", "url": url, "inLanguage": "zh-Hant",
         "description": "蘇菲自己會用、也常被問的保養與防曬好物清單。每樣都寫清楚為什麼選它、什麼時候先別用。",
         "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE_URL + "/"},
         "author": _person_ref()},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "蘇菲私藏清單", "item": url},
        ]},
    ])


def theme_picks_page(text: str, page_path: Path, repo: Path, p: str) -> str:
    """picks.html（p=""）與 picks/*.html（p="../"）：同步 head/header/footer/social/ld，不改動商品卡正文；重跑結果不變。
    apply-theme 和 affiliate_sync.py 共用這一個（2026-12-09：affiliate_sync 自己產頁沒過這一段，每次同步都把 og／twitter 標記拿掉）。"""
    new = re.sub(r"\s*<!--yubai:head-->.*?<!--/yubai:head-->", "", text, flags=re.S)
    new = new.replace("</head>", f"    {head_block(p)}\n  </head>", 1)
    new = re.sub(r'<header class="site-header".*?</header>', lambda _: header_block(p), new, count=1, flags=re.S)
    new = re.sub(r'<footer class="site-footer.*?</footer>', lambda _: footer_block(p), new, count=1, flags=re.S)
    new = re.sub(r'<script src="[^"]*assets/yubai\.js[^"]*" defer></script>', f'<script src="{p}assets/yubai.js?v={ASSET_VER}" defer></script>', new, count=1)
    new = ensure_social_meta(new, page_path, repo)
    if page_path.name == "picks.html":
        new = LD_RE.sub("", new)
        new = new.replace("</head>", f"    {_picks_index_ld()}\n  </head>", 1)
    return new


def apply_theme(repo: Path) -> list[str]:
    touched = []
    # picks.html 由 affiliate_sync.py 自己產（已用同一組 head/header/footer 函式），這裡只補齊 header/footer/social/ld/analytics
    # videos.html 由 build_indexes 整頁產生，也不重套
    targets = [(f, "") for f in repo.glob("*.html") if f.name not in ("index.html", "404.html", "picks.html", "videos.html", "checklist.html")]
    targets += [(f, "../") for f in (repo / "letters").glob("*.html") if f.name != "index.html"]
    targets += [(f, "../") for f in (repo / "topics").glob("*.html")]
    for f, p in targets:
        old = f.read_text(encoding="utf-8")
        new = theme_page(old, p, page_path=f, make_webp=True)
        if new != old:
            f.write_text(new, encoding="utf-8", newline="\n")
            touched.append(f.relative_to(repo).as_posix())
    # 文章列表與首頁會引用的固定圖
    ensure_webp(repo / "assets" / "sophie-lib" / "consult-listen-cup.jpg")
    for rel, text in build_indexes(repo).items():
        f = repo / rel
        if not f.exists() or f.read_text(encoding="utf-8") != text:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8", newline="\n")
            touched.append(rel)
    # picks.html 與 picks/*.html：同步 header/footer/head/social/ld（不改動商品卡正文）
    for f, p in [(repo / "picks.html", "")] + [(x, "../") for x in sorted((repo / "picks").glob("*.html"))]:
        if not f.exists():
            continue
        old = f.read_text(encoding="utf-8")
        new = theme_picks_page(old, f, repo, p)
        if new != old:
            f.write_text(new, encoding="utf-8", newline="\n")
            touched.append(f.relative_to(repo).as_posix())
    # 訪客統計：上面兩步產的頁已經帶好；這裡補其餘有網站頁首的頁（好物清單由別的產線產）
    blk = analytics_block(repo)
    for f in sorted(repo.rglob("*.html")):
        if ".git" in f.parts or f.name == "404.html":
            continue
        old = f.read_text(encoding="utf-8")
        new = ensure_analytics(old, blk)
        if new != old:
            f.write_text(new, encoding="utf-8", newline="\n")
            touched.append(f.relative_to(repo).as_posix())
    sm = False
    for rel in ["videos.html"] + [v[0] for v in COLUMN_PAGES.values()]:
        sm = ensure_sitemap_entry(repo, rel, date.today().isoformat(), rel in touched) or sm
    if sm:
        touched.append("sitemap.xml")
    if write_llms(repo):
        touched.extend(["llms.txt", "llms-full.txt"])
    missing = [v["id"] for v in load_videos(repo) if not v.get("publishedDate")]
    if missing:
        print(f"[videos] {len(missing)} 支影片還沒填 publishedDate（VideoObject 會缺 uploadDate）：{', '.join(missing)}",
              file=sys.stderr)
    return touched


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    import argparse
    ap = argparse.ArgumentParser(description="蘇菲餘白：全站套用版型／重建首頁與文章列表")
    ap.add_argument("cmd", choices=["apply-theme", "indexes", "llms", "check"])
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    _ANALYTICS_REPO = repo
    if args.cmd == "check":
        errs, warns = check_site(repo)
        for w in warns:
            print("WARN  " + w)
        for e in errs:
            print("ERROR " + e)
        print(f"{len(errs)} errors, {len(warns)} warnings")
        sys.exit(1 if errs else 0)
    if args.cmd == "apply-theme":
        changed = apply_theme(repo)
    elif args.cmd == "llms":
        changed = ["llms.txt"] if write_llms(repo) else []
    else:
        changed = []
        for rel, text in build_indexes(repo).items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text(text, encoding="utf-8", newline="\n")
            changed.append(rel)
    print(f"changed {len(changed)} files")
    for c in changed:
        print("  " + c)
