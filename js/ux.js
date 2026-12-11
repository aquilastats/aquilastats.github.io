/* Small conveniences that belong to every page: share, install, retry.
   Plain DOM, no dependencies, and nothing happens if the browser cannot do it. */
(function () {
  const ar = () => document.documentElement.lang === "ar";
  const T = (a, e) => (ar() ? a : e);

  function toast(msg) {
    const el = document.createElement("div");
    el.textContent = msg;
    el.setAttribute("role", "status");
    el.style.cssText = "position:fixed;inset-inline:0;bottom:74px;margin:auto;max-width:max-content;z-index:99;" +
      "background:#0B1F3A;color:#F4F1EA;padding:10px 16px;border-radius:999px;font:14px/1.4 system-ui,sans-serif;" +
      "box-shadow:0 6px 24px rgba(0,0,0,.25);transition:opacity .2s";
    document.body.appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; }, 1800);
    setTimeout(() => el.remove(), 2200);
  }

  /* ---- share: the native sheet where it exists, a copied link everywhere else ---- */
  function shareButton() {
    if (!document.querySelector("main h1") || document.querySelector(".share-btn")) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn ghost share-btn";
    btn.textContent = T("مشاركة", "Share");
    btn.style.cssText = "margin:6px 0 14px;font-size:14px;min-height:40px";
    btn.addEventListener("click", async () => {
      const data = { title: document.title, url: location.href };
      try {
        if (navigator.share) { await navigator.share(data); return; }
        await navigator.clipboard.writeText(location.href);
        toast(T("تم نسخ الرابط", "Link copied"));
      } catch (e) {
        toast(T("تعذّر النسخ، انسخ الرابط من شريط العنوان", "Could not copy - use the address bar"));
      }
    });
    const m = document.getElementById("m") || document.querySelector("main");
    const wrap = document.createElement("p");
    wrap.style.cssText = "text-align:center;margin:18px 0 6px";
    wrap.appendChild(btn);
    m.appendChild(wrap);
  }

  /* ---- install: offered once, and it stays quiet if dismissed ---- */
  let deferred = null;
  window.addEventListener("beforeinstallprompt", e => {
    e.preventDefault();
    deferred = e;
    if (localStorage.getItem("aq.installHidden")) return;
    const bar = document.createElement("div");
    bar.className = "offb";
    bar.setAttribute("role", "region");
    bar.style.cssText = "display:flex;gap:10px;align-items:center;justify-content:center;flex-wrap:wrap";
    bar.innerHTML = "<span></span>";
    bar.firstChild.textContent = T("أضف أكويلا ستاتس إلى شاشتك الرئيسية", "Add Aquila Stats to your home screen");
    const add = document.createElement("button");
    add.type = "button";
    add.className = "btn";
    add.textContent = T("إضافة", "Add");
    add.style.minHeight = "40px";
    const no = document.createElement("button");
    no.type = "button";
    no.className = "btn ghost";
    no.textContent = T("لاحقًا", "Later");
    no.style.minHeight = "40px";
    add.onclick = async () => { bar.remove(); if (deferred) { deferred.prompt(); deferred = null; } };
    no.onclick = () => { localStorage.setItem("aq.installHidden", "1"); bar.remove(); };
    bar.appendChild(add);
    bar.appendChild(no);
    document.body.insertBefore(bar, document.body.firstChild);
  });

  /* ---- retry: a visible way back when a page ends up empty ---- */
  function retry() {
    const m = document.getElementById("m");
    if (!m) return;
    const empty = m.querySelector(".fm-empty,.empty");
    if (!empty || m.querySelector(".retry-btn")) return;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "btn retry-btn";
    b.textContent = T("إعادة المحاولة", "Try again");
    b.style.cssText = "margin:10px auto 0;display:block;min-height:44px";
    b.onclick = () => location.reload();
    empty.appendChild(b);
  }

  document.addEventListener("DOMContentLoaded", () => {
    shareButton();
    // pages that fill <main> after the data loads would wipe the button: put it back
    const m = document.getElementById("m") || document.querySelector("main");
    if (m && window.MutationObserver) {
      let t = null;
      new MutationObserver(() => {
        clearTimeout(t);
        t = setTimeout(shareButton, 400);
      }).observe(m, { childList: true });
    }
    setTimeout(retry, 2500);
  });
})();
