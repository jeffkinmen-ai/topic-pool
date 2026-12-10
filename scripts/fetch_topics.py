"""每日抓取:從四個公開來源取得今日熱門話題,存成 snapshots/YYYY-MM-DD.json,並刪除超過 15 天的舊檔。"""
import json, os, re, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Taipei")
KEEP_DAYS = 15
SNAP_DIR = Path(__file__).resolve().parent.parent / "snapshots"
UA = {"User-Agent": "lazy-yt-director/0.1 (topic pool; contact via GitHub repo)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def google_trends():
    root = ET.fromstring(get("https://trends.google.com/trending/rss?geo=TW"))
    return [i.findtext("title", "").strip() for i in root.iter("item")]


def google_news():
    url = "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    root = ET.fromstring(get(url))
    out = []
    for i in root.iter("item"):
        t = i.findtext("title", "")
        t = re.sub(r"\s+-\s+[^-]+$", "", t).strip()  # 去掉結尾的媒體名稱
        out.append(t)
    return out[:50]


def youtube():
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        print("略過 YouTube:未設定 YOUTUBE_API_KEY")
        return []
    q = urllib.parse.urlencode({
        "part": "snippet", "chart": "mostPopular", "regionCode": "TW",
        "maxResults": 50, "key": key,
    })
    data = json.loads(get(f"https://www.googleapis.com/youtube/v3/videos?{q}"))
    return [it["snippet"]["title"].strip() for it in data.get("items", [])]


def wikipedia():
    d = datetime.now(TZ) - timedelta(days=2)  # 維基資料約晚 1~2 天才完整
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
           f"zh.wikipedia/all-access/{d:%Y/%m/%d}")
    articles = json.loads(get(url))["items"][0]["articles"]
    skip = ("Wikipedia:", "Special:", "特殊:", "Help:", "Category:", "Portal:", "維基百科:")
    out = []
    for a in articles:
        t = a["article"].replace("_", " ")
        if t in ("Wikipedia:首页", "首页", "Main Page") or t.startswith(skip):
            continue
        out.append(t)
    return out[:50]


SOURCES = {
    "trends": google_trends,
    "youtube": youtube,
    "wikipedia": wikipedia,
    "news": google_news,
}


def main():
    SNAP_DIR.mkdir(exist_ok=True)
    today = datetime.now(TZ).date()
    items = []
    for name, fn in SOURCES.items():
        try:
            titles = [t for t in fn() if t]
            items += [{"source": name, "rank": i + 1, "title": t} for i, t in enumerate(titles)]
            print(f"{name}: {len(titles)} 筆")
        except Exception as e:  # 單一來源失敗不影響其他來源
            print(f"{name} 失敗: {e}")
    if items:
        (SNAP_DIR / f"{today}.json").write_text(
            json.dumps({"date": str(today), "items": items}, ensure_ascii=False, indent=1),
            encoding="utf-8")
    # 清掉超過 15 天的舊檔
    cutoff = today - timedelta(days=KEEP_DAYS)
    for f in SNAP_DIR.glob("*.json"):
        try:
            if datetime.strptime(f.stem, "%Y-%m-%d").date() <= cutoff:
                f.unlink()
        except ValueError:
            pass


if __name__ == "__main__":
    main()
