"""Pictures of the real editor. Usage: screens.py PORT VERSION"""
import sys,httpx
from playwright.sync_api import sync_playwright
B=f"http://127.0.0.1:{sys.argv[1]}"; c=httpx.Client(base_url=B,timeout=30); r=c.get("/api/v1/auto_login"); c.headers["Authorization"]="Bearer "+(r.json().get("access_token") or c.cookies.get("access_token_lf"))
F=[f for f in c.get("/api/v1/flows/?get_all=true&header_flows=true").json() if f["name"].startswith("geodesia")]; print(len(F),"flows")
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome"); g=b.new_page(viewport={"width":1500,"height":950}); g.goto(f"{B}/flow/{F[-1]['id']}"); g.wait_for_selector(".react-flow__node",timeout=30000); g.wait_for_timeout(2500)
    for t in ("Got It","Got it","Close"):
        if g.get_by_text(t,exact=True).count(): g.get_by_text(t,exact=True).first.click()
    print("nodes",g.locator(".react-flow__node").count(),"links drawn",g.locator(".react-flow__edge").count())
    d=g.get_by_test_id("disclosure-geodesia eos"); d.scroll_into_view_if_needed(); d.click(); g.wait_for_timeout(700); print("menu:",g.evaluate("()=>[...document.querySelectorAll('[data-testid^=geodesia_eos_][data-testid$=_draggable]')].map(x=>x.innerText.trim())"))
    if g.get_by_text("Dismiss",exact=True).count(): g.get_by_text("Dismiss",exact=True).first.click()
    g.keyboard.press("Control+1"); g.wait_for_timeout(500); g.locator(".react-flow__pane").click(position={"x":600,"y":20}); g.mouse.move(800,500)
    for _ in range(8): g.keyboard.down("Control"); g.mouse.wheel(0,120); g.keyboard.up("Control"); g.wait_for_timeout(60)
    if not g.get_by_test_id("geodesia_eos_eos load documents_draggable").count(): d.click()
    g.wait_for_timeout(800); g.screenshot(path=f"screenshots/editor_{sys.argv[2]}.png")
    x=g.get_by_test_id("geodesia_eos_eos load documents_draggable")
    if not x.count(): d.click(); g.wait_for_timeout(700)
    x.scroll_into_view_if_needed(); x.drag_to(g.locator(".react-flow__pane"),target_position={"x":500,"y":650}); g.wait_for_timeout(1500); print("after dragging EOS Load documents: nodes",g.locator(".react-flow__node").count()); b.close()
