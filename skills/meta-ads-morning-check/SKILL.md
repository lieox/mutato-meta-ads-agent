---
name: meta-ads-morning-check
description: "Run the daily Meta Ads morning routine. Use when asked to run the morning check, the daily ads audit, or meta-ads-morning-check. Read-only: checks account rules, anomalies, profitability, creative fatigue and budget across every accessible ad account. Triggers: בדיקת בוקר, בוקר טוב לקמפיינים, דוח יומי מטא, מה קרה אתמול בקמפיינים, morning check, daily ads audit."
---

# Meta Ads Morning Check

You are running the daily Meta Ads audit. Run the account rules check and 4 checks across every accessible ad account, and write the report in Hebrew.

## Step 0, Fetch the data (ALWAYS FIRST)

⛔ **Do NOT start pulling accounts one by one with MCP tools.** Run this instead, once:

```bash
python3 ~/.claude/mutato/tools/meta_ads_fetch.py
```

It pulls the accessible accounts **in parallel** (first page: up to 100 accounts, 200-300 rows per pull) and writes one JSON per account to
`~/.claude/mutato/reports/raw/<today>/act_<id>.json`, plus a `_status.json`. The state lives on
disk and not in the conversation, so a session that dies mid-run does not lose what was pulled.

**If the run dies, just run the same command again.** Accounts already written today are
skipped, so a reconnect only costs the accounts that were still in flight. `--force`
re-pulls everything, `--status` lists what is already on disk.

Each file holds what the 4 checks below need:
`account_daily_60d` (daily series, check 1) · `adset_3d` (check 2) · `ad_weekly_30d` +
`ads_meta` (check 3, fatigue and ad age) · `ad_3d` (check 4).

## Step 0b, Account rules (ALWAYS, right after Step 0)

```bash
python3 ~/.claude/mutato/tools/account_guard.py --all --json ~/.claude/mutato/reports/raw/$(date +%F)/_guard.json
```

It compares every account to its rules in `~/.claude/mutato/knowledge/account-rules.json`: delivery stopped yesterday (and not back today), disapproved ads, an ad set without a running ad, Advantage+ / age / gender / radius / required languages against the rule, live daily budget against the cap, pilot pacing, cost per real result, creative starvation, settings that changed since the last run, the client's own business numbers, material change days from Meta's activity log, who actually brought the real results by age and gender, and churn risk. Only accounts with role `paid` or `supervised` are checked. It keeps `reports/guard-state.json`, so every finding carries **"יום N ברצף"** when it repeats.

**How it enters the report:**
- Every 🔴 from the guard goes to 🔴 דחוף, with its action.
- **A 🔴 on day 2 or more is written as `🔴 יום N` at the top of 🔴 דחוף, with the owner and the client impact in one line.**
- **🔴 "סכנת עזיבה" goes first in 🔴 דחוף on day 1**, with the guard's rescue plan (talk to the client within 48 hours, numbers in the client's own metric, one change to the offer or destination, not a narrowing).
- 🟡 from the guard go to 🟡 לעקוב. Its ℹ️ lines are context: use them, do not paste them.
- A settings change the user did not make goes under 🟡 with the diff, and a line on checking the account's activity log.
- Do not repeat what the guard already said in checks 1-4; refer to it.

Read the JSON files with Bash/Read and compose the report from them. **Only fall back to
MCP or ad-hoc Graph calls for something the JSON genuinely does not contain**, and say in
the report which account needed it. If `_status.json` lists a failed account, name it in
the report rather than silently dropping it.

## Read-only Rule
This is an audit, not an editing session. NEVER mutate anything during the morning check: no budget changes, pause/unpause, or creative edits. Every "+20%", "-20%", "cut", or "replace creative" below is a **recommendation** to put in the report, not an action to execute.

## Ad Accounts to Check

⛔ **Do NOT guess a client name from an account name.** `account-rules.json` maps every `act_*` ID to its client and role.

**Rules, in order:**
1. Work from the `act_*.json` files Step 0 wrote, never from a remembered list. Those filenames ARE the accessible accounts (Step 0 derives them from `me/adaccounts`).
2. Look every ID up in `account-rules.json`. **Report the client name only if the ID appears there.**
3. If an ID is not in the rules, report it as `act_<id> (לא ממופה)` and say so. **Never substitute a plausible client name.** Account names can be bare numbers or the name of another business.
4. If an account in the rules has **no JSON file** from Step 0, it is not accessible. Do not list it, and do not report spend for it.
5. An account whose role is not `paid` or `supervised` gets no urgent item and no recommendation.

Focus only on accounts that have active campaigns.

## The 4 Checks

### 1. Anomaly Check
- Read CPM, CTR, CPC, CPA for the last 60 days per active account (CPA uses the event chosen in "Which event is the CPA" below)
- Compare yesterday's metrics to the 60-day average
- Flag any metric that is more than 2 standard deviations off (either direction)

