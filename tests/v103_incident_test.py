from __future__ import annotations
import os,re,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from backend.core import App
from backend.direct_v103 import read_direct
from backend.discovery import discover,safe_url
from backend.incident_v102 import SourceFailure
from backend.robots_v103 import Policy

M="Find currently open AI hackathons in Morocco. Retrieve official sources and verify application deadlines."
IDX="https://aicommunitydays.ai/hackathon"
MOR=IDX+"/morocco"
CALL="https://aicommunitydays.ai/cfp/aicd-global-hackathon-2027"
def finished(a,id):
    for _ in range(300):
        row=a.db.get("session",id)
        if row["status"] in {"completed","failed","cancelled"}: return row
        time.sleep(.01)
    raise AssertionError("Work did not finish")

class V103(unittest.TestCase):
    def test_robots_uses_specific_longest_wildcard_rules(self):
        p=Policy("User-agent: *\nDisallow: /cfp/*/submit$\nDisallow: /private/\nAllow: /private/public/\n")
        self.assertFalse(p.can_fetch("NEXORA",CALL+"/submit"))
        self.assertTrue(p.can_fetch("NEXORA",CALL))
        self.assertTrue(p.can_fetch("NEXORA","https://aicommunitydays.ai/private/public/ok"))
        self.assertFalse(p.can_fetch("NEXORA","https://aicommunitydays.ai/private/secret"))
        with self.assertRaises(ValueError): Policy("<html>Network login</html>")
    def test_robots_specific_groups_and_unhandled_timing_fail_closed(self):
        p=Policy("User-agent: *\nDisallow: /\n\nUser-agent: NEXORA\nAllow: /hackathon\nDisallow: /cfp/*/submit\n")
        self.assertTrue(p.can_fetch("NEXORA",IDX))
        self.assertFalse(p.can_fetch("NEXORA",CALL+"/submit"))
        p=Policy("User-agent: *\nAllow: /hackathon\nCrawl-delay: 10\n")
        self.assertFalse(p.can_fetch("NEXORA",IDX))
    def test_direct_source_and_not_fetching_blocked_documents(self):
        seen=[]
        def permitted(url):
            seen.append(url)
            if url.endswith("/robots.txt"):return "User-agent: *\nDisallow: /cfp/*/submit\n"
            return "<h1>AICD Official Call</h1><p>Applications are open. Deadline January 5, 2027 22:59 UTC.</p>"
        x=read_direct(CALL,fetch=permitted)
        self.assertEqual(x["url"],CALL)
        self.assertEqual(len(seen),2)
        seen.clear()
        def denied(url):
            seen.append(url)
            return "User-agent: *\nDisallow: /cfp/\n"
        with self.assertRaises(SourceFailure) as e: read_direct(CALL,fetch=denied)
        self.assertEqual(e.exception.code,"ROBOTS_DISALLOWED")
        self.assertEqual(seen,["https://aicommunitydays.ai/robots.txt"])
    def test_reviewed_non_catalog_link_only_exact(self):
        exact="https://organizer.example.org/open-call"
        with self.assertRaises(ValueError): safe_url(exact)
        with patch.dict(os.environ,{"NEXORA_REVIEWED_SOURCE_URLS":exact}):
            self.assertEqual(safe_url(exact),exact)
            for bad in (exact+"/next",exact+"?id=1","https://organizer.example.org/./open-call","https://some.example.com/open-call"):
                with self.assertRaises(ValueError): safe_url(bad)
    def test_search_only_reviewed_lead_adds_candidate_without_folder_listing(self):
        osrc="https://organizer.example.org/cfp-2027"
        calls=[]
        def sources(url):
            calls.append(url)
            if url==osrc: return "<h1>Morocco AI Hackathon</h1><p>Registered event. Application deadline on February 2027 as stated by the organizer.</p>"
            raise OSError()
        def lead(*args):
            return {"leads":[{"url":osrc,"title":"Untrusted HTML not used"}],"request_count":1,"completed_count":1,"providers":["fixture"]}
        with patch.dict(os.environ,{"NEXORA_REVIEWED_SOURCE_URLS":osrc}):
            p=discover(M,fetch=sources,searcher=lead)
        self.assertEqual(p["search_stats"]["search_only_candidates"],1)
        self.assertEqual(p["search_stats"]["official_lead_fetches"],1)
        self.assertEqual(p["results"][0]["url"],osrc)
        self.assertNotIn("Untrusted HTML not used",p["results"][0]["source_text"])
    def test_completed_zero_and_network_unavailable_separate(self):
        def read_only_index(*args,**kwargs):
            return {"results":[],"retrieved_count":1,"candidate_count":0}
        with tempfile.TemporaryDirectory() as d:
            a=App(Path(d)/"app.sqlite",model=lambda q:None,discovery=read_only_index,stage_delay=0)
            item=finished(a,a.launch({"query":M,"mode":"live"})["id"])
            self.assertEqual(item["status"],"completed")
            self.assertEqual(item["research_outcome"]["status"],"no_matching_opportunities")
            self.assertEqual(item["research_outcome"]["verified_open_count"],0)
            a.discovery=lambda *a,**k: {"results":[],"retrieved_count":0,"candidate_count":0}
            item=finished(a,a.launch({"query":M,"mode":"live"})["id"])
            self.assertEqual(item["status"],"failed")
            self.assertEqual(item["research_outcome"]["status"],"unavailable")
