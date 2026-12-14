// Mobil menü
(function () {
  var btn = document.querySelector('.menu-btn');
  var links = document.getElementById('links');
  if (!btn || !links) return;
  btn.addEventListener('click', function () {
    var open = links.classList.toggle('open');
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
})();

// Çerez bandı
(function () {
  var KEY = 'griin-cookie-consent';
  var banner = document.querySelector('[data-cookie-banner]');
  if (!banner) return;
  var accept = banner.querySelector('[data-cookie-accept]');
  try {
    if (!localStorage.getItem(KEY)) banner.hidden = false;
  } catch (e) { banner.hidden = false; }
  if (accept) {
    accept.addEventListener('click', function () {
      try { localStorage.setItem(KEY, '1'); } catch (e) {}
      banner.hidden = true;
    });
  }
})();

// Açık / koyu tema
(function () {
  var root = document.documentElement;
  var btn = document.querySelector('[data-theme-toggle]');
  var meta = document.querySelector('meta[name="theme-color"]');
  function apply(theme) {
    root.setAttribute('data-theme', theme);
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#0F1D14' : '#3F6E14');
  }
  if (btn) {
    btn.addEventListener('click', function () {
      var cur = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      try { localStorage.setItem('griin-theme', cur); } catch (e) {}
      apply(cur);
    });
  }
  apply(root.getAttribute('data-theme') === 'dark' ? 'dark' : (root.getAttribute('data-theme') || 'light'));
})();

// Sepet (yerel, WhatsApp üzerinden sipariş — henüz ödeme entegrasyonu yok)
(function () {
  var MAX = 5;
  var KEY = 'griin-cart-v1';
  var catalogEl = document.getElementById('griin-catalog');
  var CATALOG = {};
  try { CATALOG = catalogEl ? JSON.parse(catalogEl.textContent) : {}; } catch (e) {}

  function readCart() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; }
  }
  function writeCart(c) {
    try { localStorage.setItem(KEY, JSON.stringify(c)); } catch (e) {}
  }
  function totalCount(c) {
    return Object.keys(c).reduce(function (sum, k) { return sum + (c[k] || 0); }, 0);
  }

  var cart = readCart();
  var countEls = document.querySelectorAll('[data-cart-count]');
  var drawer = document.querySelector('[data-cart-drawer]');
  var itemsEl = document.querySelector('[data-cart-items]');
  var emptyEl = document.querySelector('[data-cart-empty]');
  var waBtn = document.querySelector('[data-cart-whatsapp]');
  var waBase = waBtn ? (waBtn.getAttribute('data-wa-base') || '') : '';
  var lang = document.documentElement.lang || 'tr';

  function renderCount() {
    var n = totalCount(cart);
    countEls.forEach(function (el) {
      el.textContent = String(n);
      el.hidden = n === 0;
    });
  }

  function renderDrawer() {
    if (!itemsEl) return;
    var slugs = Object.keys(cart).filter(function (s) { return cart[s] > 0 && CATALOG[s]; });
    itemsEl.innerHTML = '';
    if (emptyEl) emptyEl.hidden = slugs.length > 0;
    slugs.forEach(function (slug) {
      var item = CATALOG[slug];
      var qty = cart[slug];
      var row = document.createElement('div');
      row.className = 'cart-row';
      row.innerHTML =
        '<a href="' + item.url + '">' + (item.image ? '<img src="' + item.image + '" alt="">' : '') + '</a>' +
        '<div class="cart-row-body"><a href="' + item.url + '">' + item.name + '</a>' +
        '<div class="stepper" data-slug="' + slug + '">' +
        '<button type="button" data-step="-1" aria-label="-">−</button>' +
        '<span>' + qty + '</span>' +
        '<button type="button" data-step="1" aria-label="+"' + (qty >= MAX ? ' disabled' : '') + '>+</button>' +
        '</div></div>';
      itemsEl.appendChild(row);
    });
    if (waBtn) {
      if (slugs.length === 0 || !waBase) {
        waBtn.setAttribute('aria-disabled', 'true');
      } else {
        waBtn.removeAttribute('aria-disabled');
        var lines = slugs.map(function (s) { return CATALOG[s].name + ' x' + cart[s]; });
        var header = lang === 'tr' ? 'Merhaba, şu ürünleri sipariş etmek istiyorum:' : 'Hi, I would like to order:';
        var msg = header + '\n' + lines.join('\n');
        var sep = waBase.indexOf('?') > -1 ? '&' : '?';
        waBtn.setAttribute('href', waBase + sep + 'text=' + encodeURIComponent(msg));
      }
    }
  }

  function syncCardControls() {
    document.querySelectorAll('[data-cart-ctrl]').forEach(function (ctrl) {
      var card = ctrl.closest('[data-product]');
      if (!card) return;
      var slug = card.getAttribute('data-product');
      var qty = cart[slug] || 0;
      var addLabel = ctrl.getAttribute('data-add-label') || 'Add to cart';
      if (qty === 0) {
        ctrl.innerHTML = '<button type="button" class="btn ghost add-btn" data-add="' + slug + '">' + addLabel + '</button>';
      } else {
        ctrl.innerHTML =
          '<div class="stepper" data-slug="' + slug + '">' +
          '<button type="button" data-step="-1" aria-label="-">−</button>' +
          '<span>' + qty + '</span>' +
          '<button type="button" data-step="1" aria-label="+"' + (qty >= MAX ? ' disabled' : '') + '>+</button>' +
          '</div>';
      }
    });
  }

  function setQty(slug, qty) {
    qty = Math.max(0, Math.min(MAX, qty));
    if (qty <= 0) { delete cart[slug]; } else { cart[slug] = qty; }
    writeCart(cart);
    renderCount();
    renderDrawer();
    syncCardControls();
  }

  document.addEventListener('click', function (e) {
    var add = e.target.closest('[data-add]');
    if (add) { e.preventDefault(); setQty(add.getAttribute('data-add'), 1); return; }
    var step = e.target.closest('[data-step]');
    if (step) {
      e.preventDefault();
      var wrap = step.closest('[data-slug]');
      if (!wrap) return;
      var slug = wrap.getAttribute('data-slug');
      setQty(slug, (cart[slug] || 0) + parseInt(step.getAttribute('data-step'), 10));
      return;
    }
    if (e.target.closest('[data-cart-open]')) {
      e.preventDefault();
      if (drawer) { drawer.hidden = false; document.body.style.overflow = 'hidden'; }
      return;
    }
    if (e.target.closest('[data-cart-close]')) {
      e.preventDefault();
      if (drawer) { drawer.hidden = true; document.body.style.overflow = ''; }
      return;
    }
  });

  renderCount();
  renderDrawer();
  syncCardControls();
})();
