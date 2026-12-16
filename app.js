(() => {
  const journey = document.querySelector(".journey");
  const video = document.querySelector(".stage__video");
  const bar = document.querySelector(".progress span");
  const header = document.querySelector(".header");
  const links = Array.from(document.querySelectorAll("[data-chapter-link]"));
  const targets = links.map((l) => document.querySelector(l.getAttribute("href")));
  const contact = document.getElementById("contact");
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const saveData = !!(navigator.connection && navigator.connection.saveData);

  let duration = 0;
  let target = 0;
  let shown = 0;      // eased playhead, chases target every frame
  let raf = 0;
  let ready = false;
  let seeking = false;
  let ticking = false;
  let active = -1;

  const progress = () => {
    const r = journey.getBoundingClientRect();
    const total = r.height - window.innerHeight;
    return total > 0 ? Math.min(1, Math.max(0, -r.top / total)) : 0;
  };

  const seek = () => {
    if (!ready || seeking) return;
    if (Math.abs(video.currentTime - shown) < 1 / 48) return;
    seeking = true;
    video.currentTime = shown;
  };

  // Ease the playhead toward the scroll position so wheel steps and flicks
  // turn into continuous motion instead of jumps.
  const tick = () => {
    raf = 0;
    if (!ready) return;
    const diff = target - shown;
    shown = Math.abs(diff) < 0.004 ? target : shown + diff * 0.18;
    seek();
    if (shown !== target) raf = requestAnimationFrame(tick);
  };
  const chase = () => { if (!raf) raf = requestAnimationFrame(tick); };

  const update = () => {
    ticking = false;
    const p = progress();
    bar.style.transform = `scaleX(${p})`;
    let current = 0;
    const mid = window.innerHeight * 0.5;
    targets.forEach((t, i) => { if (t && t.getBoundingClientRect().top < mid) current = i; });
    const past = window.scrollY > journey.offsetTop + journey.offsetHeight - window.innerHeight;
    header.classList.toggle("is-solid", past);
    // between the journey and Experience, and from Contact on, no tab is active
    const jEnd = journey.offsetTop + journey.offsetHeight - mid;
    const xpTop = targets[3] ? targets[3].getBoundingClientRect().top : Infinity;
    if (window.scrollY > jEnd && xpTop >= mid) current = -1;
    if (contact.getBoundingClientRect().top < mid) current = -1;
    if (current !== active) {
      active = current;
      links.forEach((l, i) => (i === active ? l.setAttribute("aria-current", "step") : l.removeAttribute("aria-current")));
    }
    if (ready) { target = p * Math.max(0, duration - 0.05); chase(); }
  };

  const setHeaderH = () => document.documentElement.style.setProperty("--header-h", `${Math.ceil(header.getBoundingClientRect().height)}px`);
  setHeaderH();
  window.addEventListener("resize", setHeaderH, { passive: true });

  const onScroll = () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } };

  const finePointer = window.matchMedia("(pointer: fine)").matches;
  if (!reduce && finePointer && window.Lenis) {
    const lenis = new window.Lenis({ lerp: 0.09, wheelMultiplier: 0.9, autoRaf: true });
    lenis.on("scroll", onScroll);
    document.addEventListener("click", (e) => {
      const a = e.target.closest('a[href^="#"]');
      if (!a) return;
      const el = document.querySelector(a.getAttribute("href"));
      if (!el) return;
      e.preventDefault();
      // Lenis honours each target's scroll-margin-top, which already clears the header
      lenis.scrollTo(el, { duration: 1.4 });
      history.replaceState(null, "", a.getAttribute("href"));
    });
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll, { passive: true });

  video.addEventListener("seeked", () => {
    seeking = false;
    video.classList.add("is-painted");
    seek();
  });

  const load = async () => {
    const mobile = window.matchMedia("(max-width: 860px), (pointer: coarse)").matches;
    const src = mobile ? video.dataset.srcMobile : video.dataset.src;
    let url = src;
    try {
      const res = await fetch(src);
      if (res.ok) url = URL.createObjectURL(await res.blob());
    } catch (e) { /* fall back to direct src */ }
    video.addEventListener("loadedmetadata", () => {
      duration = video.duration || 0;
      ready = true;
      shown = progress() * Math.max(0, duration - 0.05);
      update();
    }, { once: true });
    video.preload = "auto";
    video.src = url;
    video.load();
  };

  // iOS needs a user gesture before it paints seeked frames reliably.
  const prime = () => {
    const p = video.play();
    if (p && p.then) p.then(() => video.pause()).catch(() => {});
  };
  window.addEventListener("touchstart", prime, { once: true, passive: true });

  if (!reduce && !saveData) {
    const start = () => ("requestIdleCallback" in window ? requestIdleCallback(load, { timeout: 300 }) : setTimeout(load, 300));
    if (document.readyState === "complete") start();
    else window.addEventListener("load", start, { once: true });
  }

  document.querySelectorAll("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const el = document.getElementById(btn.dataset.copy);
      const text = el.textContent.trim();
      try {
        await navigator.clipboard.writeText(text);
        btn.textContent = "Copied";
      } catch (e) {
        const range = document.createRange();
        range.selectNodeContents(el);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        btn.textContent = "Selected";
      }
      setTimeout(() => { btn.textContent = "Copy"; }, 1600);
    });
  });

  // Pipeline: a rail fills and each step lights up as the section scrolls past.
  (() => {
    const list = document.querySelector(".pipe .steps");
    if (!list || reduce) return;
    const steps = Array.from(list.children);
    document.documentElement.classList.add("pipe-anim");
    let queued = false;
    const paint = () => {
      queued = false;
      const r = list.getBoundingClientRect();
      const vh = window.innerHeight;
      const p = Math.min(1, Math.max(0, (vh * 0.85 - r.top) / (r.height + vh * 0.3)));
      list.style.setProperty("--p", p.toFixed(3));
      const lit = Math.floor(p * steps.length + 0.35);
      steps.forEach((el, i) => el.classList.toggle("is-on", i < lit));
    };
    const ask = () => { if (!queued) { queued = true; requestAnimationFrame(paint); } };
    window.addEventListener("scroll", ask, { passive: true });
    window.addEventListener("resize", ask, { passive: true });
    paint();
  })();

  // "Ask my AI": ElevenLabs agent. Nothing heavy loads until a visitor asks.
  // The buttons only appear if the agent answers its config check, so an
  // archived or disabled agent simply disappears from the site.
  (() => {
    const AGENT = "agent_6501m7s7sa0ee0xrgaae8wze4cha";
    const API = "https://api.us.elevenlabs.io"; // same host the widget uses
    const SRC = "https://unpkg.com/@elevenlabs/convai-widget-embed@0.24.1/dist/index.js";
    const triggers = document.querySelectorAll("[data-askai]");
    const note = document.querySelector("[data-askai-note]");
    const pill = document.querySelector(".askpill");
    if (!triggers.length || !("fetch" in window) || !("customElements" in window)) return;
    let state = "idle"; // idle | loading | ready | off

    const hideAll = () => {
      state = "off";
      triggers.forEach((b) => { b.hidden = true; });
      if (note) note.hidden = true;
      const w = document.querySelector("elevenlabs-convai");
      if (w) w.remove();
    };

    const expand = () => document.dispatchEvent(new CustomEvent("elevenlabs-agent:expand", { detail: { action: "expand" } }));

    const open = () => {
      if (state === "ready") return expand();
      if (state !== "idle") return;
      state = "loading";
      triggers.forEach((b) => b.setAttribute("aria-busy", "true"));
      const el = document.createElement("elevenlabs-convai");
      el.setAttribute("agent-id", AGENT);
      document.body.appendChild(el);
      const s = document.createElement("script");
      s.src = SRC; s.async = true; s.crossOrigin = "anonymous";
      const fail = setTimeout(hideAll, 12000);
      s.onerror = () => { clearTimeout(fail); hideAll(); };
      s.onload = () => {
        customElements.whenDefined("elevenlabs-convai").then(() => {
          // Wait until the widget has actually drawn itself before swapping launchers.
          const t0 = Date.now();
          const poll = () => {
            const root = el.shadowRoot;
            if (root && root.querySelector("button, [role='button'], input, textarea")) {
              clearTimeout(fail);
              state = "ready";
              triggers.forEach((b) => b.removeAttribute("aria-busy"));
              if (pill) pill.hidden = true; // the widget brings its own launcher
              setTimeout(expand, 100);
            } else if (Date.now() - t0 > 10000) {
              clearTimeout(fail); hideAll();
            } else setTimeout(poll, 150);
          };
          poll();
        });
      };
      document.head.appendChild(s);
    };
    // Show the privacy notice before anything loads from ElevenLabs.
    const gate = document.getElementById("askgate");
    const KEY = "askai-consent-v1";
    const agreed = () => { try { return localStorage.getItem(KEY) === "yes"; } catch (e) { return false; } };
    const ask = () => {
      if (agreed() || !gate || typeof gate.showModal !== "function") return open();
      gate.returnValue = "";
      gate.showModal();
    };
    if (gate) {
      gate.addEventListener("close", () => {
        if (gate.returnValue !== "accept") return;
        try { localStorage.setItem(KEY, "yes"); } catch (e) {}
        open();
      });
      gate.addEventListener("click", (e) => { if (e.target === gate) gate.close("cancel"); });
    }
    triggers.forEach((b) => b.addEventListener("click", ask));

    const check = () => {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 8000);
      // Site-side switch: a daily job flips askai.json off when credits run low.
      fetch("/askai.json", { signal: ctrl.signal, cache: "no-cache" })
        .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
        .then((flag) => (flag && flag.enabled === true ? null : Promise.reject("off")))
        .then(() => fetch(`${API}/v1/convai/agents/${AGENT}/widget`, { signal: ctrl.signal, credentials: "omit" }))
        .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
        .then((j) => {
          clearTimeout(t);
          if (!j || !j.widget_config || state === "off") return hideAll();
          triggers.forEach((b) => { b.hidden = false; });
          if (note) note.hidden = false;
        })
        .catch(() => { clearTimeout(t); hideAll(); });
    };
    const later = () => ("requestIdleCallback" in window ? requestIdleCallback(check, { timeout: 4000 }) : setTimeout(check, 1500));
    if (document.readyState === "complete") later();
    else window.addEventListener("load", later, { once: true });
  })();

  update();
})();

