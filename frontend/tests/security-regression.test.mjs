import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import ts from 'typescript';

async function loadModule(relativePath) {
  const source = await readFile(new URL(relativePath, import.meta.url), 'utf8');
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  });
  return import('data:text/javascript;base64,' + Buffer.from(outputText).toString('base64'));
}

test('saving an LLM key surfaces the backend 503 setup message', async (t) => {
  const { api } = await loadModule('../src/services/api.ts');
  const detail = 'Set RENDERLAB_LLM_ENCRYPTION_KEY before saving or loading an LLM API key.';
  t.mock.method(globalThis, 'fetch', async () =>
    new Response(JSON.stringify({ detail }), { status: 503 }));
  await assert.rejects(api.updateLLMConfig({}), { message: detail });
});

test('invalid upstream error bodies fall back to a generic settings message', async (t) => {
  const { api } = await loadModule('../src/services/api.ts');
  t.mock.method(globalThis, 'fetch', async () => new Response('Bad gateway', { status: 502 }));
  await assert.rejects(api.updateLLMConfig({}), { message: 'Failed to update LLM config' });
});

test('successful LLM settings responses remain unchanged', async (t) => {
  const { api } = await loadModule('../src/services/api.ts');
  const config = { provider: 'ollama' };
  t.mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify(config)));
  assert.deepEqual(await api.updateLLMConfig({}), config);
});

test('preview CSS and JS cannot terminate their enclosing script element', async () => {
  const { insertPreviewScript, insertPreviewStyles, previewPolicy } =
    await loadModule('../src/services/previewDocument.ts');
  const breakout = '</style></script><script>window.breakout=true</script>';
  for (const doc of [insertPreviewStyles(breakout), insertPreviewScript(breakout)]) {
    assert.equal((doc.match(/<\/script>/g) || []).length, 1);
    assert.ok(!doc.includes(breakout));
  }
  assert.match(previewPolicy(true), /connect-src 'none'/);
  assert.match(previewPolicy(true), /'unsafe-eval'/);
  assert.doesNotMatch(previewPolicy(), /'unsafe-eval'/);
});
