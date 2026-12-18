"""Bounded orchestration, SQLite persistence and evidence-based scoring."""
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json, re, sqlite3, threading, time, uuid
from .catalog import ALLOWED, CATALOG, SNAPSHOT
from .network import read_official, validate_url
from .live_pipeline import build_opportunity, objective_constraints, partition
try:
    from .model import classify
except ImportError:
    def classify(query): return None

STAGES = ["Orchestrator","Discovery","Verification","Analysis","Strategy"]
TERMINAL = {"completed","cancelled","failed","interrupted"}
TAGS = {tag for o in CATALOG for tag in o["tags"]}
SYNONYMS = {"grants":"funding","grant":"funding","capital":"funding","hackathon":"ai","tech":"software","students":"student","fellowship":"research","internships":"internship","universities":"student","founders":"founder","accelerators":"accelerator","investment":"funding","artificial":"ai"}
DEFAULT_PROFILE = {"country":"","student":None,"semesters":None,"budget":None,"tags":[],"travel":None}
CONFIRMATION_NOTE = "Local decision only. Nothing is submitted, sent, or purchased."

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def words(text):
    w = set(re.findall(r"[a-z]+",text.lower()))
    return ({SYNONYMS.get(word,word) for word in w} & TAGS)

def textval(val, max_len, required=False):
    if not isinstance(val,str): raise ValueError("Expected text.")
    val=val.strip()
    if (required and not val) or len(val)>max_len or any(ord(x)<32 and x not in "\n\r\t" for x in val):
        raise ValueError(f"Text must be within {max_len} characters.")
    return val

MONTHS = {n:i+1 for i,n in enumerate("january february march april may june july august september october november december".split())}

