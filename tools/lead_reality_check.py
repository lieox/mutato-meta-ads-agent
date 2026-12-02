#!/usr/bin/env python3
"""
בדיקת מציאות לידים: מה מטא סופרת כ"תוצאה" בחשבון, ומה זה באמת.

למה זה קיים
------------
בזרימת הודעות באינסטגרם או במסנג'ר, "ליד" יכול להיות לחיצה על כפתור תשובה מוכנה, בלי שם
ובלי טלפון. מטא סופרת כל לחיצה כזו כליד ומאפטמת להביא עוד לוחצים, ועלות לליד נראית מצוין.
הכלי הזה מראה, לכל אדסט פעיל, מה נספר, ולכל טופס, מה האנשים באמת ענו.

מה הוא מציג
------------
1. לכל אדסט פעיל: מטרת האופטימיזציה, מה נספר בפועל, הוצאה, ומשפך השיחה או החיוג.
2. לכל טופס לידים של העמודים הפעילים: שאלות, כוונה גבוהה או נפח, כפתור אחרי השליחה,
   התפלגות תשובות, שעות כניסה (שעון ישראל), ואיזו מודעה הביאה את הלידים.
3. דגלים: תוצאה שאינה פנייה, ליד בלי פרט קשר, תשובה אחת ששולטת, ריכוז במודעה אחת.

⛔ קריאה בלבד. GET בלבד.
⛔ פרטיות: שם, טלפון, מייל ושאר שדות מזהים לא נקראים לפלט לעולם. תשובות טקסט חופשי
   מוצגות רק עם --show-text, רק במסוף, עם מספרים ומיילים מוסתרים, ולעולם לא נשמרות לקובץ.
⚠️ API הלידים של מטא מחזיר רק 90 יום אחורה.

שימוש:
    python3 ~/.claude/mutato/tools/lead_reality_check.py act_XXXXXXXX
    python3 ~/.claude/mutato/tools/lead_reality_check.py act_XXXXXXXX --days 30 --save
    python3 ~/.claude/mutato/tools/lead_reality_check.py act_XXXXXXXX --show-text
"""

import argparse
import collections
import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meta_graph import (CONTACT_TYPES, PII_TYPES, REPORTS, action_value, classify_result,  # noqa: E402
                        get, get_all, page_token, token)

IL = ZoneInfo("Asia/Jerusalem")
REPORT_DIR = os.path.join(REPORTS, "leads")
NO_NEXT_STEP_BUTTONS = {None, "", "NONE", "VIEW_WEBSITE", "VIEW_ON_FACEBOOK", "DOWNLOAD"}
LATE_HOURS = {21, 22, 23, 0, 1}
OTHER = "תשובה אחרת (לא מוצגת)"

A = {
    "lead": "lead",
    "conv": "onsite_conversion.messaging_conversation_started_7d",
    "depth2": "onsite_conversion.messaging_user_depth_2_message_send",
    "depth5": "onsite_conversion.messaging_user_depth_5_message_send",
    "calls": "click_to_call_native_call_placed",
    "calls20": "click_to_call_native_20s_call_connect",
    "calls60": "click_to_call_native_60s_call_connect",
}


