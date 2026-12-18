import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from backend.search_extra_v103 import (search_extra,_lead_url,_terms,_query,_transport,SEARCH_URL,TP_AGENDA,TP_ROBOTS)
NOW=datetime(2026,12,18,tzinfo=timezone.utc)
ROBOT="User-agent: *\nDisallow: /wp-admin\n"
HTML="""<article><p>18 janvier 2027, 18:00 · Casablanca</p><h3>AI Hackathon</h3>
<p>An official event <script>not safe</script> for student founders.</p>
<a href="https://www.technopark.ma/ai-event/">Lire la suite</a></article>
<article><p>1 décembre 2026, 18:00 · Casablanca</p><h3>Old workshop</h3><a href="https://www.technopark.ma/old-event/">Read</a></article>
<article><p>19 janvier 2027, 18:00 · Casablanca</p><h3>Untrusted host</h3><a href="https://unknown.example/event/">Read</a></article>"""
DOC={"results":[{"url":"https://hack2027.devpost.com/","title":"Public lead","content":"Independent search excerpt."},
                {"url":"https://hack2027.devpost.com/rules","title":"Duplicate rules"},
                {"url":"https://events.example/2024/opportunity","title":"Old edition"},
                {"url":"https://127.0.0.1:443/","title":"Bad IP"},
                {"url":"https://example.org/learn","title":"Another public lead"}]}
class SearchExtraTests(unittest.TestCase):
    def test_fixtures_distinguish_sources_and_year(self):
        calls=[]
        def f(p,u,b):
            calls.append((p,u,b))
            if p=="tavily-keyless": return DOC
            return ROBOT if u==TP_ROBOTS else HTML
        r=search_extra("Find open Moroccan AI hackathons 2027 in Casablanca; email billing@private.com",fetch=f,clock=lambda:NOW)
        self.assertEqual(r["mode"],"fixture")
        self.assertEqual(r["completed_count"],2)
        self.assertEqual(len(r["leads"]),3)
        self.assertTrue(all(not x["official"] and x["status"]=="unverified lead" for x in r["leads"]))
        self.assertIn(TP_AGENDA+"?ville=casablanca",[u for _,u,_ in calls])
        self.assertNotIn("billing@private.com",str(calls))
        local=[x for x in r["leads"] if x["provider"]=="technopark"][0]
        self.assertEqual(local["published_event_date"],"2027-01-18")
        self.assertNotIn("deadline",local)
        self.assertNotIn("not safe",local["snippet"])
    def test_free_cap_never_changes_provider(self):
        calls=[]
        def f(p,u,b):
            calls.append((p,b)); return {"error":{"code":"limit","message":"Private service text"}}
        with patch.dict("os.environ",{"TAVILY_API_KEY":"fake-present","NEXORA_TAVILY_API_KEY":"fake-present"}):
            r=search_extra("AI internships in France",fetch=f,clock=lambda:NOW)
        self.assertEqual(r["leads"],[])
        self.assertEqual(r["request_count"],1)
        self.assertNotIn("Private service text",str(r))
        self.assertEqual(calls[0][0],"tavily-keyless")
        self.assertEqual(calls[0][1]["search_depth"],"basic")
        self.assertFalse(calls[0][1]["include_answer"])
    def test_disallowed_robots_request_not_followed(self):
        calls=[]
        def f(p,u,b):
            calls.append(u)
            if p=="tavily-keyless": return {"results":[]}
            return "User-agent: *\nDisallow: /agenda/"
        r=search_extra("Morocco events",fetch=f,clock=lambda:NOW)
        self.assertNotIn(TP_AGENDA,calls)
        self.assertEqual(r["completed_count"],1)
    def test_real_transport_allowlist_and_untrusted_urls(self):
        with self.assertRaises(ValueError): _transport("technopark",TP_AGENDA+"?url=127.0.0.1",None)
        with self.assertRaises(ValueError): _transport("tavily-keyless",SEARCH_URL+"?key=bad",{})
        for raw in ["file:///etc/hostname","https://root@site.example/path","https://localhost/path","https://127.0.0.1/"]:
            self.assertIsNone(_lead_url(raw))
    def test_query_controls_routing_and_no_raw_data(self):
        self.assertNotEqual(_query(_terms("climate investment France 2027",None)),_query(_terms("AI hackathon Morocco 2027",None)))
        self.assertEqual(_query(_terms("tag secret123 private@domain.com AI Morocco",None)),"AI startup event Morocco official applications")
if __name__=="__main__": unittest.main()
