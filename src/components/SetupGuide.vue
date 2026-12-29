<script setup>
defineEmits(['back']);
</script>

<template>
  <section id="guide" class="setup-guide" aria-labelledby="guideHeading">
    <button type="button" class="guide-back" @click="$emit('back')">← 돌아가기</button>
    <p class="guide-eyebrow">시작하기 전에</p>
    <h2 id="guideHeading" tabindex="-1">Instagram 연결 가이드</h2>
    <p class="guide-intro">내 계정의 댓글을 확인하려면 Meta에서 계정 ID와 액세스 토큰을 준비해야 해요. 처음 설정할 때는 컴퓨터를 이용하면 편해요.</p>

    <div class="guide-note">
      <strong>안내 전 확인해 주세요</strong>
      <p>이 가이드는 Facebook Login 기반 API를 위한 초기 안내예요. Meta 설정 화면과 권한 조건은 변경될 수 있으며, 모든 단계가 다른 계정에서 검증된 것은 아니에요. 진행 중에는 아래 공식 문서도 함께 확인해 주세요.</p>
    </div>

    <ol class="guide-steps">
      <li class="card">
        <span class="guide-step-number">01</span>
        <h3>계정과 Facebook 페이지 준비</h3>
        <p>Instagram 계정이 비즈니스 또는 크리에이터 계정인지 확인하고, 본인이 관리하는 Facebook 페이지에 연결해 주세요. 해당 페이지를 관리할 수 있는 Facebook 계정도 필요해요.</p>
        <a href="https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/get-started/" target="_blank" rel="noopener noreferrer">Meta 준비사항 확인하기 ↗</a>
      </li>
      <li class="card">
        <span class="guide-step-number">02</span>
        <h3>Meta 개발자 앱과 권한 준비</h3>
        <p>Meta 개발자 계정에서 본인이 사용할 앱을 만들고 Facebook Login 기반 Instagram API를 설정해 주세요. 본인 계정은 앱의 역할 및 접근 조건도 확인해야 해요.</p>
        <p>Meta 문서 기준 댓글 확인·답글에는 <code>instagram_basic</code>, <code>instagram_manage_comments</code>, <code>pages_read_engagement</code>가 필요해요. 페이지 권한을 부여받은 방식에 따라 추가 권한이 필요할 수 있어요.</p>
        <a href="https://developers.facebook.com/documentation/instagram-platform/comment-moderation/" target="_blank" rel="noopener noreferrer">댓글 권한과 조건 확인하기 ↗</a>
      </li>
      <li class="card">
        <span class="guide-step-number">03</span>
        <h3>계정 ID와 토큰 확인</h3>
        <p>Meta의 Graph API 탐색기에서 본인의 앱과 Facebook 계정을 선택하고 필요한 권한을 승인해 주세요. <code>me/accounts</code>에서 연결된 페이지를 찾고, 해당 페이지의 <code>instagram_business_account</code>를 조회하면 Instagram 계정 숫자 ID를 확인할 수 있어요. Facebook 페이지 ID와는 다른 값이에요.</p>
        <p>발급한 토큰의 종류, 권한, 만료 여부를 확인하세요. Meta는 댓글 관리에 페이지 토큰, 답방 대상 계정 조회에 사용자 토큰을 안내합니다. 잇답은 현재 토큰을 하나만 입력받으므로 두 기능이 모두 동작하는지는 실제 계정으로 확인해야 해요.</p>
        <a href="https://developers.facebook.com/tools/explorer/" target="_blank" rel="noopener noreferrer">Graph API 탐색기 열기 ↗</a>
        <a href="https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/get-started/" target="_blank" rel="noopener noreferrer">ID 조회 공식 안내 ↗</a>
      </li>
      <li class="card">
        <span class="guide-step-number">04</span>
        <h3>잇답에서 연결 확인</h3>
        <p>돌아가서 Instagram 계정 숫자 ID와 Meta 액세스 토큰을 입력하고 계정을 연결해 주세요. 연결 후 홈에서 <strong>댓글 업데이트</strong>를 눌러 조회되는지 확인하세요.</p>
        <p>답방 게시물 자동 조회는 상대방의 프로페셔널 계정과 API 접근 조건에 따라 제한될 수 있어요. 조회되지 않으면 게시물 설명을 직접 입력해 댓글을 만들 수 있어요.</p>
        <a href="https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/business_discovery/" target="_blank" rel="noopener noreferrer">답방 조회 조건 확인하기 ↗</a>
      </li>
      <li class="card">
        <span class="guide-step-number">05 · 선택</span>
        <h3>Gemini API 키 준비</h3>
        <p>AI 답글과 답방 추천 댓글을 사용한다면 Google AI Studio에서 Gemini API 키를 만들고 입력해 주세요. 키 없이도 계정 연결과 댓글 확인은 할 수 있어요.</p>
        <p>모델별 사용 한도와 결제 상태를 확인하세요. AI 생성 시 선택한 댓글이나 게시물 내용, 선택한 이미지는 동의 후 Google로 전송됩니다.</p>
        <a href="https://ai.google.dev/gemini-api/docs/api-key" target="_blank" rel="noopener noreferrer">Gemini API 키 안내 ↗</a>
        <a href="https://ai.google.dev/gemini-api/docs/pricing" target="_blank" rel="noopener noreferrer">Gemini 요금 확인하기 ↗</a>
      </li>
    </ol>

    <div class="card guide-security">
      <h3>토큰과 키는 비밀번호처럼 보관하세요</h3>
      <p>운영자나 다른 사람에게 토큰·키를 보내거나 스크린샷에 노출하지 마세요. 잇답은 API를 브라우저에서 직접 호출하며, 기기에 저장을 선택하면 암호화되지 않은 브라우저 저장소에 보관해요. 공용 기기에서는 저장하지 마세요.</p>
      <p>유출이 의심되면 해당 제공자의 설정에서 토큰 또는 키를 폐기하거나 교체하고, 잇답 설정에서도 저장된 키를 삭제해 주세요. 잇답에서 삭제하는 것만으로 제공자의 토큰이 폐기되지는 않아요.</p>
    </div>

    <div class="card guide-troubleshooting">
      <h3>연결이 안 되나요?</h3>
      <ul>
        <li>계정 ID가 Facebook 페이지 ID가 아닌 Instagram 숫자 ID인지 확인해 주세요.</li>
        <li>토큰이 만료되었거나 페이지 연결·권한이 누락되지 않았는지 Meta에서 확인해 주세요.</li>
        <li>댓글은 보이지만 답방 게시물이 보이지 않으면 상대방 계정과 조회 권한을 확인하거나 설명을 직접 입력해 주세요.</li>
      </ul>
    </div>
    <button type="button" class="secondary guide-done" @click="$emit('back')">돌아가기</button>
  </section>
</template>
