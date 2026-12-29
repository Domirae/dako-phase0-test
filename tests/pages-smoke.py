import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
PREFIX = "/dako-phase0-test/"


class PagesHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not self.path.startswith(PREFIX):
            self.send_error(404)
            return
        self.path = "/" + self.path[len(PREFIX):]
        super().do_GET()


def main():
    handler = functools.partial(PagesHandler, directory=str(ROOT / "dist"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}{PREFIX}"
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            failures = []
            page.on("pageerror", lambda error: failures.append(str(error)))
            page.on(
                "response",
                lambda response: failures.append(f"{response.status} {response.url}")
                if response.status >= 400 else None,
            )
            page.goto(url, wait_until="networkidle")
            expect(page.locator("#menuToggle")).to_be_visible()
            assert page.locator('meta[name="mobile-web-app-capable"]').get_attribute("content") == "yes"

            manifest_url = urljoin(url, page.locator('link[rel="manifest"]').get_attribute("href"))
            response = context.request.get(manifest_url)
            assert response.ok
            manifest = response.json()
            for icon in manifest["icons"]:
                response = context.request.get(urljoin(manifest_url, icon["src"]))
                assert response.ok
                assert response.headers["content-type"].startswith("image/png")
            for selector in ('link[rel="icon"]', 'link[rel="apple-touch-icon"]'):
                response = context.request.get(urljoin(url, page.locator(selector).get_attribute("href")))
                assert response.ok

            page.evaluate("async () => { await navigator.serviceWorker.register('./sw.js'); await navigator.serviceWorker.ready; }")
            page.reload(wait_until="networkidle")
            direct = context.new_page()
            direct.goto(url + "#guide", wait_until="domcontentloaded")
            expect(direct.get_by_role("heading", name="Instagram 연결 가이드")).to_be_visible()
            assert url + "#guide" in direct.get_by_label("Muse에게 보낼 안내 문구").input_value()
            direct.close()
            context.set_offline(True)
            page.reload(wait_until="domcontentloaded")
            expect(page.locator("#menuToggle")).to_be_visible(timeout=5000)
            page.evaluate("sessionStorage.setItem('itdap-splash-seen', '1')")
            page.reload(wait_until="domcontentloaded")
            page.get_by_role("button", name="계정 연결 방법 알아보기").click()
            expect(page.get_by_role("heading", name="Instagram 연결 가이드")).to_be_visible()
            page.reload(wait_until="domcontentloaded")
            expect(page.get_by_role("heading", name="Instagram 연결 가이드")).to_be_visible()
            assert not failures, json.dumps(failures, ensure_ascii=False)
            print("PASS: Pages subpath, app assets, manifest icons, and offline reload")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == "__main__":
    main()
