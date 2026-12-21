/* 여섯 표 — AI 6곳의 추천을 세다
   이 사이트는 정적 사전 렌더링(SSG)입니다. 모든 표·순위·링크는 HTML에 이미 들어 있고,
   이 스크립트는 (1) 검색, (2) 개표함(localStorage), (3) 분야 필터, (4) 스냅샷 상태 확인만 덧붙입니다.
   데이터를 불러오지 못하거나 느릴 때도 화면의 정적 표는 그대로 남고, 상태를 화면에 알립니다. */
(function () {
  'use strict';

  var docEl = document.documentElement;
  var ROOT = docEl.getAttribute('data-root') || '';
  var body = document.body;
  var toastEl = document.getElementById('toast');
  var toastTimer = null;
  var BOX_KEY = 'sixvotes.box.v1';

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function enc(s) { return encodeURIComponent(s); }
  function toast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('on'); }, 2400);
  }

  // ---------- 옛 해시 주소 → 새 정적 주소로 ----------
  var REDIRECTED = false;
  (function redirectLegacyHash() {
    var h = location.hash || '';
    try {
      if (h.indexOf('#/c/') === 0) {
        var k = h.slice(4);
        try { k = decodeURIComponent(k); } catch (e) {}
        REDIRECTED = true;
        location.replace(ROOT + 'c/' + enc(k) + '/');
      } else if (h === '#/unanimous') {
        REDIRECTED = true;
        location.replace(ROOT + 'unanimous/');
      } else if (h === '#/changed') {
        REDIRECTED = true;
        location.replace(ROOT + 'changed/');
      }
    } catch (e) {}
  })();

  // ---------- 스냅샷 상태 확인 ----------
  function checkSnapshot() {
    var el = document.getElementById('js-status');
    if (!el) return;
    if (!window.fetch) {
      el.textContent = '이 브라우저에서는 데이터 상태를 확인할 수 없지만, 화면의 표는 2026-52 정적 스냅샷이라 그대로 읽을 수 있습니다.';
      return;
    }
    var finished = false;
    var original = el.textContent;
    el.textContent = '라이브 스냅샷 확인 중…';
    var slow = setTimeout(function () {
      if (!finished) el.textContent = '데이터 확인이 늦어지고 있어요 — 화면의 표는 2026-52 정적 스냅샷(2026.12.20 측정)이라 그대로 읽을 수 있습니다.';
    }, 3500);
    var ctrl = window.AbortController ? new AbortController() : null;
    var to = setTimeout(function () { if (ctrl) { try { ctrl.abort(); } catch (e) {} } }, 8000);
    fetch(ROOT + 'data/index.json', ctrl ? { signal: ctrl.signal } : {}).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (j) {
      finished = true; clearTimeout(slow); clearTimeout(to);
      el.className = 'js-status';
      el.textContent = '라이브 스냅샷 확인: ' + (j.edition || '') + ' 에디션 · ' + (j.week || '') + ' 측정 · 카테고리 ' +
        ((j.categories || []).length) + '개 · 브랜드 ' + ((j.brands || []).length) + '개 · 데이터 원천 GenRank.com API v2';
    }).catch(function (err) {
      finished = true; clearTimeout(slow); clearTimeout(to);
      el.className = 'js-status err';
      el.textContent = '라이브 스냅샷을 확인하지 못했습니다(' + (err && err.message ? err.message : '네트워크 오류') +
        '). 이 페이지의 표는 마지막으로 빌드된 2026-52 에디션(2026.12.20 측정) 기준이라 계속 읽을 수 있습니다.';
      if (!original) el.textContent += '';
    });
  }

  // ---------- 개표함 (localStorage) ----------
  function readBox() {
    try {
      var raw = window.localStorage.getItem(BOX_KEY);
      var arr = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(arr)) return [];
      return arr.filter(function (x) { return x && x.key; });
    } catch (e) { return null; }
  }
  function writeBox(arr) {
    try { window.localStorage.setItem(BOX_KEY, JSON.stringify(arr)); return true; } catch (e) { return false; }
  }
  function renderBox() {
    var list = document.getElementById('box-list');
    if (!list) return;
    var actions = document.getElementById('box-actions');
    var arr = readBox();
    if (arr === null) {
      list.innerHTML = '<li class="empty">이 브라우저에서는 개표함을 저장할 수 없습니다(시크릿 모드이거나 저장이 막힌 경우).</li>';
      if (actions) actions.hidden = true;
      return;
    }
    if (!arr.length) {
      list.innerHTML = '<li class="empty">아직 담은 카테고리가 없습니다. 카테고리 페이지에서 “개표함에 담기”를 눌러 보세요.</li>';
      if (actions) actions.hidden = true;
      return;
    }
    list.innerHTML = arr.map(function (it) {
      return '<li><a class="bx-name" href="' + ROOT + 'c/' + enc(it.key) + '/">' + esc(it.name || it.key) + '</a>' +
        '<span class="small">1위 ' + esc(it.top || '–') + ' · 합의 ' + esc(it.c != null ? it.c : '–') + '/' + esc(it.d != null ? it.d : '–') + '곳</span>' +
        '<span class="bx-verdict">' + esc(it.verdict || '') + '</span>' +
        '<button class="bx-remove" type="button" data-box-remove="' + esc(it.key) + '">빼기</button></li>';
    }).join('');
    if (actions) actions.hidden = false;
  }
  function syncBoxButtons() {
    var arr = readBox();
    $all('[data-box-add]').forEach(function (b) {
      var key = b.getAttribute('data-key');
      var inBox = !!(arr && arr.some(function (x) { return x.key === key; }));
      if (inBox) { b.classList.add('on'); b.textContent = '개표함에 담김 ✓'; }
    });
  }
  function initBox() {
    document.addEventListener('click', function (e) {
      var add = e.target.closest ? e.target.closest('[data-box-add]') : null;
      if (add) {
        var arr = readBox();
        if (arr === null) { toast('이 브라우저에서는 개표함을 저장할 수 없습니다'); return; }
        var key = add.getAttribute('data-key');
        var idx = -1;
        for (var i = 0; i < arr.length; i++) if (arr[i].key === key) { idx = i; break; }
        if (idx >= 0) {
          arr.splice(idx, 1);
          if (writeBox(arr)) { add.classList.remove('on'); add.textContent = '개표함에 담기'; toast('개표함에서 뺐어요'); }
          else toast('개표함을 저장하지 못했어요(저장 공간이 막혀 있음)');
        } else {
          arr.push({
            key: key, name: add.getAttribute('data-name') || key, top: add.getAttribute('data-top') || '',
            c: add.getAttribute('data-c'), d: add.getAttribute('data-d'),
            verdict: add.getAttribute('data-verdict') || '', added: Date.now()
          });
          if (writeBox(arr)) { add.classList.add('on'); add.textContent = '개표함에 담김 ✓'; toast('개표함에 담았어요 — 이 브라우저에만 저장됩니다'); }
          else toast('개표함을 저장하지 못했어요(저장 공간이 막혀 있음)');
        }
        renderBox();
        return;
      }
      var rm = e.target.closest ? e.target.closest('[data-box-remove]') : null;
      if (rm) {
        var k = rm.getAttribute('data-box-remove');
        var a2 = readBox();
        if (a2) {
          a2 = a2.filter(function (x) { return x.key !== k; });
          writeBox(a2);
          renderBox(); syncBoxButtons();
          toast('개표함에서 뺐어요');
        }
      }
    });
    var clear = document.getElementById('box-clear');
    if (clear) clear.addEventListener('click', function () {
      if (writeBox([])) { renderBox(); syncBoxButtons(); toast('개표함을 비웠어요'); }
      else toast('개표함을 저장하지 못했어요');
    });
    renderBox();
    syncBoxButtons();
  }

  // ---------- 분야 필터 (홈 카테고리 목록) ----------
  function initDirectory() {
    var box = document.getElementById('dir-groups');
    if (!box) return;
    var btns = $all('#dir-filters button');
    var rows = $all('.dir-row', box);
    var groups = $all('.dir-group', box);
    var empty = document.getElementById('dir-empty');
    if (!rows.length) return;
    function apply(f) {
      var shown = 0;
      rows.forEach(function (tr) {
        var g = tr.getAttribute('data-group');
        var uni = tr.getAttribute('data-uni') === '1';
        var ok = f === 'all' || (f === '__uni' ? uni : g === f);
        tr.hidden = !ok;
        if (ok) shown++;
      });
      groups.forEach(function (gEl) {
        var any = $all('.dir-row', gEl).some(function (tr) { return !tr.hidden; });
        gEl.hidden = !any;
      });
      if (empty) empty.hidden = shown !== 0;
      btns.forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-f') === f ? 'true' : 'false'); });
    }
    btns.forEach(function (b) {
      b.addEventListener('click', function () { apply(b.getAttribute('data-f')); });
    });
    apply('all');
  }

  // ---------- 검색 (data/search.json 지연 로드) ----------
  var SIDX = null, SFETCH = null;

  function loadSearchIndex() {
    if (SIDX) return Promise.resolve(SIDX);
    if (SFETCH) return SFETCH;
    SFETCH = new Promise(function (resolve, reject) {
      if (!window.fetch) { reject(new Error('fetch 없음')); return; }
      var done = false;
      var ctrl = window.AbortController ? new AbortController() : null;
      var timer = setTimeout(function () {
        if (ctrl) { try { ctrl.abort(); } catch (e) {} }
        if (!done) { done = true; SFETCH = null; reject(new Error('시간 초과')); }
      }, 8000);
      fetch(ROOT + 'data/search.json', ctrl ? { signal: ctrl.signal } : {}).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      }).then(function (j) {
        if (done) return;
        done = true; clearTimeout(timer); SIDX = j; resolve(j);
      }).catch(function (err) {
        if (done) return;
        done = true; clearTimeout(timer); SFETCH = null; reject(err);
      });
    });
    return SFETCH;
  }

  function initSearch() {
    var form = document.getElementById('search');
    var input = document.getElementById('q');
    var res = document.getElementById('res');
    if (!form || !input || !res) return;
    var lastQuery = '';
    var loadingShown = false;
    var slowTimer = null;

    function hide() { res.hidden = true; }
    function msg(t) { res.innerHTML = '<li class="msg">' + esc(t) + '</li>'; res.hidden = false; }

    function scoreItem(text, q) {
      var t = String(text || '').toLowerCase();
      if (t === q) return 3;
      if (t.indexOf(q) === 0) return 2;
      if (t.indexOf(q) >= 0) return 1;
      return 0;
    }

    function paint(idx, q) {
      var ql = q.trim().toLowerCase();
      if (!ql) { hide(); return; }
      var out = [];
      (idx.categories || []).forEach(function (c) {
        var s = Math.max(scoreItem(c.name, ql) * 3, scoreItem(c.group, ql) * 2, c.key.indexOf(ql) >= 0 ? 2 : 0);
        if (s > 0) out.push({ type: 'cat', score: s + 2, key: c.key, name: c.name, sub: c.group + ' · 1위 ' + c.top + ' ' + c.c + '/' + c.d, c: c });
        else if (scoreItem(c.top, ql) > 0) out.push({ type: 'cat', score: 3, key: c.key, name: c.name, sub: c.group + ' · 1위 ' + c.top + ' ' + c.c + '/' + c.d, c: c });
      });
      (idx.brands || []).forEach(function (b) {
        var s = scoreItem(b.name, ql);
        if (s > 0) {
          var cat = (b.cats && b.cats[0]) || {};
          var sub = b.cats && b.cats.length > 1 ? (cat.name + ' 외 ' + (b.cats.length - 1) + '개 카테고리') : ((cat.name || '') + (cat.rank ? ' ' + cat.rank + '위' : ''));
          out.push({ type: 'brand', score: s * 2 + 1, key: b.slug, name: b.name, sub: sub, b: b });
        }
      });
      out.sort(function (a, b) { return b.score - a.score || String(a.name).localeCompare(String(b.name), 'ko'); });
      out = out.slice(0, 12);
      if (!out.length) { msg('일치하는 카테고리·브랜드가 없습니다. 다른 낱말로 검색해 보세요.'); return; }
      res.innerHTML = out.map(function (r) {
        if (r.type === 'cat') {
          return '<li><a href="' + ROOT + 'c/' + enc(r.key) + '/"><span class="k">카테고리</span>' + esc(r.name) +
            '<span class="sub">' + esc(r.sub) + '</span></a></li>';
        }
        return '<li><a href="' + ROOT + 'e/' + enc(r.key) + '/"><span class="k">브랜드</span>' + esc(r.name) +
          '<span class="sub">' + esc(r.sub) + '</span></a></li>';
      }).join('');
      res.hidden = false;
    }

    function run(showLoading) {
      var q = input.value;
      lastQuery = q;
      if (!q.trim()) { hide(); return; }
      if (SIDX) { paint(SIDX, q); return; }
      if (showLoading) {
        msg('검색 색인을 불러오는 중…');
        clearTimeout(slowTimer);
        slowTimer = setTimeout(function () {
          if (!SIDX && input.value === q) msg('검색 색인이 늦게 오고 있어요 — 잠시만 더 기다려 주세요.');
        }, 3000);
      }
      loadSearchIndex().then(function (idx) {
        clearTimeout(slowTimer);
        if (input.value === lastQuery) paint(idx, input.value);
      }).catch(function (err) {
        clearTimeout(slowTimer);
        if (input.value === lastQuery) {
          msg('검색 색인을 불러오지 못했습니다(' + (err && err.message ? err.message : '네트워크 오류') +
            '). 아래 “카테고리 127” 목록에서 찾아보세요.');
        }
      });
    }

    input.addEventListener('focus', function () { if (input.value.trim()) run(true); else loadSearchIndex().catch(function () {}); });
    input.addEventListener('input', function () { run(true); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        e.preventDefault();
        var first = res.querySelector('a');
        if (first) location.href = first.getAttribute('href');
      } else if (e.key === 'Escape') { hide(); input.blur(); }
    });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      run(true);
    });
    document.addEventListener('click', function (e) {
      if (!e.target.closest || !e.target.closest('#search')) hide();
    });
  }

  // ---------- 링크 복사 ----------
  function initCopy() {
    var b = document.getElementById('copy-link');
    if (!b) return;
    function fallback(url) {
      try {
        var ta = document.createElement('textarea');
        ta.value = url; ta.setAttribute('readonly', '');
        ta.style.position = 'fixed'; ta.style.top = '-1000px'; ta.style.opacity = '0';
        document.body.appendChild(ta); ta.select();
        var ok = document.execCommand('copy');
        document.body.removeChild(ta);
        toast(ok ? '링크를 복사했어요' : '주소창의 주소를 복사해 주세요: ' + url);
      } catch (e) { toast('주소창의 주소를 복사해 주세요: ' + url); }
    }
    b.addEventListener('click', function () {
      var url = location.href.split('#')[0];
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { toast('링크를 복사했어요'); }, function () { fallback(url); });
      } else { fallback(url); }
    });
  }

  function boot() {
    if (REDIRECTED) return;
    initSearch();
    initDirectory();
    initBox();
    initCopy();
    checkSnapshot();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
