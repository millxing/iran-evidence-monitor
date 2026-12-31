# Iran Evidence Monitor

A static GitHub Pages research dashboard based on the supplied Robert Pape analysis and monitoring specification. Six separate hypotheses; ordinal evidence levels from −5 to +5; differences from a provisional 2026-11-12 baseline. Scores are analyst judgments, not probabilities.

## Run and verify

No build or installation required. Serve `site/` with any static host. Tests: `python3 -m unittest discover -s tests -v`. JavaScript syntax: `node --check site/app.js`.

## Sources and baseline

`site/data/monitor.json` contains claims, original source excerpts/rows, dates, dependence clusters, alternatives, assessments and audit history. The initial source set uses publications dated before the cutoff, retrieved on November 13. It is retrospective and incomplete, not a certified historical snapshot. Initial scores are clearly identified as provisional machine-assisted analyst judgments. No human approval is fabricated. Claim definitions are drafts, not true preregistrations for already-observed outcomes.

Scale: 0 inconclusive; magnitude 1 slight, 2 limited, 3 moderate, 4 strong, 5 very strong. Positive supports; negative challenges. Assign levels through documented review, never summing news counts or related observations. Magnitude 3 requires direct relevant evidence plus an independent corroborating cluster and serious examination of alternatives; 4 requires repeated corroboration and passing the operational test; 5 requires sustained results across the registered horizon, robust to source exclusion. These are judgment rules, not measured likelihood ratios. Deltas are ordinal steps, not percentage points.

## H2 oil flow benchmarks

H2 version 2 took effect on December 31, 2026. The December 24 assessment remains under version 1, saved in `claim_history`. The November 12 score baseline is unchanged.

- Keep the fixed reference at **21.25 million barrels per day**, the equal-weight mean of the last four complete quarters before the February 2026 campaign. E001 supplies Q1 2025 (20.9) and E015 supplies Q2–Q4 (21.1, 21.4, 21.6). The 10% cutoff is 19.125. Do not move the fixed reference when new quarters arrive.
- For the rolling reference, average the four EIA quarters immediately preceding the observation quarter. The series must be complete. Use the full history even when the chart is filtered. Exclude monthly comparisons from rolling averages. Q4 2026 uses 21.6, 15.0, 5.1 and 9.1, giving a mean of 12.7 and cutoff of 11.43.
- Use unrounded values to compare each threshold separately. Report the percent change from each mean and explain disagreement. The fixed measure captures cumulative loss, while the rolling measure captures disruption relative to recent conditions. Neither supersedes the other. Check for 30 consecutive days at least 10% below the reference, alongside corroborated interference. Monthly and quarterly averages alone cannot establish that result or its cause. No automatic score changes.
- Use total oil through Hormuz. Keep LNG, regional totals, bypasses, non-Iranian cargo subsets, ship counts and mismatched observation windows distinct. Name any differences in provider or method. The monthly example in `series.monthly_comparisons` is sourced from E016. Updating chart inputs remains subject to ledger approval.

## Ship transits

`scripts/transits.py` fetches daily Strait of Hormuz transit counts from IMF PortWatch (AIS-based estimates) into `site/data/transits.json`. The scheduled workflow runs it daily. On failure it keeps the last good data and records the error. The counts are display-only context for H2; they never change a level.

## Oil price and Iran's economy

`scripts/markets.py` fetches three display-only series into `site/data/markets.json`: the daily Brent spot price (U.S. EIA), the daily open-market US dollar rate in Iranian rials (tgju.org; unofficial market data, not the official rate), and annual consumer-price inflation for Iran (World Bank, `FP.CPI.TOTL.ZG`). The scheduled workflow runs it daily. Each series is fetched separately; on failure the last good rows are kept and the error is recorded. These series are context for H2, H3 and H6. They are not evidence records and never change a level. The Hormuz chart uses E001 for Q1 2025 and E015 for Q2 2025 through Q3 2026. The original E001 table remains in `series_history` for the baseline.

## Updating

