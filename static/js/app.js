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

/**
 * Platform Guide chatbot — fetches from the local, role-aware
 * chatbot_reply/chatbot_bootstrap endpoints (events/chatbot_views.py).
 * No external API is called from here or from the backend.
 */
document.addEventListener('DOMContentLoaded', function () {
  var fab = document.getElementById('chatbotToggle');
  var panel = document.getElementById('chatbotPanel');
  if (!fab || !panel) { return; } // not authenticated / not present on this page

  var closeBtn = document.getElementById('chatbotClose');
  var messagesEl = document.getElementById('chatbotMessages');
  var suggestionsEl = document.getElementById('chatbotSuggestions');
  var form = document.getElementById('chatbotForm');
  var input = document.getElementById('chatbotInput');
  var csrfInput = document.querySelector('input[name=csrfmiddlewaretoken]');
  var csrfToken = csrfInput ? csrfInput.value : '';
  var bootstrapped = false;
  var history = []; // {from: 'user'|'bot', text: '...'} — sent back for multi-turn context

  function addMessage(text, from) {
    var el = document.createElement('div');
    el.className = 'chatbot-msg chatbot-msg--' + from;
    el.textContent = text;
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    history.push({ from: from, text: text });
    if (history.length > 12) { history = history.slice(-12); }
    return el;
  }

  function addBotAnswer(text, link) {
    var el = addMessage(text || "Sorry, I don't have an answer for that.", 'bot');
    if (link) {
      var a = document.createElement('a');
      a.href = link;
      a.textContent = 'Take me there \u2192';
      el.appendChild(document.createElement('br'));
      el.appendChild(a);
    }
  }

  function renderSuggestions(list) {
    suggestionsEl.innerHTML = '';
    (list || []).forEach(function (item) {
      var chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'chatbot-chip';
      chip.textContent = item.question;
      chip.addEventListener('click', function () { sendMessage(item.question); });
      suggestionsEl.appendChild(chip);
    });
  }

  function sendMessage(text) {
    text = (text || '').trim();
    if (!text) { return; }
    addMessage(text, 'user');
    input.value = '';
    fetch('/events/chatbot/reply/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
      body: JSON.stringify({ message: text, history: history.slice(0, -1) }),
    })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        addBotAnswer(data.reply, data.link);
        renderSuggestions(data.suggestions);
      })
      .catch(function () {
        addBotAnswer("Sorry, something went wrong reaching the guide. Please try again.", null);
      });
  }

  function openPanel() {
    panel.classList.add('is-open');
    panel.setAttribute('aria-hidden', 'false');
    fab.setAttribute('aria-expanded', 'true');
    fab.classList.add('is-hidden');
    if (!bootstrapped) {
      bootstrapped = true;
      fetch('/events/chatbot/bootstrap/')
        .then(function (res) { return res.json(); })
        .then(function (data) {
          addMessage(data.welcome, 'bot');
          renderSuggestions(data.suggestions);
        })
        .catch(function () {
          addMessage("Hi! I'm your Event Platform Guide.", 'bot');
        });
    }
    input.focus();
  }

  function closePanel() {
    panel.classList.remove('is-open');
    panel.setAttribute('aria-hidden', 'true');
    fab.setAttribute('aria-expanded', 'false');
    fab.classList.remove('is-hidden');
  }

  fab.addEventListener('click', openPanel);
  closeBtn.addEventListener('click', closePanel);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && panel.classList.contains('is-open')) { closePanel(); }
  });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    sendMessage(input.value);
  });
});
