# NEXORA V1.0.1 Engineering Report

**GO for private local evaluation with bounded live discovery. CONDITIONAL GO for configured Groq Free use: authenticated hosted inference is unverified. HETIC submission readiness is not certified.**

## Implemented

- Started from the exact founder-supplied V1.0 archive, SHA-256 `d0150cc76fdd27435d75f7a2925d456c64fc0a5a740c3ab2f0782fc18b8c704e`. CSS, logo, fonts, graphical assets, local V1.0 recording and existing navigation are unchanged. The update adds an option to the existing research-mode picker and diagnostics to the existing research panels.
- Groq, Gemini and OpenRouter opt-in inference adapters use validated JSON, known free models, explicit billing gates, bounded retries/timeouts, sanitized errors, and no paid fallback. A simple secure PowerShell flow is in README. Hosted account and key not supplied: the real health probe refused to make a remote call (exit 2); hosted success, billing behavior and actual invalid-key response are not asserted. Failures and fallbacks are verified using injected responses. Actual SmolLM2 CPU inference used a previously provisioned free local runtime in the OpenAI Cloud Computer; no additional local model download was required for this work.
- A bounded query-ranked set of public organizer sites is read at run time, with robots checks, HTTPS, path/domain constraints, redirect refusal and no historical substitution. This is not unrestricted search. It can search category pools for hackathons, startup competitions, technical grants, investor-linked accelerators, incubators, technology programs and partnerships, but not all opportunity types are concretely represented in every result.
- The app distinguishes verified open dates from deadline unknown, conflicts, closed and wrong-year cases. It independently reports country, student, company, cost and team evidence as known, unmet or unknown. It does not infer a funded amount or free application from an open call. Criteria scored “verified” are excerpted to a cited organizer page; this is not independent certification of every organizer claim.

## Actual on-cloud acceptance, 18 December 2026

All three runs launched the app’s normal HTTP entry point and used genuine SmolLM2-135M-Instruct classification and real organizer HTTP retrieval through the OpenAI environment's trusted network proxy. This evidence is not a fixture run or hosted API proof. The default direct resolver was also attempted and could not reach first-party pages in this environment; the proxy mode explicitly obeyed environment, organizer access, and URL scope controls.

| Objective | Local HTTP elapsed | Official pages fetched | Source-backed claims extracted | Result |
|---|---:|---:|---:|---|
| Exact Moroccan student founder / 2027 / €0 acceptance request | 12.300 s | 11 | 8 | 1 confirmed open (Y Combinator Spring 2027), 7 uncertain |
| Open-source internet/privacy grants | 6.646 s | 1 | 1 | NLnet grant page with an explicit date; open/eligibility not certified |
| Online beginner hackathons | 11.805 s | 3 | 0 | Two distinct MLH pages with no verified application deadline |

The YC organizer page identified the Spring 2027 batch and states its on-time deadline as February 15 20:00 Pacific; equivalent to 16 February 04:00 UTC. Its suitability for the supplied profile, cost, funding and team/company gates remained unconfirmed in that live run. The test deliberately recorded a local-only checklist without an application. An unavailable Microsoft organizer/robots check was skipped, not circumvented. Real 2027 runs did not contain an expired candidate; date exclusion against known expired and wrong-year inputs was exercised in the controlled integration test. Source availability changes over time. No comparison with measured human work or claim of time saved. Direct incremental spend: 0 MAD.

## Regression and competition gate

- 45 automated tests passed, including original 17 regressions, provider validation/auth/rate-limit/timeout/free fallback, organizer scope/network/no fallback, extraction and timezones, and end-to-end evidence/eligibility/approval fixtures.
- 30 baseline-flow browser checks passed, plus six baseline/update byte-identical desktop/mobile screenshot pairs covering landing, Command Center and decision detail. Updated research mode and telemetry were additionally smoke-tested in Chromium using controlled responses. The attached V1.0 reference screenshots are visual evidence only, not V1.0.1 live inference evidence.
- [HETIC Rules](https://ai-agents-founders-hetic-26.devpost.com/rules) and [Overview](https://ai-agents-founders-hetic-26.devpost.com/) still disagree about cutoff time. Written 17:00 Morocco/Paris (16:00 UTC) elapsed; 23:00 banner is not proof of an open submission window. No competition entry, account creation, paid service, publication, or use of the founder’s Windows computer. The historical submission drafts need actual eligible team confirmation and a team-approved hosted video before use.

## Reproduce

Follow README. Actual OpenAI runs are frozen in `evidence/v101/live-acceptance.json`; missing credential health, unit tests and visual hashes are beside them. Browser run data covers real local routes, not production performance. Windows commands supplied; native Windows execution was not performed during this cloud-only change.
