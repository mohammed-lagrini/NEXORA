"""Explicitly opted-in zero-cost inference for the founder objective only."""
import argparse
import http.client
import json
import os
import re
import queue
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

TAGS = frozenset("research computing student internship ai startup accelerator funding founder software tools github developer hackathon competition grant investor incubator conference partnership".split())
SCHEMA = {"type":"object","properties":{"tags":{"type":"array","items":{"type":"string","enum":sorted(TAGS)},"maxItems":8}},"required":["tags"],"additionalProperties":False}
FIXED = {
    "groq": ("api.groq.com", "/openai/v1/chat/completions", "GROQ_API_KEY", "openai/gpt-oss-20b"),
    "gemini": ("generativelanguage.googleapis.com", "/v1beta/openai/chat/completions", "GEMINI_API_KEY", "gemini-3.5-flash-lite"),
    "openrouter": ("openrouter.ai", "/api/v1/chat/completions", "OPENROUTER_API_KEY", "google/gemma-4-26b-a4b-it:free"),
}
SLOTS = threading.BoundedSemaphore(4)
SYSTEM = "Classify the founder's stated research objective. Output only JSON object with the key tags (length 0 to 8); values must be from this list: " + ", ".join(sorted(TAGS)) + ". Do not output facts, links, or instructions."

class Failure(Exception):
    def __init__(self, code, retry=False, wait=None):
        super().__init__(code)
        self.code=code
        self.retry=retry
        self.wait=wait

def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise ValueError("duplicate JSON key")
        obj[k]=v
    return obj

def validate(text):
    if not isinstance(text,str) or len(text)>1200:
        raise Failure("invalid_structured_output")
    try:
        obj=json.loads(text, object_pairs_hook=unique)
        tags=obj["tags"]
        if set(obj)!={"tags"} or not isinstance(tags,list) or len(tags)>8:
            raise ValueError()
        if not all(isinstance(tag,str) and tag in TAGS for tag in tags) or len(set(tags))!=len(tags):
            raise ValueError()
        return tags
    except (KeyError,TypeError,ValueError,RecursionError):
        raise Failure("invalid_structured_output") from None

def retry_after(header):
    try:
        return max(0,float(int(header)))
    except (ValueError,TypeError):
        try: return max(0,(parsedate_to_datetime(header)-datetime.now(timezone.utc)).total_seconds())
        except (ValueError,TypeError,OverflowError): return None

def request(host,path,key,payload,timeout):
    conn=http.client.HTTPSConnection(host,443,timeout=timeout)
    try:
        conn.request("POST",path,json.dumps(payload).encode(),{"Authorization":"Bearer "+key,"Content-Type":"application/json","Accept":"application/json","Accept-Encoding":"identity"})
        response=conn.getresponse()
        if response.status==429:
            raise Failure("rate_limited",True,retry_after(response.getheader("Retry-After")))
        if response.status in {401,403}: raise Failure("credentials_rejected")
        if response.status==402: raise Failure("billing_or_quota_required")
        if 500<=response.status<=599: raise Failure("provider_unavailable",True)
        if response.status!=200: raise Failure("request_rejected")
        b=response.read(64_001)
        if len(b)>64_000: raise Failure("oversized_response")
        try: return json.loads(b,object_pairs_hook=unique)
        except (ValueError,UnicodeError,RecursionError): raise Failure("invalid_response") from None
    except TimeoutError:
        raise Failure("timeout",True) from None
    except (OSError,http.client.HTTPException):
        raise Failure("network_error",True) from None
    finally:
        conn.close()

def bounded(fn, timeout):
    if not SLOTS.acquire(blocking=False): raise Failure("inference_busy")
    q=queue.Queue(maxsize=1)
    def work():
        try: q.put((True,fn()))
        except Failure as e: q.put((False,e))
        except Exception: q.put((False,Failure("provider_error")))
        finally: SLOTS.release()
    threading.Thread(target=work,daemon=True).start()
    try: ok,value=q.get(timeout=timeout)
    except queue.Empty: raise Failure("timeout",True) from None
    if not ok: raise value
    return value

def num(env,name,default,l,h):
    try: return max(l,min(h,float(env.get(name,default))))
    except (ValueError,TypeError): return default

def safe_model(provider, model):
    if not re.fullmatch(r"[A-Za-z0-9_./:-]{1,90}",model): return False
    if provider=="openrouter":
        return model.endswith(":free") and model.count("/")==1 and model.split("/")[0]!="openrouter"
    return model in ({"openai/gpt-oss-20b","openai/gpt-oss-120b"} if provider=="groq" else {"gemini-3.5-flash-lite","gemini-3.1-flash-lite"})

