#!/usr/bin/env python3
"""
לוח קריאייטיב: מה כל מודעה הביאה בפניות אמיתיות, כמה טרי הקריאייטיב, וכמה הוא מגוון.

למה זה קיים
------------
תשומת לב אינה פנייה, ו-hook גבוה לא אומר עלות נמוכה לפנייה. הלוח הזה מדרג לפי פנייה אמיתית,
ומראה את שני הסימנים של רעב לקריאייטיב: ימים מאז המודעה החדשה האחרונה, וריכוז הוצאה במודעה אחת.

מה "פנייה אמיתית" לכל מטרה
----------------------------
- CONVERSATIONS: שיחה שהגיעה להודעה שנייה (messaging_user_depth_2_message_send).
- QUALITY_CALL: חיוג שעבר 20 שניות.
- LEAD_GENERATION: ליד, עם הסתייגות. אם הטופס בלי טלפון, זו לחיצה (ראה lead_reality_check).
  בזרימת הודעות (אינסטגרם, מסנג'ר): שיחה שהגיעה להודעה שנייה, כמו ב-account_guard.
- OFFSITE_CONVERSIONS: ליד בפיקסל.

⛔ קריאה בלבד. GET בלבד.

שימוש:
    python3 ~/.claude/mutato/tools/creative_scoreboard.py act_XXXXXXXX
    python3 ~/.claude/mutato/tools/creative_scoreboard.py act_XXXXXXXX --days 60 --assets
"""

import argparse
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ad_preflight import texts_of  # noqa: E402
from meta_graph import action_value, get, get_all, token  # noqa: E402

MIN_SPEND = 10.0
STALE_DAYS = 21
CONCENTRATION = 0.7
SIMILAR = 0.6
MIN_VIDEO_WIDTH = 500

QUALITY_EVENT = {
    "CONVERSATIONS": ("onsite_conversion.messaging_user_depth_2_message_send", "שיחה שהמשיכה"),
    "QUALITY_CALL": ("click_to_call_native_20s_call_connect", "חיוג 20+ שנ׳"),
    "LEAD_GENERATION": ("lead", "ליד"),
    "QUALITY_LEAD": ("lead", "ליד"),
    "OFFSITE_CONVERSIONS": ("offsite_conversion.fb_pixel_lead", "ליד בפיקסל"),
}
RAW_EVENT = {
    "CONVERSATIONS": "onsite_conversion.messaging_conversation_started_7d",
    "QUALITY_CALL": "click_to_call_native_call_placed",
}


def cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def first_line(texts) -> str:
    for t in texts:
        for line in t.splitlines():
            line = line.strip()
            if line and not line.startswith(("#", "@")):
                return line[:90]
    return ""


def words(s: str) -> set:
    return set(re.findall(r"\w+", s.lower()))


