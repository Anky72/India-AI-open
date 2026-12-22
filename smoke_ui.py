from playwright.sync_api import sync_playwright
import os
from dotenv import load_dotenv

load_dotenv()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    desk = b.new_page()
    desk.set_default_timeout(25000)
    desk.goto(os.getenv("APP_URL", "http://localhost:8000"))
    desk.get_by_text("Recovery desk", exact=True).wait_for()
    assert desk.locator('input[type="password"]').count() == 0

    def click(t):
        desk.get_by_text(t, exact=True).first.click()

    click("Demo chat")
    with desk.expect_response("**/api/demo", timeout=40000) as result:
        click("Create sandbox NDR")
    assert result.value.ok
    token = result.value.json()["conversation_id"]
    a = desk.locator(f'a[href="/#{token}"]')
    a.wait_for()
    phone = b.new_page(viewport=dict(width=390, height=844))
    phone.goto(a.evaluate("a=>a.href"))
    click("Take over")
    desk.get_by_placeholder("Type a message").fill("Testing takeover")
    desk.get_by_label("Send message").click()
    phone.get_by_text("Testing takeover", exact=False).wait_for()
    assert phone.evaluate("document.body.scrollWidth") <= 390
    click("Release")
    click("Timeline")
    desk.get_by_text("Automation resumed", exact=True).wait_for()
    desk.get_by_placeholder("Search AWB").fill("NO-MATCH")
    desk.get_by_text("No matching shipments").wait_for()
    desk.get_by_placeholder("Search AWB").fill("")
    desk.get_by_label("reason", exact=True).select_option("CUSTOMER_NOT_REACHABLE")
    desk.locator("a").first.wait_for()
    if os.getenv("SCREENSHOT_DIR"):
        from pathlib import Path
        folder = Path(os.environ["SCREENSHOT_DIR"])
        folder.mkdir(parents=True, exist_ok=True)
        desk.set_viewport_size(dict(width=1460, height=1100))
        desk.get_by_text("Recovery desk", exact=True).wait_for()
        desk.screenshot(path=folder / "Operations-Desk.png", full_page=True)
        phone.screenshot(path=folder / "Customer-Chat.png")
    print("PASS: direct dashboard, demo, 390px chat, takeover, live reply, release, timeline")
    b.close()
