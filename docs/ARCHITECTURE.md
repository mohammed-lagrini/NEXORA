# How NEXORA works

```mermaid
flowchart LR
 UI[Founder: objective and local profile] --> O[Orchestrator: validated job and bounded optional intent hint]
 O --> D[Discovery: curated catalog or approved official URL]
 D --> V[Verification: citation bindings, provenance, freshness and conflicts]
 V --> A[Analysis: disclosed criteria and transparent fit]
 A --> S[Strategy: recommendation and next steps]
 S --> H[Human review: approve, reject, save, challenge or override]
 H --> DB[(Local SQLite records)]
 V --> DB
 O --> DB
```

Five stages share the same Python process and execute in a bounded worker; they are not separate models. The browser is native ES modules, CSS and SVG served from the same IPv4 loopback process. There is no remote control plane. SQLite records carry data such as FounderProfile, ResearchRequest/Session, AgentExecution events, Opportunity, Source, Evidence/Claim, EligibilityCriterion, application risks, FitScore, Recommendation, HumanDecision and ActionPlan. State and history are local to the OS account; this is not a multi-tenant system. Browser polling reveals real job progress. Cancellation is cooperative, including wait for any bounded network/model operation.

The optional local model takes at most 500 characters of the user-supplied goal and computes one set of label logits; runtime returns validated JSON and cannot access retrieved documents or invoke business actions. Objective tags and profile are advisory to ranking. Fit is a heuristic, not an acceptance probability: relevance up to 35, eligibility readiness up to 30, evidence coverage up to 25, budget/logistics up to 10; unknown fields never silently become satisfied criteria. A source URL read alone does not automatically verify factual claims. There is no free-form scan of the web.

Cached data and retrieved material are distinct from a curated historical snapshot. All critical extracted claim text is source-bound or identified as unconfirmed. Local approvals and saved plans cannot send communication, pay, or submit.

## V1.0.1 path

The Orchestrator calls an explicitly configured fixed-endpoint provider or existing open-weights runtime. Valid tags enrich relevance ranking; deterministic parsing and evidence rules never accept model-generated claims. Discovery reads query-ranked official organizer landing pages, optionally follows sanctioned same-origin paths and deduplicates known canonical URL variants. It does not send queries or profiles to source sites. Verification extracts short official text and anchors it to exact URLs/retrieval time. A separate analyzer treats expired, year mismatch, date conflict and unknown availability differently. The decision step remains human-owned. The original offline/read-only modes are retained and distinctly labeled. See the updated report for coverage limits.
