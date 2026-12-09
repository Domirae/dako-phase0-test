const META_API = 'https://graph.facebook.com/v27.0/';
const GEMINI_API = 'https://generativelanguage.googleapis.com/v1beta/';

export async function request(url, options = {}, service = '') {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 60_000);

  try {
    let response;
    try {
      response = await fetch(url, {
        ...options,
        signal: controller.signal,
        cache: 'no-store',
        referrerPolicy: 'no-referrer',
      });
    } catch (error) {
      if (error.name === 'AbortError') {
        throw new Error('시간이 초과됐습니다. 잠시 후 다시 시도해 주세요.');
      }
      if (error instanceof TypeError) {
        throw new Error('연결하지 못했습니다. 인터넷과 브라우저 설정을 확인해 주세요.');
      }
      throw error;
    }

    let result;
    try {
      result = await response.json();
    } catch (error) {
      if (error.name === 'AbortError') {
        throw new Error('시간이 초과됐습니다. 잠시 후 다시 시도해 주세요.');
      }
      throw new Error('응답을 읽지 못했습니다.');
    }

    if (!response.ok) {
      const code = Number.isInteger(result.error?.code)
        ? `, 코드 ${result.error.code}${Number.isInteger(result.error?.error_subcode) ? `/${result.error.error_subcode}` : ''}`
        : '';
      const label = service ? `${service} ` : '';
      if (response.status === 402) {
        throw new Error(`${label}결제가 필요합니다(HTTP 402). 결제 설정이나 남은 크레딧을 확인해 주세요.`);
      }
      if (response.status === 429) {
        throw new Error(`${label}사용 한도를 초과했습니다(HTTP 429). 잠시 후 다시 시도해 주세요.`);
      }
      throw new Error(`${label}요청 실패: HTTP ${response.status}${code}. 연결과 권한 또는 사용 한도를 확인해 주세요.`);
    }

    return result;
  } finally {
    clearTimeout(timeout);
  }
}

export function createMetaClient(getCredentials) {
  async function meta(path, params = {}, options = {}) {
    const { token, accountId } = getCredentials();
    if (!token || !/^\d+$/.test(accountId)) {
      throw new Error('설정에서 계정 ID와 Meta 토큰을 입력하세요.');
    }
    return request(`${META_API}${path}?${new URLSearchParams(params)}`, {
      ...options,
      headers: {
        ...options.headers,
        Authorization: `Bearer ${token}`,
      },
    }, 'Instagram');
  }

  async function allPages(path, params = {}, maxPages = 100) {
    const rows = [];
    const seen = new Set();
    let after = '';

    for (let page = 0; page < maxPages; page += 1) {
      const result = await meta(path, { ...params, ...(after ? { after } : {}) });
      rows.push(...(result.data || []));
      if (!result.paging?.next) return rows;
      after = result.paging.cursors?.after || '';
      if (!after || seen.has(after)) {
        throw new Error('페이지를 모두 읽지 못했습니다.');
      }
      seen.add(after);
    }

    throw new Error('페이지 제한에 도달했습니다.');
  }

  return { meta, allPages };
}

export function createGeminiClient(getCredentials) {
  return async function generate(parts) {
    const { key, model } = getCredentials();
    if (!key) throw new Error('설정에서 Gemini API 키를 입력하세요.');
    if (!/^[\w.-]+$/.test(model)) throw new Error('모델 이름을 확인하세요.');

    const result = await request(`${GEMINI_API}models/${model}:generateContent`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-goog-api-key': key,
      },
      body: JSON.stringify({ contents: [{ parts }] }),
    }, 'Gemini');
    const answer = result.candidates?.[0]?.content?.parts
      ?.filter((part) => !part.thought)
      .map((part) => part.text || '')
      .join('');
    if (!answer) throw new Error('답변이 없습니다. 모델과 안전 설정을 확인하세요.');
    return answer;
  };
}
