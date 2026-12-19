function inlineText(value: string): string {
  // Keep every "<" outside the HTML raw-text parser, including comment openers.
  return JSON.stringify(value).replace(/</g, '\\u003c');
}

export function previewPolicy(runAssertions = false): string {
  const scriptPolicy = runAssertions ? "'unsafe-inline' 'unsafe-eval'" : "'unsafe-inline'";
  return `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src ${scriptPolicy}; style-src 'unsafe-inline'; img-src https: data: blob:; media-src https: data: blob:; connect-src 'none'; form-action 'none'; base-uri 'none'">`;
}

export function insertPreviewStyles(css: string): string {
  return `<script>
    (() => {
      const style = document.createElement('style');
      style.textContent = ${inlineText(css)};
      document.head.append(style);
    })();
  </script>`;
}

export function insertPreviewScript(javascript: string): string {
  return `<script>
    (() => {
      const script = document.createElement('script');
      script.textContent = ${inlineText(javascript)};
      document.body.append(script);
    })();
  </script>`;
}
