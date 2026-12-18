import ssl,socket,time,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from backend.core import App
from backend.discovery import discover,safe_url
from backend.incident_v102 import classify_failure
from backend.live_pipeline import build_opportunity,partition,objective_constraints

M="Find currently open AI hackathons in Morocco. Retrieve official sources and verify application deadlines."
INDEX="https://aicommunitydays.ai/hackathon"
MOROCCO=INDEX+"/morocco"
AH="<html><h1>AICD Global Hackathon 2027</h1><p>Morocco official competition page.</p><a href='/hackathon/morocco'>Morocco</a><ol><li><time>Tue 5 Jan 2027, 23:59 Paris</time><p>Call for teams closes</p></li></ol><p>No fee to take part.</p></html>"
COUNTRY="<html><h1>Morocco</h1><p>AICD Global Hackathon 2027</p><p>Call for teams</p><p>Tue 1 Dec 2026 to Tue 5 Jan 2027</p><p>Demo day</p><p>Mon 8 Feb 2027 to Sun 21 Feb 2027</p></html>"

class V102(unittest.TestCase):
    def test_exact_routing_live_first_party_navigation_and_scope(self):
        seen=[]
        def fetch(url):
            seen.append(url)
            if url==INDEX: return AH
            if url==MOROCCO: return COUNTRY
            raise socket.gaierror("deliberately private diagnostic material")
        def searcher(q,t):
            return {"leads":[{"url":"https://other.example/conf"},{"url":MOROCCO,"title":"Do not use this as evidence"}],"request_count":1,"completed_count":1}
        r=discover(M,fetch=fetch,searcher=searcher)
        self.assertIn(MOROCCO,seen)
        self.assertNotIn("https://other.example/conf",seen)
        self.assertFalse(any("ghw.mlh.com" in u for u in seen))
        self.assertEqual(r["mode"],"fixture")
        self.assertTrue(any(f["code"]=="DNS_FAILED" for f in r["failures"]))
        self.assertNotIn("deliberately private",str(r["errors"]))
        self.assertEqual(r["search_stats"]["lead_count"],2)
        self.assertNotIn("Do not use this as evidence",str(r["results"]))

    def test_country_and_global_closing_time_corrobate(self):
        from backend.live_analysis import analyze_document
        from backend.organizer_evidence_v102 import extend
        now=datetime(2026,12,18,tzinfo=timezone.utc)
        data={"title":"Morocco","url":MOROCCO,"official":True,"text":"AICD Global Hackathon 2027\nCall for teams\nTue 1 Dec 2026 to Tue 5 Jan 2027",
              "companion":{"url":INDEX,"text":"AICD Global Hackathon 2027\nTue 5 Jan 2027, 23:59 Paris\nCall for teams closes\nNo fee to take part."}}
        a=extend(data,analyze_document(data,now=now),now=now)
        self.assertTrue(a["open_confirmed"])
        self.assertEqual(a["deadline"],"2027-01-05T23:59:00+01:00")
        self.assertEqual(a["corroborated_source"]["url"],INDEX)
        b={**data,"companion":{**data["companion"],"text":data["companion"]["text"].replace("5 Jan","6 Jan")}}
        a=extend(b,analyze_document(b,now=now),now=now)
        self.assertEqual(a["deadline_status"],"CONFLICT")
        self.assertFalse(a["open_confirmed"])

    def test_only_transient_network_retry(self):
        from unittest.mock import patch
        from backend.discovery import _network_with_retry
        from backend.incident_v102 import SourceFailure
        with patch("backend.discovery._network",side_effect=[TimeoutError(), "robots recovered"]) as t:
            self.assertEqual(_network_with_retry(INDEX,time.monotonic()+10),"robots recovered")
            self.assertEqual(t.call_count,2)
        with patch("backend.discovery._network",side_effect=SourceFailure("HTTP_403")) as t:
            with self.assertRaises(SourceFailure): _network_with_retry(INDEX,time.monotonic()+10)
            self.assertEqual(t.call_count,1)

    def test_scope_control_and_redacted_error_codes(self):
        self.assertEqual(safe_url("https://aisec.uca.ma/hackathon/index.html"),"https://aisec.uca.ma/hackathon/index.html")
        for value in ["https://aisec.uca.ma/hackathon/../x","https://aisec.uca.ma/hackathon/index.html?private=1","https://untrusted.example/hackathon/morocco"]:
            with self.assertRaises(ValueError): safe_url(value)
        self.assertEqual(classify_failure(ssl.SSLCertVerificationError("internal secrets")),"TLS_CERTIFICATE_REJECTED")
        self.assertEqual(classify_failure(TimeoutError("sensitive")),"CONNECTION_TIMEOUT")

    def test_no_historical_substitution_with_typed_map(self):
        with tempfile.TemporaryDirectory() as d:
            failure={"phase":"robots","url":INDEX,"code":"DNS_FAILED"}
            flow=App(Path(d)/"db",discovery=lambda *_a,**_k:{"results":[],"retrieved_count":0,"errors":["DNS_FAILED"],"failures":[failure]},stage_delay=0)
            row=flow.launch({"query":M,"mode":"live"})
            for _ in range(120):
                x=flow.db.get("session",row["id"])
                if x["status"]=="failed": break
                time.sleep(.02)
            self.assertEqual(x["status"],"failed")
            self.assertEqual(x["discovery_failures"],[failure])
            self.assertFalse(x["results"])
            self.assertIn("No historical fallback",x["error"])
