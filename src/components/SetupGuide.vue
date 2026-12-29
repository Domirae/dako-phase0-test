<script setup>
import { nextTick, ref } from 'vue';

defineEmits(['back']);

const step = ref(0);
const stepHeading = ref(null);
const promptInput = ref(null);
const copyStatus = ref('');
const guideUrl = new URL(import.meta.env.BASE_URL, window.location.href);
guideUrl.search = '';
guideUrl.hash = 'guide';
const musePrompt = `이 가이드를 읽고 Instagram 계정 연결을 단계별로 도와줘: ${guideUrl.href}
토큰, API 키, 비밀번호, 인증 코드는 묻거나 기록하지 말아줘. 로그인이나 비밀정보가 표시되는 단계에서는 멈추고 내가 직접 처리하도록 알려줘. 권한 변경 전에 설명하고 내 확인을 받아줘.`;
const titles = [
  '계정과 Facebook 페이지 준비',
  'Meta 개발자 앱과 권한 준비',
  'Instagram 계정 ID와 토큰 확인',
  '잇답에서 연결 확인',
  'Gemini API 키 준비',
];

function moveStep(direction) {
  const next = step.value + direction;
  if (next < 0 || next >= titles.length) return;
  step.value = next;
  nextTick(() => stepHeading.value?.focus());
}

async function copyMusePrompt() {
  try {
    await navigator.clipboard.writeText(musePrompt);
    copyStatus.value = '안내 문구를 복사했어요. Muse 채팅에 붙여넣어 주세요.';
  } catch {
    copyStatus.value = '자동 복사하지 못했어요. 아래 안내 문구를 직접 선택해 복사해 주세요.';
    promptInput.value?.focus();
    promptInput.value?.select();
  }
}
</script>

