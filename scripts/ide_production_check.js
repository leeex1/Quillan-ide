// Production check for the running packaged IDE over CDP.
// Verifies: page loads, editor accepts real typed input, browser autofill is disabled,
// visible text is rendered, and the live provider generates an answer through the UI.
const target = 'http://127.0.0.1:9222/json';

async function main() {
  const tabs = await (await fetch(target)).json();
  const page = tabs.find(t => t.type === 'page' && t.url.includes('/ide'));
  if (!page) throw new Error('IDE page not found in Electron CDP');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let seq = 0;
  const pending = new Map();
  const errors = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.method === 'Runtime.exceptionThrown') {
      const d = m.params.exceptionDetails;
      errors.push((d.exception && d.exception.description) || d.text || 'runtime exception');
    }
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
      errors.push((m.params.args || []).map(a => a.value || a.description || '').join(' '));
    }
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  };
  const call = (method, params = {}) => new Promise(r => {
    const id = ++seq; pending.set(id, r);
    ws.send(JSON.stringify({ id, method, params }));
  });
  const ev = async x => {
    const r = await call('Runtime.evaluate', { expression: x, returnByValue: true, awaitPromise: true });
    if (r.result && r.result.exceptionDetails) {
      const d = r.result.exceptionDetails;
      throw new Error((d.exception && d.exception.description) || d.text || 'evaluation failed');
    }
    return r.result && r.result.result && r.result.result.value;
  };
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  await call('Runtime.enable');
  await call('Page.enable');

  const title = await ev('document.title');
  const ready = await ev('document.readyState');
  const provider = await ev("document.querySelector('#provider') && document.querySelector('#provider').value");

  const state = JSON.parse(await ev(`(async()=>{
    await openFile('README.md');
    const ta=document.querySelector('#content');
    ta.focus();
    ta.setSelectionRange(0,0);
    const cs=getComputedStyle(ta);
    const hs=getComputedStyle(document.querySelector('#highlight'));
    return JSON.stringify({
      value: ta.value.slice(0,80),
      autocomplete: ta.getAttribute('autocomplete'),
      color: cs.color,
      fill: cs.webkitTextFillColor,
      highlightDisplay: hs.display,
      caret: cs.caretColor,
      inputs: [...document.querySelectorAll('input,textarea')].every(e=>e.getAttribute('autocomplete')==='off')
    });
  })()`));

  const typed = 'Typed sentence production check 123.';
  await call('Input.insertText', { text: typed });
  await sleep(250);
  const typingOk = await ev(`document.querySelector('#content').value.includes(${JSON.stringify(typed)})`);

  await ev("document.querySelector('#prompt').value='Reply with exactly: QC_LIVE_OLLAMA_OK'; document.querySelector('#send').click(); 'sent'");
  let generationOk = false;
  let answer = '';
  for (let i = 0; i < 60; i++) {
    await sleep(500);
    answer = String(await ev("document.querySelector('#chat').textContent") || '');
    if (answer.includes('QC_LIVE_OLLAMA_OK')) { generationOk = true; break; }
    const status = String(await ev("document.querySelector('#f-status').textContent") || '');
    if (status === 'error') break;
  }

  const shot = await call('Page.captureScreenshot', { format: 'png' });
  if (shot.result && shot.result.data) {
    require('fs').writeFileSync(require('path').join(__dirname, 'ide_production.png'), Buffer.from(shot.result.data, 'base64'));
  }

  const ok = title === 'quillancode IDE' && ready === 'complete' && state.inputs === true &&
    state.autocomplete === 'off' && state.highlightDisplay === 'none' && typingOk && generationOk && errors.length === 0;
  console.log(JSON.stringify({
    title, ready, provider, state, typed: typingOk, generation: generationOk,
    answer: answer.slice(-500), console_errors: errors, ok
  }, null, 2));
  ws.close();
  if (!ok) process.exit(1);
}
main().catch(e => { console.error('IDE_PRODUCTION_CHECK_FAIL', e.message); process.exit(1); });
