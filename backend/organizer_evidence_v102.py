"""Verified-date extensions that never trust a search preview or a model assertion."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import re

from .windows_v102 import application_windows
from .live_analysis import _DATES, _day
_PRIMARY="https://aicommunitydays.ai/hackathon/morocco"
_DETAILS="https://aicommunitydays.ai/hackathon"

def extend(raw, result, *, now=None):
    """Add deterministic evidence to admitted official documents and preserve conflicts."""
    now=now or datetime.now(timezone.utc)
    output={**result,"claims":list(result.get("claims",[]))}
    text=raw.get("text") or raw.get("source_text") or ""
    url=raw["url"]
    windows=application_windows(text,now)
    for w in windows:
        output["claims"].append({"field":"deadline","kind":"deadline","text":w["quote"],"url":url})
    dates={w["deadline"][:10] for w in windows}
    original=output.get("deadline")
    if original: dates.add(original[:10])
    precise={datetime.fromisoformat(w["deadline"]) for w in windows if w["exact_time"]}
    if original and "T" in original:
        dt=datetime.fromisoformat(original)
        if dt.tzinfo is not None: precise.add(dt)
    starts={w["start"] for w in windows if w.get("start")}
    opposing_window=output.get("deadline_status")=="EXPIRED" and any(w["status"]=="OPEN" for w in windows)
    if len(dates)>1 or len(precise)>1 or len(starts)>1 or opposing_window or output.get("deadline_status")=="CONFLICT":
        output.update(deadline=None,deadline_status="CONFLICT",open_confirmed=False)
        return output
    if windows:
        w=max(windows,key=lambda x:(x["exact_time"],x.get("start") is not None))
        # A bare deadline-only window can confirm expiration but never create a verified open status.
        if w.get("start") or w["status"]=="EXPIRED" or not original:
            output.update(deadline=original if original and "T" in original and not w["exact_time"] else w["deadline"],
                          deadline_status=w["status"],open_confirmed=w["status"]=="OPEN")
    companion=raw.get("companion")
    if url.rstrip("/")!=_PRIMARY or not isinstance(companion,dict) or companion.get("url")!=_DETAILS or not windows:
        return output
    # Corroboration is deliberately organizer-specific. Both URLs were read under actual source policy.
    body=companion.get("text","")
    editions=set(re.findall(r"\bAICD Global Hackathon (20\d\d)\b",text,re.I))
    other=set(re.findall(r"\bAICD Global Hackathon (20\d\d)\b",body,re.I))
    if len(editions)!=1 or editions!=other or not output.get("deadline"): return output
    lines=[x.strip() for x in body.splitlines() if x.strip()][:1100]
    for i, line in enumerate(lines):
        if line.casefold().rstrip(":") not in {"call for teams closes","team applications close"}: continue
        if i==0: continue
        prev=lines[i-1]
        match=_DATES.search(prev)
        clock=re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\s+Paris\b",prev,re.I)
        if not match or not clock: continue
        try:
            day=_day(match)
            t=datetime(day.year,day.month,day.day,int(clock[1]),int(clock[2]),tzinfo=ZoneInfo("Europe/Paris"))
        except (ValueError,StopIteration,ZoneInfoNotFoundError): continue
        quote=prev+" | "+line
        if day.isoformat()!=output["deadline"][:10] or (precise and t not in precise):
            output.update(deadline=None,deadline_status="CONFLICT",open_confirmed=False)
        else:
            output["deadline"]=t.isoformat()
            if t<=now:
                output.update(deadline_status="EXPIRED",open_confirmed=False)
        output["claims"].append({"field":"deadline","kind":"deadline","text":quote[:240],"url":_DETAILS})
        output["corroborated_source"]={"url":_DETAILS,"observed_on":companion.get("observed_on")}
        break
    if output.get("corroborated_source"):
        for line in lines:
            if re.search(r"\bno fee\b",line,re.I) and len(line)<=240:
                output["cost"]="No participation fee reported by organizer."
                output["claims"].append({"field":"cost","kind":"cost","text":line,"url":_DETAILS})
                break
    return output
