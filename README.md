# NEXORA V1.0.3
### Less research. Better decisions.

This updates discovery, source verification and research outcome reporting. It preserves the approved CSS, visual assets, navigation and your working Groq objective-inference adapter. It cannot apply, publish, send messages or spend money.

## Windows: start without installing a local model

Extract the ZIP. Open PowerShell in its folder containing this README. Python 3.11+ is needed; no mandatory packages or administrator access.

```powershell
py -3 --version
py -3 -m backend
```

Open the loopback URL printed by the terminal, normally **http://127.0.0.1:8765**. In **Discover**, choose **Live research (official sources)**. Start with the acceptance objective below. **Evidence** and **Output** show research mode, source and claim counts, model, timing, cost when available, uncertainty, and sections for open versus unverified. A recorded approval only creates a local checklist.

Historical evidence and the original exact-source URL mode remain available. To isolate new records use `$env:NEXORA_DB = Join-Path $PWD "nexora-review.sqlite3"` before launch. Existing workspace data defaults to `~/.nexora/nexora.sqlite3`. Stop with Ctrl+C. On macOS/Linux use `python3 -m backend`. On Windows, optional IANA timezone data used for named-zone normalization can be installed using `py -3 -m pip install tzdata`; without it ambiguous named times stay unresolved.

## Windows: use your existing Groq Free setup

If the V1.0.1 Groq health check already worked in your open PowerShell, keep the same terminal and key. Stop the old server using Ctrl+C, go to the extracted **V1.0.2 NEXORA folder**, then run:

```powershell
$env:NEXORA_LLM_PROVIDERS = "groq,deterministic"
$env:NEXORA_GROQ_MODEL = "openai/gpt-oss-20b"
$env:NEXORA_FREE_ONLY_CONFIRMED = "1"   # Use only on a confirmed free-only account.
$env:NEXORA_EVIDENCE_ASSIST = "1"
py -3 -m backend.providers --health
py -3 -m backend
```

Wait for the working URL, pick **Live research**, and paste the following acceptance query:

> Find currently open AI hackathons in Morocco. Retrieve official sources and verify application deadlines.

Groq evidence assistance sends only bounded, scrubbed public-source excerpts and the objective to the already-selected free provider. It selects only verified excerpt/field pairs; it cannot add citations, edit an official date, mark you eligible, or apply. Set `$env:NEXORA_EVIDENCE_ASSIST = "0"` if you do not want public excerpts sent to Groq. A provider failure does not prevent verified deterministic evidence extraction.

If live discovery still fails, stop the local server and run:

```powershell
py -3 -m backend.diagnose_v103 --no-search
```

The output distinguishes DNS, TLS, network timeout, HTTP response, and robots states; it does not print keys, private inputs or underlying transport exception text. Send only this redacted diagnostic JSON if you need follow-up. If your Windows network intentionally requires a trusted administrator-configured HTTPS proxy, set `$env:NEXORA_USE_SYSTEM_HTTPS_PROXY = "1"` **only for that configured proxy** and rerun the check. Do not use a random proxy or disable TLS verification. Some organizers refuse automated access; these stay unresolved. Optional Windows named timezone support: `py -3 -m pip install tzdata`. No model install is needed.

## Windows: set Groq Free credentials in a new terminal

