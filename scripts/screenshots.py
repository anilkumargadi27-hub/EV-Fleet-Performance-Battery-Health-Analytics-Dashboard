"""Browser acceptance checks. Run against a local or a deployed Streamlit URL."""

import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright


def check(url: str) -> None:
    folder = Path("reports/screenshots")
    folder.mkdir(exist_ok=True, parents=True)
    errors = []
    with sync_playwright() as engine:
        browser = engine.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(
            viewport={"width": 1440, "height": 1040}, ignore_https_errors=False
        )
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda msg: errors.append(msg.text) if msg.type == "error" else None,
        )
        page.goto(url, timeout=120000)
        page.locator(".tiles").first.wait_for(timeout=105000)
        links = page.locator('[data-testid="stPageLink-NavLink"]')
        for i in range(10):
            name = links.nth(i).locator("p").inner_text()
            start = time.perf_counter()
            if i:
                links.nth(i).click()
            page.locator(".head b").get_by_text(name, exact=True).or_(
                page.locator(".head b", has_text=name)
            ).first.wait_for()
            page.wait_for_timeout(900)
            if (
                page.locator("[data-testid=stAlertContainer]")
                .filter(has_text="could not load")
                .count()
            ):
                raise AssertionError(name)
            print(name, round(time.perf_counter() - start, 2), page.url, flush=True)
            assert page.locator(".panel").count()
            if i < 9:
                page.screenshot(path=folder / f"{i+1:02}.jpg", quality=86)
            if i == 6:
                before = page.locator(".value").first.inner_text()
                page.locator("[role=slider]").first.press("ArrowRight")
                page.wait_for_function(
                    "v=>document.querySelector('.value').innerText!==v",
                    arg=before,
                    timeout=15000,
                )
        links.first.click()
        page.locator(".head b", has_text="Command Center").wait_for()
        page.locator("[data-testid=stSelectbox]").first.locator("input").fill("Pune")
        page.keyboard.press("Enter")
        page.locator(".sub", has_text="16 vehicles").wait_for(timeout=15000)
        page.get_by_text("Light mode", exact=True).click()
        page.wait_for_timeout(650)
        page.screenshot(path="/tmp/light.jpg")
        mob = browser.new_page(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
        )
        mob.goto(url)
        mob.locator(".tiles").wait_for(timeout=105000)
        mob.wait_for_timeout(1100)
        mob.screenshot(path=folder / "10-mobile.jpg", quality=90)
        assert mob.evaluate("document.documentElement.scrollWidth<=innerWidth")
        print("Page errors", errors)
        browser.close()
        assert not errors


if __name__ == "__main__":
    check(os.getenv("APP_URL", "http://127.0.0.1:8501"))
