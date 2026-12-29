<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue';
import { createGeminiClient, createMetaClient } from './lib/social-api.js';
import { buildReplyPrompt, buildVisitPrompt } from './lib/ai-prompts.js';
import Illustration from './components/Illustration.vue';
import SetupGuide from './components/SetupGuide.vue';

const BASE_URL = import.meta.env.BASE_URL;
const STORE = 'dako-social-v1';
const SECRET_STORE = 'dako-device-credentials-v1';
const EMPTY_DATA = {
  ig: '',
  account: null,
  style: '',
  model: 'gemini-3.1-flash-lite',
  comments: [],
  contacts: {},
  history: [],
};
const SECRET_WARNING = '무료 서비스의 입력은 제품 개선에 사용될 수 있습니다. 전송할까요?';

function readStorage(key, fallback) {
  try {
    const stored = JSON.parse(localStorage.getItem(key) || 'null');
    return stored && typeof stored === 'object' ? stored : fallback;
  } catch {
    return fallback;
  }
}

const data = reactive({ ...EMPTY_DATA, ...readStorage(STORE, {}) });
if (!Array.isArray(data.comments)) data.comments = [];
if (!data.contacts || typeof data.contacts !== 'object') data.contacts = {};
if (!Array.isArray(data.history)) data.history = [];

const savedCredentials = readStorage(SECRET_STORE, {});
const token = ref(typeof savedCredentials.token === 'string' ? savedCredentials.token : '');
const key = ref(typeof savedCredentials.key === 'string' ? savedCredentials.key : '');
const tokenInput = ref('');
const keyInput = ref('');
const accountIdInput = ref(data.ig);
const styleInput = ref(data.style);
const modelInput = ref(data.model);
const rememberKeys = ref(Boolean(token.value || key.value));
const connectedUsername = computed(() => (
  data.account?.id === data.ig && typeof data.account.username === 'string'
    ? data.account.username
    : ''
));
const loginHelp = ref('');
const LOGIN_FIELDS = [
  {
    name: 'loginAccountId', icon: 'user', type: 'text', inputmode: 'numeric', autocomplete: 'username',
    placeholder: 'Instagram 계정 숫자 ID', required: true, model: accountIdInput,
    help: 'Meta 비즈니스 설정이나 Graph API 탐색기에서 확인할 수 있는 Instagram 비즈니스 계정의 숫자 ID예요.',
  },
  {
    name: 'loginMetaToken', icon: 'key', type: 'password', autocomplete: 'current-password',
    placeholder: 'Meta 액세스 토큰', required: true, model: tokenInput,
    help: 'Instagram 댓글 읽기·답글 권한이 포함된 Meta 액세스 토큰이에요. Meta API를 호출할 때만 사용돼요.',
  },
  {
    name: 'loginGeminiKey', icon: 'sparkle', type: 'password', autocomplete: 'off',
    placeholder: 'Gemini API 키', required: false, model: keyInput,
    help: 'AI 추천 답글을 만들 때만 필요해요. 나중에 설정에서 입력해도 돼요.',
  },
];
const currentTab = ref(location.hash === '#guide' ? 'guide' : 'home');
const menuOpen = ref(false);
const busy = ref(false);
const notice = reactive({ message: '', error: false });
const syncProgress = reactive({ active: false, phase: '', done: 0, total: 0 });
const commentFilter = ref('미답변 후보');
const commentSort = ref('newest');
const commentSearch = ref('');
const commentDetail = ref(false);
const commentIndex = ref(0);
const pinnedCommentId = ref(null);
const replyInputElements = new Map();
const engagementDrafts = reactive({});
const TAB_ORDER = ['home', 'comments', 'history', 'settings', 'guide'];
let guideReturnTab = 'home';
const BOTTOM_TABS = ['home', 'comments', 'history'];
const reducedMotion = typeof window.matchMedia === 'function'
  ? window.matchMedia('(prefers-reduced-motion: reduce)')
  : null;
const navDirection = ref(1);
const indicatorIndex = ref(0);
const cardMotion = ref('');
const dragX = ref(0);
const dragging = ref(false);
const aiPending = ref('');
const copiedId = ref('');
let copiedTimer;
const confirmState = reactive({
  open: false, title: '', message: '', quote: '', confirmLabel: '확인', danger: false,
});
let confirmResolve = null;
let confirmReturnFocus = null;
const swipedId = ref(null);
const SPLASH_KEY = 'itdap-splash-seen';
const showSplash = ref(currentTab.value !== 'guide' && !sessionStorage.getItem(SPLASH_KEY));
let splashTimer;
function hideSplash(event) {
  clearTimeout(splashTimer);
  showSplash.value = false;
  sessionStorage.setItem(SPLASH_KEY, '1');
  if (event?.type === 'pointerdown') {
    // The click that follows this tap must not land on the UI revealed underneath.
    const swallow = (click) => { click.preventDefault(); click.stopPropagation(); };
    document.addEventListener('click', swallow, { capture: true, once: true });
    setTimeout(() => document.removeEventListener('click', swallow, { capture: true }), 600);
  }
}
const ROW_ACTIONS_WIDTH = 96;

function askConfirm({ title, message = '', quote = '', confirmLabel = '확인', danger = false }) {
  if (confirmResolve) confirmResolve(false);
  confirmReturnFocus = document.activeElement;
  Object.assign(confirmState, { open: true, title, message, quote, confirmLabel, danger });
  nextTick(() => document.querySelector('.confirm-sheet .confirm-ok')?.focus());
  return new Promise((resolve) => { confirmResolve = resolve; });
}

function answerConfirm(value) {
  confirmState.open = false;
  const resolve = confirmResolve;
  confirmResolve = null;
  resolve?.(value);
  confirmReturnFocus?.focus?.({ preventScroll: true });
}

