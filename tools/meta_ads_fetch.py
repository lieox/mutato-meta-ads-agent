#!/usr/bin/env python3
"""
משיכה מקבילה ומחוסנת-נפילות של כל נתוני Meta Ads שהבדיקה היומית צריכה.

למה זה קיים
------------
כשהסשן נופל באמצע (שגיאת API, תקרת שימוש), כל מה שכבר נמשך אובד אם הוא חי רק בהקשר
של קלוד ולא על הדיסק. ולולאה סדרתית על כמה חשבונות איטית מדי.

מה זה פותר
-----------
1. **מקבילות.** החשבונות נמשכים בו-זמנית ולא בטור.
2. **Checkpoint.** כל חשבון נכתב לקובץ JSON משלו ברגע שהוא חוזר.
3. **Resume.** הרצה חוזרת באותו יום מדלגת על חשבון שכבר יש לו קובץ, ולכן
   ניתוק עולה רק את החשבונות שהיו באוויר.

⛔ קריאה בלבד. יש כאן GET בלבד, אין שום מוטציה, בהתאם לכלל ה-Read-only של הסקיל.
⛔ הטוקן לא מודפס לעולם, גם לא בשגיאה.

שימוש:
    python3 ~/.claude/mutato/tools/meta_ads_fetch.py            # משיכה + resume
    python3 ~/.claude/mutato/tools/meta_ads_fetch.py --force    # להתעלם מ-checkpoint
    python3 ~/.claude/mutato/tools/meta_ads_fetch.py --status   # מה כבר יש היום
"""

import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meta_graph import GRAPH_BASE, REPORTS, token  # noqa: E402

OUT_ROOT = os.path.join(REPORTS, "raw")
WORKERS = 6
RETRIES = 3

_getaddrinfo = socket.getaddrinfo


def _prefer_ipv4(host, *args, **kwargs):
    """כש-IPv6 ל-graph.facebook.com לא עונה, פייתון מחכה את כל ה-timeout לפני מעבר ל-IPv4. מעדיפים IPv4, ו-IPv6 רק כשאין אחר."""
    res = _getaddrinfo(host, *args, **kwargs)
    v4 = [r for r in res if r[0] == socket.AF_INET]
    return v4 or res


socket.getaddrinfo = _prefer_ipv4


def get(path: str, params: dict, tok: str) -> dict:
    """
    GET מול הגרף עם ריטריי. נכשל בהחזרת dict עם error ולא בזריקה, כדי שחשבון
    אחד שנופל לא יפיל את כל ההרצה.
    """
    q = dict(params)
    q["access_token"] = tok
    url = f"{GRAPH_BASE}/{path}?{urllib.parse.urlencode(q)}"
    last = ""
    for attempt in range(RETRIES):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mutato-morning-check/1.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:400]
            last = f"HTTP {e.code}: {body}"
            # 4xx שאינו rate-limit לא ישתפר בריטריי
            if e.code not in (429, 500, 502, 503) and "throttl" not in body.lower():
                break
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 ** attempt)
    return {"error": last.replace(tok, "***") if tok in last else last}


def window(days: int) -> str:
    """
    חלון תאריכים מפורש. ⛔ `last_60d` **אינו** date_preset חוקי ב-v25.0 (הרשימה
    קופצת מ-last_30d ל-last_90d). time_range מפורש גם לא נשבר כשגרסת ה-API מתחלפת.
    עד אתמול, כי היום חלקי.
    """
    until = date.today() - timedelta(days=1)
    since = until - timedelta(days=days - 1)
    return json.dumps({"since": since.isoformat(), "until": until.isoformat()})


# ארבע הבדיקות של הסקיל, ומה כל אחת צריכה מהגרף.
def pulls(act: str) -> dict:
    ins = "spend,impressions,clicks,cpm,ctr,cpc,actions,cost_per_action_type"
    return {
        # 1. זיהוי חריגות: סדרה יומית ל-60 יום ברמת החשבון, בשתי קריאות שמתאחדות
        #    ב-merge_daily. ⛔ כשהסדרה היומית ברמת החשבון מבקשת גם actions, הגרף עלול להחזיר
        #    spend, impressions ו-clicks כ-"0" ו-cost_per_action_type כ-"0". כל קריאה לבד
        #    מחזירה ערכים נכונים. בלי time_increment זה לא קורה.
        "account_daily_60d": (f"{act}/insights", {
            "fields": "spend,impressions,clicks,cpm,ctr,cpc", "time_range": window(60),
            "time_increment": "1", "limit": "200"}),
        "account_daily_60d_actions": (f"{act}/insights", {
            "fields": "actions", "time_range": window(60), "time_increment": "1", "limit": "200"}),
        # 2. רווחיות: CPA לאדסט ב-3 ימים אחרונים
        "adset_3d": (f"{act}/insights", {
            "fields": "adset_id,adset_name," + ins, "level": "adset",
            "date_preset": "last_3d", "limit": "200"}),
        # 4. תקציב: הוצאה למודעה ב-3 ימים אחרונים
        "ad_3d": (f"{act}/insights", {
            "fields": "ad_id,ad_name," + ins, "level": "ad",
            "date_preset": "last_3d", "limit": "300"}),
        # 3. עייפות קריאייטיב: מגמה שבועית ל-30 יום ברמת המודעה
        "ad_weekly_30d": (f"{act}/insights", {
            "fields": "ad_id,ad_name,spend,impressions,ctr,cpc", "level": "ad",
            "date_preset": "last_30d", "time_increment": "7", "limit": "300"}),
        # גיל המודעה, ל"רץ 30+ יום"
        "ads_meta": (f"{act}/ads", {
            "fields": "id,name,created_time,effective_status,adset_id", "limit": "300"}),
    }


