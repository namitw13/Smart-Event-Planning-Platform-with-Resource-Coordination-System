/**
 * Eventory — password visibility toggle.
 * Automatically adds a show/hide eye button to every password input on the
 * page (login, signup, change password, ...) without needing per-template
 * markup — works whether the field was hand-written or rendered by
 * crispy-forms. Loaded via base/header.html so it's available on every
 * page, including the standalone login/signup screens.
 */
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('input[type="password"]').forEach(function (input) {
    if (input.dataset.toggleWired) { return; }
    input.dataset.toggleWired = '1';

    var wrap = input.parentElement;
    if (!wrap || (!wrap.classList.contains('field-icon-wrap') && !wrap.classList.contains('password-field-wrap'))) {
      wrap = document.createElement('div');
      wrap.className = 'password-field-wrap';
      input.parentNode.insertBefore(wrap, input);
      wrap.appendChild(input);
    }
    wrap.classList.add('has-toggle');

    if (!input.id) {
      input.id = 'pw-' + Math.random().toString(36).slice(2, 10);
    }

    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'password-toggle';
    btn.setAttribute('aria-label', 'Show password');
    btn.setAttribute('aria-pressed', 'false');
    btn.setAttribute('aria-controls', input.id);
    btn.innerHTML = '<i class="fas fa-eye" aria-hidden="true"></i>';

    btn.addEventListener('click', function () {
      var showing = input.type === 'text';
      input.type = showing ? 'password' : 'text';
      btn.setAttribute('aria-pressed', String(!showing));
      btn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
      var icon = btn.querySelector('i');
      if (icon) {
        icon.classList.toggle('fa-eye', showing);
        icon.classList.toggle('fa-eye-slash', !showing);
      }
    });

    wrap.appendChild(btn);
  });
});
