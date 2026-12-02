#!/usr/bin/env python3
"""
בדיקה לפני עלייה: האם מודעה מוכנה לרוץ על כסף של לקוח.

למה זה קיים
------------
כלל שכתוב במסמך ולא נאכף לא עוצר מודעה חלשה. הכלי הזה עובר על כל מודעה, בודק אותה מול
הכללים (לא טקסט של פוסט אורגני, וידאו ברוחב 500+, לא לאפטם לקליקים, טופס עם פרט קשר),
ומחזיר PASS / WARN / FAIL עם סיבה.

מה נבדק בכל מודעה
------------------
1. תקלות שמטא כבר רשמה על המודעה (issues_info).
2. התוצאה שהאדסט מאפטם אליה: פנייה אמיתית, או קליק/מעורבות/לחיצה על כפתור.
3. הטקסט (מ-body, object_story_spec ו-asset_feed_spec, כולל כותרות, תיאורים וכרטיסי קרוסלה):
   האשטגים, תיוגים, טלפון בגוף, והאם זוהתה הצעה (לפי מילים; את "למי זה מיועד" שופטים בעין).
4. פוסט אורגני קיים שקודם (is_published של הפוסט).
5. וידאו צר מ-500 פיקסלים (איכות נמוכה; לפעמים גורר שגיאה 2643046, אבל לא חוסם הפצה בוודאות).
6. טופס לידים: פרט קשר, כוונה גבוהה, כפתור לצעד הבא.
7. Audience Network פתוח במיקומים.
8. שיפורי AI של מטא שמסומנים OPT_IN (בעיקר שכתוב טקסט).

⛔ קריאה בלבד. GET בלבד. הכלי לא מתקן, הוא מדווח.

לקוח רפואי (תקנות הרופאים (פרסומת אסורה), תשס"ט-2008, תקנה 3): בדיקת ההצעה מתהפכת. במקום להזהיר
כשאין מחיר או הנחה, הכלי נכשל כשיש. נדלק לבד בחשבון שמסומן medical ב-account-rules.json, או עם --medical.
זו בדיקה לפי מילים ולא ייעוץ משפטי.

שימוש:
    python3 ~/.claude/mutato/tools/ad_preflight.py act_XXXXXXXX
    python3 ~/.claude/mutato/tools/ad_preflight.py act_XXXXXXXX --ad <AD_ID>
    python3 ~/.claude/mutato/tools/ad_preflight.py act_XXXXXXXX --include-paused 14
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from account_guard import check_settings, in_scope, val  # noqa: E402
from meta_graph import (CONTACT_TYPES, RULES_PATH, classify_result, get, get_all,  # noqa: E402
                        page_token, token)

LIVE_STATUSES = ["ACTIVE", "WITH_ISSUES", "PENDING_REVIEW", "IN_PROCESS", "PREAPPROVED"]
# מודעה תחת קמפיין או אדסט כבוי מקבלת CAMPAIGN_PAUSED / ADSET_PAUSED ולא PAUSED.
PAUSED_STATUSES = ["PAUSED", "CAMPAIGN_PAUSED", "ADSET_PAUSED"]


def is_paused(ad: dict) -> bool:
    """מודעה שכובתה ונשארה עם תקלה מקבלת WITH_ISSUES ולא PAUSED, ולכן נבדק גם ה-status שלה עצמה."""
    return ad.get("effective_status") in PAUSED_STATUSES or ad.get("status", "ACTIVE") != "ACTIVE"


def account_rule(acct: str) -> dict:
    """חוקי החשבון מ-account-rules.json (מקור יחיד, גם ל"לקוח רפואי"). {} אם אין."""
    try:
        return json.load(open(RULES_PATH, encoding="utf-8"))["accounts"].get(acct) or {}
    except (OSError, ValueError, KeyError):
        print("⚠️ account-rules.json לא נקרא: בדיקת לקוח רפואי וחוקי החשבון כבויות בריצה הזו. --medical מדליק ידנית\n")
        return {}
MIN_VIDEO_WIDTH = 500
NO_NEXT_STEP_BUTTONS = {None, "", "NONE", "VIEW_WEBSITE", "VIEW_ON_FACEBOOK", "DOWNLOAD"}
AI_FEATURES_WARN = {"text_optimizations": "מטא משנה את הטקסט בלי אישור; מה יוצא בעברית לא נבדק",
                    "standard_enhancements": "חבילת שיפורים אוטומטית על הקריאייטיב"}
OFFER_WORDS = ["ניסיון", "הנחה", "חינם", "מתנה", "מבצע", "₪", 'ש"ח', "שקל", "מחיר", "%", "הטבה",
               "בלי התחייבות", "ללא התחייבות", "מקומות", "רק השבוע", "עד ה", "free", "trial", "discount", "offer"]
PHONE_RE = re.compile(r"(?:\+?972[\s-]?|0)(?:[2-489]|5\d|7\d)[\s-]?\d{3}[\s-]?\d{4}")
# תקנה 3: מחיר, מבצע, הנחה, מתנה או "כל טובת הנאה". מילה שלמה עם תחיליות (ו, ה, ב, ל, מ, ש, כ),
# כדי ש"מבצע" לא ייתפס בתוך "מבצעת" ו"הנחה" לא בתוך "הנחיה".
_HE_WORD = r"(?<![א-ת])[ובלמשהכ]{{0,3}}(?:{})(?![א-ת])"
MEDICAL_BANNED_RE = re.compile("|".join([
    r"₪", r"%", r'ש"ח', r"ש״ח", r"\b(?:free|discount|sale)\b",
    _HE_WORD.format(r"שקל(?:ים)?|מחיר(?:ים)?|תעריף|תעריפים|מבצע(?:ים)?|הנחה|הנחות|מתנה|מתנות|הטבה|הטבות|"
                    r"הגרלה|הגרלות|חינם"),
    r"(?:ללא|בלי) (?:עלות|תשלום)",
]), re.IGNORECASE)

AD_FIELDS = ("id,name,status,effective_status,updated_time,issues_info,"
             "campaign{name,special_ad_categories},"
             "adset{id,name,optimization_goal,destination_type,"
             "targeting{publisher_platforms,age_min,age_max,genders,geo_locations,targeting_automation,locales}},"
             "creative{id,body,object_type,effective_object_story_id,video_id,degrees_of_freedom_spec,"
             "object_story_spec,asset_feed_spec}")


def texts_of(creative: dict) -> list:
    out = [creative.get("body") or ""]
    oss = creative.get("object_story_spec") or {}
    for key in ("link_data", "video_data", "photo_data"):
        d = oss.get(key) or {}
        out += [d.get(f) or "" for f in ("message", "caption", "name", "description", "title", "link_description")]
        for card in d.get("child_attachments") or []:
            out += [card.get("name") or "", card.get("description") or ""]
    afs = creative.get("asset_feed_spec") or {}
    for key in ("bodies", "titles", "descriptions"):
        out += [b.get("text") or "" for b in afs.get(key) or []]
    return [t for t in out if t.strip()]


def video_ids_of(creative: dict) -> set:
    ids = {creative.get("video_id")}
    oss = creative.get("object_story_spec") or {}
    ids.add((oss.get("video_data") or {}).get("video_id"))
    ids |= {v.get("video_id") for v in (creative.get("asset_feed_spec") or {}).get("videos") or []}
    return {i for i in ids if i}


def form_ids_of(creative: dict) -> set:
    return set(re.findall(r'"lead_gen_form_id":\s*"?(\d+)', json.dumps(creative)))


def check_text(texts, findings, medical=False):
    if not texts:
        findings.append(("WARN", "לא נמצא טקסט במודעה. לבדוק בעין בתצוגה המקדימה"))
        return
    joined = "\n".join(texts)
    hashtags = re.findall(r"#\w+", joined)
    mentions = re.findall(r"@[\w.]+", joined)
    if len(hashtags) >= 2:
        findings.append(("WARN", f"{len(hashtags)} האשטגים בגוף: טקסט של פוסט אורגני ולא של מודעה"))
    if mentions:
        findings.append(("WARN", f"תיוגים בגוף ({', '.join(mentions[:4])}): מסיטים קליקים לפרופילים אחרים"))
    if PHONE_RE.search(joined):
        findings.append(("WARN", "טלפון בגוף הטקסט: פונים עוקפים את הערוץ שנמדד, והפנייה לא נספרת"))
    if medical:
        hits = sorted({m.group(0).strip() for m in MEDICAL_BANNED_RE.finditer(joined)})
        if hits:
            findings.append(("FAIL", f"לקוח רפואי, תקנה 3: מחיר, הנחה, טובת הנאה או טענת אחוזים בנוסח ({', '.join(hits[:6])}). "
                                     "לא מעלים בלי חוות דעת של עורך דין. "
                                     "'%' יכול להיות גם טענת תוצאה ולא מחיר, לבדוק בעין"))
    elif not any(w.lower() in joined.lower() for w in OFFER_WORDS):
        findings.append(("WARN", "לא זוהתה הצעה (בדיקה לפי מילים). לשפוט בעין: מה מקבלים ולמה עכשיו"))


def check_videos(creative, tok, findings):
    for vid in video_ids_of(creative):
        v = get(vid, tok, fields="format")
        widths = [f.get("width") for f in v.get("format") or [] if f.get("width")]
        if "error" in v or not widths:
            findings.append(("INFO", f"לא נקרא רוחב לווידאו {vid}. לבדוק בממשק"))
        elif max(widths) < MIN_VIDEO_WIDTH:
            # WARN ולא FAIL: אותו קובץ צר יכול לרוץ במודעה אחת ולקבל 2643046 במודעה אחרת.
            findings.append(("WARN", f"וידאו {vid} ברוחב {max(widths)}px, מתחת ל-{MIN_VIDEO_WIDTH}: איכות נמוכה, "
                                     "ולפעמים גורר שגיאה 2643046. לא חוסם הפצה בוודאות"))


def check_post(creative, tok, findings) -> set:
    """בודק אם הפוסט אורגני, ומחזיר מזהי טופס מה-CTA של הפוסט (בקריאייטיב מבוסס-פוסט הם לא בקריאייטיב)."""
    story = creative.get("effective_object_story_id")
    if not story or "_" not in story:
        return set()
    ptok, _ = page_token(story.split("_")[0], tok)
    if not ptok:
        return set()
    p = get(story, ptok, fields="is_published,call_to_action")
    if p.get("is_published"):
        findings.append(("WARN", "פוסט אורגני קיים שקודם: גורר האשטגים, תיוגים ותגובות ישנות, ואין CTA נקי"))
    return form_ids_of(p.get("call_to_action") or {})


def check_forms(form_ids, adset, tok, findings):
    if adset.get("destination_type") == "ON_AD" and not form_ids:
        findings.append(("WARN", "אדסט טופס לידים, אבל לא נמצא מזהה טופס במודעה. לבדוק בממשק"))
    for fid in form_ids:
        f = get(fid, tok, fields="questions,is_optimized_for_quality,thank_you_page{button_type}")
        if "error" in f:
            findings.append(("INFO", f"טופס {fid} לא נקרא: {f['error'].get('message')}"))
            continue
        types = {q.get("type") for q in f.get("questions") or []}
        if not types & CONTACT_TYPES:
            findings.append(("FAIL", f"טופס {fid} בלי טלפון או מייל: מטא תספור לחיצה כליד"))
        if not f.get("is_optimized_for_quality"):
            findings.append(("WARN", f"טופס {fid} מוגדר לנפח ולא לכוונה גבוהה"))
        if "CUSTOM" not in types:
            findings.append(("WARN", f"טופס {fid} בלי שאלה משלנו: אין שום סינון"))
        button = (f.get("thank_you_page") or {}).get("button_type")
        if button in NO_NEXT_STEP_BUTTONS:
            findings.append(("WARN", f"טופס {fid}: אחרי השליחה אין כפתור לקביעה או לוואטסאפ (כפתור: {button or 'אין'})"))
    if adset.get("destination_type") in ("LEAD_FROM_IG_DIRECT", "LEAD_FROM_MESSENGER"):
        findings.append(("WARN", "ליד מזרימת הודעות: להריץ lead_reality_check ולוודא שנאסף טלפון ולא רק לחיצה"))


def check_rules(ad, rule, findings):
    """הגדרות האדסט מול חוקי החשבון, אותה בדיקה של account_guard. Audience Network כבר נבדק כאן למטה."""
    camp = ad.get("campaign") or {}
    if not rule or not in_scope(camp.get("name"), rule):
        return
    level = {"🔴": "FAIL", "🟡": "WARN", "ℹ️": "INFO"}

    def add(lvl, key, msg, action=""):
        if not key.startswith("an:"):
            findings.append((level[lvl], f"חוק חשבון: {msg}" + (f" ({action})" if action else "")))
    check_settings({**(ad.get("adset") or {}), "id": (ad.get("adset") or {}).get("id", "?")}, camp, rule, add)


def check_ad(ad, tok, medical=False, rule=None) -> list:
    findings = []
    issues = {(i.get("error_code"), i.get("error_summary")) for i in ad.get("issues_info") or []}
    for code, summary in sorted(issues, key=str):
        findings.append(("FAIL", f"תקלה פתוחה {code}: {summary}"))
    check_rules(ad, rule, findings)
    adset = ad.get("adset") or {}
    level, meaning = classify_result(adset.get("optimization_goal"), adset.get("destination_type"))
    if level == "none" and adset.get("optimization_goal") in ((rule or {}).get("allowed_goals") or []):
        findings.append(("INFO", f"האדסט מאפטם ל-{adset.get('optimization_goal')}: קמפיין מודעות, מותר בחוקי החשבון"))
    elif level == "none":
        findings.append(("FAIL", f"האדסט מאפטם ל-{adset.get('optimization_goal')}: {meaning}"))
    creative = ad.get("creative") or {}
    check_text(texts_of(creative), findings, medical)
    post_forms = check_post(creative, tok, findings)
    check_videos(creative, tok, findings)
    check_forms(form_ids_of(creative) | post_forms, adset, tok, findings)
    platforms = ((adset.get("targeting") or {}).get("publisher_platforms"))
    if platforms is None or "audience_network" in platforms:
        findings.append(("WARN", "Audience Network פתוח בהגדרה (מיקומים אוטומטיים). לבדוק בפילוח "
                                 "publisher_platform אם הוא מקבל הוצאה"))
    feats = ((creative.get("degrees_of_freedom_spec") or {}).get("creative_features_spec") or {})
    on = [k for k, v in feats.items() if (v or {}).get("enroll_status") == "OPT_IN"]
    for k in on:
        if k in AI_FEATURES_WARN:
            findings.append(("WARN", f"שיפור AI פעיל `{k}`: {AI_FEATURES_WARN[k]}"))
    others = [k for k in on if k not in AI_FEATURES_WARN]
    if others:
        findings.append(("INFO", "שיפורי AI נוספים פעילים: " + ", ".join(others)))
    return findings


def verdict(findings) -> str:
    levels = {lvl for lvl, _ in findings}
    return "FAIL" if "FAIL" in levels else "WARN" if "WARN" in levels else "PASS"


def main():
    ap = argparse.ArgumentParser(description="בדיקה לפני עלייה (קריאה בלבד)")
    ap.add_argument("account", help="act_XXXXXXXX")
    ap.add_argument("--ad", action="append", default=[], help="מזהה מודעה (אפשר כמה פעמים)")
    ap.add_argument("--include-paused", type=int, metavar="DAYS", default=0,
                    help="לכלול מודעות מושהות (גם תחת קמפיין או אדסט כבוי) שעודכנו ב-N הימים האחרונים")
    ap.add_argument("--medical", action="store_true",
                    help="לקוח רפואי: FAIL על מחיר או הנחה בנוסח, במקום WARN על היעדר הצעה")
    args = ap.parse_args()
    acct = args.account if args.account.startswith("act_") else f"act_{args.account}"
    rule = account_rule(acct)
    medical = args.medical or bool(val(rule, "medical"))
    tok = token()

    if args.ad:
        ads = [get(a, tok, fields=AD_FIELDS) for a in args.ad]
    else:
        statuses = LIVE_STATUSES + (PAUSED_STATUSES if args.include_paused else [])
        ads = get_all(f"{acct}/ads", tok, limit=100, fields=AD_FIELDS, effective_status=json.dumps(statuses))
        if args.include_paused:
            since = datetime.now(timezone.utc) - timedelta(days=args.include_paused)
            ads = [a for a in ads if not is_paused(a) or
                   datetime.strptime(a["updated_time"], "%Y-%m-%dT%H:%M:%S%z") >= since]
        else:
            ads = [a for a in ads if not is_paused(a)]
    ads = [a for a in ads if "error" not in a] or ads
    if ads and "error" in ads[0]:
        raise SystemExit(f"⛔ {ads[0]['error'].get('message')}")
    if not ads:
        raise SystemExit("⛔ לא נמצאו מודעות לבדיקה. זה לא PASS: טיוטה שעוד לא פורסמה לא נראית ב-Graph")

    print(f"# בדיקה לפני עלייה: `{acct}`, {len(ads)} מודעות" + (" (לקוח רפואי, תקנה 3)" if medical else "") + "\n")
    worst = "PASS"
    for ad in ads:
        findings = check_ad(ad, tok, medical, rule)
        v = verdict(findings)
        worst = v if v == "FAIL" or (v == "WARN" and worst == "PASS") else worst
        adset = ad.get("adset") or {}
        print(f"## {v} · {ad.get('name')} (`{ad.get('id')}`, {ad.get('effective_status')})")
        print(f"אדסט: {adset.get('name')} · {adset.get('optimization_goal')} / {adset.get('destination_type') or '-'}\n")
        order = {"FAIL": 0, "WARN": 1, "INFO": 2}
        for lvl, msg in sorted(findings, key=lambda x: order[x[0]]):
            print(f"- **{lvl}** {msg}")
        if not findings:
            print("- אין ממצאים.")
        print()
    sys.exit(1 if worst == "FAIL" else 0)


if __name__ == "__main__":
    main()
