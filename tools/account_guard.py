#!/usr/bin/env python3
"""
שומר החשבון: משווה את מה שרץ עכשיו בכל חשבון מטא לחוקי החשבון שלו.

למה זה קיים
------------
הכלי משווה את החשבון החי לחוקים שלו (הגדרות, תקציב, קריאייטיב, הפצה), ומסמן ממצא שחוזר
יום אחרי יום.

מה הוא בודק (לכל חשבון שב-account-rules.json, ולכל עסק בתוך חשבון משותף)
------------------------------------------------------------------------
1. מצב החשבון (חוב פתוח, השבתה) והאם הפרסום עצר אתמול אחרי שבוע עם הוצאה.
2. מודעות פסולות, אדסט חי בלי מודעה רצה, וקמפיין חי בלי אדסט חי.
3. הגדרות כל אדסט חי מול החוקים: מטרת אופטימיזציה, Advantage+ audience, גיל, מגדר,
   רדיוס, שפות חובה, Audience Network.
4. תקציב יומי חי מול התקרה, וצפי הוצאה מול תקציב פיילוט (לפי היתרה בתקציבי התקופה).
5. עלות לתוצאה אמיתית ב-7 ימים, מול יעד מאושר או מול 30 הימים של החשבון עצמו.
6. מודעה שואבת (30%+ מהאדסט, ₪60+, אפס תוצאות), רעב לקריאייטיב, ומודעה אחת שלוקחת הכל.
7. הגדרות אדסט שהשתנו מאז הריצה הקודמת (בידיים, או על ידי מטא).
8. מספרי העסק (business_outcomes.py) ליד מספרי מטא. 🔴 כשאין מספרים 14 יום.
9. קצב שינויים: ימי שינוי מהותי ב-30 יום מיומן הפעילות של מטא (כולל ידני). 🟡 על יותר מיום
   אחד ב-14 יום.
10. מי באמת הביא את התוצאות (גיל ומגדר). 🟡 כשפלח מחוץ ל-audience_intent מביא 25%+.
11. סכנת עזיבה: תלונה פתוחה או מ-30 הימים האחרונים, יחד עם עלות עולה, קריאייטיב ישן או
    היעדר מספרי עסק. 🔴

כל ממצא נושא "יום N ברצף" כשהוא חוזר. ריצה שנכשלה בקריאה לא מאפסת רצפים ולא דורסת הגדרות.

⛔ קריאה בלבד. GET בלבד. הכלי לא מתקן, הוא מדווח.
⛔ החוקים חיים ב-knowledge/account-rules.json, לא כאן.

שימוש:
    python3 ~/.claude/mutato/tools/account_guard.py --all
    python3 ~/.claude/mutato/tools/account_guard.py act_XXXXXXXX
    python3 ~/.claude/mutato/tools/account_guard.py --all --json ~/.claude/mutato/reports/guard.json
"""

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meta_graph import REPORTS, action_value, get, get_all, load_rules, token  # noqa: E402
from business_outcomes import funnel_for, latest  # noqa: E402

STATE_PATH = os.path.join(REPORTS, "guard-state.json")
CHECKED_ROLES = {"paid", "supervised"}  # supervised: מנוהל על ידי מישהו אחר, קריאה בלבד
LIVE = ["ACTIVE", "WITH_ISSUES", "PENDING_REVIEW", "IN_PROCESS"]
ACCOUNT_STATUS = {2: "מושבת", 3: "חוב פתוח (UNSETTLED)", 7: "בבדיקת סיכון", 8: "ממתין לסליקה",
                  9: "תקופת חסד", 100: "ממתין לסגירה", 101: "סגור"}
DEPTH2 = "onsite_conversion.messaging_user_depth_2_message_send"
# התוצאה האמיתית לפי מטרה ויעד. None = קמפיין מודעות, אין פנייה למדוד.
REAL_BY_GOAL = {
    ("CONVERSATIONS", "*"): DEPTH2,
    ("LEAD_GENERATION", "ON_AD"): "lead",
    ("LEAD_GENERATION", "LEAD_FROM_IG_DIRECT"): DEPTH2,
    ("LEAD_GENERATION", "LEAD_FROM_MESSENGER"): DEPTH2,
    ("QUALITY_LEAD", "ON_AD"): "lead",
    ("QUALITY_CALL", "*"): "click_to_call_native_20s_call_connect",
    ("OFFSITE_CONVERSIONS", "*"): "offsite_conversion.fb_pixel_lead",
}
LEVEL_ORDER = {"🔴": 0, "🟡": 1, "ℹ️": 2}
PUMP_SHARE, PUMP_MIN_ILS = 0.30, 60
MIN_RESULTS_FOR_BASELINE = 10
# שינוי מהותי ביומן הפעילות של מטא (object_type: CAMPAIGN = אדסט, CAMPAIGN_GROUP = קמפיין, ADGROUP = מודעה).
# מודעה חדשה ליד הישנה אינה שינוי מהותי (שיטת הטורניר). תקציב נחשב רק בקפיצה של יותר מ-20%.
MATERIAL_EVENTS = {"update_ad_set_target_spec", "update_ad_set_optimization_goal", "update_ad_set_bid_strategy",
                   "update_ad_set_bid_amount", "create_ad_set", "create_campaign_group", "update_ad_creative"}
BUDGET_EVENTS = {"update_ad_set_budget", "update_campaign_budget"}
BUDGET_STEP = 0.20
AGE_BUCKETS = {"13-17": (13, 17), "18-24": (18, 24), "25-34": (25, 34), "35-44": (35, 44),
               "45-54": (45, 54), "55-64": (55, 64), "65+": (65, 120)}
