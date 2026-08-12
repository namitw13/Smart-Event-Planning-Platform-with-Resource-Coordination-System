/**
 * Eventory — lightweight UI behavior.
 * No framework dependency: mobile sidebar toggle, user menu dropdown,
 * and the grid/list column toggle used on list pages.
 */
document.addEventListener('DOMContentLoaded', function () {

  document.querySelectorAll('[data-menu-toggle][role="button"]').forEach(function (el) {
    el.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        el.click();
      }
    });
  });

  /* Mobile sidebar open/close */
  var sidebar = document.querySelector('.sidebar');
  var overlay = document.querySelector('.sidebar-overlay');

  document.querySelectorAll('[data-sidebar-toggle]').forEach(function (el) {
    el.addEventListener('click', function () {
      if (sidebar) sidebar.classList.toggle('is-open');
      if (overlay) overlay.classList.toggle('is-open');
    });
  });

  /* Preserve sidebar scroll position across page loads — every nav click
     is a full page reload in this server-rendered app, so without this
     the sidebar snaps back to the top on every navigation. */
  var sidebarScroll = document.querySelector('.sidebar__scroll');
  if (sidebarScroll) {
    var savedScroll = sessionStorage.getItem('eventory:sidebarScrollTop');
    if (savedScroll !== null) sidebarScroll.scrollTop = parseInt(savedScroll, 10) || 0;
    sidebarScroll.addEventListener('scroll', function () {
      sessionStorage.setItem('eventory:sidebarScrollTop', sidebarScroll.scrollTop);
    });
    // Also capture just before navigating away, in case the scroll event
    // above hasn't fired yet for the very last pixel of movement.
    window.addEventListener('beforeunload', function () {
      sessionStorage.setItem('eventory:sidebarScrollTop', sidebarScroll.scrollTop);
    });
  }

  /* User menu dropdown */
  document.querySelectorAll('[data-menu-toggle]').forEach(function (trigger) {
    var menu = document.getElementById(trigger.getAttribute('data-menu-toggle'));
    if (!menu) return;
    trigger.addEventListener('click', function (e) {
      e.stopPropagation();
      menu.classList.toggle('is-open');
    });
  });
  document.addEventListener('click', function () {
    document.querySelectorAll('.user-menu.is-open').forEach(function (m) {
      m.classList.remove('is-open');
    });
  });

  /* Grid / list column toggle on list pages.
     Each toggle group declares data-target with a CSS selector for the
     cells it should show/hide (e.g. thumbnail columns). */
  document.querySelectorAll('.view-toggle').forEach(function (group) {
    var targetSelector = group.getAttribute('data-target');
    var cells = targetSelector ? document.querySelectorAll(targetSelector) : [];

    group.querySelectorAll('button').forEach(function (btn) {
      btn.addEventListener('click', function () {
        group.querySelectorAll('button').forEach(function (b) {
          b.classList.remove('is-active');
          b.setAttribute('aria-pressed', 'false');
        });
        btn.classList.add('is-active');
        btn.setAttribute('aria-pressed', 'true');

        var mode = btn.getAttribute('data-view');
        cells.forEach(function (cell) {
          cell.style.display = mode === 'list' ? 'none' : '';
        });
      });
    });
  });

});

/**
 * Customization panel: theme / accent / density / sidebar collapse.
 * Applies changes to the DOM instantly (so it "immediately reflects
 * throughout the UI" per spec) and persists them with a small fetch POST
 * — no page reload needed, but everything still works via plain HTML
 * forms elsewhere if JS is unavailable (widgets, community actions, etc.
 * are regular <form> posts, not dependent on this file).
 */
