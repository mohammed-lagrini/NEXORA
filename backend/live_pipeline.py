"""Conservative admission, availability and analysis for remote opportunities."""
from datetime import datetime, timezone
import re

_ACTIVE = re.compile(r"\b(open|active|accepting(?: applications)?|currently available|upcoming|not expired|still open)\b", re.I)
_YEAR = re.compile(r"\b(20[2-5][0-9])\b")


def objective_constraints(query):
    years = list(dict.fromkeys(_YEAR.findall(query)))
    return {"open_only":bool(_ACTIVE.search(query)), "year":int(years[0]) if len(years)==1 else None}


def deadline_filter(opportunity, constraints, now=None):
    """Return disposition only. An unverified future deadline is not proof applications are open."""
    now=now or datetime.now(timezone.utc)
    if opportunity.get("deadline_status")=="CONFLICT" or opportunity.get("conflicts"):
        return "CONFLICT"
    if opportunity.get("mode") in {"live","fixture"} and opportunity.get("source_deadline_status") in {"EXPIRED","NOT_YET_OPEN"}:
        return opportunity["source_deadline_status"]
    value=opportunity.get("deadline")
    if not value:
        return "UNKNOWN"
    try:
        d=datetime.fromisoformat(value)
    except (TypeError,ValueError):
        return "UNKNOWN"
    if len(value)==10:
        if (now.date()-d.date()).days>1: return "EXPIRED"
        if (d.date()-now.date()).days<=1: return "UNKNOWN"
    elif d.tzinfo is None:
        return "UNKNOWN"
    elif d.astimezone(timezone.utc)<=now:
        return "EXPIRED"
    if constraints["year"] and d.year != constraints["year"]:
        return "WRONG_YEAR"
    if opportunity.get("mode") in {"live","fixture"} and not opportunity.get("open_confirmed",False):
        return "UNKNOWN"
    if opportunity.get("mode")=="historical":
        return "UNKNOWN"
    return "OPEN"


def partition(opportunities,constraints):
    active=[]; uncertain=[]; excluded=[]
    for item in opportunities:
        a=deadline_filter(item,constraints)
        item["availability"]=a
        item["deadline_status"]=a
        if a in {"EXPIRED","WRONG_YEAR","NOT_YET_OPEN"}:
            if constraints["open_only"] or constraints["year"]:
                excluded.append(item)
                continue
            item["recommendation"]="NO GO"; item["eligibility"]="Closed" if a=="EXPIRED" else "Needs review"
            item["recommendation_reason"]="Outside the requested application window."
        if a in {"UNKNOWN","CONFLICT"} and (constraints["open_only"] or constraints["year"] or item.get("mode")=="live"):
            if item.get("recommendation")!="NO GO":
                item["recommendation"]="VERIFY"
                item["recommendation_reason"]="A current open window is not independently established."
            uncertain.append(item)
        else:
            active.append(item)
    return active,uncertain,excluded