GENDER_NAME = {"female": "נשים", "male": "גברים", "unknown": "לא ידוע"}
GENDER_CODE = {"male": 1, "female": 2}


def real_action(goal, dest, override=None):
    """override = {"action": ..., "goals": [...]} מחוקי החשבון, חל רק על המטרות שברשימה."""
    if override and override.get("action") and goal in (override.get("goals") or []):
        return override["action"]
    return REAL_BY_GOAL.get((goal, dest)) or REAL_BY_GOAL.get((goal, "*"))


def rows(result, errors, what):
    """get_all מחזיר [dict שגיאה] כשנכשל. רושם את השגיאה ומחזיר רשימה ריקה."""
    if result and "error" in result[0]:
        errors.append(f"{what}: {result[0]['error'].get('message')}")
        return []
    return result


def val(rule, key):
    """ערך חוק: {"value": X, "source": ...} או X ישירות."""
    v = rule.get(key)
    return v.get("value") if isinstance(v, dict) and "value" in v else v


def sure(source, level="🔴"):
    """ערך שמסומן 'הנחה' (לא אושר) לא מעלה ממצא מעל 🟡."""
    return "🟡" if str(source or "").startswith("הנחה") else level


def current_cap(rule, today):
    cap = None
    for c in sorted(rule.get("budget_caps") or [], key=lambda c: c["from"]):
        if c["from"] <= today.isoformat():
            cap = c
    return cap


def src(rule, key):
    """המקור של חוק: {"value": X, "source": ...}, או <key>_source לצד ערך פשוט."""
    v = rule.get(key)
    return v.get("source") if isinstance(v, dict) else rule.get(f"{key}_source")


def in_scope(campaign_name, rule):
    names = (rule.get("scope") or {}).get("campaign_name_contains")
    return not names or any(n in (campaign_name or "") for n in names)


def scope_label(campaign_name, rule):
    for s in rule.get("scopes") or []:
        if any(n in (campaign_name or "") for n in s["campaign_name_contains"]):
            return s["label"]
    return rule["client"]


def radii_km(geo):
    out = []
    for key in ("custom_locations", "cities", "places", "addresses"):
        for x in geo.get(key) or []:
            r = x.get("radius")
            if r is not None:
                out.append(round(float(r) * (1.609 if x.get("distance_unit") == "mile" else 1), 1))
    return out


def fingerprint(adset):
    t = adset.get("targeting") or {}
    return {
        "goal": adset.get("optimization_goal"), "dest": adset.get("destination_type"),
        "budget": adset.get("daily_budget"), "age": [t.get("age_min"), t.get("age_max")],
        "genders": sorted(t.get("genders") or []), "aa": (t.get("targeting_automation") or {}).get("advantage_audience"),
        "radius_km": sorted(radii_km(t.get("geo_locations") or {})), "platforms": sorted(t.get("publisher_platforms") or []),
        "locales": sorted(t.get("locales") or []),
    }


def ended(stamp, now):
    if not stamp:
        return False
    try:
        return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z") <= now
    except ValueError:
        return False


def ils(minor):
    try:
        return round(float(minor) / 100, 2) if minor else 0.0
    except (TypeError, ValueError):
        return 0.0


def check_settings(adset, camp, rule, add):
    """הגדרות אדסט מול חוקי החשבון. משותף ל-ad_preflight."""
    name, t = adset.get("name"), adset.get("targeting") or {}
    goal = adset.get("optimization_goal")
    allowed = rule.get("allowed_goals")
    if allowed and goal and goal not in allowed:
        add(sure(src(rule, "allowed_goals")), f"goal:{adset['id']}", f"אדסט '{name}' מאפטם ל-{goal}, ולא לאחת המטרות המותרות ({', '.join(allowed)})",
            "לבדוק מי שינה ולמה. אם זו טעות, להחזיר, באישור")
    want_aa = val(rule, "advantage_audience")
    have_aa = (t.get("targeting_automation") or {}).get("advantage_audience")
    aa_rule = rule.get("advantage_audience")
    aa_excepted = isinstance(aa_rule, dict) and any(
        e.get("adset_id") == adset.get("id") for e in aa_rule.get("exceptions") or [])
    if want_aa is not None and have_aa is not None and str(have_aa) != str(want_aa) and not aa_excepted:
        add(sure(src(rule, "advantage_audience")), f"aa:{adset['id']}", f"באדסט '{name}' Advantage+ audience = {have_aa}, והחוק = {want_aa}. "
            "כשהוא דולק, הגיל והמגדר הופכים להצעה בלבד",
            "לבדוק ביומן הפעילות אם מטא הדליקה בעצמה")
    age = rule.get("age") or {}
    if age.get("min_at_least") and t.get("age_min") is not None and t["age_min"] < age["min_at_least"]:
        add("🟡", f"agemin:{adset['id']}", f"אדסט '{name}': גיל מינימום {t.get('age_min')}, החוק {age['min_at_least']}+", "")
    if age.get("max_at_least") and t.get("age_max") is not None and t["age_max"] < age["max_at_least"]:
        add("🟡", f"agemax:{adset['id']}", f"אדסט '{name}': גיל מקסימום {t.get('age_max')}, החוק לא לחתוך מתחת ל-{age['max_at_least']}", "")
    want_g = val(rule, "genders")
    have_g = sorted(t.get("genders") or [1, 2]) if "targeting" in adset else None
    if want_g and have_g is not None and have_g != sorted(want_g):
        add("🟡", f"gender:{adset['id']}", f"אדסט '{name}': מגדר {have_g}, החוק {want_g}", "")
    geo = t.get("geo_locations") or {}
    radii = radii_km(geo)
    max_r = val(rule, "max_radius_km")
    if max_r and radii and max(radii) > max_r:
        add("🟡", f"radius:{adset['id']}", f"אדסט '{name}': רדיוס {max(radii)} ק\"מ, החוק עד {max_r}", "")
    wide = [k for k in ("countries", "regions", "zips", "geo_markets", "electoral_districts") if geo.get(k)]
    if max_r and wide:
        add("🟡", f"wide:{adset['id']}", f"אדסט '{name}' מטרגט אזור בלי רדיוס ({', '.join(wide)}), והחוק רדיוס עד {max_r} ק\"מ", "")
    min_special = val(rule, "special_ad_category_min_radius_km")
    if min_special and camp.get("special_ad_categories") and radii and min(radii) < min_special:
        add("🟡", f"special:{adset['id']}", f"אדסט '{name}' בקטגוריה מיוחדת עם רדיוס {min(radii)} ק\"מ, הרצפה {min_special}", "")
    need_loc = val(rule, "locales_required")
    if need_loc and "targeting" in adset and not set(need_loc) <= set(t.get("locales") or []):
        add(sure(src(rule, "locales_required")), f"locales:{adset['id']}", f"אדסט '{name}': שפות {t.get('locales')}, חובה {need_loc}", "")
    if val(rule, "audience_network") is False and "targeting" in adset:
        plat = t.get("publisher_platforms")
        if plat is None or "audience_network" in plat:
            add("🟡", f"an:{adset['id']}", f"אדסט '{name}': Audience Network פתוח (מיקומים {plat or 'אוטומטיים'}), והחוק סגור", "")


