# NEXORA 1.0.3 | Incident and validation

## Diagnosis

The uploaded base ZIP matched V1.0.2 (`d4c3cd7ab3ee658982d06a5a49b9de52ec2a5cc694cf09fd2da56531b0faa736`); all 120 manifest entries matched. The founder reported successful Windows Groq gpt-oss-20b inference (573 ms, 347 tokens) but 15.06 s overall, one source, zero candidates and zero verified records. This is an intent success, not an opportunity verification. No raw Windows network logs or authenticated key were supplied. The verified source defects were narrow lead relevance/selection and a terminal status that did not separate completion from verification. The exact Windows DNS/TLS/robot response is not independently established.

OpenAI cloud reproduced the restricted direct path with typed DNS/robots diagnostics; that does not diagnose Windows. The managed network proxy deliberately configured in the cloud worked and continued to obey publisher policy. On Windows, use the existing no-proxy default unless you already have a trusted, configured HTTPS proxy. The diagnostic CLI is read-only.

## Changes

- Documented [Tavily keyless basic search](https://docs.tavily.com/documentation/tavily-cli) and [Technopark’s official agenda](https://www.technopark.ma/agenda/) create independent query-driven leads. Third-party snippets are never evidence or model instructions; no extract/crawl/AI answer mode, API key or payment path is used. Region and topic ranking are applied, but trusted target scope and actual original text determine admission. Unreviewed or disallowed links are never followed. The historical catalog is not substituted for failed live research. For strict Morocco AI hackathons the final filter excludes unrelated event previews.
- Alternative organizer pages and explicit direct HTTPS URL analysis share one policy: publisher robots, no redirects or authenticated form steps, exact approved domain/path, public-IP pinning by default, normal TLS, byte/time caps, and no untrusted proxy. An operator can review additional exact URLs locally. A tiny 5-minute in-memory cache reuses only valid publisher policy; expired, HTML error pages or unavailable rules are not treated as permission.
- Result states distinguish verified open, no verified opportunity, no matching opportunity, source analyzed without a verified open call, and unavailable. This separate outcome is shown in existing badge and detail panels; a run can finish and still verify nothing. Website access is not proof that real registration is operational or that a founder qualifies.
- The existing Groq objective adapter (`backend/providers.py`) is byte-identical. Optional Groq evidence assistance uses scrubbed public spans, strict candidate IDs and allowed fields, deterministic cross-check of dates, conflict preservation and no new claims, links, tools or submissions. Controlled tests cover invalid IDs, date/field drift and untrusted inputs. It was not called with a real key during this release. Actual on-cloud app tests used the existing free local SmolLM2 intent runtime and deterministic verification.

## Actual live results on December 18, 2026

| Test | Relevant outcome |
|---|---|
| Exact required Morocco prompt, default new live discovery | 12.134 s; both discovery providers answered, 10 leads, 8 organizer pages retrieved, one search lead corroborated from original organizers, 3 source-backed records, and **1 verified open call**. |
| Exact supplied AICD Morocco URL, live Source URL mode | 6.660 s; 2 organizer pages, the same exact closing instant independently extracted, and no search API needed. |
| Other Morocco candidates | Alliance Access El Jadida and AISEC Dakhla organizer pages were found; an application closing date was not verified, so both remained uncertain. |
| Alternate nonprofit/open-source grant query | The live pipeline finished, but verified zero open opportunities, correctly labeled separately from execution. |
| Cloud direct without its configured proxy | Robots/DNS failed closed. No alternate transport was automatically used. |

[AICD Morocco](https://aicommunitydays.ai/hackathon/morocco) gives the team application period. The [same organizer’s global timeline](https://aicommunitydays.ai/hackathon) gives **5 January 2027 at 23:59 Paris (22:59 UTC)**. This is the application deadline, not the demo date. No entry or real membership was created. The shipped test output includes bounded source excerpts, source URLs, timestamps, outcome/transport metadata and exact acceptance query. The preliminary search iterations are dated and distinguish extra unverified results from final results.

## Regression and limitations

82 automated integration/logic tests, 3 benchmark scorer tests, and 30 existing browser checks passed. Six baseline/update PNG pairs for landing, command, and decision views at mobile/desktop were identical; CSS, assets, HTML shell and Groq adapter hashes match. The only frontend behavior changes are the source input and truthful outcome text in the existing design.

Private local release can be evaluated with this ZIP at 0 MAD additional direct cost. Publisher/search availability varies and sites can block automated reads. No physical Windows computer was accessed or tested. The V1.0.3 optional hosted evidence step remains to be tried with your existing authorized Groq Free key. HETIC official [rules §2](https://ai-agents-founders-hetic-26.devpost.com/rules) still show the earlier written cutoff (18 December, 17:00 Paris), in conflict with the later banner. This is not confirmation of an extension, submission, public demo, or competition acceptance.