def build_opportunity(raw, profile, objective, *, analyzed=None):
    from .live_analysis import analyze_document
    from .organizer_evidence_v102 import extend
    from hashlib import sha256
    url=raw.get("url")
    if not isinstance(url,str) or not url.startswith("https://"):
        return None
    trusted=raw.get("official") is True
    if not trusted:
        return None
    if analyzed is None:
        budget_zero=bool(re.search(r"\b(?:budget|cost|fee)(?:\s+of)?\s*[:=]?\s*(?:[€$£]\s*)?0\b",objective.get("query",""),re.I))
        facts_profile={**profile,"budget":0} if budget_zero else profile
        analyzed=analyze_document({**raw,"official":True}, country=facts_profile.get("country") or "", profile=facts_profile,year=objective_constraints(objective.get("query",""))["year"])
        analyzed=extend(raw,analyzed)
    title=str(raw.get("title") or "Organizer opportunity")[:200].strip()
    timestamp=str(raw.get("retrieved_at") or raw.get("observed_on") or datetime.now(timezone.utc).isoformat())
    kind="official organizer source"
    mode="fixture" if raw.get("mode")=="fixture" else "live"
    provenance="Controlled fixture; no live retrieval" if mode=="fixture" else "Live official source"
    claims=[]
    source_stamps={url:timestamp}
    corroboration=analyzed.get("corroborated_source")
    if isinstance(corroboration,dict) and corroboration.get("url")=="https://aicommunitydays.ai/hackathon":
        source_stamps[corroboration["url"]]=corroboration.get("observed_on") or timestamp
    # Claims can cite only the reviewed original page or this exact corroborating organizer page.
    for c in analyzed.get("claims",[])[:24]:
        if not isinstance(c,dict) or c.get("url") not in source_stamps: continue
        val=c.get("text") or c.get("quote")
        if isinstance(val,str) and val.strip():
            claims.append({"field":str(c.get("field") or c.get("kind") or "source excerpt")[:45],"text":val[:600],"url":c["url"],"kind":kind,"observed_on":source_stamps[c["url"]],"provenance":provenance})
    source_text=raw.get("text") or raw.get("source_text")
    if not claims and isinstance(source_text,str) and source_text.strip():
        claims.append({"field":"source excerpt","text":" ".join(source_text.split())[:250],"url":url,"kind":kind,"observed_on":timestamp,"provenance":provenance})
    eligibility=analyzed.get("eligibility","Needs review")
    checks=analyzed.get("eligibility_details",{})
    criteria=[{"criterion":k.title(),"status":str(v.get("status","Unknown")).lower()} for k,v in checks.items() if isinstance(v,dict)]
    missing=[c["criterion"] for c in criteria if c["status"]=="unknown"]
    deadline=analyzed.get("deadline")
    conflicts=analyzed.get("deadline_status")=="CONFLICT"
    risks=(["Conflicting deadline information needs review."] if conflicts else [])+([f"Unverified requirements: {', '.join(missing)}."] if missing else [])
    if not deadline: risks.append("The organizer did not provide a usable date in the retrieved text.")
    if not analyzed.get("open_confirmed",False): risks.append("A future deadline is not independent confirmation that applications are open.")
    if not claims: risks.append("No displayable source claim was extracted.")
    levels={"relevance":min(35,15+4*len(set(raw.get("tags",[]))&set(objective.get("tags",[])))),"eligibility":0 if eligibility=="Not eligible" else 12 if eligibility=="Needs review" else 30,"evidence":min(25,6*len(claims)),"budget_and_logistics":0}
    recommendation="NO GO" if eligibility=="Not eligible" else "VERIFY"
    return {"id":"live-"+sha256(url.encode()).hexdigest()[:24],"title":title,"url":url,
            "category":str(raw.get("category","Opportunity"))[:48],"summary":"Official organizer page retrieved for review. Check the linked source for current requirements.",
            "tags":list(raw.get("tags",[]))[:10],"mode":mode,"provenance":provenance,"discovered_via":raw.get("discovered_via","direct approved organizer URL"),
            "deadline":deadline,"deadline_status":analyzed.get("deadline_status","UNKNOWN"),"source_deadline_status":analyzed.get("deadline_status","UNKNOWN"),
            "open_confirmed":analyzed.get("open_confirmed",False),"conflicts":conflicts,
            "eligibility":eligibility,"criteria":criteria,"eligibility_details":checks,
            "cost":analyzed.get("cost"),"funding":analyzed.get("funding"),"claims":claims,
            "sources":[{"url":u,"kind":kind,"observed_on":t,"provenance":provenance} for u,t in source_stamps.items()],"verified":any(c["field"]!="source excerpt" for c in claims),
            "fit":levels,"score":sum(levels.values()),"recommendation":recommendation,
            "recommendation_reason":"The official source reports a criterion the supplied profile does not meet." if recommendation=="NO GO" else "Read the official source and confirm all unresolved items before acting.",
            "risks":risks,"actions":["Open the linked organizer page and confirm the application window and timezone.","Verify eligibility, team requirements, funding terms, and all application or participation fees.","Record a local decision only after review."]}