def merge_daily(base: list, acts: list) -> list:
    """
    מאחד את שתי הקריאות של הסדרה היומית לפי תאריך, ומחשב cost_per_action_type
    כהוצאה חלקי ערך הפעולה. יום שיש בו פעולות בלי הוצאה (ייחוס של 7 ימים) נשאר
    עם הוצאה 0 ובלי עלות לפעולה.
    """
    by_day = {r["date_start"]: dict(r) for r in base}
    for r in acts:
        row = by_day.setdefault(r["date_start"], {
            "date_start": r["date_start"], "date_stop": r.get("date_stop", r["date_start"]),
            "spend": "0", "impressions": "0", "clicks": "0"})
        row["actions"] = r.get("actions") or []
    merged = []
    for day in sorted(by_day):
        row = by_day[day]
        spend = float(row.get("spend") or 0)
        row["cost_per_action_type"] = [
            {"action_type": a["action_type"], "value": f"{spend / float(a['value']):.6f}"}
            for a in row.get("actions", []) if spend > 0 and float(a.get("value") or 0) > 0]
        merged.append(row)
    return merged


def fetch_account(acct: dict, tok: str, out_dir: str) -> dict:
    act = acct["account_id"] if acct["account_id"].startswith("act_") else "act_" + acct["account_id"]
    result = {"account_id": act, "name": acct.get("name"),
              "account_status": acct.get("account_status"), "pulled_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    errors = []
    for key, (path, params) in pulls(act).items():
        r = get(path, params, tok)
        if "error" in r:
            errors.append(f"{key}: {r['error'][:160]}")
            result[key] = None
        else:
            result[key] = r.get("data", r)
    acts = result.pop("account_daily_60d_actions", None)
    if result.get("account_daily_60d") is not None and acts is not None:
        result["account_daily_60d"] = merge_daily(result["account_daily_60d"], acts)
    result["errors"] = errors
    result["ok"] = not errors
    path = os.path.join(out_dir, f"{act}.json")
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)
    os.replace(tmp, path)  # כתיבה אטומית: ניתוק באמצע לא משאיר קובץ חלקי
    return result


def prune(keep_days: int = 7) -> None:
    """
    הגלם מצטבר. שומרים שבוע אחורה, שזה מספיק כדי לחזור לדוח של אתמול ולבדוק מאיפה מספר הגיע.
    """
    try:
        dirs = sorted(d for d in os.listdir(OUT_ROOT) if len(d) == 10 and d[4] == "-")
    except OSError:
        return
    import shutil
    for d in dirs[:-keep_days]:
        shutil.rmtree(os.path.join(OUT_ROOT, d), ignore_errors=True)


def main() -> int:
    force = "--force" in sys.argv
    today = date.today().isoformat()
    out_dir = os.path.join(OUT_ROOT, today)
    os.makedirs(out_dir, exist_ok=True)

    if "--status" in sys.argv:
        files = sorted(f for f in os.listdir(out_dir) if f.endswith(".json") and not f.startswith("_"))
        print(f"{len(files)} חשבונות כבר נמשכו היום ({today}):")
        for f in files:
            d = json.load(open(os.path.join(out_dir, f), encoding="utf-8"))
            print(f"  {'OK ' if d.get('ok') else 'ERR'} {d['account_id']:24s} {d.get('name') or ''}")
        return 0

    tok = token()
    accounts = get("me/adaccounts", {"fields": "account_id,name,account_status,amount_spent", "limit": "100"}, tok)
    if "error" in accounts:
        print(f"נכשל בשליפת רשימת החשבונות: {accounts['error']}", file=sys.stderr)
        return 1
    accounts = accounts.get("data", [])
    print(f"{len(accounts)} חשבונות נגישים")

    todo, skipped = [], []
    for a in accounts:
        act = a["account_id"] if a["account_id"].startswith("act_") else "act_" + a["account_id"]
        if not force and os.path.exists(os.path.join(out_dir, f"{act}.json")):
            skipped.append(act)
        else:
            todo.append(a)
    if skipped:
        print(f"מדלג על {len(skipped)} שכבר נמשכו היום (checkpoint)")

    done, failed = [], []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futs = {pool.submit(fetch_account, a, tok, out_dir): a for a in todo}
        for fut in as_completed(futs):
            a = futs[fut]
            try:
                r = fut.result()
            except Exception as e:  # noqa: BLE001
                failed.append((a.get("account_id"), f"{type(e).__name__}: {e}"))
                continue
            (done if r["ok"] else failed).append(
                (r["account_id"], "" if r["ok"] else r["errors"][0][:120]))
            print(f"  {'OK ' if r['ok'] else 'ERR'} {r['account_id']:24s} {r.get('name') or ''}")

    status = {
        "date": today, "elapsed_sec": round(time.time() - t0, 1),
        "accessible": len(accounts), "fetched": len(done),
        "skipped_checkpoint": skipped,
        "failed": [{"account_id": a, "error": e} for a, e in failed],
    }
    with open(os.path.join(out_dir, "_status.json"), "w", encoding="utf-8") as fh:
        json.dump(status, fh, ensure_ascii=False, indent=1)

    print(f"\nהושלם ב-{status['elapsed_sec']}ש'. נמשכו {len(done)}, נכשלו {len(failed)}, "
          f"דולגו {len(skipped)}.")
    if failed:
        print("⚠️ חשבונות שנכשלו (הרץ שוב כדי לנסות רק אותם):")
        for a, e in failed:
            print(f"  {a}: {e}")
    prune()
    print(f"\nגלם: {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