def date_mentions(lines,year_hint):
    """Detect discrepant date mentions conservatively; not a second verifier."""
    results=set()
    months="|".join(MONTHS)
    patterns=(rf"\b(?P<month>{months})\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\b(?:[ ,]+(?P<year>20\d{{2}}))?",
              rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\b\s+(?:of\s+)?(?P<month>{months})(?:[ ,]+(?P<year>20\d{{2}}))?")
    for line in lines:
        if "deadline" not in line.lower(): continue
        for p in patterns:
            for match in re.finditer(p,line.lower()):
                try: results.add(datetime(int(match["year"] or year_hint),MONTHS[match["month"]],int(match["day"])).date().isoformat())
                except ValueError: pass
    return results

def grade(raw, profile, now=None, objective_tags=()):
    now = now or datetime.now(timezone.utc)
    x = deepcopy(raw)
    facts = x["claims"]
    x["sources"] = list({c["url"]:{"url":c["url"], "kind":c["kind"],"observed_on":c["observed_on"],"provenance":c["provenance"]} for c in facts}.values())
    x["verified"] = bool(facts)
    x["mode"] = "historical"
    x["provenance"] = "Historical evidence"
    expired = False
    date = x["deadline"]
    if date:
        exp = datetime.fromisoformat(date)
        # A date-only record expires only after that date in UTC, not at an invented local hour.
        expired = exp.astimezone(timezone.utc) < now if exp.tzinfo else exp.date() < now.date()
    constraints = []
    if x["requires_student"]:
        constraints.append({"criterion":"Student status","status":{True:"met",False:"not met",None:"unknown"}[profile["student"]]})
    if x["min_semesters"] is not None:
        v=profile["semesters"]
        constraints.append({"criterion":f"At least {x['min_semesters']} completed semesters by program start","status":"unknown" if v is None else "met" if v >= x["min_semesters"] else "not met"})
    if x["id"] == "github-student":
        constraints += [{"criterion":label,"status":"unknown"} for label in ("Enrollment proof accepted by GitHub","Personal GitHub account and minimum age")]
    substantive_rules = any(c["field"] == "eligibility" for c in facts)
    status = {c["status"] for c in constraints}
    x["criteria"]=constraints
    x["eligibility"] = "Closed" if expired else "Not eligible" if "not met" in status else "Needs review" if "unknown" in status or not substantive_rules else "Likely eligible"
    needed_travel = any(c["field"] == "location" for c in facts) or x["category"]=="Internship"
    risk = (["Published historical deadline has passed."] if expired else []) + (["Deadline or current application window is not established."] if not date else []) + (["Exact deadline time not stored; verify the organizer's timezone."] if date and len(date)==10 else [])
    if x["cost"] is None: risk.append("Application cost and total participation cost are unverified.")
    if needed_travel: risk.append("Travel, lodging and entry permission were not verified.")
    if x["id"] == "cern-openlab-2027":
        risk.append("Check continued enrollment, academic field, English level, and past CERN participation requirements.")
        risk.append("Travel allowance is paid after the stay; do not treat it as an upfront budget.")
    if x["eligibility"]=="Not eligible": risk.append("At least one known criterion is not met by the supplied profile.")
    if x["mode"]=="historical": risk.append("Historical snapshot; verify the current official listing before acting.")
    x["risks"] = risk
    x["actions"] = ["Open the official source and confirm the current application window.","Compare all current organizer criteria with your profile.","Verify costs, funding conditions and logistics before deciding."]
    relevance = min(35, 18 + 8*len((set(profile["tags"]) | set(objective_tags)) & set(x["tags"]))) if (profile["tags"] or objective_tags) else 15
    readiness = {"Closed":0,"Not eligible":0,"Needs review":10,"Likely eligible":30}[x["eligibility"]]
    evidence = min(25, 8 * len(facts))
    affordability = 0 if needed_travel else 5
    x["fit"] = {"relevance":relevance,"eligibility":readiness,"evidence":evidence,"budget_and_logistics":affordability}
    x["score"] = sum(x["fit"].values())
    x["recommendation"] = "NO GO" if expired or x["eligibility"]=="Not eligible" else "VERIFY"
    x["recommendation_reason"] = "Known blocker or expired deadline." if x["recommendation"]=="NO GO" else "Verify the current official listing and unresolved costs or criteria."
    if x["eligibility"]=="Likely eligible" and date and x["funding"] and profile.get("travel") is True and (profile.get("budget") or 0)>0 and x["score"]>=65:
        x["recommendation"]="GO"
        x["recommendation_reason"]="GO to prepare a local draft only: the basic profile gates match and the organizer documents an allowance; first verify the current deadline, all criteria and upfront cost."
    return x

class Repository:
    def __init__(self,path):
        self.path=str(path)
        Path(self.path).parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with closing(self.conn()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT NOT NULL,id TEXT NOT NULL,body TEXT NOT NULL,PRIMARY KEY(kind,id))")
        for item in self.all("session"):
            if item["status"] not in TERMINAL:
                item.update(status="interrupted", error="Local service restarted before this run finished.",finished_at=utc())
                self.put("session",item)
    def conn(self):
        return sqlite3.connect(self.path,timeout=5)
    def put(self,kind,item):
        with closing(self.conn()) as db, db:
            db.execute("INSERT INTO records VALUES (?,?,?) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body",(kind,item["id"],json.dumps(item,ensure_ascii=False)))
    def get(self,kind,key):
        with closing(self.conn()) as db:
            row=db.execute("SELECT body FROM records WHERE kind=? AND id=?",(kind,key)).fetchone()
            return json.loads(row[0]) if row else None
    def all(self,kind):
        with closing(self.conn()) as db:
            return [json.loads(row[0]) for row in db.execute("SELECT body FROM records WHERE kind=? ORDER BY rowid DESC",(kind,))]

class App:
    def __init__(self,path,fetch=read_official,model=None,stage_delay=.20,discovery=None):
        self.db=Repository(path)
        self.fetch=fetch
        self.model=model
        self.discovery=discovery
        self.stage_delay=stage_delay
        self.lock=threading.RLock()
        self.cancel={}
    def profile(self):
        return self.db.get("profile","local") or dict(DEFAULT_PROFILE,id="local")
    def profile_write(self,p):
        current=self.profile()
        for k in ("student","travel"):
            if k in p:
                if p[k] is not None and type(p[k]) is not bool: raise ValueError(k+" must be true, false, or null.")
                current[k]=p[k]
        for k,cap in (("budget",1_000_000),("semesters",30)):
            if k in p:
                if p[k] is not None and (type(p[k]) is not int or not 0<=p[k]<=cap): raise ValueError(k+" is outside its valid range.")
                current[k]=p[k]
        if "country" in p: current["country"]=textval(p["country"],60)
        if "tags" in p:
            if not isinstance(p["tags"],list) or len(p["tags"])>12: raise ValueError("Provide up to 12 interest tags.")
            current["tags"]=list(dict.fromkeys(textval(t,35,True).lower() for t in p["tags"]))
        self.db.put("profile",current)
        return current
    def opportunities(self):
        profile=self.profile()
        historical=[grade(o, profile) for o in CATALOG]
        for o in historical:
            partition([o],{"open_only":False,"year":None})
        live=self.db.all("live_opportunity")[:120]
        for o in live:
            partition([o],{"open_only":False,"year":None})
        return historical+live
    def opportunity(self,key):
        return next((o for o in self.opportunities() if o["id"]==key),None)
    def state(self):
        ops=self.opportunities()
        sessions=self.db.all("session")[:60]
        knowledge=self.db.all("knowledge")[:100]
        decisions=self.db.all("decision")[:100]
        date=datetime.now(timezone.utc).date()
        return {"profile":self.profile(),"opportunities":ops,"sessions":sessions,"knowledge":knowledge,"decisions":decisions,
                "allowed_sources":sorted(ALLOWED),"stages":STAGES,
                "metrics":{"opportunities":len(ops),"verified":sum(o["verified"] for o in ops),"high_match":sum(o["score"]>=65 and o["eligibility"]=="Likely eligible" for o in ops),
                           "upcoming":sum(bool(o["deadline"] and o.get("availability") not in {"EXPIRED","CONFLICT"} and 0 <= (datetime.fromisoformat(o["deadline"]).date()-date).days <= 90) for o in ops),
                           "active":sum(s["status"] not in TERMINAL for s in sessions)}}
    def decide(self,data):
        k=data.get("opportunity_id")
        selected=self.opportunity(k)
        if not selected: raise ValueError("Select a research opportunity.")
        status=data.get("status")
        if status not in {"approved","rejected","saved","override","challenged"}: raise ValueError("Invalid decision status.")
        note=textval(data.get("note",""),800,status in {"override","challenged"})
        action={"id":uuid.uuid4().hex,"opportunity_id":k,"status":status,"note":note,"at":utc(),"local_only":True,"notice":CONFIRMATION_NOTE}
        if status=="approved": action["plan"]=selected["actions"]
        if len(self.db.all("decision"))>=500: raise ValueError("Local decision history is full.")
        self.db.put("decision",action); return action
    def add_knowledge(self,data):
        url=data.get("url","")
        if url: validate_url(url)
        if len(self.db.all("knowledge"))>=100: raise ValueError("Local notes storage is full.")
        row={"id":uuid.uuid4().hex,"title":textval(data.get("title"),120,True),"text":textval(data.get("text",""),6000,not url),"url":url,"at":utc(),"kind":"user-provided; unverified"}
        self.db.put("knowledge",row); return row
    def launch(self,data,parent=None):
        query=textval(data.get("query"),500,True); mode=data.get("mode","historical")
        if mode not in {"historical","source","live"}: raise ValueError("Invalid research mode.")
        from .discovery import safe_url
        url=safe_url(data.get("source_url")) if mode=="source" else None
        row={"id":uuid.uuid4().hex,"query":query,"mode":mode,"source_url":url,"status":"queued","created_at":utc(),"finished_at":None,"events":[],"results":[],"evidence":[],"error":None,"elapsed_ms":0,"progress":0,"retry_of":parent,"profile":self.profile(),"inference":None}
        stop=threading.Event()
        with self.lock:
            if len(self.cancel)>=2: raise ValueError("Two runs are active; wait or cancel one.")
            if len(self.db.all("session"))>=200: raise ValueError("Local research history limit reached.")
            self.db.put("session",row); self.cancel[row["id"]]=stop
        threading.Thread(target=self.run,args=(deepcopy(row),stop),daemon=True).start()
        return row
    def stop(self,key):
        with self.lock:
            stop=self.cancel.get(key)
            if stop is not None: stop.set()
        return self.db.get("session",key)
    def retry(self,key):
        row=self.db.get("session",key)
        if row is None: return None
        if row["status"] not in TERMINAL: raise ValueError("The current run is still active.")
        return self.launch(row,key)
    def run(self,row,stop):
        start=time.monotonic()
        row["started_at"]=utc()
        row["status"]="running"
        found=[]; tags=set(); n=0
        production_direct=row["mode"]=="source" and self.fetch is read_official
        constraints=objective_constraints(row["query"])
        row["research_stats"]={"retrieved_count":0,"verified_count":0,"candidate_count":0,"diagnostics":[]}
        row["uncertain_results"]=[]
        row["excluded_count"]=0
        row["request_constraints"]=constraints
        row["research_outcome"]=None
        def write():
            row["elapsed_ms"]=round((time.monotonic()-start)*1000)
            self.db.put("session",row)
        def event(agent,status,msg):
            row["events"].append({"agent":agent,"status":status,"message":msg,"at":utc()}); write()
        def check():
            if stop.is_set(): raise InterruptedError()
        try:
            for n,stage in enumerate(STAGES):
                check()
                event(stage,"running",f"{stage} started.")
                if stop.wait(self.stage_delay): check()
                if n==0:
                    tags=words(row["query"]); raw_tags=tags.copy()
                    telemetry={}
                    try:
                        if self.model is not None:
                            inferred=self.model(row["query"])
                            telemetry={"provider":"local","model":"SmolLM2-135M-Instruct","live_verified":False} if inferred else {}
                        else:
                            from .providers import classify as interpret
                            inferred,telemetry=interpret(row["query"],local=classify)
                    except Exception:
                        inferred=None
                    allowed_tags=TAGS|{"hackathon","competition","grant","investor","incubator","conference","partnership"}
                    valid=isinstance(inferred,list) and all(isinstance(x,str) and x in allowed_tags for x in inferred) and len(inferred)<=8
                    if valid and not tags: tags.update(inferred)
                    provider=telemetry.get("provider") if isinstance(telemetry,dict) else None
                    row["inference_details"]=telemetry or {"provider":"deterministic","model":None,"live_verified":False}
                    row["inference"]=(f"{provider} model + deterministic verification" if provider not in {None,"local","deterministic"} and telemetry.get("live_verified") else "local model + deterministic verification" if provider=="local" and valid else "deterministic (no model)")
                    row["objective"]={"query":row["query"],"tags":sorted(raw_tags),"model_tags":inferred if valid else [],"claim_policy":"Official evidence only; unknowns remain explicit."}
                    message=f"Objective interpreted via {row['inference']}; source text is never passed to the model."
                elif n==1:
                    if row["mode"]=="live":
                        if self.discovery is None:
                            from .discovery import discover
                            fetch_discovery=discover
                        else:
                            fetch_discovery=self.discovery
                        payload=fetch_discovery(row["query"],tags=sorted(tags|set(row["objective"]["model_tags"])))
                        found=payload.get("documents",payload.get("results",[]))[:12]
                        row["research_stats"]["fixture"]=payload.get("mode")=="fixture"
                        row["research_stats"]["source_count"]=payload.get("retrieved_count",0)
                        row["research_stats"]["retrieved_count"]=0 if row["research_stats"]["fixture"] else payload.get("retrieved_count",0)
                        row["research_stats"]["candidate_count"]=payload.get("candidate_count",0)
                        row["discovery_sources"]=payload.get("sources",[])[:20]
                        row["discovery_failures"]=payload.get("failures",[])[:30]
                        row["discovery_transport"]=payload.get("transport","controlled")
                        row["search_stats"]=payload.get("search_stats",{})
                        if row["search_stats"]:
                            r=row["search_stats"]
                            row["research_stats"]["diagnostics"].insert(0,f"Dynamic search: {r.get('completed_count',0)}/{r.get('request_count',0)} providers responded, {r.get('lead_count',0)} unverified leads, {r.get('official_lead_fetches',0)} ranked leads corroborated by retrieved organizer pages.")
                        row["research_stats"]["diagnostics"]=[str(x)[:160] for x in payload.get("errors",[])[:8]]
                        if not found and not row["research_stats"]["source_count"]:
                            raise OSError("No official source returned")
                        context="controlled fixture pages (no live retrieval)" if row["research_stats"]["fixture"] else "live official pages"
                        message=f"Checked {row['research_stats']['source_count']} {context}; {len(found)} candidate documents."
                    elif row["mode"]=="source":
                        found=[] if production_direct else [o for o in CATALOG if any(c["url"]==row["source_url"] for c in o["claims"])]
                        if production_direct:
                            row["research_stats"]["candidate_count"]=1
                    else:
                        rawq = set(re.findall(r"[a-z0-9]+", row["query"].lower()))
                        exact = [o for o in CATALOG if ({"cern","github","combinator","yc"} & rawq) & set(re.findall(r"[a-z0-9]+",o["title"].lower()))]
                        found=exact or [o for o in CATALOG if not tags or tags & set(o["tags"])]
                    if row["mode"]!="live":
                        found=list({o["id"]:o for o in found}.values())
                        message="Direct source selected. Publisher robots policy will be checked before reading." if production_direct else f"Matched {len(found)} non-duplicate catalog opportunities."
                elif n==2:
                    if production_direct:
                        from .direct_v103 import read_direct
                        from .incident_v102 import classify_failure
                        try:
                            data=read_direct(row["source_url"])
                        except Exception as error:
                            code=classify_failure(error)
                            row["research_stats"]["diagnostics"].append(f"Direct official source: {code}")
                            raise OSError("Direct source not accessible") from None
                        o=build_opportunity(data,row["profile"],row["objective"])
                        found=[o] if o else []
                        row["research_stats"]["retrieved_count"]=1+(1 if data.get("companion") else 0)
                        row["source_status"]="live official source"
                        row["verification_notice"]="This analyzes the supplied publisher page; it does not confirm other programs or imply eligibility."
                    if row["mode"]=="live":
                        found=[o for raw in found if (o:=build_opportunity(raw,row["profile"],row["objective"])) is not None]
                        found=list({o["id"]:o for o in found}.values())
                        row["source_status"]="controlled fixture; no live retrieval" if row["research_stats"]["fixture"] else "live official sources"
                        row["verification_notice"]="Only retrieved official source text is evidence. Unknown or conflicting eligibility and deadlines are not assumed."
                    row["evidence"]=[dict(c,opportunity_id=o["id"]) for o in found for c in o["claims"]]
                    if row["mode"]=="source" and not production_direct:
                        u=row["source_url"]; cached=self.db.get("cache",u)
                        if cached and time.time()-cached["epoch"]<300:
                            snippets=cached["snippets"]; received=cached["at"]; provenance="cached source excerpts"
                        else:
                            snippets=self.fetch(u); received=utc(); provenance="live source excerpts"
                            self.db.put("cache",{"id":u,"snippets":snippets,"epoch":time.time(),"at":received})
                        row["source_status"]=provenance
                        row["research_stats"]["retrieved_count"]=int(provenance.startswith("live"))
                        row["research_stats"]["cached_count"]=int(provenance.startswith("cached"))
                        row["retrieved_at"]=received
                        row["potential_conflicts"]=[]
                        for opportunity in found:
                            expected=opportunity["deadline"]
                            if expected and any(c["url"]==u and c["field"]=="deadline" for c in opportunity["claims"]):
                                others=date_mentions(snippets, int(expected[:4]))-{expected[:10]}
                                if others:
                                    row["potential_conflicts"].append({"opportunity_id":opportunity["id"],"expected":expected[:10],"mentioned_dates":sorted(others),"source_url":u,"status":"needs human review"})
                        row["evidence"].extend({"field":"source excerpt","text":e,"url":u,"kind":"official publisher / unreviewed excerpt","observed_on":received,"provenance":provenance} for e in snippets)
                        row["verification_notice"]="Fresh excerpts are display-only: they do not automatically validate or update editorial dates or requirements. Differences require human review."
                    row["research_stats"]["verified_count"]=sum(e["field"]!="source excerpt" for e in row["evidence"])
                    if (row["mode"]=="live" or production_direct) and not row["research_stats"].get("fixture"):
                        from .grounding_v103 import categorize
                        by_id={o["id"]:o for o in found}
                        spans=[]
                        for i,e in enumerate(row["evidence"][:14]):
                            record=by_id.get(e.get("opportunity_id"),{})
                            spans.append({"id":f"S{i+1}","text":e["text"],"fields":[e["field"]],
                                          "validated_date":record.get("deadline"),"conflict":record.get("deadline_status")=="CONFLICT"})
                        selections,info=categorize(row["query"],spans)
                        row["evidence_assist"]=info
                        if selections:
                            weight={x["id"]:i for i,x in enumerate(selections)}
                            row["evidence"]=[e for i,e in sorted(enumerate(row["evidence"]),key=lambda v:weight.get(f"S{v[0]+1}",len(weight)+v[0]))]
                        row["research_stats"]["diagnostics"].append(f"Evidence categorization: {info.get('status','not used')}; validated source fields, dates and conflicts are unchanged.")
                    message=f"Attached {len(row['evidence'])} source-linked evidence records."
                elif n==3:
                    graded=found if row["mode"]=="live" or production_direct else [grade(o,row["profile"],objective_tags=tags) for o in found]
                    graded.sort(key=lambda o:(o["recommendation"]=="NO GO",-o["score"],o["id"]))
                    if row["mode"]=="live" or production_direct or constraints["open_only"] or constraints["year"]:
                        active,uncertain,excluded=partition(graded,constraints)
                        row["results"]=active
                        row["uncertain_results"]=uncertain
                        row["excluded_count"]=len(excluded)
                    else:
                        row["results"]=graded
                    if row["mode"]=="live" or production_direct:
                        for opportunity in row["results"]+row["uncertain_results"]:
                            self.db.put("live_opportunity",opportunity)
                    for opportunity in row["results"]+row["uncertain_results"]:
                        if any(c["opportunity_id"]==opportunity["id"] for c in row.get("potential_conflicts",[])):
                            opportunity["risks"].insert(0,"The fetched source mentions a different date near deadline text. Review the source; no deadline was changed.")
                            if opportunity["recommendation"] != "NO GO":
                                opportunity["recommendation"]="VERIFY"
                    message="Compared source-backed gates with the snapshot of the founder profile; unknowns remain explicit."
                else:
                    message="Action checklists prepared. Human review is required and no external action was taken."
                check()
                row["progress"]=(n+1)*20
                event(stage,"complete",message)
            row["status"]="completed"
            if row["mode"] in {"live","source"}:
                verified=[o for o in row["results"] if o.get("availability")=="OPEN" and any(c.get("field")=="deadline" for c in o.get("claims",[]))]
                docs=row["research_stats"].get("retrieved_count",0)
                if verified:
                    row["research_outcome"]={"status":"verified","label":"Verified open opportunities","detail":f"{len(verified)} open application window(s) supported by publisher evidence; eligibility or coverage can still be incomplete.","verified_open_count":len(verified)}
                elif row["mode"]=="source" and row["evidence"]:
                    row["research_outcome"]={"status":"source_analysis","label":"Source analyzed; no verified open call","detail":"Publisher text was read, but no open application window was verified.","verified_open_count":0}
                else:
                    outcome="no_verified_opportunities" if row["uncertain_results"] else "no_matching_opportunities"
                    row["research_outcome"]={"status":outcome,"label":"No verified open opportunities","detail":f"Pipeline finished. {docs} organizer page(s) read. This is not proof that no open opportunities exist.","verified_open_count":0}
        except InterruptedError:
            row["status"]="cancelled"
            event(STAGES[n],"cancelled","User cancelled this run; partial results are not a completed report.")
        except (ValueError,OSError,TimeoutError,LookupError) as e:
            row["status"]="failed"
            row["error"]=("No official organizer page could be retrieved. See Research diagnostics for DNS, TLS, HTTP or robots details. No historical fallback was substituted." if row["mode"]=="live" else "Official source could not be verified in live mode. No historical fallback was substituted." if row["mode"]=="source" else "Run could not be completed.")
            event(STAGES[n],"failed",row["error"])
        except Exception:
            row["status"]="failed"; row["error"]="Local research could not be completed."; event(STAGES[n],"failed",row["error"])
        finally:
            if row["status"]=="failed" and row["mode"] in {"live","source"}:
                row["research_outcome"]={"status":"unavailable","label":"Research unavailable","detail":row.get("error") or "Official sources could not be verified.","verified_open_count":0}
            row["finished_at"]=utc()
            write()
            with self.lock:
                self.cancel.pop(row["id"],None)