function useCountUp(source) {
  const shown = ref(reducedMotion?.matches ? source.value : 0);
  let frame;
  watch(source, (target) => {
    cancelAnimationFrame(frame);
    if (reducedMotion?.matches) {
      shown.value = target;
      return;
    }
    const from = shown.value;
    const start = performance.now();
    const step = (now) => {
      const progress = Math.min((now - start) / 700, 1);
      shown.value = Math.round(from + (target - from) * (1 - (1 - progress) ** 3));
      if (progress < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  }, { immediate: true });
  onUnmounted(() => cancelAnimationFrame(frame));
  return shown;
}

const { meta, allPages } = createMetaClient(() => ({
  token: token.value,
  accountId: data.ig,
}));
const generate = createGeminiClient(() => ({
  key: key.value,
  model: data.model,
}));

const isPending = (comment) => comment.status === '미답변 후보' && !comment.skipped;
const pendingCount = computed(
  () => data.comments.filter(isPending).length,
);
const contactsCount = computed(
  () => Object.values(data.contacts).filter((contact) => !contact.done).length,
);
const sortedComments = computed(() => {
  const query = commentSearch.value.trim().toLocaleLowerCase();
  const filtered = data.comments.filter((comment) =>
    (commentFilter.value === 'all'
    || (commentFilter.value === 'visit' ? needsVisit(comment)
      : commentFilter.value === '미답변 후보' ? isPending(comment)
        : comment.status === commentFilter.value)
    || comment.id === pinnedCommentId.value)
    && (!query || `${comment.username || ''} ${comment.text || ''}`.toLocaleLowerCase().includes(query)));
  return filtered
    .map((comment, index) => ({ comment, index, time: Date.parse(comment.timestamp) }))
    .sort((a, b) => {
      const aValid = Number.isFinite(a.time);
      const bValid = Number.isFinite(b.time);
      if (aValid !== bValid) return aValid ? -1 : 1;
      if (!aValid || a.time === b.time) return a.index - b.index;
      return commentSort.value === 'oldest' ? a.time - b.time : b.time - a.time;
    })
    .map(({ comment }) => comment);
});
const recentComments = computed(() => [...data.comments]
  .sort((a, b) => (Date.parse(b.timestamp) || 0) - (Date.parse(a.timestamp) || 0))
  .slice(0, 3));
const todayLabel = computed(() => new Intl.DateTimeFormat('ko-KR', {
  month: 'long', day: 'numeric', weekday: 'long',
}).format(new Date()));
const statusCount = (status) => {
  if (status === 'all') return data.comments.length;
  if (status === 'visit') return data.comments.filter(needsVisit).length;
  if (status === '미답변 후보') return pendingCount.value;
  return data.comments.filter((comment) => comment.status === status).length;
};
const COMMENT_FILTERS = [
  { value: 'all', label: '전체' },
  { value: '미답변 후보', label: '답글 대기' },
  { value: 'visit', label: '답방 대기' },
  { value: '확인 필요', label: '확인 필요' },
];
const filterIndex = computed(() => Math.max(0, COMMENT_FILTERS.findIndex((item) => item.value === commentFilter.value)));
const AVATAR_TONES = 6;
const avatarTone = (name = '') => [...name].reduce((sum, char) => sum + char.codePointAt(0), 0) % AVATAR_TONES;
const statusLabel = (status) => status === '미답변 후보' ? '답변 대기' : status;
const visibleComments = computed(
  () => sortedComments.value.slice(commentIndex.value, commentIndex.value + 1),
);
const stateText = computed(() => {
  if (!token.value) return '설정에서 계정과 키를 입력해 주세요.';
  return `Meta 토큰 입력됨 · Gemini ${key.value ? '키 입력됨' : '키 필요'}`;
});

const shownPending = useCountUp(pendingCount);
const shownContacts = useCountUp(contactsCount);

watch([commentDetail, currentTab], ([detail, tab]) => {
  document.body.classList.toggle('chat-open', detail && tab === 'comments');
});

let headerObserver;
function trackHeaderHeight() {
  const header = document.querySelector('header');
  if (!header || typeof ResizeObserver !== 'function') return;
  headerObserver = new ResizeObserver(() => {
    document.documentElement.style.setProperty('--app-header-h', `${header.getBoundingClientRect().height}px`);
  });
  headerObserver.observe(header);
}

watch(currentTab, (tab, previous) => {
  document.body.dataset.tab = tab;
  navDirection.value = TAB_ORDER.indexOf(tab) >= TAB_ORDER.indexOf(previous) ? 1 : -1;
  if (BOTTOM_TABS.includes(tab)) indicatorIndex.value = BOTTOM_TABS.indexOf(tab);
});

function highlightField(element) {
  if (!element?.animate || reducedMotion?.matches) return;
  const resting = getComputedStyle(element).backgroundColor;
  element.animate([
    { boxShadow: '0 0 0 0 rgba(0, 149, 246, .3)', backgroundColor: 'rgba(0, 149, 246, .18)' },
    { boxShadow: '0 0 0 10px rgba(0, 149, 246, 0)', backgroundColor: resting },
  ], { duration: 800, easing: 'cubic-bezier(.22, 1, .36, 1)' });
}

function revealText(write, text) {
  const characters = Array.from(text);
  if (reducedMotion?.matches || characters.length < 2) return;
  const duration = Math.min(700, characters.length * 22);
  const start = performance.now();
  const step = (now) => {
    const progress = Math.min((now - start) / duration, 1);
    write(characters.slice(0, Math.ceil(characters.length * progress)).join(''));
    if (progress < 1) requestAnimationFrame(step);
  };
  write('');
  requestAnimationFrame(step);
}

async function runAi(id, action, read, write, selector) {
  const before = read();
  aiPending.value = id;
  try {
    await run(action);
  } finally {
    aiPending.value = '';
  }
  const after = read();
  if (!after || after === before) return;
  revealText(write, after);
  nextTick(() => highlightField(document.querySelector(selector)));
}

function save() {
  try {
    localStorage.setItem(STORE, JSON.stringify(data));
    return true;
  } catch {
    showNotice('기기에 저장하지 못했습니다. 저장 공간을 확인하세요.', true);
    return false;
  }
}

let saveTimer;
function saveSoon() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(save, 400);
}

function flushSave() {
  clearTimeout(saveTimer);
  save();
}

function showNotice(message, error = false) {
  notice.message = message;
  notice.error = error;
}

function clearNotice() {
  notice.message = '';
  notice.error = false;
}

function displayTime(value) {
  if (!value || Number.isNaN(Date.parse(value))) return '시간 확인 불가';
  return new Date(value).toLocaleString('ko-KR', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function shortTime(value) {
  const date = new Date(value);
  if (!value || Number.isNaN(date.getTime())) return '';
  const today = new Date();
  const dayDiff = Math.round((new Date(today.toDateString()) - new Date(date.toDateString())) / 86400000);
  if (dayDiff === 0) return new Intl.DateTimeFormat('ko-KR', { hour: 'numeric', minute: '2-digit' }).format(date);
  if (dayDiff === 1) return '어제';
  return new Intl.DateTimeFormat('ko-KR', { month: 'long', day: 'numeric' }).format(date);
}

async function run(action) {
  if (busy.value) return;
  busy.value = true;
  showNotice('처리 중입니다…');
  try {
    const result = await action();
    if (result === false) clearNotice();
    else if (!notice.error && notice.message === '처리 중입니다…') showNotice('완료했습니다.');
  } catch (error) {
    showNotice(error.message || '오류가 발생했습니다.', true);
  } finally {
    busy.value = false;
  }
}

function consent() {
  return askConfirm({
    title: 'Google로 전송할까요?',
    message: `AI 답글을 만들기 위해 선택한 내용이 Google로 전송됩니다. ${SECRET_WARNING.replace(' 전송할까요?', '')}`,
    confirmLabel: '전송하고 만들기',
  });
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1]);
    reader.onerror = () => reject(new Error('이미지를 읽지 못했습니다.'));
    reader.readAsDataURL(file);
  });
}

async function sync() {
  Object.assign(syncProgress, { active: true, phase: '계정 확인', done: 0, total: 0 });
  try {
    await syncComments();
  } finally {
    syncProgress.active = false;
  }
}

function safeImageUrl(value) {
  try {
    return new URL(value).protocol === 'https:' ? value : '';
  } catch {
    return '';
  }
}

const QUICK_EMOJIS = ['❤️', '🥰', '💕', '✨', '👏'];
const MORE_EMOJIS = ['🤍', '🩷', '💗', '🫶', '🙌', '😊', '😍', '🙏', '🔥', '😂'];
const emojiExpanded = ref(false);
const handledPercent = computed(() => (data.comments.length
  ? Math.round(((data.comments.length - pendingCount.value) / data.comments.length) * 100)
  : 0));

async function syncComments() {
  const account = await meta(data.ig, { fields: 'id,username' });
  if (typeof account.username !== 'string' || !account.username.trim()) {
    throw new Error('계정 사용자 이름을 확인하지 못했습니다. Instagram 연결과 권한을 확인하세요.');
  }

  syncProgress.phase = '게시물 확인';
  const result = await meta(`${data.ig}/media`, {
    fields: 'id,caption,timestamp,permalink,media_type,media_url,thumbnail_url',
    limit: '10',
  });
  const posts = (result.data || []).slice(0, 10);
  const fresh = [];
  Object.assign(syncProgress, { phase: '댓글 조회', done: 0, total: posts.length });

  for (let index = 0; index < posts.length; index += 1) {
    const post = posts[index];
    showNotice(`게시물 댓글 조회 ${index}/${posts.length} 완료`);
    const comments = await allPages(`${post.id}/comments`, {
      fields: 'id,text,username,timestamp',
      limit: '100',
    });

    for (const comment of comments) {
      const previous = data.comments.find((item) => item.id === comment.id);
      fresh.push({
        ...comment,
        postCaption: post.caption || '',
        postUrl: post.permalink || '',
        postImage: safeImageUrl(post.media_type === 'VIDEO' ? post.thumbnail_url : post.media_url),
        status: '확인 필요',
        draft: previous?.draft || '',
        sendLock: previous?.sendLock || null,
        skipped: Boolean(previous?.skipped),
      });
      if (
        comment.username
        && comment.username.toLowerCase() !== account.username.toLowerCase()
        && !data.contacts[comment.username.toLowerCase()]
      ) {
        data.contacts[comment.username.toLowerCase()] = {
          name: comment.username,
          done: false,
        };
      }
    }
    syncProgress.done = index + 1;
  }

  data.account = { id: data.ig, username: account.username };
  data.comments = fresh;
  if (!save()) throw new Error('댓글을 저장하지 못했습니다. 저장 공간을 확인하세요.');
  const trackedComments = data.comments;
  let next = 0;
  let done = 0;
  let uncertain = 0;
  Object.assign(syncProgress, { phase: '답글 확인', done: 0, total: fresh.length });
  showNotice(`댓글 ${fresh.length}개 조회 완료. 답글 확인 0/${fresh.length}…`);

  async function checkReplies() {
    while (next < fresh.length) {
      const comment = trackedComments[next];
      next += 1;
      try {
        const replies = await allPages(`${comment.id}/replies`, {
          fields: 'id,username,timestamp',
          limit: '100',
        });
        const ownReplies = replies.filter(
          (reply) => reply.username?.toLowerCase() === account.username.toLowerCase(),
        );
        comment.replyTimestamp = ownReplies
          .map((reply) => reply.timestamp)
          .filter((timestamp) => timestamp && !Number.isNaN(Date.parse(timestamp)))
          .sort((a, b) => Date.parse(b) - Date.parse(a))[0] || null;
        comment.status = ownReplies.length
          ? '답변 있음'
          : replies.some((reply) => !reply.username)
            ? '확인 필요'
            : '미답변 후보';
      } catch {
        comment.status = '확인 필요';
        uncertain += 1;
      }
      done += 1;
      syncProgress.done = done;
      showNotice(`댓글 ${fresh.length}개 조회 완료. 답글 확인 ${done}/${fresh.length}…`);
      if (done % 10 === 0) save();
    }
  }

  await Promise.all(
    Array.from({ length: Math.min(4, fresh.length) }, () => checkReplies()),
  );
  commentIndex.value = 0;
  if (save()) {
    showNotice(uncertain
      ? `댓글 업데이트 완료. ${uncertain}개의 답글을 확인하지 못해 확인 필요로 표시했습니다.`
      : '댓글 업데이트를 완료했습니다.', uncertain > 0);
  }
}

