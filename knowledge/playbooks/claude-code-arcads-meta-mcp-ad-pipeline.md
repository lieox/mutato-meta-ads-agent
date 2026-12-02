# Claude Code + Arcads + Meta MCP: Automated Static-Image Ad Pipeline

**Source**: https://www.tiktok.com/@mr.paidsocial/video/7676321627109477645
**Category**: playbooks
**Added**: 2026-08-25

## Core Insight
Caleb Kruse (@mr.paidsocial, on-screen hook "Claude just destroyed ad agencies") claims $30k+ from AI-generated static image ads that Claude Code built and uploaded to Meta for him while he "was laying in bed", at ~10-50 cents per image. The whole loop is one operator (Claude Code) wired to three tools: Arcads for the images, an Airtable swipe file for selection, and the Meta Ads MCP for upload.

## How It Works
1. **Install Claude Desktop.**
2. **Clone the repo into Claude Code.** Open the GitHub repo `github.com/krusemediallc/arcads-claude-code`, then in Claude Desktop's Code tab paste that repo URL and ask Claude Code to set it up.
3. **Wire up Arcads (the image generator).** Go to arcads.ai, sign up, open Settings -> Public API, copy the secret key, and make it available to Claude Code (keep it in a `.env` file, not in the chat).
4. **Connect the Meta Ads MCP.** Use Meta's own hosted "Ads MCP Server". Copy the MCP URL, then in Claude Desktop -> Settings -> Add custom connector -> paste the MCP URL -> Add -> connect your Meta ads account. Now Claude can read/write the ad account directly.
5. **The step 99% skip: give Claude an ad database.** His swipe file lives in Airtable with 2000+ example ads. Copy the Airtable URL and hand it to Claude Code as the reference/inspiration library.
6. **Prompt to generate.** Tell it: "Here is a database full of ads. Pick 50 you think will work best for my offer. Ask me 20 questions to make sure we get this right." Claude Code then interviews you about offer, creative style, and any gaps before generating, so the first batch is on-target.
7. **Output:** ~50 static image ads ready to test in the ad account.
8. **Upload without breakage.** Tell Claude Code to upload the creatives into your ad account. To stop it misconfiguring anything, give it the ad ID of ONE ad you built manually; Claude pulls that ad and clones all its existing settings, swapping in only the new creative.

## Example
On-screen proof is a Skool sales dashboard (purchases + cost-per-result rows) presented as "receipts". The pitch: image ads cost ~10-50 cents each to produce, and multiple other creators are already running the same method.

## When to Use
When you want to mass-produce and launch static image ad creatives on Meta at near-zero production cost, using Claude Code as the operator: Arcads generates the images, an Airtable swipe file guides selection, and the Meta Ads MCP handles upload by cloning a known-good ad's settings. Pairs with the swipe-file and skills playbooks: static angles from [static-ad-formats-swipe-file-ecom](./static-ad-formats-swipe-file-ecom.md), and the skill-stack in [five-claude-skills-replace-meta-agency](./five-claude-skills-replace-meta-agency.md).
