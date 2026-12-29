"""OpenAI Codex generated this optional browser test. It never uses the regular database."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import create_app


def run(port):
    url = f"http://127.0.0.1:{port}/"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.getenv("QUORUM_CHROMIUM"))
        c = b.new_page(viewport={"width": 1280, "height": 880})
        d = b.new_page(viewport={"width": 375, "height": 812})
        errors = []
        for page in (c, d):
            page.set_default_timeout(8500)
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on(
                "response",
                lambda r: errors.append(r.status) if r.status >= 400 else None,
            )
            page.goto(url)

        def click(page, label):
            page.get_by_text(label, exact=True).first.click()

        def fill(page, **kw):
            for k, v in kw.items():
                page.locator("[name=" + k + "]").fill(v)

        def width(page):
            assert page.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            ), page.url

        def wait(page, label):
            page.get_by_text(label, exact=True).first.wait_for()

        click(c, "Create room")
        fill(
            c,
            conference="Test Conference",
            committee="Social, Humanitarian and Cultural Committee",
            name="Test Chair",
            password="temporary password",
        )
        c.locator(".stack button").click()
        c.locator(".code").wait_for()
        code = c.locator(".code b").inner_text()
        c.locator("[data-dialog=invite]").click()
        wait(c, "Copy registration link")
        c.keyboard.press("Escape")
        click(d, "Join room")
        fill(d, code=code, name="Test Delegate", password="temporary password")
        d.select_option("select", "QA")
        d.locator(".stack button").click()
        wait(d, "Awaiting chair approval")
        c.locator('nav a[href="/room/delegates"]').click()
        wait(c, "Approve")
        click(c, "Approve")
        c.select_option("select", "voting")
        click(c, "Save")
        wait(d, "Present & voting")
        click(c, "Floor")
        click(c, "New vote")
        fill(c, title="Test food security")
        c.select_option("select[name=rule]", "Two-thirds")
        click(c, "Open voting for 1")
        wait(d, "Against")
        width(d)
        assert d.get_by_text("Abstain", exact=True).count() == 0
        click(d, "For")
        click(d, "Submit ballot")
        wait(d, "Ballot recorded. Results will appear when voting closes.")
        wait(c, "100% participation")
        click(c, "Close voting")
        click(c, "Close and publish")
        wait(c, "Passed")
        wait(d, "Passed")
        click(d, "Records")
        width(d)
        with c.expect_download() as dl:
            click(c, "Export CSV")
        assert "Test food security" in open(dl.value.path()).read()
        for x in (c, d):
            click(x, "Delegates")
            width(x)
            x.fill("[data-search]", "abcxyz")
            wait(x, "No matching delegates.")
            x.fill("[data-search]", "qatar")
            x.click(".identity")
            click(x, "Sign out")
            width(x)
        assert not errors, errors
        print(
            "PASS: create, register, approve, attend, start, poll, confirm ballot, publish, sync, CSV, search, sign out. No page errors."
        )
        b.close()


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        server = make_server("127.0.0.1", 0, create_app(temp), threaded=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            run(server.server_port)
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
