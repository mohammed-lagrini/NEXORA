"""Score a fixed historical corpus against NEXORA over the loopback HTTP API."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import re
import time
import urllib.parse
import urllib.request

BASE = Path(__file__).resolve().parent

def api(base, path, payload=None):
    hdr = {"Accept": "application/json"}
    if payload is not None:
        hdr.update({"Content-Type": "application/json", "Origin": base})
    req = urllib.request.Request(base+path, headers=hdr,
        data=json.dumps(payload).encode() if payload is not None else None)
    with urllib.request.urlopen(req, timeout=8) as response:
        return json.load(response)

def compare(rows, truth):
    expected = {row["id"]: row for row in truth}
    metrics = dict(relevant=0, emitted=len(rows), expected=len(expected),
        duplicate_rows=0, missed=[], unexpected=[], official_links_unique=0,
        emitted_claims=0, supported_claims=0, unsupported_assertions=0, unscored_assertions=0,
        unknown_or_conflicting_claims=0, deadline_correct=0, deadline_cases=0,
        eligibility_correct=0, eligibility_cases=0)
    per_row = []
    seen = set()
    approved_links = set()
    for row in rows:
        ident = row["id"]
        if ident in seen:
            metrics["duplicate_rows"] += 1
            continue
        seen.add(ident)
        if ident not in expected:
            metrics["unexpected"].append(ident)
            continue
        known = expected[ident]
        metrics["relevant"] += 1
        official = set(known["official_sources"])
        approved_links.update(official & source_urls(row.get("sources",[])))
        def normalized(val):
            return str(val).lower().strip().replace("_","-") if val is not None else None
        details = {"id": ident}
        for field in ("deadline", "eligibility"):
            if field not in known:
                continue
            val, want = row.get(field), known[field]
            if isinstance(val, dict):
                val = val.get("status", val.get("value"))
            if field == "deadline" and isinstance(val,str) and isinstance(want,str) and len(want)>10:
                try:
                    match = datetime.fromisoformat(val)==datetime.fromisoformat(want)
                except ValueError:
                    match = False
            else:
                match=normalized(val)==normalized(want)
            metrics[field+"_cases"]+=1
            metrics[field+"_correct"]+=int(match)
            details[field]={"actual":val,"expected":want,"match":match}
        for claim in row.get("claims",[]):
            metrics["emitted_claims"]+=1
            if not isinstance(claim, dict):
                metrics["unsupported_assertions"]+=1
                continue
            state=str(claim.get("status", claim.get("verification",""))).lower()
            if any(s in state for s in ("unknown","conflict","unverified","missing")):
                metrics["unknown_or_conflicting_claims"]+=1
            elif source_urls(claim) & source_urls(row.get("sources",[])) & official:
                checks=[check for check in known["claim_checks"]
                    if check["field"]==claim.get("field") and check["url"] in source_urls(claim)]
                if not checks:
                    metrics["unscored_assertions"]+=1
                elif any(all(re.search(pattern,claim.get("text",""),re.I) for pattern in check["anchors"]) for check in checks):
                    metrics["supported_claims"]+=1
                else:
                    metrics["unsupported_assertions"]+=1
            else:
                metrics["unsupported_assertions"]+=1
        per_row.append(details)
    metrics["missed"]=sorted(set(expected)-seen)
    metrics["official_links_unique"]=len(approved_links)
    return metrics, per_row

def source_urls(value):
    if isinstance(value,str):
        return {value} if value.startswith("https://") else set()
    if isinstance(value,list):
        return set().union(*(source_urls(item) for item in value))
    if isinstance(value,dict):
        return source_urls(list(value.values()))
    return set()

def run(base, corpus, repeat):
    state = api(base,"/api/state")
    # Explicitly opt into changing only the caller's isolated benchmark workspace.
    if "profile" in corpus:
        api(base,"/api/profile",corpus["profile"])
    results = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        session = api(base,"/api/research",corpus["request"])
        ident = session.get("id") or session["session"]["id"]
        endpoint = "/api/sessions/"+urllib.parse.quote(ident,safe="")
        for attempt in range(600):
            s=api(base,endpoint)
            status=s.get("status")
            if status in ("complete","completed","done","review","review_ready","ready_for_review","succeeded","failed","cancelled","canceled","interrupted","awaiting_review"):
                break
            time.sleep(.025)
        else:
            raise RuntimeError(f"Session didn't terminate: {status!r}")
        wall = time.perf_counter()-t0
        if status in ("failed","cancelled","canceled","interrupted"):
            raise RuntimeError(f"Benchmark session did not succeed: {status}")
        rows=s.get("results",s.get("opportunities",[]))
        if isinstance(rows,dict):
            rows=rows.get("opportunities",rows.get("results",[]))
        if rows and isinstance(rows[0],str):
            rows=[api(base,"/api/opportunities/"+urllib.parse.quote(i,safe="")) for i in rows]
        metrics, detail=compare(rows, corpus["opportunities"])
        results.append({"wall_seconds":round(wall,6),"status":status,"metrics":metrics,
            "checks":detail,
            "evaluated_output":[{k: row.get(k) for k in ("id","deadline","eligibility","sources","claims")} for row in rows],
            "event_count":len(s.get("events",[])),
            "elapsed_ms_reported_by_engine":s.get("elapsed_ms"),"inference":s.get("inference")})
    return {"measured_at_utc":datetime.now(timezone.utc).isoformat(),"scope":corpus["scope"],
        "request":corpus["request"],"runs":results,"server_profile_mode":state.get("engine",state.get("mode")),
        "median_wall_seconds":statistics.median(r["wall_seconds"] for r in results),
        "method":"POST to terminal session, includes localhost and polling; not end-to-end user time"}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default="http://127.0.0.1:8765")
    parser.add_argument("--corpus",type=Path,default=BASE/"corpus.json")
    parser.add_argument("--repeat",type=int,choices=range(1,21),default=5)
    parser.add_argument("--out",type=Path,default=BASE/"results.json")
    args=parser.parse_args()
    parsed=urllib.parse.urlsplit(args.base)
    if parsed.scheme!="http" or parsed.hostname!="127.0.0.1" or not parsed.port or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
        parser.error("Use a fresh loopback workspace: http://127.0.0.1:PORT")
    if not args.corpus.exists():
        parser.error("No scored reference corpus found")
    results=run(args.base,json.loads(args.corpus.read_text()),args.repeat)
    args.out.write_text(json.dumps(results,indent=2)+"\n")
    print(json.dumps({k: v for k,v in results.items() if k!="runs"},indent=2))