async function publishReply(comment) {
  const message = (comment.draft || '').trim();
  if (!message) throw new Error('등록할 답글을 입력하세요.');
  if (!token.value) throw new Error('설정에서 Meta 토큰을 입력하세요.');
  if (!/^\d+$/.test(comment.id)) throw new Error('댓글 ID를 확인할 수 없습니다.');
  if (comment.sendLock) {
    throw new Error('이전 등록 결과를 확인해야 합니다. Instagram에서 직접 확인하세요.');
  }
  if (!(await askConfirm({
    title: 'Instagram에 답글을 등록할까요?',
    message: '등록하면 바로 공개되고 한 건만 게시됩니다.',
    quote: message,
    confirmLabel: '등록하기',
  }))) {
    throw new Error('등록을 취소했습니다.');
  }

  comment.sendLock = { state: 'unknown', started: new Date().toISOString() };
  if (!save()) {
    comment.sendLock = null;
    throw new Error('등록 잠금을 저장하지 못해 답글을 보내지 않았습니다. 저장 공간을 확인하세요.');
  }

  let result;
  try {
    result = await meta(`${comment.id}/replies`, {}, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });
  } catch {
    throw new Error('등록 결과를 확인할 수 없습니다. 중복 방지를 위해 재등록을 막았습니다. Instagram에서 직접 확인하세요.');
  }
  if (!result.id) {
    throw new Error('응답에 답글 ID가 없어 결과를 확인할 수 없습니다. Instagram에서 직접 확인하세요.');
  }

  comment.sendLock = { state: 'submitted', id: String(result.id) };
  comment.replyText = message;
  data.history.unshift({
    type: 'reply',
    date: new Date().toISOString(),
    name: comment.username || '',
    commentId: comment.id,
    replyId: String(result.id),
    replyText: message,
    verified: false,
  });
  const record = data.history[0];
  save();

  try {
    const replies = await allPages(`${comment.id}/replies`, {
      fields: 'id,username,timestamp',
      limit: '100',
    });
    const verified = replies.find((reply) => String(reply.id) === String(result.id));
    if (verified) {
      pinnedCommentId.value = comment.id;
      comment.replyTimestamp = verified.timestamp || null;
      record.verified = true;
      if (verified.timestamp) record.date = verified.timestamp;
      comment.status = '답변 있음';
      comment.sendLock = { state: 'confirmed', id: String(result.id) };
      save();
      return;
    }
  } catch {
    // A successful post remains locked if verification cannot reach Instagram.
  }
  throw new Error('등록 요청은 성공했지만 재조회하지 못했습니다. Instagram에서 확인하세요.');
}

async function generateComment(comment) {
  const prompt = buildReplyPrompt({
    commentText: comment.text,
    postCaption: comment.postCaption,
    style: data.style,
  });
  if (!(await consent())) return false;
  comment.draft = await generate([{ text: prompt }]);
  save();
}

function setReplyInput(id, element) {
  if (element) replyInputElements.set(id, element);
  else replyInputElements.delete(id);
}

function insertEmoji(comment, emoji) {
  const input = replyInputElements.get(comment.id);
  if (!input) {
    comment.draft = `${comment.draft || ''}${emoji}`;
  } else {
    const start = input.selectionStart ?? input.value.length;
    const end = input.selectionEnd ?? start;
    comment.draft = `${input.value.slice(0, start)}${emoji}${input.value.slice(end)}`;
    nextTick(() => {
      input.focus();
      const cursor = start + emoji.length;
      input.setSelectionRange(cursor, cursor);
    });
  }
  saveSoon();
}

async function unlockReply(comment) {
  if (!(await askConfirm({
    title: '등록 잠금을 해제할까요?',
    message: 'Instagram에서 이 답글이 등록되지 않은 것을 확인했을 때만 해제하세요. 이미 등록됐다면 중복됩니다.',
    confirmLabel: '잠금 해제',
    danger: true,
  }))) return;
  comment.sendLock = null;
  save();
}

function commentLink(comment) {
  try {
    const url = new URL(comment.postUrl);
    return url.protocol === 'https:' && ['instagram.com', 'www.instagram.com'].includes(url.hostname)
      ? url.href
      : '';
  } catch {
    return '';
  }
}

function getEngagement(comment) {
  if (!engagementDrafts[comment.id]) {
    engagementDrafts[comment.id] = {
      description: '',
      draft: '',
      imageUrl: '',
      previewText: '',
      useImage: false,
    };
  }
  return engagementDrafts[comment.id];
}

function profileUrl(username) {
  return `https://www.instagram.com/${encodeURIComponent(username)}/`;
}

async function lookupContactPost(comment) {
  if (!/^[A-Za-z0-9._]{1,30}$/.test(comment.username || '')) {
    throw new Error('사용자 이름을 확인할 수 없습니다.');
  }
  showNotice('상대방 게시물을 불러오고 있어요…');
  const result = await meta(data.ig, {
    fields: `business_discovery.username(${comment.username}){username,media.limit(10){id,caption,media_type,timestamp,permalink}}`,
  });
  const posts = result.business_discovery?.media?.data || [];
  const datedPosts = posts
    .filter((post) => post.timestamp && !Number.isNaN(Date.parse(post.timestamp)))
    .sort((a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp));
  if (!datedPosts.length) {
    throw new Error('게시물을 찾지 못했습니다. 프로필에서 직접 확인해 주세요.');
  }

  const post = datedPosts[0];
  const memory = getEngagement(comment);
  memory.description = post.caption || '';
  memory.imageUrl = '';
  memory.previewText = `${post.timestamp ? `${new Date(post.timestamp).toLocaleDateString('ko-KR')} · ` : ''}${post.caption || '게시물 설명 없음'}`;
  memory.postUrl = commentLink({ postUrl: post.permalink });
  try {
    const mediaResult = await meta(data.ig, {
      fields: `business_discovery.username(${comment.username}){media.limit(10){id,media_type,media_url,thumbnail_url}}`,
    });
    const media = (mediaResult.business_discovery?.media?.data || [])
      .find((item) => String(item.id) === String(post.id));
    const imageUrl = media?.media_type === 'VIDEO' ? media.thumbnail_url : media?.media_url;
    if (imageUrl && new URL(imageUrl).protocol === 'https:') memory.imageUrl = imageUrl;
  } catch {
    // The post text and link are still useful when image access is unavailable.
  }
  showNotice('조회된 게시물 중 가장 최근 항목입니다. Instagram에서 최신 게시물인지 확인해 주세요.');
}

async function generateEngagement(comment) {
  const memory = getEngagement(comment);
  if (memory.useImage && !memory.imageUrl) {
    throw new Error('먼저 게시물을 불러와 이미지가 표시되는지 확인하세요.');
  }
  if (!memory.useImage && !memory.description.trim()) {
    throw new Error('게시물 설명을 입력하거나 게시물을 불러와 주세요.');
  }
  if (!(await consent())) return false;

  showNotice('답방 추천 댓글을 만들고 있어요…');
  const parts = [{
    text: buildVisitPrompt({ postDescription: memory.description, style: data.style }),
  }];
  if (memory.useImage) {
    let image;
    try {
      const response = await fetch(memory.imageUrl, {
        cache: 'no-store',
        referrerPolicy: 'no-referrer',
      });
      if (!response.ok) throw new Error();
      image = await response.blob();
    } catch {
      throw new Error('이미지를 가져오지 못했습니다. 브라우저 또는 Instagram의 접근 제한일 수 있습니다.');
    }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(image.type) || image.size > 4 * 1024 * 1024) {
      throw new Error('지원하지 않는 이미지이거나 4MB를 초과했습니다.');
    }
    parts.push({
      inline_data: {
        mime_type: image.type,
        data: await fileToBase64(image),
      },
    });
  }
  memory.draft = await generate(parts);
  showNotice('댓글을 만들었어요. 수정한 뒤 복사해 주세요.');
}

async function copyText(value, id = '') {
  if (!value.trim()) {
    showNotice('복사할 댓글을 먼저 만들어 주세요.', true);
    return;
  }
  try {
    await navigator.clipboard.writeText(value);
    showNotice('복사했어요. Instagram에서 직접 등록해 주세요.');
    copiedId.value = id;
    clearTimeout(copiedTimer);
    copiedTimer = setTimeout(() => { copiedId.value = ''; }, 1800);
  } catch {
    showNotice('댓글을 길게 눌러 직접 복사해 주세요.', true);
  }
}

async function completeContact(comment) {
  const key = comment.username.toLowerCase();
  if (!(await askConfirm({
    title: '답방을 완료할까요?',
    message: `@${comment.username}님의 게시물에 직접 댓글을 남겼을 때 완료로 표시해 주세요.`,
    confirmLabel: '남겼어요',
  }))) return;
  data.contacts[key] ||= { name: comment.username, done: false };
  const contact = data.contacts[key];
  contact.done = true;
  data.history.unshift({ date: new Date().toISOString(), name: comment.username });
  save();
  showNotice('답방을 기록했어요.');
}

function canVisit(comment) {
  return Boolean(connectedUsername.value && comment.username
    && comment.username.toLowerCase() !== connectedUsername.value.toLowerCase());
}

function contactDone(comment) {
  return Boolean(data.contacts[comment.username?.toLowerCase()]?.done);
}

function hasReplied(comment) {
  return comment.status === '답변 있음' || comment.sendLock?.state === 'confirmed';
}

function needsVisit(comment) {
  return hasReplied(comment)
    && canVisit(comment)
    && Boolean(data.contacts[comment.username.toLowerCase()])
    && !contactDone(comment);
}

async function loadVisitPost(comment) {
  const memory = getEngagement(comment);
  if (memory.loading) return;
  memory.loading = true;
  memory.lookupError = '';
  try {
    await lookupContactPost(comment);
  } catch (error) {
    memory.lookupError = error.message || '게시물을 불러오지 못했습니다.';
  } finally {
    memory.loading = false;
  }
}

function toggleSkip(comment) {
  comment.skipped = !comment.skipped;
  swipedId.value = null;
  save();
  showNotice(comment.skipped ? `@${comment.username || '작성자'} 댓글을 넘겼어요.` : '답글 대기로 되돌렸어요.');
}

