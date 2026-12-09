from playwright.sync_api import expect, sync_playwright


def main():
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 375, "height": 850})
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.on("dialog", lambda dialog: dialog.accept())
        page.add_init_script(
            """localStorage.setItem('dako-social-v1', JSON.stringify({
              ig: '123', style: '친절하게', model: 'test-model',
              comments: [{id:'42', username:'friend', text:'좋아요!',
                timestamp:'2026-01-01T10:00:00Z', status:'미답변 후보',
                postCaption:'사진', postUrl:'https://www.instagram.com/p/test/',
                draft:'기존 초안', sendLock:null}],
              contacts:{friend:{name:'friend', done:false}}, history:[]
            }));
            localStorage.setItem('dako-device-credentials-v1',
              JSON.stringify({token:'test-token', key:'test-key'}));"""
        )
        posts = []

        def meta(route):
            request = route.request
            if request.method == "POST":
                posts.append(request.post_data_json)
                route.fulfill(json={"id": "900"})
            elif "/123/media" in request.url:
                route.fulfill(json={"data": [{"id": "88", "caption": "사진", "permalink": "https://www.instagram.com/p/test/"}]})
            elif "/88/comments" in request.url:
                route.fulfill(json={"data": [{"id": "42", "username": "friend", "text": "좋아요!", "timestamp": "2026-01-01T10:00:00Z"}]})
            elif "/42/replies" in request.url:
                route.fulfill(json={"data": [{"id": "900", "username": "dako_bubu", "timestamp": "2026-01-02T10:00:00Z"}] if posts else []})
            else:
                route.fulfill(json={"id": "123", "username": "dako_bubu"})

        page.route("https://graph.facebook.com/**", meta)
        page.route("https://generativelanguage.googleapis.com/**", lambda route: route.fulfill(
            json={"candidates": [{"content": {"parts": [{"text": "감사합니다!"}]}}]}
        ))
        page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
        assert page.title() == "잇답"
        assert "'unsafe-inline'" not in page.locator(
            'meta[http-equiv="Content-Security-Policy"]'
        ).get_attribute("content")
        assert page.locator(".stats strong").first.inner_text() == "1"
        for width in (320, 375, 768, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {width}"
        page.set_viewport_size({"width": 375, "height": 850})
        page.locator("#menuToggle").click()
        page.locator('nav button[data-tab="comments"]').click()
        assert page.locator("#comments h2").evaluate("el => el === document.activeElement")
        assert page.get_by_label("내 답글").input_value() == "기존 초안"
        page.get_by_text("AI 답글 만들기").click()
        expect(page.get_by_label("내 답글")).to_have_value("감사합니다!")
        page.get_by_text("확인 후 Instagram에 등록").click()
        page.get_by_text("등록 및 재조회 확인됨").wait_for()
        assert posts == [{"message": "감사합니다!"}]
        page.locator("#menuToggle").click()
        page.locator('nav button[data-tab="history"]').click()
        assert page.get_by_text("Instagram 재조회 확인").is_visible()
        stored = page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1'))")
        assert stored["comments"][0]["sendLock"]["state"] == "confirmed"
        assert stored["history"][0]["replyId"] == "900"
        page.locator("#menuToggle").click()
        page.locator('nav button[data-tab="home"]').click()
        page.get_by_text("댓글 불러오기").click()
        expect(page.locator("#notice")).to_contain_text("완료했습니다")
        assert page.locator(".stats strong").first.inner_text() == "0"
        page.locator("#menuToggle").click()
        page.locator('nav button[data-tab="comments"]').click()
        page.get_by_label("댓글 상태").select_option("all")
        assert page.locator("#commentList").get_by_text("답변 있음").is_visible()
        page.locator("#menuToggle").click()
        page.locator('nav button[data-tab="contacts"]').click()
        page.get_by_label("소통할 계정").select_option("friend")
        assert page.get_by_text("Instagram 프로필 열기").is_visible()
        page.locator("#menuToggle").click()
        page.locator('nav button[data-tab="settings"]').click()
        assert page.get_by_label("Instagram 계정 숫자 ID").input_value() == "123"
        page.locator("#menuToggle").click()
        page.keyboard.press("Escape")
        assert page.locator("#mainNav").is_hidden()
        assert not errors, errors
        print("PASS: persisted state, responsive layouts, navigation, AI, publication, verification, sync, contacts")
        context.close()

        lock_context = browser.new_context()
        lock_page = lock_context.new_page()
        lock_page.on("dialog", lambda dialog: dialog.accept())
        lock_page.add_init_script(
            """localStorage.setItem('dako-social-v1', JSON.stringify({
              ig:'123', style:'', model:'test-model',
              comments:[{id:'42', username:'friend', text:'좋아요!',
                timestamp:'2026-01-01T10:00:00Z', status:'미답변 후보',
                draft:'보낼 답글', sendLock:null}],
              contacts:{friend:{name:'friend', done:false}}, history:[]
            }));
            localStorage.setItem('dako-device-credentials-v1',
              JSON.stringify({token:'test-token', key:'test-key'}));"""
        )
        attempted_posts = []
        lock_page.route("https://graph.facebook.com/**", lambda route: (
            attempted_posts.append(route.request.url),
            route.fulfill(status=503, json={"error": {"code": 2}}),
        ))
        lock_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
        lock_page.locator("#menuToggle").click()
        lock_page.locator('nav button[data-tab="comments"]').click()
        lock_page.get_by_text("확인 후 Instagram에 등록").click()
        expect(lock_page.get_by_text("Instagram에서 확인함 · 잠금 해제")).to_be_visible()
        assert len(attempted_posts) == 1
        assert lock_page.evaluate(
            "JSON.parse(localStorage.getItem('dako-social-v1')).comments[0].sendLock.state"
        ) == "unknown"
        assert not lock_page.get_by_text("확인 후 Instagram에 등록").is_visible()
        print("PASS: failed publication remains locked against duplicate posts")
        lock_context.close()

        offline = browser.new_context()
        offline_page = offline.new_page()
        offline_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
        offline_page.evaluate("async () => { await navigator.serviceWorker.register('./sw.js'); await navigator.serviceWorker.ready; }")
        offline_page.reload(wait_until="networkidle")
        offline.set_offline(True)
        offline_page.reload(wait_until="domcontentloaded")
        assert offline_page.title() == "잇답"
        expect(offline_page.locator("#menuToggle")).to_be_visible(timeout=5000)
        print("PASS: production service-worker offline reload")
        offline.close()
        browser.close()


if __name__ == "__main__":
    main()
