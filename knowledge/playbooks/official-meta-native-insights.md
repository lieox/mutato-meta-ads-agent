# Official Meta MCP - Native Insights Playbook

> When to reach for the **`meta-official`** MCP (Meta's official server, `mcp.facebook.com/ads`, OAuth) instead of / on top of a self-hosted `meta-ads` server. These tools expose Meta's own internal signals that the Marketing API and the self-hosted MCP do not.

## The constraint (read first)
`meta-official` is a remote OAuth connector. It works **only in interactive sessions**. It is NOT connected in scheduled/headless runs, so a scheduled morning check stays on the Graph API tools (or the self-hosted `meta-ads`). Everything below is a **manual deep-dive layer** on top of the routine, not a replacement.

Rule of thumb: **official for every write, self-hosted for reading only** (reads, insights, the daily routine). Official is also where the judging lives (benchmarks, anomalies, scaling calls). ⛔ An edit to a live ad set through an app that is in development mode can make Meta re-process every ad under it, and pause ads whose creative came from that app (`1885183`). The official MCP may pause an ACTIVE entity on edit: go by `status_forced_to_paused` in the response, and re-activate with `ads_activate_entity` only with approval. In a headless run with no official MCP, no writes at all.

## The 5 unique capabilities
| Tool | What it gives you that you didn't have |
|------|----------------------------------------|
| `ads_insights_anomaly_signal` | Meta's own anomaly detection on the account |
| `ads_insights_industry_benchmark` | CPL/CPM/CTR vs the industry median |
| `ads_insights_auction_ranking_benchmarks` | where you lose the auction: quality / engagement / conversion ranking |
| `ads_get_opportunity_score` | account-level headroom score from Meta |
| `ads_get_dataset_quality` / `ads_get_errors` | pixel/EMQ + dedup, native |

## The 5 workflows

### 1. Benchmark layer on a flagged account
After the morning check flags an account ("CPL up"), pull `ads_insights_industry_benchmark` + `ads_get_opportunity_score`. Turn "CPL went up" into "CPL up, below industry median, Meta sees X headroom." Prioritize by that, not by the raw delta.

### 2. Auction-loss triage, then the right fix
Pull `ads_insights_auction_ranking_benchmarks`. It tells you WHERE you lose: creative quality, engagement, or conversion.
- Quality / engagement low: a creative problem. Fresh angles (`meta-creative-engine`).
- Conversion ranking low: a landing page / offer problem. Fix the page or the offer.

Don't guess the fix; let the ranking pick it.

### 3. Pixel-quality gate before scaling
Before raising budget, run `ads_get_dataset_quality` + `ads_get_errors`. If EMQ / dataset quality is low, **fix the Conversions API first**, don't pour spend into broken measurement.

### 4. Business result x opportunity = real scaling list
Start from the ads that bring real business results (`business_outcomes.py`, your CRM, your sales system). Cross them with `ads_get_opportunity_score` + `ads_insights_performance_trend`: not "what earned" but "which of my earners Meta says still has room to grow." That intersection is the scale list.

### 5. Benchmark-backed client reports
Use `ads_insights_industry_benchmark` to show a client "you're at CPL X, the industry median is Y." The self-hosted MCP cannot produce that.

## Bonus: creation
A self-hosted app with development access can edit but cannot create new creatives or posts. `meta-official` uses Meta Business OAuth, so it **can** create campaigns / ad sets / creatives, and what it creates may land **PAUSED** or as a draft, and publishing a draft can go live at once. Read back the status before publishing. Still interactive-only, still confirm before every write.
