# AI usage disclosure

## Product runtime

- **Deterministic mode:** Python orchestration, rule-based objective parsing, SQLite, curated/linked evidence, explainable ranking and human decision records. Zero inference calls; it is not represented as a learned-model run.
- **Optional local mode:** Hugging Face `HuggingFaceTB/SmolLM2-135M-Instruct`, Apache-2.0 open weights, pinned ONNX revision, Transformers.js 3.8.1 with local CPU inference and remote model access disabled. One forward pass per eligible research request, capped at 512 input tokens, with no sampled textual output. The adapter emits one of six allowlisted categories as JSON and logs if it falls back to deterministic operation. No provider plan, account, API call or paid credits are used. Source excerpts, profile and application credentials are not passed to the model.
- Scope: objective classification as an advisory hint. We independently ran actual inference and included three labeled model-assisted API benchmark trials. Small-model classification can fail even on ordinary queries. The benchmark is not a model-quality certification or a demonstration of a superior accuracy rate.

## Build assistance

OpenAI ChatGPT/Codex Dot and delegated AI work streams assisted with implementation, testing, visual asset authoring, benchmarking and documentation within the OpenAI Cloud Computer. Product design direction, supplied reference, constraints and acceptance requirements came from the founder. No AI worker is a human competitor. External assets and sources are credited separately. We do not have exact build-token/call counts or a verified list of human teammate contributions; the team must complete its declaration from actual records before any entry. Incremental paid runtime and development service spend for this task: 0 MAD (no accounts, subscriptions, purchases or paid inference added).

## V1.0.1 update (18 December 2026)

Groq Free, Gemini unbilled and explicit OpenRouter free-variant adapters are now optional. Model role: tag the founder-authored objective once per attempt, with bounded input and validated JSON; retries/fallback may add at most two retries per configured provider within a global deadline. Hosted calls use no tools, no retrieved text or private profile. Provider identity, returned model, observed token counts and cost basis are tracked separately. No hosted account or key was available to this build; no hosted inference was verified or billed. Cloud acceptance used the genuine previously installed open-weights SmolLM2 model (no new local download required for the hosted path). A fixture is never live inference. Build AI assistance and actual human contributions remain as disclosed above.

## V1.0.2 update

Preserved the V1.0.1 free-model objective adapter byte-for-byte. Optional Groq Free evidence assist is a second bounded, advisory call on the founder objective and a short, scrubbed list of already retrieved public excerpts. It can only return existing IDs and does not generate or verify facts. Cloud acceptance used local SmolLM2 classification and deterministic factual checks; no verified hosted evidence call occurred. Search API candidates and factual organizer evidence are distinct. No additional account, charge or submission occurred.

## V1.0.3 addendum

The optional Groq evidence helper returns only candidate span/field pairs validated against already published evidence. For date slots, it must match the independently parsed date from that span, and conflicts cannot be hidden. The model cannot produce new quotes, deadlines, facts or URLs. Hosted objective-inference code is unchanged. In the cloud the new helper was tested with controlled responses; no actual provider credential was available. Genuine live retrieval and separate local SmolLM2 intent are recorded apart from that test.
