'use strict';
// Run with a stock Electron executable and the staged main.cjs. See WINDOWS-PORTING.md.
const {app} = require('electron');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {FREECODE_TEST_APP, FREECODE_TEST_OUTPUT, FREECODE_GUIDE_PHASE, OFFLINE_PRACTICE_WORK_DIR} = process.env;
const id = -3001, lesson = {id, language: 'python'};
const solution = '\n    if size < 1:\n        raise ValueError("size must be positive")\n    return [seq[i:i+size] for i in range(0, len(seq), size)]  # בדיקה';
const watchdog = setTimeout(() => app.exit(2), 200000);
(async () => {
  assert.ok(FREECODE_TEST_APP && OFFLINE_PRACTICE_WORK_DIR, 'Use a disposable work directory and an explicit app path');
  assert.ok(['fresh', 'resume', 'reopen'].includes(FREECODE_GUIDE_PHASE));
  const {window, call} = await require(path.resolve(FREECODE_TEST_APP)).ready;
  const js = code => window.webContents.executeJavaScript(code, true);
  async function wait(predicate) {
    const until = Date.now() + 125000;
    while (Date.now() < until) {
      if (await predicate()) return;
      await new Promise(r => setTimeout(r, 75));
    }
    throw Error('Timed out: ' + predicate);
  }
  const card = "document.getElementById('first-exercise-start')";
  const click = selector => js(`${selector}.click()`);
  await wait(() => js("document.body.dataset.ready==='true'"));
  await wait(() => js("document.querySelector('#editor .cm-content')!==null"));
  if (FREECODE_GUIDE_PHASE === 'fresh') {
    assert.equal(await js(`${card}?.textContent`), 'Start challenge');
    if (FREECODE_TEST_OUTPUT) fs.writeFileSync(path.join(FREECODE_TEST_OUTPUT, 'first-challenge.png'), (await window.webContents.capturePage()).toPNG());
    await click(card);
    await wait(() => js(`document.querySelector('[data-question="${id}"][aria-current="true"]') !== null`));
    assert.match(await js("document.getElementById('run').textContent"), /Run required checks/);
    const opened = await call('open', lesson);
    const entry = opened.problem.course.entrypoint;
    const code = opened.workspace.files[entry].replace('\n    raise NotImplementedError', solution);
    assert.notEqual(code, opened.workspace.files[entry]);
    const runButton = "document.getElementById('run')";
    await click(runButton);
    await wait(async () => (await call('bootstrap')).activity.length === 1);
    const starter = (await call('bootstrap')).activity.at(-1);
    assert.deepEqual([starter.passed, starter.total], [0, 7]);
    await wait(() => js(`${card}?.textContent==='Continue challenge'`));
    // Use CodeMirror's editor to exercise UI autosave, rather than injecting backend progress.
    await js("document.querySelector('#editor .cm-content').focus()");
    window.webContents.sendInputEvent({type:'keyDown',keyCode:'A',modifiers:['control']});
    window.webContents.sendInputEvent({type:'keyUp',keyCode:'A',modifiers:['control']});
    await window.webContents.insertText(code);
    await wait(async () => (await call('open', lesson)).workspace.files[entry] === code);
  } else if (FREECODE_GUIDE_PHASE === 'resume') {
    assert.equal(await js(`${card}?.textContent`), 'Continue challenge');
    await click(card);
    await wait(() => js(`document.querySelector('#editor .cm-content')?.textContent.includes('בדיקה')`));
    await click("document.getElementById('run')");
    await wait(async () => (await call('bootstrap')).progress[String(id)]?.status === 'Solved');
    const result = (await call('bootstrap')).activity.at(-1);
    assert.deepEqual([result.passed, result.total], [7, 7]);
    await wait(() => js(`${card}===null`));
  } else {
    const opened = await call('open', lesson);
    assert.equal((await call('bootstrap')).progress[String(id)]?.status, 'Solved');
    assert.ok(opened.workspace.files[opened.problem.course.entrypoint].includes(solution));
    assert.ok(await js(`${card}===null`));
  }
  console.log(`PASS ${process.platform}/${process.arch} ${FREECODE_GUIDE_PHASE}`);
  window.close();
})().catch(error => { clearTimeout(watchdog); console.error(error); app.exit(1); });
