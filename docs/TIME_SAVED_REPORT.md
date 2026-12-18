# Opportunity research benchmark

The engineering benchmark measures the real local API from an isolated profile to review-ready output. It uses four historical official-source records, not live web discovery or human task timing. The dated answer key independently checks evidence from CERN openlab, Y Combinator and GitHub Education; precise times are evaluated as instants, not date-prefix matches. Eligibility scoring covers two decisive CERN cases plus GitHub abstention because proof/account and minimum age are unknown. YC programme suitability is not established by the synthetic profile and is not scored. A missing calendar deadline is an acceptable unknown for GitHub in this dataset, not proof the offering is open indefinitely.

## Reproduce

On macOS/Linux, `sh benchmarks/run-suite.sh` performs the deterministic cases in a temporary workspace and shuts down its own server. If you have prepared the optional local model and exported `NEXORA_MODEL_RUNTIME`, the runner includes three model-enabled trials and rejects mislabelled fallback. The command overwrites shipped benchmark JSON outputs; use a clean copy if preserving the original run. For an already running disposable app:

1. Start the application as in the README with a fresh standalone workspace and no optional model selected for the baseline. The script sets the profile for that workspace and creates sessions.
2. Run `python3 benchmarks/measure.py --base http://127.0.0.1:8765 --repeat 5` from the project root. It overwrites `benchmarks/results.json` by default; supply `--out another-path.json` to preserve the shipped run.
3. Verify the scorer with `python3 benchmarks/check_measure.py`. Review the dated ground truth in `benchmarks/corpus.json`.

## How to read the results

* Wall-clock latency includes POST, local transport and status polling until a terminal review state. It does not include server startup, browsing, reading evidence, deciding or applying.
* “Official links” counts unique independently checked source URLs returned in the offline answer, not live requests. Claim checks match linked source, expected claim category and distinctive content anchors from a manual source review; the check is not general semantic proof and does not judge every line of the report.
* Unsupported asserted claims, unscored claims and explicitly qualified unknown/conflicting claims are counted separately. Returned duplicates are counted by stable opportunity ID; a corpus without duplicated input cannot establish deduplication performance.
* Costs reported as incremental direct spend do not include cloud allowance, hardware, electricity, labour or opportunity cost. The historical route does not require a paid API.

## Manual comparison and time saved

No matched human trial was performed. Manual task time, assisted human task time, human review time and time saved remain **unmeasured**. The counterbalanced protocol and blank collection sheet are `benchmarks/MANUAL_PROTOCOL.md` and `benchmarks/manual-trials.csv`. Do not present the engineering timings as a percentage saving. No conclusions about population accuracy, real-world claim error rates, or productivity lift follow from four curated cases.

## Measured engineering run

The actual OpenAI Cloud Computer run on 17 December 2026 used Python 3.12.16, a fresh SQLite workspace for each inference mode, localhost HTTP, and no live source reads. All 11 sessions reached a review-ready result. Values are per trial and were consistent across trials.

| Mode and test case | Runs | Median wall time (range) | Relevant records | Official links | Matched claims | Deadline checks | Eligibility checks |
|---|---:|---:|---:|---:|---:|---:|---:|
| Deterministic, broad | 5 | 1.019 s (1.010–1.021 s) | 4/4 | 8 | 12/12 | 4/4 | 3/3 |
| Deterministic, CERN only | 3 | 1.014 s (1.012–1.022 s) | 2/2 | 3 | 5/5 | 2/2 | 2/2 |
| SmolLM2-135M locally + deterministic verification, broad | 3 | 2.261 s (2.186–2.652 s) | 4/4 | 8 | 12/12 | 4/4 | 3/3 |

Each run returned zero duplicate IDs, zero unsupported assertions in the scored claim set, and no unexpected rows. The initial broad trial failed one precision check: the primary YC calendar listed only February 15, while the official [Apply page](https://www.ycombinator.com/apply/) additionally specified 8 p.m. Pacific Time. The catalog was corrected to retain the exact offset and both source records, then rerun.

The app deliberately paces five stage transitions by 200 ms each, included in the measured latency. The model ran locally from an existing cache, with no hosted inference or paid calls. Its only role was bounded intent classification; the same historical claim and eligibility logic ran in both modes. The benchmark does not establish that enabling the model improves accuracy.

Direct incremental benchmark spend: **0 MAD** for both assisted modes, on the existing cloud environment. Human labour or separate cloud energy/allowance cost was not measured. The three machine-readable recordings in `benchmarks/results*.json` include actual outputs, checks, and per-run times.

The narrower CERN-only negative-control corpus may also be run with
`python3 benchmarks/measure.py --corpus benchmarks/corpus-cern.json --out benchmarks/results-cern.json`.
It checks that explicit CERN intent does not return the other two tagged opportunities.

## V1.0.1 addition

See the actual local HTTP smoke under `evidence/v101/live-acceptance.json` and `V101_ENGINEERING_REPORT.md` for three different live objectives. Comparisons above are the V1.0 historical-only baseline and are not claims of V1.0.1 improvement or run-time savings. No matched timed human trial or full-population accuracy assessment was performed.
