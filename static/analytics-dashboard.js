/* First-party Plausible-style live analytics dashboard for /analytics. */
(function () {
  var root = document.getElementById('live-analytics-root');
  if (!root) return;

  var IGNORE_KEY = 'site_analytics_ignore';
  var state = { range: '7d', cohortMode: 'daily', data: null, growthLog: null, loading: false, timer: null };
  var siteName = root.getAttribute('data-site') || document.title || 'Analytics';

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function fmtNum(n) {
    n = Number(n || 0);
    if (n >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, '') + 'M';
    if (n >= 1e3) return n.toLocaleString();
    return String(n);
  }

  function fmtDur(sec) {
    sec = Math.round(Number(sec || 0));
    if (sec <= 0) return '0s';
    if (sec < 60) return sec + 's';
    var m = Math.floor(sec / 60);
    var s = sec % 60;
    return m + 'm ' + (s < 10 ? '0' : '') + s + 's';
  }

  function isIgnored() {
    try { return localStorage.getItem(IGNORE_KEY) === '1'; } catch (_) { return false; }
  }

  function toggleIgnore() {
    try {
      if (isIgnored()) localStorage.removeItem(IGNORE_KEY);
      else localStorage.setItem(IGNORE_KEY, '1');
    } catch (_) {}
    render();
  }

  function deltaBadge(pct) {
    if (pct === null || pct === undefined || !isFinite(pct)) return '';
    var cls = pct > 0 ? 'is-up' : pct < 0 ? 'is-down' : 'is-flat';
    var sign = pct > 0 ? '+' : '';
    return '<span class="la-delta ' + cls + '">' + sign + pct + '%</span>';
  }

  function renderChart(series) {
    if (!series || !series.length) {
      return '<div class="la-empty">No traffic recorded in this window yet.</div>';
    }
    var w = 780, h = 210, padL = 38, padR = 14, padT = 16, padB = 28;
    var plotW = w - padL - padR;
    var plotH = h - padT - padB;
    var maxV = 1;
    series.forEach(function (pt) {
      if (pt.pageviews > maxV) maxV = pt.pageviews;
      if (pt.visitors > maxV) maxV = pt.visitors;
    });
    // Nice ceiling
    var niceMax = maxV <= 5 ? 5 : Math.ceil(maxV / 5) * 5;
    var n = series.length;
    function xAt(i) { return padL + (n === 1 ? plotW / 2 : (i / (n - 1)) * plotW); }
    function yAt(v) { return padT + plotH - (v / niceMax) * plotH; }

    var pvPts = series.map(function (pt, i) { return xAt(i).toFixed(1) + ',' + yAt(pt.pageviews).toFixed(1); }).join(' ');
    var visPts = series.map(function (pt, i) { return xAt(i).toFixed(1) + ',' + yAt(pt.visitors).toFixed(1); }).join(' ');
    var visArea = visPts + ' ' + xAt(n - 1).toFixed(1) + ',' + (padT + plotH).toFixed(1) + ' ' + xAt(0).toFixed(1) + ',' + (padT + plotH).toFixed(1);

    var gridLines = '';
    for (var g = 0; g <= 4; g++) {
      var val = Math.round((niceMax * g) / 4);
      var gy = yAt(val).toFixed(1);
      gridLines += '<line class="la-grid-line" x1="' + padL + '" y1="' + gy + '" x2="' + (w - padR) + '" y2="' + gy + '"/>';
      gridLines += '<text class="la-axis-lbl" x="' + (padL - 8) + '" y="' + (Number(gy) + 3.5) + '" text-anchor="end">' + fmtNum(val) + '</text>';
    }

    var xLabels = '';
    var step = Math.max(1, Math.ceil(n / 7));
    for (var i = 0; i < n; i += step) {
      xLabels += '<text class="la-axis-lbl" x="' + xAt(i).toFixed(1) + '" y="' + (h - 7) + '" text-anchor="middle">' + esc(series[i].label) + '</text>';
    }
    if ((n - 1) % step !== 0 && n > 1) {
      xLabels += '<text class="la-axis-lbl" x="' + xAt(n - 1).toFixed(1) + '" y="' + (h - 7) + '" text-anchor="end">' + esc(series[n - 1].label) + '</text>';
    }

    var dots = '';
    series.forEach(function (pt, idx) {
      var cx = xAt(idx).toFixed(1);
      var cyV = yAt(pt.visitors).toFixed(1);
      var cyP = yAt(pt.pageviews).toFixed(1);
      var tip = pt.label + ': ' + pt.visitors + ' visitors, ' + pt.pageviews + ' pageviews, ' + pt.outbound + ' outbound';
      dots += '<circle class="la-dot-pv" cx="' + cx + '" cy="' + cyP + '" r="2.8"><title>' + esc(tip) + '</title></circle>';
      dots += '<circle class="la-dot-vis" cx="' + cx + '" cy="' + cyV + '" r="3.2"><title>' + esc(tip) + '</title></circle>';
    });

    return '<div class="la-chart-wrap">' +
      '<div class="la-chart-legend">' +
        '<span class="la-leg-item"><i class="la-leg-swatch is-vis"></i>Unique Visitors</span>' +
        '<span class="la-leg-item"><i class="la-leg-swatch is-pv"></i>Pageviews</span>' +
      '</div>' +
      '<svg class="la-chart-svg" viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="xMidYMid meet">' +
        '<defs><linearGradient id="laVisGrad" x1="0" y1="0" x2="0" y2="1">' +
          '<stop offset="0%" stop-color="var(--la-accent, #2563eb)" stop-opacity="0.24"/>' +
          '<stop offset="100%" stop-color="var(--la-accent, #2563eb)" stop-opacity="0.01"/>' +
        '</linearGradient></defs>' +
        gridLines +
        '<polygon points="' + visArea + '" fill="url(#laVisGrad)"/>' +
        '<polyline class="la-line-pv" points="' + pvPts + '" fill="none"/>' +
        '<polyline class="la-line-vis" points="' + visPts + '" fill="none"/>' +
        dots +
        xLabels +
      '</svg>' +
    '</div>';
  }

  function renderBarList(title, subtitle, rows, labelFn, valFn, subValFn, emptyText) {
    var body = '';
    if (!rows || !rows.length) {
      body = '<div class="la-empty">' + esc(emptyText || 'No data in this window yet.') + '</div>';
    } else {
      var maxVal = Math.max(1, rows.reduce(function (m, r) { return Math.max(m, Number(valFn(r) || 0)); }, 0));
      body = '<div class="la-list">' + rows.map(function (r) {
        var v = Number(valFn(r) || 0);
        var pct = Math.max(2, Math.round((v / maxVal) * 100));
        var extra = subValFn ? subValFn(r) : '';
        return '<div class="la-row">' +
          '<div class="la-row-bar" style="width:' + pct + '%"></div>' +
          '<div class="la-row-lbl">' + labelFn(r) + '</div>' +
          '<div class="la-row-val">' + fmtNum(v) + (extra ? '<span class="la-row-sub">' + esc(extra) + '</span>' : '') + '</div>' +
        '</div>';
      }).join('') + '</div>';
    }
    return '<section class="la-card">' +
      '<div class="la-card-head"><h3>' + esc(title) + '</h3>' + (subtitle ? '<span>' + esc(subtitle) + '</span>' : '') + '</div>' +
      body +
    '</section>';
  }

  function render() {
    var d = state.data;
    var ranges = [
      { k: '24h', l: '24h' },
      { k: '7d', l: '7d' },
      { k: '30d', l: '30d' },
      { k: '90d', l: '90d' },
      { k: 'all', l: 'All' }
    ];
    var ignored = isIgnored();
    var liveN = d ? Number(d.liveVisitors || 0) : 0;

    var headHtml = '<div class="la-header">' +
      '<div class="la-title-block">' +
        '<h1>' + esc(siteName) + ' analytics</h1>' +
        '<p class="la-subtitle">First-party, cookie-free, bot-filtered traffic &amp; engagement · Daily-salted unique visitors</p>' +
      '</div>' +
      '<div class="la-controls">' +
        '<span class="la-live-pill" title="Unique visitors active in the last 5 minutes"><span class="la-live-dot"></span><strong>' + liveN + '</strong> online now</span>' +
        '<div class="la-range-group" role="group" aria-label="Timeframe">' +
          ranges.map(function (r) {
            return '<button type="button" class="la-range-btn' + (state.range === r.k ? ' is-active' : '') + '" data-la-range="' + r.k + '">' + r.l + '</button>';
          }).join('') +
        '</div>' +
        '<button type="button" class="la-ignore-btn' + (ignored ? ' is-on' : '') + '" id="la-ignore-toggle" title="Exclude visits from this browser so your own browsing does not inflate stats">' +
          (ignored ? 'My browser: Ignored' : 'Ignore my browser') +
        '</button>' +
      '</div>' +
    '</div>';

    if (!d || !d.ok) {
      root.innerHTML = headHtml + '<div class="la-card la-loading">' + (state.loading ? 'Loading live analytics…' : esc((d && d.error) || 'Analytics unavailable.')) + '</div>';
      wireControls();
      return;
    }

    var k = d.kpis || {};
    var dl = k.deltas || {};
    var kpiHtml = '<div class="la-kpis">' +
      '<div class="la-kpi"><div class="la-kpi-lbl">Unique Visitors</div><div class="la-kpi-val">' + fmtNum(k.visitors) + deltaBadge(dl.visitors) + '</div><div class="la-kpi-sub">' + (k.signedInPct || 0) + '% signed in</div></div>' +
      '<div class="la-kpi"><div class="la-kpi-lbl">Pageviews</div><div class="la-kpi-val">' + fmtNum(k.pageviews) + deltaBadge(dl.pageviews) + '</div><div class="la-kpi-sub">' + (k.visitors ? (k.pageviews / k.visitors).toFixed(2) : '0') + ' / visitor</div></div>' +
      '<div class="la-kpi"><div class="la-kpi-lbl">Sessions</div><div class="la-kpi-val">' + fmtNum(k.sessions) + deltaBadge(dl.sessions) + '</div><div class="la-kpi-sub">30-min window</div></div>' +
      '<div class="la-kpi"><div class="la-kpi-lbl">Bounce Rate</div><div class="la-kpi-val">' + (k.bounceRate || 0) + '%</div><div class="la-kpi-sub">Engaged sessions excluded</div></div>' +
      '<div class="la-kpi"><div class="la-kpi-lbl">Avg. Duration</div><div class="la-kpi-val">' + fmtDur(k.avgDurationSec) + '</div><div class="la-kpi-sub">Active visible time</div></div>' +
      '<div class="la-kpi"><div class="la-kpi-lbl">Outbound Clicks</div><div class="la-kpi-val">' + fmtNum(k.outboundClicks) + deltaBadge(dl.outboundClicks) + '</div><div class="la-kpi-sub">Articles, startups &amp; ads</div></div>' +
    '</div>';

    var chartCard = '<section class="la-card la-chart-card">' + renderChart(d.series) + '</section>';
    var cohortCard = renderCohorts(d.cohorts);

    var EVENT_LABELS = {
      outbound: 'Outbound link clicks',
      tab: 'Feed tab switches',
      radar_open: 'Radar / index opens',
      upvote: 'Upvotes',
      search: 'Search queries',
      ad_click: 'Sponsor ad clicks',
      signup: 'Sign-ups',
      login: 'Logins'
    };

    var grid1 = '<div class="la-grid-2">' +
      renderBarList('Top Sources & Referrers', 'Visitors', d.referrers, function (r) {
        return '<span>' + esc(r.source) + '</span>';
      }, function (r) { return r.visitors; }, function (r) { return ' · ' + fmtNum(r.pageviews) + ' pv'; }, 'No referrers yet.') +
      renderBarList('Top Pages', 'Pageviews', d.pages, function (r) {
        return '<code>' + esc(r.path) + '</code>';
      }, function (r) { return r.pageviews; }, function (r) { return ' · ' + fmtNum(r.visitors) + ' vis'; }, 'No pageviews yet.') +
    '</div>';

    var grid2 = '<div class="la-grid-2">' +
      renderBarList('Top Clicked Outbound Links', 'Clicks', d.outbound, function (r) {
        return '<a href="' + esc(r.url) + '" target="_blank" rel="noopener noreferrer" title="' + esc(r.url) + '">' + esc(r.label) + '</a>';
      }, function (r) { return r.clicks; }, null, 'No outbound clicks recorded yet.') +
      renderBarList('Product Engagement', 'Events', d.events, function (r) {
        return '<span>' + esc(EVENT_LABELS[r.type] || r.type) + '</span>';
      }, function (r) { return r.count; }, function (r) { return ' · ' + fmtNum(r.visitors) + ' vis'; }, 'No interaction events yet.') +
    '</div>';

    var grid3 = '<div class="la-grid-3">' +
      renderBarList('Feed Tabs', 'Clicks', d.tabs, function (r) {
        return '<span>' + esc(r.tab) + '</span>';
      }, function (r) { return r.clicks; }, null, 'No tab switches yet.') +
      renderBarList('Devices & OS', 'Visitors', (d.devices || []).concat(d.os || []).slice(0, 8), function (r) {
        return '<span>' + esc(r.name) + '</span>';
      }, function (r) { return r.visitors; }, null, 'No device data yet.') +
      renderBarList('Browsers', 'Visitors', d.browsers, function (r) {
        return '<span>' + esc(r.name) + '</span>';
      }, function (r) { return r.visitors; }, null, 'No browser data yet.') +
    '</div>';

    var utmBlock = (d.campaigns && d.campaigns.length)
      ? '<div class="la-grid-1">' + renderBarList('UTM Campaigns', 'Visitors', d.campaigns, function (r) {
          var parts = [r.source];
          if (r.medium) parts.push(r.medium);
          if (r.campaign) parts.push(r.campaign);
          return '<code>' + esc(parts.join(' / ')) + '</code>';
        }, function (r) { return r.visitors; }, function (r) { return ' · ' + fmtNum(r.pageviews) + ' pv'; }) + '</div>'
      : '';

    var growthHtml = renderGrowthLog();
    root.innerHTML = headHtml + kpiHtml + chartCard + cohortCard + grid1 + utmBlock + grid2 + grid3 + growthHtml;
    wireControls();
  }

  function heatStyle(pct) {
    if (pct === null || pct === undefined || !isFinite(pct)) return '';
    if (pct <= 0) return 'background:rgba(127,127,127,0.06);color:var(--muted,#68645a)';
    var alpha = Math.min(0.85, Math.max(0.12, (pct / 60) * 0.78));
    var fg = alpha >= 0.48 ? '#ffffff' : 'inherit';
    return 'background:rgba(37,99,235,' + alpha.toFixed(2) + ');color:' + fg + ';font-weight:700';
  }

  function renderCohorts(coh) {
    var mode = state.cohortMode === 'weekly' ? 'weekly' : 'daily';
    var sum = (coh && coh.summary) || {};
    var cols = mode === 'weekly' ? ((coh && coh.weeklyOffsets) || ['W1', 'W2', 'W3', 'W4']) : ((coh && coh.dailyOffsets) || ['D1', 'D2', 'D3', 'D5', 'D7', 'D14']);
    var rows = mode === 'weekly' ? ((coh && coh.weekly) || []) : ((coh && coh.daily) || []);

    var statsHtml = '<div class="la-cohort-kpis">' +
      '<div class="la-ckpi"><div class="la-ckpi-lbl">Returning in Window</div><div class="la-ckpi-val">' + (sum.returningPct || 0) + '%</div><div class="la-ckpi-sub">' + fmtNum(sum.returningInWindow || 0) + ' of ' + fmtNum(sum.activeInWindow || 0) + ' active</div></div>' +
      '<div class="la-ckpi"><div class="la-ckpi-lbl">Multi-Day Readers</div><div class="la-ckpi-val">' + fmtNum(sum.multiDayReaders || 0) + '</div><div class="la-ckpi-sub">' + fmtNum(sum.totalTracked || 0) + ' tracked humans</div></div>' +
      '<div class="la-ckpi"><div class="la-ckpi-lbl">Avg D1 Retention</div><div class="la-ckpi-val">' + (sum.avgD1Pct != null ? sum.avgD1Pct + '%' : '—') + '</div><div class="la-ckpi-sub">Mature cohorts only</div></div>' +
      '<div class="la-ckpi"><div class="la-ckpi-lbl">Avg D7 Retention</div><div class="la-ckpi-val">' + (sum.avgD7Pct != null ? sum.avgD7Pct + '%' : '—') + '</div><div class="la-ckpi-sub">Mature cohorts only</div></div>' +
    '</div>';

    var bodyHtml = '';
    if (!rows.length) {
      bodyHtml = '<div class="la-empty">Collecting bot-filtered human cohorts — rows appear as verified browser visitors arrive and return on future days.</div>';
    } else {
      var headCells = '<th>' + (mode === 'weekly' ? 'Cohort Week' : 'Cohort Day') + '</th><th class="is-num">New</th>' +
        cols.map(function (c) { return '<th class="is-num">' + esc(c) + '</th>'; }).join('') +
        '<th class="is-num">Any Return</th>';

      var trHtml = rows.map(function (r) {
        var tds = (r.cells || []).map(function (c) {
          if (!c.eligible || c.pct === null || c.pct === undefined) {
            return '<td class="la-ch-cell is-na" title="Period not elapsed yet">—</td>';
          }
          return '<td class="la-ch-cell" style="' + heatStyle(c.pct) + '" title="' + esc(c.retained) + ' of ' + esc(r.size) + ' returned on ' + esc(c.label) + '">' + esc(c.pct) + '%</td>';
        }).join('');
        var anyTitle = r.anyReturn + ' of ' + r.size + ' returned on at least one later ' + (mode === 'weekly' ? 'week' : 'day');
        return '<tr>' +
          '<td class="la-ch-lbl">' + esc(r.label) + '</td>' +
          '<td class="is-num la-ch-size">' + fmtNum(r.size) + '</td>' +
          tds +
          '<td class="is-num la-ch-any" title="' + esc(anyTitle) + '">' + esc(r.anyReturnPct || 0) + '%</td>' +
        '</tr>';
      }).join('');

      bodyHtml = '<div class="la-ch-wrap"><table class="la-ch-table"><thead><tr>' + headCells + '</tr></thead><tbody>' + trHtml + '</tbody></table></div>';
    }

    return '<section class="la-card la-cohort-card" id="cohort-retention">' +
      '<div class="la-cohort-head">' +
        '<div>' +
          '<h3 class="la-cohort-title">Cohort Retention <span class="la-cohort-badge">Humans Only</span></h3>' +
          '<p class="la-cohort-sub">Bot-filtered first-party retention — excludes crawlers, headless browsers, and 0px pings. Future cells show <code>—</code> until elapsed.</p>' +
        '</div>' +
        '<div class="la-ranges">' +
          '<button type="button" class="la-range-btn' + (mode === 'daily' ? ' is-active' : '') + '" data-la-cohort-mode="daily">Daily</button>' +
          '<button type="button" class="la-range-btn' + (mode === 'weekly' ? ' is-active' : '') + '" data-la-cohort-mode="weekly">Weekly</button>' +
        '</div>' +
      '</div>' +
      statsHtml +
      bodyHtml +
    '</section>';
  }

  function renderGrowthLog() {
    var log = state.growthLog;
    if (!log || !Array.isArray(log.entries) || !log.entries.length) return '';
    var cards = log.entries.map(function (e) {
      var stCls = e.status === 'winner' || e.status === 'positive' || e.status === 'early_positive' ? 'is-pos'
        : (e.status === 'reverted' || e.status === 'negative' ? 'is-neg' : 'is-watch');
      var shippedHtml = (e.shipped || []).length
        ? '<ul class="gl-shipped">' + e.shipped.map(function (s) {
            return '<li><a href="' + esc(s.href || '/') + '">' + esc(s.label || s.href || '') + '</a></li>';
          }).join('') + '</ul>'
        : '';
      var base = e.baseline || {};
      var baseParts = [];
      if (base.visitors7d != null) baseParts.push('7d visitors: <strong>' + fmtNum(base.visitors7d) + '</strong>');
      if (base.searchVisitors7d != null) baseParts.push('Search: <strong>' + fmtNum(base.searchVisitors7d) + '</strong>');
      if (base.aiVisitors7d != null) baseParts.push('AI search: <strong>' + fmtNum(base.aiVisitors7d) + '</strong>');
      if (base.bounceRate != null) baseParts.push('Bounce: <strong>' + esc(base.bounceRate) + '%</strong>');
      if (base.avgDurationSec != null) baseParts.push('Avg time: <strong>' + fmtDur(base.avgDurationSec) + '</strong>');
      if (base.outboundClicks7d != null) baseParts.push('Outbound: <strong>' + fmtNum(base.outboundClicks7d) + '</strong>');
      var baseHtml = baseParts.length
        ? '<div class="gl-baseline"><span class="gl-label">Baseline at ship</span>' + baseParts.join(' · ') + '</div>'
        : '';
      var evalsHtml = (e.evaluations || []).length
        ? '<div class="gl-evals">' + e.evaluations.map(function (ev) {
            return '<div class="gl-eval">' +
              '<div class="gl-eval-head"><strong>' + esc(ev.verdict || 'Check-in') + '</strong> · ' + esc(ev.date || '') +
              (ev.daysAfter != null ? ' (+' + esc(ev.daysAfter) + 'd)' : '') + '</div>' +
              '<p class="gl-eval-note">' + esc(ev.note || '') + '</p>' +
            '</div>';
          }).join('') + '</div>'
        : '<div class="gl-eval-pending">Waiting for data to mature — first check-in at +3d, then +7d / +14d / +30d.</div>';

      return '<article class="gl-card">' +
        '<div class="gl-card-top">' +
          '<div class="gl-badges">' +
            '<span class="gl-day">Day ' + esc(e.day) + ' · ' + esc(e.date || '') + '</span>' +
            '<span class="gl-cat">' + esc(e.category || 'Growth') + '</span>' +
            '<span class="gl-status ' + stCls + '">' + esc(e.statusLabel || e.status || 'Shipped') + '</span>' +
          '</div>' +
        '</div>' +
        '<h4 class="gl-title">' + esc(e.title || '') + '</h4>' +
        '<p class="gl-thoughts">' + esc(e.thoughts || '') + '</p>' +
        shippedHtml +
        baseHtml +
        evalsHtml +
      '</article>';
    }).join('');

    return '<section class="la-card gl-section" id="growth-log">' +
      '<div class="gl-head">' +
        '<div>' +
          '<h3 class="gl-heading">Growth Experiment Log</h3>' +
          '<p class="gl-sub">Daily shipped growth features, hypotheses, and honest multi-week evaluations as results compound.</p>' +
        '</div>' +
        (log.updatedAt ? '<span class="gl-updated">Updated ' + esc(log.updatedAt) + '</span>' : '') +
      '</div>' +
      '<div class="gl-list">' + cards + '</div>' +
    '</section>';
  }

  function wireControls() {
    root.querySelectorAll('[data-la-range]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var r = btn.getAttribute('data-la-range');
        if (r && r !== state.range) {
          state.range = r;
          load(true);
        }
      });
    });
    root.querySelectorAll('[data-la-cohort-mode]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var m = btn.getAttribute('data-la-cohort-mode');
        if (m && m !== state.cohortMode) {
          state.cohortMode = m;
          render();
        }
      });
    });
    var ig = document.getElementById('la-ignore-toggle');
    if (ig) ig.addEventListener('click', toggleIgnore);
  }

  function loadGrowthLog() {
    fetch('/growth-log.json?t=' + Math.floor(Date.now() / 60000), { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (log) {
        if (log && Array.isArray(log.entries)) {
          state.growthLog = log;
          if (state.data) render();
        }
      })
      .catch(function () {});
  }

  function load(showSpinner) {
    if (showSpinner) state.loading = true;
    fetch('/stats-data?range=' + encodeURIComponent(state.range), { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        state.loading = false;
        state.data = data;
        render();
      })
      .catch(function () {
        state.loading = false;
        state.data = { ok: false, error: 'Could not load analytics data.' };
        render();
      });
  }

  loadGrowthLog();
  load(true);
  state.timer = window.setInterval(function () {
    if (!document.hidden) load(false);
  }, 30000);
})();
