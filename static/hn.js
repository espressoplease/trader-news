function $ (id) { return document.getElementById(id); }
function byClass (el, cl) { return el ? el.getElementsByClassName(cl) : [] }
function byTag (el, tg) { return el ? el.getElementsByTagName(tg) : [] }
function allof (cl) { return byClass(document, cl) }
function classes (el) {
  var cn = el && el.className;
  if (!cn) return [];
  var str = typeof cn === 'string' ? cn : (typeof cn.baseVal === 'string' ? cn.baseVal : '');
  return str ? str.split(' ') : [];
}
function hasClass (el, cl) { return afind(cl, classes(el)) }
function addClass (el, cl) { if (el) { var a = classes(el); if (!afind(cl, a)) { a.unshift(cl); el.className = a.join(' ')}} }
function remClass (el, cl) { if (el) { var a = classes(el); arem(a, cl); el.className = a.join(' ') } }
function uptil (el, f) { if (el) return f(el) ? el : uptil(el.parentNode, f) }
function upclass (el, cl) { return uptil(el, function (x) { return hasClass(x, cl) }) }
function html (el) { return el ? el.innerHTML : null; }
function attr (el, name) { return el.getAttribute(name) }
function tonum (x) { var n = parseFloat(x); return isNaN(n) ? null : n }
function remEl (el) { el.parentNode.removeChild(el) }
function posf (f, a) { for (var i=0; i < a.length; i++) { if (f(a[i])) return i; } return -1; }
function apos (x, a) { return (typeof x == 'function') ? posf(x,a) : Array.prototype.indexOf.call(a,x) }
function afind (x, a) { var i = apos(x, a); return (i >= 0) ? a[i] : null; }
function acut (a, m, n) { return Array.prototype.slice.call(a, m, n) }
function aeach (fn, a) { return Array.prototype.forEach.call(a, fn) }
function arem (a, x) { var i = apos(x, a); if (i >= 0) { a.splice(i, 1); } return a; }
function alast (a) { return a[a.length - 1] }
function vis (el, on) { if (el) { (on ? remClass : addClass)(el, 'nosee') } }
function setshow (el, on) { (on ? remClass : addClass)(el, 'noshow') }
function send (url) { var req = new XMLHttpRequest(); req.open('GET', url); req.send(); }

function ind (tr) {
  var el = byClass(tr, 'ind')[0];
  return el ? tonum(attr(el, 'indent')) : null;
}

var anonVoteStorageKey = 'trader-news.anon-votes.v1';

function readAnonVotes () {
  try {
    var raw = JSON.parse(localStorage.getItem(anonVoteStorageKey));
    return raw && typeof raw === 'object' ? raw : {};
  } catch (_) { return {}; }
}

function writeAnonVotes (map) {
  try { localStorage.setItem(anonVoteStorageKey, JSON.stringify(map)); } catch (_) {}
}

