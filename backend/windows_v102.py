"""Extract bounded organizer application windows, not event or pitch dates."""
from datetime import date, datetime, timezone, timedelta
import re
import unicodedata

def _norm(s):
    return ''.join(x for x in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(x))
_MONTHS='jan january janvier janv feb february fevrier fevr mar march mars apr april avril avr may mai jun june juin jul july juillet juil aug august aout sep sept september septembre oct october octobre nov november novembre dec december decembre'.split()
_INDEX=[1]*4+[2]*4+[3]*3+[4]*4+[5]*2+[6]*3+[7]*4+[8]*3+[9]*4+[10]*3+[11]*3+[12]*3
_MM=dict(zip(_MONTHS,_INDEX))
_MONTH='(?:'+'|'.join(sorted(_MM,key=len,reverse=True))+')'
_DATE=re.compile(r'\b(?P<iso>20\d{2}-\d\d-\d\d)\b|\b(?P<day>\d{1,2})(?:er|st|nd|rd|th)?\s+(?P<month>'+_MONTH+r')\.?,?\s+(?P<year>20\d{2})\b')
_DOW=r'(?:(?:mon|tue|wed|thu|fri|sat|sun|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+)?'
_RANGE=re.compile(r'\s*(?:to|au|jusqu[’\x27]au|a|[–—-])\s*'+_DOW+r'$')
_HEAD=re.compile(r'^(?:\d+\.\s*)?(?:call for teams|applications?|registration|inscriptions?|candidatures?|appel (?:a|aux) candidatures?)\b')
_BAD=re.compile(r'\b(?:announced|announcement|results?|demo|kick-off|final|presentation|atelier|resultats?|selectionnes|jury)\b')
_CUTOFF=re.compile(r'\bau plus tard le\b')
_TZ=re.compile(r'\b(utc|gmt|cet|cest|paris|heure du maroc|heure locale du maroc)\b')
_CLOCK=re.compile(r'\b([01]?\d|2[0-3])(?::|h)([0-5]\d)\b')

def _date(m):
    if m['iso']: return date.fromisoformat(m['iso'])
    return date(int(m['year']),_MM[m['month']],int(m['day']))

def _deadline(d, tail):
    clock=_CLOCK.search(tail); zone=_TZ.search(tail)
    if not(clock and zone): return d.isoformat(), None
    z=zone[1]
    if z in {"paris","heure du maroc","heure locale du maroc"}:
        from zoneinfo import ZoneInfo
        try: tz=ZoneInfo("Europe/Paris" if z=="paris" else "Africa/Casablanca")
        except KeyError: return d.isoformat(),None
    else: tz=timezone(timedelta(hours={"utc":0,"gmt":0,"cet":1,"cest":2}[z]))
    x=datetime(d.year,d.month,d.day,int(clock[1]),int(clock[2]),tzinfo=tz)
    if x.utcoffset()!=x.replace(fold=1).utcoffset(): return d.isoformat(),None
    return x.isoformat(),x

def application_windows(text, now):
    """Returns a list of {start, deadline, status, quote, reason, exact_time}.

    Caller must authenticate source and handle multiple competing windows.
    Date-only bounds are deliberately inconclusive near either boundary.
    """
    if not isinstance(now,datetime) or now.tzinfo is None: raise ValueError("timezone-aware now required")
    current=now.astimezone(timezone.utc); lines=[s.strip() for s in text[:200000].splitlines() if s.strip()]
    out=[]
    for i,line in enumerate(lines):
        norm=_norm(line)
        if not _HEAD.match(norm) and not _CUTOFF.search(norm): continue
        if _BAD.search(norm): continue
        quote=(line+" "+lines[i+1]) if not _DATE.search(norm) and i+1<len(lines) else line
        entry=_norm(quote)
        if _BAD.search(entry): continue
        matches=list(_DATE.finditer(entry))
        start=None
        try:
            if len(matches)==2 and _RANGE.fullmatch(entry[matches[0].end():matches[1].start()]):
                start,end=map(_date,matches)
                if end<start: continue
            elif len(matches)==1 and _CUTOFF.search(entry): end=_date(matches[0])
            else: continue
            iso,point=_deadline(end,entry[matches[-1].end():])
        except ValueError: continue
        result="UNKNOWN"; reason="No verified opening date or exact boundary time."
        if (point and current>=point) or (point is None and (current.date()-end).days>1):
            result,reason="EXPIRED","The published closing boundary is past."
        elif start and (start-current.date()).days>1:
            result,reason="NOT_YET_OPEN","The published opening boundary is still ahead."
        elif start and (current.date()-start).days>1 and (point or (end-current.date()).days>1):
            result,reason="OPEN","The current date is inside the organizer's published application window."
        row={"start":start.isoformat() if start else None,"deadline":iso,"status":result,"quote":quote[:420],"reason":reason,"exact_time":bool(point)}
        if row not in out: out.append(row)
    return out
