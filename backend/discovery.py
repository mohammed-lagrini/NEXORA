"""Bounded, read-only opportunity discovery from official public organiser pages."""
import concurrent.futures as futures
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import re
import os
import socket
import time
from urllib.parse import urljoin, urlsplit
from .robots_v103 import fresh as fresh_policy, remember as remember_policy
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request, ProxyHandler, getproxies, proxy_bypass
from .network import PinnedHTTPS, public_address
from .catalog import ALLOWED
from .incident_v102 import SourceFailure, classify_failure

# (index URL, category, topic hints, sanctioned child-path pattern, result index itself?)
DIRECTORIES = (
    ("https://aicommunitydays.ai/hackathon/africa", "Hackathon", "morocco maroc maghreb ai hackathon africa app agent", r"/hackathon/(?:africa|morocco)/?", False),
    ("https://aicommunitydays.ai/hackathon", "Hackathon", "morocco maroc africa ai hackathon app agent global", r"/hackathon/(?:africa|morocco)/?", False),
    ("https://aicommunitydays.ai/events/aicd-global-hackathon-2027", "Hackathon", "morocco maroc africa ai hackathon app agent official event", r"/events/aicd-global-hackathon-20[0-9]{2}/?", False),
    ("https://aisec.uca.ma/", "Hackathon", "morocco maroc dakhla ai hackathon national university official", r"/hackathon/(?:index\.html)?", False),
    ("https://aisec.uca.ma/hackathon/index.html", "Hackathon", "morocco maroc dakhla ai hackathon national competition students", r"/hackathon/(?:index\.html)?", True),
    ("https://alliance-access.com/ai-fintech-hackathon", "Hackathon", "morocco maroc el jadida ai fintech hackathon", r"/ai-fintech-hackathon/?", True),
    ("https://www.technopark.ma/agenda/", "Program", "morocco maroc casablanca rabat technology hackathon ai technology workshops entrepreneurship", r"/(?!agenda(?:/|$)|wp-|admin|login|logout|signup|register|checkout|contact|account|api)[a-z0-9][a-z0-9-]{2,180}/", False),
    ("https://data.gov.ma/index.php/fr/actualites", "Hackathon", "morocco maroc rabat open data public hackathon", r"/index\.php/fr/actualites/[a-z0-9-]*hackathon[a-z0-9-]*/?", False),
    ("https://solve.mit.edu/challenges", "Startup competition", "ai technology grants funding innovation impact global education health climate", r"(?:/index\.php)?/challenges/(?!faq(?:/|$))[a-z0-9-]+/?", False),
    ("https://nlnet.nl/propose/", "Grant", "technology grants funding nonprofit internet privacy open source global software", r"/(?:thema/[a-z0-9-]+|fund/[a-z0-9-]+)/?", True),
    ("https://www.techstars.com/accelerators", "Accelerator", "startup mentor accelerator investor funding founders technology innovation", r"/accelerators/[a-z0-9-]+/?", False),
    ("https://startup.google.com/programs/accelerator/", "Accelerator", "ai technology startup developer africa funding mentorship founders", r"/programs/accelerator/[a-z0-9-]+/?", False),
    ("https://startup.google.com/programs/", "Program", "ai technology conference partner partnership mentorship startup incubator technology", r"/programs/[a-z0-9-]+/?", False),
    ("https://www.ycombinator.com/apply/", "Accelerator", "technology startup founders investor ai funding accelerator global", r"/apply/?", True),
    ("https://ghw.mlh.com/", "Hackathon", "ai technology developer hackathon student coding global online", r"/(?:events?/)?[a-z0-9]+(?:-[a-z0-9]+)+/?", True),
    ("https://imaginecup.microsoft.com/en-us", "Startup competition", "ai startup innovation technology student hackathon competition global", r"/en-us/(?:competition|imaginecup)/?", True),
    ("https://www.techstars.com/founder-catalyst", "Incubator", "technology startup founder incubator preaccelerator mentorship", r"/founder-catalyst/[a-z0-9-]+/?", True),
)