function setScoreText (id, score) {
  if (typeof score !== 'number' || isNaN(score)) return;
  var safeId = String(id).replace(/"/g, '');
  var els = document.querySelectorAll('[id="score_' + safeId + '"]');
  for (var i = 0; i < els.length; i++) {
    var el = els[i];
    el.textContent = hasClass(el, 'feed-vote-count')
      ? String(score)
      : (score + (score === 1 ? ' point' : ' points'));
  }
}

function vurl (id, how, auth, _goto) {
  return "vote?id=" + encodeURIComponent(id) + "&how=" + encodeURIComponent(how) +
    (auth ? "&auth=" + encodeURIComponent(auth) : "") +
    "&goto=" + encodeURIComponent(_goto || "") + "&js=t"
}

function applyVoteUI (id, how, auth, _goto) {
  if (how == 'un') return;
  var safeId = String(id).replace(/"/g, '');
  var upEls = document.querySelectorAll('[id="up_' + safeId + '"]');
  for (var i = 0; i < upEls.length; i++) {
    var upEl = upEls[i];
    var votedUp = how == 'up';
    remClass(upEl, 'nosee');
    if (votedUp) {
      addClass(upEl, 'is-voted');
      addClass(upEl, 'is-static');
      remClass(upEl, 'clicky');
      upEl.removeAttribute('href');
      upEl.title = 'Upvoted';
      upEl.setAttribute('aria-pressed', 'true');
    }
  }
  vis($('down_' + id), false);
  var unvEl = $('unv_' + id);
  if (unvEl) unvEl.innerHTML = '';
}

function vote (id, how, auth, _goto) {
  if (how == 'un') return;
  var upEl = $('up_' + id);
  var isComment = !!(upEl && upclass(upEl, 'comtr'));
  applyVoteUI(id, how, auth, _goto);
  var scoreEl = $('score_' + id);
  if (scoreEl) {
    var current = tonum(scoreEl.textContent);
    if (current !== null) {
      var delta = how == 'up' ? 1 : (how == 'down' ? -1 : 0);
      setScoreText(id, Math.max(0, current + delta));
    }
  }
  if (!$('logout') && how == 'up') {
    var stored = readAnonVotes();
    stored[id] = { voted: true, at: Date.now() };
    writeAnonVotes(stored);
  }
  fetch(vurl(id, how, auth, _goto), {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: 'js=t'
  })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (data) {
      if (data && typeof data.score === 'number') {
        setScoreText(id, data.score);
        if (!$('logout') && how == 'up') {
          var latest = readAnonVotes();
          latest[id] = { voted: true, score: data.score, at: Date.now() };
          writeAnonVotes(latest);
        }
      }
    })
    .catch(function () {});
}

function restoreAnonVotes () {
  if ($('logout')) return;
  var stored = readAnonVotes();
  Object.keys(stored).forEach(function (id) {
    var up = $('up_' + id);
    if (!up) return;
    var entry = stored[id];
    var p = up.href ? new URL(up.href, location).searchParams : null;
    applyVoteUI(id, 'up', p ? (p.get('auth') || '') : '', p ? (p.get('goto') || '') : '');
    if (entry && typeof entry.score === 'number') {
      var scoreEl = $('score_' + id);
      var current = scoreEl ? tonum(scoreEl.textContent) : null;
      if (current === null || entry.score > current) setScoreText(id, entry.score);
    }
  });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', restoreAnonVotes);
else restoreAnonVotes();

function nextcomm (el) {
  while (el = el.nextElementSibling) {
    if (hasClass(el, 'comtr')) return el;
  }
}

function hidekids (tr) {
  var n = ind(tr);
  while ((tr = nextcomm(tr)) && ind(tr) > n) {
    setshow(tr, false);
  }
}

function showkids (tr) {
  var m = ind(tr);
  while (tr = nextcomm(tr)) {
    var n = ind(tr);
    if (n <= m) return;
    if (n == m + 1) {
      setshow(tr, true);
      (hasClass(tr, 'coll') ? hidekids : showkids)(tr);
    }
  }
}

function toggleCollapse (id) {
  var tr = $(id), coll = !hasClass(tr, 'coll');
  collstate(tr, coll);
  (coll ? hidekids : showkids)(tr);
  if ($('logout')) {
    send('collapse?id=' + id + (coll ? '' : '&un=true'));
  }
}

function collstate (tr, coll) {
  (coll ? addClass : remClass)(tr, 'coll');
  vis(byClass(tr, 'votelinks')[0], !coll);
  setshow(byClass(tr, 'comment')[0], !coll);
  var el = byClass(tr, 'togg')[0];
  el.innerHTML = coll ? ('[' + attr(el, 'n') + ' more]') : '[–]';
}

function onop () { return attr(byTag(document,'html')[0],'op') }

function ranknum (el) {
  var s = html(el) || "";
  var a = s.match(/[0-9]+/);
  if (a) {
    return tonum(a[0]);
  }
}

var n1 = ranknum(allof('rank')[0]) || 1;

function newstory (pair) {
  if (pair) {
    var sp = alast(allof('spacer'));
    sp.insertAdjacentHTML('afterend', pair[0] + sp.outerHTML);
    fixranks();
    if (onop() == 'newest') {
      var n = ranknum(alast(allof('rank')));
      allof('morelink')[0].href = 'newest?next=' + pair[1] + '&n=' + (n + 1);
    }
  }
}

function fixranks () {
  var rks = allof('rank');
  aeach(function (rk) { rk.innerHTML = (apos(rk,rks) + n1) + '.' }, rks);
}

function moreurl () { return allof('morelink')[0].href }
function morenext () { return tonum(moreurl().split('next=')[1]) }

function hidestory (el, id) {
  for (var i=0; i < 2; i++) { remEl($(id).nextSibling) }
  remEl($(id));
  fixranks();
  var next = (onop() == 'newest' && morenext()) ? ('&next=' + morenext()) : '';
  var url = el.href.replace('hide', 'snip-story').replace('goto', 'onop');
  fetch(url + next).then(r => r.json()).then(newstory);
}

function onclick (ev) {
  var el = upclass(ev.target, 'clicky');
  if (el) {
    var u = new URL(el.href, location);
    var p = u.searchParams;
    if (u.pathname == '/vote') {
      vote(p.get('id'), p.get('how'), p.get('auth'), p.get('goto'));
    } else if (u.pathname == '/hide') {
      hidestory(el, p.get('id'));
    } else if (hasClass(el, 'togg')) {
      toggleCollapse(attr(el, 'id'));
    } else {
      $(u.hash.substring(1)).scrollIntoView({behavior: "smooth"})
    }
    ev.stopPropagation();
    ev.stopImmediatePropagation();
    ev.preventDefault();
    return false;
  }
}

document.addEventListener("click", onclick);

/* Live community chat + submit title counter (runs after DOM ready!). */
(function () {
  function initSubmitCounter () {
    var titleInput = $('submit-title');
    var counter = $('submit-title-count');
    if (titleInput && counter) {
      var max = parseInt(titleInput.getAttribute('maxlength') || '80', 10) || 80;
      function sync () {
        var len = titleInput.value.length;
        counter.textContent = len + ' / ' + max;
        counter.classList.toggle('is-near-limit', len >= max - 10);
      }
      titleInput.addEventListener('input', sync);
      sync();
    }

    var root = $('submit-meta-form');
    var kindInput = $('submit-kind');
    if (!root || !kindInput) return;

    var site = root.getAttribute('data-submit-site') || 'trader';
    var urlInput = $('submit-url');
    var urlReq = $('submit-url-req');
    var srcInput = $('submit-source');
    var srcLabel = $('submit-source-label');
    var srcReq = $('submit-source-req');
    var symInput = $('submit-symbols');
    var symReq = $('submit-symbols-req');
    var tagsInput = $('submit-tags');
    var tagsReq = $('submit-tags-req');
    var geoInput = $('submit-geo');
    var geoReq = $('submit-geo-req');
    var compInput = $('submit-company');
    var stageInput = $('submit-stage');
    var sectorInput = $('submit-sector');
    var textLabel = $('submit-text-label');

    function setReqBadge (el, required, optText) {
      if (!el) return;
      if (required) {
        el.className = 'form-req';
        el.textContent = '*';
      } else {
        el.className = 'form-opt';
        el.textContent = optText || '(optional)';
      }
    }

    function applyKind (kind) {
      kindInput.value = kind;
      var pills = root.querySelectorAll('[data-submit-kind]');
      for (var i = 0; i < pills.length; i++) {
        var active = pills[i].getAttribute('data-submit-kind') === kind;
        pills[i].classList.toggle('is-active', active);
        pills[i].setAttribute('aria-pressed', active ? 'true' : 'false');
      }
      var scoped = root.querySelectorAll('[data-for-types]');
      for (var j = 0; j < scoped.length; j++) {
        var allowed = (scoped[j].getAttribute('data-for-types') || '').split(',');
        var show = allowed.indexOf(kind) >= 0;
        scoped[j].classList.toggle('noshow', !show);
      }
      var hasUrl = !!(urlInput && urlInput.value.trim());
      var needUrl = (kind === 'company' || kind === 'podcast' || kind === 'funding');
      if (urlInput) urlInput.required = needUrl;
      setReqBadge(urlReq, needUrl, '(optional for discussion)');

      var needSrc = (kind === 'podcast') || (kind === 'opinion' && hasUrl);
      if (srcInput) srcInput.required = needSrc;
      if (srcLabel) {
        srcLabel.textContent = kind === 'podcast'
          ? 'Podcast Show Name'
          : (kind === 'funding' ? 'Press Source' : (site === 'venture' ? 'Author / Publication' : 'Source / Publication'));
      }
      if (srcInput) {
        srcInput.placeholder = kind === 'podcast'
          ? (site === 'venture' ? 'e.g. Acquired, No Priors, 20VC, Lenny\'s Podcast' : 'e.g. Odd Lots, Invest Like the Best, Acquired')
          : (kind === 'funding' ? 'e.g. TechCrunch, Tech.eu, Company Blog' : (site === 'venture' ? 'e.g. Elad Gil, Not Boring, SemiAnalysis' : 'e.g. The Diff, BIS, Net Interest, FT'));
      }
      setReqBadge(srcReq, needSrc, kind === 'opinion' ? '(required with URL)' : '(optional)');

      if (symInput) {
        var needSym = (kind === 'company');
        symInput.required = needSym;
        setReqBadge(symReq, needSym, '(optional)');
      }

      if (tagsInput) {
        var needTags = (kind === 'technical');
        tagsInput.required = needTags;
        setReqBadge(tagsReq, needTags, '(comma-separated, up to 4)');
      }

      if (geoInput) {
        var needGeo = (kind === 'funding');
        geoInput.required = needGeo;
        setReqBadge(geoReq, needGeo, '(optional)');
      }

      if (compInput) compInput.required = (kind === 'funding');
      if (stageInput) stageInput.required = (kind === 'funding');
      if (sectorInput) sectorInput.required = (kind === 'funding');
      if (textLabel) {
        textLabel.textContent = kind === 'funding'
          ? '1-sentence startup summary & round notes'
          : 'Notes or discussion prompt';
      }
    }

    function syncTagChips () {
      if (!tagsInput) return;
      var cur = tagsInput.value.split(',').map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean);
      var chips = root.querySelectorAll('[data-add-tag]');
      for (var i = 0; i < chips.length; i++) {
        var t = chips[i].getAttribute('data-add-tag');
        chips[i].classList.toggle('is-picked', cur.indexOf(t) >= 0);
      }
    }

    root.addEventListener('click', function (ev) {
      var pill = ev.target && ev.target.closest ? ev.target.closest('[data-submit-kind]') : null;
      if (pill) {
        applyKind(pill.getAttribute('data-submit-kind'));
        return;
      }
      var chip = ev.target && ev.target.closest ? ev.target.closest('[data-add-tag]') : null;
      if (chip && tagsInput) {
        var tag = chip.getAttribute('data-add-tag');
        var list = tagsInput.value.split(',').map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean);
        var idx = list.indexOf(tag);
        if (idx >= 0) list.splice(idx, 1);
        else if (list.length < 4) list.push(tag);
        tagsInput.value = list.join(', ');
        syncTagChips();
      }
    });

    if (urlInput) urlInput.addEventListener('input', function () { applyKind(kindInput.value); });
    if (tagsInput) tagsInput.addEventListener('input', syncTagChips);

    applyKind(kindInput.value || (site === 'venture' ? 'opinion' : 'macro'));
    syncTagChips();
  }

  function initChat () {
    var chat = $('trader-chat');
    var messages = $('trader-chat-messages');
    if (!chat || !messages) return;
    var older = $('trader-chat-load-older');
    var olderWrap = $('trader-chat-history-controls');
    var refreshBtn = $('trader-chat-refresh-now');
    var input = $('trader-chat-input');
    var countEl = $('trader-chat-count');
    var refreshEvery = 30000, refreshTimer, countdownTimer, remaining = refreshEvery;
    var seen = Object.create(null);

    // Seed seen IDs from server-rendered rows to guarantee zero duplicates.
    var existing = messages.querySelectorAll('[data-msg-id]');
    for (var i = 0; i < existing.length; i++) {
      var eid = parseInt(existing[i].getAttribute('data-msg-id') || '0', 10);
      if (eid > 0) seen[eid] = true;
    }

    if (input) {
      var maxLen = parseInt(input.getAttribute('maxlength') || '500', 10) || 500;
      function syncCount () {
        if (!countEl) return;
        var n = input.value.length;
        countEl.textContent = n + ' / ' + maxLen;
        countEl.classList.toggle('is-near-limit', n >= maxLen - 40);
      }
      input.addEventListener('input', syncCount);
      input.addEventListener('keydown', function (ev) {
        if ((ev.metaKey || ev.ctrlKey) && ev.key === 'Enter') {
          var form = input.form || input.closest('form');
          if (form && input.value.trim()) {
            ev.preventDefault();
            form.submit();
          }
        }
      });
      syncCount();
    }

    function avatarHue (user) {
      var s = String(user || '').toLowerCase();
      var idx = s.length ? 'abcdefghijklmnopqrstuvwxyz0123456789'.indexOf(s.charAt(0)) : 0;
      if (idx < 0) idx = 0;
      return (s.length + idx) % 6;
    }

    function formatAge (created) {
      if (!created) return 'just now';
      var secs = Math.max(0, Math.floor(Date.now() / 1000) - Number(created));
      if (secs < 60) return 'just now';
      if (secs < 3600) return Math.floor(secs / 60) + 'm ago';
      if (secs < 86400) return Math.floor(secs / 3600) + 'h ago';
      return Math.floor(secs / 86400) + 'd ago';
    }

    function updateCountdown () {
      var label = $('trader-chat-refresh');
      if (!label) return;
      label.textContent = document.hidden
        ? 'Paused while tab is hidden'
        : 'Next refresh in ' + Math.ceil(remaining / 1000) + 's';
    }

    function renderMessage (msg) {
      if (!msg || msg.deleted) return null;
      var id = parseInt(msg.id, 10);
      if (id > 0 && seen[id]) return null;
      if (id > 0) seen[id] = true;

      var row = document.createElement('div');
      row.className = 'trader-chat-message';
      if (id > 0) row.setAttribute('data-msg-id', String(id));

      var avatar = document.createElement('div');
      avatar.className = 'trader-chat-avatar';
      avatar.setAttribute('data-hue', String(avatarHue(msg.user)));
      avatar.setAttribute('aria-hidden', 'true');
      avatar.textContent = String(msg.user || '?').charAt(0).toUpperCase();

      var main = document.createElement('div');
      main.className = 'trader-chat-msg-main';

      var meta = document.createElement('div');
      meta.className = 'trader-chat-meta';
      var metaLeft = document.createElement('span');
      metaLeft.className = 'trader-chat-meta-left';

      var userLink = document.createElement('a');
      userLink.className = 'hnuser';
      userLink.href = 'user?id=' + encodeURIComponent(msg.user || '');
      userLink.textContent = (msg.user || '') + (msg.referralStars || '');
      metaLeft.appendChild(userLink);

      var timeEl = document.createElement('span');
      timeEl.className = 'trader-chat-time';
      timeEl.textContent = formatAge(msg.created);
      metaLeft.appendChild(timeEl);

      meta.appendChild(metaLeft);

      var body = document.createElement('div');
      body.className = 'trader-chat-body';
      body.textContent = msg.text || '';

      main.appendChild(meta);
      main.appendChild(body);
      row.appendChild(avatar);
      row.appendChild(main);
      return row;
    }

    function hideEmptyState () {
      var empty = $('trader-chat-empty');
      if (empty && empty.parentNode) empty.parentNode.removeChild(empty);
    }

    function refreshChat (manual) {
      if (document.hidden && !manual) return;
      var since = attr(chat, 'data-last-id') || '0';
      if (refreshBtn && manual) {
        refreshBtn.disabled = true;
        refreshBtn.textContent = 'Checking…';
      }
      fetch('/chat.json?since=' + encodeURIComponent(since), {
        credentials: 'same-origin',
        headers: {'Accept': 'application/json'}
      }).then(function (r) { return r.ok ? r.json() : null; }).then(function (data) {
        if (!data || !data.messages || !data.messages.length) return;
        var added = 0;
        aeach(function (msg) {
          var id = parseInt(msg.id, 10);
          var last = parseInt(attr(chat, 'data-last-id') || '0', 10);
          if (id > last) chat.setAttribute('data-last-id', String(id));
          var oldest = parseInt(attr(chat, 'data-oldest-id') || '0', 10);
          if (id > 0 && (oldest === 0 || id < oldest)) chat.setAttribute('data-oldest-id', String(id));
          var row = renderMessage(msg);
          if (row) {
            hideEmptyState();
            messages.appendChild(row);
            added++;
          }
        }, data.messages);
        if (added > 0 && messages.scrollHeight > messages.clientHeight) {
          messages.scrollTop = messages.scrollHeight;
        }
      }).catch(function () {}).finally(function () {
        if (refreshBtn && manual) {
          refreshBtn.disabled = false;
          refreshBtn.textContent = 'Refresh';
        }
      });
    }

    function loadOlderMessages () {
      if (!older || older.disabled) return;
      var before = attr(chat, 'data-oldest-id') || '0';
      older.disabled = true;
      older.textContent = 'Loading older messages…';
      fetch('/chat.json?before=' + encodeURIComponent(before), {
        credentials: 'same-origin',
        headers: {'Accept': 'application/json'}
      }).then(function (r) { return r.ok ? r.json() : null; }).then(function (data) {
        if (!data || !data.messages || !data.messages.length) {
          if (olderWrap && olderWrap.parentNode) olderWrap.parentNode.removeChild(olderWrap);
          else older.textContent = 'No older messages';
          return;
        }
        var fragment = document.createDocumentFragment();
        aeach(function (msg) {
          var row = renderMessage(msg);
          if (row) fragment.appendChild(row);
        }, data.messages);
        messages.insertBefore(fragment, messages.firstChild);
        chat.setAttribute('data-oldest-id', String(data.messages[0].id));
        if (data.hasOlder === false) {
          if (olderWrap && olderWrap.parentNode) olderWrap.parentNode.removeChild(olderWrap);
        } else {
          older.disabled = false;
          older.textContent = 'Load older messages';
        }
      }).catch(function () {
        older.disabled = false;
        older.textContent = 'Load older messages';
      });
    }

    if (older) older.addEventListener('click', loadOlderMessages);
    if (refreshBtn) {
      refreshBtn.addEventListener('click', function () {
        refreshChat(true);
        scheduleRefresh();
      });
    }

    function scheduleRefresh () {
      window.clearTimeout(refreshTimer);
      remaining = refreshEvery;
      updateCountdown();
      if (document.hidden) return;
      refreshTimer = window.setTimeout(function () {
        refreshChat(false);
        scheduleRefresh();
      }, refreshEvery);
    }

    countdownTimer = window.setInterval(function () {
      if (!document.hidden) {
        remaining = Math.max(0, remaining - 1000);
        updateCountdown();
      }
    }, 1000);
    document.addEventListener('visibilitychange', scheduleRefresh);
    scheduleRefresh();
  }

  function boot () {
    initSubmitCounter();
    initChat();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();

(function () {
  var SISTER_HOSTS = {
    'venturenews.fyi': 1, 'www.venturenews.fyi': 1,
    'tradernews.fyi': 1, 'www.tradernews.fyi': 1,
    'mlnews.fyi': 1, 'www.mlnews.fyi': 1,
    'f1news.fyi': 1, 'www.f1news.fyi': 1
  };
  var SIGNED_PARAMS = ['x-amz-signature', 'signature', 'googleaccessid', 'sig', 'token'];
  var refHost = (location.hostname || '').replace(/^www\./i, '').toLowerCase();
  var refSource = (refHost && refHost !== 'localhost' && refHost !== '127.0.0.1') ? refHost : 'tradernews.fyi';

  function shouldAppendRef (parsed, a) {
    if (a && a.getAttribute('data-no-ref') === '1') return false;
    var host = (parsed.hostname || '').toLowerCase();
    if (!host || SISTER_HOSTS[host]) return false;
    if ((host === 'x.com' || host === 'twitter.com') && parsed.pathname.indexOf('/intent/') === 0) return false;
    if (parsed.searchParams.has('utm_source')) return false;
    var lowSearch = (parsed.search || '').toLowerCase();
    for (var i = 0; i < SIGNED_PARAMS.length; i++) {
      if (lowSearch.indexOf(SIGNED_PARAMS[i] + '=') >= 0) return false;
    }
    return true;
  }

  function enhanceExternalLink (a) {
    if (!a || !a.getAttribute) return;
    var href = a.getAttribute('href');
    if (!href || href.charAt(0) === '#' || href.indexOf('javascript:') === 0 || href.indexOf('mailto:') === 0 || href.indexOf('tel:') === 0) return;
    try {
      var parsed = new URL(a.href, location.href);
      if ((parsed.protocol !== 'http:' && parsed.protocol !== 'https:') || parsed.origin === location.origin) return;
      a.setAttribute('target', '_blank');
      var relTokens = (a.getAttribute('rel') || '').split(/\s+/).filter(function (t) {
        return t && t.toLowerCase() !== 'noreferrer';
      });
      if (relTokens.indexOf('noopener') < 0) relTokens.push('noopener');
      a.setAttribute('rel', relTokens.join(' '));
      if (shouldAppendRef(parsed, a)) {
        parsed.searchParams.set('utm_source', refSource);
        a.setAttribute('href', parsed.toString());
      }
    } catch (_) {}
  }

  function markExternalLinks (root) {
    if (!root) return;
    if (root.nodeType === 1 && root.tagName === 'A' && root.hasAttribute('href')) enhanceExternalLink(root);
    if (!root.querySelectorAll) return;
    var links = root.querySelectorAll('a[href]');
    for (var i = 0; i < links.length; i++) enhanceExternalLink(links[i]);
  }

  function startObserver () {
    markExternalLinks(document);
    if (typeof MutationObserver === 'undefined' || !document.body) return;
    var pending = [];
    var scheduled = false;
    var obs = new MutationObserver(function (mutations) {
      for (var i = 0; i < mutations.length; i++) {
        var added = mutations[i].addedNodes;
        for (var j = 0; j < added.length; j++) {
          if (added[j] && added[j].nodeType === 1) pending.push(added[j]);
        }
      }
      if (pending.length && !scheduled) {
        scheduled = true;
        window.requestAnimationFrame(function () {
          scheduled = false;
          var batch = pending.splice(0, pending.length);
          for (var k = 0; k < batch.length; k++) markExternalLinks(batch[k]);
        });
      }
    });
    obs.observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', startObserver);
  else startObserver();

  var CLICK_STORAGE_KEY = 'news.story-clicks.v1';
  function readClickedStories () {
    try {
      var raw = JSON.parse(localStorage.getItem(CLICK_STORAGE_KEY) || '{}');
      return (raw && typeof raw === 'object') ? raw : {};
    } catch (_) { return {}; }
  }
  function markClickedStory (id) {
    try {
      var map = readClickedStories();
      if (map[id]) return false;
      map[id] = Date.now();
      var keys = Object.keys(map);
      if (keys.length > 600) {
        keys.sort(function (a, b) { return (map[a] || 0) - (map[b] || 0); });
        for (var i = 0; i < keys.length - 500; i++) delete map[keys[i]];
      }
      localStorage.setItem(CLICK_STORAGE_KEY, JSON.stringify(map));
      return true;
    } catch (_) { return true; }
  }
  function recordOutboundStoryClick (a) {
    if (!a || !a.closest) return;
    if (!a.closest('.feed-hl, .titleline')) return;
    var href = a.getAttribute('href') || '';
    if (!/^https?:\/\//i.test(href)) return;
    try {
      var parsed = new URL(a.href, location.href);
      if (parsed.origin === location.origin) return;
    } catch (_) { return; }
    var row = a.closest('tr.athing[id], .athing[id], .feed-card');
    var id = row && row.getAttribute ? (row.getAttribute('id') || row.getAttribute('data-id') || '') : '';
    if (!id && row && row.querySelector) {
      var sc = row.querySelector('[id^="score_"]');
      if (sc) id = sc.id.replace(/^score_/, '');
    }
    if (!id || !/^-?\d+$/.test(String(id))) return;
    if (!markClickedStory(String(id))) return;
    var scoreEl = (row && row.querySelector && row.querySelector('[id="score_' + id + '"]')) || $('score_' + id);
    if (scoreEl) {
      var cur = tonum(scoreEl.textContent);
      if (cur !== null) setScoreText(id, cur + 1);
    }
    fetch('click?id=' + encodeURIComponent(id) + '&js=t', {
      method: 'POST',
      credentials: 'same-origin',
      keepalive: true,
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: 'js=t'
    })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (data && typeof data.score === 'number') setScoreText(id, data.score);
      })
      .catch(function () {});
  }

  function onLinkEvent (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
    if (!a) return;
    enhanceExternalLink(a);
    if (ev.type === 'click' || (ev.type === 'auxclick' && ev.button === 1)) {
      recordOutboundStoryClick(a);
    }
  }
  document.addEventListener('click', onLinkEvent, true);
  document.addEventListener('auxclick', onLinkEvent, true);
  document.addEventListener('contextmenu', onLinkEvent, true);
})();
