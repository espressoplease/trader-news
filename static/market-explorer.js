/* Native market explorer. All prices and history come from the server cache. */
(function () {
  var markets = window.FINANCE_MARKETS || [];
  var ranges = { '1d':'1D', '5d':'5D', '1mo':'1M', '3mo':'3M', '6mo':'6M', 'ytd':'YTD', '1y':'1Y', '5y':'5Y' };
  var byKey = {}, state = {
    market:null, entity:null, range:'1d', filter:'all', sort:'move', sortDirection:'desc',
    feedMode:'all', boardPage:1, companyScope:'all',
    viewLevel:'indexes', region:'all', companyDisplay:'grid', companySort:'move',
    companyLimit:23, globalSearch:'', detailPrevLevel:'indexes',
    sectorKey:'', sectorRegion:'all', sectorIndex:'all', sectorSort:'marketCap', sectorSearch:'',
    indexSector:'all',
    token:0, articleToken:0, sparkToken:0,
    feeds:{}, quotes:{}, allQuotes:{}, indexFeeds:{}, sparkCache:{}, quotePromise:null
  };
  var pollTimer, pendingSparkTimer, visible = !document.hidden;
  markets.forEach(function (market) { byKey[market.key] = market; });
  var viewStorageKey = 'trader-news.market-view.v1';
  var visitedStorageKey = 'trader-news.visited.v1';
  var visitedUrlSet = null;
  var accountVisitedState = { loaded: false, signedIn: false, pending: [] };
  var VISITED_LINK_SELECTOR = '.feed-hl a, .titleline > a, a.company-article-link';
  var LUCIDE_CHECK_SVG = '<svg class="visited-check-ico" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>';
  function normVisitedUrl(url) {
    if (!url) return '';
    try {
      var u = new URL(url, location.origin);
      var src = (u.searchParams.get('utm_source') || '').toLowerCase();
      if (src === 'venturenews.fyi' || src === 'tradernews.fyi' || src === 'mlnews.fyi' || src === 'f1news.fyi') {
        u.searchParams.delete('utm_source');
      }
      var qs = u.searchParams.toString();
      return (u.origin + u.pathname + (qs ? '?' + qs : '')).replace(/\/+$/, '').toLowerCase();
    } catch (_) {
      return String(url).trim().replace(/\/+$/, '').toLowerCase();
    }
  }
  function loadVisitedUrls() {
    if (visitedUrlSet) return visitedUrlSet;
    visitedUrlSet = {};
    try {
      var arr = JSON.parse(localStorage.getItem(visitedStorageKey) || '[]');
      if (Array.isArray(arr)) arr.forEach(function (k) { if (typeof k === 'string' && k) visitedUrlSet[k] = true; });
    } catch (_) {}
    return visitedUrlSet;
  }
  function saveVisitedLocal() {
    if (!visitedUrlSet) return;
    try {
      var keys = Object.keys(visitedUrlSet);
      if (keys.length > 800) keys = keys.slice(keys.length - 800);
      localStorage.setItem(visitedStorageKey, JSON.stringify(keys));
    } catch (_) {}
  }
  function decorateVisitedLink(a) {
    if (!a) return;
    a.classList.add('is-visited');
    if (!a.querySelector('.visited-check-badge')) {
      var badge = document.createElement('span');
      badge.className = 'visited-check-badge';
      badge.setAttribute('aria-label', 'Visited');
      badge.title = 'Visited';
      badge.innerHTML = LUCIDE_CHECK_SVG;
      a.insertBefore(badge, a.firstChild);
    }
    if (a.matches && a.matches('.feed-hl a, .company-article-link')) {
      var card = a.closest('.feed-card');
      if (card) card.classList.add('is-visited-card');
    }
  }
  function pushVisitedToAccount(urls) {
    if (!urls || !urls.length) return;
    try {
      var body = new URLSearchParams();
      if (urls.length === 1) body.set('url', urls[0]);
      else body.set('urls', urls.slice(-200).join('\n'));
      fetch('/visited.json', {
        method: 'POST',
        credentials: 'same-origin',
        keepalive: true,
        headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
        body: body.toString()
      }).catch(function () {});
    } catch (_) {}
  }
  function syncAccountVisited() {
    fetch('/visited.json', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json().catch(function () { return null; }) : null; })
      .then(function (data) {
        accountVisitedState.loaded = true;
        if (!data || !data.ok || !(data.signedIn || data.signedin)) {
          accountVisitedState.signedIn = false;
          accountVisitedState.pending = [];
          return;
        }
        accountVisitedState.signedIn = true;
        var map = loadVisitedUrls();
        var serverSet = {};
        var serverUrls = Array.isArray(data.urls) ? data.urls : [];
        var mergedNewFromServer = false;
        serverUrls.forEach(function (raw) {
          var k = normVisitedUrl(raw);
          if (!k) return;
          serverSet[k] = true;
          if (!map[k]) {
            map[k] = true;
            mergedNewFromServer = true;
          }
        });
        if (mergedNewFromServer) {
          saveVisitedLocal();
          applyVisitedClasses(document);
        }
        var toUpload = [];
        Object.keys(map).forEach(function (k) {
          if (!serverSet[k]) toUpload.push(k);
        });
        accountVisitedState.pending.forEach(function (k) {
          if (k && !serverSet[k] && toUpload.indexOf(k) < 0) toUpload.push(k);
        });
        accountVisitedState.pending = [];
        if (toUpload.length) pushVisitedToAccount(toUpload);
      })
      .catch(function () {
        accountVisitedState.loaded = true;
      });
  }
  function markVisitedUrl(url) {
    var k = normVisitedUrl(url);
    if (!k) return;
    var map = loadVisitedUrls();
    if (!map[k]) {
      map[k] = true;
      saveVisitedLocal();
    }
    if (accountVisitedState.signedIn) {
      pushVisitedToAccount([k]);
    } else if (!accountVisitedState.loaded) {
      if (accountVisitedState.pending.indexOf(k) < 0) accountVisitedState.pending.push(k);
    }
    document.querySelectorAll(VISITED_LINK_SELECTOR).forEach(function (a) {
      if (normVisitedUrl(a.getAttribute('href')) === k) decorateVisitedLink(a);
    });
  }
  function applyVisitedClasses(root) {
    var map = loadVisitedUrls();
    var scope = root || document;
    scope.querySelectorAll(VISITED_LINK_SELECTOR).forEach(function (a) {
      var k = normVisitedUrl(a.getAttribute('href'));
      if (k && map[k]) decorateVisitedLink(a);
    });
  }
  function initVisitedTracking() {
    if (!document.__tnVisitedBound) {
      document.__tnVisitedBound = true;
      function onTrackVisited(ev) {
        var a = ev.target && ev.target.closest ? ev.target.closest(VISITED_LINK_SELECTOR) : null;
        if (!a) return;
        var href = a.getAttribute('href');
        if (href && href !== '#') markVisitedUrl(href);
      }
      document.addEventListener('click', onTrackVisited);
      document.addEventListener('auxclick', onTrackVisited);
    }
    applyVisitedClasses(document);
    syncAccountVisited();
  }
  function savedView() {
    try { var value = JSON.parse(localStorage.getItem(viewStorageKey)); return value && typeof value === 'object' ? value : {}; } catch (_) { return {}; }
  }
  function saveView() {
    var searchEl = el('market-constituent-search');
    var stripEl = el('market-strip');
    try { localStorage.setItem(viewStorageKey, JSON.stringify({
      market:state.market ? state.market.key : '', symbol:state.entity ? state.entity.symbol : '',
      range:state.range, filter:state.filter, sort:state.sort, sortDirection:state.sortDirection,
      feedMode:state.feedMode, companyScope:state.companyScope,
      region:state.region, companySortV2:state.companySort, companyDisplay:state.companyDisplay,
      search:searchEl ? searchEl.value : '',
      collapsed:stripEl ? stripEl.classList.contains('is-collapsed') : false
    })); } catch (_) { /* Browsing still works when storage is unavailable. */ }
  }
  function el(id) { return document.getElementById(id); }
  function text(id, value) { var node = el(id); if (node) node.textContent = value; }
  function hostname(url) {
    try { return new URL(url).hostname.replace(/^www\./, ''); } catch (_) { return ''; }
  }
  function findCompanyAcrossMarkets(symbol) {
    var upper = String(symbol || '').toUpperCase();
    for (var i = 0; i < markets.length; i++) {
      var list = markets[i].constituents || [];
      for (var j = 0; j < list.length; j++) {
        if (String(list[j][0]).toUpperCase() === upper) return {market:markets[i], company:list[j]};
      }
    }
    return null;
  }
  function isHomeFeedPage() {
    return (location.pathname === '/' || location.pathname === '/news') && !!el('feed-intro');
  }
  var themeStorageKey = 'trader-news.theme.v1';
  var regimeStorageKey = 'trader-news.market-regime.v1';
  var REGIME_LOGOS = {
    green: 'trader-chart.svg',
    red: 'trader-chart-down.svg',
    flat: 'trader-chart-flat.svg'
  };
  function previewMood() {
    try {
      var m = new URLSearchParams(window.location.search).get('mood');
      return (m === 'green' || m === 'red' || m === 'flat') ? m : null;
    } catch (_) { return null; }
  }
  function syncMarketRegimeVisuals(regime, persist) {
    var forced = previewMood();
    if (forced) { regime = forced; persist = false; }
    if (regime !== 'green' && regime !== 'red' && regime !== 'flat') return;
    document.documentElement.setAttribute('data-market-regime', regime);
    var body = document.body, strip = el('market-strip');
    if (body) {
      ['green', 'red', 'flat'].forEach(function (name) {
        body.classList.remove('market-regime-' + name);
        if (strip) strip.classList.remove('market-regime-' + name);
      });
      body.classList.add('market-regime-' + regime);
      if (strip) strip.classList.add('market-regime-' + regime);
    }
    var iconFile = REGIME_LOGOS[regime] || REGIME_LOGOS.green;
    document.querySelectorAll('img.trader-logo').forEach(function (img) {
      if (img.getAttribute('src') !== iconFile) img.setAttribute('src', iconFile);
    });
    var fav = document.querySelector('link[rel*="icon"]');
    if (fav && fav.getAttribute('href') !== iconFile) fav.setAttribute('href', iconFile);
    if (persist) {
      try { localStorage.setItem(regimeStorageKey, regime); } catch (_) {}
    }
  }
  function isDarkTheme() {
    return document.documentElement.getAttribute('data-theme') === 'dark';
  }
  var THEME_ICONS = {
    moon: '<svg class="theme-ico" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
    sun: '<svg class="theme-ico" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>'
  };
  function updateThemeToggle(btn) {
    if (!btn) btn = el('theme-toggle');
    if (!btn) return;
    var dark = isDarkTheme();
    btn.innerHTML = dark ? THEME_ICONS.sun : THEME_ICONS.moon;
    btn.setAttribute('aria-pressed', dark ? 'true' : 'false');
    btn.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to night mode');
    btn.title = dark ? 'Switch to light mode' : 'Switch to night mode';
  }
  function setTheme(dark) {
    if (dark) document.documentElement.setAttribute('data-theme', 'dark');
    else document.documentElement.removeAttribute('data-theme');
    try { localStorage.setItem(themeStorageKey, dark ? 'dark' : 'light'); } catch (_) {}
    updateThemeToggle();
    if (state.viewLevel === 'indexes') renderIndexTileGrid(true);
    else if (state.viewLevel === 'companies' && state.market && state.companyDisplay === 'grid') {
      var cached = state.quotes[state.market.key + '|' + state.range];
      renderCompanyTileGrid((cached && cached.data) || [], true);
    } else if (state.viewLevel === 'detail' && state.entity) {
      var fKey = state.entity.symbol + '|' + state.range;
      if (state.feeds[fKey] && state.feeds[fKey].data) renderDetail(state.entity, state.feeds[fKey].data);
      renderDetailHops();
    }
  }
  function chartStrokeColor(isNeg, extendedOnly) {
    if (extendedOnly) return isDarkTheme() ? '#9aa3b0' : '#8b7b6c';
    if (isDarkTheme()) return isNeg ? '#f87171' : '#4ade80';
    return isNeg ? '#b54236' : '#2f7a44';
  }
  var NAV_ICONS = {
    home: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',
    new: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    threads: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z"/><path d="M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1"/></svg>',
    chat: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>',
    submit: '<svg class="topbar-ico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="M12 5v14"/></svg>'
  };
  var NAV_LABELS = { home: 'Home', new: 'New', threads: 'Threads', chat: 'Chat', submit: 'Submit' };
  function setupTopBar() {
    var headerRow = document.querySelector('#hnmain .hn-header-row');
    if (!headerRow || document.querySelector('.trader-topbar')) return;
    var bar = document.createElement('header'); bar.className = 'trader-topbar';
    var inner = document.createElement('div'); inner.className = 'trader-topbar-inner';
    var left = document.createElement('div'); left.className = 'trader-topbar-left';
    var navWrap = document.createElement('nav'); navWrap.className = 'trader-topbar-links';
    navWrap.setAttribute('aria-label', 'Primary navigation');
    var logoLink = headerRow.querySelector('td:first-child a');
    var brandSpan = headerRow.querySelector('.hn-brand-cell .pagetop');
    var accountSpan = headerRow.querySelector('.hn-account-cell .pagetop');
    if (logoLink) left.appendChild(logoLink);
    var path = (window.location && window.location.pathname || '/').replace(/\/+$/, '') || '/';
    var rawLinks = [];
    if (brandSpan) {
      var hnName = brandSpan.querySelector('.hnname');
      if (hnName) left.appendChild(hnName);
      var anchors = brandSpan.querySelectorAll('a');
      for (var i = 0; i < anchors.length; i++) rawLinks.push(anchors[i]);
    } else {
      var fallbackBrand = document.createElement('b'); fallbackBrand.className = 'hnname';
      var fallbackLink = document.createElement('a'); fallbackLink.href = '/'; fallbackLink.textContent = 'Trader News';
      fallbackBrand.appendChild(fallbackLink);
      left.appendChild(fallbackBrand);
      [['Home', '/'], ['Chat', 'chat'], ['Submit', 'submit']].forEach(function (pair) {
        var a = document.createElement('a'); a.href = pair[1]; a.textContent = pair[0];
        rawLinks.push(a);
      });
    }
    rawLinks.forEach(function (a) {
      var key = (a.textContent || '').trim().toLowerCase();
      var href = a.getAttribute('href') || '';
      var isTopSel = !!(a.parentNode && a.parentNode.classList && a.parentNode.classList.contains('topsel'));
      var isActive = isTopSel
        || (key === 'home' && (path === '/' || path === '/news'))
        || (key === 'new' && path === '/newest')
        || (key === 'chat' && path === '/chat')
        || (key === 'submit' && (path === '/submit' || path === '/submitlink'))
        || (key === 'threads' && path === '/threads');
      var link = document.createElement('a');
      link.href = href;
      var safeKey = key.replace(/[^a-z0-9]+/g, '-');
      link.className = 'topbar-nav-link' + (safeKey ? ' is-' + safeKey : '') + (isActive ? ' is-active' : '');
      if (isActive) link.setAttribute('aria-current', 'page');
      var labelText = NAV_LABELS[key] || a.textContent.trim();
      link.setAttribute('aria-label', labelText);
      link.setAttribute('title', labelText);
      var icon = NAV_ICONS[key] || '';
      link.innerHTML = icon + '<span>' + labelText.replace(/</g, '&lt;') + '</span>';
      navWrap.appendChild(link);
    });
    var themeBtn = document.createElement('button');
    themeBtn.id = 'theme-toggle';
    themeBtn.type = 'button';
    themeBtn.className = 'theme-toggle-btn';
    updateThemeToggle(themeBtn);
    themeBtn.addEventListener('click', function () { setTheme(!isDarkTheme()); });
    left.appendChild(themeBtn);
    left.appendChild(navWrap);
    inner.appendChild(left);
    var right = document.createElement('div'); right.className = 'trader-topbar-right';
    var isSignedIn = Boolean(accountSpan && accountSpan.querySelector('#me'));
    function sisterHref(u) {
      return isSignedIn ? ('https://allthenews.fyi/go?to=' + encodeURIComponent(u + '/')) : u;
    }
    var sisterLink = document.createElement('a');
    sisterLink.href = sisterHref('https://venturenews.fyi');
    sisterLink.className = 'topbar-sister-link is-venture';
    sisterLink.innerHTML = '<span>Venture News</span><svg class="topbar-sister-ico" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>';
    right.appendChild(sisterLink);
    var mlLink = document.createElement('a');
    mlLink.href = sisterHref('https://mlnews.fyi');
    mlLink.className = 'topbar-sister-link is-ml';
    mlLink.innerHTML = '<span>ML News</span><svg class="topbar-sister-ico" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>';
    right.appendChild(mlLink);
    var f1Link = document.createElement('a');
    f1Link.href = sisterHref('https://f1news.fyi');
    f1Link.className = 'topbar-sister-link is-f1';
    f1Link.innerHTML = '<span>F1 News</span><svg class="topbar-sister-ico" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>';
    right.appendChild(f1Link);
    var polLink = document.createElement('a');
    polLink.href = sisterHref('https://politicalnews.fyi');
    polLink.className = 'topbar-sister-link is-political';
    polLink.innerHTML = '<span>Political News</span><svg class="topbar-sister-ico" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>';
    right.appendChild(polLink);
    if (accountSpan) {
      var acctWrap = document.createElement('div'); acctWrap.className = 'trader-topbar-account';
      var meLink = accountSpan.querySelector('#me');
      var karmaEl = accountSpan.querySelector('#karma');
      var logoutLink = accountSpan.querySelector('#logout');
      var loginLink = accountSpan.querySelector('#login') || accountSpan.querySelector('a[href^="login"]');
      if (meLink) {
        var userPill = document.createElement('a');
        userPill.href = meLink.getAttribute('href') || '#';
        userPill.id = 'me';
        userPill.className = 'topbar-user-pill';
        var initial = (meLink.textContent || 'U').trim().charAt(0).toUpperCase();
        var karmaTxt = karmaEl ? karmaEl.textContent.trim() : '';
        userPill.innerHTML = '<span class="topbar-user-avatar">' + initial + '</span><span class="topbar-user-name">'
          + (meLink.textContent || '').trim().replace(/</g, '&lt;') + '</span>'
          + (karmaTxt ? '<span id="karma" class="topbar-user-karma">' + karmaTxt.replace(/</g, '&lt;') + '</span>' : '');
        acctWrap.appendChild(userPill);
        if (logoutLink) {
          var out = document.createElement('a');
          out.href = logoutLink.getAttribute('href') || 'logout';
          out.id = 'logout';
          out.className = 'topbar-auth-btn is-logout';
          out.textContent = 'Sign out';
          acctWrap.appendChild(out);
        }
      } else if (loginLink) {
        var sin = document.createElement('a');
        sin.href = loginLink.getAttribute('href') || 'login';
        sin.id = 'login';
        sin.className = 'topbar-auth-btn is-login' + (path === '/login' ? ' is-active' : '');
        sin.textContent = 'Sign in';
        acctWrap.appendChild(sin);
      } else {
        while (accountSpan.firstChild) acctWrap.appendChild(accountSpan.firstChild);
      }
      right.appendChild(acctWrap);
    }
    inner.appendChild(right);
    bar.appendChild(inner);
    document.body.insertBefore(bar, document.body.firstChild);
    document.body.classList.add('has-trader-topbar');
    var initialRegime = previewMood() || document.documentElement.getAttribute('data-market-regime');
    if (initialRegime) syncMarketRegimeVisuals(initialRegime, false);
  }
  function setupNewsLayout() {
    var main = el('hnmain'), strip = el('market-strip');
    setupTopBar();
    if (!main || !strip || !main.parentNode) return;
    var layout = document.createElement('div'), newsPane = document.createElement('main'), marketPane = document.createElement('aside');
    layout.className = 'trader-layout'; newsPane.className = 'trader-news-pane'; marketPane.className = 'trader-market-pane';
    main.parentNode.insertBefore(layout, main);
    layout.appendChild(newsPane); layout.appendChild(marketPane);
    newsPane.appendChild(main); marketPane.appendChild(strip);
    var sidebarAd = el('sponsor-sidebar');
    if (sidebarAd) marketPane.appendChild(sidebarAd);
    if (!isHomeFeedPage()) return;
    var feedCell = document.querySelector('#bigbox > td');
    if (!feedCell) return;
    var panel = document.createElement('section'); panel.id = 'company-articles'; panel.className = 'company-articles';
    panel.setAttribute('aria-live', 'polite');
    var intro = el('feed-intro');
    if (intro && intro.parentNode === feedCell) feedCell.insertBefore(panel, intro.nextSibling);
    else feedCell.insertBefore(panel, feedCell.firstChild);
  }
  var BOARD_META = {
    all:       { label: 'All',       status: 'All deep market coverage' },
    macro:     { label: 'Macro',     only: 'macro',     title: 'Macro & Market Events',       sub: 'Central banks, rates, energy, trade policy, geopolitics, and structural macro analysis.', status: 'Deep macro & policy' },
    opinions:  { label: 'Opinions',  only: 'opinion',   title: 'Market Opinions & Letters',   sub: 'Long-form investing memos, strategist essays, and independent market commentary.',         status: 'Essays & investor letters' },
    technical: { label: 'Technical', only: 'technical', title: 'Technical & Quant Research',  sub: 'Market microstructure, valuation frameworks, factor research, and quantitative pieces.',   status: 'Quantitative & technical deep dives' },
    company:   { label: 'Company',   only: 'company',   title: 'Company News & Filings',      sub: 'Stock-specific earnings, filings, and deep company reporting linked to live Markets.',     status: 'Company-specific stories' },
    podcasts:  { label: 'Podcasts',  only: 'podcast',   title: 'Finance & Market Podcasts',   sub: 'High-signal conversations with macro strategists, fund managers, and market builders.',    status: 'Curated finance podcasts' }
  };
  var categoryCache = {};
  var allCorpusCache = { articles: null, promise: null, savedAt: 0 };
  var uf = { q: '', date: 'all', sector: 'all', entity: '', source: 'all', tag: 'all', sort: 'default', open: false };

  function dateCutoffEpoch(dateKey) {
    var days = dateKey === '1d' ? 1 : dateKey === '7d' ? 7 : dateKey === '30d' ? 30 : dateKey === '90d' ? 90 : 0;
    return days ? Math.floor(Date.now() / 1000) - days * 86400 : 0;
  }
  function activeFilterCount() {
    var n = 0;
    if (uf.date !== 'all') n++;
    if (uf.sector !== 'all') n++;
    if (uf.entity.trim()) n++;
    if (uf.source !== 'all') n++;
    if (uf.tag !== 'all') n++;
    if (uf.sort !== 'default') n++;
    return n;
  }
  function hasAnyUniversalFilter() {
    return !!uf.q.trim() || activeFilterCount() > 0;
  }
  var TRADER_SECTOR_RULES = [
    ['Technology & AI',        ['software','cloud','artificial intelligence','ai ','llm','saas','cyber','internet','search','social platform','data center','compute','microsoft','apple','anthropic','openai','alphabet','meta']],
    ['Semiconductors',         ['semiconductor','chip','foundry','wafer','lithography','nvidia','amd','intel','tsmc','asml','broadcom','optical']],
    ['Financials & Banking',   ['bank','banking','financial','payment','asset management','credit','insurance','wealth','hedge fund','brokerage','capital','visa','mastercard','jpmorgan','goldman','fed ','ecb','central bank','rates','bond','treasury','yield']],
    ['Energy & Utilities',     ['oil','gas','energy','opec','lng','power','electricity','grid','nuclear','solar','renewable','utility','utilities','exxon','chevron']],
    ['Healthcare & Bio',       ['pharma','biotech','health','drug','clinical','medical','vaccine','hospital','healthcare','lilly','pfizer','merck','ro ']],
    ['Industrials & Aerospace',['aerospace','defense','satellite','rocket','spacex','industrial','manufacturing','logistics','rail','shipping','construction','mining','boeing','caterpillar','ge ']],
    ['Consumer & Retail',      ['retail','e-commerce','consumer','beverage','food','restaurant','apparel','automotive','vehicle','ev ','amazon','walmart','costco','nike','tesla']],
    ['Telecom & Media',        ['telecom','streaming','entertainment','media','broadcast','netflix','disney','comcast','verizon']]
  ];
  function articleSectors(article) {
    var parts = [article.title || '', (article.tags || []).join(' ')];
    (article.symbols || []).forEach(function (sym) {
      var u = String(sym).toUpperCase();
      if (companyNameBySymbol[u]) parts.push(companyNameBySymbol[u]);
      if (window.FINANCE_COMPANY_PROFILES && window.FINANCE_COMPANY_PROFILES[u] && window.FINANCE_COMPANY_PROFILES[u].description) {
        parts.push(window.FINANCE_COMPANY_PROFILES[u].description);
      }
    });
    var hay = ' ' + parts.join(' ').toLowerCase() + ' ';
    var out = [];
    TRADER_SECTOR_RULES.forEach(function (rule) {
      if (rule[1].some(function (kw) { return hay.indexOf(kw) >= 0; })) out.push(rule[0]);
    });
    return out;
  }
  function extractDomFrontpageStories() {
    var rows = [];
    document.querySelectorAll('tr.athing.submission').forEach(function (tr) {
      var a = tr.querySelector('.feed-hl a, .titleline > a');
      if (!a) return;
      var url = a.getAttribute('href') || '';
      var title = (a.textContent || '').trim();
      if (!title || !url) return;
      var scEl = tr.querySelector('.feed-vote-count');
      var score = scEl ? (parseInt(scEl.textContent, 10) || 1) : 1;
      var pillEl = tr.querySelector('.feed-pill');
      var subEl = tr.querySelector('.feed-meta-sub');
      var pillTxt = pillEl ? pillEl.textContent.trim().toLowerCase() : '';
      var tags = [];
      if (pillTxt === 'podcast') tags.push('podcast');
      else if (pillTxt === 'technical') tags.push('technical');
      else if (pillTxt === 'opinion') tags.push('opinion');
      else if (pillTxt === 'macro') tags.push('macro');
      var syms = [];
      if (pillEl && pillEl.dataset && pillEl.dataset.ticker) syms.push(pillEl.dataset.ticker);
      var src = (pillEl && pillEl.classList.contains('is-source')) ? pillEl.textContent.trim() : (subEl ? subEl.textContent.trim() : '');
      var ageEl = tr.querySelector('.feed-meta-age');
      var ts = 0;
      if (ageEl && ageEl.title) {
        var parts = ageEl.title.trim().split(/\s+/);
        var parsedTs = parseInt(parts[parts.length - 1], 10);
        if (!isNaN(parsedTs) && parsedTs > 1e9) ts = parsedTs;
      }
      rows.push({
        id: tr.id, title: title, url: url, source: src,
        symbols: syms, tags: tags, score: score, comments: 0,
        voted: !!tr.querySelector('.feed-stub.is-voted'),
        time: ts || Math.floor(Date.now() / 1000)
      });
    });
    return rows;
  }
  function ensureAllCorpus(force) {
    if (!force && allCorpusCache.articles && (Date.now() - allCorpusCache.savedAt) < 180000) {
      return Promise.resolve(allCorpusCache.articles);
    }
    if (allCorpusCache.promise) return allCorpusCache.promise;
    allCorpusCache.promise = fetch('/articles.json?limit=500', { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw Error(String(r.status)); return r.json(); })
      .then(function (payload) {
        var list = Array.isArray(payload.articles) ? payload.articles.slice() : [];
        var seen = {};
        list.forEach(function (a) { seen[String(a.url || '').toLowerCase()] = true; });
        extractDomFrontpageStories().forEach(function (d) {
          var k = String(d.url || '').toLowerCase();
          if (k && !seen[k]) { seen[k] = true; list.unshift(d); }
        });
        allCorpusCache.articles = list;
        allCorpusCache.savedAt = Date.now();
        allCorpusCache.promise = null;
        populateUniversalFilterOptions(list);
        return list;
      })
      .catch(function (err) { allCorpusCache.promise = null; throw err; });
    return allCorpusCache.promise;
  }
  var ufOptions = { sectors: [], sources: [], tags: [], entities: [] };
  var ufController = null;
  var DATE_LABELS = { 'all': 'Any time', '1d': 'Today (24h)', '7d': 'Past 7 days', '30d': 'Past 30 days', '90d': 'Past 90 days' };
  var SORT_LABELS = { 'default': 'Ranked / Default', 'newest': 'Newest first', 'votes': 'Most upvoted', 'comments': 'Most discussed' };

  function populateUniversalFilterOptions(articles) {
    var sectors = {}, sources = {}, tags = {}, entities = {}, entityCounts = {};
    TRADER_SECTOR_RULES.forEach(function (r) { sectors[r[0]] = 0; });
    (articles || []).forEach(function (a) {
      var src = (a.source || '').trim();
      if (src) sources[src] = (sources[src] || 0) + 1;
      (a.tags || []).forEach(function (t) {
        if (['macro','opinion','technical','company','podcast','funding'].indexOf(t) < 0) {
          tags[t] = (tags[t] || 0) + 1;
        }
      });
      articleSectors(a).forEach(function (sec) {
        sectors[sec] = (sectors[sec] || 0) + 1;
      });
      (a.symbols || []).forEach(function (sym) {
        var u = String(sym).toUpperCase();
        entities[u] = companyNameBySymbol[u] ? (u + ' — ' + companyNameBySymbol[u]) : u;
        entityCounts[u] = (entityCounts[u] || 0) + 1;
      });
    });
    ufOptions.sectors = Object.keys(sectors)
      .sort(function (a, b) { return (sectors[b] - sectors[a]) || a.localeCompare(b); })
      .map(function (s) { return { value: s, label: s, count: sectors[s] }; });
    ufOptions.sources = Object.keys(sources)
      .sort(function (a, b) { return (sources[b] - sources[a]) || a.localeCompare(b); })
      .map(function (s) { return { value: s, label: s, count: sources[s] }; });
    ufOptions.tags = Object.keys(tags)
      .sort(function (a, b) { return (tags[b] - tags[a]) || a.localeCompare(b); })
      .map(function (t) { return { value: t, label: '#' + t, count: tags[t] }; });
    ufOptions.entities = Object.keys(entities)
      .sort(function (a, b) { return ((entityCounts[b] || 0) - (entityCounts[a] || 0)) || a.localeCompare(b); })
      .map(function (k) { return { value: entities[k], label: entities[k], count: entityCounts[k] || 0 }; });
    if (ufController) ufController.refreshStage();
  }
  function articleMatchesUniversalFilters(article) {
    var q = uf.q.trim().toLowerCase();
    if (q && !articleMatchesQuery(article, q)) return false;
    var cutoff = dateCutoffEpoch(uf.date);
    if (cutoff && article.time && Number(article.time) < cutoff) return false;
    if (uf.sector !== 'all') {
      var secs = articleSectors(article);
      if (secs.indexOf(uf.sector) < 0) return false;
    }
    var ent = uf.entity.trim().toLowerCase();
    if (ent) {
      var entTok = ent.split('—')[0].trim();
      var hay = [];
      (article.symbols || []).forEach(function (sym) {
        var u = String(sym).toUpperCase();
        hay.push(u.toLowerCase());
        if (companyNameBySymbol[u]) hay.push(companyNameBySymbol[u].toLowerCase());
      });
      hay.push((article.title || '').toLowerCase());
      if (hay.join(' ').indexOf(entTok) < 0 && hay.join(' ').indexOf(ent) < 0) return false;
    }
    if (uf.source !== 'all') {
      if ((article.source || '').trim() !== uf.source) return false;
    }
    if (uf.tag !== 'all') {
      if (!Array.isArray(article.tags) || article.tags.indexOf(uf.tag) < 0) return false;
    }
    return true;
  }
  function sortUniversalArticles(list) {
    var out = (list || []).slice();
    if (uf.sort === 'newest') out.sort(function (a, b) { return (Number(b.time) || 0) - (Number(a.time) || 0); });
    else if (uf.sort === 'votes') out.sort(function (a, b) { return (Number(b.score) || 1) - (Number(a.score) || 1) || (Number(b.time) || 0) - (Number(a.time) || 0); });
    else if (uf.sort === 'comments') out.sort(function (a, b) { return (Number(b.comments) || 0) - (Number(a.comments) || 0) || (Number(b.score) || 1) - (Number(a.score) || 1); });
    return out;
  }
  function getTraderFilterDimensions() {
    var entDisp = uf.entity.trim() ? uf.entity.trim().split('—')[0].trim() : '';
    return [
      {
        id: 'sector', label: 'Sector', tokenLabel: 'Sector', emptyLabel: 'All sectors',
        value: uf.sector, defaultValue: 'all', showCountInRoot: true,
        placeholder: 'Filter sectors…', options: ufOptions.sectors
      },
      {
        id: 'date', label: 'Date', tokenLabel: 'Date', emptyLabel: 'Any time',
        value: uf.date, defaultValue: 'all', displayValue: DATE_LABELS[uf.date] || uf.date,
        tokenDisplay: uf.date === '1d' ? 'Today' : uf.date,
        options: [
          { value: '1d', label: 'Today (24h)' },
          { value: '7d', label: 'Past 7 days' },
          { value: '30d', label: 'Past 30 days' },
          { value: '90d', label: 'Past 90 days' }
        ]
      },
      {
        id: 'entity', label: 'Company / Ticker', tokenLabel: 'Company', emptyLabel: 'Any company',
        value: uf.entity, defaultValue: '', displayValue: entDisp, tokenDisplay: entDisp,
        freeText: true, placeholder: 'Type ticker or company (e.g. NVDA, Apple)…',
        options: ufOptions.entities
      },
      {
        id: 'source', label: 'Source', tokenLabel: 'Source', emptyLabel: 'All sources',
        value: uf.source, defaultValue: 'all', showCountInRoot: true,
        placeholder: 'Filter sources…', options: ufOptions.sources
      },
      {
        id: 'tag', label: 'Topic Tag', tokenLabel: 'Tag', tokenPrefix: '', emptyLabel: 'All tags',
        value: uf.tag, defaultValue: 'all', showCountInRoot: true, compactOptions: true,
        displayValue: uf.tag !== 'all' ? ('#' + uf.tag) : 'All tags',
        tokenDisplay: '#' + uf.tag,
        placeholder: 'Filter tags…', options: ufOptions.tags
      },
      {
        id: 'type', label: 'Content', tokenLabel: 'Board', emptyLabel: 'All content',
        value: state.feedMode, defaultValue: 'all', omitToken: true,
        displayValue: (BOARD_META[state.feedMode] && BOARD_META[state.feedMode].label) || 'All content',
        options: [
          { value: 'all', label: 'All content' },
          { value: 'macro', label: 'Macro' },
          { value: 'opinions', label: 'Opinions' },
          { value: 'technical', label: 'Technical' },
          { value: 'company', label: 'Company' },
          { value: 'podcasts', label: 'Podcasts' }
        ]
      },
      {
        id: 'sort', label: 'Sort', tokenLabel: 'Sort', emptyLabel: 'Ranked / Default',
        value: uf.sort, defaultValue: 'default', omitToken: uf.sort === 'newest',
        displayValue: SORT_LABELS[uf.sort] || uf.sort,
        options: [
          { value: 'default', label: 'Ranked / Default' },
          { value: 'newest', label: 'Newest first' },
          { value: 'votes', label: 'Most upvoted' },
          { value: 'comments', label: 'Most discussed' }
        ]
      }
    ];
  }
  function syncUniversalFilterChrome(matchCount) {
    if (ufController) ufController.sync(matchCount, 'stories');
    var newBtn = el('uf-sort-new');
    if (newBtn) {
      var isNew = uf.sort === 'newest';
      newBtn.classList.toggle('is-active', isNew);
      newBtn.setAttribute('aria-pressed', isNew ? 'true' : 'false');
    }
  }
  var TN_BOARD_PER_PAGE = 40;
  function createClientPaginationNav(total, page, perPage, onPage) {
    var pages = Math.max(1, Math.ceil(total / perPage));
    if (pages <= 1) return null;
    var cur = Math.min(pages, Math.max(1, page || 1));
    var start = (cur - 1) * perPage + 1;
    var stop = Math.min(total, cur * perPage);
    var nums = [];
    if (pages <= 7) {
      for (var i = 1; i <= pages; i++) nums.push(i);
    } else {
      var pts = [1, 2, cur - 1, cur, cur + 1, pages - 1, pages].filter(function (n, idx, arr) {
        return n >= 1 && n <= pages && arr.indexOf(n) === idx;
      }).sort(function (a, b) { return a - b; });
      for (var j = 0; j < pts.length; j++) {
        if (j > 0 && pts[j] - pts[j - 1] > 1) nums.push('gap');
        nums.push(pts[j]);
      }
    }
    var prevSvg = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>';
    var nextSvg = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>';
    var nav = document.createElement('nav');
    nav.className = 'feed-pagination';
    nav.setAttribute('aria-label', 'Board pagination');
    var controls = document.createElement('div');
    controls.className = 'feed-pag-controls';
    function addBtn(html, targetPage, cls, disabled, active) {
      var node = document.createElement(disabled || active ? 'span' : 'button');
      if (!disabled && !active) {
        node.type = 'button';
        node.addEventListener('click', function () {
          state.boardPage = targetPage;
          syncUrlState('push');
          onPage();
          var intro = el('feed-intro');
          if (intro && intro.scrollIntoView) intro.scrollIntoView({ behavior: 'smooth', block: 'start' });
          else window.scrollTo({ top: 0, behavior: 'smooth' });
        });
      }
      node.className = 'feed-pag-btn ' + cls + (disabled ? ' is-disabled' : '') + (active ? ' is-active' : '');
      if (disabled) node.setAttribute('aria-disabled', 'true');
      if (active) node.setAttribute('aria-current', 'page');
      node.innerHTML = html;
      controls.appendChild(node);
    }
    addBtn(prevSvg + '<span>Prev</span>', cur - 1, 'is-nav', cur <= 1, false);
    nums.forEach(function (tok) {
      if (tok === 'gap') {
        var gap = document.createElement('span');
        gap.className = 'feed-pag-gap';
        gap.setAttribute('aria-hidden', 'true');
        gap.textContent = '…';
        controls.appendChild(gap);
      } else {
        addBtn(String(tok), tok, 'is-page', false, tok === cur);
      }
    });
    addBtn('<span>Next</span>' + nextSvg, cur + 1, 'is-nav', cur >= pages, false);
    var meta = document.createElement('span');
    meta.className = 'feed-pag-meta';
    meta.textContent = start + '–' + stop + ' of ' + total;
    nav.appendChild(controls);
    nav.appendChild(meta);
    return nav;
  }
  function renderUniversalFilteredAll() {
    var panel = el('company-articles'), box = el('bigbox'); if (!panel || !box) return;
    if (!hasAnyUniversalFilter()) {
      box.classList.remove('is-company-filtered');
      updateFeedModeUI();
      syncUniversalFilterChrome();
      return;
    }
    box.classList.add('is-company-filtered');
    if (!allCorpusCache.articles) {
      panel.innerHTML = '<div class="company-articles-loading">Searching all stories…</div>';
      ensureAllCorpus(false).then(function () { if (state.feedMode === 'all') renderUniversalFilteredAll(); }).catch(function () {});
      return;
    }
    var filtered = sortUniversalArticles(allCorpusCache.articles.filter(articleMatchesUniversalFilters));
    var totalPages = Math.max(1, Math.ceil(filtered.length / TN_BOARD_PER_PAGE));
    if (state.boardPage > totalPages) state.boardPage = totalPages;
    if (state.boardPage < 1) state.boardPage = 1;
    panel.innerHTML = '';
    var head = document.createElement('div'); head.className = 'company-articles-head';
    var onlyNewest = uf.sort === 'newest' && !uf.q.trim() && uf.date === 'all' && uf.sector === 'all' && !uf.entity.trim() && uf.source === 'all' && uf.tag === 'all';
    var h2 = document.createElement('h2'); h2.textContent = (onlyNewest ? 'Newest stories (' : 'Filtered stories (') + filtered.length + ')';
    head.appendChild(h2);
    panel.appendChild(head);
    if (!filtered.length) {
      var empty = document.createElement('p'); empty.className = 'company-articles-note';
      empty.textContent = 'No stories match these filters. Try widening the date range or resetting a filter.';
      panel.appendChild(empty);
    } else {
      var slice = filtered.slice((state.boardPage - 1) * TN_BOARD_PER_PAGE, state.boardPage * TN_BOARD_PER_PAGE);
      var adAt = slice.length >= 5 ? 4 : (slice.length >= 3 ? 2 : -1);
      slice.forEach(function (a, idx) {
        panel.appendChild(renderArticleRow(a, true));
        if (idx === adAt && typeof window.createSmallDocsInlineSlotHtml === 'function') {
          var adHolder = document.createElement('div');
          adHolder.innerHTML = window.createSmallDocsInlineSlotHtml('trader', 0);
          if (adHolder.firstElementChild) panel.appendChild(adHolder.firstElementChild);
        }
      });
      var pagNav = createClientPaginationNav(filtered.length, state.boardPage, TN_BOARD_PER_PAGE, renderUniversalFilteredAll);
      if (pagNav) panel.appendChild(pagNav);
      applyVisitedClasses(panel);
      if (typeof window.mountSmallDocsAds === 'function') window.mountSmallDocsAds(panel);
    }
    updateFeedModeUI(filtered.length + ' matching ' + (filtered.length === 1 ? 'story' : 'stories'));
    syncUniversalFilterChrome(filtered.length);
  }
  function applyUniversalFiltersToCurrentBoard() {
    state.boardPage = 1;
    syncUniversalFilterChrome();
    if (state.feedMode === 'all') renderUniversalFilteredAll();
    else if (state.feedMode === 'company') {
      if (companyBatch.data) renderAllCompanyArticles(companyBatch.data);
      else showAllCompanyArticles();
    } else if (BOARD_META[state.feedMode] && BOARD_META[state.feedMode].only) {
      if (categoryCache[state.feedMode]) renderCategoryBoard(state.feedMode, categoryCache[state.feedMode]);
      else showCategoryBoard(state.feedMode);
    }
  }
  function resetUniversalFilters() {
    uf.q = ''; uf.date = 'all'; uf.sector = 'all'; uf.entity = ''; uf.source = 'all'; uf.tag = 'all'; uf.sort = 'default';
    var searchEl = el('uf-search'); if (searchEl) searchEl.value = '';
    applyUniversalFiltersToCurrentBoard();
  }
  function bindUniversalFilterBar() {
    if (typeof window.createNativeFilterController === 'function') {
      ufController = window.createNativeFilterController({
        getDimensions: getTraderFilterDimensions,
        isOpen: function () { return uf.open; },
        setOpen: function (v) { uf.open = !!v; },
        onBeforeOpen: function () {
          if (!allCorpusCache.articles) ensureAllCorpus(false).catch(function () {});
        },
        setSearchValue: function (v) {
          uf.q = v || '';
          applyUniversalFiltersToCurrentBoard();
        },
        onSelect: function (dimId, val) {
          if (dimId === 'type') {
            if (val === 'all') showGeneralArticles();
            else if (val === 'company') showAllCompanyArticles();
            else showCategoryBoard(val);
            return;
          }
          if (dimId === 'date') uf.date = val;
          else if (dimId === 'sector') uf.sector = val;
          else if (dimId === 'entity') uf.entity = val;
          else if (dimId === 'source') uf.source = val;
          else if (dimId === 'tag') uf.tag = val;
          else if (dimId === 'sort') uf.sort = val;
          applyUniversalFiltersToCurrentBoard();
        },
        onReset: resetUniversalFilters
      });
    }
    var sortNewBtn = el('uf-sort-new');
    if (sortNewBtn) {
      sortNewBtn.addEventListener('click', function () {
        uf.sort = (uf.sort === 'newest') ? 'default' : 'newest';
        applyUniversalFiltersToCurrentBoard();
      });
    }
    document.addEventListener('click', function (ev) {
      var tagBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-tag]') : null;
      if (tagBtn) {
        var t = tagBtn.getAttribute('data-uf-tag') || '';
        uf.tag = (uf.tag === t) ? 'all' : t;
        applyUniversalFiltersToCurrentBoard();
        return;
      }
      var srcBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-source]') : null;
      if (srcBtn) {
        var s = srcBtn.getAttribute('data-uf-source') || '';
        uf.source = (uf.source === s) ? 'all' : s;
        applyUniversalFiltersToCurrentBoard();
        return;
      }
      var boardBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-board]') : null;
      if (boardBtn) {
        var b = boardBtn.getAttribute('data-uf-board');
        if (b === 'all') showGeneralArticles();
        else if (b === 'company') showAllCompanyArticles();
        else if (BOARD_META[b]) showCategoryBoard(b);
      }
    });
  }

  function updateFeedModeUI(customStatus) {
    var status = el('feed-mode-status');
    var selectedCompany = state.entity && state.entity.type === 'company' ? state.entity : null;
    ['all', 'macro', 'opinions', 'technical', 'company', 'podcasts'].forEach(function (mode) {
      var btn = el('feed-mode-' + mode);
      if (!btn) return;
      var active = state.feedMode === mode;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      if (mode === 'company') {
        btn.textContent = (active && state.companyScope === 'selected' && selectedCompany) ? 'Company · ' + selectedCompany.symbol : 'Company';
      }
    });
    if (status) {
      if (customStatus) status.textContent = customStatus;
      else if (state.feedMode === 'company' && state.companyScope === 'selected' && selectedCompany) {
        status.textContent = (selectedCompany.companyName || selectedCompany.name) + ' (' + selectedCompany.symbol + ')';
      } else {
        status.textContent = (BOARD_META[state.feedMode] && BOARD_META[state.feedMode].status) || 'All deep market coverage';
      }
    }
    var layout = document.querySelector('.trader-layout');
    if (layout) {
      var color = state.feedMode === 'company' && state.companyScope === 'selected' && selectedCompany && window.FINANCE_COMPANY_COLORS && window.FINANCE_COMPANY_COLORS[selectedCompany.symbol];
      layout.classList.toggle('has-company-theme', !!color);
      if (color) layout.style.setProperty('--company-accent', color);
      else layout.style.removeProperty('--company-accent');
    }
  }
  function selectSymbolFromFeed(symbol) {
    var match = findCompanyAcrossMarkets(symbol);
    if (match) {
      openCompanyDetail({ticker:match.company[0], name:match.company[1], quote:{}}, {market:match.market, syncFeed:true, prevLevel:'companies'});
      return;
    }
    openCompanyDetail({ticker:symbol, name:symbol, quote:{}}, {syncFeed:true, prevLevel:'indexes'});
  }
  function scrollToCompanyGroup(symbol) {
    var upper = String(symbol || '').toUpperCase();
    var target = document.querySelector('.company-group[data-symbol="' + upper.replace(/"/g, '') + '"]');
    openChartWithoutChangingFeed(symbol);
    if (target) {
      target.scrollIntoView({behavior:'smooth', block:'start'});
      target.classList.remove('is-highlighted');
      void target.offsetWidth;
      target.classList.add('is-highlighted');
    }
  }
  function isCompactViewport() {
    return !!(window.matchMedia && window.matchMedia('(max-width: 1099px)').matches);
  }
  function syncActiveChartGroups() {
    var activeSym = (state.entity && state.entity.type === 'company') ? String(state.entity.symbol || '').toUpperCase() : '';
    document.querySelectorAll('.company-group').forEach(function (sec) {
      var match = !!activeSym && sec.dataset.symbol === activeSym;
      sec.classList.toggle('is-active-chart', match);
      var btn = sec.querySelector('.company-group-chart-btn');
      if (btn && !sec.querySelector('.company-inline-chart:not(.noshow)')) {
        btn.textContent = (!isCompactViewport() && match) ? 'Chart open ✓' : 'Chart →';
      }
    });
  }
  function openChartWithoutChangingFeed(symbol) {
    if (!isCompactViewport()) setCollapsed(false, false);
    var match = findCompanyAcrossMarkets(symbol);
    if (match) openCompanyDetail({ticker:match.company[0], name:match.company[1], quote:{}}, {market:match.market, syncFeed:false, prevLevel:'companies'});
    else openCompanyDetail({ticker:symbol, name:symbol, quote:{}}, {syncFeed:false, prevLevel:'indexes'});
    syncActiveChartGroups();
  }
  function renderInlineChartSvg(container, points, label, extendedOnly) {
    points = clean(points);
    if (points.length < 2) {
      container.innerHTML = '<div class="company-inline-empty">No chart history cached yet for this range.</div>';
      return;
    }
    var w = 340, h = 112, left = 4, right = 4, top = 8, bottom = 8;
    var values = points.map(function (p) { return p.close; });
    var lo = Math.min.apply(null, values), hi = Math.max.apply(null, values), span = hi - lo || Math.max(Math.abs(hi) * 0.01, 1);
    var coords = points.map(function (p, i) {
      return [left + i / (points.length - 1) * (w - left - right), h - bottom - (p.close - lo) / span * (h - top - bottom)];
    });
    var line = coords.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
    var area = line + ' ' + coords[coords.length - 1][0].toFixed(1) + ',' + (h - bottom) + ' ' + coords[0][0].toFixed(1) + ',' + (h - bottom);
    var move = stats(points).move;
    var color = extendedOnly ? '#8b7b6c' : move < 0 ? '#b54236' : '#2f7a44';
    var gid = 'ic-' + String(label || 'x').replace(/[^a-zA-Z0-9_-]/g, '_') + '-' + Math.floor(Math.random() * 10000);
    container.innerHTML = '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" class="company-inline-svg" role="img" aria-label="' + String(label || '').replace(/"/g, '') + ' chart">' +
      '<defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="' + color + '" stop-opacity="0.22"/><stop offset="100%" stop-color="' + color + '" stop-opacity="0.01"/></linearGradient></defs>' +
      '<polygon points="' + area + '" fill="url(#' + gid + ')" />' +
      '<polyline points="' + line + '" fill="none" stroke="' + color + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />' +
      '</svg>';
  }
  function toggleInlineGroupChart(section, group, chartBtn) {
    var existing = section.querySelector('.company-inline-chart');
    if (existing) {
      var hiding = !existing.classList.contains('noshow');
      existing.classList.toggle('noshow', hiding);
      chartBtn.textContent = hiding ? 'Chart →' : 'Hide chart ▴';
      return;
    }
    var drawer = document.createElement('div'); drawer.className = 'company-inline-chart';
    var top = document.createElement('div'); top.className = 'company-inline-head';
    var reading = document.createElement('div'); reading.className = 'company-inline-reading';
    var priceEl = document.createElement('span'); priceEl.className = 'company-inline-price'; priceEl.textContent = 'Loading…';
    var changeEl = document.createElement('span'); changeEl.className = 'company-inline-change';
    reading.appendChild(priceEl); reading.appendChild(changeEl);
    var rangeBar = document.createElement('div'); rangeBar.className = 'company-inline-ranges';
    var currentRange = state.range || '1d';
    var svgBox = document.createElement('div'); svgBox.className = 'company-inline-canvas';
    svgBox.innerHTML = '<div class="company-inline-empty">Loading chart…</div>';
    var metrics = document.createElement('div'); metrics.className = 'company-inline-metrics';
    var reqToken = 0;

    function loadInlineRange(r) {
      currentRange = r;
      rangeBar.querySelectorAll('button').forEach(function (b) { b.classList.toggle('is-selected', b.dataset.range === r); });
      svgBox.innerHTML = '<div class="company-inline-empty">Loading ' + ranges[r] + ' chart…</div>';
      var t = ++reqToken;
      getFeed(group.symbol, r).then(function (record) {
        if (t !== reqToken) return;
        var plotted = chartPoints(record), s = stats(plotted.points);
        var val = finite(record && record.price) ? record.price : s.last;
        var mv = record && (r === '1d' ? record.dayChangePct : record.periodChangePct);
        priceEl.textContent = number(val) + (record && record.currency ? ' ' + record.currency : '');
        changeEl.textContent = percent(mv); changeClass(changeEl, mv);
        renderInlineChartSvg(svgBox, plotted.points, group.name, plotted.extendedOnly);
        metrics.innerHTML = '';
        [['Cap', marketCap(record || {})], ['P/E', peRatio(record || {})], ['Yield', dividendYield(record || {})]].forEach(function (pair) {
          var item = document.createElement('span'); item.className = 'company-inline-metric';
          item.textContent = pair[0] + ' ';
          var strong = document.createElement('strong'); strong.textContent = pair[1];
          item.appendChild(strong); metrics.appendChild(item);
        });
      }).catch(function () {
        if (t === reqToken) svgBox.innerHTML = '<div class="company-inline-empty">Chart temporarily unavailable.</div>';
      });
    }

    ['1d', '5d', '1mo', '6mo', '1y'].forEach(function (r) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'market-range' + (r === currentRange ? ' is-selected' : '');
      b.dataset.range = r; b.textContent = ranges[r];
      b.addEventListener('click', function () { loadInlineRange(r); });
      rangeBar.appendChild(b);
    });
    top.appendChild(reading); top.appendChild(rangeBar);
    drawer.appendChild(top); drawer.appendChild(svgBox); drawer.appendChild(metrics);
    var storiesBox = section.querySelector('.company-group-stories');
    section.insertBefore(drawer, storiesBox);
    chartBtn.textContent = 'Hide chart ▴';
    loadInlineRange(currentRange);
  }
  function handleGroupChartAction(section, group, chartBtn) {
    openChartWithoutChangingFeed(group.symbol);
    if (isCompactViewport()) {
      toggleInlineGroupChart(section, group, chartBtn);
    }
  }
  var companyNameBySymbol = {};
  var companyMetaBySymbol = {};
  markets.forEach(function (market) {
    (market.constituents || []).forEach(function (c) {
      if (c && c[0]) {
        var key = String(c[0]).toUpperCase();
        if (!companyNameBySymbol[key]) companyNameBySymbol[key] = c[1] || c[0];
        if (!companyMetaBySymbol[key]) {
          companyMetaBySymbol[key] = {
            symbol: c[0],
            name: c[1] || c[0],
            marketKey: market.key,
            marketName: market.display || market.name,
            region: market.region === 'Asia-Pacific' ? 'Asia' : (market.region || 'Other')
          };
        }
      }
    });
  });
  var companyBatch = { data:null, promise:null, savedAt:0 };
  var companySearchQuery = '';
  var companyRegionFilter = 'all';
  var companySortMode = 'recent';
  function makeCompanyLogo(symbol, name, sizeClass) {
    var box = document.createElement('span');
    box.className = 'company-logo-box ' + (sizeClass || 'is-md');
    box.setAttribute('aria-hidden', 'true');
    box.textContent = (name || symbol || '?').charAt(0).toUpperCase();
    var info = window.FINANCE_COMPANY_INFO ? window.FINANCE_COMPANY_INFO(symbol, name, (companyMetaBySymbol[String(symbol).toUpperCase()] || {}).marketName) : null;
    if (info && info.iconUrl) {
      var img = document.createElement('img');
      img.src = info.iconUrl; img.alt = ''; img.loading = 'lazy'; img.referrerPolicy = 'no-referrer';
      img.onerror = function () { this.style.display = 'none'; };
      box.appendChild(img);
    }
    return box;
  }
  function extractCompanyCounts(payload, entries) {
    var raw = (payload && (payload.symbolCounts || payload.symbolcounts)) || null;
    var counts = {};
    if (raw && typeof raw === 'object' && Object.keys(raw).length) {
      Object.keys(raw).forEach(function (k) {
        var n = Number(raw[k]);
        if (n > 0) counts[String(k).toUpperCase()] = n;
      });
    }
    if (!Object.keys(counts).length) {
      (entries || []).forEach(function (article) {
        (article.symbols || []).forEach(function (sym) {
          var key = String(sym).toUpperCase();
          counts[key] = (counts[key] || 0) + 1;
        });
      });
    }
    return counts;
  }
  function ensureCompanyBatch(force) {
    if (!force && companyBatch.data && (Date.now() - companyBatch.savedAt) < 300000) {
      return Promise.resolve(companyBatch.data);
    }
    if (companyBatch.promise) return companyBatch.promise;
    var req = fetch('/articles.json?only=company&limit=500', {credentials:'same-origin'})
      .then(function (r) { if (!r.ok) throw Error(String(r.status)); return r.json(); })
      .then(function (payload) {
        var entries = Array.isArray(payload.articles) ? payload.articles : [];
        var counts = extractCompanyCounts(payload, entries);
        var total = Number(payload.companyTotal || payload.companytotal) || entries.length;
        var normalized = { articles:entries, counts:counts, total:total };
        companyBatch = { data:normalized, promise:null, savedAt:Date.now() };
        return normalized;
      })
      .catch(function (err) {
        companyBatch.promise = null;
        throw err;
      });
    companyBatch.promise = req;
    return req;
  }
  var LUCIDE_TRIANGLE_SVG = '<svg class="feed-stub-ico" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13.73 4a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/></svg>';
  var TRADER_VOTE_STORE_KEY = 'trader-news.anon-votes.v1';
  var TRADER_URL_VOTE_KEY = 'trader-news.url-votes.v1';
  function readVoteMap(key) {
    try {
      var raw = JSON.parse(localStorage.getItem(key) || '{}');
      return raw && typeof raw === 'object' ? raw : {};
    } catch (_) { return {}; }
  }
  function writeVoteMap(key, map) {
    try { localStorage.setItem(key, JSON.stringify(map)); } catch (_) {}
  }
  function formatCommentCount(n) {
    n = Number(n) || 0;
    if (n <= 0) return 'comments';
    return n === 1 ? '1 comment' : (n + ' comments');
  }
  function formatShortDate(epochSec) {
    if (!epochSec) return '';
    var diffSec = Math.max(0, Math.floor(Date.now() / 1000) - Number(epochSec));
    if (diffSec < 3600) return Math.max(1, Math.floor(diffSec / 60)) + 'm';
    if (diffSec < 86400) return Math.floor(diffSec / 3600) + 'h';
    var days = Math.floor(diffSec / 86400);
    if (days < 14) return days + 'd';
    if (days < 60) return Math.floor(days / 7) + 'w';
    if (days < 365) return Math.floor(days / 30) + 'mo';
    return Math.floor(days / 365) + 'y';
  }
  function createUniversalVoteStub(article, onStoryLinked) {
    var urlKey = String(article.url || '').toLowerCase();
    var idMap = readVoteMap(TRADER_VOTE_STORE_KEY);
    var urlMap = readVoteMap(TRADER_URL_VOTE_KEY);
    var storyId = article.id || (urlMap[urlKey] && urlMap[urlKey].id) || null;
    var isVoted = article.voted === true || (storyId && !!idMap[String(storyId)]) || !!(urlMap[urlKey] && urlMap[urlKey].voted);
    var score = Number.isFinite(Number(article.score)) ? Number(article.score) : 1;
    if (urlMap[urlKey] && typeof urlMap[urlKey].score === 'number' && urlMap[urlKey].score > score) {
      score = urlMap[urlKey].score;
    }

    var stub = document.createElement('button');
    stub.type = 'button';
    stub.className = 'vote-btn feed-stub' + (isVoted ? ' is-voted' : '');
    stub.title = isVoted ? 'Remove upvote' : 'Upvote';
    stub.setAttribute('aria-label', isVoted ? 'Remove upvote' : 'Upvote');
    stub.innerHTML = LUCIDE_TRIANGLE_SVG + '<span class="score feed-vote-count">' + score + '</span>';

    stub.addEventListener('click', function () {
      var curVoted = stub.classList.contains('is-voted');
      var how = curVoted ? 'un' : 'up';
      var countEl = stub.querySelector('.feed-vote-count');
      var curScore = parseInt(countEl.textContent, 10);
      if (isNaN(curScore)) curScore = 1;
      var nextScore = Math.max(0, curScore + (how === 'up' ? 1 : -1));
      stub.classList.toggle('is-voted', how === 'up');
      stub.title = how === 'up' ? 'Remove upvote' : 'Upvote';
      countEl.textContent = String(nextScore);

      var reqUrl = storyId
        ? ('/vote?id=' + encodeURIComponent(storyId) + '&how=' + how + '&js=t')
        : ('/vote-url?url=' + encodeURIComponent(article.url || '') +
           '&title=' + encodeURIComponent(article.title || '') +
           '&source=' + encodeURIComponent(article.source || '') +
           '&symbols=' + encodeURIComponent((article.symbols || []).join(',')) +
           '&tags=' + encodeURIComponent((article.tags || []).join(',')) +
           '&how=' + how);

      fetch(reqUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'js=t'
      })
        .then(function (r) { return r.ok ? r.json().catch(function () { return null; }) : null; })
        .then(function (data) {
          if (data && data.ok) {
            if (data.id) {
              storyId = data.id;
              article.id = data.id;
              if (onStoryLinked) onStoryLinked(data.id);
            }
            if (typeof data.score === 'number') {
              countEl.textContent = String(data.score);
              article.score = data.score;
              nextScore = data.score;
            }
            article.voted = how === 'up';
            var uMap = readVoteMap(TRADER_URL_VOTE_KEY);
            if (how === 'up') uMap[urlKey] = { voted: true, id: storyId, score: nextScore, at: Date.now() };
            else delete uMap[urlKey];
            writeVoteMap(TRADER_URL_VOTE_KEY, uMap);
            if (storyId) {
              var iMap = readVoteMap(TRADER_VOTE_STORE_KEY);
              if (how === 'up') iMap[String(storyId)] = { voted: true, score: nextScore, at: Date.now() };
              else delete iMap[String(storyId)];
              writeVoteMap(TRADER_VOTE_STORE_KEY, iMap);
            }
          }
        })
        .catch(function () {});
    });
    return stub;
  }

  function renderArticleRow(article, showTickers) {
    var row = document.createElement('article');
    row.className = 'feed-card is-company-article';
    var inner = document.createElement('div');
    inner.className = 'feed-card-inner';

    var host = hostname(article.url);
    var syms = Array.isArray(article.symbols) ? article.symbols.filter(Boolean) : [];
    var tags = Array.isArray(article.tags) ? article.tags.filter(Boolean) : [];
    var cleanSrc = article.source && host && article.source.toLowerCase() === host.toLowerCase() ? '' : (article.source || '');
    var topicTags = tags.filter(function (t) { return ['macro','opinion','technical','company','podcast','funding'].indexOf(t) < 0; }).slice(0, 2);
    var topicTag = topicTags[0] || '';

    // Zone 2: Separated pill/text metadata column
    var metaCol = document.createElement('div');
    metaCol.className = 'feed-meta-col';
    var isPodcast = tags.indexOf('podcast') >= 0;
    var isTechnical = tags.indexOf('technical') >= 0;
    var isOpinion = tags.indexOf('opinion') >= 0;
    var isMacro = tags.indexOf('macro') >= 0;
    var srcAsPill = !isPodcast && !isTechnical && !isOpinion && !syms.length && !isMacro && !!cleanSrc;

    if (isPodcast) {
      var pPill = document.createElement('button');
      pPill.type = 'button'; pPill.className = 'feed-pill is-podcast is-clickable'; pPill.dataset.ufBoard = 'podcasts';
      pPill.textContent = 'Podcast';
      metaCol.appendChild(pPill);
    } else if (isTechnical) {
      var tPill = document.createElement('button');
      tPill.type = 'button'; tPill.className = 'feed-pill is-technical is-clickable'; tPill.dataset.ufBoard = 'technical';
      tPill.textContent = 'Technical';
      metaCol.appendChild(tPill);
    } else if (isOpinion) {
      var oPill = document.createElement('button');
      oPill.type = 'button'; oPill.className = 'feed-pill is-opinion is-clickable'; oPill.dataset.ufBoard = 'opinions';
      oPill.textContent = 'Opinion';
      metaCol.appendChild(oPill);
    } else if (syms.length && showTickers) {
      var primaryBtn = document.createElement('button');
      primaryBtn.type = 'button';
      primaryBtn.className = 'feed-pill is-ticker';
      primaryBtn.textContent = syms[0];
      primaryBtn.title = 'Open ' + syms[0] + ' in Markets';
      primaryBtn.addEventListener('click', function () { selectSymbolFromFeed(syms[0]); });
      metaCol.appendChild(primaryBtn);
    } else if (syms.length) {
      var symSpan = document.createElement('span');
      symSpan.className = 'feed-pill is-ticker';
      symSpan.textContent = syms[0];
      metaCol.appendChild(symSpan);
    } else if (isMacro) {
      var mPill = document.createElement('button');
      mPill.type = 'button'; mPill.className = 'feed-pill is-macro is-clickable'; mPill.dataset.ufBoard = 'macro';
      mPill.textContent = 'Macro';
      metaCol.appendChild(mPill);
    } else {
      var srcPill = document.createElement('button');
      srcPill.type = 'button'; srcPill.className = 'feed-pill is-source is-clickable';
      if (cleanSrc) srcPill.dataset.ufSource = cleanSrc; else srcPill.dataset.ufBoard = 'macro';
      srcPill.textContent = cleanSrc || 'Macro';
      srcPill.title = cleanSrc || 'Macro';
      metaCol.appendChild(srcPill);
    }

    var metaBot = document.createElement('div');
    metaBot.className = 'feed-meta-bot';
    if (syms.length > 1 && showTickers && !isPodcast && !isTechnical && !isOpinion) {
      var secBtn = document.createElement('button');
      secBtn.type = 'button';
      secBtn.className = 'feed-meta-sub is-ticker-link';
      secBtn.textContent = syms[1];
      secBtn.title = 'Open ' + syms[1] + ' in Markets';
      secBtn.addEventListener('click', function () { selectSymbolFromFeed(syms[1]); });
      metaBot.appendChild(secBtn);
    } else if (cleanSrc && !srcAsPill) {
      var srcSub = document.createElement('button');
      srcSub.type = 'button'; srcSub.className = 'feed-meta-sub is-clickable';
      srcSub.dataset.ufSource = cleanSrc;
      srcSub.textContent = cleanSrc;
      srcSub.title = 'Filter by ' + cleanSrc;
      metaBot.appendChild(srcSub);
    } else if (topicTag) {
      var tagSub = document.createElement('button');
      tagSub.type = 'button'; tagSub.className = 'feed-meta-sub is-clickable';
      tagSub.dataset.ufTag = topicTag;
      tagSub.textContent = topicTag;
      tagSub.title = 'Filter by #' + topicTag;
      metaBot.appendChild(tagSub);
    } else if (!srcAsPill) {
      var subSpan = document.createElement('span');
      subSpan.className = 'feed-meta-sub';
      subSpan.textContent = syms.length ? 'Equity' : 'Markets';
      metaBot.appendChild(subSpan);
    }
    var ageStr = formatShortDate(article.time);
    if (ageStr) {
      var ageEl = document.createElement('span');
      ageEl.className = 'feed-meta-age';
      ageEl.textContent = ageStr;
      if (article.time) ageEl.title = new Date(Number(article.time) * 1000).toLocaleString();
      metaBot.appendChild(ageEl);
    }
    metaCol.appendChild(metaBot);

    // Zone 2: Razor-straight Headline + Compact Footer (with inline 14px favicon)
    var body = document.createElement('div');
    body.className = 'feed-body';

    var fav = document.createElement('span');
    fav.className = 'feed-fav';
    fav.setAttribute('aria-hidden', 'true');
    var fb = document.createElement('span');
    fb.className = 'feed-fav-fb';
    fb.textContent = (host ? host.charAt(0) : (syms[0] ? syms[0].charAt(0) : 'T')).toUpperCase();
    fav.appendChild(fb);
    if (host) {
      var img = document.createElement('img');
      img.src = 'https://www.google.com/s2/favicons?domain=' + encodeURIComponent(host) + '&sz=64';
      img.alt = '';
      img.loading = 'lazy';
      img.referrerPolicy = 'no-referrer';
      img.onerror = function () { this.style.display = 'none'; };
      fav.appendChild(img);
    }

    var content = document.createElement('div');
    content.className = 'feed-content';
    var headline = document.createElement('div');
    headline.className = 'feed-hl';
    var link = document.createElement('a');
    link.href = article.url;
    link.target = '_blank';
    link.rel = 'noopener';
    var dispTitle = String(article.title || '');
    var rawBroadcaster = String(article.source || '').replace(/\s*\((?:youtube|apple(?:\s+podcasts)?|spotify|podcast|video|audio)\)\s*$/i, '').trim();
    var isPodOrGeneric = (article.category === 'podcast') || /^(?:youtube\.com|youtu\.be|podcasts\.apple\.com|open\.spotify\.com|spotify\.com|overcast\.fm|pocketcasts\.com|transistor\.fm|simplecast\.com|megaphone\.fm|omny\.fm|anchor\.fm|vimeo\.com|medium\.com|substack\.com)$/i.test(host || '');
    if (isPodOrGeneric && rawBroadcaster && !/^(?:podcast|podcasts|episode|video|youtube|apple podcasts|spotify|substack|medium|trader news)$/i.test(rawBroadcaster)) {
      var tl0 = dispTitle.toLowerCase(), sl0 = rawBroadcaster.toLowerCase(), fw0 = sl0.split(/\s+/)[0] || '';
      if (tl0.indexOf(sl0) < 0 && !(fw0.length >= 5 && tl0.indexOf(fw0) === 0)) {
        dispTitle = rawBroadcaster + ': ' + dispTitle;
      }
    }
    link.textContent = dispTitle;
    if (loadVisitedUrls()[normVisitedUrl(article.url)]) decorateVisitedLink(link);
    headline.appendChild(link);

    var foot = document.createElement('div');
    foot.className = 'feed-foot';
    foot.appendChild(fav);
    if (host) {
      var domSpan = document.createElement('span');
      domSpan.className = 'feed-foot-domain';
      domSpan.textContent = host;
      foot.appendChild(domSpan);
    }
    var commentsLinkEl = null;
    function attachCommentsLink(idVal) {
      if (commentsLinkEl || !idVal) return;
      if (host) {
        var dot = document.createElement('span');
        dot.className = 'feed-dot';
        dot.textContent = ' · ';
        foot.appendChild(dot);
      }
      commentsLinkEl = document.createElement('a');
      commentsLinkEl.className = 'feed-foot-link';
      commentsLinkEl.href = '/item?id=' + encodeURIComponent(idVal);
      commentsLinkEl.textContent = formatCommentCount(article.comments);
      foot.appendChild(commentsLinkEl);
    }
    if (article.id) attachCommentsLink(article.id);
    var explainerUrl = article.explainerurl || article.explainerUrl || article.explainer_url || '';
    if (explainerUrl && /^https?:\/\//i.test(explainerUrl)) {
      var exHref = explainerUrl;
      try {
        var exU = new URL(explainerUrl);
        if (!exU.searchParams.has('utm_source')) exU.searchParams.set('utm_source', 'tradernews.fyi');
        exHref = exU.toString();
      } catch (e) {}
      var exLink = document.createElement('a');
      exLink.className = 'sdoc-explainer-pill';
      exLink.href = exHref;
      exLink.target = '_blank';
      exLink.rel = 'noopener';
      exLink.title = 'Read the visual SmallDocs explainer';
      exLink.innerHTML =
        '<svg class="sdoc-explainer-ico" width="13" height="13" viewBox="0 0 32 32" fill="none" aria-hidden="true">' +
        '<rect x="2" y="2" width="28" height="28" rx="7" fill="currentColor" fill-opacity=".14"/>' +
        '<rect x="2" y="2" width="28" height="28" rx="7" stroke="currentColor" stroke-width="2.4"/>' +
        '<path d="M9 11h14M9 16h11M9 21h8" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>' +
        '</svg><span>SmallDocs explainer</span><span class="sdoc-explainer-ext" aria-hidden="true">↗</span>';
      foot.appendChild(exLink);
    }
    if (topicTags.length) {
      var topicWrap = document.createElement('span');
      topicWrap.className = 'feed-topic-row';
      topicTags.forEach(function (t) {
        var tb = document.createElement('button');
        tb.type = 'button';
        tb.className = 'feed-topic-pill';
        tb.dataset.ufTag = t;
        tb.title = 'Filter by #' + t;
        tb.textContent = t;
        topicWrap.appendChild(tb);
      });
      foot.appendChild(topicWrap);
    }
    if (syms.length && (isPodcast || isTechnical || isOpinion)) {
      var tDot = document.createElement('span');
      tDot.className = 'feed-dot';
      tDot.textContent = ' · ';
      foot.appendChild(tDot);
      var tBtn = document.createElement('button');
      tBtn.type = 'button';
      tBtn.className = 'feed-meta-sub is-ticker-link';
      tBtn.textContent = syms[0];
      tBtn.addEventListener('click', function () { selectSymbolFromFeed(syms[0]); });
      foot.appendChild(tBtn);
    }

    content.appendChild(headline);
    if (foot.childNodes.length) content.appendChild(foot);
    body.appendChild(content);

    // Zone 1: Compact Divider-Free Left Upvote Button -> Zone 2: Headline -> Zone 3: Right Metadata
    var voteStub = createUniversalVoteStub(article, attachCommentsLink);
    row.appendChild(voteStub);
    inner.appendChild(body);
    inner.appendChild(metaCol);
    row.appendChild(inner);
    return row;
  }
  function articleMatchesQuery(article, q) {
    if (!q) return true;
    var hay = [article.title || '', article.source || '', article.url || ''];
    (article.symbols || []).forEach(function (sym) {
      var upper = String(sym).toUpperCase();
      hay.push(upper);
      if (companyNameBySymbol[upper]) hay.push(companyNameBySymbol[upper]);
    });
    (article.tags || []).forEach(function (tag) { hay.push(tag); });
    return hay.join(' ').toLowerCase().indexOf(q) >= 0;
  }
  function renderArticles(entity, payload) {
    var panel = el('company-articles'); if (!panel) return;
    panel.innerHTML = '';
    var head = document.createElement('div'), title = document.createElement('h2'), actions = document.createElement('div');
    var info = window.FINANCE_COMPANY_INFO ? window.FINANCE_COMPANY_INFO(entity.symbol, entity.companyName || entity.name, entity.marketName) : null;
    var iconBox = document.createElement('span'), headingText = document.createElement('span');
    head.className = 'company-articles-head'; iconBox.className = 'company-articles-icon'; iconBox.setAttribute('aria-hidden', 'true');
    iconBox.textContent = (entity.companyName || entity.name || entity.symbol).charAt(0).toUpperCase();
    if (info && info.iconUrl) {
      var icon = document.createElement('img'); icon.src = info.iconUrl; icon.alt = ''; icon.width = 28; icon.height = 28;
      icon.referrerPolicy = 'no-referrer'; icon.onerror = function () { this.style.display = 'none'; }; iconBox.appendChild(icon);
    }
    headingText.textContent = (entity.companyName || entity.name) + ' (' + entity.symbol + ')';
    title.appendChild(iconBox); title.appendChild(headingText);
    actions.className = 'company-articles-actions';
    var allCompaniesBtn = document.createElement('button');
    allCompaniesBtn.type = 'button'; allCompaniesBtn.className = 'company-action-pill'; allCompaniesBtn.textContent = 'All companies';
    allCompaniesBtn.addEventListener('click', function () { showAllCompanyArticles(); });
    var reset = document.createElement('button');
    reset.type = 'button'; reset.className = 'company-action-pill'; reset.textContent = 'All stories';
    reset.addEventListener('click', function () { showGeneralArticles(); });
    actions.appendChild(allCompaniesBtn); actions.appendChild(reset);
    head.appendChild(title); head.appendChild(actions); panel.appendChild(head);
    var entries = payload && Array.isArray(payload.articles) ? payload.articles : [];
    var note = document.createElement('p'); note.className = 'company-articles-note';
    note.textContent = entries.length ? entries.length + ' company-specific article' + (entries.length === 1 ? '' : 's') : 'No company-specific articles yet for ' + entity.symbol + '.';
    panel.appendChild(note);
    entries.forEach(function (article) { panel.appendChild(renderArticleRow(article, false)); });
  }
  function renderAllCompanyArticles(batch) {
    var panel = el('company-articles'); if (!panel) return;
    panel.innerHTML = '';
    var head = document.createElement('div'), title = document.createElement('h2'), actions = document.createElement('div');
    head.className = 'company-articles-head';
    title.textContent = 'News by company';
    actions.className = 'company-articles-actions';
    var reset = document.createElement('button');
    reset.type = 'button'; reset.className = 'company-action-pill'; reset.textContent = 'Back to all stories';
    reset.addEventListener('click', function () { showGeneralArticles(); });
    actions.appendChild(reset);
    head.appendChild(title); head.appendChild(actions); panel.appendChild(head);

    var filtersBar = document.createElement('div'); filtersBar.className = 'company-filters-bar';
    var regionGroup = document.createElement('div'); regionGroup.className = 'company-filter-group';
    var sortGroup = document.createElement('div'); sortGroup.className = 'company-filter-group company-sort-group';
    filtersBar.appendChild(regionGroup); filtersBar.appendChild(sortGroup);
    panel.appendChild(filtersBar);

    var note = document.createElement('p'); note.className = 'company-articles-note';
    panel.appendChild(note);

    var listWrap = document.createElement('div'); listWrap.className = 'company-groups-list';
    panel.appendChild(listWrap);

    var entries = (batch && batch.articles) || [];

    function renderFilterControls() {
      regionGroup.innerHTML = '';
      var pins = readPins();
      var regions = [['all', 'All markets'], ['US', 'US'], ['Europe', 'Europe'], ['Asia', 'Asia']];
      if (pins.length) regions.push(['pinned', '★ Pinned (' + pins.length + ')']);
      else if (companyRegionFilter === 'pinned') companyRegionFilter = 'all';
      regions.forEach(function (pair) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'company-filter-pill' + (companyRegionFilter === pair[0] ? ' is-active' : '');
        btn.textContent = pair[1];
        btn.addEventListener('click', function () {
          companyRegionFilter = pair[0];
          renderFilterControls();
          updateFilteredView();
        });
        regionGroup.appendChild(btn);
      });

      sortGroup.innerHTML = '';
      [['recent', 'Latest'], ['count', 'Most stories'], ['alpha', 'A–Z']].forEach(function (pair) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'company-sort-pill' + (companySortMode === pair[0] ? ' is-active' : '');
        btn.textContent = pair[1];
        btn.addEventListener('click', function () {
          companySortMode = pair[0];
          renderFilterControls();
          updateFilteredView();
        });
        sortGroup.appendChild(btn);
      });
    }

    function buildGroups() {
      var pins = readPins();
      var groupMap = {};
      sortUniversalArticles(entries.filter(articleMatchesUniversalFilters)).forEach(function (article) {
        var syms = Array.isArray(article.symbols) && article.symbols.length ? article.symbols : [];
        syms.forEach(function (rawSym) {
          var sym = String(rawSym).toUpperCase();
          var meta = companyMetaBySymbol[sym] || { symbol: rawSym, name: companyNameBySymbol[sym] || rawSym, marketName: '', region: 'Other' };
          if (companyRegionFilter === 'pinned' && pins.indexOf(meta.symbol) < 0 && pins.indexOf(sym) < 0) return;
          if (companyRegionFilter !== 'all' && companyRegionFilter !== 'pinned' && meta.region !== companyRegionFilter) return;
          if (!groupMap[sym]) {
            groupMap[sym] = {
              symbol: meta.symbol,
              key: sym,
              name: meta.name,
              marketName: meta.marketName,
              region: meta.region,
              articles: [],
              latestTime: 0
            };
          }
          groupMap[sym].articles.push(article);
          if (article.time && article.time > groupMap[sym].latestTime) groupMap[sym].latestTime = article.time;
        });
      });
      var groups = Object.keys(groupMap).map(function (k) { return groupMap[k]; });
      groups.sort(function (a, b) {
        if (companySortMode === 'alpha') return a.name.localeCompare(b.name);
        if (companySortMode === 'count') return (b.articles.length - a.articles.length) || (b.latestTime - a.latestTime) || a.name.localeCompare(b.name);
        return (b.latestTime - a.latestTime) || (b.articles.length - a.articles.length) || a.name.localeCompare(b.name);
      });
      return groups;
    }

    function updateFilteredView() {
      var groups = buildGroups();
      var totalStories = groups.reduce(function (sum, g) { return sum + g.articles.length; }, 0);
      syncUniversalFilterChrome(totalStories);

      if (hasAnyUniversalFilter() || companyRegionFilter !== 'all') {
        note.textContent = groups.length
          ? 'Showing ' + totalStories + ' stor' + (totalStories === 1 ? 'y' : 'ies') + ' grouped across ' + groups.length + ' compan' + (groups.length === 1 ? 'y' : 'ies') + '.'
          : 'No matching company stories found. Try widening or clearing filters above.';
        updateFeedModeUI(groups.length + ' companies · ' + totalStories + ' stories');
      } else {
        note.textContent = groups.length
          ? 'Showing ' + totalStories + ' stories grouped across ' + groups.length + ' companies. Click any company to open its live chart and fundamentals.'
          : 'No company-specific stories yet. Select any stock in Markets to inspect its chart and coverage.';
        updateFeedModeUI(groups.length ? groups.length + ' companies · ' + totalStories + ' stories' : 'Showing company-specific stories');
      }

      listWrap.innerHTML = '';
      groups.forEach(function (group) {
        var section = document.createElement('section');
        section.className = 'company-group';
        section.dataset.symbol = group.key;
        var accent = window.FINANCE_COMPANY_COLORS && window.FINANCE_COMPANY_COLORS[group.symbol];
        if (accent) section.style.setProperty('--group-accent', accent);

        var gHead = document.createElement('div'); gHead.className = 'company-group-head';
        var identBtn = document.createElement('button'); identBtn.type = 'button'; identBtn.className = 'company-group-ident';
        identBtn.title = 'Show live chart for ' + group.name + ' (' + group.symbol + ')';
        identBtn.appendChild(makeCompanyLogo(group.symbol, group.name, 'is-lg'));
        var titles = document.createElement('span'); titles.className = 'company-group-titles';
        var nameRow = document.createElement('span'); nameRow.className = 'company-group-name-row';
        var nameEl = document.createElement('span'); nameEl.className = 'company-group-name'; nameEl.textContent = group.name;
        var symEl = document.createElement('span'); symEl.className = 'company-group-ticker'; symEl.textContent = group.symbol;
        nameRow.appendChild(nameEl); nameRow.appendChild(symEl);
        var metaRow = document.createElement('span'); metaRow.className = 'company-group-meta';
        metaRow.textContent = [group.marketName, group.articles.length + ' stor' + (group.articles.length === 1 ? 'y' : 'ies')].filter(Boolean).join(' · ');
        titles.appendChild(nameRow); titles.appendChild(metaRow);
        identBtn.appendChild(titles);

        var gActions = document.createElement('div'); gActions.className = 'company-group-actions';
        var pinBtn = document.createElement('button');
        pinBtn.type = 'button';
        var pinned = isPinned(group.symbol);
        pinBtn.className = 'company-group-pin market-row-pin' + (pinned ? ' is-pinned' : '');
        pinBtn.dataset.symbol = group.symbol;
        pinBtn.textContent = pinned ? '★' : '☆';
        pinBtn.title = pinned ? 'Unpin ' + group.symbol : 'Pin ' + group.symbol + ' to your browser';
        pinBtn.addEventListener('click', function (ev) {
          ev.stopPropagation();
          togglePin(group.symbol);
          renderFilterControls();
        });
        var chartBtn = document.createElement('button');
        chartBtn.type = 'button'; chartBtn.className = 'company-group-chart-btn';
        chartBtn.textContent = 'Chart →';
        function showChart() { handleGroupChartAction(section, group, chartBtn); }
        identBtn.addEventListener('click', showChart);
        chartBtn.addEventListener('click', showChart);
        gActions.appendChild(pinBtn); gActions.appendChild(chartBtn);

        gHead.appendChild(identBtn); gHead.appendChild(gActions);
        section.appendChild(gHead);

        var storiesBox = document.createElement('div'); storiesBox.className = 'company-group-stories';
        var maxInitial = 4;
        var visibleArticles = group.articles.slice(0, maxInitial);
        visibleArticles.forEach(function (article) { storiesBox.appendChild(renderArticleRow(article, false)); });
        section.appendChild(storiesBox);

        if (group.articles.length > maxInitial) {
          var moreBtn = document.createElement('button');
          moreBtn.type = 'button'; moreBtn.className = 'company-group-more';
          moreBtn.textContent = 'Show ' + (group.articles.length - maxInitial) + ' more stor' + (group.articles.length - maxInitial === 1 ? 'y' : 'ies') + ' ▾';
          moreBtn.addEventListener('click', function () {
            group.articles.slice(maxInitial).forEach(function (article) { storiesBox.appendChild(renderArticleRow(article, false)); });
            moreBtn.remove();
          });
          section.appendChild(moreBtn);
        }

        listWrap.appendChild(section);
      });
      syncActiveChartGroups();
    }

    renderFilterControls();
    updateFilteredView();
  }
  function showCompanyArticles(entity) {
    var panel = el('company-articles'), box = el('bigbox'); if (!panel || !box) return;
    state.feedMode = 'company'; state.companyScope = 'selected'; saveView();
    updateFeedModeUI();
    box.classList.add('is-company-filtered');
    var symUpper = String(entity.symbol || '').toUpperCase();
    if (companyBatch.data) {
      var instant = companyBatch.data.articles.filter(function (a) {
        return Array.isArray(a.symbols) && a.symbols.some(function (s) { return String(s).toUpperCase() === symUpper; });
      });
      if (instant.length) renderArticles(entity, { articles:instant });
      else panel.innerHTML = '<div class="company-articles-loading">Loading stories for ' + entity.symbol + '…</div>';
    } else {
      panel.innerHTML = '<div class="company-articles-loading">Loading stories for ' + entity.symbol + '…</div>';
    }
    var token = ++state.articleToken;
    fetch('/articles.json?symbol=' + encodeURIComponent(entity.symbol) + '&limit=100', {credentials:'same-origin'})
      .then(function (response) { if (!response.ok) throw Error(String(response.status)); return response.json(); })
      .then(function (payload) { if (token === state.articleToken) renderArticles(entity, payload); })
      .catch(function () { if (token === state.articleToken && !companyBatch.data) panel.textContent = 'Articles are temporarily unavailable.'; });
  }
  function showAllCompanyArticles(opts) {
    var panel = el('company-articles'), box = el('bigbox'); if (!panel || !box) return;
    state.feedMode = 'company'; state.companyScope = 'all'; state.boardPage = (opts && opts.page >= 1) ? opts.page : 1; saveView();
    if (!(opts && opts.skipHistory)) syncUrlState('push');
    updateFeedModeUI();
    box.classList.add('is-company-filtered');
    if (companyBatch.data) {
      renderAllCompanyArticles(companyBatch.data);
      return;
    }
    panel.innerHTML = '<div class="company-articles-loading">Loading company-specific stories…</div>';
    var token = ++state.articleToken;
    ensureCompanyBatch(false)
      .then(function (batch) { if (token === state.articleToken) renderAllCompanyArticles(batch); })
      .catch(function () { if (token === state.articleToken) panel.textContent = 'Articles are temporarily unavailable.'; });
  }
  function renderCategoryBoard(mode, articles) {
    var panel = el('company-articles'); if (!panel) return;
    var cfg = BOARD_META[mode] || BOARD_META.macro;
    panel.innerHTML = '';

    var head = document.createElement('div'); head.className = 'company-articles-head';
    var titleWrap = document.createElement('div');
    var h2 = document.createElement('h2'); h2.textContent = cfg.title;
    var sub = document.createElement('p'); sub.className = 'company-articles-note'; sub.textContent = cfg.sub;
    titleWrap.appendChild(h2); titleWrap.appendChild(sub);
    head.appendChild(titleWrap);
    panel.appendChild(head);

    var filtered = sortUniversalArticles((articles || []).filter(articleMatchesUniversalFilters));
    var totalPages = Math.max(1, Math.ceil(filtered.length / TN_BOARD_PER_PAGE));
    if (state.boardPage > totalPages) state.boardPage = totalPages;
    if (state.boardPage < 1) state.boardPage = 1;
    updateFeedModeUI(filtered.length + ' ' + cfg.label.toLowerCase() + ' ' + (filtered.length === 1 ? 'item' : 'items'));
    syncUniversalFilterChrome(filtered.length);

    if (!filtered.length) {
      var empty = document.createElement('p'); empty.className = 'company-articles-note';
      empty.textContent = articles.length ? 'No matching items for these filters. Try adjusting or clearing filters above.' : ('No ' + cfg.label.toLowerCase() + ' items queued yet — run the daily deep research pipeline to populate this board.');
      panel.appendChild(empty);
      return;
    }
    var pageSlice = filtered.slice((state.boardPage - 1) * TN_BOARD_PER_PAGE, state.boardPage * TN_BOARD_PER_PAGE);
    var adAt = pageSlice.length >= 5 ? 4 : (pageSlice.length >= 3 ? 2 : -1);
    pageSlice.forEach(function (a, idx) {
      panel.appendChild(renderArticleRow(a, true));
      if (idx === adAt && typeof window.createSmallDocsInlineSlotHtml === 'function') {
        var adHolder = document.createElement('div');
        adHolder.innerHTML = window.createSmallDocsInlineSlotHtml('trader', 0);
        if (adHolder.firstElementChild) panel.appendChild(adHolder.firstElementChild);
      }
    });
    var pagNav = createClientPaginationNav(filtered.length, state.boardPage, TN_BOARD_PER_PAGE, function () { renderCategoryBoard(mode, articles); });
    if (pagNav) panel.appendChild(pagNav);
    applyVisitedClasses(panel);
    if (typeof window.mountSmallDocsAds === 'function') window.mountSmallDocsAds(panel);
  }

  function showCategoryBoard(mode, opts) {
    var panel = el('company-articles'), box = el('bigbox'); if (!panel || !box) return;
    var cfg = BOARD_META[mode]; if (!cfg || !cfg.only) return;
    state.feedMode = mode; state.boardPage = (opts && opts.page >= 1) ? opts.page : 1; saveView();
    if (!(opts && opts.skipHistory)) syncUrlState('push');
    updateFeedModeUI('Loading ' + cfg.label.toLowerCase() + '…');
    syncUniversalFilterChrome();
    box.classList.add('is-company-filtered');
    if (categoryCache[mode]) {
      renderCategoryBoard(mode, categoryCache[mode]);
    } else {
      panel.innerHTML = '<div class="company-articles-loading">Loading ' + cfg.label.toLowerCase() + '…</div>';
    }
    var token = ++state.articleToken;
    fetch('/articles.json?only=' + encodeURIComponent(cfg.only) + '&limit=500', { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw Error(String(r.status)); return r.json(); })
      .then(function (payload) {
        if (token !== state.articleToken) return;
        var list = Array.isArray(payload.articles) ? payload.articles : [];
        categoryCache[mode] = list;
        renderCategoryBoard(mode, list);
      })
      .catch(function () {
        if (token === state.articleToken && !categoryCache[mode]) panel.textContent = 'Articles are temporarily unavailable.';
      });
  }

  function showGeneralArticles(opts) {
    state.articleToken++;
    state.feedMode = 'all'; saveView();
    if (!(opts && opts.skipHistory)) syncUrlState('push');
    if (hasAnyUniversalFilter()) {
      renderUniversalFilteredAll();
    } else {
      var box = el('bigbox'); if (box) box.classList.remove('is-company-filtered');
      updateFeedModeUI();
      syncUniversalFilterChrome();
    }
  }
  function clean(points) { return (points || []).filter(function (p) { return p && finite(p.ts) && finite(p.close); }).map(function (p) { return {ts:+p.ts, close:+p.close}; }); }
  function finite(value) { return typeof value === 'number' && Number.isFinite(value); }
  function number(value) { return finite(value) ? Number(value).toLocaleString(undefined, {maximumFractionDigits:2}) : 'n/a'; }
  function percent(value) { return finite(value) ? (value >= 0 ? '+' : '') + Number(value).toFixed(2) + '%' : 'n/a'; }
  function extendedQuote(record) {
    if (!record) return null;
    var session = String(record.marketState || '').toUpperCase();
    if (session === 'PRE' && finite(record.preMarketPrice)) return {label:'pre', price:record.preMarketPrice, change:record.preMarketChangePct, time:record.preMarketTime};
    if (session === 'POST' && finite(record.postMarketPrice)) return {label:'post', price:record.postMarketPrice, change:record.postMarketChangePct, time:record.postMarketTime};
    return null;
  }
  function extendedText(record) {
    var quote = extendedQuote(record);
    return quote ? quote.label + ' ' + number(quote.price) + ' ' + percent(quote.change) : '';
  }
  function marketCap(record) {
    var value = record.marketCap;
    if (!finite(value) || !record.marketCapCurrency) return 'n/a';
    var units = [[1e12,'T'],[1e9,'B'],[1e6,'M'],[1e3,'K']], result = number(value);
    for (var i=0;i<units.length;i++) if (value >= units[i][0]) { result = number(value / units[i][0]) + units[i][1]; break; }
    return result + ' ' + record.marketCapCurrency;
  }
  function peRatio(record) { return finite(record.trailingPE) && record.trailingPE > 0 ? number(record.trailingPE) + 'x' : 'n/a'; }
  function dividendYield(record) { return finite(record.dividendYieldPct) ? record.dividendYieldPct.toFixed(2) + '%' : 'n/a'; }
  function fundamentalsTitle(record) {
    if (!record.fundamentalsFetchedAt) return record.fundamentalsError ? 'Fundamentals unavailable: ' + record.fundamentalsError : 'Fundamentals awaiting collection.';
    return 'Source: ' + record.fundamentalsSource + '\nFetched: ' + timestamp(record.fundamentalsFetchedAt) + '\nSource page updated: ' + (record.sourceUpdatedOn || 'not reported') + '\nP/E: trailing earnings. Yield: provider-reported dividend yield.' + (record.fundamentalsError ? '\nRefresh failed; displaying saved values.' : '');
  }
  function renderFundamentals(record) {
    var target = el('market-company-detail-metrics'); if (!target) return;
    target.innerHTML = '';
    [['Market cap',marketCap(record)],['P/E (trailing)',peRatio(record)],['Dividend yield',dividendYield(record)]].forEach(function(metric) {
      var box=document.createElement('div'), label=document.createElement('span'), value=document.createElement('strong');
      box.className='market-company-detail-metric'; label.className='market-company-detail-label'; value.className='market-company-detail-value';
      label.textContent=metric[0]; value.textContent=metric[1]; box.title=fundamentalsTitle(record); box.appendChild(label); box.appendChild(value); target.appendChild(box);
    });
    var meta=el('market-company-detail-meta'); meta.textContent=record.fundamentalsFetchedAt ? 'Fundamentals checked ' + age(Date.now()/1000-record.fundamentalsFetchedAt) + '. ' : 'Fundamentals awaiting collection. ';
    if (record.fundamentalsSourceUrl) { var link=document.createElement('a'); link.href=record.fundamentalsSourceUrl; link.target='_blank'; link.rel='noopener'; link.textContent=record.fundamentalsSource; meta.appendChild(link); }
    meta.title=fundamentalsTitle(record);
  }
  function renderCompanyResources(entity) {
    var description = el('market-company-detail-description'), links = el('market-company-detail-links');
    if (!description || !links) return;
    description.textContent = '';
    links.innerHTML = '';
    var info = window.FINANCE_COMPANY_INFO ? window.FINANCE_COMPANY_INFO(entity.symbol, entity.companyName || entity.name, entity.marketName || (state.market && state.market.name)) : null;
    if (!info) return;
    description.textContent = info.description;
    [['Stock page', '/stock/' + encodeURIComponent(entity.symbol)], ['Website', info.websiteUrl], ['Yahoo Finance', info.yahooUrl, info.yahooClickUrl], [info.irLabel, info.irUrl, info.irClickUrl], ['Description source', info.profileSourceUrl]].forEach(function (item) {
      if (!item[1]) return;
      var link = document.createElement('a'); link.href = item[1]; link.target = '_blank'; link.rel = 'noopener'; link.textContent = item[0];
      link.addEventListener('click', function () {
        if (!item[2]) return;
        try {
          if (navigator.sendBeacon) navigator.sendBeacon(item[2], new Blob([''], {type:'text/plain'}));
          else fetch(item[2], {credentials:'same-origin', keepalive:true});
        } catch (_) { /* The destination link still works if analytics is blocked. */ }
      });
      links.appendChild(link);
    });
  }
  function changeClass(node, value) {
    if (!node) return;
    node.className = node.className
      .replace(/\bis-negative\b/g, '')
      .replace(/\bis-positive\b/g, '')
      .replace(/\bis-missing\b/g, '');
    if (!finite(value)) node.className += ' is-missing';
    else if (value < 0) node.className += ' is-negative';
    else if (value > 0) node.className += ' is-positive';
  }
  function age(seconds) { if (!finite(seconds)) return 'unknown'; seconds = Math.max(0, Math.round(seconds)); if (seconds < 60) return seconds + 's ago'; if (seconds < 3600) return Math.round(seconds / 60) + 'm ago'; if (seconds < 86400) return Math.round(seconds / 3600) + 'h ago'; return Math.round(seconds / 86400) + 'd ago'; }
  function shortAge(seconds) { if (!finite(seconds)) return ''; seconds = Math.max(0, Math.round(seconds)); if (seconds < 60) return seconds + 's'; if (seconds < 3600) return Math.round(seconds / 60) + 'm'; if (seconds < 86400) return Math.round(seconds / 3600) + 'h'; return Math.round(seconds / 86400) + 'd'; }
  function marketStatusInfo(record) {
    if (!record || !finite(record.asOf)) return { cls: 'is-warming', glyph: '·', shortLabel: 'Warming', rank: 2, label: record && record.error ? 'Unavailable' : 'Warming' };
    var st = String(record.marketState || '').toUpperCase();
    var extended = extendedQuote(record);
    if (extended) {
      var isPre = st === 'PRE' || /pre/i.test(extended.label || '');
      return { cls: 'is-ext', glyph: '◐', shortLabel: isPre ? 'Pre' : 'After', rank: 1, label: extended.label };
    }
    if (st === 'REGULAR') return { cls: 'is-live', glyph: '●', shortLabel: 'Live', rank: 0, label: 'Market open · live trading' };
    return { cls: 'is-closed', glyph: '☾', shortLabel: 'Closed', rank: 1, label: 'Market closed' };
  }
  function timestamp(seconds) { return finite(seconds) ? new Date(seconds * 1000).toLocaleString() : 'unknown'; }
  function statusLabel(record) { if (!record) return 'warming'; if (record.status === 'warming') return 'warming'; if (record.status === 'unavailable') return 'unavailable'; if (record.status === 'error') return 'unavailable'; if (record.marketState === 'CLOSED') return 'closed'; return record.status || 'cached'; }
  function badgeText(record) { if (!record || !finite(record.asOf)) return record && record.error ? 'unavailable' : 'warming'; var extended = extendedQuote(record); if (extended) return extended.label + ' · ' + age(Date.now() / 1000 - extended.time); var priceAge = finite(record.asOf) ? age(Date.now() / 1000 - record.asOf) : 'unknown'; return record.marketState === 'CLOSED' ? 'closed · ' + priceAge : priceAge; }
  function badgeTitle(record) { if (!record) return 'Awaiting a server cache response.'; var extended = extendedText(record); return 'Source: ' + (record.source || 'server cache') + '\nQuote timestamp: ' + timestamp(record.asOf) + '\nLast fetched: ' + timestamp(record.fetchedAt) + '\nMarket state: ' + (record.marketState || 'unknown') + '\nCurrency: ' + (record.currency || 'unknown') + (extended ? '\nExtended-hours quote: ' + extended + ' at ' + timestamp((extendedQuote(record) || {}).time) : '') + (record.error ? '\nRefresh issue: ' + record.error : '') + (record.coverage && !record.coverage.complete ? '\nFull selected-range history is not yet available.' : ''); }
  function sourceLine(record) { if (!record) return 'Server cache warming.'; var fetchedAge = finite(record.fetchedAt) ? age(Date.now() / 1000 - record.fetchedAt) : 'unknown'; var priceAge = finite(record.asOf) ? age(Date.now() / 1000 - record.asOf) : 'unknown'; return (record.source || 'server cache') + ' · fetched ' + fetchedAge + ' · price ' + priceAge + ' · ' + statusLabel(record); }
  function feedUrl(symbol, range) { return '/market-feed?symbol=' + encodeURIComponent(symbol) + '&range=' + encodeURIComponent(range); }
  function getFeed(symbol, range, fresh) {
    var key = symbol + '|' + range, cached = state.feeds[key];
    if (!fresh && cached && cached.data && Date.now() - cached.savedAt < 30000) return Promise.resolve(cached.data);
    if (cached && cached.promise) return cached.promise;
    var request = fetch(feedUrl(symbol, range), {credentials:'same-origin'}).then(function (response) { if (!response.ok) throw Error(String(response.status)); return response.json(); }).then(function (data) { state.feeds[key] = {data:data, savedAt:Date.now()}; return data; }).catch(function (error) { delete state.feeds[key]; throw error; });
    state.feeds[key] = {promise:request, savedAt:Date.now()}; return request;
  }
  function getQuotes(market, fresh) {
    if (!market) return Promise.resolve([]);
    var key = market.key + '|' + state.range;
    var cached = state.quotes[key];
    if (!fresh && cached && cached.data && Date.now() - cached.savedAt < 30000) return Promise.resolve(cached.data);
    if (cached && cached.promise) return cached.promise;
    var request = fetch('/market-quotes?market=' + encodeURIComponent(market.key) + '&range=' + encodeURIComponent(state.range), {credentials:'same-origin'}).then(function (response) { if (!response.ok) throw Error(String(response.status)); return response.json(); }).then(function (data) { var entries = data.entries || []; state.quotes[key] = {data:entries, savedAt:Date.now()}; return entries; }).catch(function (error) { delete state.quotes[key]; throw error; });
    state.quotes[key] = {promise:request, savedAt:Date.now()}; return request;
  }
  function stats(points) { points = clean(points); if (points.length < 2) return {}; var first = points[0].close, last = points[points.length - 1].close; return {last:last, move:first ? ((last - first) / first * 100) : null, low:Math.min.apply(null, points.map(function (p) { return p.close; })), high:Math.max.apply(null, points.map(function (p) { return p.close; }))}; }
  function chartPoints(record) {
    var regular = clean(record && record.points);
    return regular.length ? {points:regular, extendedOnly:false, previousSession:!!(record && record.previousSession)} : {points:clean(record && record.extendedPoints), extendedOnly:!!(record && record.extendedOnly), previousSession:false};
  }
  function draw(points, label, extendedOnly, emptyMessage) {
    var chart = el('market-chart'); points = clean(points);
    if (!chart) return;
    if (points.length < 2) { var empty = document.createElement('div'); empty.className = 'market-chart-loading'; empty.textContent = emptyMessage || 'No history is available yet.'; chart.innerHTML = ''; chart.appendChild(empty); return; }
    var width = 640, height = 224, left = 46, right = 10, top = 14, bottom = 26, values = points.map(function (p) { return p.close; }), lo = Math.min.apply(null, values), hi = Math.max.apply(null, values), span = hi - lo || Math.max(Math.abs(hi) * .01, 1);
    var coords = points.map(function (point, i) { return [left + i / (points.length - 1) * (width - left - right), height - bottom - (point.close - lo) / span * (height - top - bottom)]; });
    var line = coords.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '), change = stats(points).move, color = chartStrokeColor(change < 0, extendedOnly);
    var area = line + ' ' + coords[coords.length - 1][0].toFixed(1) + ',' + (height - bottom) + ' ' + coords[0][0].toFixed(1) + ',' + (height - bottom);
    var gid = 'mc-' + String(label || 'x').replace(/[^a-zA-Z0-9_-]/g, '_') + '-' + (state.token || 0);
    var baseY = coords[0][1].toFixed(1);
    var mid = lo + span / 2, ticks = [[top,hi],[top + (height - top - bottom) / 2,mid],[height - bottom,lo]], grid = ticks.map(function (tick) { return '<line class="market-chart-grid" x1="' + left + '" y1="' + tick[0].toFixed(1) + '" x2="' + (width - right) + '" y2="' + tick[0].toFixed(1) + '" /><text class="market-chart-axis-label" x="2" y="' + (tick[0] + 3).toFixed(1) + '">' + number(tick[1]) + '</text>'; }).join('');
    chart.innerHTML = '<svg viewBox="0 0 640 ' + height + '" preserveAspectRatio="none" role="img" aria-label="' + label.replace(/"/g, '') + ' chart"><defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="' + color + '" stop-opacity="0.18"/><stop offset="100%" stop-color="' + color + '" stop-opacity="0.01"/></linearGradient></defs><g>' + grid + '<line class="market-chart-baseline" x1="' + left + '" y1="' + baseY + '" x2="' + (width - right) + '" y2="' + baseY + '" /></g><polygon points="' + area + '" fill="url(#' + gid + ')" /><polyline class="market-chart-line' + (extendedOnly ? ' is-extended' : '') + '" points="' + line + '" fill="none" stroke="' + color + '" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" /><line class="market-chart-hover-line" x1="0" y1="' + top + '" x2="0" y2="' + (height - bottom) + '" /><circle class="market-chart-hover-dot" cx="0" cy="0" r="3.5" /><g class="market-chart-tooltip"><rect class="market-chart-tooltip-bg" x="0" y="0" width="180" height="30" rx="3" /><text class="market-chart-tooltip-text" x="8" y="12"> </text><text class="market-chart-tooltip-text" x="8" y="24"> </text></g></svg>';
    var svg = chart.querySelector('svg'), hoverLine = chart.querySelector('.market-chart-hover-line'), hoverDot = chart.querySelector('.market-chart-hover-dot'), tooltip = chart.querySelector('.market-chart-tooltip'), tooltipBg = chart.querySelector('.market-chart-tooltip-bg'), tooltipText = chart.querySelectorAll('.market-chart-tooltip-text');
    var hover = document.createElementNS('http://www.w3.org/2000/svg','rect'); hover.setAttribute('x',left); hover.setAttribute('y',top); hover.setAttribute('width',width-left-right); hover.setAttribute('height',height-top-bottom); hover.setAttribute('fill','transparent'); hover.setAttribute('class','market-chart-hover'); svg.appendChild(hover);
    function hideHover () { tooltip.setAttribute('visibility','hidden'); hoverLine.setAttribute('visibility','hidden'); hoverDot.setAttribute('visibility','hidden'); }
    function showHover (event) {
      var bounds = svg.getBoundingClientRect(), ratio = bounds.width ? (event.clientX - bounds.left) / bounds.width : 0, x = left + Math.max(0,Math.min(1,ratio)) * (width-left-right), index = Math.round((x-left) / (width-left-right) * (points.length-1)), point = points[index], coord = coords[index], tooltipX = Math.max(left,Math.min(width-right-180,coord[0]-90));
      hoverLine.setAttribute('x1',coord[0]); hoverLine.setAttribute('x2',coord[0]); hoverLine.setAttribute('visibility','visible'); hoverDot.setAttribute('cx',coord[0]); hoverDot.setAttribute('cy',coord[1]); hoverDot.setAttribute('visibility','visible'); tooltip.setAttribute('transform','translate(' + tooltipX + ' ' + (top+4) + ')'); tooltip.setAttribute('visibility','visible'); tooltipBg.setAttribute('stroke',color); tooltipText[0].textContent = new Date(point.ts).toLocaleString(); tooltipText[1].textContent = number(point.close) + (extendedOnly ? ' · extended hours' : '');
    }
    hover.addEventListener('mousemove',showHover); hover.addEventListener('mouseleave',hideHover); hover.addEventListener('touchmove',function (event) { if (event.touches && event.touches[0]) showHover(event.touches[0]); },{passive:true}); hideHover();
  }
  var pinStorageKey = 'trader-news.pinned-stocks.v1';
  var pinnedQuotes = {};
  var indexRecords = {};
  function readPins() {
    try {
      var list = JSON.parse(localStorage.getItem(pinStorageKey));
      return Array.isArray(list) ? list.filter(function (s) { return typeof s === 'string' && s.length; }).slice(0, 12) : [];
    } catch (_) { return []; }
  }
  function savePins(list) {
    try { localStorage.setItem(pinStorageKey, JSON.stringify(list.slice(0, 12))); } catch (_) {}
  }
  function isPinned(symbol) { return readPins().indexOf(symbol) >= 0; }
  function updateCompanyPinButton() {
    var btn = el('market-company-pin');
    if (!btn || !state.entity || state.entity.type !== 'company') return;
    var pinned = isPinned(state.entity.symbol);
    btn.classList.toggle('is-pinned', pinned);
    btn.textContent = pinned ? '★ Pinned' : '☆ Pin';
    btn.title = pinned ? 'Unpin ' + state.entity.symbol + ' from your browser' : 'Pin ' + state.entity.symbol + ' to mobile preview & Markets';
  }
  function togglePin(symbol) {
    var list = readPins(), idx = list.indexOf(symbol);
    if (idx >= 0) list.splice(idx, 1);
    else list.unshift(symbol);
    savePins(list);
    updateCompanyPinButton();
    document.querySelectorAll('.market-row-pin').forEach(function (b) {
      var on = list.indexOf(b.dataset.symbol) >= 0;
      b.classList.toggle('is-pinned', on);
      b.textContent = on ? '★' : '☆';
    });
    createPreviewRail();
    renderPinnedBar();
    refreshPinnedQuotes();
  }
  function sparklineSvg(values, isNegative, uid) {
    var pts = (values || []).filter(finite);
    if (pts.length < 2) return '<span class="market-spark-placeholder"></span>';
    var w = 112, h = 26, padY = 3, lo = Math.min.apply(null, pts), hi = Math.max.apply(null, pts), span = hi - lo || Math.max(Math.abs(hi) * 0.005, 1);
    var coords = pts.map(function (v, i) {
      var x = (i / (pts.length - 1)) * (w - 4) + 1;
      var y = h - padY - ((v - lo) / span) * (h - padY * 2);
      return [x, y];
    });
    var line = coords.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
    var area = line + ' ' + coords[coords.length - 1][0].toFixed(1) + ',' + h + ' ' + coords[0][0].toFixed(1) + ',' + h;
    var stroke = chartStrokeColor(isNegative, false);
    var gid = 'sp-' + String(uid || 'x').replace(/[^a-zA-Z0-9_-]/g, '_');
    var last = coords[coords.length - 1];
    return '<svg class="market-spark" viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" aria-hidden="true">' +
      '<defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="' + stroke + '" stop-opacity="0.24"/><stop offset="100%" stop-color="' + stroke + '" stop-opacity="0.02"/></linearGradient></defs>' +
      '<polygon points="' + area + '" fill="url(#' + gid + ')" />' +
      '<polyline points="' + line + '" fill="none" stroke="' + stroke + '" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />' +
      '<circle cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="2.1" fill="' + stroke + '" />' +
      '</svg>';
  }
  function flashTick(node) {
    if (!node) return;
    node.classList.remove('is-ticking');
    void node.offsetWidth;
    node.classList.add('is-ticking');
  }
  function setSlim(slim, persist) {
    var layout = document.querySelector('.trader-layout');
    var btn = el('market-slim');
    var on = !!slim && window.innerWidth >= 1100;
    if (on && layout && layout.classList.contains('is-market-expanded')) {
      setExpanded(false, {pushHistory:true});
    }
    if (layout) layout.classList.toggle('is-market-slim', on);
    if (btn) {
      btn.classList.toggle('is-active', on);
      var iN = btn.querySelector('.tn-slim-ico-narrow');
      var iW = btn.querySelector('.tn-slim-ico-wide');
      if (iN) iN.classList.toggle('noshow', on);
      if (iW) iW.classList.toggle('noshow', !on);
      btn.title = on ? 'Default split width' : 'Narrow sidebar (wider article feed)';
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    if (persist) {
      try { localStorage.setItem('trader-news.pane-slim.v1', on ? '1' : '0'); } catch (_) {}
    }
    if (state.viewLevel === 'indexes') renderIndexTileGrid(true);
    try { window.dispatchEvent(new Event('resize')); } catch (_) {}
  }
  function setExpanded(expanded, opts) {
    var layout = document.querySelector('.trader-layout');
    var btn = el('market-expand');
    var on = !!expanded && window.innerWidth >= 1100;
    if (on) {
      var strip = el('market-strip');
      if (strip && strip.classList.contains('is-collapsed')) setCollapsed(false, false);
      if (layout) layout.classList.remove('is-market-slim');
      var sBtn = el('market-slim');
      if (sBtn) { sBtn.classList.remove('is-active'); sBtn.setAttribute('aria-pressed', 'false'); }
    } else if (layout) {
      var wantSlim = false;
      try { wantSlim = localStorage.getItem('trader-news.pane-slim.v1') === '1'; } catch (_) {}
      layout.classList.toggle('is-market-slim', wantSlim && window.innerWidth >= 1100);
      var sBtn2 = el('market-slim');
      if (sBtn2) {
        sBtn2.classList.toggle('is-active', wantSlim);
        sBtn2.setAttribute('aria-pressed', wantSlim ? 'true' : 'false');
      }
    }
    if (layout) layout.classList.toggle('is-market-expanded', on);
    if (btn) {
      btn.classList.toggle('is-active', on);
      var icoOpen = btn.querySelector('.tn-fs-ico-open');
      var icoClose = btn.querySelector('.tn-fs-ico-close');
      if (icoOpen) icoOpen.classList.toggle('noshow', on);
      if (icoClose) icoClose.classList.toggle('noshow', !on);
      btn.title = on ? 'Exit full screen (Esc)' : 'Full screen';
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    if (opts && opts.pushHistory) syncUrlState('push');
    if (state.viewLevel === 'indexes') renderIndexTileGrid(true);
    try { window.dispatchEvent(new Event('resize')); } catch (_) {}
  }
  function setCollapsed(collapsed, persist) {
    var strip = el('market-strip'); if (!strip) return;
    var on = !!collapsed;
    if (on) {
      var layout0 = document.querySelector('.trader-layout');
      if (layout0 && layout0.classList.contains('is-market-expanded')) setExpanded(false);
    }
    strip.classList.toggle('is-collapsed', on);
    var layout = document.querySelector('.trader-layout');
    if (layout) layout.classList.toggle('is-market-collapsed', on);
    var toggle = el('market-toggle');
    if (toggle) {
      var tLbl = toggle.querySelector('.tn-toggle-label');
      var tUp = toggle.querySelector('.tn-toggle-ico-up');
      var tDown = toggle.querySelector('.tn-toggle-ico-down');
      if (tLbl) tLbl.textContent = on ? 'Show' : 'Hide';
      else toggle.textContent = on ? 'Show' : 'Hide';
      if (tUp) tUp.classList.toggle('noshow', on);
      if (tDown) tDown.classList.toggle('noshow', !on);
      toggle.title = on ? 'Show markets' : 'Hide markets';
      toggle.setAttribute('aria-expanded', on ? 'false' : 'true');
    }
    if (persist) saveView();
  }
  function makePreviewChip(opts) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.id = opts.id;
    btn.className = 'market-preview-chip' + (opts.pinned ? ' is-pinned-chip' : '');
    btn.title = opts.title;
    var top = document.createElement('span'); top.className = 'market-preview-top';
    var name = document.createElement('span'); name.className = 'market-preview-name'; name.textContent = opts.label;
    var dot = document.createElement('span'); dot.className = 'market-preview-status';
    top.appendChild(name); top.appendChild(dot);
    var nums = document.createElement('span'); nums.className = 'market-preview-nums';
    var val = document.createElement('span'); val.className = 'market-preview-last'; val.textContent = '--';
    var chg = document.createElement('span'); chg.className = 'market-preview-change'; chg.textContent = '--';
    nums.appendChild(val); nums.appendChild(chg);
    var spark = document.createElement('span'); spark.className = 'market-preview-spark';
    btn.appendChild(top); btn.appendChild(nums); btn.appendChild(spark);
    btn.addEventListener('click', opts.onClick);
    return btn;
  }
  function populatePreviewChip(chip, record, uid) {
    if (!chip) return;
    var s = stats(record && record.points), value = finite(record && record.price) ? record.price : s.last, dayMove = record && record.dayChangePct;
    var pLast = chip.querySelector('.market-preview-last'), pChg = chip.querySelector('.market-preview-change'), pSpark = chip.querySelector('.market-preview-spark'), pDot = chip.querySelector('.market-preview-status');
    var prevText = pLast ? pLast.textContent : '';
    var nextText = number(value);
    if (pLast) pLast.textContent = nextText;
    if (pChg) { pChg.textContent = percent(dayMove); changeClass(pChg, dayMove); }
    chip.classList.toggle('is-positive', finite(dayMove) && dayMove > 0);
    chip.classList.toggle('is-negative', finite(dayMove) && dayMove < 0);
    if (pDot) {
      var st = String((record && record.marketState) || '').toUpperCase();
      pDot.className = 'market-preview-status' + (st === 'REGULAR' ? ' is-live' : st === 'PRE' || st === 'POST' ? ' is-extended' : '');
      pDot.title = st === 'REGULAR' ? 'Market open' : st === 'PRE' ? 'Premarket' : st === 'POST' ? 'After-hours' : 'Market closed';
    }
    if (pSpark && record && Array.isArray(record.spark) && record.spark.length >= 2) {
      pSpark.innerHTML = sparklineSvg(record.spark, finite(dayMove) && dayMove < 0, uid);
    }
    if (prevText && prevText !== '--' && prevText !== nextText) flashTick(chip);
  }
  function createPreviewRail() {
    var rail = el('market-preview-rail'); if (!rail) return;
    rail.innerHTML = '';
    readPins().forEach(function (sym) {
      var match = findCompanyAcrossMarkets(sym);
      var chip = makePreviewChip({
        id: 'market-preview-pin-' + sym.replace(/[^a-zA-Z0-9_-]/g, '_'),
        label: '★ ' + sym,
        title: 'Open pinned stock ' + (match ? match.company[1] + ' (' + sym + ')' : sym),
        pinned: true,
        onClick: function () {
          setCollapsed(false, true);
          selectSymbolFromFeed(sym);
        }
      });
      rail.appendChild(chip);
      if (pinnedQuotes[sym]) populatePreviewChip(chip, pinnedQuotes[sym], 'pin-' + sym);
    });
    markets.forEach(function (market) {
      var chip = makePreviewChip({
        id: 'market-preview-' + market.key,
        label: market.display || market.name,
        title: 'Explore ' + market.name + ' companies',
        pinned: false,
        onClick: function () {
          setCollapsed(false, true);
          openMarketGrid(market);
        }
      });
      rail.appendChild(chip);
      if (indexRecords[market.symbol]) populatePreviewChip(chip, indexRecords[market.symbol], 'idx-' + market.key);
    });
  }
  function renderPinnedBar() {
    var pins = readPins();
    var tab = el('market-tab-pinned');
    if (tab) {
      tab.textContent = '★ Pinned (' + pins.length + ')';
      tab.classList.toggle('noshow', !pins.length);
      if (!pins.length && state.region === 'pinned') {
        state.region = 'all';
        syncControlButtons();
        if (state.viewLevel === 'indexes') renderIndexTileGrid();
      }
    }
    document.querySelectorAll('.mkt-tile-pin').forEach(function (b) {
      var on = pins.indexOf(b.dataset.symbol) >= 0;
      b.classList.toggle('is-pinned', on);
      b.textContent = on ? '★' : '☆';
      b.title = on ? 'Unpin ' + b.dataset.symbol : 'Pin ' + b.dataset.symbol;
    });
    if (state.viewLevel === 'indexes' && state.region === 'pinned') {
      renderIndexTileGrid();
    }
  }
  function refreshPinnedQuotes() {
    var pins = readPins();
    if (!pins.length) return;
    fetch('/market-quotes?symbols=' + encodeURIComponent(pins.join(',')) + '&range=' + encodeURIComponent(state.range) + '&spark=1', {credentials:'same-origin'})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !Array.isArray(data.entries)) return;
        data.entries.forEach(function (entry) {
          pinnedQuotes[entry.symbol] = entry;
          state.sparkCache[entry.symbol + '|' + state.range] = { data:entry, savedAt:Date.now() };
          var chip = el('market-preview-pin-' + entry.symbol.replace(/[^a-zA-Z0-9_-]/g, '_'));
          if (chip) populatePreviewChip(chip, entry, 'pin-' + entry.symbol);
        });
        if (state.viewLevel === 'indexes' && state.region === 'pinned') {
          hydrateTileSparks(data.entries);
        }
      })
      .catch(function () {});
  }
  function setRail(market, record) {
    if (record) indexRecords[market.symbol] = record;
    populatePreviewChip(el('market-preview-' + market.key), record, 'idx-' + market.key);
  }
  function normRegion(market) {
    if (!market || !market.region) return 'Other';
    return market.region === 'Asia-Pacific' ? 'Asia' : market.region;
  }
  function shortMarketCap(record) {
    var value = record && record.marketCap;
    if (!finite(value)) return '';
    if (value >= 1e12) return (value / 1e12).toFixed(value >= 1e13 ? 1 : 2).replace(/\.00$/, '') + 'T';
    if (value >= 1e9) return Math.round(value / 1e9) + 'B';
    if (value >= 1e6) return Math.round(value / 1e6) + 'M';
    return '';
  }
  function tileSparkSvg(values, move, uid, w, h, isLive) {
    var pts = (values || []).filter(finite);
    if (pts.length < 2) return '<span class="mkt-spark-empty"></span>';
    w = w || 150; h = h || 46;
    var padX = 2, padY = 5;
    var padRight = isLive ? 7 : 4;
    var lo = Math.min.apply(null, pts), hi = Math.max.apply(null, pts);
    var span = hi - lo || Math.max(Math.abs(hi) * 0.005, 1);
    var coords = pts.map(function (v, i) {
      var x = padX + (i / (pts.length - 1)) * (w - padX - padRight);
      var y = h - padY - ((v - lo) / span) * (h - padY * 2);
      return [x, y];
    });
    var line = coords.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
    var area = line + ' ' + coords[coords.length - 1][0].toFixed(1) + ',' + h + ' ' + coords[0][0].toFixed(1) + ',' + h;
    var isNeg = finite(move) ? move < 0 : (pts[pts.length - 1] < pts[0]);
    var stroke = chartStrokeColor(isNeg, false);
    var gid = 'tsp-' + String(uid || 'x').replace(/[^a-zA-Z0-9_-]/g, '_');
    var last = coords[coords.length - 1];
    var baseY = coords[0][1].toFixed(1);
    var pulseMarkup = isLive
      ? '<circle class="mkt-spark-pulse" cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="3" fill="none" stroke="' + stroke + '" stroke-width="1.4" />'
      : '';
    return '<svg class="mkt-tile-svg' + (isLive ? ' is-live-svg' : '') + '" viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none" aria-hidden="true">' +
      '<defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="' + stroke + '" stop-opacity="' + (isLive ? '0.26' : '0.20') + '"/>' +
      '<stop offset="100%" stop-color="' + stroke + '" stop-opacity="0.01"/></linearGradient></defs>' +
      '<line class="mkt-tile-base" x1="' + padX + '" y1="' + baseY + '" x2="' + (w - padX) + '" y2="' + baseY + '" />' +
      '<polygon points="' + area + '" fill="url(#' + gid + ')" />' +
      '<polyline points="' + line + '" fill="none" stroke="' + stroke + '" stroke-width="' + (isLive ? '2.0' : '1.7') + '" stroke-linecap="round" stroke-linejoin="round" />' +
      pulseMarkup +
      '<circle cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="' + (isLive ? '2.8' : '2.2') + '" fill="' + stroke + '" />' +
      '</svg>';
  }
  function applyRegime(records) {
    var moves = markets.map(function (market) { return records[market.symbol] && records[market.symbol].dayChangePct; }).filter(finite);
    if (!moves.length) return;
    var up = moves.filter(function (m) { return m > 0; }).length;
    var down = moves.filter(function (m) { return m < 0; }).length;
    var average = moves.reduce(function (sum, move) { return sum + move; }, 0) / moves.length, regime = average > .1 ? 'green' : average < -.1 ? 'red' : 'flat';
    syncMarketRegimeVisuals(regime, true);
    var summary = (regime === 'flat' ? 'Mixed' : regime === 'green' ? 'Markets up' : 'Markets down') + ' ' + percent(average);
    text('market-regime', (regime === 'flat' ? 'mixed markets' : regime === 'green' ? 'markets broadly up' : 'markets broadly down') + ' · ' + percent(average));
    var pill = el('market-regime-pill');
    if (pill) {
      pill.textContent = summary;
      pill.classList.toggle('is-positive', regime === 'green');
      pill.classList.toggle('is-negative', regime === 'red');
    }
    var breadth = el('market-breadth'), upBar = el('market-breadth-up'), downBar = el('market-breadth-down');
    if (breadth && upBar && downBar && moves.length) {
      breadth.classList.remove('noshow');
      upBar.style.width = (up / moves.length * 100).toFixed(1) + '%';
      downBar.style.width = (down / moves.length * 100).toFixed(1) + '%';
      text('market-breadth-label', up + ' up · ' + down + ' down');
    }
    var newestFetch = Math.max.apply(null, markets.map(function (m) { return (records[m.symbol] && finite(records[m.symbol].fetchedAt)) ? records[m.symbol].fetchedAt : 0; }));
    var anyOpen = markets.some(function (m) { var st = String((records[m.symbol] && records[m.symbol].marketState) || '').toUpperCase(); return st === 'REGULAR' || st === 'PRE' || st === 'POST'; });
    var liveDot = el('market-live-dot');
    if (liveDot) liveDot.classList.toggle('is-active', anyOpen || (newestFetch > 0 && (Date.now() / 1000 - newestFetch) < 600));
    if (newestFetch > 0) text('market-live-age', (anyOpen ? 'Live · ' : '') + age(Date.now() / 1000 - newestFetch));
  }
  function tone(row, move) {
    row.style.removeProperty('--market-row-bg'); row.style.removeProperty('--market-row-ink');
    if (!finite(move)) return;
    var alpha = .06 + Math.min(Math.abs(move), 30) / 30 * .28, rgb = move >= 0 ? '57,130,74' : '177,75,63';
    row.style.setProperty('--market-row-bg', 'rgba(' + rgb + ',' + alpha.toFixed(2) + ')');
  }
  function quoteMap(entries) { var map = {}; (entries || []).forEach(function (q) { map[q.symbol] = q; }); return map; }
  function sortValue(row) {
    if (state.sort === 'name') return row.name;
    if (state.sort === 'price') return row.quote.price;
    if (state.sort === 'day') return row.quote.dayChangePct;
    if (state.sort === 'move') return row.move;
    if (state.sort === 'marketCap') return row.quote.marketCap;
    if (state.sort === 'pe') return row.quote.trailingPE;
    if (state.sort === 'yield') return row.quote.dividendYieldPct;
    return row.move;
  }
  function compareRows(a, b) {
    var av = sortValue(a), bv = sortValue(b), direction = state.sortDirection === 'asc' ? 1 : -1;
    if (typeof av === 'string' || typeof bv === 'string') {
      av = String(av || '').toLowerCase(); bv = String(bv || '').toLowerCase();
      return (av.localeCompare(bv) || a.ticker.localeCompare(b.ticker)) * direction;
    }
    if (!finite(av) && !finite(bv)) return a.name.localeCompare(b.name);
    if (!finite(av)) return 1;
    if (!finite(bv)) return -1;
    return ((av === bv ? a.name.localeCompare(b.name) : av - bv) * direction);
  }
  function updateSortButtons() {
    var buttons = document.querySelectorAll('.market-column-sort'), labels = {
      name:'company', price:'price', day:'day', move:ranges[state.range],
      marketCap:'market cap', pe:'P/E', yield:'yield'
    };
    for (var i=0;i<buttons.length;i++) {
      var button = buttons[i], key = button.id.replace('market-sort-', ''), sort = key === 'market-cap' ? 'marketCap' : key;
      button.className = button.className.replace(/\bis-active\b/g, '').replace(/\bis-ascending\b/g, '').replace(/\bis-descending\b/g, '');
      if (sort === state.sort) {
        button.className += ' is-active ' + (state.sortDirection === 'asc' ? 'is-ascending' : 'is-descending');
        button.textContent = labels[sort] + (state.sortDirection === 'asc' ? ' ↑' : ' ↓');
      } else button.textContent = labels[sort];
    }
  }
  function renderRows(entries) {
    var market = state.market, target = el('market-constituents'); if (!market || !target) return;
    var secMap = window.FINANCE_COMPANY_SECTORS || {};
    var query = (el('market-constituent-search').value || '').toLowerCase(), quotes = quoteMap(entries), rows = market.constituents.map(function (company) { var q = quotes[company[0]] || {}; return {ticker:company[0], name:company[1], meta:company[2] || {}, quote:q, move:state.range === '1d' ? q.dayChangePct : q.periodChangePct}; });
    rows = rows.filter(function (row) {
      var sm = secMap[row.ticker] || {};
      var secOk = !state.indexSector || state.indexSector === 'all' || (sm.s || 'industrials') === state.indexSector;
      var found = !query || (row.ticker + ' ' + row.name + ' ' + (sm.d || '')).toLowerCase().indexOf(query) >= 0;
      var direction = state.filter === 'all' || (state.filter === 'gainers' && row.move > 0) || (state.filter === 'losers' && row.move < 0);
      return secOk && found && direction;
    });
    rows.sort(compareRows);
    target.innerHTML = '';
    rows.forEach(function (row) {
      var node = document.createElement('div'), ident = document.createElement('span'), price = document.createElement('span'), day = document.createElement('span'), period = document.createElement('span'), cap = document.createElement('span'), pe = document.createElement('span'), yieldValue = document.createElement('span'), badge = document.createElement('span');
      var info = window.FINANCE_COMPANY_INFO ? window.FINANCE_COMPANY_INFO(row.ticker, row.name, market.name) : null;
      node.className = 'market-constituent'; node.tabIndex = 0; node.setAttribute('role', 'button'); node.title = info ? info.description + '\nClick for chart, detail, and research links.' : badgeTitle(row.quote); ident.className = 'market-constituent-ident'; price.className = 'market-constituent-price'; day.className = 'market-constituent-day market-constituent-move'; period.className = 'market-constituent-period market-constituent-move'; cap.className = 'market-constituent-cap'; pe.className = 'market-constituent-pe'; yieldValue.className = 'market-constituent-yield'; badge.className = 'market-row-badge';
      node.dataset.symbol = row.ticker;
      node.classList.toggle('is-selected', state.entity && state.entity.type === 'company' && state.entity.symbol === row.ticker);
      var iconBox = document.createElement('span'); iconBox.className = 'market-company-icon'; iconBox.setAttribute('aria-hidden', 'true'); iconBox.textContent = (row.name || row.ticker).charAt(0).toUpperCase();
      if (info && info.iconUrl) { var icon = document.createElement('img'); icon.src = info.iconUrl; icon.alt = ''; icon.width = 20; icon.height = 20; icon.loading = 'lazy'; icon.referrerPolicy = 'no-referrer'; icon.onerror = function () { this.style.display = 'none'; }; iconBox.appendChild(icon); }
      var pinBtn = document.createElement('button');
      pinBtn.type = 'button'; pinBtn.className = 'market-row-pin' + (isPinned(row.ticker) ? ' is-pinned' : '');
      pinBtn.dataset.symbol = row.ticker;
      pinBtn.textContent = isPinned(row.ticker) ? '★' : '☆';
      pinBtn.title = isPinned(row.ticker) ? 'Unpin ' + row.ticker : 'Pin ' + row.ticker + ' to your browser';
      pinBtn.addEventListener('click', function (ev) { ev.stopPropagation(); togglePin(row.ticker); });
      ident.appendChild(pinBtn);
      ident.appendChild(iconBox);
      var identText = document.createElement('span'); identText.textContent = row.ticker + ' ' + row.name; ident.appendChild(identText); price.textContent = number(row.quote.price) + (finite(row.quote.price) && row.quote.currency ? ' ' + row.quote.currency : ''); var extended = extendedQuote(row.quote); if (extended) { var extendedNode = document.createElement('span'); extendedNode.className = 'market-constituent-pre'; extendedNode.textContent = extendedText(row.quote); extendedNode.title = badgeTitle(row.quote); price.appendChild(extendedNode); } day.textContent = percent(row.quote.dayChangePct); period.textContent = percent(row.quote.periodChangePct); cap.textContent = marketCap(row.quote); pe.textContent = peRatio(row.quote); yieldValue.textContent = dividendYield(row.quote); [cap,pe,yieldValue].forEach(function(field) { field.title = fundamentalsTitle(row.quote); }); badge.textContent = badgeText(row.quote); badge.title = badgeTitle(row.quote); changeClass(day, row.quote.dayChangePct); changeClass(period, row.quote.periodChangePct); tone(node, row.move);
      [ident, price, day, period, cap, pe, yieldValue, badge].forEach(function (child) { node.appendChild(child); });
      function select() { loadCompany(row); } node.addEventListener('click', select); node.addEventListener('keydown', function (event) { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); select(); } }); target.appendChild(node);
    });
    text('market-constituent-count', market.constituents.length + ' companies'); updateSortButtons(); text('market-constituent-summary', rows.length + ' matches · all loaded');
  }
  function renderDetail(entity, record) {
    var plotted = chartPoints(record), points = plotted.points, s = stats(points), value = finite(record && record.price) ? record.price : s.last, move = record && (state.range === '1d' ? record.dayChangePct : record.periodChangePct), chartLabel = plotted.extendedOnly ? 'premarket' : plotted.previousSession ? 'previous regular session' : ranges[state.range];
    text('market-detail-name', entity.name); text('market-detail-symbol', entity.symbol); text('market-detail-last', number(value) + (entity.type === 'company' && record && record.currency ? ' ' + record.currency : '')); var change = el('market-detail-change'); if (change) { change.textContent = percent(move); changeClass(change, move); } var extended = el('market-detail-extended'); if (extended) { extended.textContent = extendedText(record); extended.title = extendedText(record) ? badgeTitle(record) : ''; }
    if (entity.type === 'company') renderFundamentals(record || {});
    draw(points, entity.name, plotted.extendedOnly, record && record.marketState === 'CLOSED' ? 'Market closed. Intraday history is not cached for this symbol yet.' : 'No history is available yet.'); text('market-chart-caption', chartLabel + ' price history' + (plotted.extendedOnly ? ' · regular-session bars have not arrived yet' : plotted.previousSession ? ' · market is currently premarket' : '') + ' · ' + (points.length ? new Date(points[0].ts).toLocaleDateString() + ' to ' + new Date(points[points.length-1].ts).toLocaleDateString() + ' · ' : '') + sourceLine(record)); text('market-source', sourceLine(record));
  }
  function selectEntity(entity, options) {
    var syncFeed = !options || options.syncFeed !== false;
    state.entity = entity; saveView(); state.token++; var token = state.token;
    document.querySelectorAll('.market-constituent').forEach(function (row) {
      row.classList.toggle('is-selected', entity.type === 'company' && row.dataset.symbol === entity.symbol);
    });
    if (syncFeed && isHomeFeedPage()) {
      if (entity.type === 'company') showCompanyArticles(entity);
      else if (state.feedMode === 'company' && state.companyScope === 'all') showAllCompanyArticles({skipHistory:true});
      else showGeneralArticles({skipHistory:true});
    } else if (isHomeFeedPage()) {
      updateFeedModeUI();
    }
    var companyPanel = el('market-company-detail');
    var detailGrid = document.querySelector('.market-detail-grid');
    if (detailGrid) detailGrid.classList.toggle('company-selected', entity.type === 'company');
    if (companyPanel) {
      companyPanel.className = companyPanel.className.replace(/\bnoshow\b/g, '') + (entity.type === 'company' ? '' : ' noshow');
      if (entity.type === 'company') {
        text('market-company-detail-name', entity.name);
        updateCompanyPinButton();
        renderCompanyResources(entity);
        renderFundamentals(entity.quote || {});
      }
    }
    syncControlButtons();
    el('market-chart').innerHTML = '<div class="market-chart-loading">Loading history…</div>';
    text('market-chart-caption', 'Loading ' + ranges[state.range] + ' history…');
    getFeed(entity.symbol, state.range).then(function (record) {
      if (token === state.token) renderDetail(entity, record);
    }).catch(function () {
      if (token === state.token) {
        draw([], entity.name);
        text('market-chart-caption', 'History is temporarily unavailable.');
        text('market-source', 'Server cache unavailable.');
      }
    });
  }

  /* ── 3-Level Multi-Chart Tile Grid Explorer ── */

  function syncControlButtons() {
    document.querySelectorAll('#market-grid-ranges .mkt-grange-btn').forEach(function (b) {
      b.classList.toggle('is-selected', b.dataset.range === state.range);
    });
    document.querySelectorAll('#market-ranges .market-range').forEach(function (b) {
      b.classList.toggle('is-selected', b.id === 'market-range-' + state.range);
    });
    document.querySelectorAll('#market-level0-controls .mkt-region-btn').forEach(function (b) {
      b.classList.toggle('is-selected', b.dataset.region === state.region);
    });
    document.querySelectorAll('#market-level1-controls .mkt-csort-btn').forEach(function (b) {
      b.classList.toggle('is-selected', b.dataset.sort === state.companySort);
    });
    document.querySelectorAll('#market-mode-switch .mkt-mode-btn').forEach(function (b) {
      var active = (b.dataset.mode === 'sectors') ? (state.viewLevel === 'sectors') : (state.viewLevel !== 'sectors');
      b.classList.toggle('is-selected', active);
      b.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    document.querySelectorAll('#market-sector-controls .mkt-sreg-btn').forEach(function (b) {
      b.classList.toggle('is-selected', b.dataset.sregion === state.sectorRegion);
    });
    document.querySelectorAll('#market-sector-controls .mkt-ssort-btn').forEach(function (b) {
      b.classList.toggle('is-selected', b.dataset.ssort === state.sectorSort);
    });
    var secIdxSel = el('market-sector-index');
    if (secIdxSel) {
      if (secIdxSel.value !== state.sectorIndex) secIdxSel.value = state.sectorIndex || 'all';
      secIdxSel.classList.toggle('is-active', !!state.sectorIndex && state.sectorIndex !== 'all');
    }
    var idxSecSel = el('market-index-sector');
    if (idxSecSel) {
      if (idxSecSel.value !== state.indexSector) idxSecSel.value = state.indexSector || 'all';
      idxSecSel.classList.toggle('is-active', !!state.indexSector && state.indexSector !== 'all');
    }
    document.querySelectorAll('#market-level1-controls .mkt-view-btn').forEach(function (b) {
      b.classList.toggle('is-selected', b.dataset.view === state.companyDisplay);
    });
  }

  function renderBreadcrumbs() {
    var box = el('market-crumbs');
    if (!box) return;
    box.innerHTML = '';
    function addSep() {
      var s = document.createElement('span'); s.className = 'mkt-crumb-sep'; s.textContent = '›';
      box.appendChild(s);
    }
    function addCrumb(label, active, onClick) {
      if (active) {
        var span = document.createElement('span'); span.className = 'mkt-crumb is-current'; span.textContent = label;
        box.appendChild(span);
      } else {
        var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'mkt-crumb is-link'; btn.textContent = label;
        btn.addEventListener('click', onClick);
        box.appendChild(btn);
      }
    }
    if (state.viewLevel === 'indexes') {
      if (state.globalSearch.trim()) {
        addCrumb('Global Indexes', false, function () {
          state.globalSearch = '';
          var inp = el('market-global-search'); if (inp) inp.value = '';
          renderIndexTileGrid();
        });
        addSep();
        addCrumb('Search', true);
      } else if (state.region === 'pinned') {
        addCrumb('Global Indexes', false, function () {
          state.region = 'all'; syncControlButtons(); syncUrlState('push'); renderIndexTileGrid();
        });
        addSep();
        addCrumb('★ Pinned', true);
      }
    } else if (state.viewLevel === 'sectors') {
      if (state.sectorKey) {
        var sMeta = getSectorMeta(state.sectorKey);
        addCrumb('All Sectors', false, function () { openSectorsView(''); });
        addSep();
        addCrumb(sMeta ? sMeta.label : state.sectorKey, true);
      }
    } else if (state.viewLevel === 'companies') {
      addCrumb('Global Indexes', false, function () { openIndexGrid(); });
      if (state.market) {
        addSep();
        addCrumb(state.market.display || state.market.name, true);
      }
    } else if (state.viewLevel === 'detail') {
      if (state.detailPrevLevel === 'sectors') {
        addCrumb('Sectors', false, function () { openSectorsView(''); });
        if (state.sectorKey) {
          var sm = getSectorMeta(state.sectorKey);
          addSep();
          addCrumb(sm ? sm.label : state.sectorKey, false, function () { openSectorsView(state.sectorKey); });
        }
      } else {
        addCrumb('Global Indexes', false, function () { openIndexGrid(); });
        if (state.market) {
          addSep();
          addCrumb(state.market.display || state.market.name, false, function () { openMarketGrid(state.market); });
        }
      }
      if (state.entity) {
        addSep();
        addCrumb(state.entity.type === 'index' ? 'Index Chart' : state.entity.symbol, true);
      }
    }
  }

  function setViewLevel(level) {
    clearPendingSparkPoll();
    state.viewLevel = level;
    var body = el('market-body');
    var l0 = el('market-level0-controls');
    var l1 = el('market-level1-controls');
    var sc = el('market-sector-controls');
    var stage = el('market-tile-stage');
    var secStage = el('market-sector-stage');
    var detail = el('market-detail');
    var backBtn = el('market-detail-back');
    if (body) {
      body.classList.toggle('is-level-indexes', level === 'indexes');
      body.classList.toggle('is-level-sectors', level === 'sectors');
      body.classList.toggle('is-level-companies', level === 'companies');
      body.classList.toggle('is-level-detail', level === 'detail');
      body.classList.toggle('is-mode-grid', state.companyDisplay === 'grid');
      body.classList.toggle('is-mode-list', state.companyDisplay === 'list');
    }
    if (l0) l0.classList.toggle('noshow', level !== 'indexes');
    if (l1) l1.classList.toggle('noshow', level !== 'companies');
    if (sc) sc.classList.toggle('noshow', level !== 'sectors');
    var showStage = level === 'indexes' || (level === 'companies' && state.companyDisplay === 'grid');
    var showSecStage = level === 'sectors';
    var showDetail = level === 'detail' || (level === 'companies' && state.companyDisplay === 'list');
    if (stage) stage.classList.toggle('noshow', !showStage);
    if (secStage) secStage.classList.toggle('noshow', !showSecStage);
    if (detail) detail.classList.toggle('noshow', !showDetail);
    if (backBtn) {
      if (state.detailPrevLevel === 'sectors') {
        var sm2 = state.sectorKey ? getSectorMeta(state.sectorKey) : null;
        backBtn.textContent = sm2 ? ('← ' + sm2.label) : '← All Sectors';
      } else {
        backBtn.textContent = (state.detailPrevLevel === 'companies' && state.market)
          ? '← ' + (state.market.display || state.market.name)
          : '← All Indexes';
      }
    }
    syncControlButtons();
    renderBreadcrumbs();
    saveView();
  }

  var lastIndexPrices = {};
  var recentIndexTicks = {};

  function fetchAllIndexes(range, fresh) {
    var cached = state.indexFeeds[range];
    if (!fresh && cached && cached.records && (Date.now() - cached.savedAt) < 25000) {
      return Promise.resolve(cached.records);
    }
    return fetch('/market-feed?all=1&range=' + encodeURIComponent(range), {credentials:'same-origin'})
      .then(function (r) { if (!r.ok) throw Error(String(r.status)); return r.json(); })
      .then(function (payload) {
        var records = {};
        var now = Date.now();
        (payload.entries || []).forEach(function (entry) {
          records[entry.symbol] = entry;
          if (range === '1d' && finite(entry.price)) {
            var prev = lastIndexPrices[entry.symbol];
            if (finite(prev) && Math.abs(entry.price - prev) > 1e-9 && marketStatusInfo(entry).cls === 'is-live') {
              recentIndexTicks[entry.symbol] = { dir: entry.price > prev ? 'up' : 'down', at: now };
            }
            lastIndexPrices[entry.symbol] = entry.price;
          }
        });
        state.indexFeeds[range] = { records:records, savedAt:now };
        if (range === '1d') {
          markets.forEach(function (m) { setRail(m, records[m.symbol]); });
          applyRegime(records);
          var first = records[markets[0] && markets[0].symbol];
          var ageEl = el('market-live-age');
          if (ageEl) ageEl.title = first ? ('Server-cached market data (may be delayed) · ' + sourceLine(first)) : 'Server cache warming.';
        }
        return records;
      });
  }

  function tileSparkHtml(record, move, uid, w, h, allowPending, isLive) {
    var rangeLabel = ranges[(record && record.sparkRange && ranges[record.sparkRange]) ? record.sparkRange : state.range] || '1D';
    if (record && Array.isArray(record.spark) && record.spark.length >= 2) {
      return '<span class="mkt-tile-range">' + rangeLabel + '</span>' + tileSparkSvg(record.spark, move, uid, w, h, isLive);
    }
    if (record && record.sparkRange === 'pending' && allowPending !== false) {
      return '<span class="mkt-tile-range">' + ranges[state.range] + '</span><span class="mkt-spark-shimmer" aria-label="Loading chart"></span>';
    }
    // Graceful fallback: draw a clean 2-point directional line from previous close -> price when intraday bars are unavailable
    if (record && finite(record.basePrice) && finite(record.price)) {
      return '<span class="mkt-tile-range">' + ranges[state.range] + '</span>' + tileSparkSvg([record.basePrice, record.price], move, uid + '-fb', w, h, isLive);
    }
    return '<span class="mkt-tile-range">' + ranges[state.range] + '</span><span class="mkt-spark-empty"></span>';
  }

  function hydrateTileSparks(entries, finalAttempt) {
    var map = quoteMap(entries);
    document.querySelectorAll('.mkt-company-tile[data-symbol]').forEach(function (tile) {
      var sym = tile.dataset.symbol;
      var q = map[sym];
      if (!q) return;
      var move = state.range === '1d' ? q.dayChangePct : q.periodChangePct;
      var sparkBox = tile.querySelector('.mkt-tile-spark');
      if (sparkBox) {
        sparkBox.innerHTML = tileSparkHtml(q, move, 'co-' + sym + '-' + state.range, 150, 44, !finalAttempt);
      }
      var priceEl = tile.querySelector('.mkt-tile-price');
      if (priceEl && finite(q.price)) priceEl.textContent = number(q.price);
      var chgEl = tile.querySelector('.mkt-tile-chg');
      if (chgEl && finite(move)) { chgEl.textContent = percent(move); changeClass(chgEl, move); }
      var capEl = tile.querySelector('.mkt-tile-cap');
      if (capEl && finite(q.marketCap)) capEl.textContent = shortMarketCap(q);
      tile.classList.toggle('is-pos', finite(move) && move > 0);
      tile.classList.toggle('is-neg', finite(move) && move < 0);
    });
    document.querySelectorAll('.mkt-hop-tile[data-symbol]').forEach(function (tile) {
      var sym = tile.dataset.symbol;
      var q = map[sym];
      if (!q) return;
      var move = state.range === '1d' ? q.dayChangePct : q.periodChangePct;
      var sparkBox = tile.querySelector('.mkt-hop-spark');
      if (sparkBox) {
        sparkBox.innerHTML = (Array.isArray(q.spark) && q.spark.length >= 2)
          ? tileSparkSvg(q.spark, move, 'hop-' + sym + '-' + state.range, 110, 26)
          : (q.sparkRange === 'pending' && !finalAttempt
              ? '<span class="mkt-spark-shimmer is-sm" aria-label="Loading"></span>'
              : (finite(q.basePrice) && finite(q.price) ? tileSparkSvg([q.basePrice, q.price], move, 'hop-' + sym + '-fb', 110, 26) : '<span class="mkt-spark-empty"></span>'));
      }
      var chgEl = tile.querySelector('.mkt-hop-chg');
      if (chgEl && finite(move)) { chgEl.textContent = percent(move); changeClass(chgEl, move); }
    });
  }

  function clearPendingSparkPoll() {
    window.clearTimeout(pendingSparkTimer);
    pendingSparkTimer = null;
  }

  function fetchBatchSparks(symbols, range, retryCount) {
    clearPendingSparkPoll();
    var unique = [];
    (symbols || []).forEach(function (s) { if (s && unique.indexOf(s) < 0) unique.push(s); });
    if (!unique.length) return Promise.resolve([]);
    var need = [], ready = [];
    unique.forEach(function (sym) {
      var cached = state.sparkCache[sym + '|' + range];
      if (cached && cached.data && Array.isArray(cached.data.spark) && cached.data.spark.length >= 2 && (Date.now() - cached.savedAt) < 45000) {
        ready.push(cached.data);
      } else {
        need.push(sym);
      }
    });
    if (ready.length) hydrateTileSparks(ready);
    if (!need.length) return Promise.resolve(ready);
    var token = ++state.sparkToken;
    var attempt = retryCount || 0;
    var chunks = [];
    for (var i = 0; i < need.length; i += 20) chunks.push(need.slice(i, i + 20));
    return Promise.all(chunks.map(function (chunk) {
      return fetch('/market-quotes?symbols=' + encodeURIComponent(chunk.join(',')) + '&range=' + encodeURIComponent(range) + '&spark=1', {credentials:'same-origin'})
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) {
          var list = (data && Array.isArray(data.entries)) ? data.entries : [];
          list.forEach(function (entry) {
            if (Array.isArray(entry.spark) && entry.spark.length >= 2) {
              state.sparkCache[entry.symbol + '|' + range] = { data:entry, savedAt:Date.now() };
            }
          });
          return list;
        })
        .catch(function () { return []; });
    })).then(function (groups) {
      var fetched = [];
      groups.forEach(function (g) { fetched = fetched.concat(g); });
      var all = ready.concat(fetched);
      if (token === state.sparkToken && range === state.range) {
        var pendingSyms = fetched.filter(function (e) { return e && e.sparkRange === 'pending'; }).map(function (e) { return e.symbol; });
        var isFinal = !pendingSyms.length || attempt >= 4;
        hydrateTileSparks(all, isFinal);
        if (pendingSyms.length && visible && attempt < 4) {
          pendingSparkTimer = window.setTimeout(function () {
            if (token === state.sparkToken && range === state.range && visible) {
              fetchBatchSparks(pendingSyms, range, attempt + 1);
            }
          }, 2500);
        }
      }
      return all;
    });
  }

  var indexPrefetchDone = {};
  function prefetchIndexTopSparks(market) {
    if (!market || !market.constituents || !market.constituents.length) return;
    var key = market.key + '|' + state.range;
    if (indexPrefetchDone[key] && (Date.now() - indexPrefetchDone[key]) < 60000) return;
    indexPrefetchDone[key] = Date.now();
    var topSyms = market.constituents.slice(0, 20).map(function (c) { return c[0]; }).filter(function (sym) {
      var c = state.sparkCache[sym + '|' + state.range];
      return !(c && c.data && Array.isArray(c.data.spark) && c.data.spark.length >= 2 && (Date.now() - c.savedAt) < 45000);
    });
    if (!topSyms.length) return;
    var range = state.range;
    fetch('/market-quotes?symbols=' + encodeURIComponent(topSyms.join(',')) + '&range=' + encodeURIComponent(range) + '&spark=1', {credentials:'same-origin'})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        var list = (data && Array.isArray(data.entries)) ? data.entries : [];
        list.forEach(function (entry) {
          if (Array.isArray(entry.spark) && entry.spark.length >= 2) {
            state.sparkCache[entry.symbol + '|' + range] = { data:entry, savedAt:Date.now() };
          }
        });
      })
      .catch(function () {});
  }

  function makeBackTile(subLabel, onClick) {
    var tile = document.createElement('button');
    tile.type = 'button';
    tile.className = 'mkt-chart-tile mkt-back-tile';
    tile.title = 'Back to ' + subLabel;
    var arrow = document.createElement('span'); arrow.className = 'mkt-back-arrow'; arrow.textContent = '←';
    var lbl = document.createElement('span'); lbl.className = 'mkt-back-label'; lbl.textContent = 'Back';
    var sub = document.createElement('span'); sub.className = 'mkt-back-sub'; sub.textContent = subLabel;
    tile.appendChild(arrow); tile.appendChild(lbl); tile.appendChild(sub);
    tile.addEventListener('click', onClick);
    return tile;
  }

  function makeIndexTile(market, record) {
    var move = record && (state.range === '1d' ? record.dayChangePct : record.periodChangePct);
    var val = record && finite(record.price) ? record.price : null;
    var info = marketStatusInfo(record);
    var isLive = info.cls === 'is-live';
    var sessionCls = isLive ? ' is-session-live' : info.cls === 'is-ext' ? ' is-session-ext' : info.cls === 'is-closed' ? ' is-session-closed' : ' is-session-warming';
    var tile = document.createElement('div');
    tile.className = 'mkt-chart-tile mkt-index-tile' + sessionCls + (finite(move) ? (move > 0 ? ' is-pos' : move < 0 ? ' is-neg' : '') : '');
    tile.tabIndex = 0;
    tile.setAttribute('role', 'button');
    tile.dataset.market = market.key;
    tile.title = market.name + ' (' + info.label + ' · ' + market.constituents.length + ' companies) — click to explore constituents';

    var top = document.createElement('div'); top.className = 'mkt-tile-top';
    var nameWrap = document.createElement('div'); nameWrap.className = 'mkt-tile-title-wrap';
    var nameEl = document.createElement('span'); nameEl.className = 'mkt-tile-name'; nameEl.textContent = market.display || market.name;
    nameWrap.appendChild(nameEl);

    var openFullBtn = document.createElement('button');
    openFullBtn.type = 'button';
    openFullBtn.className = 'mkt-tile-expand';
    openFullBtn.textContent = '↗';
    openFullBtn.title = 'Open full ' + (market.display || market.name) + ' chart';
    openFullBtn.addEventListener('click', function (ev) {
      ev.stopPropagation();
      openIndexDetail(market, {prevLevel:'indexes'});
    });
    top.appendChild(nameWrap); top.appendChild(openFullBtn);

    var sub = document.createElement('div'); sub.className = 'mkt-tile-sub';
    var countEl = document.createElement('span'); countEl.className = 'mkt-tile-meta'; countEl.textContent = market.constituents.length + ' stocks';
    var ext = extendedQuote(record);
    var ageStr = ext ? shortAge(Date.now() / 1000 - ext.time) : (record && finite(record.asOf) ? shortAge(Date.now() / 1000 - record.asOf) : '');
    sub.appendChild(countEl);
    if (!isLive) {
      var sessionPill = document.createElement('span');
      sessionPill.className = 'mkt-session-pill ' + info.cls;
      sessionPill.title = info.label + (ageStr ? (' · updated ' + ageStr + ' ago') : '');
      if (info.cls === 'is-ext') {
        sessionPill.innerHTML = '<span class="mkt-ext-dot" aria-hidden="true"></span><span>' + info.shortLabel + '</span>';
      } else if (info.cls === 'is-closed') {
        sessionPill.textContent = 'Closed';
      } else {
        sessionPill.textContent = ageStr || 'Warming';
      }
      sub.appendChild(sessionPill);
    }

    var spark = document.createElement('div'); spark.className = 'mkt-tile-spark';
    spark.innerHTML = tileSparkHtml(record, move, 'idx-' + market.key + '-' + state.range, 150, 48, true, isLive);

    var bot = document.createElement('div'); bot.className = 'mkt-tile-bot';
    var priceEl = document.createElement('span'); priceEl.className = 'mkt-tile-price'; priceEl.textContent = val !== null ? number(val) : '--';
    var tick = recentIndexTicks[market.symbol];
    if (tick && (Date.now() - tick.at) < 4000) {
      priceEl.classList.add(tick.dir === 'up' ? 'is-tick-up' : 'is-tick-down');
    }
    var chgEl = document.createElement('span'); chgEl.className = 'mkt-tile-chg'; chgEl.textContent = percent(move); changeClass(chgEl, move);
    bot.appendChild(priceEl); bot.appendChild(chgEl);

    tile.appendChild(top); tile.appendChild(sub); tile.appendChild(spark); tile.appendChild(bot);
    function activate() { openMarketGrid(market); }
    var hoverTimer = null;
    tile.addEventListener('mouseenter', function () {
      hoverTimer = window.setTimeout(function () { prefetchIndexTopSparks(market); }, 160);
    });
    tile.addEventListener('mouseleave', function () {
      if (hoverTimer) { window.clearTimeout(hoverTimer); hoverTimer = null; }
    });
    tile.addEventListener('click', activate);
    tile.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); activate(); } });
    return tile;
  }

  function makeIndexHintTile(firstMarket) {
    var tile = document.createElement('button');
    tile.type = 'button';
    tile.className = 'mkt-chart-tile mkt-index-hint-tile';
    tile.innerHTML =
      '<span class="mkt-hint-ico" aria-hidden="true">' +
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
          '<rect x="3" y="3" width="7" height="7" rx="1.5"></rect>' +
          '<rect x="14" y="3" width="7" height="7" rx="1.5"></rect>' +
          '<rect x="3" y="14" width="7" height="7" rx="1.5"></rect>' +
          '<path d="M14 17.5h7M17.5 14l3.5 3.5-3.5 3.5"></path>' +
        '</svg>' +
      '</span>' +
      '<span class="mkt-hint-title">Click an index</span>' +
      '<span class="mkt-hint-sub">to see details on all the companies inside</span>';
    tile.title = firstMarket ? ('Open ' + (firstMarket.display || firstMarket.name) + ' stocks') : 'Click any index to explore its stocks';
    tile.addEventListener('click', function () {
      if (firstMarket) openMarketGrid(firstMarket);
    });
    return tile;
  }

  function makeCompanyTile(row, marketOverride) {
    var cached = state.sparkCache[row.ticker + '|' + state.range];
    var q = (cached && cached.data) ? cached.data : (row.quote || {});
    var move = state.range === '1d' ? q.dayChangePct : q.periodChangePct;
    var val = finite(q.price) ? q.price : null;
    var mkt = marketOverride || state.market;
    var tile = document.createElement('div');
    tile.className = 'mkt-chart-tile mkt-company-tile' + (finite(move) ? (move > 0 ? ' is-pos' : move < 0 ? ' is-neg' : '') : '');
    tile.tabIndex = 0;
    tile.setAttribute('role', 'button');
    tile.dataset.symbol = row.ticker;
    tile.title = row.name + ' (' + row.ticker + ') — click for interactive chart & fundamentals';

    var top = document.createElement('div'); top.className = 'mkt-tile-top';
    var idWrap = document.createElement('div'); idWrap.className = 'mkt-tile-id';
    idWrap.appendChild(makeCompanyLogo(row.ticker, row.name, 'is-xs'));
    var symEl = document.createElement('span'); symEl.className = 'mkt-tile-sym'; symEl.textContent = row.ticker;
    idWrap.appendChild(symEl);

    var pinBtn = document.createElement('button');
    pinBtn.type = 'button';
    var pinned = isPinned(row.ticker);
    pinBtn.className = 'mkt-tile-pin' + (pinned ? ' is-pinned' : '');
    pinBtn.dataset.symbol = row.ticker;
    pinBtn.textContent = pinned ? '★' : '☆';
    pinBtn.title = pinned ? 'Unpin ' + row.ticker : 'Pin ' + row.ticker;
    pinBtn.addEventListener('click', function (ev) {
      ev.stopPropagation();
      togglePin(row.ticker);
    });
    top.appendChild(idWrap); top.appendChild(pinBtn);

    var sub = document.createElement('div'); sub.className = 'mkt-tile-sub';
    var nameEl = document.createElement('span'); nameEl.className = 'mkt-tile-co-name'; nameEl.textContent = row.name;
    var capEl = document.createElement('span'); capEl.className = 'mkt-tile-cap'; capEl.textContent = shortMarketCap(q);
    sub.appendChild(nameEl); sub.appendChild(capEl);

    var spark = document.createElement('div'); spark.className = 'mkt-tile-spark';
    spark.innerHTML = tileSparkHtml(q, move, 'co-' + row.ticker + '-' + state.range, 150, 44);

    var bot = document.createElement('div'); bot.className = 'mkt-tile-bot';
    var priceEl = document.createElement('span'); priceEl.className = 'mkt-tile-price'; priceEl.textContent = val !== null ? number(val) : '--';
    var chgEl = document.createElement('span'); chgEl.className = 'mkt-tile-chg'; chgEl.textContent = percent(move); changeClass(chgEl, move);
    bot.appendChild(priceEl); bot.appendChild(chgEl);

    tile.appendChild(top); tile.appendChild(sub); tile.appendChild(spark); tile.appendChild(bot);
    function activate() {
      openCompanyDetail({ticker:row.ticker, name:row.name, quote:q}, {
        market: mkt,
        prevLevel: state.viewLevel === 'companies' ? 'companies' : 'indexes'
      });
    }
    tile.addEventListener('click', activate);
    tile.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); activate(); } });
    return tile;
  }

  function animateGrid(grid) {
    if (!grid) return;
    grid.classList.remove('is-entering');
    void grid.offsetWidth;
    grid.classList.add('is-entering');
  }

  function renderIndexTileGrid(skipAnim) {
    var grid = el('market-tile-grid'), foot = el('market-grid-foot');
    if (!grid) return;
    if (foot) foot.classList.add('noshow');
    grid.innerHTML = '';
    renderBreadcrumbs();
    var q = (state.globalSearch || '').trim().toLowerCase();
    var recMap = (state.indexFeeds[state.range] && state.indexFeeds[state.range].records) || indexRecords;

    if (q) {
      var matchingMarkets = markets.filter(function (m) {
        return ((m.display || '') + ' ' + m.name + ' ' + m.symbol + ' ' + (m.region || '')).toLowerCase().indexOf(q) >= 0;
      });
      matchingMarkets.forEach(function (m) { grid.appendChild(makeIndexTile(m, recMap[m.symbol])); });

      var seen = {}, coMatches = [];
      markets.forEach(function (m) {
        (m.constituents || []).forEach(function (c) {
          var sym = c[0], key = String(sym).toUpperCase();
          if (seen[key]) return;
          if ((sym + ' ' + (c[1] || '')).toLowerCase().indexOf(q) >= 0) {
            seen[key] = true;
            coMatches.push({ticker:sym, name:c[1] || sym, market:m, quote:{}});
          }
        });
      });
      var shownCo = coMatches.slice(0, 24);
      shownCo.forEach(function (item) { grid.appendChild(makeCompanyTile(item, item.market)); });
      if (!matchingMarkets.length && !shownCo.length) {
        var empty = document.createElement('div'); empty.className = 'mkt-grid-empty';
        empty.textContent = 'No indexes or companies matched "' + state.globalSearch.trim() + '".';
        grid.appendChild(empty);
      } else if (shownCo.length) {
        fetchBatchSparks(shownCo.map(function (x) { return x.ticker; }), state.range);
      }
      if (!skipAnim) animateGrid(grid);
      return;
    }

    if (state.region === 'pinned') {
      grid.appendChild(makeBackTile('All Indexes', function () {
        state.region = 'all';
        syncControlButtons();
        renderIndexTileGrid();
      }));
      var pins = readPins();
      if (!pins.length) {
        var emptyPin = document.createElement('div'); emptyPin.className = 'mkt-grid-empty';
        emptyPin.textContent = 'No pinned stocks yet. Click ☆ on any company chart to pin it here.';
        grid.appendChild(emptyPin);
      } else {
        pins.forEach(function (sym) {
          var match = findCompanyAcrossMarkets(sym);
          var row = { ticker:sym, name:match ? match.company[1] : sym, quote:pinnedQuotes[sym] || {} };
          grid.appendChild(makeCompanyTile(row, match ? match.market : null));
        });
        fetchBatchSparks(pins, state.range);
      }
      if (!skipAnim) animateGrid(grid);
      return;
    }

    var liveCount = markets.filter(function (m) {
      return marketStatusInfo(recMap[m.symbol]).cls === 'is-live';
    }).length;
    var liveTab = el('market-tab-live');
    if (liveTab) {
      liveTab.innerHTML = '<span class="mkt-live-tab-dot" aria-hidden="true"></span><span>Live (' + liveCount + ')</span>';
      liveTab.classList.toggle('noshow', liveCount === 0);
      if (liveCount === 0 && state.region === 'live') {
        state.region = 'all';
        syncControlButtons();
      }
    }

    var filtered = markets.filter(function (m) {
      if (state.region === 'live') return marketStatusInfo(recMap[m.symbol]).cls === 'is-live';
      return state.region === 'all' || normRegion(m) === state.region;
    });
    if (filtered.length) grid.appendChild(makeIndexHintTile(filtered[0]));
    filtered.forEach(function (m) { grid.appendChild(makeIndexTile(m, recMap[m.symbol])); });
    if (!skipAnim) animateGrid(grid);
  }

  function sortedCompanyRows(market, entries, ignoreSearch) {
    var quotes = quoteMap(entries);
    var secMap = window.FINANCE_COMPANY_SECTORS || {};
    var rows = (market.constituents || []).map(function (c) {
      var q = quotes[c[0]] || {};
      var move = state.range === '1d' ? q.dayChangePct : q.periodChangePct;
      return { ticker:c[0], name:c[1], meta:c[2] || {}, quote:q, move:move };
    });
    if (!ignoreSearch) {
      if (state.indexSector && state.indexSector !== 'all') {
        rows = rows.filter(function (r) {
          var sm = secMap[r.ticker] || {};
          return (sm.s || 'industrials') === state.indexSector;
        });
      }
      var searchEl = el('market-constituent-search');
      var query = (searchEl && searchEl.value ? searchEl.value : '').trim().toLowerCase();
      if (query) {
        rows = rows.filter(function (r) {
          var sm = secMap[r.ticker] || {};
          return (r.ticker + ' ' + r.name + ' ' + (sm.d || '')).toLowerCase().indexOf(query) >= 0;
        });
      }
    }
    if (state.companySort === 'gainers') {
      rows = rows.filter(function (r) { return finite(r.move) && r.move > 0; });
      rows.sort(function (a, b) { return b.move - a.move; });
    } else if (state.companySort === 'losers') {
      rows = rows.filter(function (r) { return finite(r.move) && r.move < 0; });
      rows.sort(function (a, b) { return a.move - b.move; });
    } else if (state.companySort === 'move') {
      rows.sort(function (a, b) {
        var av = finite(a.move) ? Math.abs(a.move) : -1;
        var bv = finite(b.move) ? Math.abs(b.move) : -1;
        return (bv - av) || a.name.localeCompare(b.name);
      });
    } else {
      rows.sort(function (a, b) {
        var av = finite(a.quote.marketCap) ? a.quote.marketCap : -1;
        var bv = finite(b.quote.marketCap) ? b.quote.marketCap : -1;
        return (bv - av) || a.name.localeCompare(b.name);
      });
    }
    return rows;
  }

  function renderCompanyTileGrid(entries, skipAnim) {
    var market = state.market, grid = el('market-tile-grid'), foot = el('market-grid-foot'), moreBtn = el('market-grid-more');
    if (!market || !grid) return;
    var rows = sortedCompanyRows(market, entries);
    grid.innerHTML = '';
    grid.appendChild(makeBackTile('Global Indexes', function () { openIndexGrid(); }));

    if (!rows.length) {
      var searchEl = el('market-constituent-search');
      var q = searchEl && searchEl.value ? searchEl.value.trim() : '';
      var empty = document.createElement('div'); empty.className = 'mkt-grid-empty';
      empty.textContent = q
        ? 'No companies in ' + (market.display || market.name) + ' matched "' + q + '".'
        : ((entries && entries.length) ? 'No companies match this filter in ' + (market.display || market.name) + '.' : 'Loading ' + (market.display || market.name) + ' charts…');
      grid.appendChild(empty);
      if (foot) foot.classList.add('noshow');
      return;
    }

    var shown = rows.slice(0, state.companyLimit);
    shown.forEach(function (row) { grid.appendChild(makeCompanyTile(row, market)); });

    if (foot && moreBtn) {
      var remaining = rows.length - shown.length;
      if (remaining > 0) {
        foot.classList.remove('noshow');
        moreBtn.textContent = 'Show more charts (' + remaining + ' more) ▾';
      } else {
        foot.classList.add('noshow');
      }
    }
    if (!skipAnim) animateGrid(grid);
    fetchBatchSparks(shown.map(function (r) { return r.ticker; }), state.range);
  }

  function renderDetailHops() {
    var box = el('market-detail-hops');
    if (!box) return;
    var market = state.market;
    if (!market || !market.constituents || !market.constituents.length) {
      box.classList.add('noshow');
      return;
    }
    var key = market.key + '|' + state.range;
    var cached = state.quotes[key];
    var entries = (cached && cached.data) ? cached.data : [];
    var rows = sortedCompanyRows(market, entries, true).filter(function (r) {
      return !(state.entity && state.entity.type === 'company' && r.ticker === state.entity.symbol);
    }).slice(0, 4);
    if (!rows.length) { box.classList.add('noshow'); return; }
    box.classList.remove('noshow');
    box.innerHTML = '';
    var label = document.createElement('div'); label.className = 'mkt-hops-label';
    label.textContent = 'More in ' + (market.display || market.name);
    var rowWrap = document.createElement('div'); rowWrap.className = 'mkt-hops-grid';
    rows.forEach(function (r) {
      var sc = state.sparkCache[r.ticker + '|' + state.range];
      var q = (sc && sc.data) ? sc.data : (r.quote || {});
      var move = state.range === '1d' ? q.dayChangePct : q.periodChangePct;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'mkt-hop-tile';
      btn.dataset.symbol = r.ticker;
      btn.title = 'Open ' + r.name + ' (' + r.ticker + ') chart';
      var top = document.createElement('span'); top.className = 'mkt-hop-top';
      var sym = document.createElement('span'); sym.className = 'mkt-hop-sym'; sym.textContent = r.ticker;
      var chg = document.createElement('span'); chg.className = 'mkt-hop-chg'; chg.textContent = percent(move); changeClass(chg, move);
      top.appendChild(sym); top.appendChild(chg);
      var sp = document.createElement('span'); sp.className = 'mkt-hop-spark';
      sp.innerHTML = (Array.isArray(q.spark) && q.spark.length >= 2)
        ? tileSparkSvg(q.spark, move, 'hop-' + r.ticker + '-' + state.range, 110, 26)
        : '<span class="mkt-spark-empty"></span>';
      btn.appendChild(top); btn.appendChild(sp);
      btn.addEventListener('click', function () {
        openCompanyDetail({ticker:r.ticker, name:r.name, quote:q}, {market:market, prevLevel:state.detailPrevLevel});
      });
      rowWrap.appendChild(btn);
    });
    box.appendChild(label); box.appendChild(rowWrap);
    fetchBatchSparks(rows.map(function (r) { return r.ticker; }), state.range);
  }

  /* ── Companies by Sector Multi-List Explorer (Venture News Multi-List + Mini Descriptions) ── */
  var sectorCatalogCache = null;
  var SECTOR_ICON_PATHS = {
    tech:          '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
    financials:    '<path d="M3 21h18"/><path d="M3 10h18"/><path d="M5 6l7-3 7 3"/><path d="M4 10v11M20 10v11M8 14v3M12 14v3M16 14v3"/>',
    healthcare:    '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
    industrials:   '<path d="M2 20a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8l-7 5V8l-7 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/>',
    'consumer-disc':'<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
    comms:         '<path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"/><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"/><circle cx="12" cy="12" r="2"/><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"/><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"/>',
    staples:       '<path d="m15 11-1 9"/><path d="m19 11-4-7"/><path d="M2 11h20"/><path d="m3.5 11 1.6 7.4a2 2 0 0 0 2 1.6h9.8a2 2 0 0 0 2-1.6l1.7-7.4"/><path d="m9 11 1 9"/><path d="M5 11 9 4"/>',
    energy:        '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    materials:     '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    utilities:     '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    'real-estate': '<rect width="16" height="20" x="4" y="2" rx="2" ry="2"/><path d="M9 22v-4h6v4"/><path d="M8 6h.01M16 6h.01M12 6h.01M12 10h.01M12 14h.01M16 10h.01M16 14h.01M8 10h.01M8 14h.01"/>'
  };

  function getSectorList() {
    return window.FINANCE_SECTORS || [];
  }

  function getSectorMeta(key) {
    var list = getSectorList();
    for (var i = 0; i < list.length; i++) {
      if (list[i].key === key) return list[i];
    }
    return null;
  }

  function sectorIconSvg(key, size) {
    var sz = size || 14;
    var p = SECTOR_ICON_PATHS[key] || SECTOR_ICON_PATHS.industrials;
    return '<svg class="tn-sec-ico" width="' + sz + '" height="' + sz + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + p + '</svg>';
  }

  function populateSectorIndexSelect() {
    var sel = el('market-sector-index');
    if (!sel) return;
    var reg = state.sectorRegion || 'all';
    var filteredMarkets = markets.filter(function (m) {
      return reg === 'all' || normRegion(m) === reg;
    });
    var html = '<option value="all">' + (reg === 'all' ? 'All Indexes' : ('All ' + reg + ' Indexes')) + '</option>';
    var valid = { all: true };
    filteredMarkets.forEach(function (m) {
      valid[m.key] = true;
      var lbl = (m.display || m.name || m.key) + ' (' + (m.constituents ? m.constituents.length : 0) + ')';
      html += '<option value="' + m.key.replace(/"/g, '&quot;') + '">' + lbl.replace(/</g, '&lt;') + '</option>';
    });
    sel.innerHTML = html;
    if (!valid[state.sectorIndex]) state.sectorIndex = 'all';
    sel.value = state.sectorIndex;
    sel.classList.toggle('is-active', state.sectorIndex !== 'all');
  }

  function populateIndexSectorSelect(market) {
    var sel = el('market-index-sector');
    if (!sel || !market) return;
    var secMap = window.FINANCE_COMPANY_SECTORS || {};
    var counts = {};
    var total = 0;
    (market.constituents || []).forEach(function (c) {
      var s = (secMap[c[0]] && secMap[c[0]].s) || 'industrials';
      counts[s] = (counts[s] || 0) + 1;
      total++;
    });
    var html = '<option value="all">All Sectors (' + total + ')</option>';
    var valid = { all: true };
    getSectorList().forEach(function (sec) {
      var cnt = counts[sec.key] || 0;
      if (!cnt) return;
      valid[sec.key] = true;
      html += '<option value="' + sec.key + '">' + sec.label.replace(/</g, '&lt;') + ' (' + cnt + ')</option>';
    });
    sel.innerHTML = html;
    if (!valid[state.indexSector]) state.indexSector = 'all';
    sel.value = state.indexSector;
    sel.classList.toggle('is-active', state.indexSector !== 'all');
  }

  function buildSectorCatalog() {
    if (sectorCatalogCache) return sectorCatalogCache;
    var secMap = window.FINANCE_COMPANY_SECTORS || {};
    var profMap = window.FINANCE_COMPANY_PROFILES || {};
    var bySym = {};
    var list = [];
    markets.forEach(function (m, mIdx) {
      var reg = normRegion(m);
      (m.constituents || []).forEach(function (c, cIdx) {
        var sym = c[0], name = c[1];
        if (!sym) return;
        if (bySym[sym]) {
          bySym[sym].marketKeys[m.key] = true;
          bySym[sym].marketObjs[m.key] = m;
          bySym[sym].regions[reg] = true;
          return;
        }
        var sm = secMap[sym] || {};
        var sector = sm.s || 'industrials';
        var miniDesc = sm.d || '';
        if (!miniDesc && profMap[sym] && profMap[sym].description) {
          miniDesc = String(profMap[sym].description).split('.')[0];
        }
        var sMeta = getSectorMeta(sector);
        var mKeys = {}; mKeys[m.key] = true;
        var mObjs = {}; mObjs[m.key] = m;
        var regs = {}; regs[reg] = true;
        var entry = {
          symbol: sym,
          name: name,
          sector: sector,
          sectorLabel: sMeta ? sMeta.label : sector,
          miniDesc: miniDesc,
          region: reg,
          regions: regs,
          primaryMarket: m.display || m.name || m.key,
          marketObj: m,
          marketKeys: mKeys,
          marketObjs: mObjs,
          orderRank: mIdx * 1000 + cIdx,
          searchText: (sym + ' ' + name + ' ' + miniDesc + ' ' + (sMeta ? sMeta.label : '') + ' ' + (m.display || m.name || '')).toLowerCase()
        };
        bySym[sym] = entry;
        list.push(entry);
      });
    });
    sectorCatalogCache = list;
    return list;
  }

  function fetchAllSectorQuotes(range, fresh) {
    var key = range || state.range || '1d';
    var cached = state.allQuotes[key];
    if (!fresh && cached && cached.map && (Date.now() - cached.savedAt) < 30000) {
      return Promise.resolve(cached.map);
    }
    if (cached && cached.promise) return cached.promise;
    var p = fetch('/market-quotes?market=all&range=' + encodeURIComponent(key), { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw Error(String(r.status)); return r.json(); })
      .then(function (payload) {
        var map = quoteMap(payload.entries || []);
        state.allQuotes[key] = { map: map, savedAt: Date.now() };
        return map;
      })
      .catch(function () {
        if (state.allQuotes[key] && state.allQuotes[key].promise) delete state.allQuotes[key].promise;
        return (cached && cached.map) || {};
      });
    state.allQuotes[key] = { map: (cached && cached.map) || null, savedAt: (cached && cached.savedAt) || 0, promise: p };
    return p;
  }

  var FX_TO_USD = {
    USD: 1, EUR: 1.08, GBP: 1.27, GBp: 0.0127, GBX: 0.0127,
    JPY: 0.0065, KRW: 0.00070, HKD: 0.128, INR: 0.0118,
    AUD: 0.64, CHF: 1.12, CAD: 0.71, SEK: 0.095, DKK: 0.145, NOK: 0.091, CNY: 0.138
  };

  function marketCapUsd(q) {
    if (!q || !finite(q.marketCap) || q.marketCap <= 0) return -1;
    var ccy = q.marketCapCurrency || q.currency || 'USD';
    var rate = Object.prototype.hasOwnProperty.call(FX_TO_USD, ccy) ? FX_TO_USD[ccy] : 1;
    return q.marketCap * rate;
  }

  function formatUsdCap(usd) {
    if (!finite(usd) || usd <= 0) return '';
    if (usd >= 1e12) return '$' + (usd / 1e12).toFixed(usd >= 10e12 ? 1 : 2) + 'T';
    if (usd >= 1e9) return '$' + (usd / 1e9).toFixed(usd >= 100e9 ? 0 : 1) + 'B';
    if (usd >= 1e6) return '$' + (usd / 1e6).toFixed(0) + 'M';
    return '';
  }

  function formatSectorPrice(q) {
    if (!q || !finite(q.price)) return '';
    var p = q.price;
    return p >= 1000 ? number(p, 0) : number(p, 2);
  }

  function buildSectorCompanyRow(item, q, showSectorPill) {
    var move = q ? (state.range === '1d' ? q.dayChangePct : q.periodChangePct) : null;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tn-sec-item';
    btn.dataset.symbol = item.symbol;

    var top = document.createElement('div');
    top.className = 'tn-sec-item-top';

    var ident = document.createElement('div');
    ident.className = 'tn-sec-item-id';

    var nameLine = document.createElement('div');
    nameLine.className = 'tn-sec-item-name-line';
    var nm = document.createElement('span');
    nm.className = 'tn-sec-item-name';
    nm.textContent = item.name;
    var tk = document.createElement('span');
    tk.className = 'tn-sec-item-ticker';
    tk.textContent = item.symbol;
    nameLine.appendChild(nm);
    nameLine.appendChild(tk);
    ident.appendChild(nameLine);

    var nums = document.createElement('div');
    nums.className = 'tn-sec-item-nums';
    if (finite(move)) {
      var chg = document.createElement('span');
      chg.className = 'tn-sec-item-chg';
      chg.textContent = percent(move);
      changeClass(chg, move);
      nums.appendChild(chg);
    } else {
      var dash = document.createElement('span');
      dash.className = 'tn-sec-item-chg is-flat';
      dash.textContent = '—';
      nums.appendChild(dash);
    }
    var prStr = formatSectorPrice(q);
    if (prStr) {
      var pr = document.createElement('span');
      pr.className = 'tn-sec-item-price';
      pr.textContent = prStr;
      nums.appendChild(pr);
    }

    top.appendChild(ident);
    top.appendChild(nums);
    btn.appendChild(top);

    if (item.miniDesc) {
      var desc = document.createElement('div');
      desc.className = 'tn-sec-item-desc';
      desc.textContent = item.miniDesc;
      btn.appendChild(desc);
    }

    var meta = document.createElement('div');
    meta.className = 'tn-sec-item-meta';
    var activeMkt = (state.sectorIndex && state.sectorIndex !== 'all' && item.marketObjs && item.marketObjs[state.sectorIndex]) || item.marketObj;
    var idxTag = document.createElement('span');
    idxTag.className = 'tn-sec-item-idx';
    idxTag.textContent = activeMkt ? (activeMkt.display || activeMkt.name || item.primaryMarket) : item.primaryMarket;
    meta.appendChild(idxTag);
    var usdCap = marketCapUsd(q);
    if (usdCap > 0) {
      var capTag = document.createElement('span');
      capTag.className = 'tn-sec-item-cap';
      capTag.textContent = formatUsdCap(usdCap);
      meta.appendChild(capTag);
    }
    if (showSectorPill) {
      var sm = getSectorMeta(item.sector);
      if (sm) {
        var sp = document.createElement('span');
        sp.className = 'tn-sec-item-pill';
        sp.style.setProperty('--s-bg', sm.bg);
        sp.style.setProperty('--s-ink', sm.ink);
        sp.style.setProperty('--s-bg-dark', sm.bgDark);
        sp.style.setProperty('--s-ink-dark', sm.inkDark);
        sp.textContent = sm.short;
        meta.appendChild(sp);
      }
    }
    btn.appendChild(meta);

    btn.addEventListener('click', function () {
      openCompanyDetail({ ticker: item.symbol, name: item.name, quote: q || {} }, {
        market: activeMkt || item.marketObj,
        prevLevel: 'sectors'
      });
    });
    return btn;
  }

  function sortSectorItems(items, qMap) {
    var mode = state.sectorSort || 'marketCap';
    return items.slice().sort(function (a, b) {
      var qa = qMap[a.symbol] || {};
      var qb = qMap[b.symbol] || {};
      var ma = state.range === '1d' ? qa.dayChangePct : qa.periodChangePct;
      var mb = state.range === '1d' ? qb.dayChangePct : qb.periodChangePct;
      if (mode === 'name') return a.name.localeCompare(b.name);
      if (mode === 'gainers') {
        var ga = finite(ma) ? ma : -1e9;
        var gb = finite(mb) ? mb : -1e9;
        if (gb !== ga) return gb - ga;
      } else if (mode === 'losers') {
        var la = finite(ma) ? ma : 1e9;
        var lb = finite(mb) ? mb : 1e9;
        if (la !== lb) return la - lb;
      } else if (mode === 'move') {
        var va = finite(ma) ? Math.abs(ma) : -1;
        var vb = finite(mb) ? Math.abs(mb) : -1;
        if (vb !== va) return vb - va;
      } else {
        // Largest by USD-normalized Market Cap (so global companies rank apples-to-apples)
        var ca = marketCapUsd(qa);
        var cb = marketCapUsd(qb);
        if (cb !== ca) return cb - ca;
      }
      return a.orderRank - b.orderRank;
    });
  }

  function renderSectorDeck() {
    var stage = el('market-sector-stage');
    if (!stage) return;
    var catalog = buildSectorCatalog();
    var cached = state.allQuotes[state.range];
    var qMap = (cached && cached.map) || {};
    var query = (state.sectorSearch || '').trim().toLowerCase();
    var reg = state.sectorRegion || 'all';
    var idxKey = state.sectorIndex || 'all';
    var filtered = catalog.filter(function (item) {
      if (idxKey !== 'all' && !(item.marketKeys && item.marketKeys[idxKey])) return false;
      if (reg !== 'all' && !(item.regions && item.regions[reg])) return false;
      if (query && item.searchText.indexOf(query) < 0) return false;
      return true;
    });

    stage.innerHTML = '';

    /* Single-sector drilldown view */
    if (state.sectorKey) {
      var sMeta = getSectorMeta(state.sectorKey) || { key: state.sectorKey, label: state.sectorKey, color: '#2d8a4e', bg: '#eef6f0', ink: '#1f6c3b', bgDark: 'rgba(45,138,78,0.18)', inkDark: '#86efac' };
      var secItems = sortSectorItems(filtered.filter(function (it) { return it.sector === state.sectorKey; }), qMap);
      var sumMove = 0, cntMove = 0;
      secItems.forEach(function (it) {
        var q = qMap[it.symbol];
        var mv = q ? (state.range === '1d' ? q.dayChangePct : q.periodChangePct) : null;
        if (finite(mv)) { sumMove += mv; cntMove++; }
      });
      var avgMove = cntMove ? (sumMove / cntMove) : null;

      var head = document.createElement('div');
      head.className = 'tn-sec-single-head';
      head.style.setProperty('--s-color', sMeta.color);
      head.style.setProperty('--s-bg', sMeta.bg);
      head.style.setProperty('--s-ink', sMeta.ink);
      head.style.setProperty('--s-bg-dark', sMeta.bgDark);
      head.style.setProperty('--s-ink-dark', sMeta.inkDark);

      var backBtn = document.createElement('button');
      backBtn.type = 'button';
      backBtn.className = 'tn-sec-back-btn';
      backBtn.textContent = '← All Sectors';
      backBtn.addEventListener('click', function () { openSectorsView(''); });

      var titleWrap = document.createElement('div');
      titleWrap.className = 'tn-sec-single-title';
      titleWrap.innerHTML = '<span class="tn-sec-head-ico" style="color:' + sMeta.color + '">' + sectorIconSvg(sMeta.key, 15) + '</span>' +
        '<span class="tn-sec-title-txt"></span>' +
        '<span class="tn-sec-cnt">' + secItems.length + '</span>';
      titleWrap.querySelector('.tn-sec-title-txt').textContent = sMeta.label;

      head.appendChild(backBtn);
      head.appendChild(titleWrap);
      if (finite(avgMove)) {
        var avgEl = document.createElement('span');
        avgEl.className = 'tn-sec-avg';
        avgEl.textContent = 'Avg ' + percent(avgMove);
        changeClass(avgEl, avgMove);
        head.appendChild(avgEl);
      }
      stage.appendChild(head);

      if (!secItems.length) {
        var emptyOne = document.createElement('div');
        emptyOne.className = 'tn-sec-empty';
        emptyOne.textContent = 'No companies in ' + sMeta.label + ' match your current filter.';
        stage.appendChild(emptyOne);
        return;
      }

      var listWrap = document.createElement('div');
      listWrap.className = 'tn-sec-single-list';
      secItems.forEach(function (it) {
        listWrap.appendChild(buildSectorCompanyRow(it, qMap[it.symbol], false));
      });
      stage.appendChild(listWrap);
      return;
    }

    /* Multi-List Sector Deck (Venture News Columns Pattern + ML News Typography) */
    var bySec = {};
    filtered.forEach(function (it) {
      if (!bySec[it.sector]) bySec[it.sector] = [];
      bySec[it.sector].push(it);
    });

    var sectorDefs = getSectorList().filter(function (s) {
      return bySec[s.key] && bySec[s.key].length > 0;
    });

    if (!sectorDefs.length) {
      var empty = document.createElement('div');
      empty.className = 'tn-sec-empty';
      empty.textContent = 'No companies match "' + state.sectorSearch + '". Try a company name, ticker, or keyword like "chips" or "banks".';
      stage.appendChild(empty);
      return;
    }

    var layout = document.querySelector('.trader-layout');
    var isExpanded = !!(layout && layout.classList.contains('is-market-expanded'));
    var perColLimit = query ? 30 : (isExpanded ? 14 : 8);

    var grid = document.createElement('div');
    grid.className = 'tn-sec-grid';

    sectorDefs.forEach(function (sMeta) {
      var items = sortSectorItems(bySec[sMeta.key], qMap);
      var sumMove = 0, cntMove = 0;
      items.forEach(function (it) {
        var q = qMap[it.symbol];
        var mv = q ? (state.range === '1d' ? q.dayChangePct : q.periodChangePct) : null;
        if (finite(mv)) { sumMove += mv; cntMove++; }
      });
      var avgMove = cntMove ? (sumMove / cntMove) : null;

      var col = document.createElement('section');
      col.className = 'tn-sec-col';
      col.style.setProperty('--s-color', sMeta.color);
      col.style.setProperty('--s-bg', sMeta.bg);
      col.style.setProperty('--s-ink', sMeta.ink);
      col.style.setProperty('--s-bg-dark', sMeta.bgDark);
      col.style.setProperty('--s-ink-dark', sMeta.inkDark);

      var headBtn = document.createElement('button');
      headBtn.type = 'button';
      headBtn.className = 'tn-sec-head';
      headBtn.title = 'Open all ' + items.length + ' ' + sMeta.label + ' companies';

      var headLeft = document.createElement('span');
      headLeft.className = 'tn-sec-head-left';
      headLeft.innerHTML = '<span class="tn-sec-head-ico" style="color:' + sMeta.color + '">' + sectorIconSvg(sMeta.key, 15) + '</span>' +
        '<span class="tn-sec-title"></span>' +
        '<span class="tn-sec-cnt">' + items.length + '</span>';
      headLeft.querySelector('.tn-sec-title').textContent = sMeta.label;

      var headRight = document.createElement('span');
      headRight.className = 'tn-sec-head-right';
      if (finite(avgMove)) {
        var avg = document.createElement('span');
        avg.className = 'tn-sec-avg';
        avg.textContent = percent(avgMove);
        changeClass(avg, avgMove);
        headRight.appendChild(avg);
      }
      var openIco = document.createElement('span');
      openIco.className = 'tn-sec-open-ico';
      openIco.setAttribute('aria-hidden', 'true');
      openIco.innerHTML = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>';
      headRight.appendChild(openIco);

      headBtn.appendChild(headLeft);
      headBtn.appendChild(headRight);
      headBtn.addEventListener('click', function () {
        openSectorsView(sMeta.key);
      });
      col.appendChild(headBtn);

      var listEl = document.createElement('div');
      listEl.className = 'tn-sec-list';
      items.slice(0, perColLimit).forEach(function (it) {
        listEl.appendChild(buildSectorCompanyRow(it, qMap[it.symbol], false));
      });
      col.appendChild(listEl);

      if (items.length > perColLimit) {
        var footBtn = document.createElement('button');
        footBtn.type = 'button';
        footBtn.className = 'tn-sec-foot';
        footBtn.innerHTML = '<span>See all ' + items.length + ' ' + sMeta.short + '</span><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>';
        footBtn.addEventListener('click', function () {
          openSectorsView(sMeta.key);
        });
        col.appendChild(footBtn);
      }

      grid.appendChild(col);
    });

    stage.appendChild(grid);
  }

  function openSectorsView(sectorKey, options) {
    state.sectorKey = sectorKey || '';
    if (options && options.sectorIndex !== undefined) state.sectorIndex = options.sectorIndex || 'all';
    populateSectorIndexSelect();
    setViewLevel('sectors');
    if (!(options && options.skipHistory)) syncUrlState('push');
    renderSectorDeck();
    fetchAllSectorQuotes(state.range, !!(options && options.fresh)).then(function () {
      if (state.viewLevel === 'sectors') renderSectorDeck();
    }).catch(function () {});
  }

  /* ── URL History Sync (Back / Forward + Deep Linking) ── */
  var historyCtrl = { restoring: false, initialized: false };
  var TN_VALID_TABS = ['all', 'company', 'macro', 'opinions', 'technical', 'podcasts'];
  var TN_TAB_TITLES = { company: 'Companies', macro: 'Macro', opinions: 'Opinions', technical: 'Technical', podcasts: 'Podcasts' };
  var TN_REGION_TO_STATE = { all: 'all', live: 'live', us: 'US', europe: 'Europe', asia: 'Asia', pinned: 'pinned' };
  var TN_REGION_TO_PARAM = { all: '', live: 'live', US: 'us', Europe: 'europe', Asia: 'asia', pinned: 'pinned' };
  var TN_MANAGED_PARAMS = ['index', 'stock', 'chart', 'tab', 'view', 'region', 'sectors', 'sector'];

  function computeDocumentTitle() {
    if (state.viewLevel === 'detail' && state.entity) {
      if (state.entity.type === 'company') return (state.entity.name || state.entity.symbol) + ' — Trader News';
      var mLabel = state.market ? (state.market.display || state.market.name) : state.entity.name;
      return mLabel + ' Chart — Trader News';
    }
    if (state.viewLevel === 'sectors') {
      if (state.sectorKey) {
        var sm = getSectorMeta(state.sectorKey);
        return (sm ? sm.label : state.sectorKey) + ' Companies — Trader News';
      }
      return 'Companies by Sector — Trader News';
    }
    if (state.viewLevel === 'companies' && state.market) {
      return (state.market.display || state.market.name) + ' — Trader News';
    }
    if (state.feedMode && state.feedMode !== 'all' && TN_TAB_TITLES[state.feedMode]) {
      return TN_TAB_TITLES[state.feedMode] + ' — Trader News';
    }
    if (state.region && state.region !== 'all') {
      var rLbl = state.region === 'pinned' ? 'Pinned Markets' : state.region === 'live' ? 'Live Markets' : (state.region + ' Markets');
      return rLbl + ' — Trader News';
    }
    return 'Trader News';
  }

  function buildUrlFromState() {
    var sp = new URLSearchParams(window.location.search || '');
    TN_MANAGED_PARAMS.forEach(function (k) { sp.delete(k); });
    if (state.viewLevel === 'sectors') {
      sp.set('sectors', '1');
      if (state.sectorKey) sp.set('sector', state.sectorKey);
      if (state.sectorIndex && state.sectorIndex !== 'all') sp.set('index', state.sectorIndex);
    } else if (state.viewLevel === 'companies' && state.market) {
      sp.set('index', state.market.key);
      if (state.indexSector && state.indexSector !== 'all') sp.set('sector', state.indexSector);
    } else if (state.viewLevel === 'detail' && state.entity) {
      if (state.detailPrevLevel === 'sectors' && state.sectorKey) sp.set('sector', state.sectorKey);
      else if (state.market) sp.set('index', state.market.key);
      if (state.entity.type === 'company' && state.entity.symbol) sp.set('stock', state.entity.symbol);
      else if (state.entity.type === 'index') sp.set('chart', '1');
    } else if (state.region && TN_REGION_TO_PARAM[state.region]) {
      sp.set('region', TN_REGION_TO_PARAM[state.region]);
    }
    var isSelectedCompanyFeed = state.feedMode === 'company' && state.companyScope === 'selected' && state.viewLevel === 'detail' && state.entity && state.entity.type === 'company';
    if (state.feedMode && state.feedMode !== 'all' && !isSelectedCompanyFeed) {
      sp.set('tab', state.feedMode);
      if (state.boardPage && state.boardPage > 1) sp.set('p', String(state.boardPage));
      else sp.delete('p');
    }
    var layout = document.querySelector('.trader-layout');
    if (layout && layout.classList.contains('is-market-expanded')) {
      sp.set('view', 'full');
    }
    var qs = sp.toString();
    return (window.location.pathname || '/') + (qs ? '?' + qs : '') + (window.location.hash || '');
  }

  function syncUrlState(mode) {
    if (historyCtrl.restoring || !isHomeFeedPage()) return;
    if (!window.history || typeof window.history.pushState !== 'function') return;
    try {
      var target = buildUrlFromState();
      var current = (window.location.pathname || '/') + (window.location.search || '') + (window.location.hash || '');
      var title = computeDocumentTitle();
      if (document.title !== title) document.title = title;
      var snap = {
        tnNav: 1,
        viewLevel: state.viewLevel,
        market: state.market ? state.market.key : '',
        symbol: state.entity && state.entity.type === 'company' ? state.entity.symbol : '',
        chart: state.viewLevel === 'detail' && state.entity && state.entity.type === 'index',
        tab: state.feedMode,
        region: state.region
      };
      if (target === current) {
        if (mode === 'replace' && !historyCtrl.initialized) {
          window.history.replaceState(snap, '', target);
          historyCtrl.initialized = true;
        }
        return;
      }
      if (mode === 'replace') window.history.replaceState(snap, '', target);
      else window.history.pushState(snap, '', target);
      historyCtrl.initialized = true;
    } catch (_) {}
  }

  function applyFeedTabFromUrl(tabMode, initPage) {
    if (!isHomeFeedPage()) return;
    var pg = (initPage && initPage >= 1) ? initPage : 1;
    if (tabMode === 'company') showAllCompanyArticles({skipHistory:true, page:pg});
    else if (['macro','opinions','technical','podcasts'].indexOf(tabMode) >= 0) showCategoryBoard(tabMode, {skipHistory:true, page:pg});
    else showGeneralArticles({skipHistory:true});
  }

  function applyUrlState(searchStr, isInit) {
    if (!isHomeFeedPage()) return;
    historyCtrl.restoring = true;
    try {
      var sp = new URLSearchParams(searchStr !== undefined ? searchStr : (window.location.search || ''));
      var rawIdx = (sp.get('index') || '').trim().toLowerCase();
      var rawStock = (sp.get('stock') || '').trim().toUpperCase();
      var wantChart = sp.get('chart') === '1';
      var rawSector = (sp.get('sector') || '').trim().toLowerCase();
      var wantSectors = sp.get('sectors') === '1' || (!!rawSector && !rawIdx);
      var rawTab = (sp.get('tab') || '').trim().toLowerCase();
      var rawRegion = (sp.get('region') || '').trim().toLowerCase();
      var wantFull = sp.get('view') === 'full';
      var rawPage = parseInt(sp.get('p') || '1', 10);
      var initPage = (!isNaN(rawPage) && rawPage >= 1) ? rawPage : 1;

      var mkt = rawIdx ? (byKey[rawIdx] || markets.find(function (m) { return String(m.key || '').toLowerCase() === rawIdx; }) || null) : null;
      state.region = TN_REGION_TO_STATE[rawRegion] || 'all';
      var tabMode = TN_VALID_TABS.indexOf(rawTab) >= 0 ? rawTab : 'all';

      setExpanded(wantFull, {skipHistory:true});

      if (rawStock) {
        var found = findCompanyAcrossMarkets(rawStock);
        var targetMkt = mkt || (found && found.market) || null;
        var row = found ? {ticker:found.company[0], name:found.company[1], quote:{}} : {ticker:rawStock, name:rawStock, quote:{}};
        if (isCompactViewport()) setCollapsed(false, false);
        if (rawSector) state.sectorKey = rawSector;
        openCompanyDetail(row, {
          market: targetMkt,
          syncFeed: !rawTab,
          prevLevel: rawSector ? 'sectors' : (targetMkt ? 'companies' : 'indexes'),
          skipHistory: true
        });
        if (rawTab) applyFeedTabFromUrl(tabMode, initPage);
      } else if (wantSectors) {
        if (isCompactViewport()) setCollapsed(false, false);
        openSectorsView(getSectorMeta(rawSector) ? rawSector : '', {
          sectorIndex: mkt ? mkt.key : 'all',
          skipHistory: true
        });
        applyFeedTabFromUrl(tabMode, initPage);
      } else if (mkt && wantChart) {
        if (isCompactViewport()) setCollapsed(false, false);
        openIndexDetail(mkt, {prevLevel:'companies', syncFeed:false, skipHistory:true});
        applyFeedTabFromUrl(tabMode, initPage);
      } else if (mkt) {
        if (isCompactViewport()) setCollapsed(false, false);
        openMarketGrid(mkt, {
          indexSector: getSectorMeta(rawSector) ? rawSector : 'all',
          skipHistory: true
        });
        applyFeedTabFromUrl(tabMode, initPage);
      } else {
        openIndexGrid({skipHistory:true});
        applyFeedTabFromUrl(tabMode, initPage);
      }
      syncControlButtons();
      var title = computeDocumentTitle();
      if (document.title !== title) document.title = title;
    } finally {
      historyCtrl.restoring = false;
    }
    if (isInit) syncUrlState('replace');
  }

  function openIndexGrid(options) {
    setViewLevel('indexes');
    if (!(options && options.skipHistory)) syncUrlState('push');
    renderIndexTileGrid();
    fetchAllIndexes(state.range, false).then(function () {
      if (state.viewLevel === 'indexes') renderIndexTileGrid(true);
    }).catch(function () {});
  }

  function openMarketGrid(market, options) {
    if (!market) return;
    var changedMarket = state.market && state.market.key !== market.key;
    state.market = market;
    state.companyLimit = 23;
    if (options && options.indexSector !== undefined) state.indexSector = options.indexSector || 'all';
    else if (changedMarket) state.indexSector = 'all';
    populateIndexSectorSelect(market);
    var searchEl = el('market-constituent-search');
    if (searchEl) {
      if (changedMarket) searchEl.value = '';
      searchEl.placeholder = 'Search in ' + (market.display || market.name) + '…';
    }
    setViewLevel('companies');
    if (!(options && options.skipHistory)) syncUrlState('push');
    var key = market.key + '|' + state.range;
    var cached = state.quotes[key];
    if (cached && cached.data) {
      if (state.companyDisplay === 'grid') renderCompanyTileGrid(cached.data);
      else renderRows(cached.data);
    } else {
      if (state.companyDisplay === 'grid') renderCompanyTileGrid([]);
      else renderRows([]);
    }
    getQuotes(market, !!(options && options.fresh)).then(function (entries) {
      if (state.market === market && state.viewLevel === 'companies') {
        if (state.companyDisplay === 'grid') renderCompanyTileGrid(entries, true);
        else renderRows(entries);
      }
    }).catch(function () {
      if (state.market === market) text('market-constituent-summary', 'Quote refresh unavailable. Previously received data is retained.');
    });
  }

  function openIndexDetail(market, options) {
    if (!market) return;
    state.market = market;
    state.detailPrevLevel = (options && options.prevLevel) || (state.viewLevel === 'companies' ? 'companies' : 'indexes');
    setViewLevel('detail');
    selectEntity({type:'index', name:market.name, symbol:market.symbol}, options);
    if (!(options && options.skipHistory)) syncUrlState('push');
    getQuotes(market, false).then(function () {
      if (state.viewLevel === 'detail' && state.market === market) renderDetailHops();
    }).catch(function () {});
  }

  function openCompanyDetail(row, options) {
    if (options && options.market) state.market = options.market;
    else if (!state.market) {
      var found = findCompanyAcrossMarkets(row.ticker);
      if (found) state.market = found.market;
    }
    if (options && options.prevLevel) state.detailPrevLevel = options.prevLevel;
    else if (state.viewLevel !== 'detail') state.detailPrevLevel = state.viewLevel;
    setViewLevel('detail');
    selectEntity({
      type:'company',
      name:row.name + ' (' + row.ticker + ')',
      companyName:row.name,
      marketName:state.market && state.market.name,
      symbol:row.ticker,
      quote:row.quote || {}
    }, options);
    if (!(options && options.skipHistory)) syncUrlState('push');
    if (state.market) {
      var mkt = state.market;
      getQuotes(mkt, false).then(function () {
        if (state.viewLevel === 'detail' && state.market === mkt) renderDetailHops();
      }).catch(function () {});
    } else {
      renderDetailHops();
    }
  }

  function stepBackFromDetail() {
    if (state.detailPrevLevel === 'sectors') openSectorsView(state.sectorKey || '');
    else if (state.detailPrevLevel === 'companies' && state.market) openMarketGrid(state.market);
    else openIndexGrid();
  }

  function setRange(newRange) {
    if (!Object.prototype.hasOwnProperty.call(ranges, newRange) || state.range === newRange) return;
    state.range = newRange;
    syncControlButtons();
    saveView();
    fetchAllIndexes(newRange, false).then(function () {
      if (state.viewLevel === 'indexes') renderIndexTileGrid(true);
    }).catch(function () {});
    if (state.viewLevel === 'indexes') {
      renderIndexTileGrid(true);
    } else if (state.viewLevel === 'sectors') {
      renderSectorDeck();
      fetchAllSectorQuotes(newRange, false).then(function () {
        if (state.viewLevel === 'sectors' && state.range === newRange) renderSectorDeck();
      }).catch(function () {});
    } else if (state.viewLevel === 'companies' && state.market) {
      var mkt = state.market;
      getQuotes(mkt, false).then(function (entries) {
        if (state.market === mkt && state.range === newRange && state.viewLevel === 'companies') {
          if (state.companyDisplay === 'grid') renderCompanyTileGrid(entries, true);
          else renderRows(entries);
        }
      }).catch(function () {});
    } else if (state.viewLevel === 'detail' && state.entity) {
      selectEntity(state.entity, {syncFeed:false});
      if (state.market) {
        var dmkt = state.market;
        getQuotes(dmkt, false).then(function () {
          if (state.viewLevel === 'detail' && state.market === dmkt && state.range === newRange) renderDetailHops();
        }).catch(function () {});
      }
    }
  }

  function updateRows(fresh) {
    var market = state.market, range = state.range;
    if (!market) return Promise.resolve();
    return getQuotes(market, fresh).then(function(entries) {
      if (state.market === market && state.range === range) {
        if (state.viewLevel === 'companies' && state.companyDisplay === 'grid') renderCompanyTileGrid(entries, true);
        else renderRows(entries);
      }
    }).catch(function() { if (state.market === market && state.range === range) text('market-constituent-summary', 'Quote refresh unavailable. Previously received data is retained.'); });
  }
  function loadMarket(market, company, options) {
    if (company) openCompanyDetail({ticker:company[0], name:company[1], quote:{}}, Object.assign({}, options || {}, {market:market}));
    else openMarketGrid(market, options);
  }
  function loadCompany(row, options) { openCompanyDetail(row, options); }
  function refresh(fresh) {
    if (!visible) return;
    fetchAllIndexes('1d', fresh).then(function () {
      if (state.viewLevel === 'indexes' && state.range === '1d') renderIndexTileGrid(true);
    }).catch(function () { text('market-refresh', 'Market cache unavailable.'); });
    if (state.range !== '1d') {
      fetchAllIndexes(state.range, fresh).then(function () {
        if (state.viewLevel === 'indexes') renderIndexTileGrid(true);
      }).catch(function () {});
    }
    refreshPinnedQuotes();
    var market = state.market, entity = state.entity, range = state.range;
    if (market && state.viewLevel === 'companies') {
      getQuotes(market, fresh).then(function (entries) {
        if (state.market === market && state.range === range && state.viewLevel === 'companies') {
          if (state.companyDisplay === 'grid') renderCompanyTileGrid(entries, true);
          else renderRows(entries);
        }
      }).catch(function () {});
    }
    if (entity && state.viewLevel === 'detail') {
      getFeed(entity.symbol, range, fresh).then(function (record) {
        if (state.entity === entity && state.range === range && state.viewLevel === 'detail') renderDetail(entity, record);
      }).catch(function () {});
    }
  }
  function schedulePoll(delay) {
    window.clearTimeout(pollTimer);
    if (!visible) return;
    pollTimer = window.setTimeout(function () {
      refresh(true);
      schedulePoll();
    }, delay === undefined ? 60000 + Math.random() * 20000 : delay);
  }
  function init() {
    initVisitedTracking();
    if (!el('market-strip') || !markets.length) {
      setupTopBar();
      return;
    }
    setupNewsLayout(); createPreviewRail(); renderPinnedBar();
    var companyPin = el('market-company-pin');
    if (companyPin) companyPin.addEventListener('click', function () {
      if (state.entity && state.entity.type === 'company') togglePin(state.entity.symbol);
    });
    var tipDismiss = el('feed-tip-dismiss'), tipAlert = el('feed-tip-alert');
    try { if (tipAlert && localStorage.getItem('trader-news.tip-dismissed.v1') === '1') tipAlert.classList.add('noshow'); } catch (_) {}
    if (tipDismiss && tipAlert) {
      tipDismiss.addEventListener('click', function () {
        tipAlert.classList.add('noshow');
        try { localStorage.setItem('trader-news.tip-dismissed.v1', '1'); } catch (_) {}
      });
    }
    var algoToggle = el('feed-algo-toggle'), algoPanel = el('feed-algo-panel');
    if (algoToggle && algoPanel) {
      algoToggle.addEventListener('click', function () {
        var open = algoPanel.classList.toggle('noshow');
        algoToggle.textContent = open ? 'How ranking works ▾' : 'How ranking works ▴';
        algoToggle.setAttribute('aria-expanded', open ? 'false' : 'true');
      });
    }
    var previewExpand = el('market-preview-expand');
    if (previewExpand) previewExpand.addEventListener('click', function () { setCollapsed(false, true); });
    var allBtn = el('feed-mode-all'), companyBtn = el('feed-mode-company');
    if (allBtn) allBtn.addEventListener('click', function () { showGeneralArticles(); });
    if (companyBtn) companyBtn.addEventListener('click', function () { showAllCompanyArticles(); });
    ['macro', 'opinions', 'technical', 'podcasts'].forEach(function (mode) {
      var btn = el('feed-mode-' + mode);
      if (btn) btn.addEventListener('click', function () { showCategoryBoard(mode); });
    });

    /* Global range buttons (explorer bar + detail chart bar) */
    document.querySelectorAll('#market-grid-ranges .mkt-grange-btn').forEach(function (btn) {
      btn.addEventListener('click', function () { setRange(btn.dataset.range); });
    });
    Object.keys(ranges).forEach(function (range) {
      var button = el('market-range-' + range);
      if (button) button.addEventListener('click', function () { setRange(range); });
    });

    /* Mode switch: Global Indexes vs Companies by Sector */
    document.querySelectorAll('#market-mode-switch .mkt-mode-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (btn.dataset.mode === 'sectors') {
          var carryIdx = (state.viewLevel === 'companies' && state.market) ? state.market.key : 'all';
          openSectorsView('', { sectorIndex: carryIdx });
        } else openIndexGrid();
      });
    });

    /* Sector controls: region, index filter, sort, and live search */
    populateSectorIndexSelect();
    document.querySelectorAll('#market-sector-controls .mkt-sreg-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.sectorRegion = btn.dataset.sregion || 'all';
        populateSectorIndexSelect();
        syncControlButtons();
        syncUrlState('push');
        renderSectorDeck();
      });
    });
    var sectorIndexSel = el('market-sector-index');
    if (sectorIndexSel) {
      sectorIndexSel.addEventListener('change', function () {
        state.sectorIndex = sectorIndexSel.value || 'all';
        syncControlButtons();
        syncUrlState('push');
        renderSectorDeck();
      });
    }
    var indexSectorSel = el('market-index-sector');
    if (indexSectorSel) {
      indexSectorSel.addEventListener('change', function () {
        state.indexSector = indexSectorSel.value || 'all';
        state.companyLimit = 23;
        syncControlButtons();
        syncUrlState('push');
        if (state.market) {
          var cached = state.quotes[state.market.key + '|' + state.range];
          var entries = (cached && cached.data) || [];
          if (state.companyDisplay === 'grid') renderCompanyTileGrid(entries, true);
          else renderRows(entries);
        }
      });
    }
    document.querySelectorAll('#market-sector-controls .mkt-ssort-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.sectorSort = btn.dataset.ssort || 'marketCap';
        syncControlButtons();
        renderSectorDeck();
      });
    });
    var sectorSearch = el('market-sector-search');
    if (sectorSearch) {
      sectorSearch.addEventListener('input', function () {
        state.sectorSearch = sectorSearch.value || '';
        renderSectorDeck();
      });
    }

    /* Level 0 region / pinned filters & global search */
    document.querySelectorAll('#market-level0-controls .mkt-region-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.region = btn.dataset.region || 'all';
        state.globalSearch = '';
        var inp = el('market-global-search'); if (inp) inp.value = '';
        syncControlButtons();
        saveView();
        syncUrlState('push');
        renderIndexTileGrid();
      });
    });
    var globalSearch = el('market-global-search');
    if (globalSearch) {
      globalSearch.addEventListener('input', function () {
        state.globalSearch = globalSearch.value || '';
        renderIndexTileGrid(true);
      });
    }

    /* Level 1 sort, grid/list toggle, index chart button, show more */
    document.querySelectorAll('#market-level1-controls .mkt-csort-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.companySort = btn.dataset.sort || 'move';
        state.companyLimit = 23;
        state.filter = state.companySort === 'gainers' ? 'gainers' : state.companySort === 'losers' ? 'losers' : 'all';
        state.sort = state.companySort === 'marketCap' ? 'marketCap' : 'move';
        state.sortDirection = state.companySort === 'losers' ? 'asc' : 'desc';
        updateSortButtons();
        syncControlButtons();
        saveView();
        if (state.market) {
          var cached = state.quotes[state.market.key + '|' + state.range];
          var entries = (cached && cached.data) || [];
          if (state.companyDisplay === 'grid') renderCompanyTileGrid(entries, true);
          else renderRows(entries);
        }
      });
    });
    document.querySelectorAll('#market-level1-controls .mkt-view-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.companyDisplay = btn.dataset.view === 'list' ? 'list' : 'grid';
        setViewLevel('companies');
        if (state.market) {
          var cached = state.quotes[state.market.key + '|' + state.range];
          var entries = (cached && cached.data) || [];
          if (state.companyDisplay === 'grid') renderCompanyTileGrid(entries);
          else renderRows(entries);
        }
      });
    });
    var idxChartBtn = el('market-index-chart-btn');
    if (idxChartBtn) idxChartBtn.addEventListener('click', function () {
      if (state.market) openIndexDetail(state.market, {prevLevel:'companies'});
    });
    var moreBtn = el('market-grid-more');
    if (moreBtn) moreBtn.addEventListener('click', function () {
      state.companyLimit += 24;
      if (state.market) {
        var cached = state.quotes[state.market.key + '|' + state.range];
        renderCompanyTileGrid((cached && cached.data) || [], true);
      }
    });

    /* Level 2 Back & Index Chart close */
    var detailBack = el('market-detail-back');
    if (detailBack) detailBack.addEventListener('click', stepBackFromDetail);
    var detailClose = el('market-company-detail-close');
    if (detailClose) detailClose.addEventListener('click', function () {
      if (state.market) openIndexDetail(state.market, {prevLevel:state.detailPrevLevel});
    });

    /* List panel filters & column sorts */
    ['all','gainers','losers'].forEach(function (filter) {
      var button = el('market-filter-' + filter);
      if (button) button.addEventListener('click', function () {
        state.filter = filter; saveView();
        document.querySelectorAll('.market-constituent-tools .market-filter').forEach(function (b) {
          b.classList.toggle('is-selected', b === button);
        });
        updateRows(false);
      });
    });
    var listSearch = el('market-constituent-search');
    if (listSearch) listSearch.addEventListener('input', function () {
      state.companyLimit = 23;
      saveView();
      if (!state.market) return;
      var cached = state.quotes[state.market.key + '|' + state.range];
      if (cached && cached.data) {
        if (state.companyDisplay === 'grid') renderCompanyTileGrid(cached.data, true);
        else renderRows(cached.data);
      } else {
        updateRows(false);
      }
    });
    var sortKeys = ['name','price','day','move','market-cap','pe','yield'];
    sortKeys.forEach(function (key) {
      var button = el('market-sort-' + key);
      if (button) button.addEventListener('click', function () {
        var sort = key === 'market-cap' ? 'marketCap' : key;
        if (state.sort === sort) state.sortDirection = state.sortDirection === 'asc' ? 'desc' : 'asc';
        else { state.sort = sort; state.sortDirection = sort === 'name' ? 'asc' : 'desc'; }
        updateSortButtons(); saveView(); updateRows(false);
      });
    });
    el('market-toggle').addEventListener('click', function () {
      var strip = el('market-strip');
      setCollapsed(!strip.classList.contains('is-collapsed'), true);
    });
    var slimBtn = el('market-slim');
    if (slimBtn) slimBtn.addEventListener('click', function () {
      var layout = document.querySelector('.trader-layout');
      setSlim(!(layout && layout.classList.contains('is-market-slim')), true);
    });
    try {
      if (localStorage.getItem('trader-news.pane-slim.v1') === '1') setSlim(true, false);
    } catch (_) {}
    var expandBtn = el('market-expand');
    if (expandBtn) expandBtn.addEventListener('click', function () {
      var layout = document.querySelector('.trader-layout');
      setExpanded(!(layout && layout.classList.contains('is-market-expanded')), {pushHistory:true});
      if (state.viewLevel === 'sectors') renderSectorDeck();
    });

    /* Click any ticker pill inside a Blend C5 feed card to open it in Markets */
    document.addEventListener('click', function (ev) {
      var btn = ev.target && ev.target.closest ? ev.target.closest('[data-ticker]') : null;
      if (btn && btn.dataset.ticker) {
        selectSymbolFromFeed(btn.dataset.ticker);
      }
    });

    /* Keyboard Escape pops up one explorer level, or exits full-width explorer */
    document.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Escape') return;
      var tag = ev.target && ev.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      if (state.viewLevel === 'detail') stepBackFromDetail();
      else if (state.viewLevel === 'sectors' && state.sectorKey) openSectorsView('');
      else if (state.viewLevel === 'sectors') openIndexGrid();
      else if (state.viewLevel === 'companies') openIndexGrid();
      else {
        var layout = document.querySelector('.trader-layout');
        if (layout && layout.classList.contains('is-market-expanded')) setExpanded(false, {pushHistory:true});
      }
    });

    window.addEventListener('popstate', function () {
      applyUrlState(window.location.search, false);
    });

    document.addEventListener('visibilitychange', function () {
      visible = !document.hidden;
      window.clearTimeout(pollTimer);
      if (visible) schedulePoll(Math.random() * 3000);
    });

    /* Restore preferences, always landing cleanly on Level 0 Global Indexes chart grid */
    var saved = savedView();
    if (Object.prototype.hasOwnProperty.call(ranges, saved.range)) state.range = saved.range;
    if (['all','gainers','losers'].indexOf(saved.filter) >= 0) state.filter = saved.filter;
    if (['move','name','price','day','marketCap','pe','yield'].indexOf(saved.sort) >= 0) state.sort = saved.sort;
    if (saved.sortDirection === 'asc' || saved.sortDirection === 'desc') state.sortDirection = saved.sortDirection;
    if (['all','macro','opinions','technical','company','podcasts'].indexOf(saved.feedMode) >= 0) state.feedMode = saved.feedMode;
    if (saved.companyScope === 'selected' || saved.companyScope === 'all') state.companyScope = saved.companyScope;
    if (['marketCap','move','gainers','losers'].indexOf(saved.companySortV2) >= 0) state.companySort = saved.companySortV2;
    if (saved.companyDisplay === 'list' || saved.companyDisplay === 'grid') state.companyDisplay = saved.companyDisplay;
    if (listSearch && typeof saved.search === 'string') listSearch.value = saved.search;
    document.querySelectorAll('.market-constituent-tools .market-filter').forEach(function (button) {
      button.classList.toggle('is-selected', button.id === 'market-filter-' + state.filter);
    });
    updateSortButtons();
    var isCompact = isCompactViewport();
    var startCollapsed = isCompact ? (typeof saved.collapsed === 'boolean' ? saved.collapsed : true) : false;
    setCollapsed(startCollapsed, false);

    state.market = markets[0];
    setViewLevel('indexes');
    renderIndexTileGrid(true);

    if (isHomeFeedPage()) {
      bindUniversalFilterBar();
      applyUrlState(window.location.search, true);
      window.setTimeout(function () {
        ensureCompanyBatch(false).catch(function () {});
        ensureAllCorpus(false).catch(function () {});
      }, 350);
    }
    refresh(); schedulePoll();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();

