import test from 'node:test';
import assert from 'node:assert/strict';
import { createGeminiClient, createMetaClient, request } from '../src/lib/social-api.js';

test('Meta pagination returns all pages and passes authentication', async (t) => {
  const calls = [];
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({ url: new URL(url), options });
    const data = calls.length === 1
      ? { data: [{ id: '1' }], paging: { next: 'next', cursors: { after: 'cursor' } } }
      : { data: [{ id: '2' }] };
    return new Response(JSON.stringify(data), { status: 200 });
  });
  const client = createMetaClient(() => ({ token: 'test-token', accountId: '123' }));

  assert.deepEqual(await client.allPages('123/comments', { limit: '100' }), [
    { id: '1' },
    { id: '2' },
  ]);
  assert.equal(calls[0].options.headers.Authorization, 'Bearer test-token');
  assert.equal(calls[1].url.searchParams.get('after'), 'cursor');
});

test('Meta pagination reports repeated cursors', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify({
    data: [],
    paging: { next: 'next', cursors: { after: 'same' } },
  }), { status: 200 }));
  const client = createMetaClient(() => ({ token: 'test-token', accountId: '123' }));
  await assert.rejects(client.allPages('123/comments'), /페이지를 모두 읽지 못했습니다/);
});

test('Gemini sends parts and excludes thought content', async (t) => {
  let requestOptions;
  t.mock.method(globalThis, 'fetch', async (_url, options) => {
    requestOptions = options;
    return new Response(JSON.stringify({
      candidates: [{ content: { parts: [{ text: 'thought', thought: true }, { text: '안녕하세요' }] } }],
    }), { status: 200 });
  });
  const generate = createGeminiClient(() => ({ key: 'test-key', model: 'test-model' }));
  assert.equal(await generate([{ text: 'example' }]), '안녕하세요');
  assert.equal(requestOptions.headers['x-goog-api-key'], 'test-key');
  assert.deepEqual(JSON.parse(requestOptions.body).contents[0].parts, [{ text: 'example' }]);
});

test('HTTP errors include status and API code', async (t) => {
  t.mock.method(globalThis, 'fetch', async () => new Response(
    JSON.stringify({ error: { code: 190, error_subcode: 463 } }),
    { status: 400 },
  ));
  await assert.rejects(request('https://example.test/'), /HTTP 400, 코드 190\/463/);
});

test('Meta rejects an invalid account before sending a request', async (t) => {
  const fetchMock = t.mock.method(globalThis, 'fetch');
  const client = createMetaClient(() => ({ token: 'test-token', accountId: 'bad' }));
  await assert.rejects(client.meta('bad'), /계정 ID와 Meta 토큰/);
  assert.equal(fetchMock.mock.callCount(), 0);
});
