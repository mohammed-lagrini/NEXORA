"""Optional actual-network research smoke. Never creates provider accounts or uses a key implicitly."""
from pathlib import Path
import argparse,json,os,re,subprocess,sys,tempfile,time
from urllib.request import Request,urlopen

OBJ="Find open AI hackathons, startup competitions, grants, and accelerator programs available to Moroccan student founders in 2027, with a maximum application budget of €0. Verify official sources, deadlines, eligibility requirements, funding conditions, and provide actionable recommendations."
OBJECTIVES=(OBJ,"Find open source internet privacy grants in 2027 with no application fee.","Find 2027 online hackathons for beginner developers.")
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--out",type=Path)
args=p.parse_args()
reports=[]
with tempfile.TemporaryDirectory() as temp:
    env={**os.environ,"PORT":"0","NEXORA_DB":str(Path(temp)/"fresh.sqlite3"),"PYTHONDONTWRITEBYTECODE":"1"}
    srv=subprocess.Popen([sys.executable,"-m","backend"],cwd=root,env=env,stdout=subprocess.PIPE,text=True)
    try:
        m=re.search(r"http://127\.0\.0\.1:[0-9]+",srv.stdout.readline())
        assert m,"Local startup failed"
        base=m.group()
        def api(path, data=None):
            b=json.dumps(data,ensure_ascii=False).encode() if data is not None else None
            with urlopen(Request(base+path,data=b,headers={"Content-Type":"application/json"}),timeout=12) as r: return json.load(r)
        def start(q):
            return api("/api/research",{"query":q,"mode":"live"})["id"]
        def gather(id):
            until=time.monotonic()+70
            while time.monotonic()<until:
                x=api("/api/sessions/"+id)
                if x["status"] in {"completed","failed","cancelled"}: return x
                time.sleep(.15)
            raise AssertionError("Acceptance run did not terminate")
        def project(x):
            def item(r): return {k:r.get(k) for k in ("id","title","url","deadline","availability","eligibility","cost","funding","recommendation","claims")}
            return {**{k:x.get(k) for k in ("query","status","mode","elapsed_ms","inference","inference_details","research_stats","discovery_sources","excluded_count","error","source_status")},
                    "results":[item(y) for y in x.get("results",[])],"uncertain_results":[item(y) for y in x.get("uncertain_results",[])]}
        api("/api/profile",{"country":"Morocco","student":True,"semesters":1,"budget":0,"travel":None})
        ids=[start(q) for q in OBJECTIVES[:2]]
        runs=[gather(id) for id in ids]
        runs.append(gather(start(OBJECTIVES[2])))
        action=None
        possible=runs[0].get("results") or runs[0].get("uncertain_results")
        if possible:
            decision=api("/api/decisions",{"opportunity_id":possible[0]["id"],"status":"approved","note":"QA: local plan only, no application."})
            assert decision["local_only"] and decision["plan"]
            action={"local_only":True,"status":decision["status"],"steps":len(decision["plan"])}
        for x in runs:
            if "open" in x["query"].lower():
                assert all(y["availability"]=="OPEN" for y in x.get("results",[]))
            assert all(all(c["url"]==y["url"] for c in y["claims"]) for y in x.get("results",[])+x.get("uncertain_results",[]))
            reports.append(project(x))
        bundle={"kind":"actual app entrypoint over loopback; no injected fixtures","results":reports,"local_review":action}
        if args.out: args.out.write_text(json.dumps(bundle,indent=2,ensure_ascii=False)+"\n")
        for x in reports:
            print(x["status"],x["mode"],x["inference"],x.get("elapsed_ms"),x.get("research_stats"),[(o["title"],o["availability"],o["deadline"]) for o in x["results"]+x["uncertain_results"]])
    finally: srv.terminate();srv.wait(timeout=8)
