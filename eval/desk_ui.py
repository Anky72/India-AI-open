"""After building web/dist, run against a local server with JOBS=false and a disposable empty DB."""
from playwright.sync_api import sync_playwright
import os
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
 page=browser.new_page()
 page.set_default_timeout(4500)
 page.goto("http://127.0.0.1:8098/")
 page.locator("input").fill(os.environ["OPS_PASSWORD"])
 page.get_by_text("Open workspace",exact=True).click()
 page.get_by_text("Recovery desk",exact=True).wait_for()
 page.get_by_role("region",name="Report filters").wait_for()
 page.get_by_label("Report",exact=True).select_option("auto")
 page.get_by_text("Recovery funnel",exact=False).first.click()
 page.get_by_text("Test a failure",exact=False).first.click()
 page.get_by_text("Lost acknowledgement",exact=True).click()
 page.get_by_text("Verified in TMS history",exact=False).first.wait_for()
 for width in (390,1024,1280,1440):
  page.set_viewport_size(dict(width=width,height=900))
  assert page.evaluate("document.body.scrollWidth")<=width
  assert page.locator(".metrics").evaluate("e=>e.scrollWidth<=e.clientWidth")
  print("PASS report and failure lab",width)
 browser.close()