MAX_INDEX, MAX_DETAILS, LIMIT = 8, 8, 750_000
RESEARCH_SECONDS = 28
UA = "NEXORA Evidence Reader/1.0"
HIDDEN = {"head", "style", "script", "noscript", "svg", "template", "iframe", "footer", "nav"}
BLOCK = {"p", "li", "div", "dd", "dt", "td", "tr", "article", "section", "span", "time", "br", "h1", "h2", "h3", "h4", "h5"}
TEXT_RE = re.compile(r"deadline|cutoff|last date|applications? (?:close|open|fee)|submission|eligible|eligibility|must be|required|students?|countries|registration|incorporat|fees?|\bcost\b|scholarship|awards?|funding|investment|teams?|equity|free|no charge", re.I)
STOP = set("to for of the a an find open available with and in 2027 2026 global worldwide candidates must applicant applications source official programs programme program research".split())
SYN = {"grants":"grant", "investors":"investor", "competitions":"competition", "hackathons":"hackathon", "accelerators":"accelerator", "incubators":"incubator", "conferences":"conference", "partnerships":"partnership", "students":"student", "founders":"founder", "maroc":"morocco", "moroccan":"morocco"}
TYPES = {
    "Hackathon": {"hackathon"},
    "Startup competition": {"competition","challenge","hackathon"},
    "Grant": {"grant","funding","scholarship"},
    "Accelerator": {"accelerator","incubator","investor","funding"},
    "Incubator": {"incubator","accelerator","startup"},
    "Program": {"partnership","conference","mentorship","program","incubator","event","workshop"},
}
HOSTS = {urlsplit(row[0]).hostname for row in DIRECTORIES}|{urlsplit(u).hostname for u in ALLOWED}
_DIRECT_EXTRAS={"https://aicommunitydays.ai/cfp/aicd-global-hackathon-2027",
                "https://data.gov.ma/fr/candidate","https://www.technopark.ma/agenda/"}

def operator_urls():
    # The local operator can add exact HTTPS URLs (no wildcards). Never changed by a browser request.
    return {v.strip() for v in os.environ.get("NEXORA_REVIEWED_SOURCE_URLS","")[:3500].split(",")[:12] if v.strip()}

def words(value):
    return {SYN.get(w,w) for w in re.findall(r"[a-z0-9]+", value.lower()[:1000]) if len(w)>1 and w not in STOP}

def safe_url(value, *, robots=False):
    if not isinstance(value,str) or not value.isascii() or len(value)>240 or any(ord(c)<33 or ord(c)==127 for c in value):
        raise ValueError("Source URL outside trusted organiser scope.")
    try:
        p=urlsplit(value)
        host=p.hostname
        allowed_hosts=HOSTS|{urlsplit(u).hostname for u in _DIRECT_EXTRAS|operator_urls()}
        if (p.scheme!="https" or host not in allowed_hosts or not host or "." not in host
                or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+",host) or not re.search(r"[a-z]",host)
                or not host.rsplit(".",1)[-1].isalpha() or host.endswith((".localhost",".local",".internal",".test",".invalid")) or p.netloc!=host or p.query or p.fragment
                or "\\" in value or "%" in value or "//" in p.path or any(x in {".",".."} for x in p.path.split("/"))):
            raise ValueError
    except ValueError:
        raise ValueError("Source URL outside trusted organiser scope.") from None
    if robots and p.path=="/robots.txt": return value
    if value in ALLOWED or value in _DIRECT_EXTRAS or value in operator_urls(): return value
    for entry,_,_,rule,_ in DIRECTORIES:
        if value==entry or (urlsplit(entry).hostname==host and re.fullmatch(rule,p.path)):
            return value
    raise ValueError("Source URL outside trusted organiser scope.")

class OrganizerPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden=[]; self.block=[]; self.lines=[]; self.links=[]; self.href=None
        self.anchor=[]; self.title=[]; self.heading=0; self.capture=False
    def flush(self):
        x=" ".join(" ".join(self.block).split())
        if x and len(self.lines)<1100: self.lines.append(x[:1200])
        self.block.clear()
    def handle_starttag(self,tag,attrs):
        if tag=="title": self.capture=True
        if tag in HIDDEN:
            self.flush(); self.hidden.append(tag)
        if self.hidden: return
        if tag in BLOCK: self.flush()
        if tag=="h1": self.heading+=1
        if tag=="a":
            self.href=dict(attrs).get("href")
            self.anchor=[]
    def handle_endtag(self,tag):
        if tag=="title": self.capture=False
        if self.hidden:
            if self.hidden[-1]==tag: self.hidden.pop()
            return
        if tag in BLOCK: self.flush()
        if tag=="h1": self.heading=max(self.heading-1,0)
        if tag=="a" and self.href:
            if len(self.links)<450: self.links.append((self.href," ".join(" ".join(self.anchor).split())[:180]))
            self.href=None
    def handle_data(self,data):
        x=" ".join(data.split())
        if not x: return
        if (self.capture or self.heading) and sum(map(len,self.title))<200:
            if self.heading and self.capture is False and self.title[:1] and self.title[0]=="__htmltitle__":
                self.title.clear()
            if self.capture and not self.title: self.title.append("__htmltitle__")
            self.title.append(x[:160])
        if self.hidden: return
        if len(self.block)<35: self.block.append(x[:1200])
        if self.href and len(self.anchor)<20: self.anchor.append(x[:180])
    def close(self):
        super().close(); self.flush()

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _managed_proxy(url,end):
    """Explicit operator trust of the environment HTTPS proxy; still HTTPS and strictly scoped."""
    safe_url(url,robots=True)
    cfg=getproxies().get("https")
    if not cfg or proxy_bypass(urlsplit(url).hostname):
        raise OSError("No operator HTTPS proxy is configured for the approved host.")
    # The configured trusted proxy performs DNS/IP policy. Browser inputs can never set a proxy.
    request=Request(url,headers={"Accept":"text/html, text/plain","Accept-Encoding":"identity","User-Agent":UA},method="GET")
    reader=build_opener(ProxyHandler({"https":cfg}),_NoRedirect())
    try:
        response=reader.open(request,timeout=min(5,max(.15,end-time.monotonic())))
    except HTTPError as e:
        if url.endswith("/robots.txt") and e.code in {404,410}: return ""
        raise SourceFailure("HTTP_"+str(e.code)) from None
    with response:
        if response.status!=200 or response.geturl()!=url:
            raise SourceFailure("REDIRECT_NOT_FOLLOWED")
        if response.headers.get_content_type() not in {"text/html","text/plain","application/xhtml+xml"} or response.headers.get("Content-Encoding","identity").lower()!="identity":
            raise SourceFailure("UNSUPPORTED_CONTENT")
        data=bytearray()
        while time.monotonic()<end:
            part=response.read1(16_384)
            if not part: break
            data.extend(part)
            if len(data)>LIMIT: raise ValueError("Organizer response exceeds size limit.")
        else: raise TimeoutError("Research time budget reached.")
        return data.decode("utf-8",errors="replace")


