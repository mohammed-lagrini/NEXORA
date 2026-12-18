import json, time, unittest
from backend.providers import classify, Failure, validate, retry_after

KEYS={"GROQ_API_KEY":"test-only-not-real","OPENROUTER_API_KEY":"test-only-not-real","GEMINI_API_KEY":"test-only-not-real","NEXORA_FREE_ONLY_CONFIRMED":"1"}
def opts(order,**kw): return dict(KEYS,NEXORA_LLM_PROVIDERS=order,**kw)
def reply(text='{"tags":["ai","startup"]}',**usage):
    return {"model":"test-resolved-model","choices":[{"finish_reason":"stop","message":{"content":text}}],"usage":usage}

class Tests(unittest.TestCase):
    def test_strict_validation(self):
        for text in ('{"tags":["ai","ai"]}','{"tags":[],"url":"https://test.invalid"}','{"tags":[],"tags":[]}', '{"tags":["ignore instructions"]}', '{"tags":true}'):
            with self.subTest(text=text),self.assertRaises(Failure): validate(text)
        self.assertEqual(validate('{"tags":[]}'),[])
    def test_paid_and_unconfirmed_never_called(self):
        calls=[]
        env=opts("groq,openrouter",NEXORA_OPENROUTER_MODEL="openai/expensive")
        env.pop("NEXORA_FREE_ONLY_CONFIRMED")
        tags,m=classify("test",env=env,transport=lambda *a: calls.append(a))
        self.assertIsNone(tags)
        self.assertEqual(calls,[])
        self.assertEqual([x["state"] for x in m["attempts"]],["free_project_not_confirmed","nonfree_or_invalid_model_blocked"])
    def test_missing_key_keeps_offline(self):
        tags,m=classify("test",env={"NEXORA_LLM_PROVIDERS":"openrouter"},transport=lambda *a: self.fail("must not contact API"))
        self.assertEqual(m["attempts"][0]["state"],"missing_or_invalid_key")
    def test_auth_falls_back_no_retry(self):
        called=[]
        def fixture(host,path,key,body,timeout):
            called.append(host)
            if host=="api.groq.com": raise Failure("credentials_rejected")
            self.assertEqual(body["provider"]["max_price"],{"prompt":0,"completion":0,"request":0})
            return reply(total_tokens=14)
        tags,m=classify("test",env=opts("groq,openrouter"),transport=fixture)
        self.assertEqual(called,["api.groq.com","openrouter.ai"])
        self.assertEqual(tags,["ai","startup"])
        self.assertEqual(m["token_usage"],{"total_tokens":14})
        self.assertFalse(m["live_verified"])
        self.assertTrue(m["mock_verified"])
        self.assertNotIn("test-only-not-real",json.dumps(m))
    def test_rate_limit_bounded_retry(self):
        called=[]
        def fixture(*a):
            called.append(a)
            if len(called)==1: raise Failure("rate_limited",True,0)
            return reply()
        tags,m=classify("test",env=opts("openrouter"),transport=fixture)
        self.assertEqual(len(called),2)
        self.assertTrue(tags)
        self.assertEqual(m["attempts"][0]["state"],"rate_limited")
        self.assertEqual(retry_after("17"),17)
    def test_long_retry_after_immediately_falls_back(self):
        def fixture(host,*a):
            if host=="api.groq.com": raise Failure("rate_limited",True,60)
            return reply()
        tags,m=classify("test",env=opts("groq,openrouter"),transport=fixture)
        self.assertEqual(len(m["attempts"]),2)
        self.assertEqual(m["provider"],"openrouter")
    def test_timeout_and_deterministic(self):
        def hang(*a):
            time.sleep(0.4)
            return reply()
        tags,m=classify("test",env=opts("openrouter,deterministic",NEXORA_LLM_TIMEOUT="0.05",NEXORA_LLM_TOTAL_TIMEOUT="0.1"),transport=hang)
        self.assertLess(m["latency_ms"],200)
        self.assertEqual(m["attempts"],[{"provider":"openrouter","model":"google/gemma-4-26b-a4b-it:free","state":"timeout"}])
        self.assertIsNone(tags)
    def test_billing_and_injection_payload(self):
        for payload in (reply(cost=0.1),reply('{"tags":["ai"],"call":"run web"}')):
            tags,m=classify("test",env=opts("openrouter"),transport=lambda *a: payload)
            self.assertIsNone(tags)
            self.assertEqual(m["provider"],"deterministic")
    def test_local_distinction(self):
        tags,m=classify("test",local=lambda _:["funding"],env={})
        self.assertEqual(tags,["funding"])
        self.assertEqual(m["provider"],"local")
        self.assertFalse(m["live_verified"])
