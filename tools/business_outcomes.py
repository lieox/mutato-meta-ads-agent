#!/usr/bin/env python3
"""
מספרי העסק של הלקוח: פנייה, פגישה, מכירה (או השלבים שהוגדרו לו), לפי תקופה.

למה זה קיים
------------
מטא סופרת פניות, והעסק סופר פגישות ומכירות. הכלי שומר את המספרים של העסק ליד המספרים של מטא.

השלבים של כל עסק מוגדרים ב-account-rules.json (business_funnel, ברמת החשבון או בתוך scopes).
המספרים נשמרים כאן, שורה לכל תקופה. account_guard.py מציג אותם ליד המספרים של מטא,
ומתריע 🔴 כשאין מספרים 14 יום.

⛔ רק סיכומים. בלי שמות, בלי טלפונים, בלי שום פרט של ליד.

שימוש:
    python3 business_outcomes.py add act_XXXXXXXX --label "שם העסק" \\
        --since YYYY-MM-DD --until YYYY-MM-DD --count פנייה=10 --count פגישה=4 --count מכירה=2 \\
        --source "מי מסר ומתי"
    python3 business_outcomes.py show [act_XXXXXXXX]
"""

import argparse
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meta_graph import HOME, load_rules  # noqa: E402

DATA_PATH = os.path.join(HOME, "knowledge", "business-outcomes.jsonl")


def labels(rule):
    """העסקים בחשבון: השם הראשי, ועוד כל scope."""
    return [rule["client"]] + [s["label"] for s in rule.get("scopes") or []]


def funnel_for(rule, label):
    for s in rule.get("scopes") or []:
        if s["label"] == label:
            return s.get("business_funnel")
    return rule.get("business_funnel") if label == rule["client"] else None


def entries(act=None, label=None):
    out = []
    try:
        for line in open(DATA_PATH, encoding="utf-8"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if (act is None or r.get("act") == act) and (label is None or r.get("label") == label):
                out.append(r)
    except OSError:
        pass
    return sorted(out, key=lambda r: (r.get("until", ""), r.get("logged", "")))


def latest(act, label):
    e = entries(act, label)
    return e[-1] if e else None


def add(args, rules):
    act = args.account if args.account.startswith("act_") else f"act_{args.account}"
    rule = rules["accounts"].get(act)
    if not rule:
        sys.exit(f"{act} לא נמצא ב-account-rules.json")
    label = args.label or rule["client"]
    if label not in labels(rule):
        sys.exit(f"'{label}' אינו עסק בחשבון. האפשרויות: {', '.join(labels(rule))}")
    funnel = funnel_for(rule, label)
    if not funnel:
        sys.exit(f"ל-'{label}' אין business_funnel ב-account-rules.json. להגדיר קודם את השלבים")
    counts = {}
    for c in args.count:
        name, _, num = c.rpartition("=")
        if not name or not num.isdigit():
            sys.exit(f"'{c}': הפורמט הוא שלב=מספר")
        counts[name.strip()] = int(num)
    unknown = set(counts) - set(funnel["stages"])
    if unknown:
        sys.exit(f"שלבים לא מוכרים: {', '.join(unknown)}. השלבים של '{label}': {', '.join(funnel['stages'])}")
    try:
        since, until = date.fromisoformat(args.since), date.fromisoformat(args.until)
    except ValueError:
        sys.exit("--since ו---until בפורמט YYYY-MM-DD")
    if since > until or until > date.today():
        sys.exit("התקופה לא תקינה: since אחרי until, או until בעתיד")
    rec = {"act": act, "label": label, "since": args.since, "until": args.until,
           "counts": {s: counts[s] for s in funnel["stages"] if s in counts},
           "source": args.source, "logged": date.today().isoformat()}
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"נרשם: {label} {since:%d.%m}-{until:%d.%m}: " + " · ".join(f"{v} {k}" for k, v in rec["counts"].items()))


def show(args, rules):
    act = None
    if args.account:
        act = args.account if args.account.startswith("act_") else f"act_{args.account}"
    for r in entries(act):
        print(f"{r['act']} · {r['label']} · {r['since']}..{r['until']} · "
              + " · ".join(f"{v} {k}" for k, v in r["counts"].items()) + f" · {r['source']}")


def main():
    ap = argparse.ArgumentParser(description="מספרי העסק של הלקוח לפי תקופה")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("account")
    a.add_argument("--label", help="העסק בתוך חשבון משותף (scope). ברירת מחדל: השם הראשי")
    a.add_argument("--since", required=True)
    a.add_argument("--until", required=True)
    a.add_argument("--count", action="append", required=True, help="שלב=מספר, פעם לכל שלב")
    a.add_argument("--source", required=True, help="מי מסר ומתי")
    s = sub.add_parser("show")
    s.add_argument("account", nargs="?")
    args = ap.parse_args()
    (add if args.cmd == "add" else show)(args, load_rules())


if __name__ == "__main__":
    main()