def check_account(act, rule, defaults, tok, today, state):
    findings, info, errors = [], [], []
    yday = today - timedelta(days=1)

    def add(level, key, msg, action=""):
        findings.append({"level": level, "key": f"{act}:{key}", "msg": msg, "action": action})

    acct = get(act, tok, fields="name,account_status,disable_reason,currency")
    if "error" in acct:
        add("🔴", "access", f"החשבון לא נקרא: {acct['error'].get('message')}", "לבדוק את הטוקן ואת הגישה")
        return findings, info, None
    if acct.get("account_status") != 1:
        add("🔴", "status", f"מצב החשבון: {ACCOUNT_STATUS.get(acct.get('account_status'), acct.get('account_status'))}",
            "בלי סליקה או שחרור אין הפצה בכלל")

    camps = rows(get_all(f"{act}/campaigns", tok, limit=100, effective_status=json.dumps(LIVE),
                         fields="id,name,daily_budget,lifetime_budget,budget_remaining,special_ad_categories,stop_time"), errors, "קמפיינים")
    camps = {c["id"]: c for c in camps if in_scope(c.get("name"), rule)}
    adsets = rows(get_all(f"{act}/adsets", tok, limit=100, effective_status=json.dumps(LIVE),
                          fields="id,name,campaign_id,daily_budget,lifetime_budget,budget_remaining,optimization_goal,end_time,"
                                 "destination_type,targeting{age_min,age_max,genders,geo_locations,targeting_automation,"
                                 "publisher_platforms,locales}"),
                  errors, "אדסטים")
    adsets = [s for s in adsets if s.get("campaign_id") in camps]
    # מטא מחזירה ACTIVE גם על אדסט שתאריך הסיום שלו עבר. אדסט או קמפיין שנגמרו לא נחשבים חיים.
    now = datetime.now().astimezone()
    ended_sets = [s for s in adsets if ended(s.get("end_time"), now)]
    adsets = [s for s in adsets if not ended(s.get("end_time"), now)]
    ended_camps = {s["campaign_id"] for s in ended_sets} - {s["campaign_id"] for s in adsets}
    camps = {cid: c for cid, c in camps.items() if cid not in ended_camps and not ended(c.get("stop_time"), now)}
    ads = rows(get_all(f"{act}/ads", tok, limit=200, effective_status=json.dumps(LIVE + ["DISAPPROVED"]),
                       fields="id,name,effective_status,configured_status,created_time,adset_id,campaign{name}"),
               errors, "מודעות")
    live_ids = {s["id"] for s in adsets}
    ads = [a for a in ads if a.get("adset_id") in live_ids]
    camp_label = {cid: scope_label(c.get("name"), rule) for cid, c in camps.items()}
    adset_label = {s["id"]: camp_label[s["campaign_id"]] for s in adsets}

    # 1. הפרסום עצר?
    daily = rows(get_all(f"{act}/insights", tok, level="campaign", time_increment="1", limit=200,
                         fields="campaign_name,spend",
                         time_range=json.dumps({"since": (today - timedelta(days=8)).isoformat(), "until": yday.isoformat()})),
                 errors, "הוצאה יומית")
    daily = [r for r in daily if in_scope(r.get("campaign_name"), rule)]
    spent_yday = sum(float(r["spend"]) for r in daily if r.get("date_start") == yday.isoformat())
    spent_before = sum(float(r["spend"]) for r in daily if r.get("date_start") != yday.isoformat())
    if camps and spent_yday == 0 and spent_before > 0:
        now = rows(get_all(f"{act}/insights", tok, level="campaign", date_preset="today", fields="campaign_name,spend"),
                   errors, "הוצאה היום")
        spent_today = sum(float(r["spend"]) for r in now if in_scope(r.get("campaign_name"), rule))
        if spent_today > 0:
            add("ℹ️", "delivery-back", f"אתמול ₪0, והיום הפרסום חזר לרוץ (₪{spent_today:.0f} עד עכשיו)", "")
        else:
            add("🔴", "delivery", f"הפרסום עצר: אתמול ₪0 וגם היום עד עכשיו, אחרי ₪{spent_before:.0f} בשבוע שלפני, "
                f"עם {len(camps)} קמפיינים חיים",
                "לפתוח את המודעות ואת מצב החשבון ב-Ads Manager, ולעדכן את הלקוח אם זה נמשך יותר מיום")

    # 2. מודעות פסולות, אדסט בלי מודעה, קמפיין בלי אדסט
    for s in adsets:
        mine = [a for a in ads if a["adset_id"] == s["id"]]
        running = [a for a in mine if a.get("effective_status") in ("ACTIVE", "PENDING_REVIEW", "IN_PROCESS")]
        bad = [a for a in mine if a.get("effective_status") in ("DISAPPROVED", "WITH_ISSUES")
               and a.get("configured_status") == "ACTIVE"]
        if not running:
            add("🔴", f"noads:{s['id']}", f"באדסט החי '{s.get('name')}' אין אף מודעה רצה ({len(bad)} פסולות או עם תקלה)",
                "להריץ ad_preflight על החשבון ולפתוח את סיבת הפסילה")
        elif bad:
            add("🟡", f"bad:{s['id']}", f"באדסט '{s.get('name')}' {len(bad)} מודעות פסולות או עם תקלה לצד {len(running)} רצות", "")
    with_adsets = {s["campaign_id"] for s in adsets}
    for cid, c in camps.items():
        if cid not in with_adsets:
            add("🟡", f"emptycamp:{cid}", f"הקמפיין '{c.get('name')}' חי בלי אף אדסט חי"
                + (f" (תקציב CBO ₪{ils(c.get('daily_budget')):.0f} ליום שלא רץ)" if c.get("daily_budget") else ""),
                "לכבות או להפעיל אדסט, כדי שלא ייראה כתקציב פעיל")

    # 3. הגדרות מול החוקים
    for s in adsets:
        check_settings(s, camps.get(s["campaign_id"], {}), rule, add)

    # 4. תקציב ותקרה (CBO נספר רק כשיש לו אדסט חי)
    live_daily = sum(ils(c.get("daily_budget")) for cid, c in camps.items() if cid in with_adsets)
    live_daily += sum(ils(s.get("daily_budget")) for s in adsets if not camps[s["campaign_id"]].get("daily_budget"))
    cap = current_cap(rule, today)
    if cap and live_daily > cap["max_daily_ils"]:
        add(sure(cap["source"]), "cap", f"תקציב יומי חי ₪{live_daily:.0f}, מעל התקרה ₪{cap['max_daily_ils']} ({cap['source']})",
            "להוריד, או לקבל אישור מפורש להעלאת התקרה")
    elif cap:
        info.append(f"תקציב יומי חי ₪{live_daily:.0f} מתוך תקרה ₪{cap['max_daily_ils']}")

    ins7 = rows(get_all(f"{act}/insights", tok, level="adset", date_preset="last_7d", limit=200,
                        fields="adset_id,campaign_name,spend,actions"), errors, "תובנות 7 ימים")
    ins30 = rows(get_all(f"{act}/insights", tok, level="adset", date_preset="last_30d", limit=200,
                         fields="adset_id,campaign_name,spend,actions"), errors, "תובנות 30 ימים")
    meta = {s["id"]: s for s in rows(get_all(f"{act}/adsets", tok, limit=200,
                                             fields="id,optimization_goal,destination_type,campaign{name}"),
                                     errors, "כל האדסטים")}
    override = rule.get("real_result") or {}

    pilot = rule.get("pilot")
    if pilot:
        until = min(yday.isoformat(), pilot["until"])
        # ביום הראשון של תקופה חדשה אין עוד יום שלם להוצאה, וטווח הפוך שובר את הקריאה
        p = [] if pilot["since"] > until else rows(get_all(f"{act}/insights", tok, level="campaign", limit=200, fields="campaign_name,spend",
                         time_range=json.dumps({"since": pilot["since"], "until": until})), errors, "הוצאת פיילוט")
        spent = sum(float(r["spend"]) for r in p if in_scope(r.get("campaign_name"), rule))
        days_left = max(0, (date.fromisoformat(pilot["until"]) - today).days + 1)
        committed = sum(ils(x.get("budget_remaining")) for x in list(camps.values()) + adsets if x.get("lifetime_budget")
                        and x.get("lifetime_budget") not in ("0",))
        committed += live_daily * days_left
        projected = spent + committed
        line = (f"פיילוט: ₪{spent:.0f} מתוך ₪{pilot['total_ils']:,} עד {pilot['until'][8:10]}.{pilot['until'][5:7]}, "
                f"צפי ₪{projected:.0f} לפי היתרה בתקציבים החיים")
        if projected > pilot["total_ils"] * 1.05:
            add("🟡", "pilot-over", line + ": צפי חריגה", "להוריד תקציב או לאשר מול הלקוח")
        else:
            info.append(line)

    # 5. עלות לתוצאה אמיתית, לכל עסק
    def tally(ins):
        out = {}
        for r in ins:
            if not in_scope(r.get("campaign_name"), rule):
                continue
            m = meta.get(r.get("adset_id"), {})
            act_type = real_action(m.get("optimization_goal"), m.get("destination_type"), override)
            o = out.setdefault(scope_label(r.get("campaign_name"), rule), {"spend": 0.0, "real": 0.0, "unmeasured": 0.0})
            o["spend"] += float(r.get("spend") or 0)
            if act_type:
                o["real"] += action_value(r.get("actions"), act_type)
            else:
                o["unmeasured"] += float(r.get("spend") or 0)
        return out
    t7, t30 = tally(ins7), tally(ins30)
    target = rule.get("target_cost_ils") or {}
    ratio = defaults.get("baseline_alert_ratio", 1.5)
    for label, a in t7.items():
        b = t30.get(label, {"spend": 0, "real": 0, "unmeasured": 0})
        measured7, measured30 = a["spend"] - a["unmeasured"], b["spend"] - b["unmeasured"]
        cpa7 = measured7 / a["real"] if a["real"] else None
        cpa30 = measured30 / b["real"] if b["real"] else None
        min_spend = 2 * cpa30 if cpa30 else defaults.get("min_spend_for_zero_result_alert_ils", 100)
        info.append(f"{label}: 7 ימים ₪{a['spend']:.0f}, {a['real']:.0f} תוצאות אמיתיות"
                    + (f", ₪{cpa7:.0f} לתוצאה" if cpa7 else "")
                    + f" · 30 ימים {b['real']:.0f}" + (f", ₪{cpa30:.0f}" if cpa30 else "")
                    + (f" · ₪{a['unmeasured']:.0f} על קמפייני מודעות בלי פנייה" if a["unmeasured"] else ""))
        if target.get("alert_ils") and cpa7 and cpa7 > target["alert_ils"]:
            add(sure(target.get("source")), f"cpa:{label}",
                f"{label}: ₪{cpa7:.0f} לתוצאה אמיתית ב-7 ימים, מעל סף ההתראה ₪{target['alert_ils']}"
                + (" (סף לא מאושר)" if sure(target.get("source")) == "🟡" else ""),
                "meta-creative-engine או בדיקת הקהל, לפי diagnosing-cpa-spikes")
        elif measured7 >= min_spend and not a["real"]:
            add("🟡", f"zero:{label}", f"{label}: ₪{measured7:.0f} ב-7 ימים בלי אף תוצאה אמיתית (סף ₪{min_spend:.0f})",
                "להריץ meta-lead-reality-check לפני כל שינוי")
        elif cpa7 and cpa30 and b["real"] >= MIN_RESULTS_FOR_BASELINE and cpa7 > ratio * cpa30:
            add("🟡", f"cpa:{label}", f"{label}: ₪{cpa7:.0f} לתוצאה ב-7 ימים, פי {cpa7 / cpa30:.1f} מ-30 הימים (₪{cpa30:.0f})",
                "להשוות תקופות לפי diagnosing-cpa-spikes")

    # 6. מודעה שואבת, רעב לקריאייטיב, ריכוז במודעה אחת (לכל עסק בנפרד)
    cr = {**defaults.get("creative", {}), **(rule.get("creative") or {})}
    newest_age = {}
    ad7 = rows(get_all(f"{act}/insights", tok, level="ad", date_preset="last_7d", limit=300,
                       fields="ad_id,ad_name,adset_id,campaign_name,spend,actions"), errors, "הוצאה למודעה")
    ad7 = [r for r in ad7 if in_scope(r.get("campaign_name"), rule) and float(r.get("spend") or 0) > 0]
    by_adset = {}
    for r in ad7:
        by_adset.setdefault(r.get("adset_id"), []).append(r)
    for sid, group in by_adset.items():
        m = meta.get(sid, {})
        act_type = real_action(m.get("optimization_goal"), m.get("destination_type"), override)
        total = sum(float(r["spend"]) for r in group)
        for r in group if act_type and len(group) >= 2 else []:
            sp = float(r["spend"])
            if sp >= PUMP_MIN_ILS and sp / total >= PUMP_SHARE and not action_value(r.get("actions"), act_type):
                add("🟡", f"pump:{r['ad_id']}", f"'{r['ad_name']}' לקחה {sp / total:.0%} מהאדסט (₪{sp:.0f} ב-7 ימים) בלי אף תוצאה אמיתית",
                    "לכבות אותה או להחליף, באישור")
    for label in sorted(set(adset_label.values())):
        running = [a for a in ads if a.get("effective_status") == "ACTIVE" and adset_label.get(a["adset_id"]) == label]
        if running:
            newest = max(datetime.strptime(a["created_time"][:10], "%Y-%m-%d").date() for a in running)
            age = (today - newest).days
            newest_age[label] = age
            if age > cr["max_newest_age_days"]:
                add("🟡", f"stale:{label}", f"{label}: המודעה הרצה החדשה ביותר בת {age} יום (מ-{newest:%d.%m}), "
                    f"הסף {cr['max_newest_age_days']}", "meta-creative-engine")
        mine = [r for r in ad7 if scope_label(r.get("campaign_name"), rule) == label]
        total = sum(float(r["spend"]) for r in mine)
        if len(mine) >= 2 and total:
            top = max(mine, key=lambda r: float(r["spend"]))
            share = float(top["spend"]) / total
            if share > cr["max_top_ad_share"]:
                add("🟡", f"topad:{label}", f"{label}: '{top['ad_name']}' לקחה {share:.0%} מההוצאה ב-7 ימים",
                    "מודעה חדשה מתחרה כל שבועיים")

    # 7. הגדרות שהשתנו מאז הריצה הקודמת
    prints, prev = {}, (state or {}).get("fingerprints", {})
    for s in adsets:
        fp = fingerprint(s)
        prints[s["id"]] = fp
        old = prev.get(s["id"])
        if old and old != fp:
            diff = ", ".join(f"{k}: {old.get(k)} ⟵ {fp[k]}" for k in fp if old.get(k) != fp[k])
            add("🟡", f"change:{s['id']}:{today}", f"הגדרות האדסט '{s.get('name')}' השתנו מאז הריצה הקודמת: {diff}",
                "אם זה לא שינוי שלך, לבדוק ביומן הפעילות של החשבון מי שינה, ולהחליט אם להחזיר")

    # 8-11. מה שהלקוח מודד, קצב השינויים, מי הביא את התוצאות, וסכנת עזיבה
    labels = sorted(set(adset_label.values()) | {k for k, v in t30.items() if v["spend"] > 0})
    blind = check_business(act, rule, labels, defaults, today, tok, errors, add, info)
    changes = material_changes(act, rule, tok, today, meta, errors)
    check_change_pace(changes, labels, defaults, today, add, info)
    check_segments(act, rule, tok, meta, override, defaults, errors, add, info)
    # supervised: מנוהל על ידי מישהו אחר, אז "תוכנית הצלה" אינה רלוונטית
    if rule.get("client_signals") and rule.get("role") != "supervised":
        def period(start, end):
            return tally(rows(get_all(f"{act}/insights", tok, level="adset", limit=200, fields="adset_id,campaign_name,spend,actions",
                                      time_range=json.dumps({"since": start.isoformat(), "until": end.isoformat()})),
                              errors, "תובנות 14 ימים"))
        recent = period(today - timedelta(days=14), yday)
        prev = period(today - timedelta(days=28), today - timedelta(days=15))
        check_churn(rule, labels, defaults, today, recent, prev, newest_age, blind, add)
    info += [f"שגיאת קריאה: {e}" for e in errors]
    return findings, info, (None if errors else prints)


