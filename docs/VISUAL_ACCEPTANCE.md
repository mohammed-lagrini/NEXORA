# Visual acceptance: four approved panels

Reference: NEXORA Founder Intelligence Suite, 1,672 × 941 PNG, SHA-256 `c25807c358e87b3be0428a5b8a637491a0bf3baa4b54c2ded083b80e507053c5`. Browser captures are from the functioning local application, not rendered source-board images. See each original desktop/mobile image under `screenshots/`; four private side-by-sides and an actual-browser contact sheet are under `visual/`. The reference has four views, so there is no direct reference for the other pages. Those pages use the same theme and were verified for responsive layout separately.

Approximate reference geometry measured from the panels and doubled to the 1,672 CSS px desktop width. Actual coordinates are from Chromium's bounding boxes; scaling/crop origin and rounding may differ by several pixels. These are matching landmarks, not a pixel-diff percentage.

| View | Reference geometry (approx.) | Actual browser |
|---|---|---|
| Landing | Hero copy x118/y156; four features x94/y732, height 144 | Hero copy x117/y156; features x94/y736, height 145 |
| Command | Sidebar width 378; topbar 100; metrics y288 and height 180; lower panels y502 | Sidebar 380; topbar 100; metrics y285 and height 181; lower panels y500 |
| Agent | Left pipeline x42/y146, about 706 high; right log/team x866 | Pipeline x42/y132, 706 high; right log/team x866 |
| Decision | Banner starts y108, height 165; lower analysis y352 | Banner y132, height 165; lower analysis y373 |

## Review and corrections

- **Landing:** Rebuilt layered indigo gradient, custom lit vector emblem/orbital paths, and original city-lights treatment of NASA/NOAA imagery. Removed a duplicate horizon found in first comparison. Logo, hero content and four capabilities have corresponding placement. The planet framing, typeface, lighting falloff and 3D silhouette are visually close but not identical; the assets were created independently. The parent-brand line was kept out of the competition-facing application, and the reference sign-in is replaced with a functional Workspace link because this local demo requires no account. Watch demo opens a real 17.76 s silent walkthrough, not an asserted two-minute video.
- **Command:** Preserved sidebar rhythm, mountain illustration, four cards, and active/recent activity next to insights. Actual timing, opportunity counts and user settings replace illustrative numbers and the reference portrait. Long titles and the real View run control can increase the lower panel height (419 vs about 366 in the captured session). The history section continues below the reference crop.
- **Agent:** Real state and evidence feed the five-point pipeline, live log, role cards, and orchestrator. There are separate active and completed screenshots. Elapsed time and progress come from the actual run; not the reference's 02:34 or 68%. New research/cancel/retry and keyboard-friendly tabs are functional additions.
- **Decision:** Real eligibility, funding, source-linked evidence and distinct risk/fit dimensions replace the mock 92% recommendation and unsupported location in the reference. The icon is original and does not imply CERN endorsement. Tabs, fit meters and violet recommendation retained. The human decision form below the reference is an intentional functional addition. The test profile and approvals in screenshots are QA examples only.

Desktop and mobile screenshots, responsive spot widths, reduced motion, focus and visible input labels are covered; no WCAG certification or pixel-perfect claim. The reference comparison images are private QA copies, not runtime images or public submission assets.
