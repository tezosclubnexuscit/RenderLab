export function createPreviewNonce(): string {
  return Array.from(crypto.getRandomValues(new Uint32Array(4)), (part) =>
    part.toString(16).padStart(8, '0'),
  ).join('');
}

export function livePreviewBridge(parentOrigin: string, documentNonce: string): string {
  return `
    (() => {
      const parentWindow = window.parent;
      const parentOrigin = ${JSON.stringify(parentOrigin).replace(/</g, '\\u003c')};
      const documentNonce = ${JSON.stringify(documentNonce)};
      const send = parentWindow.postMessage.bind(parentWindow);
      const evaluate = Function;

      const relay = (level, args) => {
        const text = args.map((value) => {
          if (typeof value !== 'object') return String(value);
          try { return JSON.stringify(value); } catch { return String(value); }
        }).join(' ');
        send({ type: 'CONSOLE_LOG', documentNonce, level, text }, parentOrigin);
      };

      for (const level of ['log', 'warn', 'error']) {
        const original = console[level].bind(console);
        console[level] = (...args) => {
          try { relay(level, args); } catch {}
          original(...args);
        };
      }
      window.addEventListener('error', (event) => {
        relay('error', [event.message + ' at line ' + event.lineno]);
      });

      window.addEventListener('message', async (event) => {
        if (event.source !== parentWindow || event.origin !== parentOrigin) return;
        const request = event.data;
        if (request?.type !== 'RUN_TESTS' || request.documentNonce !== documentNonce) return;

        const results = [];
        for (const test of request.tests) {
          try {
            if (test.assertion_code) {
              const assertion = evaluate('document', 'window', 'return (' + test.assertion_code + ');');
              const passed = Boolean(await assertion(document, window));
              results.push({ passed, message: passed ? 'Test assertion verified' : 'Assertion returned false' });
              continue;
            }
            const passed = Boolean(test.selector && document.querySelector(test.selector));
            results.push({ passed, message: passed ? 'Test assertion verified' : 'Element not found in DOM' });
          } catch (error) {
            results.push({ passed: false, message: 'Execution error: ' + String(error?.message ?? error) });
          }
        }
        send({ type: 'TEST_RESULTS', documentNonce, nonce: request.nonce, results }, parentOrigin);
      });

      document.addEventListener('DOMContentLoaded', () => {
        send({ type: 'PREVIEW_READY', documentNonce }, parentOrigin);
      }, { once: true });
    })();
`;
}