def jaccard(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def opening_groups(rows) -> list:
    """קבוצות של מודעות עם פתיחה דומה (רכיבים קשירים לפי SIMILAR). רק קבוצות של 2 ומעלה."""
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if jaccard(rows[i]["opening"], rows[j]["opening"]) >= SIMILAR:
                parent[root(j)] = root(i)
    groups = {}
    for i, r in enumerate(rows):
        groups.setdefault(root(i), []).append(r["name"])
    return [sorted(g) for g in groups.values() if len(g) > 1]


def video_p25(row) -> float:
    for a in row.get("video_p25_watched_actions") or []:
        if a.get("action_type") == "video_view":
            return float(a.get("value", 0))
    return 0.0


def load_rows(acct, tok, days):
    since = (date.today() - timedelta(days=days)).isoformat()
    until = (date.today() - timedelta(days=1)).isoformat()
    ins = get_all(f"{acct}/insights", tok, level="ad", limit=500,
                  fields="ad_id,ad_name,adset_id,spend,impressions,frequency,ctr,actions,video_p25_watched_actions",
                  time_range=json.dumps({"since": since, "until": until}))
    if ins and "error" in ins[0]:
        raise SystemExit(f"⛔ insights: {ins[0]['error'].get('message')}")
    ads = get_all(f"{acct}/ads", tok, limit=200,
                  fields="id,effective_status,created_time,adset{optimization_goal,destination_type},creative{body,object_story_spec,asset_feed_spec}")
    meta = {a["id"]: a for a in ads if "id" in a}
    return ins, meta, ads, since, until


def build(ins, meta):
    rows = []
    for r in ins:
        spend = float(r.get("spend", 0) or 0)
        m = meta.get(r["ad_id"], {})
        goal = (m.get("adset") or {}).get("optimization_goal", "")
        q_event, q_label = QUALITY_EVENT.get(goal, (None, "-"))
        raw_event = RAW_EVENT.get(goal, q_event)
        if (m.get("adset") or {}).get("destination_type") in ("LEAD_FROM_IG_DIRECT", "LEAD_FROM_MESSENGER"):
            q_event, q_label = QUALITY_EVENT["CONVERSATIONS"]
        quality = action_value(r.get("actions"), q_event) if q_event else 0.0
        raw = action_value(r.get("actions"), raw_event) if raw_event else 0.0
        imps = float(r.get("impressions", 0) or 0)
        rows.append({
            "id": r["ad_id"], "name": r.get("ad_name", ""), "status": m.get("effective_status", "?"),
            "created": (m.get("created_time") or "")[:10], "goal": goal, "label": q_label,
            "spend": spend, "raw": raw, "quality": quality,
            "cpq": spend / quality if quality else None,
            "hook": 100 * video_p25(r) / imps if imps else None,
            "ctr": float(r.get("ctr", 0) or 0), "freq": float(r.get("frequency", 0) or 0),
            "opening": first_line(texts_of(m.get("creative") or {})),
        })
    return sorted(rows, key=lambda x: -x["spend"])


def summary(rows, ads, flags):
    total = sum(r["spend"] for r in rows)
    created = [datetime.strptime(a["created_time"], "%Y-%m-%dT%H:%M:%S%z") for a in ads if a.get("created_time")]
    newest = max(created) if created else None
    age = (datetime.now(timezone.utc) - newest).days if newest else None
    live = [r for r in rows if r["status"] == "ACTIVE" and r["spend"] >= MIN_SPEND]
    lines = [f"- **הוצאה בחלון:** ₪{total:,.2f} על {len(rows)} מודעות, מתוכן {len(live)} פעילות עם ₪{MIN_SPEND:.0f}+"]
    if age is not None:
        lines.append(f"- **המודעה החדשה האחרונה נוצרה לפני {age} ימים** ({newest:%Y-%m-%d})")
        if age > STALE_DAYS:
            flags.append(("WARN", f"אין מודעה חדשה {age} ימים (סף {STALE_DAYS}): מטא ממחזרת את אותו קריאייטיב"))
    if total and rows:
        top = rows[0]
        share = top["spend"] / total
        lines.append(f"- **ריכוז:** {100 * share:.0f}% מההוצאה במודעה אחת ({top['name']})")
        if share >= CONCENTRATION and len(rows) > 1:
            flags.append(("WARN", f"{100 * share:.0f}% מההוצאה במודעה אחת: מטא מצאה סוג אחד של אדם ומביאה רק אותו"))
    # כל מודעה שהוציאה כסף בחלון לימדה את מטא, ולכן הגיוון נמדד על כולן ולא רק על הפעילות.
    spent = [r for r in rows if r["spend"] >= MIN_SPEND and r["opening"]]
    for group in opening_groups(spent):
        flags.append(("WARN", f"{len(group)} מתוך {len(spent)} המודעות שהוציאו בחלון נפתחות כמעט באותה שורה "
                              f"({', '.join(group)}): בשביל מטא זה כמעט קריאייטיב אחד"))
    if live and not any(r["opening"] for r in live):
        flags.append(("INFO", "לא נמצא טקסט פתיחה במודעות הפעילות (קריאייטיב מבוסס-פוסט). לבדוק בעין"))
    return lines


def assets_section(acct, tok, out):
    vids = get_all(f"{acct}/advideos", tok, limit=100, max_pages=3, fields="id,title,length,created_time,format")
    out.append("\n## וידאו בספריית החשבון\n")
    if vids and "error" in vids[0]:
        out.append(f"⛔ {vids[0]['error'].get('message')}")
        return
    out.append("| וידאו | כותרת | אורך | רוחב x גובה | נוצר | שמיש |")
    out.append("|---|---|---|---|---|---|")
    for v in sorted(vids, key=lambda x: x.get("created_time", ""), reverse=True)[:40]:
        native = next((f for f in v.get("format") or [] if f.get("filter") == "native"), {})
        w, h = native.get("width"), native.get("height")
        ok = "כן" if w and w >= MIN_VIDEO_WIDTH else ("רוחב נמוך" if w else "?")
        out.append(f"| `{v['id']}` | {cell((v.get('title') or '')[:40])} | {float(v.get('length') or 0):.0f} שנ׳ "
                   f"| {w or '?'}x{h or '?'} | {(v.get('created_time') or '')[:10]} | {ok} |")


def main():
    ap = argparse.ArgumentParser(description="לוח קריאייטיב (קריאה בלבד)")
    ap.add_argument("account", help="act_XXXXXXXX")
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--assets", action="store_true", help="גם רשימת וידאו שמיש מספריית החשבון")
    args = ap.parse_args()
    acct = args.account if args.account.startswith("act_") else f"act_{args.account}"
    tok = token()
    info = get(acct, tok, fields="name")
    if "error" in info:
        raise SystemExit(f"⛔ {acct}: {info['error'].get('message')}")
    ins, meta, ads, since, until = load_rows(acct, tok, args.days)
    rows = build(ins, meta)
    flags = []
    out = [f"# לוח קריאייטיב: {info.get('name')} (`{acct}`), {since} עד {until}\n"]
    out += summary(rows, ads, flags)
    out.append("\n## דגלים\n")
    out += [f"- **{lvl}** {msg}" for lvl, msg in flags] or ["- אין דגלים."]
    out.append("\n## מודעות, לפי הוצאה\n")
    out.append("> הדירוג לפי **עלות לפנייה אמיתית**. hook = אחוז שצפו ב-25% מהסרטון: מדד תשומת לב, לא פנייה.\n")
    out.append("| מודעה | סטטוס | נוצרה | הוצאה | מה שמטא סופרת | פנייה אמיתית | ₪ לפנייה | hook | CTR | תדירות | פתיחה |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        cpq = f"₪{r['cpq']:.2f}" if r["cpq"] else "-"
        hook = f"{r['hook']:.1f}%" if r["hook"] else "-"
        out.append(f"| {cell(r['name'])} | {r['status']} | {r['created']} | ₪{r['spend']:,.2f} | {r['raw']:.0f} "
                   f"| {r['quality']:.0f} {r['label']} | {cpq} | {hook} | {r['ctr']:.2f}% | {r['freq']:.2f} "
                   f"| {cell(r['opening'][:60]) or '-'} |")
    if args.assets:
        assets_section(acct, tok, out)
    print("\n".join(out))


if __name__ == "__main__":
    main()
