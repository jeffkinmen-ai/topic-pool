"""評分:讀取近 15 天快照,合併相似話題,算熱度分,輸出前 50 到 topics.json。"""
import json, re
from collections import defaultdict
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
SNAP_DIR = ROOT / "snapshots"
OUT = ROOT / "topics.json"
TZ = ZoneInfo("Asia/Taipei")

DECAY = 0.9            # 每早一天,權重 ×0.9
SOURCE_BONUS = 0.25    # 每多一個來源,+25%
STREAK_BONUS = 0.05    # 每連續上榜一天,+5%
SPIKE_PENALTY = 0.9    # 只出現單日,×0.9
SIM_THRESHOLD = 0.8    # 合併相似度門檻
TOP_N = 100

SUGGEST = {
    "wikipedia": "歷史冷知識 / 知識科普",
    "youtube": "榜單 Top10 / 開箱評測",
    "news": "故事解說 / 懶人包",
    "trends": "懶人包 / 知識科普",
}


def norm(t):
    t = re.sub(r"[\s\W_]+", "", t.lower())
    return t


def same_topic(a, b):
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 3 and short in long_:
        return True
    return SequenceMatcher(None, a, b).ratio() >= SIM_THRESHOLD


def load():
    snaps = []
    for f in sorted(SNAP_DIR.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        snaps.append((datetime.strptime(d["date"], "%Y-%m-%d").date(), d["items"]))
    return snaps


def main():
    snaps = load()
    if not snaps:
        print("沒有快照資料")
        return
    today = datetime.now(TZ).date()
    clusters = []  # {key, name, hits:[(date, source, rank)]}
    for day, items in snaps:
        for it in items:
            k = norm(it["title"])
            if not k:
                continue
            for c in clusters:
                if same_topic(k, c["key"]):
                    break
            else:
                c = {"key": k, "name": it["title"], "hits": []}
                clusters.append(c)
            c["hits"].append((day, it["source"], it["rank"]))

    results = []
    for c in clusters:
        day_score = defaultdict(float)
        for day, src, rank in c["hits"]:
            age = (today - day).days
            day_score[day] += ((51 - min(rank, 50)) / 50) * (DECAY ** age)
        days = sorted(day_score)
        sources = sorted({s for _, s, _ in c["hits"]})

        # 連續上榜天數(從最近一次上榜往前算)
        streak, prev = 0, None
        for d in reversed(days):
            if prev is None or (prev - d).days == 1:
                streak += 1
                prev = d
            else:
                break

        score = sum(day_score.values())
        score *= 1 + SOURCE_BONUS * (len(sources) - 1)
        score *= 1 + STREAK_BONUS * streak
        if len(days) == 1:
            score *= SPIKE_PENALTY

        recent = sum(v for d, v in day_score.items() if (today - d).days <= 3)
        older = sum(v for d, v in day_score.items() if (today - d).days > 3)
        trend = "上升" if recent > older * 1.2 else "下降" if recent < older * 0.8 else "持平"

        main_src = max(sources, key=lambda s: sum(1 for _, x, _ in c["hits"] if x == s))
        results.append({
            "topic": c["name"],
            "score": round(score, 2),
            "sources": sources,
            "streak_days": streak,
            "days_seen": len(days),
            "trend": trend,
            "suggested_type": SUGGEST.get(main_src, "懶人包"),
        })

    results.sort(key=lambda r: r["score"], reverse=True)
    top = results[:TOP_N]
    for i, r in enumerate(top, 1):
        r["rank"] = i
    OUT.write_text(json.dumps({
        "updated": datetime.now(TZ).isoformat(timespec="minutes"),
        "days_of_data": len(snaps),
        "topics": top,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成:{len(snaps)} 天資料,輸出 {len(top)} 筆")


if __name__ == "__main__":
    main()