const rowSwipe = { id: null, x: 0, y: 0, dx: 0, element: null, horizontal: null };
function onRowTouchStart(event, comment) {
  if (event.touches.length !== 1) return;
  const element = event.currentTarget.querySelector('.comment-row');
  Object.assign(rowSwipe, {
    id: comment.id,
    x: event.touches[0].clientX,
    y: event.touches[0].clientY,
    dx: 0,
    element,
    horizontal: null,
    base: swipedId.value === comment.id ? -ROW_ACTIONS_WIDTH : 0,
  });
  if (swipedId.value && swipedId.value !== comment.id) swipedId.value = null;
}
function onRowTouchMove(event) {
  if (!rowSwipe.element) return;
  const dx = event.touches[0].clientX - rowSwipe.x;
  const dy = event.touches[0].clientY - rowSwipe.y;
  if (rowSwipe.horizontal === null && (Math.abs(dx) > 8 || Math.abs(dy) > 8)) {
    rowSwipe.horizontal = Math.abs(dx) > Math.abs(dy) * 1.3;
  }
  if (!rowSwipe.horizontal) return;
  rowSwipe.dx = Math.min(0, Math.max(-ROW_ACTIONS_WIDTH - 30, rowSwipe.base + dx));
  rowSwipe.element.style.transition = 'none';
  rowSwipe.element.style.transform = `translateX(${rowSwipe.dx}px)`;
}
function onRowTouchEnd() {
  const { element, horizontal, dx, id } = rowSwipe;
  rowSwipe.element = null;
  if (!element) return;
  element.style.transition = '';
  element.style.transform = '';
  if (horizontal) swipedId.value = dx < -ROW_ACTIONS_WIDTH / 2 ? id : null;
}
function onRowClick(event, comment) {
  if (swipedId.value) {
    swipedId.value = null;
    return;
  }
  openComment(comment);
}

async function sendReply(comment) {
  await run(() => publishReply(comment));
  if (
    comment.sendLock?.state === 'confirmed'
    && canVisit(comment)
    && !contactDone(comment)
    && !getEngagement(comment).previewText
  ) {
    loadVisitPost(comment);
  }
}

function autoGrow(event) {
  const element = event.target;
  element.style.height = 'auto';
  element.style.height = `${element.scrollHeight}px`;
}

function openTab(tab) {
  if (commentDetail.value && history.state?.itdapComment) history.replaceState(null, '');
  if (currentTab.value === 'guide' && tab !== 'guide' && (history.state?.itdapGuide || location.hash === '#guide')) {
    const url = new URL(location.href);
    if (url.hash === '#guide') url.hash = '';
    history.replaceState(null, '', url);
  }
  currentTab.value = tab;
  menuOpen.value = false;
  commentDetail.value = false;
  if (tab === 'comments') {
    commentFilter.value = '미답변 후보';
    commentSearch.value = '';
    pinnedCommentId.value = null;
    commentIndex.value = 0;
  }
  clearNotice();
  nextTick(() => {
    document.querySelector(`#${tab} h2`)?.focus({ preventScroll: true });
  });
}

function openGuide() {
  guideReturnTab = currentTab.value;
  history.pushState({ itdapGuide: true }, '', '#guide');
  openTab('guide');
  nextTick(() => window.scrollTo(0, 0));
}

function closeGuide() {
  if (history.state?.itdapGuide) history.back();
  else openTab(guideReturnTab);
}

function openComment(comment, fromHome = false) {
  if (fromHome) {
    currentTab.value = 'comments';
    commentFilter.value = 'all';
    commentSearch.value = '';
    pinnedCommentId.value = null;
  }
  const index = sortedComments.value.findIndex((item) => item.id === comment.id);
  if (index < 0) return;
  cardMotion.value = '';
  commentIndex.value = index;
  commentDetail.value = true;
  history.pushState({ itdapComment: true }, '');
  nextTick(() => {
    window.scrollTo(0, 0);
    document.getElementById('detailHeading')?.focus({ preventScroll: true });
  });
}

function closeComment() {
  clearNotice();
  if (history.state?.itdapComment) history.back();
  else commentDetail.value = false;
}

function onHistoryChange() {
  const isGuideEntry = history.state?.itdapGuide || location.hash === '#guide';
  if (isGuideEntry && currentTab.value !== 'guide') {
    guideReturnTab = currentTab.value;
    openTab('guide');
  } else if (currentTab.value === 'guide' && !isGuideEntry) {
    openTab(guideReturnTab);
    nextTick(() => document.getElementById(
      guideReturnTab === 'settings' ? 'settingsGuideLink' : 'setupGuideLink',
    )?.focus({ preventScroll: true }));
  }
  if (commentDetail.value && !history.state?.itdapComment) {
    commentDetail.value = false;
    clearNotice();
    nextTick(() => document.getElementById('commentsHeading')?.focus({ preventScroll: true }));
  }
}

function closeMenuOnEscape(event) {
  if (event.key === 'Escape' && confirmState.open) {
    answerConfirm(false);
    return;
  }
  if (event.key === 'Escape' && menuOpen.value) {
    menuOpen.value = false;
    document.getElementById('menuToggle')?.focus();
  }
}

function onDocumentClick(event) {
  const path = event.composedPath();
  if (
    menuOpen.value
    && !path.includes(document.getElementById('mainNav'))
    && !path.includes(document.getElementById('menuToggle'))
  ) {
    menuOpen.value = false;
  }
}