def _network(url, end):
    url=safe_url(url,robots=True)
    if os.environ.get("NEXORA_USE_SYSTEM_HTTPS_PROXY")=="1":
        return _managed_proxy(url,end)
    p=urlsplit(url)
    ips=list(dict.fromkeys(x[4][0] for x in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)))
    if not ips or not all(map(public_address,ips)):
        raise ValueError("Organizer DNS did not resolve exclusively to public addresses.")
    if time.monotonic()>=end: raise TimeoutError("Research time budget reached.")
    # DNS address is pinned; original hostname is used only for HTTP Host/SNI/certificate verification.
    # IPv4 first, then a different family/address on a connection failure only.
    ips=sorted(ips,key=lambda ip:(":" in ip))
    last=None
    for ip in ips[:3]:
        conn=PinnedHTTPS(p.hostname,ip)
        conn.timeout=min(3,max(.15,end-time.monotonic()))
        try:
            conn.connect()
        except ssl.SSLError:
            conn.close()
            raise
        except OSError as error:
            last=error
            conn.close()
            if time.monotonic()>=end: break
            continue
        try:
            conn.request("GET",p.path or "/",headers={"Accept":"text/html, text/plain","Accept-Encoding":"identity","User-Agent":UA})
            resp=conn.getresponse()
            if p.path=="/robots.txt" and resp.status in {404,410}: return ""
            if resp.status!=200: raise SourceFailure("HTTP_"+str(resp.status))
            if resp.headers.get_content_type() not in {"text/html","text/plain","application/xhtml+xml"} or resp.getheader("Content-Encoding","identity").lower()!="identity":
                raise SourceFailure("UNSUPPORTED_CONTENT")
            data=bytearray()
            while time.monotonic()<end:
                part=resp.read1(16_384)
                if not part: break
                data.extend(part)
                if len(data)>LIMIT: raise SourceFailure("RESPONSE_LIMIT")
            else: raise TimeoutError()
            return data.decode("utf-8",errors="replace")
        finally:
            conn.close()
    if last: raise last
    raise TimeoutError()


def _network_with_retry(url, end):
    """One bounded retry for transient transport loss, never for robots/policy or TLS denial."""
    try:
        return _network(url,end)
    except Exception as issue:
        code=classify_failure(issue)
        if code not in {"CONNECTION_TIMEOUT","NETWORK_FAILED","HTTP_502","HTTP_503","HTTP_504"} or time.monotonic()+2>=end:
            raise
        time.sleep(0.16)
        return _network(url,end)


def _parser(text):
    if not isinstance(text,str) or len(text)>LIMIT: raise ValueError("Organizer page exceeds parser limit.")
    p=OrganizerPage(); p.feed(text); p.close()
    return p

def _links(index,page,rule):
    host=urlsplit(index).hostname
    for target,label in page.links:
        # Discard authority overrides, queries, fragments, paths outside reviewed namespaces.
        if not isinstance(target,str) or "#" in target or "?" in target or "\\" in target: continue
        try:
            u=safe_url(urljoin(index,target))
            x=urlsplit(u)
        except (TypeError,ValueError):
            continue
        if x.hostname==host and re.fullmatch(rule,x.path) and u!=index:
            yield u,label

def _key(url):
    return re.sub(r"/index\.php/","/",url).rstrip("/")

def _stamp(clock):
    value=clock() if clock else datetime.now(timezone.utc)
    if value.tzinfo is None: raise ValueError("Clock requires an aware UTC timestamp.")
    return value.astimezone(timezone.utc).isoformat()

def _row(url,category,page,hint,stamp):
    title=" ".join(x for x in page.title if x!="__htmltitle__").strip()[:180] or hint.strip()[:180]
    title=re.sub(r"\s+Twitter Facebook Instagram LinkedIn(?: YouTube)?$", "", title)
    if url.rstrip("/").endswith("/hackathon/morocco") and urlsplit(url).hostname=="aicommunitydays.ai":
        edition=re.search(r"\bAICD Global Hackathon 20\d\d\b"," ".join(page.lines))
        if edition: title=edition[0]+" — "+title
    if not title or len(" ".join(page.lines))<45: raise ValueError("No usable visible organiser content.")
    lines=list(dict.fromkeys(page.lines))
    picked=[line[:230] for line in lines if TEXT_RE.search(line)][:14]
    provenance="Live official organizer page"
    source={"url":url,"kind":"official organizer","observed_on":stamp,"provenance":provenance}
    claims=[dict(source,field="source excerpt",text=line) for line in picked]
    return dict(id="live-"+sha256(_key(url).encode()).hexdigest()[:20],url=url,official=True,title=title,category=category,
        summary=(picked[0] if picked else title),deadline=None,funding=None,cost=None,eligibility="Needs review",
        criteria=[],requires_student=None,min_semesters=None, verified=False, score=0,
        fit={"relevance":0,"eligibility":0,"evidence":0,"budget_and_logistics":0},
        tags=sorted(words(title+" "+category)),recommendation="VERIFY",
        recommendation_reason="Review published requirements, date and budget before acting.",
        risks=["Application window, eligibility and costs require evidence review."],
        unknowns=["deadline","eligibility","funding","cost"],
        actions=["Read the official organiser source.","Confirm the deadline, mandatory eligibility and total costs."],
        mode="live",provenance=provenance,retrieved_at=stamp,sources=[source],claims=claims,
        source_text="\n".join(lines)[:18_000])