def ddmm(iso):
    return f"{iso[8:10]}.{iso[5:7]}"


def business_line(act, rule, label, funnel, last, tok, errors):
    ins = rows(get_all(f"{act}/insights", tok, level="campaign", limit=200, fields="campaign_name,spend",
                       time_range=json.dumps({"since": last["since"], "until": last["until"]})),
               errors, "הוצאה לתקופת מספרי העסק")
    spend = sum(float(r.get("spend") or 0) for r in ins
                if in_scope(r.get("campaign_name"), rule) and scope_label(r.get("campaign_name"), rule) == label)
    final = funnel["stages"][-1]
    done = last["counts"].get(final)
    cost = f", ₪{spend / done:.0f} ל{final}" if done else (f", אפס {final}" if final in last["counts"] else "")
    return (f"{label}, מספרי העסק {ddmm(last['since'])}-{ddmm(last['until'])}: "
            + " · ".join(f"{v} {k}" for k, v in last["counts"].items())
            + f" · ₪{spend:.0f} הוצאה בתקופה{cost} ({last['source']})")


def check_business(act, rule, labels, defaults, today, tok, errors, add, info):
    """8. מספרי העסק מול מה שמטא סופרת. מחזיר את העסקים שאין להם מספרים טריים."""
    max_age = defaults.get("business_numbers_max_age_days", 14)
    blind = set()
    for label in labels:
        funnel = funnel_for(rule, label)
        if not funnel:
            blind.add(label)
            if rule.get("role") == "supervised":
                continue  # קריאה בלבד: אין משפך להגדיר מול הלקוח
            add("🟡", f"funnel:{label}", f"{label}: אין business_funnel, ולכן אין מול מה למדוד את מה שהלקוח מודד",
                "להגדיר את שלבי המשפך ב-account-rules.json")
            continue
        last = latest(act, label)
        if last is None or (today - date.fromisoformat(last["until"])).days > max_age:
            blind.add(label)
            when = f"מאז {ddmm(last['until'])}" if last else "בכלל"
            add(sure(funnel.get("source")), f"blind:{label}", f"{label}: אין מספרי עסק ({' · '.join(funnel['stages'])}) {when}. "
                f"מטא סופרת פניות, והלקוח מודד {funnel['stages'][-1]}",
                f"לשאול את הלקוח את השאלה השבועית ({funnel.get('from')}) ולרשום ב-business_outcomes.py add")
        if last:
            info.append(business_line(act, rule, label, funnel, last, tok, errors))
    return blind


