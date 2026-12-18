"""Redacted source check using the same discovery engine as Live research."""
import argparse,json,os

from .discovery import discover

MOROCCO_QUERY="Find currently open AI hackathons in Morocco. Retrieve official sources and verify application deadlines."

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--no-search",action="store_true",help="Only check public organizer URLs; no external search API query")
    args=p.parse_args()
    if args.no_search:
        os.environ["NEXORA_SEARCH"]="0"
    out=discover(MOROCCO_QUERY)
    print(json.dumps({
        "transport":out["transport"],"retrieved_count":out["retrieved_count"],
        "candidate_count":out["candidate_count"],"search_stats":out["search_stats"],
        "sources":[s["url"] for s in out["sources"]],"failures":out["failures"]
    },indent=2))
    return 0 if out["retrieved_count"] else 2

if __name__=="__main__":
    raise SystemExit(main())