function exportHistory() {
  const blob = new Blob([JSON.stringify({
    comments: data.comments,
    contacts: data.contacts,
    history: data.history,
    style: data.style,
  }, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'itdap-backup.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function saveSettings() {
  const accountId = accountIdInput.value.trim();
  if (accountId && !/^\d+$/.test(accountId)) {
    showNotice('Instagram 계정 ID는 숫자로 입력하세요.', true);
    return false;
  }

  const nextToken = tokenInput.value.trim() || token.value;
  const nextKey = keyInput.value.trim() || key.value;
  if (
    rememberKeys.value
    && !(await askConfirm({
      title: '이 기기에 키를 저장할까요?',
      message: '암호화된 보관함이 아니며 이 기기에 접근하는 사람이나 악성 코드에 노출될 수 있습니다.',
      confirmLabel: '저장하기',
    }))
  ) return false;

  try {
    if (rememberKeys.value) {
      localStorage.setItem(SECRET_STORE, JSON.stringify({
        token: nextToken,
        key: nextKey,
      }));
    } else {
      localStorage.removeItem(SECRET_STORE);
    }
  } catch {
    showNotice('기기에 저장하지 못했습니다. 브라우저 저장 설정을 확인하세요.', true);
    return false;
  }
  if (data.ig !== accountId) data.account = null;
  data.ig = accountId;
  data.style = styleInput.value.trim();
  data.model = modelInput.value.trim();
  token.value = nextToken;
  key.value = nextKey;
  tokenInput.value = '';
  keyInput.value = '';
  if (!save()) return false;
  showNotice('설정을 적용했습니다.');
  return true;
}

async function connectAccount() {
  if (!/^\d+$/.test(accountIdInput.value.trim())) {
    showNotice('Instagram 계정 숫자 ID를 입력하세요.', true);
    return;
  }
  if (!tokenInput.value.trim()) {
    showNotice('Meta 토큰을 입력하세요.', true);
    return;
  }
  if (!(await saveSettings())) return;
  await run(async () => {
    const account = await meta(data.ig, { fields: 'id,username' });
    if (typeof account.username !== 'string' || !account.username.trim()) {
      throw new Error('계정 사용자 이름을 확인하지 못했습니다. Instagram 연결과 권한을 확인하세요.');
    }
    data.account = { id: data.ig, username: account.username };
    if (!save()) throw new Error('계정 정보를 저장하지 못했습니다. 저장 공간을 확인하세요.');
    showNotice(`@${account.username} 계정에 연결했어요.`);
  });
}

function forgetKeys() {
  try {
    localStorage.removeItem(SECRET_STORE);
  } catch {
    showNotice('저장된 키를 삭제하지 못했습니다. 브라우저 저장 설정을 확인하세요.', true);
    return;
  }
  token.value = '';
  key.value = '';
  tokenInput.value = '';
  keyInput.value = '';
  rememberKeys.value = false;
  showNotice('저장된 토큰과 키를 삭제했습니다.');
}

function moveComment(direction) {
  cardMotion.value = direction > 0 ? 'next' : 'prev';
  if (direction > 0 && pinnedCommentId.value) {
    const pinned = data.comments.find((comment) => comment.id === pinnedCommentId.value);
    const included = pinned
      && commentFilter.value !== 'all'
      && pinned.status !== commentFilter.value;
    pinnedCommentId.value = null;
    if (!included) commentIndex.value += 1;
  } else {
    pinnedCommentId.value = null;
    commentIndex.value += direction;
  }
  commentIndex.value = Math.max(
    0,
    Math.min(commentIndex.value, sortedComments.value.length - 1),
  );
}

function resetCommentList() {
  pinnedCommentId.value = null;
  commentIndex.value = 0;
}

function onTouchStart(event) {
  if (event.target.closest('textarea,input,select,button,a')) return;
  if (event.touches.length === 1) {
    event.currentTarget.dataset.touchX = String(event.touches[0].clientX);
    event.currentTarget.dataset.touchY = String(event.touches[0].clientY);
  }
}

function onTouchMove(event) {
  const startX = Number(event.currentTarget.dataset.touchX);
  const startY = Number(event.currentTarget.dataset.touchY);
  if (!Number.isFinite(startX) || reducedMotion?.matches) return;
  const deltaX = event.touches[0].clientX - startX;
  const deltaY = event.touches[0].clientY - startY;
  if (!dragging.value && (Math.abs(deltaX) < 10 || Math.abs(deltaX) < Math.abs(deltaY) * 1.5)) return;
  const atEdge = (deltaX > 0 && commentIndex.value === 0)
    || (deltaX < 0 && commentIndex.value >= sortedComments.value.length - 1);
  dragging.value = true;
  dragX.value = deltaX * (atEdge ? 0.18 : 0.55);
}

function settleDrag(navigated) {
  if (navigated) {
    dragX.value = 0;
    requestAnimationFrame(() => { dragging.value = false; });
  } else {
    dragging.value = false;
    dragX.value = 0;
  }
}

function onTouchEnd(event) {
  const startX = Number(event.currentTarget.dataset.touchX);
  const startY = Number(event.currentTarget.dataset.touchY);
  delete event.currentTarget.dataset.touchX;
  delete event.currentTarget.dataset.touchY;
  if (!Number.isFinite(startX) || !event.changedTouches.length) {
    settleDrag(false);
    return;
  }
  const deltaX = event.changedTouches[0].clientX - startX;
  const deltaY = event.changedTouches[0].clientY - startY;
  let navigated = false;
  if (Math.abs(deltaX) >= 70 && Math.abs(deltaX) >= Math.abs(deltaY) * 1.5) {
    if (deltaX < 0 && commentIndex.value < sortedComments.value.length - 1) {
      moveComment(1);
      navigated = true;
    }
    if (deltaX > 0 && commentIndex.value > 0) {
      moveComment(-1);
      navigated = true;
    }
  }
  settleDrag(navigated);
}

onMounted(() => {
  if (showSplash.value) {
    splashTimer = setTimeout(hideSplash, reducedMotion?.matches ? 1500 : 3800);
    nextTick(() => document.querySelector('.splash')?.focus({ preventScroll: true }));
  }
  trackHeaderHeight();
  document.body.dataset.tab = currentTab.value;
  document.addEventListener('keydown', closeMenuOnEscape);
  document.addEventListener('click', onDocumentClick);
  window.addEventListener('popstate', onHistoryChange);
  window.addEventListener('pagehide', flushSave);
  if ('serviceWorker' in navigator && location.protocol === 'https:') {
    navigator.serviceWorker.register('./sw.js').catch(() => {
      showNotice('오프라인 지원을 준비하지 못했습니다. 페이지는 계속 사용할 수 있습니다.', true);
    });
  }
});

onUnmounted(() => {
  headerObserver?.disconnect();
  document.removeEventListener('keydown', closeMenuOnEscape);
  document.removeEventListener('click', onDocumentClick);
  window.removeEventListener('popstate', onHistoryChange);
  window.removeEventListener('pagehide', flushSave);
  clearTimeout(saveTimer);
  clearTimeout(copiedTimer);
});
</script>

<template>
  <a class="skip-link" href="#mainContent">본문으로 건너뛰기</a>
  <header>
    <button
      id="menuToggle"
      v-show="currentTab !== 'guide'"
      class="menu-toggle"
      type="button"
      :aria-label="menuOpen ? '메뉴 닫기' : '메뉴 열기'"
      :aria-expanded="String(menuOpen)"
      aria-controls="mainNav"
      @click="menuOpen = !menuOpen"
    >
      <svg v-if="!menuOpen" class="menu-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
      <svg v-else class="menu-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>
    </button>
    <div class="brand">
      <img class="brand-mark" :src="`${BASE_URL}icons/icon.svg`" alt="" aria-hidden="true">
      <span>잇답</span>
    </div>
    <span v-if="connectedUsername" class="header-account">@{{ connectedUsername }}</span>
  </header>

  <main id="mainContent" :style="{ '--nav-dir': navDirection }">
    <div id="notice" role="status" :class="{ error: notice.error, floating: commentDetail && currentTab === 'comments', 'on-login': !token && currentTab === 'home' }">
      <Transition name="notice">
        <p v-if="notice.message" :key="String(notice.error)" class="notice-message">
          <Illustration v-if="notice.error" name="connection-error" :width="36" :float="false" class="notice-art" />
          <Illustration v-else-if="/연결했어요/.test(notice.message)" name="connection-success" :width="36" :float="false" class="notice-art" />
          <span>{{ notice.message }}</span>
          <button type="button" class="notice-close" aria-label="알림 닫기" @click="clearNotice"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>
        </p>
      </Transition>
    </div>
    <Transition name="sync">
    <div v-if="syncProgress.active" class="sync-progress" aria-label="댓글 업데이트 진행 상황">
      <div class="sync-progress-heading">
        <span class="sync-spinner" aria-hidden="true"></span>
        <div>
          <strong>댓글을 업데이트하고 있어요</strong>
          <Transition name="phase" mode="out-in">
            <p :key="syncProgress.phase">{{ syncProgress.phase }}</p>
          </Transition>
        </div>
        <span v-if="syncProgress.total" class="sync-count">{{ syncProgress.done }} / {{ syncProgress.total }}</span>
      </div>
      <div
        class="sync-progress-bar"
        :class="{ indeterminate: !syncProgress.total }"
        role="progressbar"
        aria-valuemin="0"
        :aria-valuemax="syncProgress.total || undefined"
        :aria-valuenow="syncProgress.total ? syncProgress.done : undefined"
        :aria-label="`${syncProgress.phase} 진행 상황`"
      >
        <span :style="syncProgress.total ? { transform: `scaleX(${syncProgress.done / syncProgress.total})` } : null"></span>
      </div>
      <p class="sync-help">게시물과 답글을 차례로 확인하고 있어요. 잠시만 기다려 주세요.</p>
    </div>
    </Transition>

    <Transition name="view" appear>
    <section v-show="currentTab === 'home'" id="home">
      <div v-if="!token" class="login-screen">
        <p class="login-wordmark">잇답</p>
        <Illustration name="chat-heart" :width="200" class="login-hero-img">
          <svg class="login-hero" viewBox="0 0 220 170" aria-hidden="true">
          <g>
            <path d="M38 20h70a32 32 0 0 1 32 32v26a32 32 0 0 1-32 32H62l-24 18 4-19a32 32 0 0 1-28-31V52a32 32 0 0 1 32-32Z" fill="url(#lgBack)"/>
            <path d="M38 20h70a32 32 0 0 1 32 32v26a32 32 0 0 1-32 32H62l-24 18 4-19a32 32 0 0 1-28-31V52a32 32 0 0 1 32-32Z" fill="url(#lgShine)"/>
            <path d="M104 44h66a34 34 0 0 1 34 34v30a34 34 0 0 1-34 34h-4l6 20-26-20h-42a34 34 0 0 1-34-34V78a34 34 0 0 1 34-34Z" fill="url(#lgFront)"/>
            <path d="M104 44h66a34 34 0 0 1 34 34v30a34 34 0 0 1-34 34h-4l6 20-26-20h-42a34 34 0 0 1-34-34V78a34 34 0 0 1 34-34Z" fill="url(#lgShine)"/>
            <path d="M137 116s-26-15-26-32a14 14 0 0 1 26-7 14 14 0 0 1 26 7c0 17-26 32-26 32Z" fill="#fff"/>
          </g>
        </svg>
        </Illustration>
        <h2 class="login-title">인스타그램 계정을<br>연결하고 시작해요</h2>
        <p class="login-sub">댓글 확인부터 AI 답글까지,<br>잇답이 소통을 더 쉽게 도와드릴게요.</p>
        <form class="login-form" @submit.prevent="connectAccount">
          <div v-for="field in LOGIN_FIELDS" :key="field.name" class="login-field-wrap">
            <label class="login-field">
              <svg v-if="field.icon === 'user'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>
              <svg v-else-if="field.icon === 'key'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M17 6l3 3M15 8l2 2"/></svg>
              <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l2 5.5L19.5 10 14 12l-2 5.5L10 12 4.5 10 10 8.5z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/></svg>
              <input
                v-model="field.model.value"
                :name="field.name"
                :type="field.type"
                :inputmode="field.inputmode"
                :autocomplete="field.autocomplete"
                :placeholder="field.placeholder"
                :aria-label="field.placeholder"
                :required="field.required"
              >
              <span v-if="!field.required" class="login-optional">선택</span>
            </label>
            <button
              type="button"
              class="login-help"
              :aria-label="`${field.placeholder} 도움말`"
              :aria-expanded="String(loginHelp === field.name)"
              @click="loginHelp = loginHelp === field.name ? '' : field.name"
            ><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.5M12 17h.01"/></svg></button>
            <p v-if="loginHelp === field.name" class="login-help-text">{{ field.help }}</p>
          </div>
          <label class="login-toggle">
            <span>이 기기에서 로그인 유지</span>
            <input v-model="rememberKeys" type="checkbox" role="switch">
            <span class="switch" aria-hidden="true"></span>
          </label>
          <button type="submit" class="login-submit" :disabled="busy">
            계정 연결하기
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
          </button>
          <button id="setupGuideLink" type="button" class="guide-link" @click="openGuide">계정 연결 방법 알아보기 →</button>
        </form>
      </div>
      <template v-else>
        <div class="home-summary home-hero">
          <div class="home-hero-text">
            <span class="eyebrow">{{ todayLabel }}</span>
            <h2 tabindex="-1">오늘도<br>좋은 소통을 이어가요! 👋</h2>
            <p class="home-intro">댓글 답변부터 답방까지,<br>잇답이 더 쉽게 도와드릴게요.</p>
          </div>
          <Illustration name="chat-heart" :width="160" class="home-hero-art">
            <svg class="login-hero home-hero-art" viewBox="0 0 220 170" aria-hidden="true">
            <path d="M38 20h70a32 32 0 0 1 32 32v26a32 32 0 0 1-32 32H62l-24 18 4-19a32 32 0 0 1-28-31V52a32 32 0 0 1 32-32Z" fill="url(#lgBack)"/>
            <path d="M104 44h66a34 34 0 0 1 34 34v30a34 34 0 0 1-34 34h-4l6 20-26-20h-42a34 34 0 0 1-34-34V78a34 34 0 0 1 34-34Z" fill="url(#lgFront)"/>
            <path d="M137 116s-26-15-26-32a14 14 0 0 1 26-7 14 14 0 0 1 26 7c0 17-26 32-26 32Z" fill="#fff"/>
          </svg>
          </Illustration>
          <div class="stat-card">
            <button type="button" class="stat" @click="commentFilter = '미답변 후보'; openTab('comments')">
              <span class="stat-label"><span class="stat-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11.5a8 8 0 0 1-8 8 8.5 8.5 0 0 1-3-.5L4 20l1.2-4A8 8 0 1 1 20 11.5Z"/><path d="M8.5 11.5h7"/></svg></span>답변 대기</span>
              <span class="stat-value"><strong aria-hidden="true">{{ shownPending }}</strong><span class="sr-only">{{ pendingCount }}</span><span class="stat-chevron" aria-hidden="true">›</span></span>
            </button>
            <button type="button" class="stat" @click="openTab('comments'); commentFilter = 'visit'; resetCommentList()">
              <span class="stat-label"><span class="stat-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span>답방 대기</span>
              <span class="stat-value"><strong aria-hidden="true">{{ shownContacts }}</strong><span class="sr-only">{{ contactsCount }}</span><span class="stat-chevron" aria-hidden="true">›</span></span>
            </button>
            <div class="stat">
              <span class="stat-label"><span class="stat-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 20V12M12 20V5M18 20v-9"/></svg></span>처리율</span>
              <span class="stat-value"><strong>{{ handledPercent }}%</strong></span>
            </div>
          </div>
          <button id="sync" type="button" :class="{ 'is-syncing': syncProgress.active }" :disabled="busy" @click="run(sync)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.7 9a7 7 0 0 1 11.6-2L20 12M4 12l2.7 5A7 7 0 0 0 18.3 15"/></svg>
            {{ syncProgress.active ? '업데이트 중' : '댓글 업데이트' }}
          </button>
        </div>
        <div class="recent-section">
          <div class="section-heading">
            <h2>최근 받은 댓글</h2>
            <button class="text-button" type="button" @click="openTab('comments')">전체 보기 ›</button>
          </div>
          <Illustration v-if="!recentComments.length" name="empty-inbox" :width="120" class="empty-art" />
          <p v-if="!recentComments.length" class="empty">댓글이 없어요. 위에서 댓글을 업데이트해 주세요.</p>
          <ul v-else class="recent-cards">
            <li v-for="(comment, index) in recentComments" :key="comment.id" :style="{ '--i': index }">
              <div class="recent-card comment-row" role="button" tabindex="0" @click="openComment(comment, true)" @keydown.enter="openComment(comment, true)">
                <span class="avatar" :class="`tone-${avatarTone(comment.username)}`" aria-hidden="true">{{ (comment.username || '?').slice(0, 1).toUpperCase() }}</span>
                <span class="recent-body">
                  <span class="recent-top"><strong>{{ comment.username ? `@${comment.username}` : '작성자 확인 불가' }}</strong><time>{{ shortTime(comment.timestamp) }}</time></span>
                  <span class="recent-text">{{ comment.text || '댓글 내용이 없습니다.' }}</span>
                  <span class="recent-cta">{{ isPending(comment) ? '답변하기 →' : statusLabel(comment.status) }}</span>
                  <small class="sr-only">{{ statusLabel(comment.status) }}</small>
                </span>
                <img v-if="comment.postImage" class="recent-thumb" :src="comment.postImage" alt="" width="64" height="64" loading="lazy" referrerpolicy="no-referrer" @error="comment.postImage = ''">
              </div>
            </li>
          </ul>
        </div>
        <div class="card connection-card">
          <h2>연결 상태</h2>
          <p>{{ connectedUsername ? `@${connectedUsername} 연결됨 · ` : '' }}{{ stateText }}</p>
          <button class="text-button" type="button" @click="openTab('settings')">연결 설정</button>
        </div>
      </template>
    </section>
    </Transition>

    <Transition name="view">
    <section v-show="currentTab === 'comments'" id="comments">
      <Transition name="pop">
      <div v-show="!commentDetail" class="comments-list-view">
      <h2 id="commentsHeading" class="large-title" tabindex="-1">댓글</h2>
      <div class="filter-chips segmented" aria-label="댓글 상태" :style="{ '--seg-index': filterIndex, '--seg-count': COMMENT_FILTERS.length }">
        <span class="segmented-thumb" aria-hidden="true"></span>
        <button v-for="filter in COMMENT_FILTERS" :key="filter.value" type="button" :aria-pressed="commentFilter === filter.value"
          @click="commentFilter = filter.value; resetCommentList()"
        >{{ filter.label }}<span v-if="statusCount(filter.value)" class="seg-count">{{ statusCount(filter.value) }}</span></button>
      </div>
      <div class="list-tools">
        <label class="search-label"><span class="sr-only">댓글 검색</span>
          <input v-model="commentSearch" type="search" placeholder="작성자 또는 댓글 검색" aria-label="댓글 검색" @input="resetCommentList">
        </label>
        <label class="filter-label"><span class="sr-only">정렬</span>
          <select v-model="commentSort" aria-label="정렬" @change="resetCommentList">
            <option value="newest">최신순</option>
            <option value="oldest">오래된순</option>
          </select>
        </label>
      </div>
      <Illustration v-if="!sortedComments.length" name="empty-inbox" :width="120" class="empty-art" />
      <p v-if="data.comments.length === 0" class="empty">홈에서 댓글을 업데이트해 주세요.</p>
      <p v-else-if="sortedComments.length === 0" class="empty">{{ commentFilter === 'all' ? '해당하는 댓글이 없어요.' : '모두 처리했어요 🎉' }}</p>
      <ul v-else class="comment-list">
        <li
          v-for="(comment, index) in sortedComments"
          :key="comment.id"
          class="swipe-row"
          :class="{ 'is-swiped': swipedId === comment.id }"
          :style="{ '--i': index }"
          @touchstart.passive="onRowTouchStart($event, comment)"
          @touchmove.passive="onRowTouchMove"
          @touchend.passive="onRowTouchEnd"
          @touchcancel.passive="onRowTouchEnd"
        >
          <div class="row-actions" :aria-hidden="swipedId === comment.id ? null : 'true'">
            <button
              v-if="needsVisit(comment)"
              type="button"
              class="row-action visit"
              :tabindex="swipedId === comment.id ? null : -1"
              @click="swipedId = null; completeContact(comment)"
            >답방<br>완료</button>
            <button
              v-else-if="comment.status === '미답변 후보'"
              type="button"
              class="row-action skip"
              :tabindex="swipedId === comment.id ? null : -1"
              @click="toggleSkip(comment)"
            >{{ comment.skipped ? '되돌리기' : '넘기기' }}</button>
          </div>
          <button type="button" class="comment-row" @click="onRowClick($event, comment)">
            <span class="unread-dot" :class="{ 'is-off': !isPending(comment) }" aria-hidden="true"></span>
            <span class="avatar" :class="`tone-${avatarTone(comment.username)}`" aria-hidden="true">{{ (comment.username || '?').slice(0, 1).toUpperCase() }}</span>
            <span class="row-content">
              <span class="row-top">
                <strong>{{ comment.username ? `@${comment.username}` : '작성자 확인 불가' }}</strong>
                <em v-if="needsVisit(comment)" class="state-pill wait">답방 대기</em>
                <em v-else-if="hasReplied(comment) && contactDone(comment)" class="state-pill done">완료</em>
                <em v-else-if="comment.status === '확인 필요'" class="state-pill check">확인 필요</em>
                <em v-else-if="comment.skipped" class="state-pill skipped">넘김</em>
                <time :datetime="comment.timestamp">{{ shortTime(comment.timestamp) }} ›</time>
              </span>
              <span>{{ hasReplied(comment) && comment.replyText ? `나: ${comment.replyText}` : (comment.text || '댓글 내용이 없습니다.') }}</span>
              <small class="sr-only">{{ statusLabel(comment.status) }}</small>
            </span>
          </button>
        </li>
      </ul>
      </div>
      </Transition>
      <Transition name="push">
      <div v-show="commentDetail" class="comment-detail-view">
      <div class="chat-head">
        <button type="button" class="back-button" aria-label="댓글 목록으로 돌아가기" @click="closeComment">
          <svg viewBox="0 0 12 20" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 2 2 10l8 8"/></svg>
        </button>
        <span class="avatar" :class="`tone-${avatarTone(visibleComments[0]?.username)}`" aria-hidden="true">{{ (visibleComments[0]?.username || '?').slice(0, 1).toUpperCase() }}</span>
        <div class="chat-peer">
          <h2 id="detailHeading" tabindex="-1">
            <span class="sr-only">댓글 상세 · </span>{{ visibleComments[0]?.username ? `@${visibleComments[0].username}` : '댓글 상세' }}
          </h2>
          <div class="chat-progress">
            <small aria-live="polite">{{ sortedComments.length ? `${commentIndex + 1} / ${sortedComments.length}` : '' }}</small>
            <span class="chat-progress-track" role="progressbar" aria-label="댓글 처리 진행률" :aria-valuenow="handledPercent" aria-valuemin="0" aria-valuemax="100">
              <span :style="{ width: `${handledPercent}%` }"></span>
            </span>
            <small>처리 {{ handledPercent }}%</small>
          </div>
        </div>
        <div class="chat-nav">
          <button
            type="button"
            aria-label="이전 댓글"
            :disabled="commentIndex === 0 || sortedComments.length === 0"
            @click="moveComment(-1)"
          ><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="m6 15 6-6 6 6"/></svg></button>
          <button
            type="button"
            aria-label="다음 댓글"
            :disabled="commentIndex >= sortedComments.length - 1 || sortedComments.length === 0"
            @click="moveComment(1)"
          ><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>
        </div>
      </div>
      <div
        id="commentList"
        class="comment-carousel"
        :class="{ 'is-dragging': dragging }"
        :style="dragX ? { transform: `translateX(${dragX}px)`, opacity: 1 - Math.min(Math.abs(dragX) / 500, 0.3) } : null"
        @touchstart.passive="onTouchStart"
        @touchmove.passive="onTouchMove"
        @touchend.passive="onTouchEnd"
        @touchcancel.passive="settleDrag(false)"
      >
        <p v-if="data.comments.length === 0" class="empty">홈에서 댓글을 업데이트해 주세요.</p>
        <p v-else-if="sortedComments.length === 0" class="empty">해당하는 댓글이 없어요.</p>
        <article
          v-for="comment in visibleComments"
          :key="comment.id"
          class="comment-card chat-thread"
          :class="cardMotion && `card-${cardMotion}`"
        >
          <p class="chat-info">내 게시글에 달린 댓글 · {{ displayTime(comment.timestamp) }}</p>
          <component
            :is="commentLink(comment) ? 'a' : 'div'"
            class="post-ctx"
            :href="commentLink(comment) || null"
            :target="commentLink(comment) ? '_blank' : null"
            :rel="commentLink(comment) ? 'noopener noreferrer' : null"
          >
            <img
              v-if="comment.postImage"
              class="post-ctx-thumb"
              :src="comment.postImage"
              alt=""
              width="48"
              height="48"
              loading="lazy"
              referrerpolicy="no-referrer"
              @error="comment.postImage = ''"
            >
            <span v-else class="post-ctx-thumb is-empty" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/></svg>
            </span>
            <span class="post-ctx-text">{{ comment.postCaption || '내 게시글 보러 가기' }}</span>
            <svg v-if="commentLink(comment)" class="post-ctx-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>
          </component>
          <span
            class="tag"
            :class="{
              'status-done': comment.status === '답변 있음',
              'status-unknown': comment.status === '확인 필요',
            }"
          >{{ statusLabel(comment.status) }}</span>

          <div class="msg-name">{{ comment.username ? `@${comment.username}` : '작성자 확인 불가' }}</div>
          <div class="msg them">
            <span class="avatar" :class="`tone-${avatarTone(comment.username)}`" aria-hidden="true">{{ (comment.username || '?').slice(0, 1).toUpperCase() }}</span>
            <p class="bubble received-comment">{{ comment.text || '댓글 내용이 없습니다.' }}</p>
            <time class="msg-time" :datetime="comment.timestamp">{{ shortTime(comment.timestamp) }}</time>
          </div>

          <template v-if="comment.sendLock || comment.status === '답변 있음'">
            <div class="msg me">
              <p class="bubble">{{ comment.replyText || (comment.sendLock ? comment.draft : '') || '이 댓글에 답글을 남겼어요' }}</p>
            </div>
            <p
              class="receipt"
              :class="{ 'confirmed-hint': comment.sendLock?.state === 'confirmed' || (!comment.sendLock && comment.status === '답변 있음') }"
            >
              <template v-if="!comment.sendLock">인스타그램에 등록됨{{ comment.replyTimestamp ? ` · ${displayTime(comment.replyTimestamp)}` : '' }}</template>
              <template v-else-if="comment.sendLock.state === 'confirmed'"><Illustration name="reply-complete" :width="22" :float="false" class="inline-art" />등록 및 재조회 확인됨</template>
              <template v-else>등록 결과 확인 필요: Instagram에서 확인하세요. 중복 등록을 막고 있습니다.</template>
            </p>
            <div v-if="comment.sendLock && comment.sendLock.state !== 'confirmed'" class="suggest">
              <button type="button" @click="unlockReply(comment)">Instagram에서 확인함 · 잠금 해제</button>
            </div>
          </template>

          <p v-if="!connectedUsername && (comment.sendLock?.state === 'confirmed' || comment.status === '답변 있음')" class="hint">
            답방 대상을 확인하려면 홈에서 댓글을 업데이트해 주세요.
          </p>
          <section
            v-if="canVisit(comment) && (comment.sendLock?.state === 'confirmed' || comment.status === '답변 있음')"
            class="visit-panel"
            aria-label="답방"
          >
            <p class="visit-eyebrow">그다음, 답방</p>
            <div class="visit-head">
              <img :src="`${BASE_URL}icons/icon.svg`" alt="" width="28" height="28">
              <p v-if="getEngagement(comment).loading" aria-live="polite">
                최신 게시글을 찾고 있어요 <span class="typing" aria-hidden="true"><i></i><i></i><i></i></span>
              </p>
              <p v-else-if="getEngagement(comment).previewText"><b>{{ comment.username }}</b>님의 최신 게시글이에요! 답방 하러 가볼까요?</p>
              <p v-else-if="getEngagement(comment).lookupError">게시글을 불러오지 못했어요. 프로필에서 최신 게시글을 보고 내용을 알려주세요.</p>
              <p v-else><b>{{ comment.username }}</b>님에게 답방하러 가볼까요?</p>
            </div>

            <template v-if="!getEngagement(comment).loading">
              <a
                v-if="getEngagement(comment).previewText"
                class="post-ctx visit-post"
                :href="getEngagement(comment).postUrl || profileUrl(comment.username)"
                target="_blank"
                rel="noopener noreferrer"
              >
                <img
                  v-if="getEngagement(comment).imageUrl"
                  class="post-ctx-thumb"
                  :src="getEngagement(comment).imageUrl"
                  alt="조회한 게시물 미리보기"
                  width="48"
                  height="48"
                  loading="lazy"
                  referrerpolicy="no-referrer"
                  @error="getEngagement(comment).imageUrl = ''"
                >
                <span v-else class="post-ctx-thumb is-empty" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/></svg>
                </span>
                <span class="post-ctx-text">{{ getEngagement(comment).previewText }}</span>
                <svg class="post-ctx-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>
              </a>
              <template v-else>
                <div class="suggest left">
                  <a class="chip-link" :href="profileUrl(comment.username)" target="_blank" rel="noopener noreferrer">프로필 열기 ↗</a>
                  <button type="button" :disabled="busy" @click="loadVisitPost(comment)">
                    {{ getEngagement(comment).lookupError ? '다시 불러오기' : '최신 게시글 불러오기' }}
                  </button>
                </div>
                <textarea
                  v-model="getEngagement(comment).description"
                  class="visit-description"
                  rows="2"
                  aria-label="최신 게시물 설명"
                  placeholder="최신 게시물의 내용을 간단히 적어주세요"
                ></textarea>
              </template>
              <label v-if="getEngagement(comment).imageUrl" class="image-option">
                <input v-model="getEngagement(comment).useImage" type="checkbox">
                게시물 사진도 참고하기
              </label>
            </template>

            <div v-if="aiPending === `visit-${comment.id}`" class="visit-draft-wrap">
              <p class="visit-draft is-typing" aria-label="답방 댓글 만드는 중"><span class="typing" aria-hidden="true"><i></i><i></i><i></i></span></p>
            </div>
            <div v-else-if="getEngagement(comment).draft" class="visit-draft-wrap">
              <textarea
                v-model="getEngagement(comment).draft"
                class="visit-draft"
                :class="{ 'is-done': contactDone(comment) }"
                rows="3"
                aria-label="답방 추천 댓글"
                @focus="autoGrow"
                @input="autoGrow"
              ></textarea>
              <p class="receipt" :class="{ 'confirmed-hint': contactDone(comment) }">
                {{ contactDone(comment) ? '✓ 답방 완료' : 'AI 추천 초안 · 인스타그램에 직접 남겨주세요' }}
              </p>
            </div>
            <div v-else-if="contactDone(comment)" class="visit-done">
              <Illustration name="visit-complete" :width="96" />
              <p class="receipt confirmed-hint">답방 완료! 오늘도 좋은 소통이었어요</p>
            </div>

            <div v-if="!getEngagement(comment).loading" class="visit-actions">
              <template v-if="contactDone(comment)">
                <button
                  type="button"
                  class="primary"
                  :disabled="commentIndex >= sortedComments.length - 1"
                  @click="moveComment(1)"
                >다음 댓글로 ›</button>
              </template>
              <template v-else-if="getEngagement(comment).draft">
                <button
                  type="button"
                  :disabled="busy"
                  @click="runAi(
                    `visit-${comment.id}`,
                    () => generateEngagement(comment),
                    () => getEngagement(comment).draft,
                    (text) => { getEngagement(comment).draft = text; },
                    '#commentList .visit-draft',
                  )"
                >다시 만들기</button>
                <button
                  type="button"
                  :class="{ 'is-confirmed': copiedId === comment.id }"
                  @click="copyText(getEngagement(comment).draft, comment.id)"
                >{{ copiedId === comment.id ? '✓ 복사됨' : '복사' }}</button>
                <button type="button" class="primary" @click="completeContact(comment)">남겼어요 ✓</button>
              </template>
              <template v-else-if="aiPending !== `visit-${comment.id}`">
                <button
                  type="button"
                  class="ai-wide"
                  :disabled="busy"
                  @click="runAi(
                    `visit-${comment.id}`,
                    () => generateEngagement(comment),
                    () => getEngagement(comment).draft,
                    (text) => { getEngagement(comment).draft = text; },
                    '#commentList .visit-draft',
                  )"
                ><Illustration name="ai-sparkle" :width="24" :float="false" class="inline-art"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l2.2 6.3L20.5 10l-6.3 2.2L12 18.5l-2.2-6.3L3.5 10l6.3-1.7z"/></svg></Illustration>AI 답방 댓글 만들어줘</button>
                <button
                  type="button"
                  :disabled="commentIndex >= sortedComments.length - 1"
                  @click="moveComment(1)"
                >나중에</button>
                <button type="button" @click="completeContact(comment)">직접 남겼어요 ✓</button>
              </template>
            </div>
          </section>

          <div v-if="!comment.sendLock && comment.status !== '답변 있음'" class="composer">
            <button
              class="ai-wide"
              type="button"
              :disabled="busy"
              :aria-busy="aiPending === `reply-${comment.id}` ? 'true' : null"
              @click="runAi(
                `reply-${comment.id}`,
                () => generateComment(comment),
                () => comment.draft,
                (text) => { comment.draft = text; },
                '#commentList .reply-input',
              )"
            >
              <Illustration name="ai-sparkle" :width="24" :float="false" class="inline-art"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2l2.2 6.3L20.5 10l-6.3 2.2L12 18.5l-2.2-6.3L3.5 10l6.3-1.7z"/></svg></Illustration>
              {{ aiPending === `reply-${comment.id}` ? 'AI가 답글을 쓰는 중…' : ((comment.draft || '').trim() ? 'AI 추천 답글 다시 만들기' : 'AI 추천 답글 만들기') }}
            </button>
            <div class="emoji-bar" aria-label="자주 쓰는 이모티콘">
              <button
                v-for="emoji in (emojiExpanded ? [...QUICK_EMOJIS, ...MORE_EMOJIS] : QUICK_EMOJIS)"
                :key="emoji"
                class="emoji-button"
                type="button"
                :aria-label="`${emoji} 추가`"
                @click="insertEmoji(comment, emoji)"
              >{{ emoji }}</button>
              <button
                class="emoji-button emoji-more"
                type="button"
                :aria-expanded="String(emojiExpanded)"
                :aria-label="emojiExpanded ? '이모티콘 접기' : '이모티콘 더보기'"
                @click="emojiExpanded = !emojiExpanded"
              >
                <svg v-if="!emojiExpanded" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>
                <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>
              </button>
            </div>
            <div class="composer-bar">
              <div class="composer-field">
                <textarea
                  :ref="(element) => setReplyInput(comment.id, element)"
                  v-model="comment.draft"
                  class="reply-input"
                  rows="1"
                  aria-label="내 답글"
                  placeholder="답글 입력"
                  @focus="autoGrow"
                  @input="saveSoon(); autoGrow($event)"
                ></textarea>
              </div>
              <button
                class="composer-send"
                type="button"
                aria-label="확인 후 Instagram에 등록"
                :disabled="busy || !(comment.draft || '').trim()"
                @click="sendReply(comment)"
              ><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3.4 20.4 21 12 3.4 3.6 3.4 10l12 2-12 2z"/></svg></button>
            </div>
          </div>
        </article>
      </div>
      </div>
      </Transition>
    </section>
    </Transition>

    <Transition name="view">
    <section v-show="currentTab === 'history'" id="history">
      <h2 tabindex="-1">소통 기록</h2>
      <p v-if="data.history.length === 0" class="empty">아직 기록이 없습니다.</p>
      <article v-for="(record, index) in data.history" :key="`${record.date}-${index}`" class="card history-card" :style="{ '--i': index }">
        <span class="tag">{{ record.type === 'reply' ? '답글 등록' : '답방 완료' }}</span>
        <p>{{ record.name ? `@${record.name} · ` : '' }}{{ displayTime(record.date) }}</p>
        <template v-if="record.type === 'reply'">
          <p>{{ record.replyText || '' }}</p>
          <p class="hint">
            {{ record.verified ? 'Instagram 재조회 확인' : '등록 응답 확인 · 재조회 필요' }}
          </p>
        </template>
      </article>
      <button class="secondary" type="button" @click="exportHistory">기록 백업</button>
    </section>
    </Transition>

    <Transition name="view">
    <section v-show="currentTab === 'settings'" id="settings">
      <h2 tabindex="-1">설정</h2>
      <div class="card">
        <label>Instagram 계정 숫자 ID
          <input v-model="accountIdInput" name="instagramAccountId" inputmode="numeric" autocomplete="off">
        </label>
        <label>Meta 토큰
          <input v-model="tokenInput" name="metaToken" type="password" autocomplete="off">
        </label>
        <label>Gemini API 키
          <input v-model="keyInput" name="geminiApiKey" type="password" autocomplete="off">
        </label>
        <label>Gemini 모델
          <input v-model="modelInput" name="geminiModel">
        </label>
        <label>내 말투 예시
          <textarea v-model="styleInput" name="replyStyle" placeholder="예: 정말 감사해요 ㅎㅎ 좋은 하루 보내세요!"></textarea>
        </label>
        <label class="remember-option">
          <input v-model="rememberKeys" type="checkbox">
          이 기기에 토큰과 키 저장하기
        </label>
        <p class="hint">편리하지만 암호화된 비밀번호 보관함은 아닙니다. 기기 접근 또는 악성 코드로 유출될 수 있어요. 공용 기기에서는 사용하지 마세요.</p>
        <button type="button" @click="saveSettings">설정 적용</button>
        <button class="secondary" type="button" @click="forgetKeys">저장된 토큰과 키 삭제</button>
        <p class="hint">저장을 선택하지 않으면 키와 토큰은 화면을 닫거나 새로고침할 때 사라집니다. 계정 ID와 말투는 이 기기에 저장됩니다.</p>
        <p class="hint">무료 티어·결제 상태를 먼저 확인하세요. Google에 전송하는 댓글과 사진은 제품 개선에 사용될 수 있습니다.</p>
        <button id="settingsGuideLink" type="button" class="secondary" @click="openGuide">계정 연결 가이드</button>
      </div>
    </section>
    </Transition>

    <Transition name="view">
      <SetupGuide v-show="currentTab === 'guide'" @back="closeGuide" />
    </Transition>
  </main>

  <Transition name="menu" :duration="{ enter: 340, leave: 140 }">
  <nav v-show="menuOpen" id="mainNav" aria-label="주요 메뉴">
    <button
      v-for="(tab, index) in [
        { id: 'home', label: '홈' },
        { id: 'comments', label: '댓글' },
        { id: 'history', label: '기록' },
        { id: 'settings', label: '설정' },
      ]"
      :key="tab.id"
      type="button"
      :style="{ '--i': index }"
      :data-tab="tab.id"
      :aria-current="currentTab === tab.id ? 'page' : null"
      @click="openTab(tab.id)"
    >
      {{ tab.label }}
    </button>
  </nav>
  </Transition>
  <svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
            <linearGradient id="lgBack" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b39bff"/><stop offset="1" stop-color="#6c5cff"/></linearGradient>
            <linearGradient id="lgFront" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff7ad9"/><stop offset=".5" stop-color="#ff3d8b"/><stop offset="1" stop-color="#ff9a3d"/></linearGradient>
            <radialGradient id="lgShine" cx=".3" cy=".25" r=".6"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
          </defs></svg>

  <Transition name="splash">
    <div v-if="showSplash" class="splash" role="button" tabindex="0" aria-label="잇답 시작하기" @pointerdown="hideSplash" @keydown.enter.space.esc.prevent="hideSplash">
      <div class="splash-glow" aria-hidden="true"></div>
      <Illustration name="welcome" :width="168" class="splash-art">
        <img class="splash-logo" :src="`${BASE_URL}icons/icon.svg`" alt="" width="104" height="104">
      </Illustration>
      <p class="splash-name">잇답</p>
      <p class="splash-line"><span>댓글엔 답장으로,</span><span>마음엔 답방으로.</span></p>
      <p class="splash-skip">화면을 누르면 바로 시작해요</p>
    </div>
  </Transition>

  <Transition name="sheet">
    <div v-if="confirmState.open" class="sheet-backdrop" @click.self="answerConfirm(false)">
      <div
        class="confirm-sheet"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirmTitle"
        :aria-describedby="confirmState.message ? 'confirmMessage' : null"
      >
        <span class="sheet-grabber" aria-hidden="true"></span>
        <h2 id="confirmTitle">{{ confirmState.title }}</h2>
        <p v-if="confirmState.message" id="confirmMessage">{{ confirmState.message }}</p>
        <blockquote v-if="confirmState.quote">{{ confirmState.quote }}</blockquote>
        <div class="confirm-actions">
          <button
            type="button"
            class="confirm-ok"
            :class="{ danger: confirmState.danger }"
            @click="answerConfirm(true)"
          >{{ confirmState.confirmLabel }}</button>
          <button type="button" class="confirm-cancel" @click="answerConfirm(false)">취소</button>
        </div>
      </div>
    </div>
  </Transition>

  <nav v-show="currentTab !== 'guide'" class="bottom-nav" aria-label="하단 메뉴">
    <div class="bottom-nav-track" :style="{ '--nav-index': indicatorIndex }">
    <span class="nav-indicator" :class="{ 'is-hidden': !BOTTOM_TABS.includes(currentTab) }" aria-hidden="true"></span>
    <button v-for="tab in [
      { id: 'home', label: '홈' },
      { id: 'comments', label: '댓글' },
      { id: 'history', label: '기록' },
    ]" :key="tab.id" type="button" :data-tab="tab.id"
      :aria-current="currentTab === tab.id ? 'page' : null" @click="openTab(tab.id)">
      <svg v-if="tab.id === 'home'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 10 9-7 9 7v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 21v-7h6v7"/></svg>
      <svg v-else-if="tab.id === 'comments'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11.5a8 8 0 0 1-8 8 8.5 8.5 0 0 1-3-.5L4 20l1.2-4A8 8 0 1 1 20 11.5Z"/></svg>
      <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
      {{ tab.label }}
      <span v-if="tab.id === 'comments' && pendingCount" class="nav-badge">
        <span aria-hidden="true">{{ pendingCount > 99 ? '99+' : pendingCount }}</span>
        <span class="sr-only">, 답글 대기 {{ pendingCount }}개</span>
      </span>
    </button>
    </div>
  </nav>
</template>
