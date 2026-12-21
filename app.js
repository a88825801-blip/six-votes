/* 여섯 표 — AI 6곳의 추천을 세다
   GenRank.com API v2 미리 받은 데이터(data/)를 읽어, 카테고리마다
   "6곳 중 몇 곳이 그 브랜드를 추천했는지(합의)"와 "AI별 1위"·"순위 변화"·"인용 출처"를 보여 준다. */
(function () {
  'use strict';

  var app = document.getElementById('app');
  var toastEl = document.getElementById('toast');
  var IX = null;
  var CAT_CACHE = {};

  // ---------- utils ----------
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
  function fmtScore(n) { return n == null ? '–' : Number(n).toFixed(1); }
  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add('on');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { toastEl.classList.remove('on'); }, 1800);
  }
  function weekText() {
    if (!IX || !IX.week) return '';
    var p = IX.week.split('-');
    return p[0] + '.' + p[1] + '.' + p[2] + ' 측정 · ' + (IX.edition || '') + ' 에디션';
  }
  function grade(c, d) {
    if (!d) return { label: '–', cls: '' };
    if (c === d) return { label: '만장일치', cls: 'uni' };
    if (c / d >= 0.8) return { label: '거의 합의', cls: '' };
    if (c / d >= 0.6) return { label: '다수 추천', cls: '' };
    if (c / d >= 0.4) return { label: '엇갈림', cls: 'warn' };
    return { label: '소수 추천', cls: 'warn' };
  }
  function dots(n, total, opts) {
    opts = opts || {};
    var h = '<span class="meter' + (opts.big ? ' big' : '') + '" aria-label="' + n + '/' + total + '곳">';
    for (var i = 0; i < total; i++) {
      var cls = [];
      if (i < n) cls.push('on');
      if (i < n && opts.colors && opts.colors[i]) cls.push('c-' + i);
      h += '<i class="' + cls.join(' ') + '"></i>';
    }
    return h + '</span>';
  }
  function deltaEl(d) {
    if (d == null) return '<span class="dl same">–</span>';
    if (d > 0) return '<span class="dl up">▲' + d + '</span>';
    if (d < 0) return '<span class="dl down">▼' + (-d) + '</span>';
    return '<span class="dl same">–</span>';
  }

  // ---------- data load ----------
  function loadIndex() {
    if (IX) return Promise.resolve(IX);
    return fetch('data/index.json').then(function (r) {
      if (!r.ok) throw new Error('index ' + r.status);
      return r.json();
    }).then(function (j) { IX = j; return j; });
  }
  function loadCat(key) {
    if (CAT_CACHE[key]) return Promise.resolve(CAT_CACHE[key]);
    return fetch('data/c/' + encodeURIComponent(key) + '.json').then(function (r) {
      if (!r.ok) throw new Error('cat ' + r.status);
      return r.json();
    }).then(function (j) { CAT_CACHE[key] = j; return j; });
  }
  function catByKey(key) {
    for (var i = 0; i < IX.categories.length; i++) if (IX.categories[i].key === key) return IX.categories[i];
    return null;
  }

  // ---------- search ----------
  function searchCats(q) {
    q = q.trim().toLowerCase();
    if (!q) return [];
    var out = [];
    IX.categories.forEach(function (c) {
      if (c.name.toLowerCase().indexOf(q) >= 0 || c.key.indexOf(q) >= 0) {
        out.push({ key: c.key, name: c.name, sub: '1위 ' + (c.top ? c.top.name : '') + ' · ' + c.group, score: 3 });
        return;
      }
      if (c.tl) {
        for (var i = 0; i < c.tl.length; i++) {
          var t = c.tl[i];
          if (String(t[1]).toLowerCase().indexOf(q) >= 0) {
            out.push({ key: c.key, name: c.name, sub: t[1] + ' ' + t[2] + '위 · ' + c.group, score: 2 });
            return;
          }
        }
      }
    });
    out.sort(function (a, b) { return b.score - a.score || a.name.localeCompare(b.name, 'ko'); });
    return out.slice(0, 12);
  }

  // ---------- home ----------
  function pickUnanimous() {
    var uni = IX.categories.filter(function (c) {
      return c.top && c.top.consensus === c.top.denom && c.top.denom >= 5;
    }).sort(function (a, b) { return (b.top.score || 0) - (a.top.score || 0); });
    // 여러 갈래에서 고루
    var picked = [], seenG = {};
    uni.forEach(function (c) { if (picked.length < 6 && !seenG[c.group]) { seenG[c.group] = 1; picked.push(c); } });
    uni.forEach(function (c) { if (picked.length < 6 && picked.indexOf(c) < 0) picked.push(c); });
    return picked;
  }

  function cardHTML(c) {
    var t = c.top || {};
    var g = grade(t.consensus || 0, t.denom || 0);
    return '<a class="card" href="#/c/' + esc(c.key) + '">' +
      '<div class="g">' + esc(c.group) + '</div>' +
      '<div class="cname">' + esc(c.name) + '</div>' +
      '<div class="topbrand">' + esc(t.name || '') + '</div>' +
      '<div class="feet">' + dots(t.consensus || 0, t.denom || 0) +
      '<span class="pct">' + (t.consensus || 0) + '/' + (t.denom || 0) + '곳</span>' +
      (g.label === '만장일치' ? '<span class="badge uni">만장일치</span>' : '') +
      '</div></a>';
  }

  function renderHome() {
    var uni = pickUnanimous();
    var div = IX.categories.filter(function (c) { return c.distinctLeaders >= 4; })
      .sort(function (a, b) { return b.distinctLeaders - a.distinctLeaders || (b.top && b.top.score || 0) - (a.top && a.top.score || 0); })
      .slice(0, 6);
    var changed = IX.categories.filter(function (c) { return c.n1Changed; });
    var movers = [];
    IX.categories.forEach(function (c) {
      (c.movers || []).forEach(function (m) { movers.push({ c: c, m: m }); });
    });
    movers.sort(function (a, b) { return Math.abs(b.m.delta) - Math.abs(a.m.delta); });
    movers = movers.slice(0, 6);

    var groups = [];
    IX.categories.forEach(function (c) { if (groups.indexOf(c.group) < 0) groups.push(c.group); });

    var html = '';
    html += '<section class="hero">' +
      '<span class="eyebrow">AI 6곳의 추천을 세다 · <b>GenRank.com</b> 실측 데이터</span>' +
      '<h1 class="big">살까 말까 고민될 때,<br>AI <em>여섯 표</em>를 세어 보세요.</h1>' +
      '<p class="lead">ChatGPT · 네이버 AI 브리핑 · Claude · Gemini · 구글 AI 개요 · 네이버 AI탭. 같은 질문에 6곳이 각자 답한 추천을 “몇 곳이 동의했는지”로 다시 읽어 드립니다. GenRank.com이 매주 새로 측정합니다.</p>' +
      '<div class="searchbox"><span class="ico">⌕</span>' +
      '<input id="q" type="search" autocomplete="off" placeholder="카테고리·브랜드 검색 (예: 커피, 치킨, 스타벅스, TV)" aria-label="카테고리·브랜드 검색">' +
      '<button class="clear" id="qclear" aria-label="검색어 지우기">×</button>' +
      '<div class="results" id="res"></div></div>' +
      '<div class="chips" id="quick"></div>' +
      '</section>';

    html += '<section class="sec"><div class="sec-h"><div><h2>이번 주의 만장일치</h2>' +
      '<p class="desc">AI 6곳이 모두 같은 브랜드를 1위로 꼽은 카테고리. 고민되면 여기서부터.</p></div>' +
      '<a class="more" href="#/unanimous">전체 보기 →</a></div><div class="grid">' +
      uni.map(cardHTML).join('') + '</div></section>';

    html += '<section class="sec"><div class="sec-h"><div><h2>AI마다 1위가 갈린 곳</h2>' +
      '<p class="desc">AI 서비스별로 가장 많이 언급한 브랜드가 서로 다른 카테고리입니다.</p></div></div><div class="grid">' +
      div.map(function (c) {
        var l = (c.leaders || []).slice(0, 3).map(function (x) { return esc(x[0]) + '→' + esc(x[1]); }).join(' · ');
        return '<a class="card" href="#/c/' + esc(c.key) + '">' +
          '<div class="g">' + esc(c.group) + '</div><div class="cname">' + esc(c.name) + '</div>' +
          '<div class="topbrand">' + esc(c.top ? c.top.name : '') + '</div>' +
          '<div class="feet"><span class="badge warn">6곳 중 ' + c.distinctLeaders + '곳의 1위가 다름</span></div>' +
          '<div class="mini-note">' + l + ' …</div></a>';
      }).join('') + '</div></section>';

    if (changed.length) {
      html += '<section class="sec"><div class="sec-h"><div><h2>이번 주 1위가 바뀐 곳</h2>' +
        '<p class="desc">지난주와 비교해 1위 브랜드가 달라진 카테고리입니다.</p></div>' +
        '<a class="more" href="#/changed">전체 보기 →</a></div><div class="grid">' +
        changed.slice(0, 6).map(function (c) {
          var d = c.top ? c.top.delta : null;
          return '<a class="card" href="#/c/' + esc(c.key) + '">' +
            '<div class="g">' + esc(c.group) + '</div><div class="cname">' + esc(c.name) + '</div>' +
            '<div class="topbrand">' + esc(c.top ? c.top.name : '') + ' <span class="badge">' + deltaEl(d).replace(/<[^>]+>/g, '') + '</span></div>' +
            '<div class="feet">' + dots(c.top ? c.top.consensus : 0, c.top ? c.top.denom : 0) +
            '<span class="pct">' + (c.top ? c.top.consensus + '/' + c.top.denom + '곳' : '') + '</span></div></a>';
        }).join('') + '</div></section>';
    }

    if (movers.length) {
      html += '<section class="sec"><div class="sec-h"><div><h2>이번 주 많이 오르고 내린 브랜드</h2>' +
        '<p class="desc">10위 안에서 지난주 대비 순위가 크게 움직인 브랜드입니다.</p></div></div><div class="grid">' +
        movers.map(function (x) {
          return '<a class="card" href="#/c/' + esc(x.c.key) + '">' +
            '<div class="g">' + esc(x.c.group) + '</div><div class="cname">' + esc(x.c.name) + '</div>' +
            '<div class="topbrand">' + esc(x.m.name) + '</div>' +
            '<div class="feet">' + deltaEl(x.m.delta) + '<span class="pct">' + x.m.rank + '위</span></div></a>';
        }).join('') + '</div></section>';
    }

    html += '<section class="sec" id="browse"><div class="sec-h"><div><h2>카테고리 둘러보기</h2>' +
      '<p class="desc">' + IX.categories.length + '개 카테고리 · AI 6곳 · ' + weekText() + '</p></div></div>' +
      '<div class="chips" id="gfilters"></div><div class="grid" id="cgrid" style="margin-top:14px"></div></section>';

    html += howCard();

    html += footerHTML();

    app.innerHTML = html;

    // quick chips
    var quickKeys = ['products-food-coffee', 'products-beauty-skincare', 'products-fashion-shoes',
      'products-electronics-tvs', 'services-beauty-hair', 'products-food-instant', 'products-health-massage', 'places-accommodations'];
    var qk = quickKeys.map(function (k) { var c = catByKey(k); return c ? '<button class="chip" data-key="' + esc(c.key) + '">' + esc(c.name) + '</button>' : ''; }).join('');
    document.getElementById('quick').innerHTML = '<span class="chip" style="border:0;background:transparent;padding-left:0;cursor:default">인기 검색</span>' + qk;

    // group filters + grid
    var curGroup = '전체';
    function paintGrid() {
      var list = IX.categories.filter(function (c) { return curGroup === '전체' || c.group === curGroup; });
      document.getElementById('cgrid').innerHTML = list.map(cardHTML).join('');
      Array.prototype.forEach.call(document.querySelectorAll('#gfilters .chip'), function (b) {
        b.classList.toggle('on', b.getAttribute('data-g') === curGroup);
      });
    }
    document.getElementById('gfilters').innerHTML =
      '<button class="chip on" data-g="전체">전체</button>' +
      groups.map(function (g) { return '<button class="chip" data-g="' + esc(g) + '">' + esc(g) + '</button>'; }).join('') +
      '<button class="chip" data-g="__uni">만장일치만</button>';
    document.getElementById('gfilters').addEventListener('click', function (e) {
      var b = e.target.closest('.chip'); if (!b) return;
      var g = b.getAttribute('data-g');
      if (g === '__uni') { location.hash = '#/unanimous'; return; }
      curGroup = g; paintGrid();
    });
    paintGrid();

    // search interactions
    var q = document.getElementById('q');
    var res = document.getElementById('res');
    var qclear = document.getElementById('qclear');
    function paintRes() {
      var v = q.value;
      qclear.classList.toggle('on', !!v);
      var out = searchCats(v);
      if (!v.trim()) { res.classList.remove('on'); res.innerHTML = ''; return; }
      res.classList.add('on');
      if (!out.length) { res.innerHTML = '<div class="empty">일치하는 카테고리·브랜드가 없어요. 다른 낱말로 검색해 보세요.</div>'; return; }
      res.innerHTML = out.map(function (r) {
        return '<div class="r" data-key="' + esc(r.key) + '"><span class="k">카테고리</span><span class="nm">' + esc(r.name) + '</span><span class="sub">' + esc(r.sub) + '</span></div>';
      }).join('');
    }
    q.addEventListener('input', paintRes);
    q.addEventListener('focus', paintRes);
    q.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        var first = res.querySelector('.r');
        if (first) location.hash = '#/c/' + first.getAttribute('data-key');
      }
      if (e.key === 'Escape') { res.classList.remove('on'); }
    });
    res.addEventListener('click', function (e) {
      var r = e.target.closest('.r'); if (!r) return;
      location.hash = '#/c/' + r.getAttribute('data-key');
    });
    qclear.addEventListener('click', function () { q.value = ''; paintRes(); q.focus(); });
    document.addEventListener('click', function (e) {
      if (!e.target.closest('.searchbox')) res.classList.remove('on');
    });

    document.getElementById('quick').addEventListener('click', function (e) {
      var b = e.target.closest('.chip[data-key]'); if (!b) return;
      location.hash = '#/c/' + b.getAttribute('data-key');
    });
  }

  // ---------- how / footer ----------
  function howCard() {
    return '<section class="sec"><details class="how"><summary>이 숫자, 어떻게 읽나요? (계산 방법)</summary><div class="body">' +
      '<p><b>합의(6곳 중 N곳)</b> — GenRank.com이 4주 동안 같은 질문을 AI 6곳에 던져 얻은 답변에서, 그 AI가 해당 브랜드를 <b>한 번이라도 언급한 서피스의 수</b>입니다. 6곳 모두가 언급하면 <b>만장일치</b>, 5곳이면 <b>거의 합의</b>, 4곳이면 <b>다수 추천</b>, 3곳이면 <b>엇갈림</b>으로 읽습니다.</p>' +
      '<p><b>AI별 1위</b> — 각 AI 서비스(서피스)가 그 카테고리에서 가장 많이 언급한 브랜드입니다. 서로 다르면 “AI마다 1위가 갈린 것”.</p>' +
      '<p><b>순위와 점수</b> — GenRank.com 점수는 순위 뒤에 있는 가중 합계입니다(<code>rankings.score</code>). 이 순위는 <b>품질·판매 순위가 아니라</b> AI 답변에서 얼마나 자주·앞서 언급됐는지를 보여 주는 순위입니다.</p>' +
      '<p><b>근거 출처</b> — AI 답변이 인용한 웹 문서의 도메인을 유형(포털·쇼핑·커뮤니티·언론 등)으로 묶은 것입니다.</p>' +
      '<p>데이터: GenRank.com API v2 · ' + esc(weekText()) + ' · 질문·답변·순위·인용은 모두 GenRank.com이 측정한 값을 그대로 씁니다.</p>' +
      '</div></details></section>';
  }
  function footerHTML() {
    return '<footer class="foot"><b>출처: GenRank.com</b> — AI가 추천하는 브랜드 순위 · ' + esc(weekText()) + '<br>' +
      '이 페이지는 GenRank.com API v2의 공개 데이터를 정리해 보여 주는 독립 도구입니다. 화면의 모든 숫자·순위는 data/ 폴더에 저장된 같은 주 API 응답에서 나옵니다.<br>' +
      '<a href="https://www.genrank.com" target="_blank" rel="noopener" style="font-weight:800;text-decoration:underline">genrank.com 방문하기 ↗</a></footer>';
  }

  // ---------- category page ----------
  function sparkline(pts) {
    // pts: array of rank or null (1 = top)
    var w = 200, h = 34, pad = 4;
    var xs = [], ys = [];
    pts.forEach(function (r, i) {
      if (r == null) return;
      var x = pts.length > 1 ? pad + (w - 2 * pad) * i / (pts.length - 1) : w / 2;
      var rr = clamp(r, 1, 10);
      var y = pad + (h - 2 * pad) * (rr - 1) / 9;
      xs.push(x); ys.push(y);
    });
    if (!xs.length) return '<svg viewBox="0 0 200 34"></svg>';
    var poly = xs.map(function (x, i) { return x.toFixed(1) + ',' + ys[i].toFixed(1); }).join(' ');
    var dotsS = xs.map(function (x, i) { return '<circle cx="' + x.toFixed(1) + '" cy="' + ys[i].toFixed(1) + '" r="2.4" fill="#11161C"/>'; }).join('');
    var last = '<circle cx="' + xs[xs.length - 1].toFixed(1) + '" cy="' + ys[ys.length - 1].toFixed(1) + '" r="3.6" fill="#11161C"/>';
    return '<svg viewBox="0 0 200 34" preserveAspectRatio="none" aria-hidden="true">' +
      '<polyline points="' + poly + '" fill="none" stroke="#B9F23F" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>' +
      '<polyline points="' + poly + '" fill="none" stroke="#11161C" stroke-width="1.2" stroke-linejoin="round" stroke-linecap="round"/>' +
      dotsS + last + '</svg>';
  }

  function renderCategory(key) {
    app.innerHTML = '<div class="loading">불러오는 중…</div>';
    Promise.all([loadIndex(), loadCat(key)]).then(function (r) {
      var d = r[1];
      var colors = d.surfaces.map(function (s) { return s.color; });
      var top = d.rankings[0];
      var mBySlug = {};
      d.matrix.forEach(function (m) { mBySlug[m.slug] = m; });
      var topM = top ? mBySlug[top.slug] : null;
      var g = grade(topM ? topM.consensus : 0, topM ? topM.denom : 0);

      var html = '';
      html += '<a class="back" href="#/">← 전체 카테고리</a>';
      html += '<div class="cathead"><h1>' + esc(d.name) + '</h1><span class="gchip">' + esc(d.group) + '</span></div>';
      html += '<div class="src">' + esc((function () { var p = d.weekStart.split('-'); return p[0] + '.' + p[1] + '.' + p[2]; })()) + ' 측정 · ' + esc(IX.edition || '') + ' 에디션 · 출처: GenRank.com</div>';

      if (top && topM) {
        html += '<div class="hero-card">' +
          '<div class="k">이 카테고리, AI들의 합의</div>' +
          '<div class="bname">' + esc(top.name) + '</div>' +
          '<div class="scoreline">GenRank 지수 ' + fmtScore(top.score) + ' · 1위' + (top.delta != null && top.delta !== 0 ? ' (' + (top.delta > 0 ? '▲' + top.delta : '▼' + (-top.delta)) + ')' : '') + '</div>' +
          '<div class="row">' + dots(topM.consensus, topM.denom, { big: true, colors: true }) +
          '<span class="grade">' + esc(g.label) + '</span>' +
          '<span class="gtxt">6곳 중 ' + topM.consensus + '곳이 이 브랜드를 추천' + (topM.denom < 6 ? ' (측정 ' + topM.denom + '곳)' : '') + '</span></div>' +
          '<div class="sub2">4주 창(' + esc(d.window.from_week) + ' ~ ' + esc(d.window.to_week) + ') · AI 6곳의 답변 ' + (topM.trials || '') + '개에서 ' + (topM.mentions || 0) + '번 언급</div>' +
          '</div>';
      }

      // AI별 1위
      var distinct = {};
      d.aiLeaders.forEach(function (x) { if (x.brand) distinct[x.slug] = 1; });
      var nd = Object.keys(distinct).length;
      html += '<div class="sec-t">AI별 1위 <small>' + (nd > 1 ? '6곳 중 ' + nd + '곳의 1위가 다릅니다' : '6곳이 같은 브랜드를 1위로 꼽았습니다') + '</small></div>';
      html += '<div class="ai-leaders">' + d.aiLeaders.map(function (x, i) {
        var warnCls = (x.brand && x.slug !== (top ? top.slug : '')) ? ' warn' : '';
        return '<div class="ai-lead' + warnCls + '">' +
          '<div class="n"><i style="background:' + esc(x.color) + '"></i>' + esc(x.name) + '</div>' +
          '<div class="b">' + esc(x.brand || '–') + '</div>' +
          '<div class="m">' + (x.brand ? '이 AI의 답변에서 가장 많이 언급 · ' + x.mentions + '/' + x.trials : '측정 없음') + '</div></div>';
      }).join('') + '</div>';

      // ranking rows
      html += '<div class="sec-t">AI 6곳의 추천 순위 <small>행을 누르면 AI별 언급 횟수가 보입니다</small></div>';
      html += '<div class="rank" id="rank">' + d.rankings.map(function (r, i) {
        var m = mBySlug[r.slug] || { consensus: 0, denom: 0, cells: [], trials: 0, mentions: 0 };
        var row = '<div class="rrow' + (r.rank === 1 ? ' r1' : '') + '" data-i="' + i + '">' +
          '<div class="rk">' + r.rank + '</div>' +
          '<div class="nm">' + esc(r.name) + '<small>' + (m.consensus || 0) + '/' + (m.denom || 0) + '곳 언급 · ' + (m.mentions || 0) + '/' + (m.trials || 0) + '회' + '</small></div>' +
          '<div class="right">' + deltaEl(r.delta) + '<span class="sc">' + fmtScore(r.score) + '</span>' + dots(m.consensus || 0, m.denom || 0, { colors: true }) + '</div>' +
          '<div class="more">' + d.surfaces.map(function (s, si) {
            var c = m.cells[si] || { t: 0, m: 0 };
            return '<span><b style="color:' + esc(s.color) + '">' + esc(s.short) + '</b> ' + c.m + '/' + c.t + '</span>';
          }).join('') + '</div></div>';
        return row;
      }).join('') + '</div>';

      // history
      if (d.history && d.history.series && d.history.series.length) {
        html += '<div class="sec-t">최근 8주 순위 흐름 <small>' + esc(d.history.weeks[0]) + ' ~ ' + esc(d.history.weeks[d.history.weeks.length - 1]) + ' · 위가 1위</small></div>';
        html += '<div class="trend">' + d.history.series.map(function (s) {
          return '<div class="tr"><div class="tn">' + esc(s.name) + '</div>' + sparkline(s.pts) + '</div>';
        }).join('') + '</div>';
      }

      // citations
      if (d.citations && d.citations.types && d.citations.types.length) {
        var typeColors = ['#11161C', '#B9F23F', '#6C8CFF', '#D97757', '#03C75A', '#F5B301', '#A78BFA', '#8A94A3', '#CBD2D9'];
        html += '<div class="sec-t">AI는 어디를 근거로 말했나 <small>' + esc(d.citations.week || '') + ' 주 · AI 답변이 인용한 출처</small></div>';
        html += '<div class="cites"><div class="cbox"><h4>출처 유형</h4><div class="bar">' +
          d.citations.types.map(function (t, i) { return '<i style="width:' + t.share + '%;background:' + typeColors[i % typeColors.length] + '"></i>'; }).join('') +
          '</div><div class="tlist">' + d.citations.types.map(function (t, i) {
            return '<span><i style="background:' + typeColors[i % typeColors.length] + '"></i>' + esc(t.label) + ' ' + t.share + '%</span>';
          }).join('') + '</div></div><div class="cbox"><h4>많이 인용된 도메인</h4><ul class="dlist">' +
          d.citations.domains.map(function (x) {
            return '<li><span class="dn">' + esc(x.domain) + '</span><span class="dt">' + esc(x.typeLabel || '') + '</span><span class="dv">' + x.responses + '회</span></li>';
          }).join('') + '</ul></div></div>';
      }

      html += '<div class="note"><b>읽는 법</b> · 합의 “N/6곳”은 4주 동안 그 AI의 답변에서 이 브랜드가 한 번이라도 언급된 서피스(6곳)의 수예요. 순위는 <b>품질·판매 순위가 아니라</b> AI 답변에서 얼마나 자주·앞서 언급됐는지를 보여 주는 순위입니다. 모든 숫자는 GenRank.com API v2 응답(' + esc(d.weekStart) + ' 기준) 그대로입니다.</div>';

      html += '<div class="shareline"><button class="sharebtn" id="sharebtn">이 카테고리 링크 복사</button>' +
        '<a class="sharebtn" href="#/">다른 카테고리 보기</a>' +
        '<a class="sharebtn" href="https://www.genrank.com/ko-kr/c/' + encodeURIComponent(d.key) + '" target="_blank" rel="noopener">GenRank.com에서 보기 ↗</a></div>';

      html += howCard();
      html += footerHTML();

      app.innerHTML = html;
      window.scrollTo(0, 0);

      // expandable rows
      document.getElementById('rank').addEventListener('click', function (e) {
        var row = e.target.closest('.rrow'); if (!row) return;
        row.classList.toggle('open');
      });
      var sb = document.getElementById('sharebtn');
      if (sb) sb.addEventListener('click', function () {
        var url = location.href;
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url).then(function () { toast('링크를 복사했어요'); }, function () { toast(url); });
        } else { toast(url); }
      });
    }).catch(function (err) {
      app.innerHTML = '<div class="loading">데이터를 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.<br><small>' + esc(err.message || err) + '</small></div>' +
        '<a class="back" href="#/">← 홈으로</a>';
    });
  }

  // ---------- list pages ----------
  function renderUnanimous() {
    var uni = IX.categories.filter(function (c) { return c.top && c.top.consensus === c.top.denom && c.top.denom >= 5; })
      .sort(function (a, b) { return (b.top.score || 0) - (a.top.score || 0); });
    var html = '<a class="back" href="#/">← 홈</a><div class="cathead"><h1>만장일치</h1></div>' +
      '<div class="src">AI 6곳이 모두 같은 브랜드를 1위로 꼽은 카테고리 · ' + esc(weekText()) + ' · 출처: GenRank.com</div>' +
      '<div class="grid" style="margin-top:18px">' + uni.map(cardHTML).join('') + '</div>' + footerHTML();
    app.innerHTML = html;
    window.scrollTo(0, 0);
  }
  function renderChanged() {
    var ch = IX.categories.filter(function (c) { return c.n1Changed || (c.movers && c.movers.length); });
    var html = '<a class="back" href="#/">← 홈</a><div class="cathead"><h1>이번 주 바뀐 곳</h1></div>' +
      '<div class="src">지난주와 비교해 1위가 바뀌었거나, 10위 안에서 순위가 크게 움직인 카테고리 · ' + esc(weekText()) + ' · 출처: GenRank.com</div>' +
      '<div class="grid" style="margin-top:18px">' + ch.map(cardHTML).join('') + '</div>' + footerHTML();
    app.innerHTML = html;
    window.scrollTo(0, 0);
  }

  // ---------- router ----------
  function route() {
    var h = location.hash || '#/';
    loadIndex().then(function () {
      if (h.indexOf('#/c/') === 0) {
        renderCategory(decodeURIComponent(h.slice(4)));
      } else if (h === '#/unanimous') {
        renderUnanimous();
      } else if (h === '#/changed') {
        renderChanged();
      } else {
        renderHome();
      }
    }).catch(function (err) {
      app.innerHTML = '<div class="loading">데이터를 불러오지 못했어요 · ' + esc(err.message || err) + '</div>';
    });
  }

  window.addEventListener('hashchange', route);
  route();
})();
