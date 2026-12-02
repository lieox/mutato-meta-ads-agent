#!/usr/bin/env python3
"""
גישה משותפת לגרף של מטא עבור כל הכלים בתיקייה.

⛔ קריאה בלבד. GET בלבד, אין שום מוטציה.
⛔ הטוקן לא מודפס לעולם, גם לא בשגיאה.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GRAPH_VERSION = "v25.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
RETRIES = 3
TIMEOUT = 60
# תיקיית הבית: מעל tools/. אחרי התקנה זו ~/.claude/mutato, ובהרצה מהריפו זה שורש הריפו.
HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_PATH = os.path.join(HOME, "knowledge", "account-rules.json")
REPORTS = os.path.join(HOME, "reports")

if hasattr(sys.stdout, "reconfigure"):  # עברית ו-₪ גם במסוף של Windows
    sys.stdout.reconfigure(encoding="utf-8")


def token() -> str:
    """הטוקן ממשתנה הסביבה META_ACCESS_TOKEN, או מקובץ .env בתיקיית הבית. ⛔ לא להדפיס, לא ללוג, לא להחזיר בשגיאה."""
    tok = os.environ.get("META_ACCESS_TOKEN", "").strip()
    env_path = os.path.join(HOME, ".env")
    if not tok and os.path.exists(env_path):
        for line in open(env_path, encoding="utf-8"):
            key, _, value = line.strip().partition("=")
            if key == "META_ACCESS_TOKEN":
                tok = value.strip().strip("\"'")
    if not tok:
        sys.exit(f"⛔ חסר META_ACCESS_TOKEN. להגדיר אותו כמשתנה סביבה, או בקובץ {env_path}")
    return tok


def load_rules() -> dict:
    """חוקי החשבון. נכשל עם הסבר כשהקובץ עוד לא נוצר."""
    try:
        return json.load(open(RULES_PATH, encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"⛔ אין {RULES_PATH}. להעתיק את account-rules.example.json לשם הזה ולמלא את החשבונות")
    except ValueError as e:
        sys.exit(f"⛔ account-rules.json אינו JSON תקין: {e}")


def _redact(err: dict, url: str) -> dict:
    """מטא יכולה להחזיר את הטוקן בתוך הודעת השגיאה. מחליפים אותו לפני שהשגיאה יוצאת מכאן."""
    tok = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("access_token", [""])[0]
    return {k: v.replace(tok, "***") if tok and isinstance(v, str) else v for k, v in err.items()}


def _fetch(url: str) -> dict:
    last = {}
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            try:
                err = json.load(e).get("error", {})
            except Exception:
                err = {"message": f"HTTP {e.code}"}
            last = {"error": _redact({k: err.get(k) for k in ("message", "code", "error_subcode", "error_user_msg")}, url)}
            if e.code < 500 and err.get("code") not in (1, 2, 4, 17, 32, 613):
                return last
        except (urllib.error.URLError, TimeoutError) as e:
            last = {"error": {"message": f"network: {type(e).__name__}"}}
        except Exception as e:  # noqa: BLE001
            # ⛔ http.client.InvalidURL (מזהה עם רווח) מדפיס traceback עם כל ה-URL, כולל הטוקן.
            # לעולם לא להחזיר את הודעת השגיאה המקורית: היא עלולה להכיל את הכתובת.
            return {"error": {"message": f"request failed: {type(e).__name__}"}}
        time.sleep(2 * (attempt + 1))
    return last


def _clean_path(path: str) -> str:
    """מזהה או נתיב לגרף: בלי רווחים ותווי בקרה, אחרת הבקשה נשברת ומדליפה את ה-URL."""
    p = str(path).strip()
    if not p or any(c.isspace() for c in p):
        raise ValueError("invalid Graph path")
    return p


def get(path: str, tok: str, **params) -> dict:
    """GET יחיד. נכשל בהחזרת dict עם error ולא בזריקה."""
    try:
        path = _clean_path(path)
    except ValueError:
        return {"error": {"message": f"מזהה לא תקין: {str(path)[:40]!r}"}}
    params["access_token"] = tok
    return _fetch(f"{GRAPH_BASE}/{path}?" + urllib.parse.urlencode(params))


def get_all(path: str, tok: str, max_pages: int = 20, **params) -> list:
    """כל הדפים של edge. מחזיר רשימה; שגיאה בדף הראשון מוחזרת כרשימה עם dict שגיאה אחד."""
    try:
        path = _clean_path(path)
    except ValueError:
        return [{"error": {"message": f"מזהה לא תקין: {str(path)[:40]!r}"}}]
    params["access_token"] = tok
    url = f"{GRAPH_BASE}/{path}?" + urllib.parse.urlencode(params)
    rows = []
    for _ in range(max_pages):
        r = _fetch(url)
        if "error" in r:
            return rows if rows else [r]
        rows += r.get("data", [])
        url = (r.get("paging") or {}).get("next")
        if not url:
            break
    return rows


_page_tokens = {}


def page_token(page_id: str, tok: str):
    """טוקן עמוד, נדרש ל-leadgen_forms ול-leads. None אם אין גישה."""
    if page_id not in _page_tokens:
        r = get(page_id, tok, fields="access_token,name")
        _page_tokens[page_id] = (r.get("access_token"), r.get("name", page_id))
    return _page_tokens[page_id]


def action_value(actions, action_type) -> float:
    for a in actions or []:
        if a.get("action_type") == action_type:
            return float(a.get("value", 0))
    return 0.0


# מה מטא סופרת כ"תוצאה" לפי מטרת האופטימיזציה ויעד האדסט, ומה זה באמת.
# level: real = פרט קשר או פעולה של לקוח, check = תלוי בהגדרה ויש לפתוח ולבדוק, none = לא פנייה.
def classify_result(goal: str, destination: str) -> tuple:
    goal = goal or ""
    destination = destination or ""
    if goal in ("LEAD_GENERATION", "QUALITY_LEAD"):
        if destination == "ON_AD":
            return ("check", "טופס לידים: ליד אמיתי רק אם הטופס מבקש טלפון או מייל")
        if destination in ("LEAD_FROM_IG_DIRECT", "LEAD_FROM_MESSENGER"):
            return ("check", "זרימת הודעות: לרוב נספרת לחיצה על כפתור תשובה, בלי פרט קשר")
        if destination == "WEBSITE":
            return ("check", "ליד באתר: אמיתי רק אם אירוע הליד בפיקסל נורה בשליחת טופס")
        return ("check", f"ליד ביעד {destination or 'לא ידוע'}")
    if goal == "CONVERSATIONS":
        return ("check", "שיחה שנפתחה: הודעה ראשונה, לרוב טקסט מוכן מראש. לבדוק עומק שיחה")
    if goal == "QUALITY_CALL":
        return ("real", "חיוג טלפוני. לבדוק כמה חיוגים עברו 20 ו-60 שניות")
    if goal in ("OFFSITE_CONVERSIONS", "VALUE"):
        return ("check", "אירוע פיקסל: אמיתי רק אם האירוע הוא שליחת טופס או רכישה")
    if goal in ("LINK_CLICKS", "LANDING_PAGE_VIEWS", "POST_ENGAGEMENT", "PROFILE_VISIT",
                "REACH", "IMPRESSIONS", "THRUPLAY", "VISIT_INSTAGRAM_PROFILE", "PAGE_LIKES",
                "PROFILE_AND_PAGE_ENGAGEMENT", "TWO_SECOND_CONTINUOUS_VIDEO_VIEWS"):
        return ("none", "לא פנייה: מטא מאפטמת לקליקים, צפיות או מעורבות")
    return ("check", f"מטרה {goal} לא ממופה")


CONTACT_TYPES = {"PHONE", "EMAIL", "WORK_EMAIL", "WORK_PHONE_NUMBER"}
PII_TYPES = CONTACT_TYPES | {
    "FULL_NAME", "FIRST_NAME", "LAST_NAME", "STREET_ADDRESS", "POST_CODE", "ZIP",
    "DATE_OF_BIRTH", "GENDER", "ID_CPF", "ID_AR_DNI", "NATIONAL_ID", "MILITARY_STATUS",
    "MARITAL_STATUS", "RELATIONSHIP_STATUS", "JOB_TITLE", "COMPANY_NAME",
}
