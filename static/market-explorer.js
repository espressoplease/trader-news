/* Native market explorer. All prices and history come from the server cache. */
(function () {
  var markets = window.FINANCE_MARKETS || [];
  var ranges = { '1d':'1D', '5d':'5D', '1mo':'1M', '3mo':'3M', '6mo':'6M', 'ytd':'YTD', '1y':'1Y', '5y':'5Y' };
  var byKey = {}, state = { market:null, entity:null, range:'1d', filter:'all', sort:'move', sortDirection:'desc', feedMode:'all', companyScope:'all', token:0, articleToken:0, feeds:{}, quotes:{}, quotePromise:null };
  var pollTimer, visible = !document.hidden;
  markets.forEach(function (market) { byKey[market.key] = market; });
  var viewStorageKey = 'trader-news.market-view.v1';
  function savedView() {
    try { var value = JSON.parse(localStorage.getItem(viewStorageKey)); return value && typeof value === 'object' ? value : {}; } catch (_) { return {}; }
  }
  function saveView() {
    if (!state.market || !state.entity) return;
    try { localStorage.setItem(viewStorageKey, JSON.stringify({
      market:state.market.key, symbol:state.entity.symbol, range:state.range,
      filter:state.filter, sort:state.sort, sortDirection:state.sortDirection,
      feedMode:state.feedMode, companyScope:state.companyScope,
      search:el('market-constituent-search').value,
      collapsed:el('market-strip').classList.contains('is-collapsed')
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
    if (brandSpan) {
      var hnName = brandSpan.querySelector('.hnname');
      if (hnName) left.appendChild(hnName);
      while (brandSpan.firstChild) navWrap.appendChild(brandSpan.firstChild);
    }
    inner.appendChild(left);
    inner.appendChild(navWrap);
    if (accountSpan) {
      var sep = document.createElement('span'); sep.className = 'trader-topbar-sep'; sep.textContent = '|'; sep.setAttribute('aria-hidden', 'true');
      var acctWrap = document.createElement('span'); acctWrap.className = 'trader-topbar-account';
      while (accountSpan.firstChild) acctWrap.appendChild(accountSpan.firstChild);
      inner.appendChild(sep);
      inner.appendChild(acctWrap);
    }
    bar.appendChild(inner);
    document.body.insertBefore(bar, document.body.firstChild);
    document.body.classList.add('has-trader-topbar');
  }
  function setupNewsLayout() {
    if (location.pathname !== '/' && location.pathname !== '/news') return;
    var main = el('hnmain'), strip = el('market-strip');
    if (!main || !strip || !main.parentNode) return;
    setupTopBar();
    var layout = document.createElement('div'), newsPane = document.createElement('main'), marketPane = document.createElement('aside');
    layout.className = 'trader-layout'; newsPane.className = 'trader-news-pane'; marketPane.className = 'trader-market-pane';
    main.parentNode.insertBefore(layout, main);
    layout.appendChild(newsPane); layout.appendChild(marketPane);
    newsPane.appendChild(main); marketPane.appendChild(strip);
    var sidebarAd = el('sponsor-sidebar');
    if (sidebarAd) marketPane.appendChild(sidebarAd);
    var feedCell = document.querySelector('#bigbox > td');
    if (!feedCell) return;
    var panel = document.createElement('section'); panel.id = 'company-articles'; panel.className = 'company-articles';
    panel.setAttribute('aria-live', 'polite');
    var intro = el('feed-intro');
    if (intro && intro.parentNode === feedCell) feedCell.insertBefore(panel, intro.nextSibling);
    else feedCell.insertBefore(panel, feedCell.firstChild);
  }
  function updateFeedModeUI(customStatus) {
    var allBtn = el('feed-mode-all'), companyBtn = el('feed-mode-company'), status = el('feed-mode-status');
    var selectedCompany = state.entity && state.entity.type === 'company' ? state.entity : null;
    if (allBtn) {
      allBtn.classList.toggle('is-active', state.feedMode === 'all');
      allBtn.setAttribute('aria-pressed', state.feedMode === 'all' ? 'true' : 'false');
    }
    if (companyBtn) {
      companyBtn.classList.toggle('is-active', state.feedMode === 'company');
      companyBtn.setAttribute('aria-pressed', state.feedMode === 'company' ? 'true' : 'false');
      companyBtn.textContent = (state.feedMode === 'company' && state.companyScope === 'selected' && selectedCompany) ? 'Company stories · ' + selectedCompany.symbol : 'Company stories';
    }
    if (status) {
      if (customStatus) status.textContent = customStatus;
      else if (state.feedMode === 'all') status.textContent = 'Showing all stories';
      else if (state.companyScope === 'selected' && selectedCompany) status.textContent = 'Showing ' + (selectedCompany.companyName || selectedCompany.name) + ' (' + selectedCompany.symbol + ') stories';
      else status.textContent = 'Showing all company-specific stories';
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
      loadMarket(match.market, match.company);
      return;
    }
    selectEntity({type:'company', name:symbol, companyName:symbol, symbol:symbol, quote:{}});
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
    if (match) loadMarket(match.market, match.company, {syncFeed:false});
    else selectEntity({type:'company', name:symbol, companyName:symbol, symbol:symbol, quote:{}}, {syncFeed:false});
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
  function renderArticleRow(article, showTickers) {
    var row = document.createElement('article'); row.className = 'company-article';
    var body = document.createElement('div'); body.className = 'company-article-body';
    var headline = document.createElement('div'); headline.className = 'company-article-headline';
    var link = document.createElement('a'); link.className = 'company-article-link'; link.href = article.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.textContent = article.title;
    headline.appendChild(link);
    if (showTickers && Array.isArray(article.symbols) && article.symbols.length) {
      article.symbols.forEach(function (sym) {
        var badge = document.createElement('button');
        badge.type = 'button'; badge.className = 'ticker-badge'; badge.textContent = sym;
        badge.title = 'Filter stories and chart for ' + sym;
        badge.addEventListener('click', function () { selectSymbolFromFeed(sym); });
        headline.appendChild(badge);
      });
    }
    var host = hostname(article.url);
    if (host) {
      var domain = document.createElement('span'); domain.className = 'company-article-domain'; domain.textContent = ' (' + host + ')';
      headline.appendChild(domain);
    }
    var meta = document.createElement('div'); meta.className = 'company-article-meta';
    meta.textContent = [article.source, article.time ? new Date(article.time * 1000).toLocaleDateString(undefined, {month:'short', day:'numeric', year:'numeric'}) : ''].filter(Boolean).join(' · ');
    body.appendChild(headline); body.appendChild(meta);
    row.appendChild(body);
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

    var searchWrap = document.createElement('div'); searchWrap.className = 'company-search-wrap';
    var searchInput = document.createElement('input');
    searchInput.id = 'company-articles-search'; searchInput.type = 'search'; searchInput.className = 'company-search-input';
    searchInput.placeholder = 'Search company name, ticker, or topic…'; searchInput.autocomplete = 'off';
    searchInput.value = companySearchQuery;
    var clearBtn = document.createElement('button');
    clearBtn.type = 'button'; clearBtn.className = 'company-search-clear' + (companySearchQuery ? '' : ' noshow');
    clearBtn.textContent = '×'; clearBtn.title = 'Clear search';
    searchWrap.appendChild(searchInput); searchWrap.appendChild(clearBtn);
    panel.appendChild(searchWrap);

    var filtersBar = document.createElement('div'); filtersBar.className = 'company-filters-bar';
    var regionGroup = document.createElement('div'); regionGroup.className = 'company-filter-group';
    var sortGroup = document.createElement('div'); sortGroup.className = 'company-filter-group company-sort-group';
    filtersBar.appendChild(regionGroup); filtersBar.appendChild(sortGroup);
    panel.appendChild(filtersBar);

    var rowWrap = document.createElement('div'); rowWrap.className = 'company-ticker-wrap';
    var chipRow = document.createElement('div'); chipRow.className = 'company-ticker-row';
    rowWrap.appendChild(chipRow);
    panel.appendChild(rowWrap);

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

    function buildGroups(q) {
      var pins = readPins();
      var groupMap = {};
      entries.forEach(function (article) {
        if (!articleMatchesQuery(article, q)) return;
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
      var q = (searchInput.value || '').trim().toLowerCase();
      companySearchQuery = searchInput.value || '';
      clearBtn.classList.toggle('noshow', !q);

      var groups = buildGroups(q);
      var totalStories = groups.reduce(function (sum, g) { return sum + g.articles.length; }, 0);

      chipRow.innerHTML = '';
      var allChip = document.createElement('button');
      allChip.type = 'button'; allChip.className = 'ticker-chip is-active';
      allChip.textContent = 'All companies ';
      var allCount = document.createElement('span'); allCount.className = 'ticker-chip-count'; allCount.textContent = String(groups.length);
      allChip.appendChild(allCount);
      allChip.addEventListener('click', function () {
        if (searchInput.value || companyRegionFilter !== 'all') {
          searchInput.value = '';
          companyRegionFilter = 'all';
          renderFilterControls();
          updateFilteredView();
        }
      });
      chipRow.appendChild(allChip);

      groups.forEach(function (group) {
        var chip = document.createElement('button');
        chip.type = 'button'; chip.className = 'ticker-chip ticker-chip-rich';
        chip.title = group.name + ' (' + group.symbol + ') — jump to stories & show chart';
        chip.appendChild(makeCompanyLogo(group.symbol, group.name, 'is-sm'));
        var labelSpan = document.createElement('span'); labelSpan.className = 'ticker-chip-name'; labelSpan.textContent = group.name;
        var countSpan = document.createElement('span'); countSpan.className = 'ticker-chip-count'; countSpan.textContent = String(group.articles.length);
        chip.appendChild(labelSpan); chip.appendChild(countSpan);
        chip.addEventListener('click', function () { scrollToCompanyGroup(group.symbol); });
        chipRow.appendChild(chip);
      });

      if (q || companyRegionFilter !== 'all') {
        note.textContent = groups.length
          ? 'Showing ' + totalStories + ' stor' + (totalStories === 1 ? 'y' : 'ies') + ' grouped across ' + groups.length + ' compan' + (groups.length === 1 ? 'y' : 'ies') + (q ? ' for "' + searchInput.value.trim() + '"' : '') + '.'
          : 'No matching company stories found. Try clearing filters or searching another company or topic.';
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
    searchInput.addEventListener('input', updateFilteredView);
    clearBtn.addEventListener('click', function () { searchInput.value = ''; searchInput.focus(); updateFilteredView(); });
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
  function showAllCompanyArticles() {
    var panel = el('company-articles'), box = el('bigbox'); if (!panel || !box) return;
    state.feedMode = 'company'; state.companyScope = 'all'; saveView();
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
  function showGeneralArticles() {
    state.articleToken++;
    state.feedMode = 'all'; saveView();
    var box = el('bigbox'); if (box) box.classList.remove('is-company-filtered');
    updateFeedModeUI();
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
    if (record.fundamentalsSourceUrl) { var link=document.createElement('a'); link.href=record.fundamentalsSourceUrl; link.target='_blank'; link.rel='noopener noreferrer'; link.textContent=record.fundamentalsSource; meta.appendChild(link); }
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
    [['Website', info.websiteUrl], ['Yahoo Finance', info.yahooUrl, info.yahooClickUrl], [info.irLabel, info.irUrl, info.irClickUrl], ['Description source', info.profileSourceUrl]].forEach(function (item) {
      if (!item[1]) return;
      var link = document.createElement('a'); link.href = item[1]; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.textContent = item[0];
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
    var width = 640, height = 168, left = 42, right = 10, top = 12, bottom = 26, values = points.map(function (p) { return p.close; }), lo = Math.min.apply(null, values), hi = Math.max.apply(null, values), span = hi - lo || Math.max(Math.abs(hi) * .01, 1);
    var coords = points.map(function (point, i) { return [left + i / (points.length - 1) * (width - left - right), height - bottom - (point.close - lo) / span * (height - top - bottom)]; });
    var line = coords.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '), change = stats(points).move, color = extendedOnly ? '#8b7b6c' : change < 0 ? '#b14b3f' : '#39824a';
    var mid = lo + span / 2, ticks = [[top,hi],[top + (height - top - bottom) / 2,mid],[height - bottom,lo]], grid = ticks.map(function (tick) { return '<line class="market-chart-grid" x1="' + left + '" y1="' + tick[0].toFixed(1) + '" x2="' + (width - right) + '" y2="' + tick[0].toFixed(1) + '" /><text class="market-chart-axis-label" x="2" y="' + (tick[0] + 3).toFixed(1) + '">' + number(tick[1]) + '</text>'; }).join('');
    chart.innerHTML = '<svg viewBox="0 0 640 168" preserveAspectRatio="none" role="img" aria-label="' + label.replace(/"/g, '') + ' chart"><g>' + grid + '</g><polyline class="market-chart-line' + (extendedOnly ? ' is-extended' : '') + '" points="' + line + '" fill="none" stroke="' + color + '" stroke-width="2" /><line class="market-chart-hover-line" x1="0" y1="' + top + '" x2="0" y2="' + (height - bottom) + '" /><circle class="market-chart-hover-dot" cx="0" cy="0" r="3" /><g class="market-chart-tooltip"><rect class="market-chart-tooltip-bg" x="0" y="0" width="174" height="28" rx="2" /><text class="market-chart-tooltip-text" x="7" y="11"> </text><text class="market-chart-tooltip-text" x="7" y="22"> </text></g></svg>';
    var svg = chart.querySelector('svg'), hoverLine = chart.querySelector('.market-chart-hover-line'), hoverDot = chart.querySelector('.market-chart-hover-dot'), tooltip = chart.querySelector('.market-chart-tooltip'), tooltipBg = chart.querySelector('.market-chart-tooltip-bg'), tooltipText = chart.querySelectorAll('.market-chart-tooltip-text');
    var hover = document.createElementNS('http://www.w3.org/2000/svg','rect'); hover.setAttribute('x',left); hover.setAttribute('y',top); hover.setAttribute('width',width-left-right); hover.setAttribute('height',height-top-bottom); hover.setAttribute('fill','transparent'); hover.setAttribute('class','market-chart-hover'); svg.appendChild(hover);
    function hideHover () { tooltip.setAttribute('visibility','hidden'); hoverLine.setAttribute('visibility','hidden'); hoverDot.setAttribute('visibility','hidden'); }
    function showHover (event) {
      var bounds = svg.getBoundingClientRect(), ratio = bounds.width ? (event.clientX - bounds.left) / bounds.width : 0, x = left + Math.max(0,Math.min(1,ratio)) * (width-left-right), index = Math.round((x-left) / (width-left-right) * (points.length-1)), point = points[index], coord = coords[index], tooltipX = Math.max(left,Math.min(width-right-174,coord[0]-87));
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
    var stroke = isNegative ? '#b54236' : '#2f7a44';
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
  function setCollapsed(collapsed, persist) {
    var strip = el('market-strip'); if (!strip) return;
    strip.classList.toggle('is-collapsed', !!collapsed);
    var toggle = el('market-toggle');
    if (toggle) {
      toggle.textContent = collapsed ? 'Expand ▾' : 'Collapse ▴';
      toggle.title = collapsed ? 'Expand market explorer' : 'Collapse market explorer';
      toggle.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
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
        title: 'Expand ' + market.name,
        pinned: false,
        onClick: function () {
          setCollapsed(false, true);
          loadMarket(market);
        }
      });
      rail.appendChild(chip);
      if (indexRecords[market.symbol]) populatePreviewChip(chip, indexRecords[market.symbol], 'idx-' + market.key);
    });
  }
  function renderPinnedBar() {
    var bar = el('market-pinned-bar'); if (!bar) return;
    var pins = readPins();
    bar.innerHTML = '';
    if (!pins.length) { bar.classList.add('noshow'); return; }
    bar.classList.remove('noshow');
    var label = document.createElement('span'); label.className = 'market-pinned-label'; label.textContent = 'Pinned';
    bar.appendChild(label);
    pins.forEach(function (sym) {
      var q = pinnedQuotes[sym];
      var chip = document.createElement('button'); chip.type = 'button'; chip.className = 'market-pinned-chip';
      var symSpan = document.createElement('span'); symSpan.className = 'market-pinned-sym'; symSpan.textContent = '★ ' + sym;
      chip.appendChild(symSpan);
      if (q && finite(q.dayChangePct)) {
        var chg = document.createElement('span'); chg.className = 'market-pinned-chg';
        chg.textContent = percent(q.dayChangePct); changeClass(chg, q.dayChangePct);
        chip.appendChild(chg);
      }
      chip.addEventListener('click', function () { selectSymbolFromFeed(sym); });
      bar.appendChild(chip);
    });
  }
  function refreshPinnedQuotes() {
    var pins = readPins();
    if (!pins.length) return;
    fetch('/market-quotes?symbols=' + encodeURIComponent(pins.join(',')) + '&range=1d&spark=1', {credentials:'same-origin'})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !Array.isArray(data.entries)) return;
        data.entries.forEach(function (entry) {
          pinnedQuotes[entry.symbol] = entry;
          var chip = el('market-preview-pin-' + entry.symbol.replace(/[^a-zA-Z0-9_-]/g, '_'));
          if (chip) populatePreviewChip(chip, entry, 'pin-' + entry.symbol);
        });
        renderPinnedBar();
      })
      .catch(function () {});
  }
  function setRail(market, record) {
    if (record) indexRecords[market.symbol] = record;
    var card = el('market-' + market.key); if (!card) return;
    var last = card.querySelector('.market-index-last'), move = card.querySelector('.market-index-change'), extended = card.querySelector('.market-index-extended'), badge = card.querySelector('.market-index-badge');
    var s = stats(record && record.points), value = finite(record && record.price) ? record.price : s.last, dayMove = record && record.dayChangePct;
    if (last) last.textContent = number(value);
    if (move) { move.textContent = percent(dayMove); changeClass(move, dayMove); }
    if (extended) { extended.textContent = extendedText(record); extended.title = extendedText(record) ? badgeTitle(record) : ''; }
    if (!badge) { badge = document.createElement('span'); badge.className = 'market-index-badge'; card.querySelector('.market-index-reading').appendChild(badge); }
    badge.textContent = badgeText(record); badge.title = badgeTitle(record);
    populatePreviewChip(el('market-preview-' + market.key), record, 'idx-' + market.key);
  }
  function applyRegime(records) {
    var moves = markets.map(function (market) { return records[market.symbol] && records[market.symbol].dayChangePct; }).filter(finite);
    var body = document.body, strip = el('market-strip');
    ['green','red','flat'].forEach(function (name) { body.className = body.className.replace(new RegExp('\\bmarket-regime-' + name + '\\b', 'g'), ''); if (strip) strip.className = strip.className.replace(new RegExp('\\bmarket-regime-' + name + '\\b', 'g'), ''); });
    if (!moves.length) return;
    var up = moves.filter(function (m) { return m > 0; }).length;
    var down = moves.filter(function (m) { return m < 0; }).length;
    var average = moves.reduce(function (sum, move) { return sum + move; }, 0) / moves.length, regime = average > .1 ? 'green' : average < -.1 ? 'red' : 'flat';
    body.className += ' market-regime-' + regime; if (strip) strip.className += ' market-regime-' + regime;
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
    var query = (el('market-constituent-search').value || '').toLowerCase(), quotes = quoteMap(entries), rows = market.constituents.map(function (company) { var q = quotes[company[0]] || {}; return {ticker:company[0], name:company[1], meta:company[2] || {}, quote:q, move:state.range === '1d' ? q.dayChangePct : q.periodChangePct}; });
    rows = rows.filter(function (row) { var found = !query || (row.ticker + ' ' + row.name).toLowerCase().indexOf(query) >= 0; var direction = state.filter === 'all' || (state.filter === 'gainers' && row.move > 0) || (state.filter === 'losers' && row.move < 0); return found && direction; });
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
    state.entity = entity; saveView(); state.token++; var token = state.token; el('market-detail').className = 'market-detail';
    document.querySelectorAll('.market-constituent').forEach(function (row) {
      row.classList.toggle('is-selected', entity.type === 'company' && row.dataset.symbol === entity.symbol);
    });
    if (syncFeed) {
      if (entity.type === 'company') showCompanyArticles(entity);
      else if (state.feedMode === 'company' && state.companyScope === 'all') showAllCompanyArticles();
      else showGeneralArticles();
    } else {
      updateFeedModeUI();
    }
    var companyPanel = el('market-company-detail'); document.querySelector('.market-detail-grid').classList.toggle('company-selected', entity.type === 'company');
    if (companyPanel) {
      companyPanel.className = companyPanel.className.replace(/\bnoshow\b/g, '') + (entity.type === 'company' ? '' : ' noshow');
      if (entity.type === 'company') {
        text('market-company-detail-name', entity.name);
        updateCompanyPinButton();
        renderCompanyResources(entity);
        renderFundamentals(entity.quote || {});
      }
    }
    document.querySelectorAll('.market-range').forEach(function (button) { button.className = button.className.replace(/\bis-selected\b/g, '') + (button.id === 'market-range-' + state.range ? ' is-selected' : ''); });
    el('market-chart').innerHTML = '<div class="market-chart-loading">Loading history…</div>'; text('market-chart-caption', 'Loading ' + ranges[state.range] + ' history…');
    getFeed(entity.symbol, state.range).then(function (record) { if (token === state.token) renderDetail(entity, record); }).catch(function () { if (token === state.token) { draw([], entity.name); text('market-chart-caption', 'History is temporarily unavailable.'); text('market-source', 'Server cache unavailable.'); } });
  }
  function updateRows(fresh) {
    var market = state.market, range = state.range;
    return getQuotes(market, fresh).then(function(entries) {
      if (state.market === market && state.range === range) renderRows(entries);
    }).catch(function() { if (state.market === market && state.range === range) text('market-constituent-summary', 'Quote refresh unavailable. Previously received data is retained.'); });
  }
  function loadMarket(market, company, options) {
    state.market = market;
    document.querySelectorAll('.market-index').forEach(function(button) { button.classList.toggle('is-open', button.id === 'market-' + market.key); });
    if (company) loadCompany({ticker:company[0], name:company[1], quote:{}}, options);
    else selectEntity({type:'index', name:market.name, symbol:market.symbol}, options);
    renderRows([]); updateRows(false);
  }
  function loadCompany(row, options) { selectEntity({type:'company', name:row.name + ' (' + row.ticker + ')', companyName:row.name, marketName:state.market && state.market.name, symbol:row.ticker, quote:row.quote}, options); }
  function createRail() { document.querySelectorAll('.market-index').forEach(function (button) { var market = byKey[button.id.replace('market-', '')]; if (market) button.addEventListener('click', function () { loadMarket(market); }); }); }
  function refresh(fresh) {
    if (!visible) return;
    fetch('/market-feed?all=1', {credentials:'same-origin'}).then(function (response) { if (!response.ok) throw Error(); return response.json(); }).then(function (payload) { var records = {}; (payload.entries || []).forEach(function (entry) { if (entry.range === '1d' || !records[entry.symbol]) records[entry.symbol] = entry; }); markets.forEach(function (market) { setRail(market, records[market.symbol]); }); applyRegime(records); var first = records[markets[0] && markets[0].symbol]; text('market-refresh', first ? sourceLine(first) : 'Server cache warming.'); }).catch(function () { text('market-refresh', 'Market cache unavailable.'); });
    refreshPinnedQuotes();
    var market = state.market, entity = state.entity, range = state.range;
    if (market) getQuotes(market, fresh).then(function (entries) { if (state.market === market && state.range === range) renderRows(entries); }).catch(function () {});
    if (entity) getFeed(entity.symbol, range, fresh).then(function (record) { if (state.entity === entity && state.range === range) renderDetail(entity, record); }).catch(function () {});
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
    if (!el('market-strip') || !markets.length) {
      if (location.pathname === '/advertise') setupTopBar();
      return;
    }
    setupNewsLayout(); createRail(); createPreviewRail(); renderPinnedBar();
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
    if (companyBtn) companyBtn.addEventListener('click', function () {
      showAllCompanyArticles();
    });
    Object.keys(ranges).forEach(function (range) { var button = el('market-range-' + range); if (button) button.addEventListener('click', function () { state.range = range; selectEntity(state.entity, {syncFeed:false}); renderRows([]); updateRows(false); }); });
    ['all','gainers','losers'].forEach(function (filter) { var button = el('market-filter-' + filter); if (button) button.addEventListener('click', function () { state.filter = filter; saveView(); document.querySelectorAll('.market-filter').forEach(function (b) { b.className = b.className.replace(/\bis-selected\b/g, '') + (b === button ? ' is-selected' : ''); }); updateRows(false); }); });
    el('market-constituent-search').addEventListener('input', function () { saveView(); updateRows(false); });
    var sortKeys = ['name','price','day','move','market-cap','pe','yield'];
    sortKeys.forEach(function (key) { var button = el('market-sort-' + key); if (button) button.addEventListener('click', function () { var sort = key === 'market-cap' ? 'marketCap' : key; if (state.sort === sort) state.sortDirection = state.sortDirection === 'asc' ? 'desc' : 'asc'; else { state.sort = sort; state.sortDirection = sort === 'name' ? 'asc' : 'desc'; } updateSortButtons(); saveView(); updateRows(false); }); });
    el('market-toggle').addEventListener('click', function () { var strip = el('market-strip'); setCollapsed(!strip.classList.contains('is-collapsed'), true); });
    el('market-company-detail-close').addEventListener('click', function () { if (state.market) loadMarket(state.market); });
    document.addEventListener('visibilitychange', function () { visible = !document.hidden; window.clearTimeout(pollTimer); if (visible) schedulePoll(Math.random() * 3000); }); var saved = savedView(), market = markets.find(function (m) { return m.key === saved.market; }) || markets[0];
    if (Object.prototype.hasOwnProperty.call(ranges, saved.range)) state.range = saved.range;
    if (['all','gainers','losers'].indexOf(saved.filter) >= 0) state.filter = saved.filter;
    if (['move','name','price','day','marketCap','pe','yield'].indexOf(saved.sort) >= 0) state.sort = saved.sort;
    if (saved.sortDirection === 'asc' || saved.sortDirection === 'desc') state.sortDirection = saved.sortDirection;
    if (saved.feedMode === 'company' || saved.feedMode === 'all') state.feedMode = saved.feedMode;
    if (saved.companyScope === 'selected' || saved.companyScope === 'all') state.companyScope = saved.companyScope;
    if (typeof saved.search === 'string') el('market-constituent-search').value = saved.search;
    document.querySelectorAll('.market-filter').forEach(function (button) { button.classList.toggle('is-selected', button.id === 'market-filter-' + state.filter); });
    updateSortButtons();
    var isCompactViewport = window.matchMedia && window.matchMedia('(max-width: 1099px)').matches;
    var startCollapsed = typeof saved.collapsed === 'boolean' ? saved.collapsed : isCompactViewport;
    setCollapsed(startCollapsed, false);
    var company = market.constituents.find(function (c) { return c[0] === saved.symbol; });
    loadMarket(market, company, {syncFeed:false});
    if (state.feedMode === 'company') {
      if (state.companyScope === 'selected' && state.entity && state.entity.type === 'company') showCompanyArticles(state.entity);
      else showAllCompanyArticles();
    } else {
      showGeneralArticles();
    }
    refresh(); schedulePoll();
    window.setTimeout(function () { ensureCompanyBatch(false).catch(function () {}); }, 450);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
