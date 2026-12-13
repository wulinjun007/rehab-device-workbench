/* 页面内索引：⌘K / Ctrl+K 打开，输入即筛，回车跳转。
   索引很小（一份 JSON），不联网，键位与 macOS 惯例一致。 */
(function () {
  'use strict';
  var DATA = window.__INDEX__;
  if (!DATA || !DATA.length) return;

  var open = false, cursor = 0, shown = [];

  var box = document.createElement('div');
  box.className = 'palette';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-modal', 'true');
  box.setAttribute('aria-label', '页面内索引');
  box.hidden = true;
  box.innerHTML = '<div class="palette__panel">' +
    '<input class="palette__input" type="search" placeholder="搜项目、结论、命令…（Esc 关闭）" aria-label="搜索" autocomplete="off" spellcheck="false">' +
    '<ol class="palette__list" role="listbox" aria-label="结果"></ol>' +
    '<p class="palette__hint"><kbd>↑</kbd><kbd>↓</kbd> 选择　<kbd>↵</kbd> 打开　<kbd>esc</kbd> 关闭　<span data-count></span></p>' +
    '</div>';
  document.body.appendChild(box);

  var input = box.querySelector('.palette__input');
  var list = box.querySelector('.palette__list');
  var count = box.querySelector('[data-count]');

  function esc(s) { return String(s).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); }

  function score(item, q) {
    var t = item.t.toLowerCase(), k = (item.k || '').toLowerCase(), s = (item.s || '').toLowerCase();
    if (t.indexOf(q) === 0) return 100;
    if (t.indexOf(q) > -1) return 80;
    if (k.indexOf(q) > -1) return 50;
    if (s.indexOf(q) > -1) return 20;
    return 0;
  }

  function render(q) {
    q = q.trim().toLowerCase();
    var hits = q
      ? DATA.map(function (it) { return { it: it, sc: score(it, q) }; }).filter(function (x) { return x.sc > 0; })
            .sort(function (a, b) { return b.sc - a.sc; }).slice(0, 30).map(function (x) { return x.it; })
      : DATA.slice(0, 12);
    shown = hits;
    cursor = 0;
    list.innerHTML = hits.map(function (it, i) {
      return '<li role="option" aria-selected="' + (i === 0) + '" data-i="' + i + '">' +
        '<a href="' + it.u + '"><span class="palette__t">' + esc(it.t) + '</span>' +
        '<span class="palette__k">' + esc(it.k) + '</span>' +
        '<span class="palette__s">' + esc(it.s || '') + '</span></a></li>';
    }).join('') || '<li class="palette__empty">没有匹配。换个词，或者只输入两个字。</li>';
    count.textContent = q ? hits.length + ' 条' : '共 ' + DATA.length + ' 条';
  }

  function move(d) {
    if (!shown.length) return;
    cursor = (cursor + d + shown.length) % shown.length;
    Array.prototype.forEach.call(list.children, function (li, i) {
      if (li.dataset.i === undefined) return;
      li.setAttribute('aria-selected', i === cursor ? 'true' : 'false');
      if (i === cursor) li.scrollIntoView({ block: 'nearest' });
    });
  }

  function go(i) {
    var it = shown[i];
    if (!it) return;
    close();
    if (it.u.indexOf('#') === 0) {
      location.hash = it.u.slice(1);
    } else {
      location.href = it.u;
    }
  }

  function show() {
    open = true;
    box.hidden = false;
    document.documentElement.style.overflow = 'hidden';
    input.value = '';
    render('');
    input.focus();
  }

  function close() {
    open = false;
    box.hidden = true;
    document.documentElement.style.overflow = '';
  }

  input.addEventListener('input', function () { render(input.value); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
    else if (e.key === 'Enter') { e.preventDefault(); go(cursor); }
    else if (e.key === 'Escape') { e.preventDefault(); close(); }
  });
  box.addEventListener('click', function (e) {
    if (e.target === box) close();
    var a = e.target.closest && e.target.closest('li[data-i] a');
    if (a) close();
  });
  document.addEventListener('keydown', function (e) {
    var tag = (e.target.tagName || '').toLowerCase();
    var typing = tag === 'input' || tag === 'textarea' || e.target.isContentEditable;
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); open ? close() : show(); return; }
    if (!open && e.key === '/' && !typing) { e.preventDefault(); show(); return; }
    if (open && e.key === 'Escape') { e.preventDefault(); close(); }
  });
  document.querySelectorAll('[data-open-index]').forEach(function (b) {
    b.addEventListener('click', function (e) { e.preventDefault(); show(); });
  });
})();
