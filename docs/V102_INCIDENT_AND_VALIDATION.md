# V1.0.2 incident and validation

## Incident diagnosis

Input ZIP SHA-256 `7ec861d8725326cf76f573dc16388f4ddb73e7aea5e31fbcf1c3ca2092dca7d5`; all 99 supplied manifest entries were validated. The founder reported a working authenticated Groq `openai/gpt-oss-20b` check and a failing Live research session on Windows. Those are separate transports.

- V1.0.1 searched only its reviewed organizer indexes. The exact Morocco prompt chose non-Moroccan MLH, Imagine Cup and MIT Solve sources; none was a Moroccan organizer or local directory. There was no general query-driven search API at this step. This source-selection defect is visible in code and reproduced.
- V1.0.1 failed closed if every robots or source read failed. Its logs mapped network, DNS, certificate, policy and several HTTP failures to the same opaque text. The uploaded ZIP includes prior cloud results, not a Windows session export/log. It cannot establish the exact Windows DNS, TLS, proxy, or site policy failure. This release does not claim to have diagnosed or tested the founder's machine.
- Running the original on the exact prompt through the cloud sandbox's direct transport reproduced zero official pages and the same error. V1.0.2's equivalent redacted direct test identified **DNS_FAILED** in that cloud environment. This cause applies to that reproduction, not automatically to Windows. The approved managed proxy path retrieved live evidence.

## Fix

Two independent paths run per Live session. Documented unauthenticated GitHub repository, Algolia HN and (where relevant) Grants.gov APIs use dictionary-selected topic/country terms, not the raw prompt. The Grants.gov query's documented POST is read-only. Optional Tavily Basic needs an explicitly confirmed fixed free plan and server-side key. Otherwise no Tavily request is made. Groq Compound is not used: its model IDs were decommissioned in September 2026. Search results remain leads only. A review-approved organizer directory can yield current event links even when broad search returns nothing relevant. New hosts, email/forms, unsafe paths and off-domain redirects are not fetched. Organizer robots failures and rules remain fail-closed; fresh evidence is never silently replaced by an old catalog entry.

The source reader distinguishes DNS/TLS/HTTP/robots and tries other publicly resolved addresses on connection failure without disabling certificate verification. Fixed host/path scope, HTTPS, DNS/IP pinning by default, bounded requests and operator-only trusted proxy behavior are preserved. The trusted proxy mode still applies host/path, TLS, robots and redirect rules. The app detects a source-bound application **window** separately from demo dates and combines two same-edition official pages only under a reviewed rule. Conflicting dates remain explicit. Claims and dates are not produced by a generative model.

Groq objective integration and the entire frontend are byte-identical to V1.0.1. With explicit free Groq and evidence assist configured, the new adapter can select from a bounded set of IDs for scrubbed public-source excerpts. It cannot create a factual field, tool call, source URL or action. The original evidence set is kept, including conflicting evidence. No Windows credentials were read, no API key was requested in chat, and no hosted Groq evidence selection or Tavily request was executed in the cloud. The Groq evidence-selection adapter was verified with controlled output, prompt-injection/invalid-ID and timeout cases, not live remote inference.

## Actual test evidence, December 18, 2026

| Local HTTP application run | Evidence |
|---|---|
| Exact Morocco AI hackathon acceptance prompt | Completed in 9.157 s. Six official pages retrieved; two keyless search providers answered with 13 unverified leads, none admitted as new official sources. The verified event was discovered from the organizer's own index, not a generic lead or a fixed historical entry. |
| [AICD Morocco](https://aicommunitydays.ai/hackathon/morocco) | Organizer call open at test time. Local round gives the application window; [global timeline](https://aicommunitydays.ai/hackathon) supplies **5 January 2027, 23:59 Paris** (22:59 UTC) and states no fee. The engine cites both pages. This is not a tested registration form or final user eligibility. |
| [AISEC Dakhla](https://aisec.uca.ma/hackathon/index.html), [Alliance Access El Jadida](https://alliance-access.com/ai-fintech-hackathon) | Relevant organizer pages retrieved. No reliable application closing deadline established by this run; both remain unverified for the strict open-and-deadline requirement. |
| Alternate open-source grants objective | Completed in 5.697 s; three keyless APIs responded and one official organizer page was retrieved. Different result set; no claim of universal coverage. |

Both calls ran the actual application via HTTP on OpenAI Cloud, using the existing local SmolLM2 runtime for intent, genuine restricted outbound reads, and a private local test workspace. A local QA save did not apply. Separate from the runtime acceptance, the official [ADD registration page](https://data.gov.ma/fr/candidate) provided a closed-control example: do not infer openness from a December 21–22 event date when applications closed November 20. Controlled tests verified closing-date, contradictory and future-window paths.

Regression: 66 unit and integration checks, 3 benchmark-scorer checks, and 30 original browser checks on cloud chromium. The binary/archive, provider and frontend integrity evidence is under `evidence/v102/`. Browser capture harness now waits for the existing asynchronous file preview before asserting contents; no UI code changed.

## Decision and limitations

**GO for bounded live research on supported networks. CONDITIONAL for your Windows network and live Groq evidence assist until you run the supplied diagnostics.** Zero incremental paid spend. Search indexes are noisy and not exhaustive, many organizers use JS/authentication or block automation, and only reviewed organizer namespaces can become evidence. The unverified list is not evidence there are no more open events. No account was created, no project published and no form submitted. The HETIC written deadline had passed; the later public banner is not confirmation of extension or submission eligibility. The archived V1.0 demo is not a V1.0.2 hosted or narrated competition video.

Primary developer references: [GitHub Search API](https://docs.github.com/en/rest/search/search), [Algolia Hacker News Search API](https://hn.algolia.com/api), [Grants.gov API guide](https://www.grants.gov/api/api-guide), [Tavily API plans](https://docs.tavily.com/documentation/api-credits), [Groq deprecations](https://console.groq.com/docs/deprecations), and [HETIC official rules](https://ai-agents-founders-hetic-26.devpost.com/rules).

## Network volatility and final hardening

A fresh extraction recheck before adding the bounded retry finished without a verified open result: its managed proxy timed out on the AICD and AISEC robots files. The engine correctly did not crawl them. That real run is kept as `intermittent-pre-retry.json`, not hidden. V1.0.2 now retries transient source transport once within the same global research limit; it never retries consent/robots denial, refuses redirects, and still returns incomplete evidence when a site cannot be safely verified. Later retries are not proof of stable network access; run the Windows diagnostic if your results differ.

The retry-enabled real run reverified AICD Morocco, the January 5 exact deadline, and two other candidates with unverified deadlines. See `retry-enabled-live.json`.