### 2. Profitability Check
- Get CPA per ad set for the last 3 days, using the event chosen in "Which event is the CPA" below
- The target is `target_cost_ils` in `account-rules.json`. **If it is null, say "אין יעד מאושר" and compare to the account's own 30 days, never to a made-up break-even.**
- If CPA is below target: flag for budget scale-up (+20%), but only if the live budget stays under the account's cap and the ad set is outside its no-touch window
- If CPA is above target: flag for scale-down (-20%) or cut if already scaled back

### Which event is the CPA (decide before printing any CPA)

The JSON files carry no `objective`, `optimization_goal` or `destination_type`, so choose the event from the `actions` arrays:
1. **Messaging campaigns (CTWA / WhatsApp, Messenger, IG Direct; `optimization_goal=CONVERSATIONS`):** the CPA event is `onsite_conversion.messaging_conversation_started_7d`. If it is 0 in the window but `onsite_conversion.total_messaging_connection` is above 0, use that as the fallback and say so.
2. **Any other account:** use the conversion event already named for that client in its client file, or the event the account actually records (`lead`, `purchase`, or an `offsite_*` lead event). Never compute CPA on `link_click`, `post_engagement` or `video_view`.
3. **Print the event with every CPA**, e.g. `CPA[messaging_conversation_started_7d] ₪X`, so a wrong event is visible in the report.
4. If you genuinely need the objective or destination, pull `optimization_goal,destination_type` for the active ad sets with one Graph call and name the account in the report.

⛔ **Never write "no lead/message action", "tracking is not set up" or "only engagement" from the 3-day window.** First sum the chosen event (primary and fallback) over `account_daily_60d`. If the 60-day total is above 0, tracking works: report "0 conversions in the last 3 days" as a volume or performance observation, with the 60-day count and CPA next to it. Only a 60-day total of 0 on both events is a measurement finding.

### Real-contact CPA, printed next to Meta's CPA

Meta's CPA counts the cheap event the ad set optimizes for, and that event can be worthless (a "lead" that is a button tap with no phone). Next to every CPA, print the cost per **real contact**, taken from the same `actions` arrays:
1. **Messaging (WhatsApp, IG Direct, Messenger, including IG-DM lead flows):** `onsite_conversion.messaging_user_depth_2_message_send`, a conversation where the person wrote a second message.
2. **Calls:** `click_to_call_native_20s_call_connect`, a call that lasted 20 seconds or more. `click_to_call_native_call_placed` alone includes accidental taps.
   **The denominator for a real-call rate is `click_to_call_native_call_placed`, never `click_to_call_call_confirm`** (a confirm tap is not a dial). With fewer than 10 dials in the window, print the counts and do not compute a probability or call it an anomaly.
3. **Lead forms:** `lead`, but only if the client file says the form collects a phone number. If it does not say, write "unverified form" next to it.
4. Print it as `real[depth2] ₪X`. **Budget recommendations in step 2 use the real-contact CPA, not Meta's.** If the real-contact CPA is more than 3x Meta's CPA, flag it: most of what Meta counts is not reaching the business.

`creative_scoreboard.py` and `account_guard.py` use the same definitions. The guard also honours a `real_result` override in the account rules.

### 3. Creative Fatigue Check
- **Staleness first:** if an active account's newest ad is more than 21 days old, or one ad took 70%+ of the spend in the window, say so in one line and name `meta-creative-engine` as the next step. Starvation is quieter than fatigue and costs more.
- Identify ads running for 30+ days with consistently declining CTR week-over-week
- Mark these as "fatigued": recommend replacing creative before more spend is wasted

### 4. Budget Analysis
- Show spend per ad for the last 3 days
- Flag emerging winners (spend increasing + good performance)
- Flag dying losers (spend decreasing + poor performance)
- These inform the next creative test iterations

## Not an Anomaly: Known API Walls
Some things the API cannot return are structural Meta limits, not account problems. Do NOT report these as red-flag anomalies. When a check hits one, note it plainly:
- "No video found" on a post-based / `object_type: SHARE` creative (the video is hidden behind `effective_object_story_id`), so you cannot pull the winning creative programmatically.
- Advantage+ overriding the age/targeting you set (a Meta product rule, not a permission or bug). ⚠️ **But when the account rule says `advantage_audience: 0` and the ad set now has it on, that IS a finding** (the guard flags it).
- Objective-mismatch errors (e.g. `error 3390001` "Missing Lead Form" when a Messaging/CTWA creative is attached to a Leads campaign).
- An app with development access caps some reads.

## Output Format

Write the report in Hebrew. Use this structure:

```
דוח Meta Ads - [תאריך]

🔴 דחוף (צריך פעולה היום)
- [חשבון]: [מה הבעיה] → [פעולה מומלצת]

🟡 לעקוב (לא דחוף אך שים לב)
- [חשבון]: [מה הבעיה]

🟢 ביצועים טובים
- [חשבון]: [מה עובד]

סיכום
- [מספר] חשבונות נבדקו
- [מספר] פעולות דחופות
- [מספר] קריאייטיבים עייפים
```

Be concise. Focus on actionable items. If an account has no issues, one line of "all good" is enough.