def mask(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[מייל]", text)
    text = re.sub(r"(?:https?://|www\.|wa\.me/)\S+", "[קישור]", text)
    return re.sub(r"\+?\d(?:[\s\-./()]*\d){5,}", "[מספר]", text)


def cell(text) -> str:
    """תא בטבלת Markdown: רק \\| מבריח צינור."""
    return str(text).replace("|", "\\|")


def pct(a, b) -> str:
    return f"{100 * a / b:.0f}%" if b else "-"


def adset_section(acct, tok, days, flags, out):
    since = (date.today() - timedelta(days=days)).isoformat()
    until = (date.today() - timedelta(days=1)).isoformat()
    adsets = get_all(f"{acct}/adsets", tok, limit=200,
                     fields="id,name,optimization_goal,destination_type,promoted_object,campaign{name}",
                     effective_status=json.dumps(["ACTIVE"]))
    if adsets and "error" in adsets[0]:
        out.append(f"⛔ שליפת אדסטים נכשלה: {adsets[0]['error'].get('message')}")
        return set()
    ins = get_all(f"{acct}/insights", tok, level="adset", limit=500,
                  fields="adset_id,spend,actions",
                  time_range=json.dumps({"since": since, "until": until}))
    by_id = {r["adset_id"]: r for r in ins if "adset_id" in r}
    pages = set()
    out.append(f"## אדסטים פעילים ({len(adsets)}), {since} עד {until}\n")
    if not adsets:
        out.append("אין אדסט פעיל.\n")
        return pages
    out.append("| אדסט | מטרה / יעד | מה נספר בפועל | הוצאה | המספרים |")
    out.append("|---|---|---|---|---|")
    for s in adsets:
        goal, dest = s.get("optimization_goal"), s.get("destination_type")
        level, meaning = classify_result(goal, dest)
        pid = (s.get("promoted_object") or {}).get("page_id")
        if pid:
            pages.add(pid)
        r = by_id.get(s["id"], {})
        spend = float(r.get("spend", 0) or 0)
        acts = r.get("actions")
        v = {k: action_value(acts, t) for k, t in A.items()}
        if goal == "CONVERSATIONS":
            nums = (f"{v['conv']:.0f} שיחות · {v['depth2']:.0f} הגיעו להודעה שנייה ({pct(v['depth2'], v['conv'])})"
                    f" · {v['depth5']:.0f} לחמישית")
            if v["conv"] >= 5 and v["depth2"] / v["conv"] < 0.5:
                flags.append(("WARN", s["name"], f"רוב השיחות נגמרות בהודעה הראשונה: {pct(v['depth2'], v['conv'])} המשיכו"))
        elif goal == "QUALITY_CALL":
            nums = f"{v['calls']:.0f} חיוגים · {v['calls20']:.0f} מעל 20 שנ׳ · {v['calls60']:.0f} מעל דקה"
            if v["calls"] >= 5 and v["calls20"] / v["calls"] < 0.5:
                flags.append(("WARN", s["name"], f"רוב החיוגים קצרים מ-20 שניות ({pct(v['calls20'], v['calls'])} עברו)"))
        else:
            nums = f"{v['lead']:.0f} לידים" + (f" · ₪{spend / v['lead']:.2f} לליד" if v["lead"] else "")
        if level == "none":
            flags.append(("FAIL", s["name"], f"התוצאה אינה פנייה ({goal}): {meaning}"))
        elif dest in ("LEAD_FROM_IG_DIRECT", "LEAD_FROM_MESSENGER"):
            flags.append(("WARN", s["name"], "ליד מזרימת הודעות: לבדוק בסעיף הטפסים אם נאסף טלפון"))
        out.append(f"| {cell(s['name'])} | {goal} / {dest or '-'} | {cell(meaning)} | ₪{spend:,.2f} | {cell(nums)} |")
    out.append("")
    return pages


def form_section(page_id, tok, days, show_text, flags, out, saved_text_note):
    ptok, pname = page_token(page_id, tok)
    out.append(f"## טפסים בעמוד {pname} (`{page_id}`)\n")
    if not ptok:
        out.append("⛔ אין טוקן עמוד, אי אפשר לקרוא טפסים.\n")
        return
    forms = get_all(f"{page_id}/leadgen_forms", ptok, limit=100,
                    fields="id,name,status,is_optimized_for_quality,questions,thank_you_page{button_type},leads_count,created_time")
    if forms and "error" in forms[0]:
        out.append(f"⛔ {forms[0]['error'].get('message')}\n")
        return
    cutoff = datetime.now(IL) - timedelta(days=days)
    shown = 0
    for f in forms:
        leads = get_all(f"{f['id']}/leads", ptok, limit=100,
                        fields="created_time,field_data,ad_name,is_organic") if f.get("leads_count") else []
        if leads and "error" in leads[0]:
            out.append(f"### {f['name']}: ⛔ {leads[0]['error'].get('message')}\n")
            continue
        if not leads:
            continue
        shown += 1
        qs = f.get("questions") or []
        qtype = {q.get("key"): q.get("type") for q in qs}
        options = {q.get("key"): {o["key"]: o.get("value", o["key"]) for o in q.get("options") or []} for q in qs}
        has_contact = any(q.get("type") in CONTACT_TYPES for q in qs)
        button = (f.get("thank_you_page") or {}).get("button_type")
        times = [datetime.strptime(x["created_time"], "%Y-%m-%dT%H:%M:%S%z").astimezone(IL) for x in leads]
        recent = sum(1 for t in times if t >= cutoff)
        hours = collections.Counter(t.hour for t in times)
        late = sum(hours[h] for h in LATE_HOURS)
        months = collections.Counter(t.strftime("%Y-%m") for t in times)
        ads = collections.Counter(x.get("ad_name") or "?" for x in leads)
        organic = sum(1 for x in leads if x.get("is_organic"))
        answers = collections.defaultdict(collections.Counter)
        free_text = collections.defaultdict(list)
        for x in leads:
            for fd in x.get("field_data") or []:
                key = fd.get("name")
                if qtype.get(key) in PII_TYPES or key in ("full_name", "phone_number", "email"):
                    continue
                val = (fd.get("values") or [""])[0]
                known = options.get(key) or {}
                if val in known:
                    answers[key][known[val]] += 1
                elif val in known.values():
                    answers[key][val] += 1
                else:  # טקסט חופשי, גם כשהוקלד בשאלה עם אפשרויות: לא יוצא להתפלגות
                    if known:
                        answers[key][OTHER] += 1
                    free_text[key].append(val)

        out.append(f"### {f['name']} (`{f['id']}`), {f.get('status')}\n")
        out.append("- **שאלות:** " + " · ".join(
            f"{q.get('label') or q.get('key')} [{q.get('type')}{', ' + str(len(q.get('options') or [])) + ' אפשרויות' if q.get('options') else ''}]"
            for q in qs))
        out.append(f"- **כוונה גבוהה:** {'כן' if f.get('is_optimized_for_quality') else 'לא (טופס נפח)'} · "
                   f"**פרט קשר בטופס:** {'כן' if has_contact else 'לא'} · **כפתור אחרי שליחה:** {button or 'אין'}")
        out.append(f"- **לידים:** {len(leads)} ב-90 יום, {recent} ב-{days} הימים האחרונים · לפי חודש: "
                   + ", ".join(f"{m}: {c}" for m, c in sorted(months.items()))
                   + (f" · {organic} אורגניים" if organic else ""))
        out.append(f"- **שעות (שעון ישראל):** {late} מתוך {len(leads)} ({pct(late, len(leads))}) בין 21:00 ל-02:00 · "
                   + " ".join(f"{h:02d}:{hours[h]}" for h in range(24) if hours[h]))
        out.append("- **לפי מודעה:** " + " · ".join(f"{a}: {c}" for a, c in ads.most_common(8)))
        for key, cnt in answers.items():
            total = sum(cnt.values())
            out.append(f"- **תשובות ל\"{key}\":** " + " · ".join(f"{v}: {c} ({pct(c, total)})" for v, c in cnt.most_common()))
            top_v, top_c = cnt.most_common(1)[0]
            if top_v != OTHER and total >= 10 and top_c / total >= 0.8:
                flags.append(("WARN", f['name'], f"תשובה אחת שולטת: \"{top_v}\" ב-{pct(top_c, total)} מהלידים"))
        for key, vals in free_text.items():
            out.append(f"- **טקסט חופשי \"{key}\":** {len(vals)} תשובות"
                       + ("" if show_text else " (לא מוצגות; `--show-text` מציג במסוף בלבד)"))
            if show_text:
                saved_text_note.append((f['name'], key, [mask(v)[:80] for v in vals[:40]]))
        out.append("")

        if not has_contact:
            flags.append(("FAIL", f['name'], "הליד לא כולל טלפון או מייל: מטא סופרת בחירה בכפתור כליד"))
        elif not f.get("is_optimized_for_quality"):
            flags.append(("WARN", f['name'], "טופס נפח ולא כוונה גבוהה"))
        if button in NO_NEXT_STEP_BUTTONS:
            flags.append(("WARN", f['name'], f"אין צעד הבא ישיר אחרי השליחה (כפתור: {button or 'אין'})"))
        if len(leads) >= 10 and late / len(leads) >= 0.3:
            flags.append(("INFO", f['name'], f"{pct(late, len(leads))} מהלידים נכנסו בלילה: מענה למחרת פוגש ליד שהתקרר"))
        top_ad, top_ad_c = ads.most_common(1)[0]
        if len(leads) >= 10 and top_ad_c / len(leads) >= 0.8 and len(ads) >= 1:
            flags.append(("WARN", f['name'], f"{pct(top_ad_c, len(leads))} מהלידים ממודעה אחת ({top_ad}): אין גיוון קריאייטיב"))
    if not shown:
        out.append("אין טופס עם לידים ב-90 הימים האחרונים.\n")


def main():
    ap = argparse.ArgumentParser(description="בדיקת מציאות לידים (קריאה בלבד)")
    ap.add_argument("account", help="act_XXXXXXXX")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--save", action="store_true", help=f"שמירה ל-{REPORT_DIR}")
    ap.add_argument("--show-text", action="store_true", help="תשובות טקסט חופשי במסוף בלבד, מוסתרות")
    ap.add_argument("--no-forms", action="store_true", help="בלי טפסי לידים של העמוד: כשחסרה הרשאה לעמוד, או כשלא רוצים לקרוא טפסים")
    args = ap.parse_args()
    acct = args.account if args.account.startswith("act_") else f"act_{args.account}"
    tok = token()
    info = get(acct, tok, fields="name,account_status")
    if "error" in info:
        raise SystemExit(f"⛔ {acct}: {info['error'].get('message')}")

    out, flags, texts = [], [], []
    out.append(f"# בדיקת מציאות לידים: {info.get('name')} (`{acct}`)\n")
    out.append(f"> הופק {datetime.now(IL):%Y-%m-%d %H:%M} (שעון ישראל), קריאה בלבד. לידים: 90 יום אחורה (מגבלת מטא).\n")
    pages = adset_section(acct, tok, args.days, flags, out)
    for pid in ([] if args.no_forms else sorted(pages)):
        form_section(pid, tok, args.days, args.show_text, flags, out, texts)

    order = {"FAIL": 0, "WARN": 1, "INFO": 2}
    head = ["## דגלים\n"]
    if flags:
        head += [f"- **{lvl}** · {where}: {msg}" for lvl, where, msg in sorted(flags, key=lambda x: order[x[0]])]
    else:
        head.append("- אין דגלים.")
    head.append("")
    report = "\n".join(out[:2] + head + out[2:])
    print(report)
    for fname, key, vals in texts:
        print(f"\n--- טקסט חופשי (לא נשמר): {fname} / {key}")
        for v in vals:
            print(f"  · {v}")
    if args.save:
        os.makedirs(REPORT_DIR, exist_ok=True)
        path = os.path.join(REPORT_DIR, f"{date.today().isoformat()}-{acct}.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(report + "\n")
        print(f"\nנשמר: {path}")
    sys.exit(1 if any(lvl == "FAIL" for lvl, _, _ in flags) else 0)


if __name__ == "__main__":
    main()
