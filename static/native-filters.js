/* Shared site-native pop-in filter drawer + tokenized search bar (Trader News & Venture News). */
(function () {
  'use strict';

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  var ARROW_RIGHT = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>';
  var ARROW_LEFT = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>';
  var CHECK_SVG = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m20 6-11 11-5-5"/></svg>';
  var SEARCH_SM = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>';

  window.createNativeFilterController = function (cfg) {
    var panel = 'root';
    var subQuery = '';
    var origPlaceholder = '';

    function el(id) { return document.getElementById(id); }

    function findDim(dims, id) {
      for (var i = 0; i < dims.length; i++) {
        if (dims[i].id === id) return dims[i];
      }
      return null;
    }

    function isDimActive(d) {
      if (!d) return false;
      var v = String(d.value == null ? '' : d.value).trim();
      var def = String(d.defaultValue == null ? 'all' : d.defaultValue);
      return v !== '' && v !== def;
    }

    function dimSummary(d) {
      if (isDimActive(d)) {
        return d.displayValue || d.value;
      }
      if (d.freeText) {
        return d.emptyLabel || 'Any';
      }
      var count = (d.options || []).length;
      if (count > 0 && d.showCountInRoot) {
        return (d.emptyLabel || 'All') + ' (' + count + ')';
      }
      return d.emptyLabel || 'All';
    }

    function renderTokens(dims) {
      var wrap = el('uf-bar-tokens');
      var search = el('uf-search');
      var clearBtn = el('uf-bar-clear');
      var legacyActive = el('uf-active');
      if (legacyActive) {
        legacyActive.classList.add('noshow');
        legacyActive.innerHTML = '';
      }
      var activeTokens = dims.filter(function (d) {
        return !d.omitToken && isDimActive(d);
      });
      if (wrap) {
        wrap.innerHTML = activeTokens.map(function (d) {
          var disp = d.tokenDisplay || d.displayValue || d.value;
          var keyPrefix = d.tokenPrefix === '' ? '' : '<span class="uf-token-k">' + esc(d.tokenLabel || d.label) + '</span>';
          return (
            '<span class="uf-token" data-uf-token="' + esc(d.id) + '">' +
              '<button type="button" class="uf-token-edit" data-uf-open-dim="' + esc(d.id) + '" title="Change ' + esc(d.label) + ' filter">' +
                keyPrefix +
                '<span class="uf-token-v">' + esc(disp) + '</span>' +
              '</button>' +
              '<button type="button" class="uf-token-x" data-uf-remove="' + esc(d.id) + '" aria-label="Remove ' + esc(d.label) + ' filter">&times;</button>' +
            '</span>'
          );
        }).join('');
        wrap.classList.toggle('is-empty', activeTokens.length === 0);
      }
      if (search) {
        if (!origPlaceholder) origPlaceholder = search.getAttribute('placeholder') || 'Search…';
        search.setAttribute('placeholder', activeTokens.length ? 'Add keywords…' : origPlaceholder);
      }
      if (clearBtn) {
        var hasAny = activeTokens.length > 0 || !!(search && search.value && search.value.trim());
        clearBtn.classList.toggle('noshow', !hasAny);
      }
    }

    function renderOptionCards(dim) {
      var q = subQuery.trim().toLowerCase();
      var opts = dim.options || [];
      var filtered = q
        ? opts.filter(function (o) {
            var hay = (String(o.label || '') + ' ' + String(o.value || '') + ' ' + String(o.meta || '')).toLowerCase();
            return hay.indexOf(q) >= 0;
          })
        : opts;

      var html = '';
      if (dim.freeText && q) {
        html +=
          '<button type="button" class="uf-opt-card is-custom" data-uf-pick-dim="' + esc(dim.id) + '" data-uf-pick-val="' + esc(subQuery.trim()) + '">' +
            '<span class="uf-opt-label">Filter by &ldquo;' + esc(subQuery.trim()) + '&rdquo;</span>' +
            '<span class="uf-opt-count">Enter &crarr;</span>' +
          '</button>';
      }

      if (!filtered.length && !(dim.freeText && q)) {
        html += '<div class="uf-opt-empty">No matching ' + esc(dim.label.toLowerCase()) + ' options.</div>';
        return html;
      }

      var curVal = String(dim.value == null ? '' : dim.value);
      var maxShow = dim.freeText ? 40 : 120;
      html += filtered.slice(0, maxShow).map(function (o) {
        var val = String(o.value);
        var active = curVal === val;
        var countHtml = (typeof o.count === 'number' && o.count > 0)
          ? '<span class="uf-opt-count">' + o.count + '</span>'
          : (o.meta ? '<span class="uf-opt-count">' + esc(o.meta) + '</span>' : '');
        return (
          '<button type="button" class="uf-opt-card' + (active ? ' is-active' : '') + '" ' +
          'data-uf-pick-dim="' + esc(dim.id) + '" data-uf-pick-val="' + esc(val) + '">' +
            '<span class="uf-opt-label">' + (active ? '<span class="uf-opt-chk">' + CHECK_SVG + '</span>' : '') + esc(o.label) + '</span>' +
            countHtml +
          '</button>'
        );
      }).join('');

      if (filtered.length > maxShow) {
        html += '<div class="uf-opt-more">Showing top ' + maxShow + ' of ' + filtered.length + ' — type above to narrow.</div>';
      }
      return html;
    }

    function renderStage(dims, preserveFocus) {
      var stage = el('uf-drawer-stage');
      if (!stage) return;

      if (panel !== 'root') {
        var activeDim = findDim(dims, panel);
        if (!activeDim) panel = 'root';
      }

      if (panel === 'root') {
        stage.innerHTML =
          '<div class="uf-dim-grid uf-pop-in">' +
          dims.map(function (d) {
            var active = isDimActive(d);
            return (
              '<button type="button" class="uf-dim-card' + (active ? ' is-active' : '') + '" data-uf-enter-dim="' + esc(d.id) + '">' +
                '<span class="uf-dim-top">' +
                  '<span class="uf-dim-k">' + esc(d.label) + '</span>' +
                  '<span class="uf-dim-arr">' + ARROW_RIGHT + '</span>' +
                '</span>' +
                '<span class="uf-dim-v">' + esc(dimSummary(d)) + '</span>' +
              '</button>'
            );
          }).join('') +
          '</div>';
        return;
      }

      var dim = findDim(dims, panel);
      var hasVal = isDimActive(dim);
      var showQuickSearch = !!(dim.freeText || (dim.options && dim.options.length > 7));

      // If we are updating only the option list while typing in the quick-search box, keep input DOM intact
      var existingList = preserveFocus ? stage.querySelector('.uf-opt-grid') : null;
      if (existingList && stage.getAttribute('data-uf-panel') === dim.id) {
        existingList.innerHTML = renderOptionCards(dim);
        return;
      }

      stage.setAttribute('data-uf-panel', dim.id);
      stage.innerHTML =
        '<div class="uf-pop-view uf-pop-in">' +
          '<div class="uf-pop-head">' +
            '<button type="button" class="uf-pop-back" data-uf-back>' + ARROW_LEFT + '<span>Back</span></button>' +
            '<div class="uf-pop-title">' +
              '<strong>' + esc(dim.label) + '</strong>' +
              ((dim.options && dim.options.length) ? '<span class="uf-pop-total">' + dim.options.length + '</span>' : '') +
            '</div>' +
            (hasVal
              ? '<button type="button" class="uf-pop-clear" data-uf-remove="' + esc(dim.id) + '">Clear</button>'
              : '<span></span>') +
          '</div>' +
          (showQuickSearch
            ? '<div class="uf-pop-search-wrap">' +
                SEARCH_SM +
                '<input type="search" id="uf-pop-search" class="uf-pop-search" value="' + esc(subQuery) + '" placeholder="' + esc(dim.placeholder || ('Filter ' + dim.label.toLowerCase() + '…')) + '" autocomplete="off">' +
              '</div>'
            : '') +
          '<div class="uf-opt-grid' + (dim.compactOptions ? ' is-compact' : '') + '">' +
            renderOptionCards(dim) +
          '</div>' +
        '</div>';

      if (showQuickSearch) {
        var inp = el('uf-pop-search');
        if (inp) {
          window.setTimeout(function () {
            try { inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); } catch (_) {}
          }, 15);
        }
      }
    }

    function openDimension(dimId) {
      panel = dimId || 'root';
      subQuery = '';
      if (!cfg.isOpen()) {
        cfg.setOpen(true);
        if (cfg.onBeforeOpen) cfg.onBeforeOpen();
      }
      sync();
    }

    function sync(matchCount, noun) {
      var dims = cfg.getDimensions();
      var badge = el('uf-badge');
      var toggle = el('uf-toggle');
      var drawer = el('uf-drawer');
      var countEl = el('uf-drawer-count');
      var open = !!cfg.isOpen();
      var activeCount = dims.filter(function (d) { return !d.omitToken && isDimActive(d); }).length;

      if (badge) {
        badge.textContent = String(activeCount);
        badge.classList.toggle('noshow', activeCount === 0);
      }
      if (toggle) {
        toggle.classList.toggle('has-filters', activeCount > 0 || open);
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      }
      if (drawer) {
        drawer.classList.toggle('noshow', !open);
      }
      if (countEl && typeof matchCount === 'number') {
        var word = noun || 'stories';
        var singular = word === 'stories' ? 'story' : (word === 'items' ? 'item' : word);
        countEl.textContent = matchCount + ' matching ' + (matchCount === 1 ? singular : word);
      }

      renderTokens(dims);
      if (open) {
        renderStage(dims, false);
      }
    }

    function bind() {
      var shell = el('universal-filter-shell');
      var searchWrap = el('uf-search-wrap');
      var search = el('uf-search');
      var toggle = el('uf-toggle');
      var drawer = el('uf-drawer');
      var resetBtn = el('uf-reset');
      var doneBtn = el('uf-done');
      var barClear = el('uf-bar-clear');

      if (toggle) {
        toggle.addEventListener('click', function () {
          var next = !cfg.isOpen();
          cfg.setOpen(next);
          if (next) {
            panel = 'root';
            subQuery = '';
            if (cfg.onBeforeOpen) cfg.onBeforeOpen();
          }
          sync();
        });
      }
      if (doneBtn) {
        doneBtn.addEventListener('click', function () {
          cfg.setOpen(false);
          panel = 'root';
          subQuery = '';
          sync();
        });
      }
      if (resetBtn) {
        resetBtn.addEventListener('click', function () {
          panel = 'root';
          subQuery = '';
          cfg.onReset();
        });
      }
      if (barClear) {
        barClear.addEventListener('click', function (ev) {
          ev.preventDefault();
          ev.stopPropagation();
          panel = 'root';
          subQuery = '';
          cfg.onReset();
          if (search) search.focus();
        });
      }
      if (searchWrap) {
        searchWrap.addEventListener('click', function (ev) {
          var rm = ev.target && ev.target.closest ? ev.target.closest('[data-uf-remove]') : null;
          if (rm) {
            ev.preventDefault();
            ev.stopPropagation();
            var dimId = rm.getAttribute('data-uf-remove');
            var dim = findDim(cfg.getDimensions(), dimId);
            if (dim) cfg.onSelect(dimId, dim.defaultValue != null ? dim.defaultValue : 'all');
            return;
          }
          var openDimBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-open-dim]') : null;
          if (openDimBtn) {
            ev.preventDefault();
            ev.stopPropagation();
            openDimension(openDimBtn.getAttribute('data-uf-open-dim'));
            return;
          }
          if (search && ev.target !== search) {
            search.focus();
          }
        });
      }
      if (search) {
        search.addEventListener('input', function () {
          cfg.setSearchValue(search.value || '');
        });
        search.addEventListener('keydown', function (ev) {
          if (ev.key === 'Backspace' && !search.value) {
            var dims = cfg.getDimensions().filter(function (d) { return !d.omitToken && isDimActive(d); });
            if (dims.length) {
              ev.preventDefault();
              var last = dims[dims.length - 1];
              cfg.onSelect(last.id, last.defaultValue != null ? last.defaultValue : 'all');
            }
          }
        });
      }

      if (drawer) {
        drawer.addEventListener('click', function (ev) {
          ev.stopPropagation();
          var backBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-back]') : null;
          if (backBtn) {
            ev.preventDefault();
            panel = 'root';
            subQuery = '';
            renderStage(cfg.getDimensions(), false);
            return;
          }
          var enterBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-enter-dim]') : null;
          if (enterBtn) {
            ev.preventDefault();
            panel = enterBtn.getAttribute('data-uf-enter-dim') || 'root';
            subQuery = '';
            renderStage(cfg.getDimensions(), false);
            return;
          }
          var rmBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-remove]') : null;
          if (rmBtn) {
            ev.preventDefault();
            var rmDimId = rmBtn.getAttribute('data-uf-remove');
            var rmDim = findDim(cfg.getDimensions(), rmDimId);
            if (rmDim) {
              cfg.onSelect(rmDimId, rmDim.defaultValue != null ? rmDim.defaultValue : 'all');
            }
            return;
          }
          var pickBtn = ev.target && ev.target.closest ? ev.target.closest('[data-uf-pick-dim]') : null;
          if (pickBtn) {
            ev.preventDefault();
            var pickDimId = pickBtn.getAttribute('data-uf-pick-dim');
            var pickVal = pickBtn.getAttribute('data-uf-pick-val');
            var pickDim = findDim(cfg.getDimensions(), pickDimId);
            var defVal = (pickDim && pickDim.defaultValue != null) ? pickDim.defaultValue : 'all';
            var nextVal = (pickDim && String(pickDim.value) === String(pickVal) && !pickDim.noToggleOff) ? defVal : pickVal;
            panel = 'root';
            subQuery = '';
            cfg.onSelect(pickDimId, nextVal);
          }
        });

        drawer.addEventListener('input', function (ev) {
          if (ev.target && ev.target.id === 'uf-pop-search') {
            subQuery = ev.target.value || '';
            renderStage(cfg.getDimensions(), true);
          }
        });

        drawer.addEventListener('keydown', function (ev) {
          if (ev.target && ev.target.id === 'uf-pop-search' && ev.key === 'Enter') {
            var dim = findDim(cfg.getDimensions(), panel);
            if (dim && dim.freeText && subQuery.trim()) {
              ev.preventDefault();
              var val = subQuery.trim();
              panel = 'root';
              subQuery = '';
              cfg.onSelect(dim.id, val);
            } else {
              var firstOpt = drawer.querySelector('.uf-opt-card');
              if (firstOpt) {
                ev.preventDefault();
                firstOpt.click();
              }
            }
          }
        });
      }

      document.addEventListener('click', function (ev) {
        if (!cfg.isOpen() || !shell) return;
        var path = ev.composedPath ? ev.composedPath() : null;
        if (shell.contains(ev.target) || (path && path.indexOf(shell) >= 0)) return;
        cfg.setOpen(false);
        panel = 'root';
        subQuery = '';
        sync();
      });

      document.addEventListener('keydown', function (ev) {
        var tag = ev.target && ev.target.tagName;
        if (ev.key === '/' && tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT' && search) {
          ev.preventDefault();
          search.focus();
        } else if (ev.key === 'Escape' && cfg.isOpen()) {
          ev.preventDefault();
          if (panel !== 'root') {
            panel = 'root';
            subQuery = '';
            renderStage(cfg.getDimensions(), false);
          } else {
            cfg.setOpen(false);
            sync();
          }
        }
      });
    }

    bind();

    return {
      sync: sync,
      openDimension: openDimension,
      refreshStage: function () {
        if (cfg.isOpen()) renderStage(cfg.getDimensions(), true);
      }
    };
  };
})();
