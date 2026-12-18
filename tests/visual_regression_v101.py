"""Pixel regression against the supplied V1.0 source for approved, unchanged surfaces."""
from contextlib import ExitStack
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json,os,re,subprocess,sys,tempfile
from playwright.sync_api import sync_playwright

old=Path(sys.argv[1]).resolve()
new=Path(__file__).resolve().parents[1]
out=Path(sys.argv[2])
screens={}
with ExitStack() as stack:
    scratch=Path(stack.enter_context(tempfile.TemporaryDirectory()))
    roots={}
    for label,folder in {"baseline":old,"update":new}.items():
        env={**os.environ,"PORT":"0","NEXORA_DB":str(scratch/f"{label}.sqlite3"),"PYTHONDONTWRITEBYTECODE":"1","NEXORA_LLM_PROVIDERS":"deterministic","NEXORA_MODEL_RUNTIME":""}
        service=stack.enter_context(subprocess.Popen([sys.executable,"-m","backend"],cwd=folder,env=env,stdout=subprocess.PIPE,text=True))
        stack.callback(service.terminate)
        roots[label]=re.search(r"http://127\.0\.0\.1:\d+",service.stdout.readline()).group()
    p=stack.enter_context(sync_playwright())
    chrome=p.chromium.launch(executable_path=os.environ.get("NEXORA_CHROMIUM"),args=["--no-sandbox"])
    stack.callback(chrome.close)
    for width,height in [(390,844),(1672,941)]:
        for scenario in ("landing","command","decision"):
            views={}
            for name,url in roots.items():
                c=chrome.new_context(viewport={"width":width,"height":height},locale="en-US",timezone_id="UTC",reduced_motion="reduce")
                page=c.new_page()
                page.clock.set_fixed_time(datetime(2026,12,18,16,45,tzinfo=timezone.utc))
                route=""; selector="h1"
                if scenario=="command": route="#command";selector=".metrics .value strong"
                if scenario=="decision": route="#decision/cern-openlab-2027";selector=".op-banner h2"
                page.goto(url+"/"+route)
                page.locator(selector).first.wait_for()
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(200)
                views[name]=sha256(page.screenshot(animations="disabled")).hexdigest()
                c.close()
            assert views["baseline"]==views["update"],(width,scenario,views)
            screens[f"{width}-{scenario}"]=views
    out.write_text(json.dumps({"chromium":chrome.version,"identical":len(screens),"screens":screens},indent=2)+"\n")
    print(len(screens),"byte-identical PNG screenshot pairs")