<template>
  <section id="guide" class="setup-guide" aria-labelledby="guideHeading">
    <button type="button" class="guide-back" @click="$emit('back')">← 돌아가기</button>
    <p class="guide-eyebrow">시작하기 전에</p>
    <h2 id="guideHeading" tabindex="-1">Instagram 연결 가이드</h2>
    <p class="guide-intro">Meta에서 계정 ID와 토큰을 준비해요. 처음 설정할 때는 컴퓨터를 이용하면 편해요.</p>

    <section class="card guide-muse" aria-labelledby="museHeading">
      <h3 id="museHeading">Muse와 함께 진행하기</h3>
      <ol>
        <li>아래 안내 문구를 복사해 Muse 채팅에 붙여넣고 도움을 요청해요. 링크를 따라 가이드를 열어 단계별로 진행합니다.</li>
        <li>로그인, 토큰 발급 또는 API 키가 표시되는 단계에서는 Muse 작업을 멈추고, Muse가 접근할 수 없는 브라우저에서 직접 처리해요.</li>
        <li>권한을 변경하거나 요청을 실행하기 전에는 내용을 직접 확인해요. Muse의 안내가 공식 문서와 다르면 공식 문서를 확인해 주세요.</li>
      </ol>
      <p class="guide-tip"><strong>중요:</strong> 비밀번호, 인증 코드, Meta 토큰, Gemini API 키를 Muse 채팅에 입력하거나 스크린샷으로 보내지 마세요. 화면에 표시된 정보도 AI나 확장 프로그램에 노출될 수 있어요.</p>
      <label for="musePrompt">Muse에게 보낼 안내 문구</label>
      <textarea id="musePrompt" ref="promptInput" :value="musePrompt" rows="5" readonly></textarea>
      <button type="button" class="secondary" @click="copyMusePrompt">안내 문구 복사</button>
      <p v-if="copyStatus" class="guide-copy-status" role="status">{{ copyStatus }}</p>
    </section>

    <div class="guide-note">
      <strong>시작하기 전에 확인해 주세요</strong>
      <p>Facebook Login 기반 API를 위한 초기 안내예요. Meta 화면과 권한 조건은 달라질 수 있고, 다른 계정에서 전체 연결 과정은 아직 검증하지 못했어요. 공식 문서도 함께 확인해 주세요.</p>
    </div>

    <p class="guide-progress-label">{{ step + 1 }} / {{ titles.length }} 단계</p>
    <progress class="guide-progress" :value="step + 1" :max="titles.length" aria-label="연결 가이드 진행 상황">{{ step + 1 }} / {{ titles.length }}</progress>

    <article class="card guide-step" aria-labelledby="guideStepHeading">
      <span class="guide-step-number">STEP {{ String(step + 1).padStart(2, '0') }}{{ step === 4 ? ' · 선택' : '' }}</span>
      <h3 id="guideStepHeading" ref="stepHeading" tabindex="-1">{{ titles[step] }}</h3>

      <template v-if="step === 0">
        <p>Instagram의 비즈니스 또는 크리에이터 계정과 그 계정에 연결된 Facebook 페이지가 필요해요.</p>
        <ol>
          <li>Instagram에서 내 프로필 → 메뉴 → 설정으로 이동해 <strong>계정 유형 및 도구</strong> 또는 프로페셔널 계정 전환 메뉴를 찾아요. 이미 프로페셔널 계정이라면 이 단계는 건너뛰세요.</li>
          <li>안내에 따라 비즈니스 또는 크리에이터 계정으로 전환해요. 프로페셔널 계정은 비공개로 유지할 수 없으니 전환 전에 공개 범위를 확인하세요.</li>
          <li>Instagram 프로필의 <strong>프로필 편집 → 페이지</strong>에서 본인이 관리하는 Facebook 페이지를 연결해요. 페이지를 관리할 수 있는 Facebook 계정이 필요해요.</li>
        </ol>
        <p class="guide-tip">메뉴 이름은 앱 버전에 따라 다를 수 있어요. 페이지가 보이지 않으면 Facebook에서 페이지 접근 권한과 연결 상태를 확인해 주세요.</p>
        <a href="https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/get-started/" target="_blank" rel="noopener noreferrer">Meta 준비사항 확인하기 ↗</a>
      </template>

      <template v-else-if="step === 1">
        <p>본인 계정에 사용할 Meta 개발자 앱을 준비하고 필요한 권한을 확인해요.</p>
        <ol>
          <li>Meta for Developers에 Facebook 계정으로 로그인하고, 요청되면 개발자 등록을 완료해요.</li>
          <li><strong>내 앱 → 앱 만들기</strong>에서 앱을 만들고 Instagram API와 Facebook Login 기반 설정을 찾아요. 앱 생성 화면과 선택지는 계정에 따라 다를 수 있으니 공식 안내를 따라 주세요.</li>
          <li>본인의 앱과 계정이 연결되어 있고 페이지에 접근할 수 있는지 확인해요. 개발 모드에서는 앱에 등록된 역할과 접근 조건이 적용돼요.</li>
        </ol>
        <p>페이지 목록 조회에는 <code>pages_show_list</code>가 필요해요. Meta는 댓글 조회·답글에 <code>instagram_basic</code>, <code>instagram_manage_comments</code>, <code>pages_read_engagement</code>를 안내해요.</p>
        <p>답방 게시물 조회에는 <code>instagram_manage_insights</code>도 안내되어 있어요. 페이지 접근 권한을 부여받은 방식에 따라 광고 관련 권한이 추가로 필요할 수 있으므로 공식 문서를 확인해 주세요.</p>
        <a href="https://developers.facebook.com/apps/" target="_blank" rel="noopener noreferrer">Meta 개발자 앱 열기 ↗</a>
        <a href="https://developers.facebook.com/documentation/instagram-platform/comment-moderation/" target="_blank" rel="noopener noreferrer">댓글 권한과 조건 확인하기 ↗</a>
        <a href="https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/business_discovery/" target="_blank" rel="noopener noreferrer">답방 조회 권한 확인하기 ↗</a>
      </template>

      <template v-else-if="step === 2">
        <p>Graph API 탐색기에서 Facebook 사용자 토큰으로 페이지와 Instagram 계정 ID를 찾아요. 아래 내용은 탐색기의 요청 경로 입력란에 넣는 예시이며 토큰을 URL에 붙이지 마세요.</p>
        <ol>
          <li>Graph API 탐색기를 열고 본인의 Meta 앱을 선택해요. Facebook 계정에 필요한 권한을 승인하고 사용자 토큰을 발급해요.</li>
          <li>요청 방식을 <strong>GET</strong>으로 선택하고 다음 경로를 입력해 실행해요.
            <pre><code>me/accounts</code></pre>
            결과에서 Instagram과 연결된 Facebook 페이지의 이름과 <code>id</code>를 확인해요. 해당 페이지 항목에 <code>access_token</code>이 표시되면 페이지 토큰이에요. 결과나 토큰을 공유하지 마세요.
          </li>
          <li>아래 <code>PAGE_ID</code>를 방금 찾은 페이지 ID로 바꿔 실행해요.
            <pre><code>PAGE_ID?fields=instagram_business_account</code></pre>
            응답 예시에서 <code>instagram_business_account</code> 안의 <code>id</code>가 잇답에 입력할 Instagram 숫자 ID예요. 바깥의 페이지 ID와 달라요.
            <pre><code>{
  "instagram_business_account": {
    "id": "17841400000000000"
  },
  "id": "123456789"
}</code></pre>
          </li>
        </ol>
        <p class="guide-tip">중요: Meta 문서는 댓글 관리에 페이지 토큰, 답방 대상 조회에 사용자 토큰을 안내합니다. 댓글 기능을 확인할 때는 페이지 토큰을 사용해 보세요. 잇답은 현재 토큰을 하나만 받기 때문에, 하나의 토큰으로 두 기능이 모두 동작하는지는 실제 계정 검증이 필요해요.</p>
        <p>페이지가 안 나오면 <code>pages_show_list</code>와 페이지 접근 권한을 확인하세요. Instagram ID가 안 나오면 페이지에 프로페셔널 계정이 연결되어 있는지 확인하세요.</p>
        <a href="https://developers.facebook.com/tools/explorer/" target="_blank" rel="noopener noreferrer">Graph API 탐색기 열기 ↗</a>
        <a href="https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/get-started/" target="_blank" rel="noopener noreferrer">ID 조회 공식 안내 ↗</a>
      </template>

      <template v-else-if="step === 3">
        <ol>
          <li>이 가이드에서 돌아가 Instagram 계정 숫자 ID와 Meta 액세스 토큰을 입력하고 <strong>계정 연결하기</strong>를 눌러요.</li>
          <li>연결된 계정 이름이 내 계정과 일치하는지 확인하고 홈에서 <strong>댓글 업데이트</strong>를 눌러요. 내 게시물의 댓글이 보이는지 확인해 주세요.</li>
          <li>답글 등록은 실제 Instagram에 공개됩니다. 내용을 확인하고 등록한 뒤 Instagram에서도 결과를 확인해 주세요.</li>
          <li>답방 게시물을 불러오지 못하면 상대방의 계정과 조회 권한을 확인하거나 게시물 설명을 직접 입력해 주세요.</li>
        </ol>
        <p class="guide-tip">계정 연결 성공은 계정 정보 조회가 성공했다는 뜻이에요. 댓글 조회, 답글 등록과 답방 조회는 각각 확인해야 해요.</p>
        <p>연결이 안 되면 ID가 Facebook 페이지 ID가 아닌 Instagram ID인지, 토큰이 만료되지 않았는지, 페이지 연결 및 권한이 올바른지 확인해 주세요.</p>
      </template>

      <template v-else>
        <p>AI 답글과 답방 추천 댓글을 사용할 때만 필요해요. 키가 없어도 계정 연결과 댓글 확인은 할 수 있어요.</p>
        <ol>
          <li>Google AI Studio의 API 키 화면을 열고 Google 계정으로 로그인해요.</li>
          <li>안내에 따라 프로젝트와 API 키를 만들거나 기존 키를 확인해요. 프로젝트가 보이지 않으면 Google의 프로젝트 가져오기 안내를 확인해 주세요.</li>
          <li>키를 복사해 잇답 연결 화면 또는 설정의 <strong>Gemini API 키</strong>에 입력해요. 모델별 사용 한도와 결제 상태도 확인해 주세요.</li>
        </ol>
        <p>AI 생성 시 선택한 댓글이나 게시물 내용, 선택한 이미지는 동의 후 Google로 전송됩니다.</p>
        <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer">Google AI Studio API 키 열기 ↗</a>
        <a href="https://ai.google.dev/gemini-api/docs/api-key" target="_blank" rel="noopener noreferrer">Gemini API 키 안내 ↗</a>
        <a href="https://ai.google.dev/gemini-api/docs/pricing" target="_blank" rel="noopener noreferrer">Gemini 요금 확인하기 ↗</a>
      </template>

      <nav class="guide-actions" aria-label="가이드 단계 이동">
        <button type="button" class="secondary" :disabled="step === 0" @click="moveStep(-1)">이전 단계</button>
        <button v-if="step < titles.length - 1" type="button" @click="moveStep(1)">다음 단계</button>
        <button v-else type="button" @click="$emit('back')">돌아가기</button>
      </nav>
    </article>

    <div class="card guide-security">
      <h3>토큰과 키는 비밀번호처럼 보관하세요</h3>
      <p>운영자나 다른 사람, AI 채팅에 토큰·키를 보내거나 스크린샷에 노출하지 마세요. 잇답은 API를 브라우저에서 직접 호출하며, 기기에 저장을 선택하면 암호화되지 않은 브라우저 저장소에 보관해요. 공용 기기에서는 저장하지 마세요.</p>
      <p>유출이 의심되면 해당 제공자의 설정에서 토큰 또는 키를 폐기하거나 교체하고, 잇답 설정에서도 저장된 키를 삭제해 주세요. 잇답에서 삭제하는 것만으로 제공자의 토큰이 폐기되지는 않아요.</p>
    </div>
  </section>
</template>