def budget_jump(extra):
    try:
        e = json.loads(extra) if isinstance(extra, str) else extra
        old, new = float(e["old_value"]["old_value"]), float(e["new_value"]["new_value"])
        return old > 0 and abs(new / old - 1) > BUDGET_STEP
    except (KeyError, TypeError, ValueError):
        return False


def material_changes(act, rule, tok, today, meta, errors):
    """9. ימי שינוי מהותי ב-30 יום לכל עסק, מיומן הפעילות של מטא (כולל עריכה ידנית ב-Ads Manager).
    מחזיר {label: {date: [event_type]}}, או None כשהיומן לא נקרא."""
    acts = get_all(f"{act}/activities", tok, since=(today - timedelta(days=30)).isoformat(), limit=200, max_pages=5,
                   fields="event_type,event_time,object_id,object_type,extra_data")
    if acts and "error" in acts[0]:
        errors.append(f"יומן פעילות: {acts[0]['error'].get('message')}")
        return None
    camp_names = {c["id"]: c.get("name") for c in rows(get_all(f"{act}/campaigns", tok, limit=200, fields="id,name"),
                                                       errors, "כל הקמפיינים")}
    ad_camp, out = {}, {}
    for a in acts:
        et, oid, otype = a.get("event_type"), str(a.get("object_id") or ""), a.get("object_type")
        if et not in MATERIAL_EVENTS and not (et in BUDGET_EVENTS and budget_jump(a.get("extra_data"))):
            continue
        if otype == "CAMPAIGN_GROUP":
            cname = camp_names.get(oid)
        elif otype == "CAMPAIGN":
            cname = ((meta.get(oid) or {}).get("campaign") or {}).get("name")
        elif otype == "ADGROUP" and oid:
            if oid not in ad_camp:
                ad_camp[oid] = (get(oid, tok, fields="campaign{name}").get("campaign") or {}).get("name")
            cname = ad_camp[oid]
        else:
            continue
        if cname is None or not in_scope(cname, rule):
            continue
        out.setdefault(scope_label(cname, rule), {}).setdefault(a["event_time"][:10], []).append(et)
    return out


