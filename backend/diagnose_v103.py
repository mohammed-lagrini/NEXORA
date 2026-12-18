"""Redacted exact source check using the same v1.0.3 policy as Live research."""
import argparse,json,os

from .discovery import discover
from .direct_v103 import read_direct
from .incident_v102 import classify_failure

QUERY="Find currently open AI hackathons in Morocco. Retrieve official sources and verify application deadlines."

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--no-search",action="store_true")
    p.add_argument("--url",help="Analyze an exact reviewed HTTPS organizer URL; no auth or redirects.")
    args=p.parse_args()
    if args.no_search: os.environ["NEXORA_SEARCH"]="0"
    transport="operator_https_proxy" if os.environ.get("NEXORA_USE_SYSTEM_HTTPS_PROXY")=="1" else "direct_public_ip_pinned"
    if args.url:
        try:
            s=read_direct(args.url)
            out={"status":"retrieved","transport":transport,"source_url":s["url"],"context_read":bool(s.get("companion"))}
        except Exception as error:
            out={"status":"unavailable","transport":transport,"code":classify_failure(error)}
        print(json.dumps(out,indent=2)); return 0 if out["status"]=="retrieved" else 2
    d=discover(QUERY)
    out={"transport":d["transport"],"retrieved_count":d["retrieved_count"],"candidate_count":d["candidate_count"],
         "search_stats":d["search_stats"],"sources":[s["url"] for s in d["sources"]],"failures":d["failures"]}
    print(json.dumps(out,indent=2));return 0 if d["retrieved_count"] else 2

if __name__=="__main__":
    raise SystemExit(main())
