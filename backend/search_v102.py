"""Bounded, credential-free lead discovery. No result is evidence or fetched here."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timezone
from html import unescape
import json, os, re, time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

# All endpoints are documented public, no-account read APIs. Grants.gov search uses
# POST for its filter object but cannot apply, register, write data or create records.
ENDPOINTS={
    "github":"https://api.github.com/search/repositories",
    "grants.gov":"https://api.grants.gov/v1/api/search2",
    "hacker-news":"https://hn.algolia.com/api/v1/search",
    "tavily":"https://api.tavily.com/search",
}
LIMIT=480_000
TOPICS={"ai":"AI","technology":"technology","software":"software","education":"education","climate":"climate","robotics":"robotics","research":"research","opensource":"open source","fintech":"fintech","cybersecurity":"cybersecurity","morocco":"Morocco","africa":"Africa","remote":"remote","online":"online"}
CATEGORIES={"grant":"grant","hackathon":"hackathon","competition":"startup competition","accelerator":"accelerator","incubator":"incubator","conference":"technology conference","partnership":"startup partnership","investor":"startup investor","student":"student"}
ALIASES={"moroccan":"morocco","grants":"grant","hackathons":"hackathon","competitions":"competition","accelerators":"accelerator","incubators":"incubator","conferences":"conference","partnerships":"partnership","investors":"investor","students":"student","artificial":"ai"}
NAMESPACE=re.compile(r"^[a-zA-Z0-9_.-]{1,120}$")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

def _terms(text, tags):
    words=re.findall(r"[a-z0-9]+", text.lower().replace("open source","opensource"))
    extra=[]
    if isinstance(tags,(list,tuple,set)):
        for tag in list(tags)[:12]:
            if isinstance(tag,str): extra.extend(re.findall(r"[a-z]+",tag.lower()[:40]))
    result=list(dict.fromkeys(ALIASES.get(w,w) for w in words+extra))
    return [w for w in result if w in TOPICS or w in CATEGORIES or re.fullmatch(r"20[2-4][0-9]",w)]

def _tavily_key():
    # Operator must independently confirm free Researcher plan and no PAYG/auto overage.
    if os.environ.get("NEXORA_TAVILY_FREE_CONFIRMED")!="1": return None
    key=os.environ.get("NEXORA_TAVILY_API_KEY","").strip()
    return key if re.fullmatch(r"tvly-[A-Za-z0-9_-]{8,180}",key) else None

def _plan(terms):
    topics=[TOPICS[t] for t in terms if t in TOPICS and t not in ("morocco","africa","remote","online")]
    places=[TOPICS[t] for t in terms if t in ("morocco","africa","remote","online")]
    cats=[t for t in terms if t in CATEGORIES and t!="student"] or ["accelerator"]
    years=[t for t in terms if t.isdigit()]
    topic=topics[0] if topics else ""
    place=places[0] if places else ""
    year=years[0] if years else ""
    if "grant" in cats:
        # Geographic open eligibility is not implied by a result from a US registry.
        key="artificial intelligence" if topic=="AI" else (topic or "technology")
        yield "grants.gov",ENDPOINTS["grants.gov"],{"keyword":key,"rows":6,"oppStatuses":"posted|forecasted"}
    focus=next((x for x in cats if x!="grant"),cats[0])
    repo_query=" ".join(x for x in (topic,focus,"in:name,description","archived:false","fork:false","stars:>=1") if x)
    yield "github",ENDPOINTS["github"]+"?"+urlencode({"q":repo_query,"sort":"updated","order":"desc","per_page":6}),None
    # Run one general public story-index lookup. Avoid user query/account/profile text.
    web_topic=next((c for c in cats if c in ("accelerator","competition","conference","hackathon")),focus)
    web_query=" ".join(x for x in (topic,CATEGORIES[web_topic]) if x)
    yield "hacker-news",ENDPOINTS["hacker-news"]+"?"+urlencode({"query":web_query,"tags":"story","hitsPerPage":8}),None
    if _tavily_key():
        query=" ".join(x for x in (topic,CATEGORIES[web_topic],year,place,"official applications") if x)
        yield "tavily",ENDPOINTS["tavily"],{"query":query,"search_depth":"basic","max_results":6,
            "auto_parameters":False,"include_answer":False,"include_raw_content":False,"include_images":False}

def _transport(provider,url,payload,end):
    target=ENDPOINTS[provider]
    if url.split("?",1)[0]!=target:
        raise ValueError("Unexpected discovery API host or path.")
    if provider in {"grants.gov","tavily"} and (url!=target or not isinstance(payload,dict)):
        raise ValueError("Unexpected grant search request.")
    if provider not in {"grants.gov","tavily"} and payload is not None:
        raise ValueError("Expected read-only GET.")
    use_proxy=os.environ.get("NEXORA_USE_SYSTEM_HTTPS_PROXY")=="1"
    opener=build_opener(ProxyHandler(None if use_proxy else {}),NoRedirect())
    h={"Accept":"application/json","Accept-Encoding":"identity","User-Agent":"NEXORA-research/1.0.2"}
    if payload is not None: h["Content-Type"]="application/json"
    if provider=="tavily":
        key=_tavily_key()
        if not key or payload.get("search_depth")!="basic" or payload.get("auto_parameters") is not False or payload.get("include_answer") is not False or payload.get("include_raw_content") is not False or set(payload)!={"query","search_depth","max_results","auto_parameters","include_answer","include_raw_content","include_images"}:
            raise ValueError("Tavily search is not configured for basic-only free use.")
        h["Authorization"]="Bearer "+key
    if provider=="github": h.update({"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
    if time.monotonic()>=end: raise TimeoutError()
    q=Request(url,data=json.dumps(payload).encode("utf-8") if payload is not None else None,headers=h)
    with opener.open(q,timeout=max(0.1,min(5,end-time.monotonic()))) as response:
        if response.status!=200 or response.headers.get_content_type() not in ("application/json","application/vnd.github+json") or response.headers.get("Content-Encoding","identity").lower()!="identity":
            raise ValueError("Unexpected discovery response format.")
        data=bytearray()
        while time.monotonic()<end:
            chunk=response.read1(16_384)
            if not chunk: break
            data.extend(chunk)
            if len(data)>LIMIT: raise ValueError("Search response exceeds size limit.")
        else: raise TimeoutError()
    return json.loads(data)

def _safe_lead(raw):
    if not isinstance(raw,str) or len(raw)>520 or re.search(r"[\s\\\x00-\x1f\x7f]",raw): return None
    try:
        u=urlsplit(raw)
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443): return None
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}",u.hostname): return None
        return urlunsplit((u.scheme,u.netloc.lower(),u.path or "/",u.query,""))
    except ValueError:
        return None

def _plain(value,cap):
    if not isinstance(value,str): return ""
    return " ".join(re.sub(r"<[^>]{0,200}>"," ",unescape(value[:cap*3])).split())[:cap]

def _retrieve(provider,doc,stamp,fixture):
    if not isinstance(doc,dict): raise ValueError("Invalid search result envelope.")
    if provider=="github":
        rows=doc.get("items")
    elif provider=="grants.gov":
        if doc.get("errorcode") not in (0,"0",None) or not isinstance(doc.get("data"),dict):
            raise ValueError("Invalid grant search response.")
        rows=doc["data"].get("oppHits")
    elif provider=="tavily":
        rows=doc.get("results")
    else:
        rows=doc.get("hits")
    if not isinstance(rows,list): raise ValueError("Invalid search result list.")
    for item in rows[:12]:
        if not isinstance(item,dict): continue
        if provider=="github":
            repo=item.get("full_name")
            if not isinstance(repo,str) or len(repo.split("/"))!=2 or not all(NAMESPACE.fullmatch(p) and p not in {".",".."} for p in repo.split("/")): continue
            url=item.get("homepage") or ("https://github.com/"+repo)
            title=item.get("name") or repo
            snippet=item.get("description")
        elif provider=="grants.gov":
            ident=item.get("id")
            if not isinstance(ident,(int,str)) or not re.fullmatch(r"[0-9]{1,12}",str(ident)): continue
            url="https://www.grants.gov/search-results-detail/"+str(ident)
            title=item.get("title")
            snippet=item.get("agencyName")
        else:
            url=item.get("url")
            title=item.get("title")
            snippet="" # no user content beyond index title; no instructions and no dates here
        url=_safe_lead(url)
        title=_plain(title,150)
        if not url or not title: continue
        yield dict(url=url,title=title,snippet=_plain(snippet,180),provider=provider,retrieved_at=stamp,
            status="unverified lead",official=False,mode="fixture" if fixture else "live")

def search(query,tags=None,*,fetch=None,clock=None):
    """Search public lead indexes. Inject fetch(provider, URL, payload) in tests only."""
    if not isinstance(query,str) or not 1<=len(query.strip())<=500: raise ValueError("Query must contain 1–500 characters.")
    terms=_terms(query,tags)
    requests=list(_plan(terms))
    end=time.monotonic()+9
    stamp=(clock() if clock else datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    errors=[]; leads=[]; completed=0; seen=set(); providers=[]
    pool=ThreadPoolExecutor(max_workers=4)
    pending={}
    try:
        for provider,url,payload in requests:
            task=pool.submit(fetch,provider,url,payload) if fetch else pool.submit(_transport,provider,url,payload,end)
            pending[task]=provider
        done,_=wait(pending,timeout=max(0,end-time.monotonic()))
        for task,provider in pending.items():
            if task not in done:
                task.cancel(); errors.append(provider+" — search timed out."); continue
            try:
                result=list(_retrieve(provider,task.result(),stamp,fetch is not None))
                completed+=1; providers.append(provider)
            except HTTPError as ex:
                errors.append(provider+(" — rate limited; no automatic retries." if ex.code in (403,429) else " — search service unavailable or returned a redirect."))
                continue
            except (TimeoutError,OSError,ValueError,LookupError,TypeError):
                errors.append(provider+" — search unavailable or response could not be validated."); continue
            for row in result:
                u=urlsplit(row["url"])
                key=(u.hostname,u.path.rstrip("/"))
                if key in seen: continue
                seen.add(key); leads.append(row)
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
    return {"leads":leads[:16],"errors":errors,"providers":providers,"request_count":len(pending),
        "completed_count":completed,"mode":"fixture" if fetch else "live"}