def check_change_pace(changes, labels, defaults, today, add, info):
    gap = defaults.get("material_change_gap_days", 14)
    for label in labels:
        days = sorted((changes or {}).get(label, {}))
        if not days:
            continue
        recent = [d for d in days if (today - date.fromisoformat(d)).days < gap]
        n = sum(len(v) for v in changes[label].values())
        line = (f"{label}: " + ("יום שינוי מהותי אחד" if len(days) == 1 else f"{len(days)} ימי שינוי מהותי")
                + " ב-30 יום (" + ("שינוי אחד" if n == 1 else f"{n} שינויים") + f"), האחרון ב-{ddmm(days[-1])}")
        if len(recent) >= 2:
            add("🟡", f"pace:{label}", line + f". ב-{gap} הימים האחרונים {len(recent)} ימי שינוי "
                f"({', '.join(ddmm(d) for d in recent)}), והחוק יום אחד",
                f"לא לשנות עוד עד {gap} יום מהשינוי האחרון, חוץ מתקלה")
        else:
            info.append(line)


def intent_for(rule, label):
    for s in rule.get("scopes") or []:
        if s["label"] == label:
            return s.get("audience_intent")
    return rule.get("audience_intent") if label == rule["client"] else None


def segment_split(data, rule, meta, override):
    split = {}
    for r in data:
        if not in_scope(r.get("campaign_name"), rule):
            continue
        m = meta.get(r.get("adset_id"), {})
        act_type = real_action(m.get("optimization_goal"), m.get("destination_type"), override)
        n = action_value(r.get("actions"), act_type) if act_type else 0
        if not n:
            continue
        s = split.setdefault(scope_label(r.get("campaign_name"), rule), {"gender": {}, "age": {}, "total": 0})
        s["gender"][r.get("gender")] = s["gender"].get(r.get("gender"), 0) + n
        s["age"][r.get("age")] = s["age"].get(r.get("age"), 0) + n
        s["total"] += n
    return split


