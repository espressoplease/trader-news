/* Lightweight first-party, cookie-free analytics beacon (/p). */
(function () {
  if (window.__sitePulseLoaded) return;
  window.__sitePulseLoaded = true;

  var IGNORE_KEY = 'site_analytics_ignore';
  function isIgnored() {
    try {
      if (localStorage.getItem(IGNORE_KEY) === '1') return true;
      if (navigator.webdriver) return true;
      if (location.pathname === '/analytics') return true;
    } catch (_) {}
    return false;
  }

  function getUtms() {
    var out = { us: '', um: '', uc: '' };
    try {
      var sp = new URLSearchParams(location.search || '');
      out.us = (sp.get('utm_source') || sp.get('ref') || '').trim().slice(0, 80);
      out.um = (sp.get('utm_medium') || '').trim().slice(0, 80);
      out.uc = (sp.get('utm_campaign') || '').trim().slice(0, 120);
    } catch (_) {}
    return out;
  }

  function getCohortId() {
    try {
      var KEY = 'site_cohort_v1';
      var raw = localStorage.getItem(KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed.id === 'string' && /^[a-z0-9]{12,32}$/i.test(parsed.id)) {
          return parsed.id;
        }
      }
      var id = '';
      if (window.crypto && window.crypto.getRandomValues) {
        var buf = new Uint8Array(8);
        window.crypto.getRandomValues(buf);
        for (var i = 0; i < buf.length; i++) id += ('0' + buf[i].toString(16)).slice(-2);
      } else {
        id = (Math.random().toString(16).slice(2) + Math.random().toString(16).slice(2)).slice(0, 16);
      }
      localStorage.setItem(KEY, JSON.stringify({ id: id, d: new Date().toISOString().slice(0, 10) }));
      // Verify persistence works (blocks stateless/ephemeral scrapers)
      var check = localStorage.getItem(KEY);
      return check ? id : '';
    } catch (_) {
      return '';
    }
  }

  var cohortId = getCohortId();

  function send(evType, extra) {
    if (isIgnored()) return;
    try {
      var params = new URLSearchParams();
      params.set('ev', evType || 'pageview');
      params.set('p', location.pathname || '/');
      params.set('w', String(window.innerWidth || (screen && screen.width) || 0));
      if (cohortId) params.set('cid', cohortId);
      if (navigator.webdriver) params.set('wd', '1');
      if (extra) {
        Object.keys(extra).forEach(function (k) {
          if (extra[k] !== undefined && extra[k] !== null && extra[k] !== '') {
            params.set(k, String(extra[k]));
          }
        });
      }
      var body = params.toString();
      if (navigator.sendBeacon) {
        var blob = new Blob([body], { type: 'application/x-www-form-urlencoded;charset=UTF-8' });
        if (navigator.sendBeacon('/p', blob)) return;
      }
      fetch('/p', {
        method: 'POST',
        credentials: 'same-origin',
        keepalive: true,
        headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
        body: body
      }).catch(function () {});
    } catch (_) {}
  }

  window.sitePulse = send;

  // 1. Initial pageview (once per page load)
  var utm = getUtms();
  function firePageview() {
    if (document.visibilityState === 'prerender') {
      document.addEventListener('visibilitychange', function onVis() {
        if (document.visibilityState !== 'prerender') {
          document.removeEventListener('visibilitychange', onVis);
          send('pageview', { r: document.referrer || '', us: utm.us, um: utm.um, uc: utm.uc });
        }
      });
      return;
    }
    send('pageview', { r: document.referrer || '', us: utm.us, um: utm.um, uc: utm.uc });
  }
  firePageview();

  // 2. Accurate active visible engagement duration
  var visibleStart = document.visibilityState === 'hidden' ? 0 : Date.now();
  var accumMs = 0;
  var sentMs = 0;
  function flushEngagement() {
    if (visibleStart) {
      accumMs += Math.max(0, Date.now() - visibleStart);
      visibleStart = 0;
    }
    var delta = accumMs - sentMs;
    if (delta >= 1500) {
      sentMs = accumMs;
      send('engagement', { d: Math.min(delta, 1800000) });
    }
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') {
      flushEngagement();
    } else if (!visibleStart) {
      visibleStart = Date.now();
    }
  });
  window.addEventListener('pagehide', flushEngagement);

  // 3. Delegated click tracking: outbound links, feed tabs, upvotes, radar opens, ad clicks
  function onInteraction(ev) {
    if (isIgnored()) return;
    var target = ev.target;
    if (!target || !target.closest) return;

    // Ad clicks
    var adEl = target.closest('[data-sdoc-track]');
    if (adEl) {
      send('ad_click', {
        u: adEl.getAttribute('href') || '',
        l: adEl.getAttribute('data-sdoc-track') || 'sponsor'
      });
    }

    // Outbound links
    var a = target.closest('a[href]');
    if (a) {
      var rawHref = a.getAttribute('href') || '';
      if (/^https?:\/\//i.test(rawHref)) {
        try {
          var u = new URL(rawHref);
          var curHost = location.hostname.replace(/^www\./i, '').toLowerCase();
          var dstHost = u.hostname.replace(/^www\./i, '').toLowerCase();
          if (dstHost && dstHost !== curHost) {
            var lbl = (a.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 110) || dstHost;
            send('outbound', { u: (u.origin + u.pathname).slice(0, 320), l: lbl });
            return;
          }
        } catch (_) {}
      }
    }

    if (ev.type === 'auxclick') return;

    // Feed tab switch
    var tabBtn = target.closest('.feed-mode-btn');
    if (tabBtn) {
      var tabName = (tabBtn.textContent || '').trim().slice(0, 48);
      if (tabName) send('tab', { tab: tabName });
      return;
    }

    // Upvote
    var voteBtn = target.closest('.vote-btn, .feed-stub');
    if (voteBtn) {
      send('upvote', {});
      return;
    }

    // Radar / market explorer item open
    var radarItem = target.closest('.vn-deck-item, .vn-list-row, .mkt-index-tile, .mkt-company-tile');
    if (radarItem) {
      var itemLabel = radarItem.dataset.market || radarItem.dataset.symbol ||
        ((radarItem.querySelector('.vn-deck-name, .vn-list-name, .mkt-tile-name') || {}).textContent || '').trim().slice(0, 64);
      send('radar_open', { l: itemLabel });
    }
  }

  document.addEventListener('click', onInteraction, true);
  document.addEventListener('auxclick', onInteraction, true);

  // 4. Debounced search engagement
  var searchTimer = null;
  document.addEventListener('input', function (ev) {
    if (isIgnored()) return;
    var el = ev.target;
    if (!el || el.tagName !== 'INPUT') return;
    if (!el.matches('#uf-search, #venture-search, #market-global-search, #market-constituent-search')) return;
    var val = (el.value || '').trim();
    if (val.length < 2) return;
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(function () {
      send('search', { l: val.slice(0, 64) });
    }, 900);
  });
})();
