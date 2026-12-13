/* 全站脚本：流程播放器、命令复制、可排序表格、风险清单、滚动联动视频。
   页面内容默认全部可见；脚本失效时只是失去交互，不会白屏。 */
(function () {
  'use strict';
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ── 命令复制 ── */
  document.querySelectorAll('.cmd').forEach(function (pre) {
    var btn = pre.querySelector('.cmd__copy');
    if (!btn) return;
    btn.addEventListener('click', function () {
      var text = pre.textContent.replace(/^复制$/, '').trim();
      function done(ok) {
        btn.textContent = ok ? '已复制' : '复制失败';
        btn.dataset.done = ok ? '1' : '0';
        window.setTimeout(function () { btn.textContent = '复制'; delete btn.dataset.done; }, 1400);
      }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
      } else {
        done(false);
      }
    });
  });

  /* ── 可排序表格：th[data-key] ── */
  document.querySelectorAll('table[data-sort]').forEach(function (tbl) {
    var body = tbl.tBodies[0];
    tbl.querySelectorAll('th[data-key]').forEach(function (th) {
      var btn = th.querySelector('button');
      if (!btn) return;
      btn.addEventListener('click', function () {
        var key = th.dataset.key;
        var asc = th.getAttribute('aria-sort') !== 'ascending';
        tbl.querySelectorAll('th[data-key]').forEach(function (o) { o.removeAttribute('aria-sort'); });
        th.setAttribute('aria-sort', asc ? 'ascending' : 'descending');
        var rows = Array.prototype.slice.call(body.rows);
        rows.sort(function (a, b) {
          var x = a.dataset[key], y = b.dataset[key];
          var nx = parseFloat(x), ny = parseFloat(y);
          var cmp = (!isNaN(nx) && !isNaN(ny)) ? nx - ny : String(x).localeCompare(String(y), 'zh');
          return asc ? cmp : -cmp;
        });
        rows.forEach(function (r) { body.appendChild(r); });
      });
    });
  });

  /* ── 流程播放器 ── */
  var NODES = [
    { id: 'card', t: '评估卡', s: '脱敏前的病例' },
    { id: 'deid', t: '脱敏闸口', s: '确定性代码' },
    { id: 'gen', t: '处方生成', s: '本地或远程模型' },
    { id: 'norm', t: '时长归一化', s: '确定性代码' },
    { id: 'check', t: '规则核对', s: 'S1·S2·S6 硬约束' },
    { id: 'review', t: '核对员', s: '第二个本地模型' },
    { id: 'human', t: '治疗师审查', s: '人工，可中断' },
    { id: 'report', t: '训练报告', s: '落盘并留审计' }
  ];
  var MAIN = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7]];

  function initPlayer(root) {
    var data = window.__FLOW__;
    if (!data) return;
    var segButtons = root.querySelectorAll('[data-path]');
    var stepEl = root.querySelector('[data-step]');
    var capEl = root.querySelector('[data-cap]');
    var logEl = root.querySelector('.player__log');
    var box = root.querySelector('.flowbox');
    var svg = root.querySelector('svg.flow-wires');
    var state = { path: 'normal', i: -1, timer: null, states: {}, wires: {} };
    var PATH_NOTE = {
      normal: '设计路径示意，不是实测日志：实测里没有一次生成能直接通过规则核对。',
      timeout: '实测日志（T3，thread T3-timeout）：远程连续超时，每次都回退本地模型。',
      return: '实测日志（T4，thread T4-return）：治疗师退回后，只重新生成了处方。'
    };

    box.querySelectorAll('.fnode').forEach(function (n, i) {
      n.insertAdjacentHTML('afterbegin', '<span class="fnode__k">' + (i + 1) + '</span>');
    });

    function path() { return data[state.path] || data.normal; }

    function draw() {
      var base = box.getBoundingClientRect();
      var R = box.clientWidth >= 760 ? { w: base.width, h: base.height, mode: 'row' } : { w: base.width, h: base.height, mode: 'col' };
      svg.setAttribute('viewBox', '0 0 ' + base.width + ' ' + base.height);
      svg.setAttribute('width', base.width);
      svg.setAttribute('height', base.height);
      var out = '';
      function rect(i) {
        var r = box.querySelectorAll('.fnode')[i].getBoundingClientRect();
        return { l: r.left - base.left, r: r.right - base.left, t: r.top - base.top, b: r.bottom - base.top,
                 cx: (r.left + r.right) / 2 - base.left, cy: (r.top + r.bottom) / 2 - base.top };
      }
      function arc(a, b, lift, cls, key) {
        var on = state.wires[key] ? '1' : '0';
        if (R.mode === 'row') {
          var x1 = a.cx, y1 = a.t - 2, x2 = b.cx, y2 = b.t - 2;
          var peak = Math.min(a.t, b.t) - lift;
          out += '<path class="wire wire--' + cls + '" data-on="' + on + '" d="M' + x1 + ' ' + y1 + 'C' + x1 + ' ' + peak + ' ' + x2 + ' ' + peak + ' ' + x2 + ' ' + (y2 - 1) + '" marker-end="url(#flow-arrow)"/>';
        } else {
          var yy1 = a.cy, xx1 = a.r + 2, yy2 = b.cy, xx2 = b.r + 2;
          var out2 = Math.max(a.r, b.r) - base.left + lift;
          out += '<path class="wire wire--' + cls + '" data-on="' + on + '" d="M' + xx1 + ' ' + yy1 + 'C' + out2 + ' ' + yy1 + ' ' + out2 + ' ' + yy2 + ' ' + (xx2 + 1) + ' ' + yy2 + '" marker-end="url(#flow-arrow)"/>';
        }
      }
      MAIN.forEach(function (p, k) {
        var a = rect(p[0]), b = rect(p[1]), on = state.wires['m' + k] ? '1' : '0';
        var d = R.mode === 'row'
          ? 'M' + (a.r + 1) + ' ' + a.cy + 'L' + (b.l - 2) + ' ' + b.cy
          : 'M' + a.cx + ' ' + (a.b + 1) + 'L' + b.cx + ' ' + (b.t - 2);
        out += '<path class="wire" data-on="' + on + '" d="' + d + '" marker-end="url(#flow-arrow)"/>';
      });
      arc(rect(4), rect(2), 44, 'repair', 'repair');
      arc(rect(6), rect(2), 92, 'ret', 'ret');
      svg.innerHTML = '<defs><marker id="flow-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L8 4L0 8z" fill="context-stroke"/></marker></defs>' + out;
    }

    function render(step) {
      var p = path(), s = p.steps[step];
      stepEl.textContent = (step + 1) + ' / ' + p.steps.length;
      capEl.textContent = s.cap || '';
      Object.keys(s.on || {}).forEach(function (k) {
        state.states[k] = s.on[k];
        var n = box.querySelector('[data-node="' + k + '"]');
        if (n) n.dataset.state = s.on[k];
      });
      Object.keys(s.wire || {}).forEach(function (k) { state.wires[k] = s.wire[k]; });
      draw();
      logEl.innerHTML = p.steps.slice(0, step + 1).map(function (x, i) {
        return '<li data-on="' + (i < step || reduceMotion ? '1' : '0') + '" data-kind="' + (x.kind || '') + '">' + esc(x.log) + '</li>';
      }).join('');
      var last = logEl.lastElementChild;
      if (last && !reduceMotion) window.requestAnimationFrame(function () { last.dataset.on = '1'; });
      logEl.scrollTop = logEl.scrollHeight;
      root.querySelector('[data-act="prev"]').disabled = step <= 0;
      root.querySelector('[data-act="next"]').disabled = step >= p.steps.length - 1;
    }

    function esc(t) { return String(t).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); }

    function stop() { if (state.timer) { window.clearInterval(state.timer); state.timer = null; root.querySelector('[data-act="play"]').textContent = '播放'; } }

    function go(step) { stop(); state.i = Math.max(0, Math.min(step, path().steps.length - 1)); render(state.i); }

    segButtons.forEach(function (b) {
      b.addEventListener('click', function () {
        segButtons.forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
        state.path = b.dataset.path; state.states = {}; state.wires = {};
        box.querySelectorAll('.fnode').forEach(function (n) { delete n.dataset.state; });
        go(0);
        root.querySelector('[data-note]').textContent = PATH_NOTE[state.path] || '';
      });
    });
    root.querySelector('[data-act="prev"]').addEventListener('click', function () { go(state.i - 1); });
    root.querySelector('[data-act="next"]').addEventListener('click', function () { go(state.i + 1); });
    root.querySelector('[data-act="play"]').addEventListener('click', function () {
      if (state.timer) return stop();
      var btn = this; btn.textContent = '暂停';
      if (state.i >= path().steps.length - 1) go(0);
      state.timer = window.setInterval(function () {
        if (state.i >= path().steps.length - 1) return stop();
        go(state.i + 1);
      }, reduceMotion ? 900 : 1500);
    });
    var relayout = function () { draw(); };
    window.addEventListener('resize', relayout);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(relayout);
    go(0);
  }

  /* ── 滚动联动视频：只在指针精确的宽屏设备上启用 ── */
  function initScrub(root) {
    var video = root.querySelector('video');
    var caps = root.querySelectorAll('.scrub__cap p');   // 视频自带字幕，这个叠加层通常为空
    if (!video) return;
    var fine = window.matchMedia('(pointer: fine) and (min-width: 900px)').matches;
    video.removeAttribute('autoplay');
    if (!fine || reduceMotion) {
      root.classList.add('scrub--plain');
      video.setAttribute('controls', '');
      video.setAttribute('playsinline', '');
      video.loop = true;
      return;
    }
    video.setAttribute('muted', ''); video.setAttribute('playsinline', ''); video.muted = true;
    video.setAttribute('preload', 'auto');
    // 视频可能在本脚本执行之前就已经拿到元数据，这时 loadedmetadata 不会再触发一次。
    // 只靠事件会让 ready 永远停在 false，滚动联动就静默失效。
    var ready = video.readyState >= 1;
    video.addEventListener('loadedmetadata', function () { ready = true; tick(); });
    video.addEventListener('canplay', function () { ready = true; tick(); });
    if (!ready) video.load();
    function tick() {
      if (!ready) return;
      var r = root.getBoundingClientRect();
      var total = r.height - window.innerHeight;
      var p = Math.max(0, Math.min(1, -r.top / total));
      if (!isFinite(video.duration) || video.duration <= 0) return;
      var t = p * video.duration * 0.999;
      if (Math.abs(video.currentTime - t) > 0.04) video.currentTime = t;
      if (!caps.length) return;
      var vt = p * (video.duration || 0);
      var starts = Array.prototype.map.call(caps, function (c) { return parseFloat(c.dataset.t || "0"); });
      var idx = 0;
      starts.forEach(function (s, i) { if (vt >= s) idx = i; });
      caps.forEach(function (c, i) { c.dataset.on = i === idx ? '1' : '0'; });
    }
    window.addEventListener('scroll', tick, { passive: true });
    window.addEventListener('resize', tick);
  }

  /* ── 风险清单：勾选状态存在本机 ── */
  function initRisks(root) {
    var key = 'rehab-risks-hit';
    var saved = {};
    try { saved = JSON.parse(window.localStorage.getItem(key) || '{}'); } catch (e) { saved = {}; }
    var counter = root.querySelector('[data-risk-count]');
    function sync() {
      var n = 0;
      root.querySelectorAll('.risk').forEach(function (li) {
        var cb = li.querySelector('input');
        if (cb.checked) n += 1;
        li.classList.toggle('risk--hit', cb.checked);
        saved[cb.value] = cb.checked;
      });
      try { window.localStorage.setItem(key, JSON.stringify(saved)); } catch (e) { /* 隐私模式下忽略 */ }
      if (counter) counter.textContent = n ? '已标中 ' + n + ' 条' : '';
    }
    root.querySelectorAll('.risk input').forEach(function (cb) {
      cb.checked = !!saved[cb.value];
      cb.addEventListener('change', sync);
    });
    var clear = root.querySelector('[data-risk-clear]');
    if (clear) clear.addEventListener('click', function () {
      root.querySelectorAll('.risk input').forEach(function (cb) { cb.checked = false; });
      sync();
    });
    sync();
  }

  /* ── 列表筛选：输入即筛，按名称、承接的步骤、机制 ── */
  document.querySelectorAll('[data-filter]').forEach(function (inp) {
    inp.addEventListener('input', function () {
      var q = inp.value.trim().toLowerCase();
      var items = document.querySelectorAll(inp.dataset.target);
      var n = 0;
      items.forEach(function (el) {
        var hit = !q || el.textContent.toLowerCase().indexOf(q) !== -1;
        el.hidden = !hit;
        if (hit) n += 1;
      });
      var out = document.querySelector(inp.dataset.count);
      if (out) out.textContent = q ? '匹配到 ' + n + ' 个' : '';
    });
  });

  document.querySelectorAll('[data-player]').forEach(initPlayer);
  var scrub = document.querySelector('[data-scrub]');
  if (scrub) initScrub(scrub);
  var risks = document.querySelector('[data-risks]');
  if (risks) initRisks(risks);
})();
