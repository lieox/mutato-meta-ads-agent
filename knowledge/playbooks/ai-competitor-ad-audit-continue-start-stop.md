# AI Competitor Ad Audit: Continue / Start / Stop Report in 10 Minutes

**Source**: https://www.tiktok.com/@carloskicksads/video/7698562489033690399
**Category**: playbooks
**Added**: 2026-10-21

## Core Insight
One prompt turns the Meta Ad Library into a strategy document: an AI audits every competitor's active ads, compares them to yours, and returns only what changes your next move, framed as what to Continue, Start and Stop. The value is the forced output shape plus a final check against your own business context, not the scraping.

## How It Works
- Ask the AI to audit the competitors' Facebook ads and keep only "the things that matter the most", not background or grounding information.
- Required output, as shown on screen in the generated PDF:
  1. **The takeaway**: 4 numbered one-liners (e.g. "you out-test everyone", "competitors win on offer", "video dominates", "you repeat one headline, competitors rotate angles").
  2. **Comparison table** per competitor: active ads count, video share (video/static %), longest-running ad with date, core angle.
  3. **Competitor cards**: longest-running ad + core angle per brand, with a "View ad" link.
  4. **What changes now**: Continue (what you already do better), Start (what to test, each tied to the competitor who proves it), Stop (habits that cost you).
  5. **Ad links**: Meta Ad Library links per competitor (longest-running ad, active ad 1, active ad 2, browse all active ads).
- Juxtapose their winning ads against your own winning ads, so the gaps are concrete.
- Last step: make the AI verify whether each recommendation actually matters for your business, context and goals before you act on it.
- Winner signal: Meta does not show impressions for commercial ads in the US, so **longest-running ad is the closest proxy for a winner** (footnote in the report). Same logic as the 30+ day filter in `/spy` (external skill, not included here).

## Example
Coffee-alternative brand RYZE against Everyday Dose (~500 active ads, 64% video, core angle 70% off + gifts + shipping), MUDWTR (~230, 96% video, education + mystery gift) and Four Sigmatic (~55, 56% video, direct benefit hooks). Continue: the ~6,019-ad testing volume, the morning-ritual positioning, Spanish-language ads nobody else runs. Start: gift-with-purchase, deeper discount stacking, 1-2 minute ingredient explainer videos. Stop: repeating one headline across thousands of ads, bringing a soft offer to a discount fight, letting milestones pass without dedicated creative.

## When to Use
- Before a creative cycle (`meta-creative-engine`) or a new-client kickoff, as the competitor input to the concept pack.
- For a local client the same shape works with 2-4 local competitors from the Ad Library; expect far fewer active ads, so "longest-running" matters more than ad counts.
- Pairs with `five-claude-skills-replace-meta-agency` (/spy and /competitive-ads-extractor do the pulling; this file is the report format) and the competitor step in `claude-ai-meta-media-buyer-agent`.

## Limits
- The prompt itself is not shown in the video, only its spoken description and the resulting PDF. The output sections above are read off the screen.
- Ad counts and video share describe effort, not results. Treat Start items as hypotheses to test, not proven moves.