document.addEventListener('DOMContentLoaded', function () {
  var root = document.documentElement;
  var panel = document.getElementById('customizePanel');
  var overlay = document.getElementById('panelOverlay');
  var csrfInput = document.querySelector('input[name=csrfmiddlewaretoken]');
  var csrfToken = csrfInput ? csrfInput.value : '';

  function openPanel() {
    if (panel) panel.classList.add('is-open');
    if (overlay) overlay.classList.add('is-open');
  }
  function closePanel() {
    if (panel) panel.classList.remove('is-open');
    if (overlay) overlay.classList.remove('is-open');
  }
  document.querySelectorAll('[data-panel-open]').forEach(function (el) {
    el.addEventListener('click', function (e) { e.preventDefault(); openPanel(); });
  });
  document.querySelectorAll('[data-panel-close]').forEach(function (el) {
    el.addEventListener('click', closePanel);
  });

  function resolveEffectiveTheme(pref) {
    if (pref === 'system') {
      return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    return pref;
  }

  function applyTheme(pref) {
    var effective = resolveEffectiveTheme(pref);
    if (effective === 'dark') root.setAttribute('data-theme', 'dark');
    else root.removeAttribute('data-theme');
    root.dataset.themePref = pref;
  }
  function applyAccent(accent) { root.setAttribute('data-accent', accent); }
  function applyDensity(density) {
    if (density === 'compact') root.setAttribute('data-density', 'compact');
    else root.removeAttribute('data-density');
  }
  function applySidebarCollapsed(collapsed) {
    var sidebar = document.querySelector('.sidebar');
    if (!sidebar) return;
    sidebar.classList.toggle('is-collapsed', !!collapsed);
  }

  function savePreference(payload) {
    if (!window.fetch) return;
    fetch('/preferences/update/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
      body: JSON.stringify(payload),
      credentials: 'same-origin',
    }).catch(function () { /* best-effort; UI already updated locally */ });
  }

  // Theme segmented control
  document.querySelectorAll('[data-set-theme]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var value = btn.getAttribute('data-set-theme');
      applyTheme(value);
      document.querySelectorAll('[data-set-theme]').forEach(function (b) {
        b.classList.toggle('is-active', b === btn);
      });
      savePreference({ theme: value });
    });
  });

  // Density segmented control
  document.querySelectorAll('[data-set-density]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var value = btn.getAttribute('data-set-density');
      applyDensity(value);
      document.querySelectorAll('[data-set-density]').forEach(function (b) {
        b.classList.toggle('is-active', b === btn);
      });
      savePreference({ density: value });
    });
  });

  // Accent swatches
  document.querySelectorAll('[data-set-accent]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var value = btn.getAttribute('data-set-accent');
      applyAccent(value);
      document.querySelectorAll('[data-set-accent]').forEach(function (b) {
        b.classList.toggle('is-selected', b === btn);
      });
      savePreference({ accent: value });
    });
  });

  // Sidebar collapse toggle switch (in the customization panel)
  var collapseToggle = document.getElementById('sidebarCollapseToggle');
  if (collapseToggle) {
    collapseToggle.addEventListener('change', function () {
      applySidebarCollapsed(collapseToggle.checked);
      savePreference({ sidebar_collapsed: collapseToggle.checked });
    });
  }

  // Quick collapse/expand button, lives in the topbar — the primary way to
  // toggle the sidebar. Drives the exact same state as the settings-panel
  // checkbox above, so the two never fall out of sync.
  var quickCollapseBtn = document.getElementById('sidebarQuickCollapse');
  if (quickCollapseBtn) {
    quickCollapseBtn.addEventListener('click', function () {
      var sidebarEl = document.querySelector('.sidebar');
      var nowCollapsed = !sidebarEl.classList.contains('is-collapsed');
      applySidebarCollapsed(nowCollapsed);
      savePreference({ sidebar_collapsed: nowCollapsed });
      if (collapseToggle) collapseToggle.checked = nowCollapsed;
    });
  }

  // Generic style-toggle checkboxes (AdminLTE-customizer equivalents).
  // Each checkbox declares data-pref-field (the UserPreference boolean
  // field name) and data-css-class (the class applied to <html> when on).
  document.querySelectorAll('[data-pref-field]').forEach(function (toggle) {
    toggle.addEventListener('change', function () {
      var field = toggle.getAttribute('data-pref-field');
      var cssClass = toggle.getAttribute('data-css-class');
      root.classList.toggle(cssClass, toggle.checked);
      var payload = {};
      payload[field] = toggle.checked;
      savePreference(payload);
    });
  });

  // If the user's saved preference is "system", react live to OS changes
  if (root.dataset.themePref === 'system' && window.matchMedia) {
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () {
      applyTheme('system');
    });
  }

  // Close dropdown-panels (notifications/community/quick-apps) on outside click too
  document.addEventListener('click', function () {
    document.querySelectorAll('.dropdown-panel.is-open').forEach(function (m) {
      m.classList.remove('is-open');
    });
  });
});