/* Podcast quick-jump pills: open verified Spotify & Apple Podcasts deep links (never broken /search/ URLs). */
(function () {
  var SPOTIFY_SVG = '<svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm4.58 14.42a.75.75 0 0 1-1.03.25c-2.82-1.72-6.37-2.11-10.55-1.15a.75.75 0 1 1-.33-1.46c4.57-1.05 8.5-.6 11.66 1.33a.75.75 0 0 1 .25 1.03zm1.22-2.72a.94.94 0 0 1-1.29.31c-3.23-1.98-8.15-2.56-11.97-1.4a.94.94 0 1 1-.55-1.8c4.36-1.32 9.79-.68 13.5 1.6a.94.94 0 0 1 .31 1.29zm.1-2.83C14.03 8.57 7.64 8.36 3.94 9.48a1.12 1.12 0 1 1-.65-2.15c4.25-1.29 11.31-1.04 15.77 1.61a1.12 1.12 0 0 1-1.16 1.93z"/></svg>';
  var APPLE_SVG = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="11" r="2.2"/><path d="M12 13.5V21"/><path d="M7.5 16.2a7 7 0 1 1 9 0"/><path d="M9.6 13.8a3.8 3.8 0 1 1 4.8 0"/></svg>';
  var EXT_SVG = '<svg class="pod-listen-ext" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>';
  var POD_HOST_RE = /(?:^|\.)(?:podcasts\.apple\.com|open\.spotify\.com|omny\.fm|transistor\.fm|megaphone\.fm|simplecast\.com|overcast\.fm|pocketcasts\.com|acquired\.fm)$/i;
  var podLinksCache = {};

  function escAttr(s) {
    return String(s || '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function isPodcastUrl(href) {
    if (!href) return false;
    try {
      var u = new URL(href, window.location.origin);
      if (u.hostname.indexOf('open.spotify.com') >= 0) {
        return /^\/(?:episode|show)\//i.test(u.pathname);
      }
      return POD_HOST_RE.test(u.hostname);
    } catch (_) { return false; }
  }

  function renderListenPills(row, info) {
    var sp = info && info.spotifyUrl && /^https:\/\/open\.spotify\.com\/(?:episode|show)\//i.test(info.spotifyUrl) ? info.spotifyUrl : '';
    var ap = info && info.appleUrl && /^https:\/\/podcasts\.apple\.com\//i.test(info.appleUrl) ? info.appleUrl : '';
    if (!sp && !ap) {
      row.style.display = 'none';
      row.innerHTML = '';
      return;
    }
    row.style.display = '';
    var spTitle = (info && info.spotifyMatch === 'episode') ? 'Listen to episode on Spotify' : 'Open show on Spotify';
    var html = '<span class="pod-listen-lbl">Listen:</span>';
    if (sp) {
      html += '<a class="pod-listen-pill is-spotify" href="' + escAttr(sp) + '" target="_blank" rel="noopener" title="' + escAttr(spTitle) + '">' +
        SPOTIFY_SVG + '<span>Spotify</span>' + EXT_SVG + '</a>';
    }
    if (ap) {
      html += '<a class="pod-listen-pill is-apple" href="' + escAttr(ap) + '" target="_blank" rel="noopener" title="Listen on Apple Podcasts">' +
        APPLE_SVG + '<span>Apple Podcasts</span>' + EXT_SVG + '</a>';
    }
    row.innerHTML = html;
  }

  function seedInfoFromHref(href) {
    var isApple = /podcasts\.apple\.com\/[^?\s]+\/id\d+/i.test(href || '');
    var isSpotify = /open\.spotify\.com\/(?:episode|show)\/[A-Za-z0-9]{22}/i.test(href || '');
    return {
      spotifyUrl: isSpotify ? href : '',
      spotifyMatch: /open\.spotify\.com\/episode\//i.test(href || '') ? 'episode' : (isSpotify ? 'show' : 'none'),
      appleUrl: isApple ? href : '',
      appleMatch: isApple ? 'episode' : 'none'
    };
  }

  function resolvePendingRows(pending) {
    if (!pending.length) return;
    var toFetch = [];
    var byUrl = {};
    for (var i = 0; i < pending.length; i++) {
      var p = pending[i];
      if (podLinksCache[p.url]) {
        renderListenPills(p.row, podLinksCache[p.url]);
      } else {
        if (!byUrl[p.url]) {
          byUrl[p.url] = [];
          toFetch.push({ url: p.url, title: p.title, source: p.source });
        }
        byUrl[p.url].push(p.row);
      }
    }
    if (!toFetch.length) return;
    fetch('/podcast-links', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items: toFetch })
    })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !data.ok || !data.links) return;
        Object.keys(data.links).forEach(function (u) {
          podLinksCache[u] = data.links[u];
          var rows = byUrl[u] || [];
          for (var j = 0; j < rows.length; j++) {
            renderListenPills(rows[j], data.links[u]);
          }
        });
      })
      .catch(function () {});
  }

  function buildListenRow(title, showName, href, pending) {
    var row = document.createElement('div');
    row.className = 'pod-listen-row';
    var seed = seedInfoFromHref(href);
    renderListenPills(row, podLinksCache[href] || seed);
    if (pending && (!seed.spotifyUrl || !seed.appleUrl)) {
      pending.push({ row: row, url: href, title: String(title || '').trim(), source: String(showName || '').trim() });
    }
    return row;
  }

  function enhancePodcastCards(scope) {
    var root = scope || document;
    var cards = root.querySelectorAll ? root.querySelectorAll('.feed-card') : [];
    var pending = [];
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      if (card.dataset.podLinksDone === '1') continue;
      var hl = card.querySelector('.feed-hl a');
      if (!hl) continue;
      var href = hl.getAttribute('href') || '';
      var isPod = !!card.querySelector('.feed-pill.is-podcast') || isPodcastUrl(href);
      if (!isPod) continue;
      card.dataset.podLinksDone = '1';
      var showEl = card.querySelector('.feed-meta-sub');
      var showName = showEl ? showEl.textContent : '';
      var row = buildListenRow(hl.textContent, showName, href, pending);
      var foot = card.querySelector('.feed-foot');
      if (row && foot) {
        row.classList.add('is-inline-foot');
        var moreBtn = foot.querySelector('.mob-more-btn');
        var mobAge = foot.querySelector('.mob-age');
        var anchor = mobAge || moreBtn;
        if (anchor && anchor.parentNode === foot) {
          foot.insertBefore(row, anchor);
        } else {
          foot.appendChild(row);
        }
      } else {
        var host = card.querySelector('.feed-content') || card.querySelector('.feed-body');
        if (row && host) host.appendChild(row);
      }
    }
    var fat = root.querySelector ? root.querySelector('table.fatitem') : null;
    if (fat && fat.dataset.podLinksDone !== '1') {
      var itemLink = fat.querySelector('.titleline > a');
      var itemHref = itemLink ? (itemLink.getAttribute('href') || '') : '';
      if (itemLink && isPodcastUrl(itemHref)) {
        fat.dataset.podLinksDone = '1';
        var itemRow = buildListenRow(itemLink.textContent, '', itemHref, pending);
        var subTd = fat.querySelector('td.subtext');
        if (itemRow && subTd) subTd.appendChild(itemRow);
      }
    }
    resolvePendingRows(pending);
  }

  function bootPodcastPills() {
    enhancePodcastCards(document);
    var target = document.getElementById('hnmain') || document.body;
    if (!target || typeof MutationObserver === 'undefined') return;
    var scheduled = false;
    var mo = new MutationObserver(function () {
      if (scheduled) return;
      scheduled = true;
      window.requestAnimationFrame(function () {
        scheduled = false;
        enhancePodcastCards(target);
      });
    });
    mo.observe(target, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bootPodcastPills);
  else bootPodcastPills();
})();

