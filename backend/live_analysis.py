"""Conservative extraction from the supplied source text; no network or model."""
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import re

_MONTHS = "January February March April May June July August September October November December".split()
_MONTH = "|".join(_MONTHS) + "|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
_DATES = re.compile(r"\b(\d{4})-(\d\d)-(\d\d)\b|\b(?:(\d{1,2})(?:\s*(?:st|nd|rd|th))?\s+(" + _MONTH + r")|(" + _MONTH + r")\s+(\d{1,2})(?:st|nd|rd|th)?),?\s+(\d{4})\b", re.I)
_SIGNAL = re.compile(r'\b(deadline|applications?\s+(?:close|closes|closed|due)|(?:apply|submit|register)(?:\s+\w+){0,4}\s+by|closing date)\b',re.I)
_OPEN = re.compile(r'\b(?:applications?\s+(?:are\s+)?(?:now\s+)?open\b(?!\s+(?:on|from|until|in|to)\b)|(?:(?:is|are) (?:currently |now )?accepting|now accepting|currently accepting) applications)\b',re.I)
_CLOSED = re.compile(r'\b(?:applications?\s+(?:are\s+|have\s+)?(?:now\s+)?closed|(?:application|submission) window has closed|no longer accepting applications)\b',re.I)
_CLOCK = re.compile(r'\b(\d{1,2})(?::(\d\d))?\s*(a\.?m\.?|p\.?m\.?)\b|\b(\d{1,2}):(\d\d)\b',re.I)
_ZONE = [(r'\b(Geneva|Zurich|Swiss) (?:local )?time\b','Europe/Zurich'),(r'\b(?:Pacific Time|PT)\b','America/Los_Angeles'),(r'\b(?:Eastern Time|ET)\b','America/New_York'),(r'\b(?:UTC|GMT)\b','UTC')]
_OFFSETS = [("CET", "+01:00"),("CEST","+02:00"),("PST","-08:00"),("PDT","-07:00"),("EST","-05:00"),("EDT","-04:00")]

def _day(m):
    if m[1]: return date(int(m[1]),int(m[2]),int(m[3]))
    mon=next(i for i,x in enumerate(_MONTHS,1) if x[:3].lower()==(m[5] or m[6])[:3].lower())
    return date(int(m[8]),mon,int(m[4] or m[7]))

def _instant(d, tail):
    clock=_CLOCK.search(tail)
    if not clock: return d.isoformat(), None
    hour=int(clock[1] or clock[4]); minute=int(clock[2] or clock[5] or 0)
    if clock[3]:
        if not 1<=hour<=12: raise ValueError("invalid hour")
        hour=hour%12+12*clock[3].lower().startswith("p")
    base=datetime(d.year,d.month,d.day,hour,minute)
    offset=re.search(r'(?<!\d)([+-]\d\d:\d\d)\b',tail)
    if offset:
        point=datetime.fromisoformat(base.isoformat()+offset[1]); return point.isoformat(),point
    names=[name for pat,name in _ZONE if re.search(pat,tail,re.I)]
    if len(names)==1:
        try: point=base.replace(tzinfo=ZoneInfo(names[0]))
        except ZoneInfoNotFoundError: return d.isoformat(),None
        if point.utcoffset()!=point.replace(fold=1).utcoffset(): return d.isoformat(),None
        return point.isoformat(),point
    for token,code in _OFFSETS:
        if re.search(r'\b'+token+r'\b',tail):
            point=datetime.fromisoformat(base.isoformat()+code); return point.isoformat(),point
    return d.isoformat(),None

