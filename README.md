# mutato: סוכן Meta Ads ל-Claude Code

A Hebrew Meta Ads media buyer for Claude Code: one agent, four skills, read-only check tools and 48 playbooks. The shipped tools only read, and the agent is instructed to ask before any account change.

mutato קורא את חשבון המודעות שלך, בודק מה באמת נספר כתוצאה, מסמן מודעות שלא כדאי להעלות, ומכין סבב קריאייטיב חודשי. כל שינוי יוצא ממנו כהצעה מנוסחת (מזהה, לפני, אחרי, השפעה על התקציב), ואתה מבצע או מאשר אותה.

**הכלים כאן קוראים בלבד, ולסוכן המשנה יש רק כלי קריאה.** בפקודה `/mutato` הוא רץ בסשן הראשי עם כל הכלים שחיברת, ושם ההגבלה היא הוראה ולא חסימה: כדאי להשאיר את אישורי הכתיבה של Claude Code דלוקים, ועדיף טוקן עם `ads_read` בלבד. שלב הבנייה ב-`meta-creative-engine` יוצר מודעות דרך השרת הרשמי של מטא, באישור לכל כתיבה.

הוא נבנה סביב עסקים מקומיים בתקציב קטן: לידים, וואטסאפ ושיחות טלפון. יש כאן גם פלייבוקים לחנויות אונליין ולתקציבים גבוהים, ומפת התאמה שאומרת מה מתאים למה.

## מה יש כאן

| | |
|---|---|
| `agents/mutato.md`, `commands/mutato.md` | הסוכן, והפקודה `/mutato` |
| `skills/meta-lead-reality-check` | מה מטא סופרת כ"תוצאה", ומה הלידים ענו בפועל (סיכומים בלבד, בלי שמות וטלפונים) |
| `skills/meta-ad-preflight` | בדיקה לפני עלייה: PASS, WARN או FAIL לכל מודעה, עם סיבה |
| `skills/meta-creative-engine` | סבב קריאייטיב חודשי: ראיות, פרסונות, 6-8 קונספטים, בנייה כבויה, קריאה ביום 7 וביום 14 |
| `skills/meta-ads-morning-check` | דוח בוקר על כל החשבונות |
| `tools/` | חמישה כלי פייתון שקוראים מה-Graph API, רישום מקומי של מספרי העסק, ומודול משותף. בלי התקנת חבילות |
| `knowledge/` | חוקי עבודה, 48 פלייבוקים עם מפת התאמה, ותבניות לחוקי חשבון ולתיק לקוח |

## התקנה

צריך Claude Code, Python 3.9 ומעלה, וטוקן של מטא.

```bash
git clone https://github.com/lieox/mutato-meta-ads-agent.git
cd mutato-meta-ads-agent
./install.sh
```

ההתקנה מעתיקה את הסוכן, הפקודה והסקילים ל-`~/.claude/`, ואת הכלים והידע ל-`~/.claude/mutato/`. מה שכבר קיים שם מגובה. הזיכרון, חוקי החשבון, תיקי הלקוחות והטוקן שלך לא נדרסים בעדכון.

אחר כך:

1. **טוקן:** להעתיק את `.env.example` ל-`~/.claude/mutato/.env`, למלא את `META_ACCESS_TOKEN`, ולהריץ `chmod 600 ~/.claude/mutato/.env`.
2. **חוקי חשבון:** להעתיק את `~/.claude/mutato/knowledge/account-rules.example.json` ל-`account-rules.json` באותה תיקייה, ולמלא את החשבונות שלך. אפשר לבקש מ-mutato לעשות את זה איתך. `account_guard.py` ו-`business_outcomes.py` צריכים את הקובץ הזה.
3. להפעיל מחדש את Claude Code.

### הרשאות הטוקן

- **ביצועים, מודעות ואדסטים:** `ads_read`.
- **טפסי לידים:** לפי [התיעוד של מטא](https://developers.facebook.com/docs/marketing-api/guides/lead-ads/retrieving) צריך גם `leads_retrieval`, `pages_show_list`, `pages_read_engagement`, `pages_manage_ads` ו-`ads_management`. בלעדיהן מריצים את בדיקת הלידים עם `--no-forms`.

הכלים שולחים רק בקשות GET, גם כשלטוקן יש הרשאת כתיבה.

### שרתי MCP (לא חובה)

בלי MCP הסוכן עובד עם הכלים והטוקן. שני שרתים מרחיבים אותו:

- השרת הרשמי של מטא: `claude mcp add --transport http meta-official https://mcp.facebook.com/ads`, ואז התחברות דרך `/mcp`.
- שרת קהילתי בהרצה מקומית בשם `meta-ads` (למשל `meta-ads-mcp`), לקריאה.

לסוכן המשנה מוגדרים רק כלי קריאה משניהם. אם נתת לשרת שם אחר, צריך לעדכן את שמות הכלים ב-`agents/mutato.md`.

## שימוש

```
/mutato תבדוק את act_XXXXXXXX, הלקוח אומר שהלידים לא טובים
/mutato מה צריך לתקן במודעות לפני שאני מפעיל אותן
/mutato תכין חבילת קריאייטיב ל-act_XXXXXXXX
/mutato בדיקת בוקר
```

אפשר גם להריץ כלי ישירות:

```bash
python3 ~/.claude/mutato/tools/lead_reality_check.py act_XXXXXXXX
python3 ~/.claude/mutato/tools/ad_preflight.py act_XXXXXXXX --include-paused 7
python3 ~/.claude/mutato/tools/creative_scoreboard.py act_XXXXXXXX --days 60
python3 ~/.claude/mutato/tools/account_guard.py --all
```

## פרטיות

- הטוקן נקרא מ-`.env` או ממשתנה סביבה, ומוסר מהודעות השגיאה.
- שדות מזהים של לידים (שם, טלפון, מייל) לא יוצאים לפלט. תשובות חופשיות מוצגות רק בבקשה מפורשת (`--show-text`), עם מספרים, מיילים וקישורים מוסתרים, ולא נשמרות לקובץ. כשהסוכן מריץ את הכלי הפלט נכנס לשיחה עם Claude, ושמות בתוך טקסט חופשי לא מוסתרים.
- `.gitignore` חוסם טוקן, חוקי חשבון, מספרי עסק, תיקי לקוחות ודוחות.

## מגבלות

- הכלים נבדקו על macOS. ב-Windows מריצים את ההתקנה ב-Git Bash ומוסיפים `pip install tzdata`. לא נבדק על Windows או Linux.
- הסכומים מודפסים עם ₪. בחשבון במטבע אחר, המספר הוא במטבע של החשבון.
- שעות הלידים מוצגות בשעון ישראל. מטא מחזירה לידים של 90 יום אחורה בלבד.
- עומק שיחה (`messaging_user_depth_*`) לא מתועד ב-API, ומטא יכולה לשנות אותו.
- טיוטה שלא פורסמה לא נראית ב-Graph, ולכן הבדיקה לפני עלייה לא רואה אותה.
- הבדיקה ללקוח רפואי היא לפי מילים, ואינה ייעוץ משפטי.

## רישיון

MIT. רוב הפלייבוקים הם סיכומים של תוכן ציבורי עם קישור למקור, ראו [CREDITS.md](CREDITS.md). הפרויקט אינו קשור למטא.
