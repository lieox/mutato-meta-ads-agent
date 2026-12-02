# Audience Segments: Define Engaged + Existing Customers, Then Break Down Results by Segment

**Source**: https://www.tiktok.com/@benheathmarketing/video/7694691028221185302
**Category**: playbooks
**Added**: 2026-10-15

## Core Insight
Defining "Engaged audience" and "Existing customers" in Advertising settings unlocks a Breakdown by audience segment in the Campaigns view, which shows how many results (and at what cost per result) come from net-new people versus people who already knew you or already bought. Without it you cannot tell whether a "winning" campaign is acquiring customers or just re-converting warm ones. Ben Heath frames it as table stakes: "you can't call yourself a serious Meta advertiser unless you've got this set up."

## How It Works
- Ads Manager left menu → **Advertising settings** → **Audience segments** card (shows "Defined" once set).
- **Engaged audience** = aware of the business or interacted, but has not purchased. Fill with custom audiences, e.g. website visitors (all website visitors 180 days) and an email/customer list.
- **Existing customers** = purchased or signed up. Fill with a customer list CSV and a website Purchase audience (e.g. Purchase 730 days).
- Per the dialog itself: these settings apply to **all sales campaigns in the ad account**.
- Then: Campaigns tab → **Breakdown** → **Audience segments**. Every campaign splits into rows: New audience / Engaged audience / Existing customers / Unknown, each with its own Results and Cost per result.
- Read it for: where results really come from, where the spend goes, and cost per result per segment.
- Same segment definitions feed the ad-set "Customer lifecycle strategy" dropdown (see [customer-lifecycle-strategy-new-customer-acquisition](./customer-lifecycle-strategy-new-customer-acquisition.md)); without defined segments, "Acquire new customers" has nothing to exclude.

## Example
On-screen account, last 30 days:
- "Sales Promotion Campaign": 581 purchases at $41.45 → New 310 at $43.24 · Engaged 227 at $39.90 · Existing 43 at $37.63 · Unknown 1.
- "Sales Catalog": 497 at $25.34 → New 208 at $28.35 · Engaged 192 at $25.75 · Existing 97 at $18.05.
Reading: in both campaigns roughly half or less of the purchases are from new people, and new people cost the most per result. The blended CPA flatters the campaign; the New-audience row is the real acquisition cost.

## When to Use
- Auditing any sales/purchase campaign before scaling or declaring a winner: check the New-audience row, not the blended CPA.
- Before switching an ad set to "Acquire new customers": define the segments first.
- **Fit for local lead/WhatsApp accounts: not verified.** The dialog states it applies to sales campaigns; whether the breakdown is available on Leads or Engagement (CTWA) campaigns was not checked. Check in the account itself before promising it in a report.