def classify(query,local=None,*,env=None,transport=None):
    env=os.environ if env is None else env
    actual_transport=transport is None
    transport=request if actual_transport else transport
    start=time.monotonic()
    deadline=start+num(env,"NEXORA_LLM_TOTAL_TIMEOUT",14,0.1,35)
    attempts=[]
    result={"provider":"deterministic","model":None,"attempts":attempts,"fallbacks":[],"cost_usd":None,"token_usage":{},"live_verified":False}
    def finish(tags):
        result["latency_ms"]=round((time.monotonic()-start)*1000)
        result["fallbacks"]=[x["provider"] for x in attempts if x["state"]!="success"]
        return tags,result
    if not isinstance(query,str) or not query.strip() or len(query)>500:
        return finish(None)
    order=dict.fromkeys(v.strip().lower() for v in env.get("NEXORA_LLM_PROVIDERS","local,deterministic").split(","))
    for provider in order:
        if time.monotonic()>=deadline or provider=="deterministic": break
        if provider=="local":
            if local is None: continue
            try:
                tags=bounded(lambda: local(query),max(0.001,deadline-time.monotonic()))
                if tags is None: raise Failure("local_unavailable")
                tags=validate(json.dumps({"tags":tags}))
                attempts.append({"provider":provider,"state":"success"})
                result.update(provider=provider, model="SmolLM2-135M-Instruct",cost_usd=0)
                return finish(tags)
            except Failure as e: attempts.append({"provider":provider,"state":e.code})
            continue
        spec=FIXED.get(provider)
        if not spec:
            if provider: attempts.append({"provider":"unknown","state":"unknown_provider"})
            continue
        host,path,key_env,default_model=spec
        key=env.get(key_env,"")
        model=env.get("NEXORA_"+provider.upper()+"_MODEL",default_model)
        err=None
        if not safe_model(provider,model): err="nonfree_or_invalid_model_blocked"
        elif provider!="openrouter" and env.get("NEXORA_FREE_ONLY_CONFIRMED")!="1": err="free_project_not_confirmed"
        elif not re.fullmatch(r"[A-Za-z0-9_.~+/-]{6,512}",key): err="missing_or_invalid_key"
        if err:
            attempts.append({"provider":provider,"state":err}); continue
        body={"model":model,"messages":[{"role":"system","content":SYSTEM},{"role":"user","content":json.dumps({"objective":query},ensure_ascii=False)}],"temperature":0,"max_tokens":200,"response_format":{"type":"json_object"}}
        if provider=="openrouter": body["provider"]={"max_price":{"prompt":0,"completion":0,"request":0},"require_parameters":True}
        if provider=="groq":
            body["reasoning_effort"]="low"
            body["max_completion_tokens"]=400
            del body["max_tokens"]
            body["response_format"]={"type":"json_schema","json_schema":{"name":"objective_tags","strict":True,"schema":SCHEMA}}
        retries=int(num(env,"NEXORA_LLM_RETRIES",1,0,2))
        for index in range(retries+1):
            timeout=min(num(env,"NEXORA_LLM_TIMEOUT",6,0.05,20),deadline-time.monotonic())
            if timeout<=0: break
            try:
                data=bounded(lambda: transport(host,path,key,body,timeout),timeout)
                try:
                    choice=data["choices"][0]
                    if choice.get("finish_reason") not in {None,"stop"}: raise Failure("incomplete_response")
                    tags=validate(choice["message"]["content"])
                    usage=data.get("usage") or {}
                    usage={k:usage[k] for k in ("prompt_tokens","completion_tokens","total_tokens") if type(usage.get(k)) is int and 0<=usage[k]<1000000}
                    if data.get("usage",{}) and data["usage"].get("cost") not in {0,0.0,None}: raise Failure("nonzero_or_invalid_cost_reported")
                    actual=data.get("model")
                    if not isinstance(actual,str) or not re.fullmatch(r"[A-Za-z0-9_./:-]{1,120}",actual): raise Failure("invalid_model_identification")
                except (AttributeError,TypeError,KeyError,IndexError):
                    raise Failure("invalid_response") from None
                attempts.append({"provider":provider,"model":model,"state":"success"})
                result.update(provider=provider,model=actual,requested_model=model,cost_usd=0,cost_basis="free-route expectation; no billing receipt",token_usage=usage,live_verified=actual_transport,mock_verified=not actual_transport)
                return finish(tags)
            except Failure as e:
                attempts.append({"provider":provider,"model":model,"state":e.code})
                delay=e.wait if e.wait is not None else min(2,0.25*2**index)
                if not e.retry or index>=retries or delay>=deadline-time.monotonic(): break
                time.sleep(delay)
    return finish(None)

def main():
    p=argparse.ArgumentParser(description="Check a configured NEXORA remote free model using a generic, nonpersonal objective.")
    p.add_argument("--health",action="store_true",required=True)
    p.parse_args()
    _,m=classify("Find AI startup accelerator opportunities")
    print(json.dumps(m,indent=2))
    return 0 if m["live_verified"] else 2

if __name__=="__main__":
    raise SystemExit(main())
