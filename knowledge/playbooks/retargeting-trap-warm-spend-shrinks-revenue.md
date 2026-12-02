# The Retargeting Trap: Warm-Heavy Spend Looks Great, Then Revenue Shrinks

**Source**: https://www.tiktok.com/@carloskicksads/video/7698877515460398366
**Category**: playbooks
**Added**: 2026-10-22

## Core Insight
An account that holds spend flat because "every time we raise it, ROAS drops" usually has most of its money going to warm audiences and existing customers. That pool is finite: people do not keep buying a 3rd, 5th, 7th time with no new customers flowing in, so the warm pool shrinks, ROAS decays even at the same spend, and revenue falls. Accepting a lower ROAS on new-customer acquisition now is what keeps ROAS and revenue growing later.

## How It Works
- **The trap:** good ROAS, so spend stays the same. But because the creative is mostly retargeting-style, or the account has no exclusions, most of the budget is spent on a warm audience, and most "buyers" are existing customers or warm people.
- **Why it decays:** without investing in new-customer acquisition, the warm audience fatigues (they already bought 2-3 times), the warm pool shrinks, and ROAS falls by default.
- **The threshold he names:** 60-70% of spend on warm or existing customers predicts a big drop in revenue.
- **The fix, part 1: produce enough top-of-funnel creative** built to attract new customers (not retargeting-style ads), then verify it is working three ways:
  1. **Frequency** in Ads Manager (rising frequency = re-hitting the same people).
  2. **Audience segments breakdown** in Meta, to confirm results actually come from the New audience row (see [audience-segments-setup-and-breakdown](./audience-segments-setup-and-breakdown.md)).
  3. **The backend (Shopify):** confirm the orders are first-time customers, not repeat buyers.
- **The fix, part 2: exclusions.** Exclude existing customers, and in some businesses the warm audience too (the ad-set lever for this is [customer-lifecycle-strategy-new-customer-acquisition](./customer-lifecycle-strategy-new-customer-acquisition.md)).

## Example
On-screen whiteboard (schematic numbers, not a real account), two budgets tracked over months 1, 3 and 6:
- **70% retargeting:** 6x ROAS → 4x → 2x, the warm funnel narrows each period. Label: "Revenue shrinking."
- **80% new customers:** 3x ROAS → 3x → 3.5x, the new-customer bar keeps widening. Label: "Revenue growing."
The lower starting ROAS on the new-customer budget is the price of a pool that keeps refilling.

## When to Use
- A client's ROAS is sliding while spend has not changed, and creative and placements look fine: check the warm vs new split before touching bids or creative.
- Reading a "great ROAS" account before scaling: check frequency and the New-audience row first; a high blended ROAS can be mostly re-converted buyers.
- Pairs with [retargeting-campaign-setup](./retargeting-campaign-setup.md) (retargeting kept to about 20% of spend) and [roas-diagnosis-decision-tree](./roas-diagnosis-decision-tree.md) (which lever broke).
- **Fit for local lead/WhatsApp accounts: principle only.** The numbers are e-commerce ROAS and the check uses Shopify. For a local business the equivalent question is whether leads come from people who already follow or already bought from the business. Whether the audience-segment breakdown is available on Leads or CTWA campaigns was not checked.
