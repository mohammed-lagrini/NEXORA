"""Small scorer sanity checks; never confused with application measurements."""
import unittest
from measure import compare

S = "https://example.com/official"
key = [
    {"id":"x","deadline":"2027-02-15T20:00:00-08:00","eligibility":"Closed","official_sources":[S],
     "claim_checks":[{"url":S,"field":"cost","anchors":["500"]}]},
    {"id":"y","official_sources":[],"claim_checks":[]}
]
x = {"id":"x","deadline":"2027-02-16T04:00:00+00:00","eligibility":"Closed",
     "sources":[{"url":S}],"claims":[{"text":"500 MAD","url":S,"field":"cost"}]}
class TestScorer(unittest.TestCase):
    def test_duplicate_and_unknown(self):
        summary,_=compare([x,x,{"id":"z"}],key)
        self.assertEqual(summary["duplicate_rows"],1)
        self.assertEqual(summary["missed"],["y"])
        self.assertEqual(summary["unexpected"],["z"])
        self.assertEqual(summary["supported_claims"],1)
        self.assertEqual(summary["deadline_correct"],1)
    def test_citation_does_not_imply_support(self):
        row={**x,"claims":[{**x["claims"][0],"text":"Price: 700 MAD"}]}
        summary,_=compare([row],key)
        self.assertEqual(summary["unsupported_assertions"],1)
    def test_cites_unlisted_url(self):
        row={**x,"sources":[]}
        summary,_=compare([row],key)
        self.assertEqual(summary["unsupported_assertions"],1)
if __name__=="__main__":
    unittest.main()
