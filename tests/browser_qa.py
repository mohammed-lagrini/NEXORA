"""Cloud/local Chromium verification with an isolated server and optional silent demo capture."""
from contextlib import ExitStack
import json, os, re, shutil, subprocess, tempfile, time, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
out=Path(os.environ.get("NEXORA_QA_OUTPUT",root/"screenshots")).resolve()
out.mkdir(parents=True,exist_ok=True)
viewports={"desktop":{"width":1672,"height":941},"mobile":{"width":390,"height":844}}
checks=[]
timing=[]
geometry={}
with ExitStack() as stack:
    scratch=Path(stack.enter_context(tempfile.TemporaryDirectory()))
    env={**os.environ,"NEXORA_DB":str(scratch/"browser.sqlite3"),"PORT":"0","NEXORA_MODEL_RUNTIME":"","PYTHONDONTWRITEBYTECODE":"1"}
    process=stack.enter_context(subprocess.Popen([sys.executable,"-m","backend"],cwd=root,env=env,stdout=subprocess.PIPE,text=True))
    stack.callback(process.terminate)
    base=re.search(r"http://127\.0\.0\.1:[0-9]+",process.stdout.readline()).group()
    p=stack.enter_context(sync_playwright())
    binary=os.environ.get("NEXORA_CHROMIUM") or None
    browser=p.chromium.launch(executable_path=binary,args=["--no-sandbox"])
    stack.callback(browser.close)
    def protect(context):
        errors=[]; blocked=[]; http=[]
        def guard(route):
            if route.request.url.startswith(base+"/"): route.continue_()
            else:
                blocked.append(route.request.url)
                route.abort()
        context.route("**/*",guard)
        context.on("response",lambda r: http.append((r.status,r.url)) if r.status>=400 else None)
        page=context.new_page()
        page.set_default_timeout(7000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        return page,errors,blocked,http
    def go(page, route):
        start=time.perf_counter()
        response=page.goto(base+"/"+route)
        if response: assert response.ok
        page.locator("main h1,.focus-top h1").first.wait_for(state="visible")
        page.evaluate("document.fonts.ready")
        timing.append({"route":route or "landing","viewport":page.viewport_size["width"],"heading_visible_ms":round((time.perf_counter()-start)*1000,2)})
    def click(page,label,exact=True):
        page.get_by_role("button",name=label,exact=exact).first.click()
    def read(page,path):
        return page.request.get(base+path).json()
    def export(page, sid):
        report=page.request.get(base+"/api/sessions/"+sid+"/export")
        return report.status==200 and "Human review required" in report.text() and report.headers.get("content-disposition","").startswith("attachment")
    desktop=browser.new_context(viewport=viewports["desktop"],device_scale_factor=1,reduced_motion="reduce")
    page,errors,blocked,http=protect(desktop)
    go(page,"")
    page.keyboard.press("Tab")
    active=page.evaluate("document.activeElement.textContent.trim()")
    assert active=="Skip to content",active
    page.keyboard.press("Enter")
    assert page.evaluate("document.activeElement.id")=="main-content"
    checks.append("Landing skip link moves focus to main")
    page.locator("a").filter(has_text="Try for free").first.click()
    page.wait_for_url("**/#discover")
    checks.append("Landing CTA opens the real workspace")
    go(page,"#discover")
    page.locator("#research-query").fill("Find research internships in AI and computing for students")
    page.locator("#research-mode").select_option("historical")
    page.locator("#research-form").evaluate("(f)=>f.scrollIntoView({block:'nearest'})")
    click(page,"Start research")
    page.wait_for_url("**/#agents/*")
    current=page.locator(".timeline li.current")
    current.first.wait_for(state="visible")
    page.screenshot(path=str(out/"desktop-agent-run-active.png"),full_page=True,animations="disabled")
    checks.append("Captured the actual active research pipeline")
    for _ in range(35):
        q=read(page,"/api/state")["sessions"]
        if q and q[0]["status"]=="completed": break
        page.wait_for_timeout(120)
    assert q and q[0]["status"]=="completed",q
    run=q[0]
    assert len(run["events"])>=10 and run["results"] and run["evidence"]
    assert all(c.get("url","").startswith("https://") for c in run["evidence"])
    for tab in ("Evidence","Logs","Output","Run"):
        selected=page.get_by_role("tab",name=tab,exact=True)
        selected.click()
        assert selected.get_attribute("aria-selected")=="true"
    assert export(page,run["id"])
    checks.append("Browser starts real research with evidence, usable tabs and report export")
    key=next((x["id"] for x in run["results"] if "CERN" in x["title"] and "2027" in x["title"]),run["results"][0]["id"])
    default_routes={"landing":"","command-center":"#command","agent-workspace":"#agents","opportunities":"#opportunities",
                 "decision-center":"#decision/"+key,"knowledge-base":"#knowledge","history-and-plans":"#plans",
                 "new-research":"#discover","product-guide":"#docs","profile":"#profile"}
    go(page,"#decision/"+key)
    with page.expect_response(lambda r:r.url.endswith("/api/decisions") and r.request.method=="POST"):
        click(page,"Save")
    assert any(d["status"]=="saved" for d in read(page,"/api/state")["decisions"])
    with page.expect_response(lambda r:r.url.endswith("/api/decisions") and r.request.method=="POST"):
        click(page,"Add to plan")
    assert any(d["status"]=="approved" and d["local_only"] and d.get("plan") for d in read(page,"/api/state")["decisions"])
    checks.append("Saving and approving persist a local-only decision and checklist")
    go(page,"#opportunities")
    page.locator("#opp-search").fill("CERN")
    assert page.locator("#opp-results").get_by_text("Y Combinator",exact=False).count()==0
    assert page.locator("#opp-results").get_by_text("CERN",exact=False).count()>0
    go(page,"#knowledge")
    page.locator("#knowledge-title").fill("Local QA note")
    page.locator("#knowledge-file").set_input_files({"name":"source.txt","mimeType":"text/plain","buffer":b"Browser imported local evidence."})
    expect(page.locator("#knowledge-text")).to_have_value("Browser imported local evidence.")
    with page.expect_response(lambda r:r.url.endswith("/api/knowledge") and r.request.method=="POST"):
        click(page,"Save knowledge")
    page.get_by_text("Local QA note",exact=True).wait_for()
    assert any(k["kind"]=="user-provided; unverified" for k in read(page,"/api/state")["knowledge"])
    go(page,"#profile")
    page.locator("#profile-country").fill("Morocco")
    page.locator("#profile-student").select_option("yes")
    page.locator("#profile-semesters").fill("1")
    page.locator("#profile-budget").fill("0")
    with page.expect_response(lambda r:r.url.endswith("/api/profile") and r.request.method=="POST"):
        click(page,"Save profile")
    assert read(page,"/api/state")["profile"]["semesters"]==1
    checks.append("Browser opportunity search, local text import and profile persistence")
    video_path=root/"frontend"/"assets"/"nexora-demo.webm"
    if video_path.is_file():
        go(page,"")
        page.get_by_role("link",name="Watch demo",exact=True).click()
        page.wait_for_url("**/#demo")
        movie=page.locator("video")
        movie.evaluate("v=>{v.muted=true;return v.play()}")
        for _ in range(15):
            page.wait_for_timeout(90)
            if movie.evaluate("v=>v.currentTime")>.25: break
        assert movie.evaluate("v=>v.currentTime")>.25
        movie.evaluate("v=>v.pause()")
        checks.append("Watch demo plays an actual local browser recording")
        default_routes["demo-video"]="#demo"
    for name,size in viewports.items():
        c=browser.new_context(viewport=size,device_scale_factor=1,reduced_motion="reduce")
        a,e,b,s=protect(c)
        for path,route in default_routes.items():
            go(a,route)
            assert a.evaluate("document.documentElement.scrollWidth<=innerWidth"),(name,path)
            animated=a.evaluate("document.getAnimations().filter(a=>a.effect?.getTiming().iterations===Infinity&&a.playState==='running').length")
            assert animated==0,(name,path,animated)
            unnamed=a.locator("input:not([type=hidden]),select,textarea").evaluate_all("""els=>els.filter(el=>el.getClientRects().length&&!(el.labels?.length||el.getAttribute('aria-label')||el.getAttribute('aria-labelledby'))).map(el=>el.id||el.outerHTML.slice(0,90))""")
            assert not unnamed,(name,path,unnamed)
            if name=="desktop":
                selector_map={
                    "landing":[".marketing-nav",".hero-copy",".hero-art",".capabilities"],
                    "command-center":[".sidebar",".topbar",".greeting",".metrics",".duo",".home-lower"],
                    "agent-workspace":[".focus-top",".timeline",".pipeline-side"],
                    "decision-center":[".focus-top",".op-banner",".op-tabs",".op-layout"],
                }
                if path in selector_map:
                    geometry[path]={query:a.locator(query).first.bounding_box() for query in selector_map[path]}
            a.screenshot(path=str(out/f"{name}-{path}.png"),full_page=True,animations="disabled")
            checks.append(f"{name}: {path}: heading, layout, labels and reduced motion")
        assert not e and not b and not s,(e,b,s)
        c.close()
    for width in (320,768,1280):
        c=browser.new_context(viewport={"width":width,"height":920},reduced_motion="reduce")
        a,e,b,s=protect(c)
        for path in ("","#command","#agents","#decision/"+key):
            go(a,path)
            assert a.evaluate("document.documentElement.scrollWidth<=innerWidth"),(width,path)
        assert not e and not b and not s,(e,b,s)
        c.close()
    checks.append("320, 768 and 1280 px: no horizontal overflow on four reference views")
    assert not errors and not blocked and not http,(errors,blocked,http)
    desktop.close()
    if os.environ.get("NEXORA_RECORD"):
        c=browser.new_context(viewport={"width":1280,"height":720},reduced_motion="reduce",record_video_dir=str(scratch),record_video_size={"width":1280,"height":720})
        a,e,b,s=protect(c)
        go(a,"")
        a.wait_for_timeout(1700)
        go(a,"#command"); a.wait_for_timeout(1700)
        go(a,"#discover")
        a.locator("#research-query").press_sequentially("Find research internships in computing",delay=27)
        click(a,"Start research"); a.wait_for_timeout(2200)
        a.get_by_role("tab",name="Evidence",exact=True).click(); a.wait_for_timeout(1800)
        a.get_by_role("tab",name="Output",exact=True).click(); a.wait_for_timeout(1700)
        go(a,"#decision/"+key); a.wait_for_timeout(2000)
        click(a,"Add to plan")
        x=a.get_by_role("button",name=re.compile(r"^(Confirm|Approve)",re.I))
        if x.count() and x.first.is_visible(): x.first.click()
        a.wait_for_timeout(1800)
        go(a,"#plans"); a.wait_for_timeout(1800)
        video=a.video
        c.close()
        dest=Path(os.environ["NEXORA_RECORD"]).resolve()
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(video.path(),dest)
        assert not e and not b and not s,(e,b,s)
        checks.append("Silent local screen recording: end-to-end flow")
    data={"chromium_version":browser.version,"checks":checks,"timing":timing,"geometry":geometry,"no_browser_errors":True,"no_unapproved_browser_network":True}
    (out/"browser-results.json").write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps({"checks":len(checks),"screen_captures":len(list(out.glob("*.png"))),"chromium":browser.version},indent=2))