def outside_intent(s, intent):
    out = [(GENDER_NAME[k], v) for k, v in s["gender"].items()
           if intent.get("genders") and k in GENDER_CODE and GENDER_CODE[k] not in intent["genders"]]
    age = list(intent.get("age") or []) + [None, None]
    lo, hi = age[0], age[1]
    if lo or hi:
        out += [(f"בני {k}", v) for k, v in s["age"].items()
                if k in AGE_BUCKETS and (AGE_BUCKETS[k][1] < (lo or 0) or AGE_BUCKETS[k][0] > (hi or 200))]
    return out


def check_segments(act, rule, tok, meta, override, defaults, errors, add, info):
    """10. מי באמת הביא את התוצאות ב-30 יום. פלח מחוץ ל-audience_intent עם 25%+ = הזדמנות לבדיקה, לא החרגה."""
    cfg = defaults.get("segment_opportunity") or {}
    min_share, min_n = cfg.get("min_share", 0.25), cfg.get("min_results", 4)
    data = rows(get_all(f"{act}/insights", tok, level="adset", date_preset="last_30d", breakdowns="age,gender",
                        limit=500, fields="adset_id,campaign_name,actions"), errors, "פילוח גיל ומגדר")
    for label, s in sorted(segment_split(data, rule, meta, override).items()):
        if s["total"] < min_n:
            continue
        g = " · ".join(f"{GENDER_NAME.get(k, k)} {v / s['total']:.0%}" for k, v in sorted(s["gender"].items(), key=lambda x: -x[1]))
        top_age, top_n = max(s["age"].items(), key=lambda x: x[1])
        info.append(f"{label}: מי הביא את {s['total']:.0f} התוצאות האמיתיות ב-30 יום: {g} · גיל מוביל {top_age} "
                    f"({top_n / s['total']:.0%})")
        intent = intent_for(rule, label)
        for name, v in outside_intent(s, intent) if intent else []:
            if v >= min_n and v / s["total"] >= min_share:
                add("🟡", f"segment:{label}:{name}", f"{label}: {name} הביאו {v / s['total']:.0%} מהתוצאות האמיתיות ב-30 יום "
                    f"({v:.0f} מתוך {s['total']:.0f}), והמודעות לא כתובות אליהם ({intent.get('source', 'audience_intent')})",
                    "להציע קמפיין בדיקה עם קריאייטיב שמדבר לפלח הזה, ולא להחריג אותו")


def open_complaints(rule, label, today, window):
    out = [s for s in rule.get("client_signals") or []
           if s.get("kind") == "complaint" and (s.get("label") or rule["client"]) == label
           and (s.get("open") or (today - date.fromisoformat(s["date"])).days <= window)]
    return sorted(out, key=lambda s: s["date"])


