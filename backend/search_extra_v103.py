"""Current public web leads from anonymous Tavily and the official Technopark agenda."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from html.parser import HTMLParser
import json, math, os, re, time, unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from .robots_v103 import Policy

SEARCH_URL="https://api.tavily.com/search"
TP_HOST="https://www.technopark.ma"
TP_AGENDA=TP_HOST+"/agenda/"
TP_ROBOTS=TP_HOST+"/robots.txt"
UA="NEXORA-public-research/1.0.3"
LIMIT=350_000
CITIES={"casablanca","agadir","essaouira","rabat","tanger"}
WORDS={
  "ai":"AI","technology":"technology","software":"software","data":"data","climate":"climate",
  "cybersecurity":"cybersecurity","fintech":"fintech","robotics":"robotics","health":"health",
  "healthcare":"healthcare","education":"education","university":"university","student":"students",
  "morocco":"Morocco","africa":"Africa","france":"France","europe":"Europe",
  "casablanca":"Casablanca","agadir":"Agadir","essaouira":"Essaouira","rabat":"Rabat",
  "tanger":"Tangier","marrakech":"Marrakech","fes":"Fes","online":"online","remote":"remote",
  "startup":"startup","hackathon":"hackathon","competition":"competition","conference":"conference",
  "event":"event","grant":"grant","accelerator":"accelerator","incubator":"incubator",
  "investment":"investment","funding":"funding","founder":"founder","partnership":"partnership",
  "internship":"internship","fellowship":"fellowship","workshop":"workshop","open-source":"open source",
}
TYPE={"startup","hackathon","competition","conference","event","grant","accelerator","incubator","investment","fellowship","workshop","internship","partnership","funding"}
ALIAS={"maroc":"morocco","moroccan":"morocco","marocain":"morocco","ia":"ai","artificial":"ai",
       "intelligence":"ai","tech":"technology","numerique":"technology","hackathons":"hackathon",
       "competitions":"competition","concours":"competition","conferences":"conference",
       "events":"event","evenements":"event","grant":"grant","grants":"grant","subvention":"grant",
       "subventions":"grant","accelerators":"accelerator","accelerateur":"accelerator","accelerateurs":"accelerator",
       "incubators":"incubator","incubateur":"incubator","startup":"startup","startups":"startup",
       "fondateur":"founder","founders":"founder","students":"student","etudiant":"student",
       "etudiants":"student","tangier":"tanger","workshops":"workshop","ateliers":"workshop"}
MONTH={name:i for i,name in enumerate((
    "janvier","fevrier","mars","avril","mai","juin","juillet","aout","septembre","octobre","novembre","decembre"),1)}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

class KeylessLimit(ValueError):
    pass

def _fold(s):
    return "".join(c for c in unicodedata.normalize("NFD",s.lower()) if not unicodedata.combining(c))

def _terms(query,tags):
    tokens=re.findall(r"[a-z0-9-]+",_fold(query).replace("open source","open-source"))
    if isinstance(tags,(tuple,list)):
        for tag in tags[:12]:
            if isinstance(tag,str): tokens.extend(re.findall(r"[a-z-]+",_fold(tag[:40])))
    t=list(dict.fromkeys(ALIAS.get(w,w) for w in tokens))
    return [w for w in t if w in WORDS or re.fullmatch(r"20[2-4]\d",w)]

def _query(terms):
    years=[w for w in terms if w.isdigit()]
    place=[w for w in terms if w in CITIES|{"morocco","africa","france","europe","marrakech","fes","online","remote"}]
    interests=[w for w in terms if w not in TYPE and w not in place and not w.isdigit()]
    kinds=[w for w in terms if w in TYPE]
    kinds=(kinds or ["startup","event"])[:3]
    keep=interests[:3]+kinds+place[:2]+years[:1]
    return " ".join([WORDS.get(w,w) for w in keep]+["official","applications"])

def _lead_url(x):
    if not isinstance(x,str) or len(x)>600 or re.search(r"[\s\\\x00-\x1f\x7f]",x): return None
    try:
        u=urlsplit(x)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (443,None):
            return None
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}",u.hostname): return None
        return urlunsplit((u.scheme,u.netloc.lower(),u.path or "/",u.query,""))
    except ValueError:
        return None

def _plain(v,cap):
    if not isinstance(v,str): return ""
    return " ".join(re.sub(r"<[^>]{0,200}>"," ",v[:cap*3]).split())[:cap]

def _json_or_text(response,content):
    mime=response.headers.get_content_type()
    if mime not in content or response.headers.get("Content-Encoding","identity").lower()!="identity":
        raise ValueError("Unrecognized representation")
    data=bytearray()
    end=time.monotonic()+5
    while time.monotonic()<end:
        chunk=response.read1(16384)
        if not chunk: break
        data.extend(chunk)
        if len(data)>LIMIT: raise ValueError("Oversize response")
    else: raise TimeoutError()
    return json.loads(data) if mime=="application/json" else data.decode("utf-8",errors="replace")

def _transport(provider, url, payload):
    opener=build_opener(ProxyHandler(None if os.environ.get("NEXORA_USE_SYSTEM_HTTPS_PROXY")=="1" else {}),NoRedirect())
    h={"User-Agent":UA,"Accept-Encoding":"identity"}
    if provider=="tavily-keyless" and url==SEARCH_URL and isinstance(payload,dict):
        # Hard-stop route is deliberately independent of all stored provider keys.
        h.update({"Accept":"application/json","Content-Type":"application/json",
                  "X-Tavily-Access-Mode":"keyless","X-Client-Source":"nexora-public-research"})
        with opener.open(Request(url,data=json.dumps(payload).encode("utf-8"),headers=h),timeout=5) as r:
            return _json_or_text(r,{"application/json"})
    if provider=="technopark" and payload is None and (url in {TP_ROBOTS,TP_AGENDA} or url in {TP_AGENDA+"?ville="+c for c in CITIES}):
        h["Accept"]="text/plain" if url==TP_ROBOTS else "text/html"
        with opener.open(Request(url,headers=h),timeout=5) as r:
            return _json_or_text(r,{"text/plain"} if url==TP_ROBOTS else {"text/html","application/xhtml+xml"})
    raise ValueError("Unknown public search endpoint")

class _Agenda(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.entries=[]; self.article=None;self.which=None;self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in {"script","style","template","iframe"}: self.hidden+=1
        if self.hidden: return
        if tag=="article": self.article={"p":[],"h3":[],"a":[]}
        if self.article is None: return
        if tag in {"p","h3"}:
            self.article[tag].append(""); self.which=tag
        if tag=="a": self.article["a"].append(dict(attrs).get("href"))
    def handle_endtag(self,tag):
        if tag in {"script","style","template","iframe"}: self.hidden=max(0,self.hidden-1)
        if self.hidden: return
        if tag==self.which: self.which=None
        if tag=="article" and self.article is not None:
            if len(self.entries)<45: self.entries.append(self.article)
            self.article=None
    def handle_data(self,txt):
        if self.article is not None and self.which and not self.hidden:
            parts=self.article[self.which]
            if len(parts[-1])<750: parts[-1]+=" "+txt[:750]

def _date(value):
    m=re.search(r"\b(\d{1,2})\s+([a-z]+)\s+(20\d\d)\b",_fold(value))
    if m and m.group(2) in MONTH:
        try: return datetime(int(m.group(3)), MONTH[m.group(2)], int(m.group(1))).date()
        except ValueError: return None
    return None

def _row(url,title,snippet,provider,ago,fixture):
    return {"url":url,"title":title,"snippet":snippet,"provider":provider,"retrieved_at":ago.isoformat(),"official":False,
            "status":"unverified lead","mode":"fixture" if fixture else "live"}

def _tavily(terms,raw,now,fixture):
    payload={"query":_query(terms),"search_depth":"basic","max_results":8,
             "auto_parameters":False,"include_answer":False,"include_raw_content":False,"include_images":False}
    d=raw("tavily-keyless",SEARCH_URL,payload)
    if isinstance(d,dict) and isinstance(d.get("error"),dict): raise KeylessLimit()
    if not isinstance(d,dict) or not isinstance(d.get("results"),list): raise ValueError("Invalid search result format")
    out=[]
    years={int(t) for t in terms if t.isdigit()}
    for item in d["results"][:12]:
        if not isinstance(item,dict): continue
        url=_lead_url(item.get("url"))
        title=_plain(item.get("title"),180)
        if not url or not title: continue
        # A result URL explicitly naming the wrong edition is noise, not evidence of closure.
        path_years={int(y) for y in re.findall(r"(?<!\d)20[2-4]\d(?!\d)",urlsplit(url).path)}
        if years and path_years and not (path_years & years): continue
        out.append(_row(url,title,_plain(item.get("content"),180),"tavily-keyless",now,fixture))
    return out

def _technopark(terms,raw,now,fixture,active_only):
    city=next((c for c in terms if c in CITIES),None)
    request=TP_AGENDA+("?"+urlencode({"ville":city}) if city else "")
    robots=raw("technopark",TP_ROBOTS,None)
    if not isinstance(robots,str) or len(robots)>LIMIT: raise ValueError()
    policy=Policy(robots)
    if not policy.can_fetch(UA,request): raise ValueError()
    page=raw("technopark",request,None)
    if not isinstance(page,str) or len(page)>LIMIT: raise ValueError()
    p=_Agenda(); p.feed(page); p.close()
    if not p.entries: raise ValueError("Unknown organizer agenda format")
    years={int(t) for t in terms if t.isdigit()}
    out=[]
    for item in p.entries:
        title=_plain(" ".join(item["h3"]),160)
        if not title or not item["a"]: continue
        url=next((u for rawurl in item["a"] if (u:=_lead_url(rawurl)) and
                  re.fullmatch(r"https://www\.technopark\.ma/[a-z0-9][a-z0-9-]{2,180}/",u)),None)
        if not url or url==TP_AGENDA: continue
        date=_date(item["p"][0]) if item["p"] else None
        if date and ((active_only and date<now.date()) or (years and date.year not in years)): continue
        if years and not date: continue
        descr=_plain(item["p"][-1] if len(item["p"])>1 else "",160)
        row=_row(url,title,descr,"technopark",now,fixture)
        row.update(organizer_index=request, published_event_date=date.isoformat() if date else None)
        words=set(_terms(title+" "+descr,[])); rank=len(words&set(terms))
        out.append((rank,row))
    return [r for _,r in sorted(out,key=lambda pair:pair[0],reverse=True)[:5]]

def search_extra(query,tags=None,*,fetch=None,clock=None):
    """Return unverified leads only. fetch(provider,url,payload) is fixture-only."""
    if not isinstance(query,str) or not 1<=len(query.strip())<=500: raise ValueError("Invalid research text")
    now=clock() if clock else datetime.now(timezone.utc)
    if now.tzinfo is None: raise ValueError("Expected an aware clock")
    terms=_terms(query,tags); wants_morocco=bool(set(terms)&(CITIES|{"morocco","marrakech","fes"}))
    active_only=bool(re.search(r"\b(open|active|upcoming|future|ouvert|prochain|a venir)\b",_fold(query)))
    raw=fetch or _transport
    fixture=fetch is not None
    pool=ThreadPoolExecutor(max_workers=2)
    tasks={}; output=[]; errors=[]; providers=[]
    try:
        tasks[pool.submit(_tavily,terms,raw,now,fixture)]="tavily-keyless"
        if wants_morocco:
            tasks[pool.submit(_technopark,terms,raw,now,fixture,active_only)]="technopark"
        done,_=wait(tasks,timeout=10)
        for task,name in tasks.items():
            if task not in done:
                task.cancel(); errors.append(name+" — timeout, no fallback."); continue
            try: rows=task.result()
            except KeylessLimit:
                errors.append(name+" — free usage limit; no paid fallback."); continue
            except HTTPError as exc:
                errors.append(name+(" — free usage limit or access restriction; no paid fallback." if exc.code in (403,429,432,433,434) else " — service unavailable or redirected."))
                continue
            except (TypeError,ValueError,OSError,TimeoutError,LookupError):
                errors.append(name+" — public search unavailable or response not validated."); continue
            providers.append(name); output.extend(rows)
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
    seen=set(); leads=[]
    for row in output:
        u=urlsplit(row["url"]); path=u.path.rstrip("/")
        key=(u.hostname,"" if u.hostname.endswith(".devpost.com") and path in {"","/rules"} else path)
        if key in seen: continue
        seen.add(key); leads.append(row)
    return {"leads":leads[:13],"errors":errors,"providers":providers,"request_count":len(tasks),
            "completed_count":len(providers),"mode":"fixture" if fixture else "live"}
