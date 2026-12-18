"""Versioned editorial snapshots of official pages, not current availability."""
SNAPSHOT = "2026-12-17"
CERN26 = "https://openlab.cern/call-for-applications-is-open-apply-now-to-the-2026-edition-of-the-cern-openlab-summer-student-programme/"
CERN27 = "https://openlab.cern/applications-open-for-the-2027-cern-openlab-summer-student-programme/"
CERNFAQ = "https://openlab.cern/faqs-summer-student-programme/"
YC_DATES = "https://www.ycombinator.com/blog/2027-app-and-demoday-dates"
YC_APPLY = "https://www.ycombinator.com/apply/"
YC_FAQ = "https://www.ycombinator.com/faq"
GH = "https://education.github.com/pack"
GH_RULES = "https://docs.github.com/en/education/about-github-education/github-education-for-students/apply-to-github-education-as-a-student"

# Every material editor-curated statement supplies a source and is a paraphrase.
def c(field, text, url):
    return {"field": field, "text": text, "url": url, "kind": "official", "observed_on": SNAPSHOT, "provenance": "historical editorial paraphrase"}

CATALOG = [
  dict(id="cern-openlab-2026", title="CERN openlab Summer Student Programme 2026", category="Internship",
       summary="Archived example of a computing research internship.", tags=["research","computing","student","internship","ai"],
       deadline="2026-01-26T23:59:00+01:00", funding=None, cost=None, requires_student=True, min_semesters=None,
       claims=[c("deadline","The 2026 application deadline was 26 January 2026, 23:59 Geneva time (CET).",CERN26),
               c("programme","Students take part in computing research and attend lectures by CERN computing experts.",CERN26)]),
  dict(id="cern-openlab-2027", title="CERN openlab Summer Student Programme 2027", category="Internship",
       summary="A computing research placement with a coursework gate.", tags=["research","computing","student","internship","ai"],
       deadline="2027-01-21T23:59:00+01:00", funding="CHF 94/day scholarship; travel allowance paid at the end", cost=None, requires_student=True, min_semesters=6,
       claims=[c("deadline","The 2027 call lists 21 January 2027 at 23:59 Geneva time.",CERN27),
               c("eligibility","Applicants are Bachelor or Master students with a computing background and must have completed at least six semesters by summer 2027.",CERNFAQ),
               c("funding","The FAQ gives a CHF 94 daily scholarship after tax and a separate travel allowance paid after the stay.",CERNFAQ)]),
  dict(id="yc-spring-2027", title="Y Combinator Spring 2027", category="Accelerator",
       summary="Startup accelerator with an investment offer; review terms and travel separately.", tags=["startup","accelerator","funding","ai","founder"],
       deadline="2027-02-15T20:00:00-08:00", funding="USD 500,000 investment; review terms", cost=None, requires_student=False, min_semesters=None,
       claims=[c("deadline","The 2027 calendar gives 15 February as the Spring round deadline; this snapshot does not record a time of day.",YC_DATES),
               c("deadline","The Spring 2027 application page specifies 15 February at 8:00 pm Pacific Time.",YC_APPLY),
               c("funding","YC states that it invests USD 500,000 in each accepted company.",YC_FAQ),
               c("eligibility","YC says its application is open to startups anywhere in the world.",YC_FAQ),
               c("location","YC says the programme takes place in person in San Francisco.",YC_FAQ)]),
  dict(id="github-student", title="GitHub Student Developer Pack", category="Developer resources",
       summary="Developer tools from GitHub and its partners. Individual offers may differ.", tags=["software","tools","student","github","developer","startup","ai"],
       deadline=None, funding=None, cost=None, requires_student=True, min_semesters=None,
       claims=[c("programme","GitHub Education lists partner tools and student offers in its Student Developer Pack.",GH),
               c("eligibility","GitHub requires eligible student enrollment, access to proof of academic status and a minimum age of 13.",GH_RULES)]),
]
ALLOWED = {claim["url"] for op in CATALOG for claim in op["claims"]}