1. Add source observations to `monitor.json` with full provenance, claim links, a `direction` (and an optional `directions` map by claim ID when the direction differs between claims), uncertainty, dependence cluster, correction/retraction links, and excerpts within permitted reuse. Never overwrite a corrected observation: append a replacement and link it with `correction_of`.
2. Approve a test using a JSON file containing `action: approve-test`, `claim`, `version`, `reviewer`, `approved: true`, and `rationale`. Run `python3 scripts/review.py path/to/review.json`.
3. Assess using `action: assess`, `claim`, integer `level`, `date` (YYYY-MM-DD), `evidence` (IDs), `uncertainty`, `rationale`, `reviewer`, and `approved: true`. Run the same command. It appends an assessment and audit entry; it does not overwrite the baseline.
4. Run tests, review the diff, commit and push. Repository write permissions are the trust boundary. The public site does not grant write access. Issues collect review suggestions but do not approve them.

Do not amend the historical baseline silently. A historical correction requires a separately versioned baseline release and a documented review, preserving old data in Git. Do not add information published after the cutoff to an earlier assessment.

## Automation

### Daily numerical data

GitHub Actions runs at 11:17 UTC and on manual dispatch. It refreshes PortWatch, Brent, the open-market rial rate and annual inflation. It tests the data before committing and publishing. A regular push runs the tests and publishes without collecting. The charts and Research coverage section use the last successful download when a feed fails.

Brent tries EIA first, then the same EIA series via [FRED DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU) using curl. Missing prices on non-trading days are skipped. The backup must include every previously recorded date. The data file records the provider, any backup reason and the last successful retrieval time. If both providers fail, the prior rows and attribution stay together.

### Weekly research coverage

The weekly AI review in T3 Code runs on Thursdays at 10 a.m. Eastern. It checks actual reports and notices, including IAEA news and Board reports, Iran’s replies, UKMTO/JMIC notices and EIA/IEA flow estimates. It posts findings and proposals in the project thread. The public executive assessment is labeled as AI judgment. Changes to the evidence ledger and claim scores still require separate approval.

Before publication, Codex drafts the briefing and a fresh Claude Opus 5.6 reviewer independently checks the draft against the sources. For each of the six claims both agents identify the strongest counterevidence, assess its weight and state what would raise and lower the level. Both recalculate H2 against both benchmarks. Record each agent’s conclusions, corrections and disagreements in the local review. Include a concise version in the thread. Recheck material corrections before release. If the reviewer is unavailable or material facts remain unverified or disputed, hold publication and report the problem. Analytical differences should be disclosed.

After each completed review, publish the two files below together. Keep the detailed dated report and proposals in the local `reviews/` folder.

**Research coverage** (`site/data/coverage.json`)

- Set `completed` to the actual Eastern date and `next_review` to the next scheduled Thursday. An overdue date must stay visible until a review finishes.
- For each major source, list the latest publication actually reviewed, its release date, a short title and a direct HTTPS link. Identify translations, mirrors or secondary reporting. Retain the last verified citation if a newer report is inaccessible and describe any material gap.
- List unresolved issues in `gaps`. Put only newly added ledger IDs for the review in `evidence_added`. Use an empty list when there are none. Never infer additions from the number of publications or links.

**Executive assessment** (`site/data/summaries.json`)

- Append one entry per completed review, even when scores stay the same. Set `date` to the coverage completion date. Keep the oldest entry first and preserve every published entry and its sources. Skip a duplicate date. An explicit owner-approved correction replaces that date’s text and links in place.
- Write 100–150 words across a one-sentence `lead` and a list of short `paragraphs`. Explain the overall judgment, what changed or held up, the strongest contrary evidence and what remains uncertain. Distinguish estimates and interpretations from facts. Never add up the six levels.
- Link the material findings in `sources`. Each item needs a descriptive `label` and either an existing `evidence` ID or a direct HTTPS `url` to a publication reviewed that week.

Run the tests and check that all earlier entries match the published archive. Publish only these two files and verify both live dates, the newest assessment and the history.

The 58 page-change notifications through December 24, 2026, are preserved in `archive/source-checks-2026-12-24.json`. Their original status fields describe the retired queue. No daily job adds notifications. Publisher documents, commercial raw AIS feeds and the original project PDF remain outside the site.

## Known limitations

The ledger is selective. The November 12 baseline used only E001–E005. Insurance, military outcomes and treaties are not connected; AIS, oil price and economic series are display-only. No daily time series, calibrated probabilities, event-study estimator, reference-class backtest or causal identification is claimed. The scenario panel checks source exclusion and observation age, not posterior sensitivity. No current nuclear status is inferred from historical access gaps. The owner signed off on the tests and revised levels for H1, H2, H3 and H5. H4 and H6 remain drafts. No level has expert review.
