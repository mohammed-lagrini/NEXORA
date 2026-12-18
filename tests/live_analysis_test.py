from datetime import datetime, timezone
import unittest
from backend.live_analysis import analyze_document

NOW=datetime(2026,12,18,10,tzinfo=timezone.utc)

class AnalysisTests(unittest.TestCase):
    def run_analysis(self,text,**extra):
        return analyze_document(dict(official=extra.pop("official",True),url="https://organizer.example/opportunity",text=text),now=extra.pop("now",NOW),**extra)
    def test_open_confirmed_timezone(self):
        result=self.run_analysis("Applications are now open. Deadline: 21 January 2027 at 23:59 Geneva time.")
        self.assertEqual(result["deadline_status"],"OPEN")
        self.assertEqual(result["deadline"],"2027-01-21T23:59:00+01:00")
        self.assertTrue(all(x["url"]=="https://organizer.example/opportunity" for x in result["claims"]))
    def test_deadline_without_open_is_unknown(self):
        self.assertEqual(self.run_analysis("Application deadline: January 21, 2027.")["deadline_status"],"UNKNOWN")
    def test_unofficial_never_promoted(self):
        self.assertEqual(self.run_analysis("Applications are now open. Deadline: 21 January 2027.",official=False)["deadline_status"],"UNKNOWN")
    def test_future_wrong_year(self):
        self.assertEqual(self.run_analysis("We are now accepting applications. Apply by 2028-01-21.")["deadline_status"],"WRONG_YEAR")
    def test_expired_exact_boundary(self):
        n=datetime(2027,1,21,22,59,tzinfo=timezone.utc)
        self.assertEqual(self.run_analysis("Applications open. Deadline 21 January 2027 at 23:59 CET.",now=n)["deadline_status"],"EXPIRED")
    def test_same_day_local_time_unknown(self):
        n=datetime(2027,1,21,12,tzinfo=timezone.utc)
        r=self.run_analysis("Applications are now open. Deadline 21 January 2027 at 23:59.",now=n)
        self.assertEqual((r["deadline"],r["deadline_status"]),("2027-01-21","UNKNOWN"))
    def test_conflicts(self):
        r=self.run_analysis("Applications are now open. Deadline 21 January 2027; deadline 22 January 2027.")
        self.assertEqual((r["deadline"],r["deadline_status"]),(None,"CONFLICT"))
    def test_two_consistent_precision_levels(self):
        r=self.run_analysis("Applications are now open. Deadline 21 January 2027. Deadline 21 January 2027 at 8:00 pm Pacific Time.")
        self.assertEqual(r["deadline"],"2027-01-21T20:00:00-08:00")
    def test_student_country_cost_company_team(self):
        r=self.run_analysis("Only EU citizens can apply. You must be enrolled. At least six semesters are required. Application fee: EUR 10. Teams of two members must be incorporated.",profile={"student":True,"semesters":2,"budget":0})
        self.assertEqual(r["eligibility"],"Not eligible")
        for k in ("country","student","cost"):
            self.assertEqual(r["eligibility_details"][k]["status"],"Not met")
        for k in ("company","team"):
            self.assertEqual(r["eligibility_details"][k]["status"],"Unknown")
    def test_free_source(self):
        r=self.run_analysis("Open to all countries. No application fee.")
        self.assertEqual(r["eligibility_details"]["cost"]["status"],"Met")
        self.assertEqual(r["eligibility_details"]["country"]["status"],"Met")
        self.assertEqual(r["eligibility"],"Needs review")
