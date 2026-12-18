from datetime import datetime,timezone
import unittest
from backend.windows_v102 import application_windows as aw
NOW=datetime(2026,12,18,12,tzinfo=timezone.utc)
class WindowTests(unittest.TestCase):
 def test_organizer_split_heading(self):
  r=aw("Call for teams\nTue 1 Dec 2026 to Tue 5 Jan 2027\nCountry demo day\nMon 8 to Sun 21 Feb 2027",NOW)
  self.assertEqual([(x["status"],x["deadline"],x["exact_time"]) for x in r],[("OPEN","2027-01-05",False)])
 def test_french(self):
  r=aw("Inscriptions\nDu 1 décembre 2026 au 5 janvier 2027",NOW)[0]
  self.assertEqual(r["status"],"OPEN")
 def test_gov_cutoff(self):
  r=aw("Envoyez votre dossier au plus tard le vendredi 20 novembre 2026 (avant 16h30)",NOW)[0]
  self.assertEqual((r["status"],r["deadline"],r["exact_time"]),("EXPIRED","2026-11-20",False))
 def test_ambiguous_boundary(self):
  n=datetime(2027,1,5,12,tzinfo=timezone.utc)
  self.assertEqual(aw("Call for teams\nTue 1 Dec 2026 to Tue 5 Jan 2027",n)[0]["status"],"UNKNOWN")
 def test_unrelated_window(self):
  self.assertEqual(aw("Demo day\n1 December 2026 to 5 January 2027",NOW),[])
