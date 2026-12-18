"""Conservative, short-lived robots policy. No stale/error-as-permission fallback."""
import os,re,threading,time
from urllib.parse import urlsplit

_LOCK=threading.Lock()
_CACHE={}
_TTL=300
_PRODUCT="nexora"
_LIMIT=262144

def _matches(pattern,path):
    # Bounded non-backtracking glob; only '*' and optional final '$' are operators.
    anchored=pattern.endswith("$")
    if anchored: pattern=pattern[:-1]
    pieces=pattern.split("*")
    if not path.startswith(pieces[0]): return False
    if len(pieces)==1: return not anchored or path==pieces[0]
    pos=len(pieces[0])
    for i,part in enumerate(pieces[1:],1):
        if i==len(pieces)-1 and anchored:
            return path.endswith(part) and len(path)-len(part)>=pos
        ix=path.find(part,pos)
        if ix<0: return False
        pos=ix+len(part)
    return True

class Policy:
    def __init__(self, text):
        if not isinstance(text,str) or len(text)>_LIMIT: raise ValueError("robots policy unreadable")
        if re.search(r"<\s*(?:html|body|!doctype|form)\b",text[:1500],re.I):
            raise ValueError("robots returned a webpage instead of a policy")
        parsed=[]; agents=[]; rules=[]; saw_rules=False
        for line in text.splitlines():
            line=line.split("#",1)[0]
            key,sep,value=line.partition(":")
            if not sep: continue
            key=key.strip().lower();value=value.strip()
            if key=="user-agent" and value:
                if saw_rules:
                    if agents: parsed.append((agents,rules))
                    agents=[];rules=[];saw_rules=False
                agents.append(value.casefold().split()[0])
            elif key in {"allow","disallow"} and agents:
                saw_rules=True
                if value and len(value)<=240:
                    try: value=value.encode("ascii").decode("ascii")
                    except UnicodeError: raise ValueError("unsupported non-ASCII robots rule")
                    if "%" in value:
                        # Scoped source URLs cannot include encoded bytes. Decode unreserved equivalents.
                        value=re.sub(r"%([0-9a-fA-F]{2})",lambda m: chr(int(m[1],16)) if chr(int(m[1],16)) in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~" else m[0].upper(),value)
                    rules.append((key=="allow",value))
                elif value:
                    raise ValueError("robots rule too long")
            elif key in {"crawl-delay","request-rate"} and agents:
                # If a matched group imposes a timing rule we do not implement, decline crawling it.
                if value and value not in {"0","0.0"}: rules.append((False,"!no-temporal-policy"))
                saw_rules=True
        if agents: parsed.append((agents,rules))
        specific=[rules for agents,rules in parsed if any(x==_PRODUCT or x.startswith(_PRODUCT+"-") for x in agents)]
        default=[rules for agents,rules in parsed if "*" in agents]
        self.rules=[r for group in specific or default for r in group]

    def can_fetch(self, user_agent, url):
        if (False,"!no-temporal-policy") in self.rules: return False
        path=urlsplit(url).path or "/"
        if urlsplit(url).query: path+="?"+urlsplit(url).query
        candidates=[(len(pattern.replace("*","").rstrip("$")),allow)
                    for allow,pattern in self.rules if _matches(pattern,path)]
        return max(candidates)[1] if candidates else True

def _key(host):
    return host,os.environ.get("NEXORA_USE_SYSTEM_HTTPS_PROXY")=="1"

def fresh(host):
    key=_key(host)
    with _LOCK:
        found=_CACHE.get(key)
        if found and time.monotonic()-found[0]<_TTL: return found[1]
        _CACHE.pop(key,None)
    return None

def remember(host,body):
    p=Policy(body)
    with _LOCK:
        if len(_CACHE)>=48: _CACHE.pop(next(iter(_CACHE)))
        _CACHE[_key(host)]=(time.monotonic(),p)
    return p
