# Disable Audience Network Placements to Instantly Improve ROAS

**Source**: https://www.tiktok.com/@carloskicksads/video/7642084625229155614 (also: https://www.tiktok.com/@benheathmarketing/video/7698367502463536406 - Value Rules workaround after Meta removed placement selection)
**Category**: playbooks
**Added**: 2026-05-21
**Updated**: 2026-10-21

## Core Insight
Audience Network placements (in-app ads) waste budget with high CTR but near-zero conversions, people click by accident. Turning them off account-wide takes 30 seconds and can improve ROAS almost overnight.

## How It Works
1. Go to Meta Ads Manager → All Tools → Advertising Settings
2. Find Placement Controls
3. Untoggle Audience Network and Audience Network Rewarded Video placements
4. Also remove app placements and display-only placements
5. Optional: segment data first to verify they're underperforming before disabling

## When the placement toggle is gone: Value Rules workaround (Ben Heath, Oct 2026)
Ben Heath reports that Meta removed the ability to choose which placements ads do and don't run on. His workaround pushes the placement out through bidding instead of a toggle:
1. Ad account → **Advertising Settings** → **Value rules** → **Create a rule set**.
2. Criteria type: **Placement** (up to 2 criteria per rule). Select the placement to avoid, usually **Audience Network** (the list also offers FB Feed/Stories/Reels and IG Feed/Stories/Reels).
3. Switch "Increase bid by" to **Decrease bid by** and set the maximum, **90%**.
4. Save the rule set and **apply it to the ad sets** running the ads (a rule set is attached per campaign/ad set, it is not account-wide by default).
5. With bids cut 90%, Meta effectively stops delivering to that placement inside those ad sets. His words: "not a perfect fix... but it certainly helps". It lowers delivery, it does not guarantee zero.

**Check before relying on it:** the removal may not have reached every account, so look for the placement toggle first. Use the Value Rules route only when the placement toggle is actually missing, and confirm with a placement breakdown after a few days that Audience Network spend is near zero.

## Example
Audience Network placements spending heavily with good CTR but terrible ROAS → disable them → remaining budget concentrates on Feed and Stories where there is real purchase intent.

## When to Use
Any account that uses Advantage+ placements or hasn't explicitly blocked Audience Network; when ROAS is unexpectedly low despite decent CTR; as a baseline account hygiene step when inheriting a new account.