def discover(query, tags=None, *, fetch=None, clock=None, searcher=None):
    """Query-rank an official bounded directory subset. No historical fallback.

    Organizers get public GETs only. Search APIs get dictionary-selected public search terms, not the user's raw query or profile.
    Production uses pinned, no-redirect HTTPS; tests inject a controlled fetch.
    sources counts successfully fetched index/detail documents, not robots.txt.
    verified_count measures verified factual claims: always zero until a caller verifies excerpts.
    """
    if not isinstance(query,str) or not 1<=len(query.strip())<=500:
        raise ValueError("Live research query must contain 1–500 characters.")
    advisory={w for tag in (tags if isinstance(tags,(list,tuple,set)) else []) if isinstance(tag,str) for w in words(tag)} & set().union(*TYPES.values(),{"ai","technology","research","education"})
    terms=words(query)
    # Require geographical relevance for country-specific hackathon queries.
    morocco=bool("morocco" in terms or "المغرب" in query)
    strict_hackathon="hackathon" in terms and not bool(terms&{"competition","grant","accelerator","incubator","conference","partnership","workshop"})
    def rank(category,text):
        t=words(text)
        return 5*len(terms & TYPES[category])+2*len(terms&t)+len(advisory&(t|TYPES[category]))+(10 if morocco and "morocco" in t else 0)
    ranked=sorted(DIRECTORIES,key=lambda row:rank(row[1],row[2]),reverse=True)
    matching=[row for row in ranked if terms&TYPES[row[1]]]
    # Explicit category searches should not pad results with unrelated categories.
    eligible=matching or ranked
    if morocco and "hackathon" in terms:
        regional=[r for r in eligible if "morocco" in words(r[2])]
        if regional: eligible=regional
    elif not morocco:
        eligible=[r for r in eligible if "morocco" not in words(r[2])] or eligible
    per_category={}
    for row in eligible:
        per_category.setdefault(row[1],row)
    first=list(per_category.values())
    selected=(first+[row for row in eligible if row not in first])[:MAX_INDEX]
    finish=time.monotonic()+RESEARCH_SECONDS
    errs=[]; failures=[]; visited={}; pages={}; rows=[]
    def failure(url,code):
        phase="robots" if url.endswith("/robots.txt") else "source"
        failures.append({"url":url,"phase":phase,"code":code})
        errs.append(f"{url} — {phase}: {code}")
    fixture=fetch is not None
    def raw(url):
        return fetch(url) if fixture else _network_with_retry(url,finish)
    robots={}
    def allowed(url):
        if fixture: return True
        host=urlsplit(url).hostname
        if host not in robots: return False
        return robots[host].can_fetch(UA,url)
    def batches(pool,jobs):
        pending={pool.submit(raw,url):url for url in jobs}
        done,_=futures.wait(pending,timeout=max(0,finish-time.monotonic()))
        for future,url in pending.items():
            if future not in done: future.cancel(); failure(url,"REQUEST_BUDGET"); continue
            try: yield url,future.result()
            except Exception as e:
                failure(url,classify_failure(e))
    pool=futures.ThreadPoolExecutor(max_workers=9)
    lead_stats={"providers":[],"request_count":0,"completed_count":0,"lead_count":0,"admitted_count":0,"search_only_candidates":0,"official_lead_fetches":0}
    lead_scope=[]
    lead_future=None
    if searcher is None and not fixture and os.environ.get("NEXORA_SEARCH","1")!="0":
        from .search_router_v103 import route_search as searcher
    if searcher is not None:
        lead_future=pool.submit(searcher,query,tags)
    try:
        if not fixture:
            hosts=sorted({urlsplit(i[0]).hostname for i in selected})
            for h in hosts:
                cached=fresh_policy(h)
                if cached is not None: robots[h]=cached
            for url,body in batches(pool,["https://"+h+"/robots.txt" for h in hosts if h not in robots]):
                host=urlsplit(url).hostname
                try: robots[host]=remember_policy(host,body)
                except ValueError: failure(url,"ROBOTS_UNREADABLE")
        indexmeta={row[0]:row for row in selected}
        for u in indexmeta:
            if not allowed(u):
                host=urlsplit(u).hostname
                failure(u,"ROBOTS_DISALLOWED" if host in robots else "ROBOTS_UNAVAILABLE")
        for u,body in batches(pool,[url for url in indexmeta if allowed(url)]):
            try:
                pages[u]=_parser(body)
                visited[u]={"url":u,"kind":"official organizer index","observed_on":_stamp(clock),"provenance":"live organizer page"}
            except (AssertionError,ValueError): errs.append(u+" — unsupported organiser page.")
        candidates={}
        for u,page in pages.items():
            _,cat,hints,rule,self_record=indexmeta[u]
            if self_record:
                candidates.setdefault(_key(u),(u,cat,"",rank(cat,hints)+2))
            for link,label in _links(u,page,rule):
                if not allowed(link):
                    failure(link,"ROBOTS_DISALLOWED")
                    continue
                pathname=urlsplit(link).path
                if urlsplit(link).hostname=="aicommunitydays.ai" and pathname.rstrip("/") in {"/hackathon/africa","/hackathon"}:
                    continue
                if "morocco" in terms and urlsplit(link).hostname=="startup.google.com" and re.search(r"/(?:asia-pacific|americas)/?$",pathname):
                    continue
                numerator=rank(cat,label+" "+pathname)
                key=_key(link)
                if key not in candidates or numerator>candidates[key][3]:
                    candidates[key]=(link,cat,label,numerator)
        if lead_future is not None:
            try:
                ls=lead_future.result(timeout=min(4,max(.05,finish-time.monotonic())))
                for field in ("providers","request_count","completed_count"):
                    lead_stats[field]=ls.get(field,lead_stats[field])
                leads=ls.get("leads",[])[:14]
                lead_stats["lead_count"]=len(leads)
                pending_leads=[]
                for lead in leads:
                    # Never elevate search snippets to evidence, and never fetch unreviewed hosts/paths.
                    try: u=safe_url(lead.get("url"))
                    except (ValueError,TypeError,AttributeError): continue
                    options=selected+[r for r in eligible if r not in selected]
                    metadata=next((r for r in options if urlsplit(r[0]).hostname==urlsplit(u).hostname and (r[0]==u or re.fullmatch(r[3],urlsplit(u).path))),None)
                    trusted_agenda=lead.get("provider")=="technopark" and urlsplit(u).hostname=="www.technopark.ma"
                    if strict_hackathon and trusted_agenda and not re.search(r"hackathon|hack[ -]day",str(lead.get("title","")),re.I):
                        continue
                    if metadata is None and not trusted_agenda and u not in operator_urls() and u not in _DIRECT_EXTRAS: continue
                    if u in indexmeta and not indexmeta[u][4]: continue
                    pending_leads.append((u,metadata[1] if metadata else "Program" if trusted_agenda else "Organizer source",str(lead.get("title",""))[:160]))
                if not fixture:
                    new_hosts=sorted({urlsplit(u).hostname for u,_,_ in pending_leads if urlsplit(u).hostname not in robots})[:3]
                    # Avoid routing around a failed robots request already made for this host.
                    new_hosts=[h for h in new_hosts if not any(f["url"]==f"https://{h}/robots.txt" for f in failures)]
                    for h in new_hosts:
                        cached=fresh_policy(h)
                        if cached is not None: robots[h]=cached
                    for u,body in batches(pool,[f"https://{h}/robots.txt" for h in new_hosts if h not in robots]):
                        try: robots[urlsplit(u).hostname]=remember_policy(urlsplit(u).hostname,body)
                        except ValueError: failure(u,"ROBOTS_UNREADABLE")
                for u,category,title in pending_leads:
                    if not allowed(u): continue
                    canonical=_key(u)
                    if canonical in {_key(x) for x in lead_scope}: continue
                    prior=canonical in candidates
                    score=rank(category,title+" "+urlsplit(u).path) if category in TYPES else 4
                    if prior:
                        previous=candidates[canonical]
                        candidates[canonical]=(*previous[:3],max(previous[3],score)+9)
                    else:
                        candidates[canonical]=(u,category,"",score+9)
                    lead_stats["admitted_count"]+=1
                    lead_stats["search_only_candidates"]+=int(not prior)
                    lead_scope.append(u)
            except (TimeoutError,ValueError,OSError,TypeError,AttributeError):
                lead_future.cancel()
                errs.append("Free search API returned no usable leads; organizer indexes continued.")
        sorted_rows=sorted(candidates.values(),key=lambda item:item[3],reverse=True)
        # Preserve representation across category families before filling remaining slots.
        picks=[]; cats=set()
        for item in sorted_rows:
            if item[1] not in cats:
                picks.append(item); cats.add(item[1])
        picks=(picks+[x for x in sorted_rows if x not in picks])[:MAX_DETAILS]
        for u,body in batches(pool,[item[0] for item in picks if item[0] not in pages]):
            try:
                pages[u]=_parser(body)
                visited[u]={"url":u,"kind":"official organizer","observed_on":_stamp(clock),"provenance":"live organizer page"}
            except (AssertionError,ValueError): errs.append(u+" — unsupported organiser page.")
        for u,cat,hint,_ in picks:
            if u not in pages: continue
            try:
                row=_row(u,cat,pages[u],hint,visited[u]["observed_on"])
                if strict_hackathon:
                    content=row["title"]+" "+row["source_text"][:11000]
                    hack=re.search(r"\bhackathons?\b|\bhack the intelligence\b|\bhack[ -]day\b",content,re.I)
                    topical=(not ("ai" in terms or "ia" in terms) or bool(re.search(r"\b(?:ai|ia|artificial intelligence|intelligence artificielle)\b",content,re.I)))
                    if not hack or not topical:
                        continue
                if urlsplit(u).hostname=="aicommunitydays.ai" and urlsplit(u).path.rstrip("/")=="/hackathon/morocco":
                    companion_url="https://aicommunitydays.ai/hackathon"
                    if companion_url in pages:
                        row["companion"]={"url":companion_url,"text":"\n".join(pages[companion_url].lines)[:18000],"observed_on":visited[companion_url]["observed_on"]}
                matched_search=any(_key(u)==_key(x) for x in lead_scope)
                lead_stats["official_lead_fetches"]+=int(matched_search)
                row["discovered_via"]="query search + official source" if matched_search else "official organizer directory"
                rows.append(row)
            except ValueError: errs.append(u+" — no usable visible organiser evidence.")
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
    if fixture:
        for source in visited.values():
            source["provenance"]="Controlled fixture; no live retrieval"
        for row in rows:
            row.update(mode="fixture",provenance="Controlled fixture; no live retrieval")
            for entry in row["sources"]+row["claims"]:
                entry["provenance"]=row["provenance"]
    return {"results":rows,"sources":list(visited.values()),"errors":errs,"failures":failures,"search_stats":lead_stats,"transport":"operator_https_proxy" if os.environ.get("NEXORA_USE_SYSTEM_HTTPS_PROXY")=="1" else "direct_public_ip_pinned","candidate_count":len(candidates) if 'candidates' in locals() else 0,
        "retrieved_count":len(visited),"verified_count":0,"mode":"fixture" if fixture else "live"}