def analyze_document(document, *, now=None, country="Morocco", profile=None, year=2027):
    now=now or datetime.now(timezone.utc)
    if not isinstance(now,datetime) or now.tzinfo is None:
        raise ValueError("now must be a timezone-aware datetime")
    now=now.astimezone(timezone.utc); profile=profile or {}; country=profile.get("country") or country
    text=str(document.get("text") or document.get("source_text") or "")[:200000]
    url=str(document.get("url") or document.get("source_url") or next(iter(document.get("sources") or []),""))
    official=document.get("official", document.get("is_official", False)) is True
    lines=[s.strip() for s in re.split(r'\n+|(?<=[.!?])\s+(?=[A-Z])',text) if s.strip()]
    hits=[]; opened=[]; closed=[]
    def ev(s): return {"url":url,"quote":s[:380]}
    for index,s in enumerate(lines):
        if _OPEN.search(s): opened.append(ev(s))
        if _CLOSED.search(s): closed.append(ev(s))
        mark=_SIGNAL.search(s)
        if not mark: continue
        found=list(_DATES.finditer(s))
        original=s
        if not found and index>0:
            nearby=[x for x in lines[max(0,index-4):index] if _OPEN.search(x)]
            previous=nearby[-1] if nearby else ""
            # Require one explicit year in the nearby open call declaration for this batch.
            batch_years={y for x in nearby for y in re.findall(r"\b(20\d\d)\s+(?:batch|cohort|edition)\b",x,re.I)}
            surrounding=re.search(r"\b(20\d\d)\s+(?:batch|cohort|edition)\b",previous,re.I) if len(batch_years)==1 else None
            implicit=re.search(r"\b(?:"+_MONTH+r")\s+\d{1,2}(?:st|nd|rd|th)?\b(?!\s*,?\s*20\d\d)",s[mark.start():],re.I)
            if surrounding and implicit:
                stop=mark.start()+implicit.end()
                s=s[:stop]+", "+surrounding[1]+s[stop:]
                found=list(_DATES.finditer(s))
                original=previous+" | "+original
        for i,m in enumerate(found):
            if m.start()<mark.end() and (m.end()<max(0,mark.start()-22) or re.search(r'\b(?:event|starts?|opens?|begins?)\b',s[max(0,m.start()-25):m.start()],re.I)): continue
            tail=s[m.end() : min(m.end()+80,found[i+1].start() if i+1<len(found) else len(s))]
            try:
                d=_day(m); iso,point=_instant(d,tail)
            except (ValueError,StopIteration,KeyError): continue
            hits.append((d,iso,point,ev(original)))
    evidence=[x[3] for x in hits]+opened+closed
    candidates={x[0] for x in hits}
    points={x[2] for x in hits if x[2] is not None}
    chosen=next((x for x in hits if x[2] is not None), hits[0] if hits else None)
    status="UNKNOWN"; deadline=None
    if not official or not url.startswith("https://"): pass
    elif len(candidates)>1 or len(points)>1 or (opened and closed): status="CONFLICT"
    elif chosen:
        d,deadline,point,_=chosen
        if closed or (point is not None and point<=now) or (point is None and (now.date()-d).days>1): status="EXPIRED"
        elif year is not None and d.year!=year: status="WRONG_YEAR"
        elif opened and (point is not None or (d-now.date()).days>1): status="OPEN"
    elif closed: status="EXPIRED"
    details={k:{"status":"Unknown","evidence":[]} for k in ("country","student","company","team","cost")}
    cost=None
    funding=None
    def record(k,status,s):
        old=details[k]
        if old["evidence"] and old["status"]!=status: status="Unknown"
        details[k]={"status":status,"evidence":old["evidence"]+[ev(s)]}
    if official and url.startswith("https://"):
        for s in lines:
            if re.search(r'\b(?:open to|applicants? (?:may|can) be from|eligible regardless of)\b.{0,50}\b(?:all countries|worldwide|any nationality|any country)\b',s,re.I):
                record("country","Met",s)
            elif re.search(r'\b(?:must be|only|restricted to)\b.{0,50}\b(?:EU citizens|EU nationals|European Union citizens)\b',s,re.I):
                c=str(country).strip().casefold()
                record("country","Not met" if c in {"morocco","maroc","المغرب"} else "Unknown",s)
            elif re.search(r'\b(?:must be|only)\b.{0,55}\b(?:residents?|citizens?|nationals?)\b',s,re.I):
                record("country","Unknown",s)
            if re.search(r'\b(?:must be|requires?|only)\b.{0,60}\b(?:student|students|enrolled|enrolment|enrollment)\b',s,re.I):
                record("student", {True:"Met",False:"Not met"}.get(profile.get("student"),"Unknown"),s)
            min_sem=re.search(r'\b(?:at least|minimum of)\s+(\d{1,2}|six|four|three|two)\s+(?:academic\s+)?semesters\b',s,re.I)
            if min_sem:
                val=min_sem[1].lower(); minimum=int(val) if val.isdigit() else {"six":6,"four":4,"three":3,"two":2}[val]
                actual=profile.get("semesters")
                v="Met" if type(actual) is int and actual>=minimum else "Not met" if type(actual) is int else "Unknown"
                if v=="Not met":
                    details["student"]={"status":v,"evidence":details["student"]["evidence"]+[ev(s)]}
                else: record("student",v,s)
            if re.search(r'\b(?:must be|requires?|only)\b.{0,70}\b(?:registered|incorporated|company|startups)\b',s,re.I): record("company","Unknown",s)
            if re.search(r'\b(?:teams? (?:must|of)|(?:at least|minimum of)\s+\w+\s+(?:members|founders)|individual applicants only)\b',s,re.I): record("team","Unknown",s)
            if re.search(r'\b(?:prize|funding|scholarship|stipend|grant award|investment)\b',s,re.I) and re.search(r'[$€£]|\b(?:USD|EUR|CHF|MAD|GBP|equity|dilution|non.dilutive)\b',s,re.I):
                funding=s[:380]
            if re.search(r'\b(?:no (?:application |participation |registration )?fee|(?:application|participation|registration) is free|free to apply)\b',s,re.I):
                cost=s[:380];record("cost","Met",s)
            elif re.search(r'\b(?:application|registration|participation|entry|program(?:me)?) fee\b',s,re.I): 
                cost=s[:380]
                positive=bool(re.search(r'(?:[$€£]|\b(?:MAD|USD|EUR|CHF|GBP)\s*)[1-9]\d*|\b[1-9]\d*\s*(?:MAD|USD|EUR|CHF|GBP)\b',s,re.I))
                record("cost","Not met" if profile.get("budget")==0 and positive else "Unknown",s)
    flags=[v["status"] for v in details.values()]
    eligibility="Not eligible" if "Not met" in flags else "Likely eligible" if all(x=="Met" for x in flags) else "Needs review"
    claims=[{"kind":"deadline","field":"deadline","text":e["quote"],"url":e["url"]} for e in evidence] if official else []
    for k,value in details.items():
        claims += [{"kind":k,"field":k,"text":v["quote"],"url":v["url"]} for v in value["evidence"]]
    if funding and official:
        claims.append({"kind":"funding","field":"funding","text":funding,"url":url})
    return {"deadline":deadline,"deadline_status":status,"deadline_evidence":evidence,"eligibility":eligibility,
            "eligibility_details":details,"claims":claims,"cost":cost,"funding":funding,"open_confirmed":status=="OPEN"}
