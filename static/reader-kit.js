/* Power-reader kit shared across Venture News, Trader News & ML News:
 *  1. 1-click Save/Bookmark on every story (localStorage + account sync via /saved.json)
 *  2. Dedicated "Saved" tab inside the feed bar with Copy Markdown & sign-in sync nudge
 *  3. Keyboard navigation: j/k (next/prev story), o/Enter (open), c (comments), s (save), / (search), ? (help)
 */
(function () {
  'use strict';

  var host = (location.hostname || '').replace(/^www\./i, '').toLowerCase();
  var siteSlug = host.indexOf('tradernews') >= 0 ? 'trader-news'
               : host.indexOf('mlnews') >= 0 ? 'ml-news'
               : 'venture-news';
  var siteTitle = siteSlug === 'trader-news' ? 'Trader News'
                : siteSlug === 'ml-news' ? 'ML News'
                : 'Venture News';
  var STORAGE_KEY = siteSlug + '.saved.v1';

  var BOOKMARK_SVG = '<svg class="feed-ico-svg" width="13.5" height="13.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>';
  var BOOKMARK_FILLED_SVG = '<svg class="feed-ico-svg" width="13.5" height="13.5" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>';
  var COMMENT_SVG = '<svg class="feed-ico-svg" width="13.5" height="13.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>';

  var savedItems = []; // [{key, url, title, source, id, ts}]
  var savedByKey = {};
  var accountState = { loaded: false, signedIn: false };
  var savedViewOpen = false;
  var kbIndex = -1;
  var toastTimer = null;

  function esc (s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function normUrl (url) {
    if (!url) return '';
    try {
      var u = new URL(url, location.origin);
      var src = (u.searchParams.get('utm_source') || '').toLowerCase();
      if (src === 'venturenews.fyi' || src === 'tradernews.fyi' || src === 'mlnews.fyi') {
        u.searchParams.delete('utm_source');
      }
      var qs = u.searchParams.toString();
      return (u.origin + u.pathname + (qs ? '?' + qs : '')).replace(/\/+$/, '').toLowerCase();
    } catch (_) {
      return String(url).trim().replace(/\/+$/, '').toLowerCase();
    }
  }

  function cleanUrl (url) {
    if (!url) return '';
    try {
      var u = new URL(url, location.origin);
      var src = (u.searchParams.get('utm_source') || '').toLowerCase();
      if (src === 'venturenews.fyi' || src === 'tradernews.fyi' || src === 'mlnews.fyi') {
        u.searchParams.delete('utm_source');
      }
      return u.toString();
    } catch (_) {
      return String(url).trim();
    }
  }

  function cleanField (s) {
    return String(s == null ? '' : s).replace(/[\t\r\n]+/g, ' ').trim();
  }

  function encodeRecord (it) {
    return [
      cleanField(it.url),
      cleanField(it.title).slice(0, 220),
      cleanField(it.source).slice(0, 80),
      cleanField(it.id).slice(0, 24),
      String(it.ts || Math.floor(Date.now() / 1000))
    ].join('\t');
  }

  function decodeRecord (line) {
    if (!line || typeof line !== 'string') return null;
    var parts = line.split('\t');
    var url = cleanUrl(parts[0] || '');
    var k = normUrl(url);
    if (!k) return null;
    var hostLbl = '';
    try { hostLbl = new URL(url, location.origin).hostname.replace(/^www\./, ''); } catch (_) {}
    return {
      key: k,
      url: url,
      title: (parts[1] || '').trim() || hostLbl || url,
      source: (parts[2] || '').trim() || hostLbl,
      id: (parts[3] || '').trim(),
      ts: parseInt(parts[4], 10) || Math.floor(Date.now() / 1000)
    };
  }

  function loadLocal () {
    savedItems = [];
    savedByKey = {};
    try {
      var arr = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
      if (Array.isArray(arr)) {
        arr.forEach(function (raw) {
          if (!raw || !raw.url) return;
          var url = cleanUrl(raw.url);
          var k = normUrl(url);
          if (!k || savedByKey[k]) return;
          var item = {
            key: k,
            url: url,
            title: cleanField(raw.title) || url,
            source: cleanField(raw.source),
            id: cleanField(raw.id),
            ts: Number(raw.ts) || Math.floor(Date.now() / 1000)
          };
          savedItems.push(item);
          savedByKey[k] = item;
        });
      }
    } catch (_) {}
  }

  function saveLocal () {
    try {
      if (savedItems.length > 250) savedItems = savedItems.slice(0, 250);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(savedItems));
    } catch (_) {}
  }

  function showToast (msg) {
    var el = document.getElementById('rk-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'rk-toast';
      el.className = 'rk-toast';
      el.setAttribute('role', 'status');
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.classList.add('is-show');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {
      el.classList.remove('is-show');
    }, 1800);
  }

  function postSaved (params) {
    if (!accountState.signedIn) return;
    try {
      var body = new URLSearchParams();
      Object.keys(params).forEach(function (k) {
        if (params[k] != null) body.set(k, String(params[k]));
      });
      fetch('/saved.json', {
        method: 'POST',
        credentials: 'same-origin',
        keepalive: true,
        headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
        body: body.toString()
      }).catch(function () {});
    } catch (_) {}
  }

  function syncAccountSaved () {
    fetch('/saved.json', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json().catch(function () { return null; }) : null; })
      .then(function (data) {
        accountState.loaded = true;
        if (!data || !data.ok || !(data.signedIn || data.signedin)) {
          accountState.signedIn = false;
          if (savedViewOpen) renderSavedPanel();
          return;
        }
        accountState.signedIn = true;
        var serverList = Array.isArray(data.items) ? data.items : [];
        var serverKeys = {};
        var merged = false;
        serverList.forEach(function (line) {
          var it = decodeRecord(line);
          if (!it) return;
          serverKeys[it.key] = true;
          if (!savedByKey[it.key]) {
            savedByKey[it.key] = it;
            savedItems.push(it);
            merged = true;
          }
        });
        if (merged) {
          savedItems.sort(function (a, b) { return (b.ts || 0) - (a.ts || 0); });
          saveLocal();
        }
        var toUpload = savedItems.filter(function (it) { return !serverKeys[it.key]; }).map(encodeRecord);
        if (toUpload.length) postSaved({ action: 'add', items: toUpload.slice(0, 200).join('\n') });
        refreshAllButtons();
        updateTabBadge();
        if (savedViewOpen) renderSavedPanel();
      })
      .catch(function () { accountState.loaded = true; });
  }

  function toggleSave (meta, silent) {
    var url = cleanUrl(meta && meta.url);
    var k = normUrl(url);
    if (!k) return false;
    var nowSaved = false;
    if (savedByKey[k]) {
      delete savedByKey[k];
      savedItems = savedItems.filter(function (x) { return x.key !== k; });
      saveLocal();
      postSaved({ action: 'remove', url: url });
      if (!silent) showToast('Removed from Saved');
      nowSaved = false;
    } else {
      var item = {
        key: k,
        url: url,
        title: cleanField(meta.title) || url,
        source: cleanField(meta.source),
        id: cleanField(meta.id),
        ts: Math.floor(Date.now() / 1000)
      };
      savedByKey[k] = item;
      savedItems.unshift(item);
      saveLocal();
      postSaved({ action: 'add', item: encodeRecord(item) });
      if (!silent) showToast(accountState.signedIn ? 'Saved & synced to account' : 'Saved to reading list');
      nowSaved = true;
    }
    refreshAllButtons();
    updateTabBadge();
    if (savedViewOpen) renderSavedPanel();
    return nowSaved;
  }

  function clearAllSaved () {
    savedItems = [];
    savedByKey = {};
    saveLocal();
    postSaved({ action: 'clear' });
    refreshAllButtons();
    updateTabBadge();
    renderSavedPanel();
    showToast('Cleared saved reading list');
  }

  function extractCardMeta (card) {
    if (!card) return null;
    var link = card.querySelector('.feed-hl a[href], .titleline > a[href]');
    if (!link) return null;
    var url = link.getAttribute('href') || link.href || '';
    if (!url || url.charAt(0) === '#') return null;
    var absUrl = link.href || url;
    var title = (link.textContent || '').replace(/\s+/g, ' ').trim();
    var domEl = card.querySelector('.feed-foot-domain, .sitestr');
    var source = domEl ? (domEl.textContent || '').trim() : '';
    if (!source) {
      try { source = new URL(absUrl, location.origin).hostname.replace(/^www\./, ''); } catch (_) {}
    }
    var itemLink = card.querySelector('a[href*="item?id="]');
    var id = '';
    if (itemLink) {
      var m = (itemLink.getAttribute('href') || '').match(/id=(\d+)/);
      if (m) id = m[1];
    }
    return { url: absUrl, title: title, source: source, id: id };
  }

  function applyBtnState (btn, isSaved) {
    btn.classList.toggle('is-saved', !!isSaved);
    btn.setAttribute('aria-pressed', isSaved ? 'true' : 'false');
    var lbl = isSaved ? 'Saved in reading list (click or press s to remove)' : 'Save to reading list (s)';
    btn.title = lbl;
    btn.setAttribute('aria-label', isSaved ? 'Saved' : 'Save');
    btn.innerHTML = isSaved ? BOOKMARK_FILLED_SVG : BOOKMARK_SVG;
  }

  function iconizeCommentLink (link) {
    if (!link || link.querySelector('svg')) return;
    var raw = String(link.textContent || '').trim();
    var m = raw.match(/(\d+)/);
    var n = m ? parseInt(m[1], 10) : 0;
    var lbl = n > 0 ? (n + ' comment' + (n === 1 ? '' : 's')) : 'Comments';
    link.classList.add('feed-comment-btn');
    link.title = lbl;
    link.setAttribute('aria-label', lbl);
    link.innerHTML = COMMENT_SVG + (n > 0 ? '<span class="feed-act-cnt">' + n + '</span>' : '');
  }

  function decorateCard (card) {
    if (!card || card.getAttribute('data-rk-done') === '1') return;
    var foot = card.querySelector('.feed-foot');
    var meta = extractCardMeta(card);
    if (!foot || !meta) return;
    card.setAttribute('data-rk-done', '1');
    var key = normUrl(meta.url);
    var cLink = foot.querySelector('a.feed-foot-link[href*="item?id="]');
    if (cLink) iconizeCommentLink(cLink);
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'rk-save-btn';
    btn.setAttribute('data-rk-key', key);
    applyBtnState(btn, !!savedByKey[key]);
    btn.addEventListener('click', function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      toggleSave(extractCardMeta(card) || meta);
    });
    if (cLink && cLink.parentNode === foot) {
      cLink.insertAdjacentElement('afterend', btn);
    } else {
      var domEl = foot.querySelector('.feed-foot-domain-dot') || foot.querySelector('.feed-foot-domain');
      if (domEl && domEl.parentNode === foot) {
        if (!domEl.classList.contains('feed-foot-domain-dot')) {
          var sep = document.createElement('span');
          sep.className = 'feed-dot rk-save-dot';
          sep.textContent = ' · ';
          domEl.insertAdjacentElement('afterend', sep);
          sep.insertAdjacentElement('afterend', btn);
        } else {
          domEl.insertAdjacentElement('afterend', btn);
        }
      } else {
        foot.appendChild(btn);
      }
    }

    // Mobile-only compact category pill (colored tag always visible on mobile)
    if (!foot.querySelector('.mob-cat-pill')) {
      var srcPill = card.querySelector('.feed-meta-col .feed-pill');
      if (srcPill) {
        var mobPill = document.createElement('span');
        mobPill.className = srcPill.className + ' mob-cat-pill';
        var st = srcPill.getAttribute('style');
        if (st) mobPill.setAttribute('style', st);
        mobPill.textContent = String(srcPill.textContent || '').trim();
        foot.insertBefore(mobPill, foot.firstChild);
      }
    }

    // Mobile-only compact age + tap-to-expand "More" details pill
    if (!foot.querySelector('.mob-age')) {
      var ageSrc = card.querySelector('.feed-meta-age a, .feed-meta-age, .age');
      var ageTxt = ageSrc ? String(ageSrc.textContent || '').trim() : '';
      if (ageTxt) {
        var ageSpan = document.createElement('span');
        ageSpan.className = 'mob-age';
        ageSpan.textContent = ageTxt;
        foot.appendChild(ageSpan);
      }
    }
    if (!foot.querySelector('.mob-more-btn')) {
      var moreBtn = document.createElement('button');
      moreBtn.type = 'button';
      moreBtn.className = 'mob-more-btn';
      moreBtn.setAttribute('aria-expanded', 'false');
      moreBtn.setAttribute('aria-label', 'More info');
      moreBtn.innerHTML = '<span>More</span><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
      moreBtn.addEventListener('click', function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        var expanded = card.classList.toggle('is-mob-expanded');
        moreBtn.setAttribute('aria-expanded', expanded ? 'true' : 'false');
        moreBtn.setAttribute('aria-label', expanded ? 'Less info' : 'More info');
        moreBtn.innerHTML = expanded
          ? '<span>Less</span><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m18 15-6-6-6 6"/></svg>'
          : '<span>More</span><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';
      });
      foot.appendChild(moreBtn);
    }
  }

  function decorateAllCards (root) {
    if (!root || !root.querySelectorAll) return;
    var cards = root.querySelectorAll('.feed-card');
    for (var i = 0; i < cards.length; i++) decorateCard(cards[i]);
  }

  function refreshAllButtons () {
    var btns = document.querySelectorAll('.rk-save-btn[data-rk-key]');
    for (var i = 0; i < btns.length; i++) {
      var k = btns[i].getAttribute('data-rk-key');
      applyBtnState(btns[i], !!savedByKey[k]);
    }
  }

  function updateTabBadge () {
    var tab = document.getElementById('feed-mode-saved');
    if (!tab) return;
    var n = savedItems.length;
    var badge = tab.querySelector('.rk-tab-cnt');
    if (badge) {
      badge.textContent = n > 0 ? String(n) : '';
      badge.style.display = n > 0 ? 'inline-flex' : 'none';
    }
  }

  function findFeedHost () {
    var bar = document.querySelector('.feed-mode-bar');
    if (!bar) return null;
    return bar.parentNode;
  }

  function setUnderlyingFeedHidden (hidden) {
    var hostEl = findFeedHost();
    if (!hostEl) return;
    var panel = document.getElementById('rk-saved-panel');
    var bar = document.querySelector('.feed-mode-bar');
    var seenBar = false;
    for (var i = 0; i < hostEl.children.length; i++) {
      var ch = hostEl.children[i];
      if (ch === bar) { seenBar = true; continue; }
      if (!seenBar || ch === panel) continue;
      if (hidden) {
        if (!ch.hasAttribute('data-rk-prev-display')) {
          ch.setAttribute('data-rk-prev-display', ch.style.display || '');
        }
        ch.style.display = 'none';
      } else if (ch.hasAttribute('data-rk-prev-display')) {
        ch.style.display = ch.getAttribute('data-rk-prev-display');
        ch.removeAttribute('data-rk-prev-display');
      }
    }
  }

  function formatSavedDate (ts) {
    if (!ts) return '';
    try {
      return new Date(ts * 1000).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
    } catch (_) { return ''; }
  }

  function exportSavedMarkdown () {
    if (!savedItems.length) return;
    var lines = ['## Saved Reading List — ' + siteTitle, ''];
    savedItems.forEach(function (it) {
      lines.push('- [' + it.title + '](' + it.url + ')' + (it.source ? ' (' + it.source + ')' : ''));
    });
    var txt = lines.join('\n');
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(function () {
        showToast('Copied ' + savedItems.length + ' saved links as Markdown');
      }).catch(function () {});
    }
  }

  function renderSavedPanel () {
    var bar = document.querySelector('.feed-mode-bar');
    if (!bar || !bar.parentNode) return;
    var panel = document.getElementById('rk-saved-panel');
    if (!panel) {
      panel = document.createElement('section');
      panel.id = 'rk-saved-panel';
      panel.className = 'rk-saved-panel';
      bar.parentNode.insertBefore(panel, bar.nextSibling);
    }
    if (!savedViewOpen) {
      panel.style.display = 'none';
      return;
    }
    panel.style.display = 'block';
    var syncNote = accountState.signedIn
      ? '<span class="rk-sync-ok">Synced to your account</span>'
      : '<span class="rk-sync-hint">Saved in this browser · <a href="/login">Sign in</a> to sync across devices</span>';

    var actionsHtml =
      '<button type="button" class="rk-act-btn" data-rk-act="help" title="Keyboard shortcuts (?)">Keys ?</button>' +
      (savedItems.length
        ? '<button type="button" class="rk-act-btn" data-rk-act="copy-md">Copy Markdown</button>' +
          '<button type="button" class="rk-act-btn is-danger" data-rk-act="clear">Clear</button>'
        : '');

    var listHtml = '';
    if (!savedItems.length) {
      listHtml =
        '<div class="rk-saved-empty">' +
          '<div class="rk-saved-empty-title">No saved stories yet</div>' +
          '<p>Click <strong>Save</strong> on any story — or press <kbd>j</kbd>/<kbd>k</kbd> to step through stories and <kbd>s</kbd> to bookmark it for later.</p>' +
        '</div>';
    } else {
      listHtml = '<div class="rk-saved-list">' + savedItems.map(function (it) {
        var dt = formatSavedDate(it.ts);
        var discuss = it.id ? '<span class="feed-dot"> · </span><a href="/item?id=' + esc(it.id) + '">Discuss</a>' : '';
        return (
          '<article class="rk-saved-row">' +
            '<div class="rk-saved-main">' +
              '<a class="rk-saved-title" href="' + esc(it.url) + '" target="_blank" rel="noopener">' + esc(it.title) + '</a>' +
              '<div class="rk-saved-meta">' +
                (it.source ? '<span>' + esc(it.source) + '</span>' : '') +
                (dt ? '<span class="feed-dot"> · </span><span>Saved ' + esc(dt) + '</span>' : '') +
                discuss +
              '</div>' +
            '</div>' +
            '<button type="button" class="rk-remove-btn" data-rk-remove="' + esc(it.key) + '" title="Remove from saved">Remove</button>' +
          '</article>'
        );
      }).join('') + '</div>';
    }

    panel.innerHTML =
      '<div class="rk-saved-head">' +
        '<div><strong class="rk-saved-h">Saved Reading List (' + savedItems.length + ')</strong><div class="rk-saved-sub">' + syncNote + '</div></div>' +
        '<div class="rk-saved-acts">' + actionsHtml + '</div>' +
      '</div>' +
      listHtml;

    panel.querySelectorAll('[data-rk-remove]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var k = btn.getAttribute('data-rk-remove');
        if (savedByKey[k]) toggleSave(savedByKey[k]);
      });
    });
    var helpBtn = panel.querySelector('[data-rk-act="help"]');
    if (helpBtn) helpBtn.addEventListener('click', toggleShortcutModal);
    var copyBtn = panel.querySelector('[data-rk-act="copy-md"]');
    if (copyBtn) copyBtn.addEventListener('click', exportSavedMarkdown);
    var clrBtn = panel.querySelector('[data-rk-act="clear"]');
    if (clrBtn) clrBtn.addEventListener('click', function () {
      if (savedItems.length <= 1 || window.confirm('Clear all ' + savedItems.length + ' saved stories?')) {
        clearAllSaved();
      }
    });
  }

  function openSavedView () {
    savedViewOpen = true;
    var toggle = document.querySelector('.feed-mode-toggle');
    if (toggle) {
      toggle.querySelectorAll('.feed-mode-btn').forEach(function (b) {
        b.classList.toggle('is-active', b.id === 'feed-mode-saved');
      });
    }
    setUnderlyingFeedHidden(true);
    renderSavedPanel();
  }

  function closeSavedView (restoreActiveBtn) {
    if (!savedViewOpen) return;
    savedViewOpen = false;
    var tab = document.getElementById('feed-mode-saved');
    if (tab) tab.classList.remove('is-active');
    setUnderlyingFeedHidden(false);
    renderSavedPanel();
    if (restoreActiveBtn) {
      var allBtn = document.getElementById('feed-mode-all');
      if (allBtn) allBtn.classList.add('is-active');
    }
  }

  function injectFeedControls () {
    var toggle = document.querySelector('.feed-mode-toggle');
    if (toggle && !document.getElementById('feed-mode-saved')) {
      var btn = document.createElement('button');
      btn.id = 'feed-mode-saved';
      btn.type = 'button';
      btn.className = 'feed-mode-btn rk-saved-tab';
      btn.innerHTML = BOOKMARK_SVG + '<span>Saved</span><span class="rk-tab-cnt" style="display:none"></span>';
      btn.addEventListener('click', function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        if (savedViewOpen) closeSavedView(true);
        else openSavedView();
      });
      toggle.appendChild(btn);
      updateTabBadge();

      // Any click on another feed tab closes the Saved panel cleanly
      toggle.addEventListener('click', function (ev) {
        var other = ev.target && ev.target.closest ? ev.target.closest('.feed-mode-btn') : null;
        if (other && other.id !== 'feed-mode-saved' && savedViewOpen) {
          closeSavedView(false);
        }
      }, true);
    }
  }

  /* ---- Keyboard Power-Reader Navigation ---- */
  function visibleCards () {
    var all = document.querySelectorAll('.feed-card');
    var vis = [];
    for (var i = 0; i < all.length; i++) {
      if (all[i].offsetParent !== null) vis.push(all[i]);
    }
    return vis;
  }

  function clearKbFocus () {
    kbIndex = -1;
    var cur = document.querySelectorAll('.feed-card.is-kb-focus');
    for (var i = 0; i < cur.length; i++) cur[i].classList.remove('is-kb-focus');
  }

  function focusCardAt (idx) {
    var cards = visibleCards();
    if (!cards.length) return;
    if (idx < 0) idx = 0;
    if (idx >= cards.length) idx = cards.length - 1;
    clearKbFocus();
    kbIndex = idx;
    var card = cards[idx];
    card.classList.add('is-kb-focus');
    try { card.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (_) {}
  }

  function toggleShortcutModal () {
    var modal = document.getElementById('rk-shortcut-modal');
    if (modal) {
      modal.remove();
      return;
    }
    modal = document.createElement('div');
    modal.id = 'rk-shortcut-modal';
    modal.className = 'rk-modal-backdrop';
    modal.innerHTML =
      '<div class="rk-modal" role="dialog" aria-modal="true" aria-label="Keyboard shortcuts">' +
        '<div class="rk-modal-head"><strong>Keyboard Shortcuts</strong><button type="button" class="rk-modal-x" aria-label="Close">✕</button></div>' +
        '<div class="rk-kbd-grid">' +
          '<div><kbd>j</kbd> / <kbd>k</kbd></div><div>Next / previous story</div>' +
          '<div><kbd>o</kbd> or <kbd>Enter</kbd></div><div>Open selected story</div>' +
          '<div><kbd>s</kbd></div><div>Save / unsave selected story</div>' +
          '<div><kbd>c</kbd></div><div>Open discussion comments</div>' +
          '<div><kbd>/</kbd></div><div>Focus search</div>' +
          '<div><kbd>?</kbd></div><div>Toggle this shortcuts guide</div>' +
          '<div><kbd>Esc</kbd></div><div>Close panel / clear selection</div>' +
        '</div>' +
      '</div>';
    modal.addEventListener('click', function (ev) {
      if (ev.target === modal || (ev.target.closest && ev.target.closest('.rk-modal-x'))) {
        modal.remove();
      }
    });
    document.body.appendChild(modal);
  }

  function isEditableTarget (t) {
    if (!t) return false;
    var tag = (t.tagName || '').toUpperCase();
    return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || t.isContentEditable;
  }

  function onKeyDown (ev) {
    if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
    if (isEditableTarget(ev.target)) return;
    var key = ev.key;

    if (key === '?') {
      ev.preventDefault();
      toggleShortcutModal();
      return;
    }
    if (key === 'Escape') {
      var modal = document.getElementById('rk-shortcut-modal');
      if (modal) { modal.remove(); return; }
      if (savedViewOpen) { closeSavedView(true); return; }
      if (kbIndex >= 0) clearKbFocus();
      return;
    }
    if (savedViewOpen) return;

    if (key === 'j') {
      ev.preventDefault();
      focusCardAt(kbIndex < 0 ? 0 : kbIndex + 1);
      return;
    }
    if (key === 'k') {
      ev.preventDefault();
      focusCardAt(kbIndex <= 0 ? 0 : kbIndex - 1);
      return;
    }
    if (kbIndex >= 0) {
      var cards = visibleCards();
      var card = cards[kbIndex];
      if (!card) return;
      if (key === 's') {
        ev.preventDefault();
        var meta = extractCardMeta(card);
        if (meta) toggleSave(meta);
        return;
      }
      if (key === 'o' || (key === 'Enter' && ev.target === document.body)) {
        var link = card.querySelector('.feed-hl a[href], .titleline > a[href]');
        if (link) {
          ev.preventDefault();
          link.click();
        }
        return;
      }
      if (key === 'c') {
        var clink = card.querySelector('a[href*="item?id="]');
        if (clink) {
          ev.preventDefault();
          location.href = clink.href;
        }
        return;
      }
    }
  }

  /* =========================================================================
   * RSS SUBSCRIBE MODAL (Footer Link) & HUB CLICK TELEMETRY
   * ========================================================================= */
  function trackPulse (evName, extra) {
    try {
      if (typeof window.sitePulse === 'function') window.sitePulse(evName, extra || {});
    } catch (_) {}
  }

  function closeRssModal () {
    var existing = document.getElementById('rk-rss-backdrop');
    if (existing) existing.remove();
  }

  function openRssModal () {
    closeRssModal();
    trackPulse('rss_open', { l: siteSlug });
    var rssUrl = location.origin + '/rss';
    var encUrl = encodeURIComponent(rssUrl);
    var extraHub = siteSlug === 'ml-news'
      ? { href: '/explainers', label: 'Browse Visual Paper Explainers →' }
      : siteSlug === 'trader-news'
      ? { href: '/mega-caps', label: 'Browse Global Mega-Caps & Sectors →' }
      : { href: '/biggest-rounds', label: 'Browse Biggest Funding Rounds →' };

    var backdrop = document.createElement('div');
    backdrop.id = 'rk-rss-backdrop';
    backdrop.className = 'rk-modal-backdrop';
    backdrop.setAttribute('role', 'dialog');
    backdrop.setAttribute('aria-modal', 'true');
    backdrop.setAttribute('aria-label', 'Subscribe to ' + siteTitle + ' via RSS');
    backdrop.innerHTML =
      '<div class="rk-rss-modal">' +
        '<div class="rk-rss-head">' +
          '<div>' +
            '<div class="rk-rss-title">Follow ' + esc(siteTitle) + ' via RSS</div>' +
            '<div class="rk-rss-sub">Updated daily · zero tracking · works in any feed reader</div>' +
          '</div>' +
          '<button type="button" class="rk-rss-close" data-rk-rss-close="1" aria-label="Close">×</button>' +
        '</div>' +
        '<div class="rk-rss-copy-row">' +
          '<input type="text" class="rk-rss-input" readonly value="' + esc(rssUrl) + '" aria-label="RSS Feed URL">' +
          '<button type="button" class="rk-rss-copy-btn" data-rk-rss-copy="1">Copy URL</button>' +
        '</div>' +
        '<div class="rk-rss-readers">' +
          '<a class="rk-rss-reader-btn" href="https://feedly.com/i/subscription/feed/' + encUrl + '" target="_blank" rel="noopener" data-hub-link="rss:feedly">Open in Feedly ↗</a>' +
          '<a class="rk-rss-reader-btn" href="https://www.inoreader.com/?add_feed=' + encUrl + '" target="_blank" rel="noopener" data-hub-link="rss:inoreader">Open in Inoreader ↗</a>' +
          '<a class="rk-rss-reader-btn" href="/rss" target="_blank" rel="noopener" data-hub-link="rss:xml">View Raw XML ↗</a>' +
        '</div>' +
        '<div class="rk-rss-foot">' +
          '<a href="/this-week" data-hub-link="rss:this-week">Read This Week’s Digest →</a>' +
          '<a href="' + extraHub.href + '" data-hub-link="rss:extra">' + esc(extraHub.label) + '</a>' +
        '</div>' +
      '</div>';

    backdrop.addEventListener('click', function (ev) {
      if (ev.target === backdrop || ev.target.closest('[data-rk-rss-close]')) {
        closeRssModal();
        return;
      }
      var copyBtn = ev.target.closest('[data-rk-rss-copy]');
      if (copyBtn) {
        trackPulse('rss_copy', { l: siteSlug });
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(rssUrl).then(function () {
            copyBtn.textContent = 'Copied ✓';
            copyBtn.classList.add('is-copied');
            window.setTimeout(function () {
              copyBtn.textContent = 'Copy URL';
              copyBtn.classList.remove('is-copied');
            }, 1800);
          }).catch(function () {});
        } else {
          var inp = backdrop.querySelector('.rk-rss-input');
          if (inp) { inp.select(); try { document.execCommand('copy'); copyBtn.textContent = 'Copied ✓'; } catch (_) {} }
        }
      }
    });
    document.body.appendChild(backdrop);
  }

  function wireDay6Events () {
    document.addEventListener('click', function (ev) {
      var rssTrigger = ev.target && ev.target.closest ? ev.target.closest('[data-rss-modal]') : null;
      if (rssTrigger) {
        ev.preventDefault();
        openRssModal();
        return;
      }
      var hubEl = ev.target && ev.target.closest ? ev.target.closest('[data-hub-link]') : null;
      if (hubEl) {
        trackPulse('hub_click', { l: hubEl.getAttribute('data-hub-link') || '' });
      }
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && document.getElementById('rk-rss-backdrop')) {
        closeRssModal();
      }
    });
  }

  function boot () {
    loadLocal();
    injectFeedControls();
    decorateAllCards(document);
    syncAccountSaved();
    wireDay6Events();

    document.addEventListener('keydown', onKeyDown);

    if (typeof MutationObserver !== 'undefined' && document.body) {
      var scheduled = false;
      var obs = new MutationObserver(function () {
        if (scheduled) return;
        scheduled = true;
        window.requestAnimationFrame(function () {
          scheduled = false;
          decorateAllCards(document);
        });
      });
      obs.observe(document.body, { childList: true, subtree: true });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
