import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from urllib.error import HTTPError
from backend.search_v102 import search, _safe_lead, _transport

class SearchTests(unittest.TestCase):
    def test_tavily_opt_in_basic_only_no_key_in_payload(self):
        seen={}
        def f(provider,url,data):
            seen[provider]=data
            return {"items":[]} if provider=="github" else {"results":[]} if provider=="tavily" else {"hits":[]}
        with patch.dict("os.environ", {"NEXORA_TAVILY_API_KEY":"tvly-fixtureonly","NEXORA_TAVILY_FREE_CONFIRMED":"0"}):
            search("AI 2027 remote hackathons",fetch=f)
            self.assertNotIn("tavily",seen)
        with patch.dict("os.environ", {"NEXORA_TAVILY_API_KEY":"tvly-fixtureonly","NEXORA_TAVILY_FREE_CONFIRMED":"1"}):
            search("AI 2027 remote hackathons",fetch=f)
        spec=seen["tavily"]
        self.assertEqual(spec["search_depth"],"basic")
        self.assertFalse(spec["include_answer"])
        self.assertFalse(spec["auto_parameters"])
        self.assertNotIn("fixtureonly",str(spec))

    def test_realistic_fixture_keyless_request_and_public_dict_only(self):
        calls=[]
        def fetch(provider,url,data):
            calls.append((provider,url,data))
            if provider=="github":
                return {"items":[{"full_name":"organizer/project","name":"Public repo","homepage":"https://event.example/apply/?ref=repo"}]}
            if provider=="hacker-news":
                return {"hits":[{"url":"https://event.example/apply/#ref","title":"Duplicate"}, {"url":"https://organizer.example/two","title":"<strong>Separate event</strong>"}]}
            return {"errorcode":0,"data":{"oppHits":[{"id":"12345","title":"Public grant","agencyName":"Example"}]}}
        x=search("Find Moroccan AI grants and hackathons for 2027; personal data founder@example.com secret123",fetch=fetch,
            clock=lambda:datetime(2026,12,18,tzinfo=timezone.utc))
        self.assertEqual(x["completed_count"],3)
        self.assertEqual(x["request_count"],3)
        self.assertEqual(x["mode"],"fixture")
        self.assertEqual(len(x["leads"]),3)
        self.assertEqual({l["title"] for l in x["leads"]},{"Public grant","Public repo","Separate event"})
        self.assertTrue(all(l["status"]=="unverified lead" and not l["official"] and l["mode"]=="fixture" for l in x["leads"]))
        self.assertNotIn("founder@example",str(calls))
        self.assertNotIn("secret123",str(calls))
        self.assertTrue(any(p=="grants.gov" and d["keyword"]=="artificial intelligence" for p,u,d in calls))
    def test_no_fabricated_fallback_and_errors_sanitized(self):
        def fail(provider,url,payload): raise HTTPError(url,429,"sensitive detail",None,None)
        x=search("find AI conferences",fetch=fail)
        self.assertEqual(x["leads"],[])
        self.assertEqual(x["request_count"],2)
        self.assertEqual(x["completed_count"],0)
        self.assertNotIn("sensitive detail",str(x))
        self.assertTrue(all("rate limited" in e for e in x["errors"]))
    def test_domains_and_schemes(self):
        for url in ("http://x.com/x","javascript:alert(1)","https://user@evil.com/", "https://127.0.0.1/x","https://[::1]/x",
                    "https://notpublic/x","https://normal.com:5443/foo","https://site.com/\\\n"):
            with self.subTest(url=url): self.assertIsNone(_safe_lead(url))
        self.assertEqual(_safe_lead("https://Example.com/apply#x"),"https://example.com/apply")
    def test_transport_rejects_external_hosts_and_write_paths(self):
        with self.assertRaises(ValueError): _transport("github","https://api.github.com/repos/somewhere",None,0)
        with self.assertRaises(ValueError): _transport("grants.gov","https://api.grants.gov/v1/api/apply",{},0)
    def test_distinct_queries_use_distinct_keywords(self):
        def collect(q):
            got=[]
            def f(p,u,payload):
                got.append((p,u,payload))
                return {"items":[]} if p=="github" else {"hits":[]}
            search(q,fetch=f)
            return sorted(got)
        self.assertNotEqual(collect("ai hackathons"),collect("climate accelerators"))

if __name__=="__main__":
    unittest.main()