def cost_rise(a, b, ratio):
    """שבועיים אחרונים (a) מול השבועיים שלפני (b). מחזיר משפט, או None."""
    if not a or not b or not b["real"]:
        return None
    ma, mb = a["spend"] - a["unmeasured"], b["spend"] - b["unmeasured"]
    cb = mb / b["real"]
    if a["real"] and ma / a["real"] >= ratio * cb:
        return f"העלות לתוצאה אמיתית עלתה מ-₪{cb:.0f} ל-₪{ma / a['real']:.0f} בשבועיים האחרונים"
    if not a["real"] and ma >= 2 * cb:
        return f"₪{ma:.0f} בשבועיים האחרונים בלי אף תוצאה אמיתית, אחרי ₪{cb:.0f} לתוצאה בשבועיים שלפני"
    return None


def check_churn(rule, labels, defaults, today, recent, prev, newest_age, blind, add):
    """11. סכנת עזיבה: הלקוח התלונן, ועוד סימן אחד לפחות."""
    cfg = defaults.get("churn") or {}
    max_age = {**defaults.get("creative", {}), **(rule.get("creative") or {})}["max_newest_age_days"]
    for label in labels:
        said = open_complaints(rule, label, today, cfg.get("complaint_window_days", 30))
        if not said:
            continue
        why = [w for w in [cost_rise(recent.get(label), prev.get(label), cfg.get("cost_rise_ratio", 1.3)),
                           f"המודעה הרצה החדשה ביותר בת {newest_age[label]} יום" if newest_age.get(label, 0) > max_age else None,
                           "אין מספרי עסק טריים מהלקוח" if label in blind else None] if w]
        if why:
            last = said[-1]
            add("🔴", f"churn:{label}", f"סכנת עזיבה, {label}: התלונה \"{last['text']}\" ({ddmm(last['date'])}"
                + (", עדיין פתוחה" if last.get("open") else "") + "), ו" + "; ".join(why),
                "תוכנית הצלה, לא תיקון בחשבון: לדבר עם הלקוח תוך 48 שעות, להראות מספרים במדד של הלקוח ולא של מטא, "
                "ולהציע שינוי אחד בהצעה או ביעד (לא צמצום קהל)")


def apply_streaks(findings, state, act, today):
    seen = state.setdefault("findings", {})
    for k in [k for k in seen if k.startswith(act + ":")]:
        if k not in {f["key"] for f in findings}:
            del seen[k]
    for f in findings:
        first = date.fromisoformat(seen.setdefault(f["key"], today.isoformat()))
        f["days"] = (today - first).days + 1


def main():
    ap = argparse.ArgumentParser(description="שומר החשבון: החשבון החי מול חוקי החשבון (קריאה בלבד)")
    ap.add_argument("accounts", nargs="*", help="act_XXXX (ריק עם --all)")
    ap.add_argument("--all", action="store_true", help="כל החשבונות שתפקידם paid או supervised")
    ap.add_argument("--json", metavar="PATH", help="לכתוב גם את הממצאים כ-JSON")
    ap.add_argument("--no-state", action="store_true", help="בלי רצף ימים ובלי זיהוי שינויים (לבדיקות)")
    args = ap.parse_args()

    rules = load_rules()
    accts = rules["accounts"]
    todo = [a for a, r in accts.items() if r.get("role") in CHECKED_ROLES] if args.all else \
        [a.strip() if a.strip().startswith("act_") else f"act_{a.strip()}" for a in args.accounts]
    if not todo:
        ap.error("צריך act_XXXX או --all")
    state = None
    if not args.no_state:
        try:
            state = json.load(open(STATE_PATH, encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
    today, tok = date.today(), token()
    out = {"date": today.isoformat(), "accounts": {}}
    print(f"# שומר החשבון, {today:%d.%m.%Y}\n")
    for act in todo:
        rule = accts.get(act)
        if not rule:
            print(f"## `{act}` (לא ממופה)\n- ℹ️ אין לחשבון חוקים ב-account-rules.json. לא נבדק.\n")
            continue
        if rule.get("role") not in CHECKED_ROLES:
            print(f"## {rule['client']} (`{act}`)\n- ℹ️ תפקיד {rule.get('role')}: לא נבדק.\n")
            continue
        acct_state = None if state is None else state.setdefault(act, {})
        findings, info, prints = check_account(act, rule, rules.get("defaults", {}), tok, today, acct_state)
        if acct_state is not None and prints is not None:
            # ריצה עם שגיאת קריאה לא מאפסת רצפים ולא דורסת את ההגדרות האחרונות שנקראו
            apply_streaks(findings, state, act, today)
            acct_state["fingerprints"] = prints
        elif acct_state is not None:
            for f in findings:
                f["days"] = (today - date.fromisoformat(state.get("findings", {}).get(f["key"], today.isoformat()))).days + 1
        findings.sort(key=lambda f: (LEVEL_ORDER[f["level"]], ":churn:" not in f["key"]))
        print(f"## {rule['client']} (`{act}`)")
        for f in findings:
            streak = f" · **יום {f['days']} ברצף**" if f.get("days", 1) >= 2 else ""
            print(f"- {f['level']} {f['msg']}{streak}" + (f" → {f['action']}" if f["action"] else ""))
        for line in info:
            print(f"- ℹ️ {line}")
        if not findings and not info:
            print("- ✅ אין ממצאים")
        print()
        out["accounts"][act] = {"client": rule["client"], "role": rule.get("role"), "findings": findings, "info": info}
    if state is not None:
        os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
        tmp = STATE_PATH + ".part"
        json.dump(state, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, STATE_PATH)
    if args.json:
        json.dump(out, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    reds = sum(f["level"] == "🔴" for a in out["accounts"].values() for f in a["findings"])
    sys.exit(1 if reds else 0)


if __name__ == "__main__":
    main()