/* Related stories & stock ticker links on /item?id=... pages to reduce single-page bounces. */
(function () {
  if (window.location.pathname !== '/item') return;
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function tokenize(s) {
    return String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim().split(/\s+/).filter(function (w) { return w.length >= 4; });
  }
  function run() {
    if (document.querySelector('.item-related-ssr')) return;
    var fat = document.querySelector('table.fatitem');
    if (!fat || document.getElementById('tn-item-related')) return;
    var titleEl = fat.querySelector('.titleline > a');
    var curTitle = titleEl ? titleEl.textContent.trim() : '';
    var curHref = titleEl ? (titleEl.getAttribute('href') || '') : '';
    var params = new URLSearchParams(window.location.search);
    var curId = params.get('id') || '';
    var words = tokenize(curTitle);

    fetch('/articles.json?limit=90', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !Array.isArray(data.articles)) return;
        var scored = data.articles.filter(function (a) {
          if (!a || !a.title) return false;
          if (curId && String(a.id) === curId) return false;
          if (curHref && a.url === curHref) return false;
          return true;
        }).map(function (a) {
          var s = 0;
          var aWords = tokenize(a.title + ' ' + (a.tags || []).join(' ') + ' ' + (a.symbols || []).join(' ') + ' ' + (a.source || ''));
          for (var i = 0; i < words.length; i++) {
            if (aWords.indexOf(words[i]) >= 0) s += 3;
          }
          return { item: a, score: s };
        });
        scored.sort(function (x, y) { return (y.score - x.score) || ((y.item.time || 0) - (x.item.time || 0)); });
        var picks = scored.slice(0, 5).map(function (x) { return x.item; });
        if (!picks.length) return;

        var box = document.createElement('section');
        box.id = 'tn-item-related';
        box.className = 'item-related-box';
        box.innerHTML =
          '<div class="item-related-head">' +
            '<h3>Keep reading on Trader News</h3>' +
            '<div class="item-related-links"><a href="/">Live Markets</a> · <a href="/movers">Movers</a> · <a href="/mega-caps">Mega-Caps</a> · <a href="/dividends">Dividends</a> · <a href="/value">Value</a></div>' +
          '</div>' +
          '<div class="item-related-list">' +
          picks.map(function (a) {
            var href = a.id ? ('/item?id=' + encodeURIComponent(a.id)) : (a.url || '/');
            var cat = a.category ? ('<span class="item-related-cat">' + esc(a.category) + '</span>') : '';
            var src = a.source ? ('<span>' + esc(a.source) + '</span>') : '';
            return '<a class="item-related-row" href="' + esc(href) + '">' +
              '<span class="item-related-title">' + esc(a.title) + '</span>' +
              '<span class="item-related-meta">' + cat + src + '</span>' +
            '</a>';
          }).join('') +
          '</div>';
        var bigboxTd = document.querySelector('#bigbox > td') || fat.parentNode;
        if (bigboxTd) bigboxTd.appendChild(box);
      })
      .catch(function () {});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run);
  else run();
})();