/* Job songs: a link like /s/<slug> opens the site with a small player on top. After Play it
   shrinks into a bar (bottom-left) so the visitor can browse while it plays.
   Metadata comes from the page (built by tools/songlib.py) or /songs/<slug>.json.
   Each open and each Play is logged by requesting /e/p.gif (CloudFront access logs). */
(() => {
  const m = location.pathname.match(/^\/s\/([a-z0-9]+(?:-[a-z0-9]+)*)\/?$/);
  const dlg = document.getElementById("songgate");
  const bar = document.getElementById("songbar");
  const audio = document.getElementById("songaudio");
  if (!m || !dlg || !bar || !audio) return;
  const slug = m[1];
  const mp3 = `/songs/${slug}.mp3`;
  const reduce = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ping = (e) => {
    const u = `/e/p.gif?e=${e}&s=${slug}&r=${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    try { fetch(u, { cache: "no-store", keepalive: true, credentials: "omit" }).catch(() => { new Image().src = u; }); }
    catch (err) { new Image().src = u; }
  };
  const embedded = () => {
    const el = document.getElementById("song-meta");
    try { return el ? JSON.parse(el.textContent) : null; } catch (e) { return null; }
  };
  const load = () => {
    const meta = embedded();
    if (meta) return Promise.resolve(meta);
    return fetch(`/songs/${slug}.json`, { cache: "no-cache" })
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null)
      .then((j) => j || fetch(mp3, { method: "HEAD" }).then((r) => (r.ok ? {} : null)).catch(() => null));
  };
  const fmt = (t) => {
    if (!isFinite(t) || t < 0) return "";
    const s = Math.floor(t);
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  };

  load().then((meta) => {
    if (!meta) return; // unknown song: just the normal site
    const title = (typeof meta.title === "string" && meta.title.trim()) || "A song for you";
    // Direction comes from the title itself (its first letter), not from the song's language:
    // a Hebrew song can have an English title, and the player must read the way the title does.
    const rtl = /^[^A-Za-z\u00C0-\u024F\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]*[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFF]/.test(title);
    const dir = rtl ? "rtl" : "ltr";
    const metaLang = typeof meta.lang === "string" ? meta.lang : "";
    const langRtl = /^(he|iw|ar|fa|ur|yi)\b/i.test(metaLang);
    const lang = metaLang && langRtl === rtl ? metaLang : (rtl ? "he" : "en");
    [dlg.querySelector(".songgate__title"), bar.querySelector(".songbar__title")].forEach((h) => { h.textContent = title; h.lang = lang; });
    dlg.dir = dir; bar.dir = dir;
    bar.querySelector(".songbar__open").setAttribute("aria-label", `Open the player: ${title}`);
    audio.preload = "metadata"; // show the song's length before Play
    audio.src = mp3;

    const views = [dlg, bar].map((root) => ({
      root,
      play: root.querySelector(".songgate__play, .songbar__play"),
      seek: root.querySelector(".songgate__bar, .songbar__bar"),
      cur: root.querySelector("[data-cur]"),
      dur: root.querySelector("[data-dur]"),
    }));
    const sync = () => {
      const p = audio.duration ? (audio.currentTime / audio.duration) * 100 : 0;
      views.forEach((v) => {
        v.seek.firstElementChild.style.width = `${p}%`;
        v.seek.setAttribute("aria-valuenow", String(Math.round(p)));
        v.cur.textContent = fmt(audio.currentTime) || "0:00";
        v.dur.textContent = fmt(audio.duration);
      });
    };
    const setPlaying = (on) => views.forEach((v) => {
      v.root.classList.toggle("is-playing", on);
      v.play.setAttribute("aria-label", on ? "Pause" : "Play");
    });
    ["timeupdate", "loadedmetadata", "durationchange", "seeked"].forEach((ev) => audio.addEventListener(ev, sync));
    audio.addEventListener("play", () => setPlaying(true));
    audio.addEventListener("pause", () => setPlaying(false));
    audio.addEventListener("ended", () => { audio.currentTime = 0; sync(); });

    const toHome = () => {
      try { history.replaceState(null, "", "/"); } catch (e) {}
      document.title = "Noam Gherson";
    };
    const closeDialog = () => {
      if (typeof dlg.close === "function" && dlg.open) dlg.close();
      else dlg.removeAttribute("open");
      dlg.classList.remove("is-fallback");
      dlg.hidden = true;
    };
    let minimized = false; // true once the dialog has been minimized (the bar exists from then on)
    const box = dlg.querySelector(".songgate__box");
    const flip = (el, first, last, ms) => {
      el.style.transformOrigin = "top left";
      const a = el.animate(
        [{ transform: `translate(${first.left - last.left}px, ${first.top - last.top}px) scale(${first.width / last.width}, ${first.height / last.height})` }, { transform: "none" }],
        { duration: ms, easing: "cubic-bezier(0.2, 0, 0, 1)" }
      );
      a.onfinish = a.oncancel = () => { el.style.transformOrigin = ""; };
      // Hide the stretched content during the move, then fade it in.
      [...el.children].forEach((c) => c.animate([{ opacity: 0 }, { opacity: 0, offset: 0.45 }, { opacity: 1 }], { duration: ms, easing: "ease-out" }));
    };
    // Dialog -> bar. FLIP: the bar starts where the dialog was and settles into place (transform + opacity only).
    const collapse = () => {
      if (!bar.hidden) return;
      minimized = true;
      const first = box.getBoundingClientRect();
      closeDialog();
      bar.hidden = false;
      document.documentElement.classList.add("has-songbar");
      document.documentElement.style.setProperty("--songbar-h", `${bar.offsetHeight}px`);
      toHome();
      bar.querySelector(".songbar__play").focus({ preventScroll: true });
      if (!bar.animate) return;
      if (reduce()) { bar.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 150, easing: "ease-out" }); return; }
      flip(bar, first, bar.getBoundingClientRect(), 320);
    };
    const minimize = collapse;
    // Bar -> dialog: the same move in reverse.
    const expand = () => {
      if (bar.hidden) return;
      const first = bar.getBoundingClientRect();
      bar.hidden = true;
      document.documentElement.classList.remove("has-songbar");
      dlg.hidden = false;
      if (typeof dlg.showModal === "function") dlg.showModal();
      else { dlg.setAttribute("open", ""); dlg.classList.add("is-fallback"); }
      dlg.focus({ preventScroll: true });
      if (!dlg.animate) return;
      if (reduce()) { dlg.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 150, easing: "ease-out" }); return; }
      flip(dlg, first, dlg.getBoundingClientRect(), 320);
      try { dlg.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 320, easing: "ease-out", pseudoElement: "::backdrop" }); } catch (e) {}
    };
    // Minimize, Esc or a click outside: always back to the bar (paused if Play wasn't clicked yet). The bar's × closes it.
    const dismiss = collapse;
    const stop = () => {
      audio.pause();
      const done = () => { bar.hidden = true; document.documentElement.classList.remove("has-songbar"); };
      if (bar.animate && !bar.hidden) {
        const a = bar.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: reduce() ? "none" : "translateY(8px)" }], { duration: 160, easing: "ease-in" });
        a.onfinish = done;
      } else done();
    };
    const toggle = () => {
      if (audio.paused) {
        ping("play");
        const p = audio.play();
        if (p && p.then) p.then(minimize).catch(() => {}); else minimize();
      } else audio.pause();
    };
    views.forEach((v) => {
      v.play.addEventListener("click", toggle);
      const seekTo = (x) => {
        if (!audio.duration) return;
        const r = v.seek.getBoundingClientRect();
        let f = (x - r.left) / r.width;
        if (getComputedStyle(v.seek).direction === "rtl") f = 1 - f;
        audio.currentTime = Math.min(1, Math.max(0, f)) * audio.duration;
      };
      v.seek.addEventListener("pointerdown", (e) => seekTo(e.clientX));
      v.seek.addEventListener("keydown", (e) => {
        if (!audio.duration) return;
        const fwd = (e.key === "ArrowRight") !== (dir === "rtl");
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") audio.currentTime = Math.min(audio.duration, Math.max(0, audio.currentTime + (fwd ? 5 : -5)));
      });
    });
    // The dialog never closes on its own; it always minimizes to the bar.
    dlg.addEventListener("cancel", (e) => { e.preventDefault(); dismiss(); }); // Esc
    dlg.addEventListener("close", () => { if (!minimized) { audio.pause(); dlg.hidden = true; toHome(); } });
    dlg.addEventListener("click", (e) => { if (e.target === dlg) dismiss(); });
    dlg.querySelector(".songgate__close").addEventListener("click", dismiss);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && dlg.classList.contains("is-fallback")) dismiss(); });
    bar.querySelector(".songbar__open").addEventListener("click", expand);
    bar.querySelector(".songbar__close").addEventListener("click", stop);

    dlg.hidden = false;
    if (typeof dlg.showModal === "function") dlg.showModal();
    else { dlg.setAttribute("open", ""); dlg.classList.add("is-fallback"); }
    dlg.focus({ preventScroll: true }); // no focus ring on open; Tab reaches Play and ×
    ping("open");
  });
})();