1. In [Groq Console](https://console.groq.com/), check that your organization is on the Free plan with no paid billing, then generate a key at [API Keys](https://console.groq.com/keys). Never paste it into chat, a repository, or a screenshot.
2. Run below in PowerShell. The prompt hides the key and passes it to the local Python server process through the environment only:

```powershell
$env:NEXORA_LLM_PROVIDERS = "groq,deterministic"
$env:NEXORA_GROQ_MODEL = "openai/gpt-oss-20b"
$env:NEXORA_FREE_ONLY_CONFIRMED = "1"
$env:NEXORA_EVIDENCE_ASSIST = "1"
$secret = Read-Host "Groq Free API key" -AsSecureString
$env:GROQ_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
try {
    py -3 -m backend.providers --health
    if ($LASTEXITCODE -ne 0) { throw "Groq inference was not verified. Check the safe status above." }
    py -3 -m backend
} finally {
    Remove-Item Env:GROQ_API_KEY -ErrorAction SilentlyContinue
    Remove-Variable secret -ErrorAction SilentlyContinue
}
```

Health sends a generic objective and succeeds only when an authenticated hosted model returns a validated response. The running app sends **only the research objective** to the selected hosted model; do not include private data in it. No profile, source content or key is returned to the browser. The remote account free-plan status cannot be inferred from an API key; confirming Free status in your provider console is required before setting the flag.

**Optional fallback:** set `NEXORA_LLM_PROVIDERS=groq,openrouter,deterministic` and load an `OPENROUTER_API_KEY` using the same concealed-input pattern. The OpenRouter adapter accepts only explicit `:free` variants and sets price ceilings of zero. Default fallback model is `google/gemma-4-26b-a4b-it:free`. Gemini is another opt-in adapter (`gemini-3.5-flash-lite` with `GEMINI_API_KEY` on an unbilled project and the same confirmation flag). See [provider verification](docs/FREE_PROVIDER_AND_HETIC.md). Cloudflare Workers AI and Hugging Face were assessed, not integrated.

**No model download is needed.** The packaged optional V1.0 local adapter can reuse already-provisioned SmolLM2 weights; without a hosted key or such a runtime, deterministic fallback is explicit. Do not enable the remote providers just to use research retrieval. The old Ollama background timeout is no longer on the configured path.

## Earlier V1.0.1 independent research example

> Find open AI hackathons, startup competitions, grants, and accelerator programs available to Moroccan student founders in 2027, with a maximum application budget of €0. Verify official sources, deadlines, eligibility requirements, funding conditions, and provide actionable recommendations.

- Use **Live research**. Check **Evidence** and **Output**; unknown requirements are not certified. Read the publisher's source directly before acting.
- Without a proxy, default transport uses validated, publicly resolved HTTPS, pinned connections, an exact host/path list, organizer robots policy, no redirects, and bounded reads. A managed environment that requires a trusted HTTPS proxy can deliberately opt in using `NEXORA_USE_SYSTEM_HTTPS_PROXY=1` with its existing admin-managed configuration. This delegates DNS to that proxy and still applies organizer scope, TLS, robots and no-redirect policy. Do not configure an untrusted proxy. Source/network failures do not silently replay historical data.
- Unit tests: `py -3 -m unittest discover -s tests -p '*_test.py' -v`. Genuine research smoke with your current configuration: `py -3 tests/acceptance_v101.py`. It starts an isolated local app, queries three objectives and records only a local QA decision. The live network can change between runs.
- `evidence/v101/` contains current test and live run evidence; `screenshots/`, `visual/` and the silent demo are preserved V1.0 design evidence. This is not a published hosted demo.

## V1.0.3 discovery, exact URL and evidence

- Live mode uses documented **Tavily keyless basic search** and, for Morocco, **Technopark’s first-party agenda**. No API key, account, credit card, or paid fallback is involved. Search receives sanitized topic/location words, not your raw objective or profile. Search results are candidates only. NEXORA calls them verified only after independent retrieval and source checks. The keyless service has its own fair-use limits; the app does not bypass them.
- **Source URL** now accepts a typed exact reviewed HTTPS organizer link, not just the old dropdown choices. For example, paste `https://aicommunitydays.ai/hackathon/morocco`. The app checks that origin’s robots policy and cannot open protected forms, follow redirects, route around site restrictions or fetch arbitrary private URLs. Links with query strings, custom ports or credentials are not accepted. A local operator can review and list up to 12 exact extra organizer URLs in `NEXORA_REVIEWED_SOURCE_URLS` (comma-separated); each is still subject to the same robots, TLS and public-network policies.
- A completed pipeline with no verified open calls displays **No verified open opportunities**, not “verified.” A network refusal or timeout does not mean no events exist. Diagnostics report why coverage was incomplete. Confirm each publisher’s current information yourself before applying.
- Set `NEXORA_SEARCH=0` to skip the search APIs without affecting publisher-directory checks or Source URL mode.
- Run `py -3 -m backend.diagnose_v103 --url https://aicommunitydays.ai/hackathon/morocco` for a safe exact-link check. If the default direct transport fails but your network already requires a deliberately trusted system proxy, see the proxy instructions above. Do not disable TLS, use an untrusted proxy, or work around publisher restrictions.
- Run `py -3 tests/acceptance_v103.py --direct --out acceptance-local.json` to retest. Report files live in `evidence/v103/`. The measured production request to Groq was reported by the founder on Windows for the earlier runtime; the additional V1.0.3 evidence helper was tested with controlled Groq responses, not a hosted key.
- See `docs/V103_INCIDENT_AND_VALIDATION.md` for actual acceptance results and limitations. Historical reports and the bundled demo are preserved and dated. No automatic loading of `.env`.
