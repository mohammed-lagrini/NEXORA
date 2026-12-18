"""Exact genuine local API acceptance. An outcome can correctly be unknown or empty."""
import argparse,json,os,re,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import Request,urlopen

QUERY="Find currently open AI hackathons in Morocco. Retrieve official sources and verify application deadlines."
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument("--out",type=Path,required=True)
p.add_argument("--alternate",action="store_true")
p.add_argument("--direct",action="store_true")
args=p.parse_args()
with tempfile.TemporaryDirectory() as tmp:
    env={**os.environ,"PORT":"0","NEXORA_DB":str(Path(tmp)/"nexora.sqlite3"),"PYTHONDONTWRITEBYTECODE":"1"}
    child=subprocess.Popen([sys.executable,"-m","backend"],cwd=root,env=env,stdout=subprocess.PIPE,text=True)
    try:
        base=re.search(r"http://127\.0\.0\.1:\d+",child.stdout.readline()).group()
        def api(path,data=None):
            b=json.dumps(data,ensure_ascii=False).encode() if data is not None else None
            with urlopen(Request(base+path,data=b,headers={"Content-Type":"application/json"}),timeout=12) as r: return json.load(r)
        def run(q,url=None):
            payload={"mode":"source" if url else "live","query":q}
            if url: payload["source_url"]=url
            id=api("/api/research",payload)["id"]
            end=time.monotonic()+85
            while time.monotonic()<end:
                result=api("/api/sessions/"+id)
                if result["status"] in {"completed","failed","cancelled"}: break
                time.sleep(.17)
            else: raise AssertionError("research did not finish")
            return result
        def project(o):
            return {k:o.get(k) for k in ("id","title","url","deadline","deadline_status","eligibility","provenance","recommendation","cost","sources","claims","discovered_via")}
        def report(r):
            return {**{k:r.get(k) for k in ("query","status","mode","elapsed_ms","inference","inference_details","evidence_assist","research_stats","discovery_sources","discovery_failures","discovery_transport","search_stats","excluded_count","error","source_url","research_outcome")},
                    "results":[project(x) for x in r["results"]],
                    "uncertain_results":[project(x) for x in r.get("uncertain_results",[])]}
        a=run(QUERY)
        for o in a["results"]:
            assert o["deadline_status"]=="OPEN",o
        review=None
        if a["results"]:
            selected=a["results"][0]
            for c in selected["claims"]:
               assert c["url"] in {s["url"] for s in selected["sources"]}
            r=api("/api/decisions",{"opportunity_id":selected["id"],"status":"saved","note":"Private QA only; no registration."})
            assert r["local_only"]
            review={"status":r["status"],"local_only":r["local_only"]}
        records=[report(a)]
        if args.direct:
            records.append(report(run("Verify the official Morocco hackathon registration deadline.","https://aicommunitydays.ai/hackathon/morocco")))
        if args.alternate:
            records.append(report(run("Find AI and open source nonprofit internet grants with current organizer dates.")))
        for row in records:
            assert isinstance(row["research_outcome"],dict)
            assert row["research_outcome"]["verified_open_count"]==sum(o["deadline_status"]=="OPEN" for o in row["results"])
            assert row["research_stats"].get("fixture",False) is False
        doc={"method":"Actual live app HTTP entrypoint, no injected fixtures", "runs":records,"review":review}
        # Ship short excerpts and preserve exact source addresses and timestamps.
        for row in records:
            budgets={}
            for item in row["results"]+row["uncertain_results"]:
                for c in item["claims"]:
                    left=budgets.get(c["url"],25)
                    w=c["text"].split()
                    c["text"]=" ".join(w[:left])
                    if len(w)>left: c["excerpt_abbreviated"]=True
                    budgets[c["url"]]=max(0,left-len(w))
        args.out.write_text(json.dumps(doc,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        print(json.dumps([{"status":x["status"],"retrieved":x["research_stats"]["retrieved_count"],
                           "search":x.get("search_stats"),"outcome":x.get("research_outcome"),"results":[(o["title"],o["deadline"]) for o in x["results"]],
                           "uncertain":[o["title"] for o in x["uncertain_results"]],"error":x["error"]} for x in records],indent=2))
    finally: child.terminate();child.wait(timeout=8)
