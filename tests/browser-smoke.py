from playwright.sync_api import expect, sync_playwright


def confirm_sheet(page, label=None):
    sheet = page.locator(".confirm-sheet")
    expect(sheet).to_be_visible()
    if label:
        expect(sheet.locator(".confirm-ok")).to_have_text(label)
    sheet.locator(".confirm-ok").click()
    expect(sheet).to_be_hidden()


def swipe_left(page, selector):
    page.evaluate("""(selector) => {
      const row = document.querySelector(selector);
      const box = row.getBoundingClientRect();
      const y = box.top + box.height / 2;
      const touch = (x) => new Touch({ identifier: 1, target: row, clientX: x, clientY: y });
      row.dispatchEvent(new TouchEvent('touchstart', { touches: [touch(box.right - 10)], bubbles: true }));
      for (const x of [box.right - 40, box.right - 90, box.right - 150]) {
        row.dispatchEvent(new TouchEvent('touchmove', { touches: [touch(x)], bubbles: true }));
      }
      row.dispatchEvent(new TouchEvent('touchend', { changedTouches: [touch(box.right - 150)], bubbles: true }));
    }""", selector)


def other_account_smoke(browser):
    other = browser.new_context()
    other_page = other.new_page()
    other_page.add_init_script(
        """if (!localStorage.getItem('dako-social-v1')) localStorage.setItem('dako-social-v1', JSON.stringify({
          ig:'456', comments:[], contacts:{}, history:[]
        }));
        localStorage.setItem('dako-device-credentials-v1', JSON.stringify({token:'test-token'}));
        sessionStorage.setItem('itdap-splash-seen', '1');"""
    )
    account_name = ["Another_Owner"]

    def other_meta(route):
        url = route.request.url
        if "/456/media" in url:
            route.fulfill(json={"data": [{"id": "88", "caption": "사진"}]})
        elif "/88/comments" in url:
            route.fulfill(json={"data": [
                {"id": "1", "username": "another_owner", "text": "내 댓글", "timestamp": "2026-01-02T10:00:00Z"},
                {"id": "2", "username": "dako_bubu", "text": "상대 댓글", "timestamp": "2026-01-01T10:00:00Z"},
            ]})
        elif "/replies" in url:
            route.fulfill(json={"data": [{"id": "9", "username": "ANOTHER_OWNER"}]})
        else:
            route.fulfill(json={"id": "456", "username": account_name[0]})

    other_page.route("https://graph.facebook.com/**", other_meta)
    other_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
    expect(other_page.locator(".header-account")).to_have_count(0)
    other_page.locator("#sync").click()
    expect(other_page.locator("#notice")).to_have_text("댓글 업데이트를 완료했습니다.")
    expect(other_page.locator(".header-account")).to_have_text("@Another_Owner")
    stored = other_page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1'))")
    assert stored["account"] == {"id": "456", "username": "Another_Owner"}
    assert "another_owner" not in stored["contacts"]
    assert "dako_bubu" in stored["contacts"]
    other_page.reload(wait_until="networkidle")
    expect(other_page.locator(".header-account")).to_have_text("@Another_Owner")
    other_page.locator('.bottom-nav button[data-tab="comments"]').click()
    other_page.locator(".filter-chips button").first.click()
    other_page.locator(".comments-list-view .comment-row").first.click()
    expect(other_page.get_by_text("그다음, 답방")).to_have_count(0)
    other_page.get_by_role("button", name="다음 댓글").click()
    expect(other_page.get_by_text("그다음, 답방")).to_be_visible()
    other_page.get_by_label("댓글 목록으로 돌아가기").click()
    other_page.locator('.bottom-nav button[data-tab="home"]').click()
    account_name[0] = None
    other_page.locator("#sync").click()
    expect(other_page.locator("#notice")).to_contain_text("계정 사용자 이름을 확인하지 못했습니다")
    assert len(other_page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1')).comments")) == 2
    other_page.locator("#menuToggle").click()
    other_page.locator('#mainNav button[data-tab="settings"]').click()
    other_page.get_by_label("Instagram 계정 숫자 ID").fill("789")
    other_page.get_by_label("이 기기에 토큰과 키 저장하기").uncheck()
    other_page.get_by_role("button", name="설정 적용").click()
    expect(other_page.locator("#notice")).to_have_text("설정을 적용했습니다.")
    expect(other_page.locator(".header-account")).to_have_count(0)
    other_page.locator('.bottom-nav button[data-tab="comments"]').click()
    other_page.locator(".filter-chips button").first.click()
    other_page.locator(".comments-list-view .comment-row").first.click()
    expect(other_page.get_by_text("답방 대상을 확인하려면 홈에서 댓글을 업데이트해 주세요.")).to_be_visible()
    assert other_page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1')).account") is None
    other.close()
    print("PASS: arbitrary account sync, own-comment filtering, and persisted identity")


def account_login_smoke(browser):
    login = browser.new_context()
    login_page = login.new_page()
    login_page.route("https://graph.facebook.com/**", lambda route: route.fulfill(json={"id": "123", "username": "another_user"}))
    login_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
    expect(login_page.locator("#home .login-screen")).to_be_visible()
    expect(login_page.locator("#home .home-summary")).to_have_count(0)
    login_page.locator("input[name=loginAccountId]").fill("123")
    login_page.locator("input[name=loginMetaToken]").fill("secret-token")
    login_page.get_by_role("button", name="연결하기").click()
    expect(login_page.locator("#notice")).to_contain_text("@another_user 계정에 연결했어요.")
    expect(login_page.locator(".login-card")).to_have_count(0)
    expect(login_page.locator("#home .home-summary")).to_be_visible()
    expect(login_page.locator(".connection-card")).to_contain_text("@another_user 연결됨")
    stored = login_page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1'))")
    assert stored["ig"] == "123"
    assert stored["account"] == {"id": "123", "username": "another_user"}
    assert login_page.evaluate("localStorage.getItem('dako-device-credentials-v1')") is None
    login.close()
    print("PASS: inline account login")


def setup_guide_smoke(browser):
    context = browser.new_context(viewport={"width": 375, "height": 850}, reduced_motion="reduce")
    page = context.new_page()
    page.add_init_script("""sessionStorage.setItem('itdap-splash-seen', '1');
      Object.defineProperty(navigator, 'clipboard', { configurable: true, value: {
        writeText: async (value) => {
          if (window.failCopy) throw new Error('clipboard unavailable');
          window.copiedText = value;
        }
      }});""")
    page.route("https://graph.facebook.com/**", lambda route: route.fulfill(json={"id": "123", "username": "owner"}))
    page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
    expect(page.locator(".bottom-nav")).to_be_visible()
    expect(page.locator("#menuToggle")).to_be_visible()
    page.locator("input[name=loginAccountId]").fill("123")
    page.locator("input[name=loginMetaToken]").fill("test-token")
    page.get_by_role("button", name="계정 연결 방법 알아보기").click()
    expect(page.get_by_role("heading", name="Instagram 연결 가이드")).to_be_focused()
    expect(page.locator(".bottom-nav")).to_be_hidden()
    expect(page.locator("#menuToggle")).to_be_hidden()
    expect(page.locator("#mainNav")).to_be_hidden()
    expect(page.get_by_text("계정과 Facebook 페이지 준비")).to_be_visible()
    expect(page.get_by_text("토큰과 키는 비밀번호처럼 보관하세요")).to_be_visible()
    expect(page.get_by_role("heading", name="Muse와 함께 진행하기")).to_be_visible()
    page.get_by_role("button", name="안내 문구 복사").click()
    expect(page.get_by_role("status").filter(has_text="안내 문구를 복사했어요")).to_be_visible()
    copied = page.evaluate("window.copiedText")
    assert "http://127.0.0.1:4173/#guide" in copied
    assert "토큰, API 키, 비밀번호, 인증 코드" in copied
    assert "test-token" not in copied
    page.evaluate("window.failCopy = true")
    page.get_by_role("button", name="안내 문구 복사").click()
    expect(page.get_by_role("status").filter(has_text="직접 선택해 복사")).to_be_visible()
    expect(page.get_by_label("Muse에게 보낼 안내 문구")).to_be_focused()
    expect(page.get_by_role("progressbar", name="연결 가이드 진행 상황")).to_have_attribute("value", "1")
    expect(page.get_by_role("button", name="이전 단계")).to_be_disabled()
    for width in (320, 375, 768):
        page.set_viewport_size({"width": width, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"guide overflow at step 1, width {width}"
    steps = [
        ("Meta 개발자 앱과 권한 준비", "pages_show_list"),
        ("Instagram 계정 ID와 토큰 확인", "하나의 토큰으로 두 기능이 모두 동작하는지는"),
        ("잇답에서 연결 확인", "각각 확인해야 해요"),
        ("Gemini API 키 준비", "Google AI Studio API 키 열기"),
    ]
    for index, (title, text) in enumerate(steps, start=2):
        page.get_by_role("button", name="다음 단계").click()
        expect(page.get_by_role("heading", name=title)).to_be_focused()
        expect(page.get_by_text(text, exact=False).first).to_be_visible()
        expect(page.get_by_role("progressbar", name="연결 가이드 진행 상황")).to_have_attribute("value", str(index))
        for width in (320, 375, 768):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"guide overflow at step {index}, width {width}"
    page.get_by_role("button", name="이전 단계").click()
    expect(page.get_by_role("heading", name="잇답에서 연결 확인")).to_be_focused()
    page.set_viewport_size({"width": 375, "height": 850})
    page.go_back()
    expect(page.locator(".bottom-nav")).to_be_visible()
    expect(page.locator("#menuToggle")).to_be_visible()
    expect(page.locator("input[name=loginAccountId]")).to_have_value("123")
    expect(page.locator("input[name=loginMetaToken]")).to_have_value("test-token")
    expect(page.get_by_role("button", name="계정 연결 방법 알아보기")).to_be_focused()
    page.go_forward()
    expect(page.get_by_role("heading", name="Instagram 연결 가이드")).to_be_visible()
    expect(page.locator(".bottom-nav")).to_be_hidden()
    expect(page.locator("#menuToggle")).to_be_hidden()
    page.go_back()
    expect(page.locator("input[name=loginMetaToken]")).to_have_value("test-token")
    page.get_by_role("button", name="연결하기").click()
    expect(page.locator(".connection-card")).to_contain_text("@owner")
    page.locator("#menuToggle").click()
    page.locator('#mainNav button[data-tab="settings"]').click()
    page.get_by_role("button", name="계정 연결 가이드").click()
    expect(page.get_by_role("heading", name="Instagram 연결 가이드")).to_be_visible()
    expect(page.locator(".bottom-nav")).to_be_hidden()
    expect(page.locator("#menuToggle")).to_be_hidden()
    expect(page.locator("#mainNav")).to_be_hidden()
    page.get_by_role("button", name="다음 단계").click()
    expect(page.get_by_role("heading", name="Gemini API 키 준비")).to_be_visible()
    page.locator(".guide-actions").get_by_role("button", name="돌아가기").click()
    expect(page.get_by_role("heading", name="설정")).to_be_visible()
    expect(page.locator(".bottom-nav")).to_be_visible()
    expect(page.locator("#menuToggle")).to_be_visible()
    expect(page.get_by_role("button", name="계정 연결 가이드")).to_be_focused()
    context.close()
    print("PASS: setup guide navigation, preserved inputs, and responsive layout")


def direct_guide_smoke(browser):
    context = browser.new_context(viewport={"width": 375, "height": 850}, reduced_motion="reduce")
    page = context.new_page()
    page.goto("http://127.0.0.1:4173/?utm_source=test#guide", wait_until="networkidle")
    expect(page.get_by_role("heading", name="Instagram 연결 가이드")).to_be_visible()
    expect(page.locator(".bottom-nav")).to_be_hidden()
    expect(page.locator("#menuToggle")).to_be_hidden()
    expect(page.locator("#mainNav")).to_be_hidden()
    expect(page.locator(".splash")).to_have_count(0)
    prompt = page.get_by_label("Muse에게 보낼 안내 문구").input_value()
    assert "http://127.0.0.1:4173/#guide" in prompt
    assert "utm_source" not in prompt
    page.locator(".guide-back").click()
    expect(page.locator("#home .login-screen")).to_be_visible()
    expect(page.locator(".bottom-nav")).to_be_visible()
    expect(page.locator("#menuToggle")).to_be_visible()
    assert page.evaluate("location.hash") == ""
    page.reload(wait_until="networkidle")
    expect(page.locator("#home .login-screen")).to_be_visible()
    context.close()
    print("PASS: direct guide link and returning to login")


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
              ig: '123', account: {id:'123', username:'dako_bubu'}, style: '친절하게', model: 'test-model',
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
        fail_reply_check = [False]
        ai_response = ["감사합니다!"]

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
                if fail_reply_check[0]:
                    route.fulfill(status=503, json={"error": {"code": 2}})
                else:
                    route.fulfill(json={"data": [{"id": "900", "username": "dako_bubu", "timestamp": "2026-01-02T10:00:00Z"}] if posts else []})
            else:
                route.fulfill(json={"id": "123", "username": "dako_bubu"})

        page.route("https://graph.facebook.com/**", meta)
        ai_requests = []

        def gemini(route):
            ai_requests.append(route.request.post_data_json["contents"][0]["parts"])
            route.fulfill(json={"candidates": [{"content": {"parts": [{"text": ai_response[0]}]}}]})

        page.route("https://generativelanguage.googleapis.com/**", gemini)
        page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
        assert page.title() == "잇답"
        assert page.locator(".bottom-nav").is_visible()
        assert page.locator(".recent-section").is_visible()
        assert "'unsafe-inline'" not in page.locator(
            'meta[http-equiv="Content-Security-Policy"]'
        ).get_attribute("content")
        expect(page.locator(".stat-card strong").first).to_have_text("1")
        expect(page.locator(".stat-card")).to_contain_text("답변 대기")
        expect(page.locator(".stat-card")).to_contain_text("답방 대기")
        expect(page.locator(".stat-card")).to_contain_text("처리율")
        expect(page.locator("#sync")).to_have_text("댓글 업데이트")
        expect(page.locator(".recent-section .comment-row")).to_contain_text("답변 대기")
        expect(page.locator('.bottom-nav button[data-tab="comments"] .nav-badge')).to_contain_text("1")
        for width in (320, 375, 768, 1024, 1440):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {width}"
        page.set_viewport_size({"width": 375, "height": 850})
        page.locator('.bottom-nav button[data-tab="comments"]').click()
        expect(page.locator("#commentsHeading")).to_be_visible()
        page.locator('.bottom-nav button[data-tab="home"]').click()
        expect(page.locator("#mainNav")).to_be_hidden()
        page.locator("#menuToggle").click()
        expect(page.locator("#mainNav")).to_be_visible()
        page.locator('#mainNav button[data-tab="comments"]').click()
        assert page.locator("#commentsHeading").evaluate("el => el === document.activeElement")
        assert page.locator(".filter-chips button").count() == 4
        assert page.locator(".filter-chips button[aria-pressed=true]").count() == 1
        page.get_by_label("댓글 검색").fill("찾을 수 없는 댓글")
        assert page.locator(".comments-list-view .comment-row").count() == 0
        page.get_by_label("댓글 검색").fill("")
        assert page.locator(".comments-list-view .comment-row").count() == 1
        expect(page.locator(".comments-list-view .comment-row")).to_contain_text("답변 대기")
        page.locator(".comments-list-view .comment-row").click()
        assert page.get_by_role("heading", name="댓글 상세").is_visible()
        expect(page.locator(".comment-card > .tag")).to_have_text("답변 대기")
        page.go_back()
        assert page.locator(".comments-list-view").is_visible()
        page.locator(".comments-list-view .comment-row").click()
        assert page.get_by_label("내 답글").input_value() == "기존 초안"
        assert not page.get_by_text("그다음, 답방").is_visible()
        long_draft = "\n".join(f"답글 {i}: 따뜻한 댓글 정말 감사합니다." for i in range(1, 8))
        ai_response[0] = long_draft
        page.get_by_role("button", name="AI 추천 답글").click()
        confirm_sheet(page, "전송하고 만들기")
        reply_field = page.get_by_label("내 답글")
        expect(reply_field).to_have_value(long_draft)
        reply_field.focus()
        assert reply_field.evaluate("el => el.clientHeight >= el.scrollHeight"), "reply should expand to show all seven lines"
        assert reply_field.evaluate("el => el.clientHeight > 140"), "focused reply should expand beyond its collapsed limit"
        reply_field.fill("감사합니다!")
        ai_response[0] = "감사합니다!"
        reply_prompt = ai_requests[-1][0]["text"]
        assert "상대방의 댓글에 직접 반응" in reply_prompt
        assert '"답장할_상대방의_댓글":"좋아요!"' in reply_prompt
        assert '"참고용_내_게시글":"사진"' in reply_prompt
        page.get_by_role("button", name="확인 후 Instagram에 등록").click()
        expect(page.locator(".confirm-sheet blockquote")).to_have_text("감사합니다!")
        page.keyboard.press("Escape")
        expect(page.locator(".confirm-sheet")).to_be_hidden()
        assert posts == []
        page.get_by_role("button", name="확인 후 Instagram에 등록").click()
        confirm_sheet(page, "등록하기")
        page.get_by_text("등록 및 재조회 확인됨").wait_for()
        assert posts == [{"message": "감사합니다!"}]
        expect(page.locator(".msg.me .bubble")).to_have_text("감사합니다!")
        expect(page.get_by_text("그다음, 답방")).to_be_visible()
        expect(page.get_by_text("게시글을 불러오지 못했어요.")).to_be_visible()
        page.get_by_label("최신 게시물 설명").fill("따뜻한 거실 사진")
        ai_response[0] = long_draft
        page.get_by_role("button", name="답방 댓글 만들어줘").click()
        confirm_sheet(page)
        visit_field = page.get_by_label("답방 추천 댓글")
        expect(visit_field).to_have_value(long_draft)
        visit_field.focus()
        assert visit_field.evaluate("el => el.clientHeight >= el.scrollHeight"), "visit draft should expand to show all seven lines"
        visit_field.fill("\n".join(["긴 댓글"] * 80))
        assert visit_field.evaluate("el => el.scrollHeight > el.clientHeight"), "very long drafts should remain scrollable"
        visit_field.fill("감사합니다!")
        ai_response[0] = "감사합니다!"
        visit_prompt = ai_requests[-1][0]["text"]
        assert "상대방의 Instagram 게시글에 새 댓글" in visit_prompt
        assert '"상대방의_게시글_설명":"따뜻한 거실 사진"' in visit_prompt
        assert "답장할_상대방의_댓글" not in visit_prompt
        page.get_by_role("button", name="남겼어요").click()
        confirm_sheet(page, "남겼어요")
        expect(page.get_by_text("✓ 답방 완료")).to_be_visible()
        page.locator("#menuToggle").click()
        page.locator('#mainNav button[data-tab="history"]').click()
        assert page.get_by_text("Instagram 재조회 확인").is_visible()
        expect(page.locator("#history").get_by_text("답방 완료")).to_be_visible()
        stored = page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1'))")
        assert stored["comments"][0]["sendLock"]["state"] == "confirmed"
        assert next(r for r in stored["history"] if r.get("type") == "reply")["replyId"] == "900"
        page.locator("#menuToggle").click()
        page.locator('#mainNav button[data-tab="home"]').click()
        page.evaluate("""() => {
          const fetchOriginal = window.fetch;
          window.fetch = (...args) => new Promise(resolve => setTimeout(resolve, 800))
            .then(() => fetchOriginal(...args));
        }""")
        page.locator("#sync").click()
        expect(page.locator(".sync-progress")).to_be_visible()
        expect(page.locator("#sync")).to_be_disabled()
        expect(page.get_by_role("progressbar", name="계정 확인 진행 상황")).to_be_visible()
        expect(page.get_by_role("progressbar", name="댓글 조회 진행 상황")).to_be_visible()
        expect(page.get_by_role("progressbar", name="답글 확인 진행 상황")).to_be_visible()
        expect(page.locator("#notice")).to_have_text("댓글 업데이트를 완료했습니다.")
        expect(page.locator(".sync-progress")).to_be_hidden()
        expect(page.locator(".stat-card strong").first).to_have_text("0")
        expect(page.locator(".stat-card .sr-only").first).to_have_text("0")
        page.locator("#menuToggle").click()
        page.locator('#mainNav button[data-tab="comments"]').click()
        page.locator(".filter-chips button").first.click()
        page.locator(".comments-list-view .comment-row").click()
        assert page.locator("#commentList").get_by_text("답변 있음").is_visible()
        assert page.locator('#mainNav button[data-tab="contacts"]').count() == 0
        page.locator("#menuToggle").click()
        page.locator('#mainNav button[data-tab="settings"]').click()
        assert page.get_by_label("Instagram 계정 숫자 ID").input_value() == "123"
        page.locator("#menuToggle").click()
        page.keyboard.press("Escape")
        expect(page.locator("#mainNav")).to_be_hidden()
        assert not errors, errors
        fail_reply_check[0] = True
        page.locator('.bottom-nav button[data-tab="home"]').click()
        page.locator("#sync").click()
        expect(page.locator("#notice")).to_contain_text("1개의 답글을 확인하지 못해 확인 필요로 표시했습니다.")
        expect(page.locator("#notice")).to_have_class("error")
        expect(page.locator(".sync-progress")).to_be_hidden()
        expect(page.locator("#sync")).to_be_enabled()
        assert page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1')).comments[0].status") == "확인 필요"
        assert all("503" in error for error in errors), errors
        print("PASS: persisted state, responsive layouts, navigation, AI, publication, verification, sync, inline engagement")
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
        lock_page.locator('#mainNav button[data-tab="comments"]').click()
        lock_page.locator(".comments-list-view .comment-row").click()
        lock_page.get_by_role("button", name="확인 후 Instagram에 등록").click()
        confirm_sheet(lock_page)
        expect(lock_page.get_by_text("Instagram에서 확인함 · 잠금 해제")).to_be_visible()
        assert len(attempted_posts) == 1
        assert lock_page.evaluate(
            "JSON.parse(localStorage.getItem('dako-social-v1')).comments[0].sendLock.state"
        ) == "unknown"
        assert not lock_page.get_by_text("확인 후 Instagram에 등록").is_visible()
        print("PASS: failed publication remains locked against duplicate posts")
        lock_context.close()

        for motion in ("no-preference", "reduce"):
            motion_context = browser.new_context(reduced_motion=motion)
            motion_page = motion_context.new_page()
            motion_page.add_init_script(
                """localStorage.setItem('dako-social-v1', JSON.stringify({
                  comments:[{id:'42', username:'friend', text:'안녕하세요',
                    timestamp:'2026-01-01T10:00:00Z', status:'미답변 후보'}],
                  contacts:{}, history:[]
                }));
                localStorage.setItem('dako-device-credentials-v1',
                  JSON.stringify({token:'test-token', key:''}));"""
            )
            motion_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
            animated = motion == "no-preference"
            expect(motion_page.locator(".stat-card strong").first).to_have_text("1")
            indicator = motion_page.locator(".nav-indicator")
            assert indicator.evaluate("el => getComputedStyle(el).transform") in ("none", "matrix(1, 0, 0, 1, 0, 0)")
            motion_page.locator('.bottom-nav button[data-tab="comments"]').click()
            if animated:
                motion_page.wait_for_function(
                    "() => document.querySelector('#comments').getAnimations().some(a => a.animationName === 'view-enter')"
                )
            else:
                expect(motion_page.locator("#comments")).to_be_visible()
                assert motion_page.locator("#comments").evaluate(
                    "el => !el.getAnimations().some(a => a.animationName === 'view-enter')"
                )
            motion_page.wait_for_function(
                "() => new DOMMatrix(getComputedStyle(document.querySelector('.nav-indicator')).transform).m41 > 0"
            )
            motion_page.locator(".comments-list-view .comment-row").click()
            expect(motion_page.locator("#detailHeading")).to_be_focused()
            if animated:
                motion_page.wait_for_function(
                    "() => document.querySelector('.comment-detail-view').getAnimations().some(a => a.animationName === 'push-enter')"
                )
            else:
                assert motion_page.locator(".comment-detail-view").evaluate(
                    "el => !el.getAnimations().some(a => a.animationName === 'push-enter')"
                )
            motion_page.locator("#menuToggle").click()
            if animated:
                motion_page.wait_for_function(
                    "() => document.querySelector('#mainNav').getAnimations().some(a => a.animationName === 'menu-enter')"
                )
            else:
                assert motion_page.locator("#mainNav").evaluate("el => getComputedStyle(el).animationName") == "none"
            expect(motion_page.locator("#mainNav")).to_be_visible()
            motion_page.locator('#mainNav button[data-tab="history"]').click()
            motion_page.locator('.bottom-nav button[data-tab="home"]').click()
            expect(motion_page.locator("#home")).to_be_visible()
            expect(motion_page.locator("#history")).to_be_hidden()
            motion_context.close()
        print("PASS: motion, reduced-motion, and rapid navigation")

        swipe = browser.new_context(color_scheme="dark", has_touch=True, viewport={"width": 390, "height": 800})
        swipe_page = swipe.new_page()
        swipe_page.add_init_script(
            """localStorage.setItem('dako-social-v1', JSON.stringify({
              comments:[
                {id:'1', username:'a_user', text:'첫 댓글', timestamp:'2026-01-02T10:00:00Z', status:'미답변 후보'},
                {id:'2', username:'b_user', text:'둘째 댓글', timestamp:'2026-01-01T10:00:00Z', status:'미답변 후보'}],
              contacts:{}, history:[]
            }));
            localStorage.setItem('dako-device-credentials-v1', JSON.stringify({token:'test-token', key:''}));"""
        )
        swipe_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
        assert swipe_page.evaluate("getComputedStyle(document.documentElement).backgroundColor") == "rgb(0, 0, 0)"
        badge = swipe_page.locator('.bottom-nav button[data-tab="comments"] .nav-badge')
        expect(badge).to_contain_text("2")
        swipe_page.locator('.bottom-nav button[data-tab="comments"]').click()
        swipe_left(swipe_page, ".comments-list-view .swipe-row:first-child")
        expect(swipe_page.locator(".swipe-row.is-swiped")).to_have_count(1)
        swipe_page.get_by_role("button", name="넘기기").click()
        expect(swipe_page.locator(".comments-list-view .comment-row")).to_have_count(1)
        expect(badge).to_contain_text("1")
        assert swipe_page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1')).comments[0].skipped") is True
        swipe_page.locator(".filter-chips button").first.click()
        expect(swipe_page.locator(".state-pill.skipped")).to_have_text("넘김")
        swipe.close()
        print("PASS: swipe-to-skip, unread badge, dark mode")

        manual = browser.new_context()
        manual_page = manual.new_page()
        manual_page.add_init_script(
            """localStorage.setItem('dako-social-v1', JSON.stringify({
              ig:'123', account:{id:'123', username:'owner'},
              comments:[{id:'7', username:'visitor', text:'예뻐요', timestamp:'2026-01-02T10:00:00Z',
                status:'답변 있음', replyText:'감사해요'}],
              contacts:{}, history:[]
            }));
            localStorage.setItem('dako-device-credentials-v1', JSON.stringify({token:'test-token', key:''}));"""
        )
        manual_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
        manual_page.locator('.bottom-nav button[data-tab="comments"]').click()
        manual_page.locator(".filter-chips button").first.click()
        manual_page.locator(".comments-list-view .comment-row").click()
        manual_page.get_by_role("button", name="직접 남겼어요").click()
        confirm_sheet(manual_page, "남겼어요")
        expect(manual_page.get_by_role("button", name="다음 댓글로")).to_be_visible()
        stored = manual_page.evaluate("JSON.parse(localStorage.getItem('dako-social-v1'))")
        assert stored["contacts"]["visitor"]["done"] is True
        manual.close()
        print("PASS: manual 답방 completion without AI draft")

        setup_guide_smoke(browser)
        direct_guide_smoke(browser)
        account_login_smoke(browser)
        other_account_smoke(browser)
        offline = browser.new_context()
        offline_page = offline.new_page()
        offline_page.goto("http://127.0.0.1:4173/", wait_until="networkidle")
        offline_page.evaluate("async () => { await navigator.serviceWorker.register('./sw.js'); await navigator.serviceWorker.ready; }")
        offline_page.reload(wait_until="networkidle")
        offline_page.wait_for_function(
            "async () => (await (await caches.open((await caches.keys())[0])).keys()).some(r => r.url.endsWith('.woff2'))"
        )
        offline.set_offline(True)
        offline_page.reload(wait_until="domcontentloaded")
        assert offline_page.title() == "잇답"
        expect(offline_page.locator("#menuToggle")).to_be_visible(timeout=5000)
        print("PASS: production service-worker offline reload")
        offline.close()
        browser.close()


if __name__ == "__main__":
    main()
