/* Ripe – app logic */
(function () {
  "use strict";
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const DAY = 86400000;
  const API = (window.RIPE_API_BASE || "").replace(/\/$/, "");

  // ---------- utils ----------
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const uid = () => Math.random().toString(36).slice(2, 10);
  const fmt = (n) => (Math.round(Number(n) * 10) / 10).toString();
  const store = {
    get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} },
  };
  const STORAGE_ICON = { fridge: "🧊", freezer: "❄️", pantry: "🥫", counter: "🍌" };
  const STORAGE_LABEL = { fridge: "Fridge", freezer: "Freezer", pantry: "Cupboard", counter: "Counter" };

  function freshClass(d) {
    if (d <= 1) return "f-bad";
    if (d <= 3) return "f-warn";
    if (d <= 6) return "f-ok";
    return "f-good";
  }
  function daysText(d) {
    if (d < 0) return "Past its best";
    if (d === 0) return "Use today";
    if (d === 1) return "1 day left";
    return `${d} days left`;
  }

  let toastTimer;
  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 2200);
  }

  // ---------- state ----------
  let pantry = store.get("ripe.pantry", []);
  let stats = store.get("ripe.stats", { saved: 0, tossed: 0, days: [] });
  let demoMode = false;
  const savePantry = () => store.set("ripe.pantry", pantry);
  const saveStats = () => store.set("ripe.stats", stats);
  const daysLeft = (p) => p.daysLeft - Math.floor((Date.now() - p.addedAt) / DAY);
  const sortedPantry = () => pantry.map((p) => ({ ...p, left: daysLeft(p) })).sort((a, b) => a.left - b.left);
  const pantryForAI = () => sortedPantry().map((p) => ({ name: p.name, daysLeft: p.left, storage: p.storage }));

  function markActive() {
    const today = new Date().toISOString().slice(0, 10);
    if (!stats.days.includes(today)) stats.days = [...stats.days.slice(-60), today];
    saveStats();
  }
  function streak() {
    const set = new Set(stats.days);
    let n = 0;
    for (let d = new Date(); set.has(d.toISOString().slice(0, 10)); d = new Date(d - DAY)) n++;
    return n;
  }

  // ---------- API ----------
  class DemoFallback extends Error {}
  async function api(path, body, timeoutMs = 90000) {
    if (demoMode) throw new DemoFallback();
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(API + path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: ctrl.signal,
      });
      const data = await res.json().catch(() => ({}));
      if (res.status === 503 && data.demo) { setDemo(true); throw new DemoFallback(); }
      if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
      return data;
    } catch (e) {
      if (e instanceof DemoFallback) throw e;
      if (e.name === "AbortError") throw new Error("That took too long – try again.");
      if (e instanceof TypeError) { setDemo(true); throw new DemoFallback(); } // offline / no backend
      throw e;
    } finally {
      clearTimeout(timer);
    }
  }
  function setDemo(on) {
    demoMode = on;
    $("#aiBadge").hidden = !on;
  }
  fetch(API + "/api/health").then((r) => r.json()).then((h) => setDemo(!h.ai)).catch(() => setDemo(true));

  // ---------- navigation ----------
  let current = "home";
  function go(view) {
    if (view === current) return;
    $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${view}`));
    $$(".tab[data-go]").forEach((t) => t.classList.toggle("active", t.dataset.go === view));
    $(".tabbar").classList.toggle("hidden", view === "scan");
    if (current === "scan") stopCamera();
    current = view;
    if (view === "scan") startCamera();
    if (view === "home") renderHome();
    if (view === "pantry") renderPantry();
    if (view === "recipes" && !$("#genRecipes").disabled) renderRecipes(lastRecipes);
  }
  document.addEventListener("click", (e) => {
    const g = e.target.closest("[data-go]");
    if (g) { closeSheet(); go(g.dataset.go); }
    if (e.target.closest("[data-voice]")) openVoice();
  });

  // ---------- home ----------
  const homeOrb = new Orb($("#homeOrb"), { size: 0.3 });
  const POKE_LINES = ["hehe", "that tickles!", "again!", "boop", "ok ok I'm awake", "psst… try Scan 👇", "I bounce, you scan", "🥑 > 🗑️"];
  homeOrb.onPoke = (n) => {
    const h = $("#orbHint");
    h.textContent = POKE_LINES[(n - 1) % POKE_LINES.length];
  };

  function renderHome() {
    const hr = new Date().getHours();
    $("#greeting").textContent = hr < 5 ? "Late-night snack?" : hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
    const items = sortedPantry();
    const urgent = items.filter((p) => p.left <= 3).length;
    $("#heroSub").textContent = !items.length
      ? "Scan something and I'll tell you how long it's got."
      : urgent
        ? `${urgent} ${urgent === 1 ? "thing needs" : "things need"} eating in the next 3 days.`
        : "Everything's fresh. Nice work.";
    const strip = $("#soonStrip");
    strip.innerHTML = items.length
      ? items.slice(0, 8).map((p) => {
          const fc = freshClass(p.left);
          return `<button class="soon-card ${fc}" style="--glow:var(--c)" data-item="${esc(p.id)}">
            <div class="emo">${esc(p.emoji)}</div>
            <div class="nm" style="color:var(--text)">${esc(p.name)}</div>
            <div class="dl">${daysText(p.left)}</div></button>`;
        }).join("")
      : `<div class="empty-card">Nothing tracked yet – tap <b>Scan food</b> to start.</div>`;
    $("#statTracked").textContent = items.length;
    $("#statSaved").textContent = stats.saved;
    $("#statStreak").textContent = streak();
  }

  // ---------- camera / scan ----------
  let stream = null;
  let facing = "environment";
  const video = $("#video");
  async function startCamera() {
    $("#frozen").hidden = true;
    $("#analyzing").hidden = true;
    if (!navigator.mediaDevices?.getUserMedia) return showCamFallback(true);
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: facing, width: { ideal: 1920 }, height: { ideal: 1080 } }, audio: false });
      if (current !== "scan") return stopCamera();
      video.srcObject = stream;
      showCamFallback(false);
    } catch {
      showCamFallback(true);
    }
  }
  function stopCamera() {
    stream?.getTracks().forEach((t) => t.stop());
    stream = null;
    video.srcObject = null;
  }
  function showCamFallback(on) {
    $("#camFallback").hidden = !on;
    video.hidden = on;
  }
  $("#flipBtn").addEventListener("click", () => {
    facing = facing === "environment" ? "user" : "environment";
    stopCamera();
    startCamera();
  });

  function toJpeg(source, w, h) {
    const max = 1024;
    const s = Math.min(1, max / Math.max(w, h));
    const c = $("#captureCanvas");
    c.width = Math.round(w * s);
    c.height = Math.round(h * s);
    c.getContext("2d").drawImage(source, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.85);
  }

  $("#shutter").addEventListener("click", () => {
    if (stream && video.videoWidth) {
      analyze(toJpeg(video, video.videoWidth, video.videoHeight));
    } else {
      $("#fileInput").click();
    }
  });
  $("#fileInput").addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const img = new Image();
    img.onload = () => { analyze(toJpeg(img, img.naturalWidth, img.naturalHeight)); URL.revokeObjectURL(img.src); };
    img.onerror = () => toast("Couldn't read that image");
    img.src = URL.createObjectURL(file);
  });

  const thinkOrb = new Orb($("#thinkOrb"), { size: 0.3, interactive: true });
  thinkOrb.setMode("thinking");
  const PHASES = ["Looking closely…", "Spotting the food…", "Checking ripeness…", "Crunching nutrients…", "Finding recipes…"];
  let busy = false;

  async function analyze(dataUrl) {
    if (busy) return;
    busy = true;
    const frozen = $("#frozen");
    frozen.src = dataUrl;
    frozen.hidden = false;
    $("#analyzing").hidden = false;
    if (navigator.vibrate) navigator.vibrate(15);
    let i = 0;
    $("#analyzingText").textContent = PHASES[0];
    const ticker = setInterval(() => { $("#analyzingText").textContent = PHASES[++i % PHASES.length]; }, 1400);
    let result, demo = false;
    try {
      result = await api("/api/scan", { image: dataUrl.split(",")[1], mediaType: "image/jpeg" });
    } catch (e) {
      if (e instanceof DemoFallback) {
        await new Promise((r) => setTimeout(r, 2200)); // let the orb do its thing
        result = RipeDemo.scan();
        demo = true;
      } else {
        toast(e.message || "Scan failed");
      }
    } finally {
      clearInterval(ticker);
      busy = false;
      $("#analyzing").hidden = true;
    }
    if (!result) { frozen.hidden = true; return; }
    if (!result.items?.length) {
      frozen.hidden = true;
      toast("No food spotted – try getting closer");
      return;
    }
    markActive();
    if (result.recipes?.length) { lastRecipes = result.recipes; store.set("ripe.recipes", lastRecipes); }
    openResult(result, { demo });
  }

  // ---------- sheet ----------
  const sheet = $("#sheet"), backdrop = $("#sheetBackdrop"), body = $("#sheetBody");
  function openSheet(html) {
    body.innerHTML = html;
    body.scrollTop = 0;
    sheet.classList.add("show");
    backdrop.classList.add("show");
  }
  function closeSheet() {
    sheet.classList.remove("show");
    backdrop.classList.remove("show");
    if (current === "scan") $("#frozen").hidden = true;
  }
  backdrop.addEventListener("click", closeSheet);
  // swipe down to close
  let sy = null;
  sheet.addEventListener("touchstart", (e) => { if (body.scrollTop <= 0) sy = e.touches[0].clientY; }, { passive: true });
  sheet.addEventListener("touchmove", (e) => {
    if (sy == null) return;
    const dy = e.touches[0].clientY - sy;
    if (dy > 0) sheet.style.transform = `translateY(${dy}px)`;
  }, { passive: true });
  sheet.addEventListener("touchend", (e) => {
    if (sy == null) return;
    const dy = e.changedTouches[0].clientY - sy;
    sheet.style.transform = "";
    sy = null;
    if (dy > 110) closeSheet();
  });

  function ringHTML(days) {
    const C = 2 * Math.PI * 48;
    const frac = clamp(days / 14, 0.04, 1);
    return `<div class="ring ${freshClass(days)}">
      <svg viewBox="0 0 112 112"><circle class="track" cx="56" cy="56" r="48"/>
      <circle class="val" cx="56" cy="56" r="48" stroke-dasharray="${C}" stroke-dashoffset="${C}" data-target="${C * (1 - frac)}"/></svg>
      <div class="lbl"><b>${Math.max(0, days)}</b><small>${days === 1 ? "DAY" : "DAYS"} LEFT</small></div></div>`;
  }
  function animateRings() {
    requestAnimationFrame(() => requestAnimationFrame(() => {
      $$(".ring .val", body).forEach((c) => (c.style.strokeDashoffset = c.dataset.target));
    }));
  }

  function itemHTML(item) {
    const n = item.nutrition || {};
    const s = item.shelfLife || {};
    const days = item.left ?? s.daysLeft ?? 0;
    const macro = (label, val, unit, max, color) => `<div class="macro"><b>${fmt(val)}<small>${unit}</small></b><small>${label}</small>
      <div class="bar"><i style="width:${clamp((val / max) * 100, 3, 100)}%;background:${color}"></i></div></div>`;
    return `
      <div class="res-head">
        <div class="emo">${esc(item.emoji)}</div>
        <div><h2>${esc(item.name)}</h2>
        <p>${esc(item.category)}${item.confidence ? ` · ${Math.round(item.confidence * 100)}% sure` : ""}</p></div>
      </div>
      <div class="fresh">
        ${ringHTML(days)}
        <div>
          <h3 class="${freshClass(days)}">${daysText(days)}</h3>
          <p>${esc(s.condition)}</p>
          <span class="store-tag">${STORAGE_ICON[s.storage] || "📦"} Best kept: ${esc(STORAGE_LABEL[s.storage] || s.storage)}</span>
        </div>
      </div>
      ${s.tip ? `<div class="tip"><b>Make it last:</b> ${esc(s.tip)}</div>` : ""}
      <div class="block-title">Nutrition</div>
      <div class="macros">
        ${macro("kcal", n.calories, "", 400, "var(--amber)")}
        ${macro("protein", n.protein_g, "g", 30, "var(--mint)")}
        ${macro("carbs", n.carbs_g, "g", 60, "var(--violet)")}
        ${macro("fat", n.fat_g, "g", 30, "var(--coral)")}
      </div>
      <p class="basis">${esc(n.basis)} · fibre ${fmt(n.fiber_g)} g · sugar ${fmt(n.sugar_g)} g</p>
      ${item.micronutrients?.length ? `<div class="block-title">Vitamins & minerals</div>
      <div class="micros">${item.micronutrients.map((m) => `<span class="micro"><em>${Math.round(m.dvPercent)}%</em>${esc(m.name)}</span>`).join("")}</div>` : ""}
      ${s.signsOfSpoilage?.length ? `<div class="block-title">Bin it if you see</div>
      <ul class="signs">${s.signsOfSpoilage.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}`;
  }

  function recipeCard(r, i) {
    return `<button class="recipe" data-recipe="${i}" style="animation-delay:${i * 60}ms">
      <div class="emo">${esc(r.emoji)}</div><h3>${esc(r.title)}</h3>
      <div class="tags"><span class="tag">⏱ ${esc(r.timeMinutes)} min</span><span class="tag">${esc(r.difficulty)}</span>
      ${(r.uses || []).slice(0, 2).map((u) => `<span class="tag use">${esc(u)}</span>`).join("")}</div></button>`;
  }

  let lastResult = null;
  let lastRecipes = store.get("ripe.recipes", []);
  function openResult(result, { demo }) {
    lastResult = result;
    let sel = 0;
    const draw = () => {
      const items = result.items;
      openSheet(`
        ${items.length > 1 ? `<div class="chips tabs-mini">${items.map((it, i) => `<button class="chip ${i === sel ? "active" : ""}" data-sel="${i}">${esc(it.emoji)} ${esc(it.name)}</button>`).join("")}</div><div style="height:14px"></div>` : ""}
        ${itemHTML(items[sel])}
        ${result.recipes?.length ? `<div class="block-title">Use it up</div><div class="recipe-carousel">${result.recipes.map(recipeCard).join("")}</div>` : ""}
        <div class="sheet-actions">
          <button class="btn btn-primary btn-block" id="addAll">Add ${items.length > 1 ? `all ${items.length}` : "to my food"} ✓</button>
          ${demo ? `<p class="demo-note">Demo result – connect the AI backend for real scans.</p>` : ""}
        </div>`);
      animateRings();
      $$("[data-sel]", body).forEach((b) => b.addEventListener("click", () => { sel = +b.dataset.sel; draw(); }));
      $$("[data-recipe]", body).forEach((b) => b.addEventListener("click", () => openRecipe(result.recipes[+b.dataset.recipe])));
      $("#addAll", body).addEventListener("click", () => {
        addItems(items);
        closeSheet();
        toast(`Added ${items.length} ${items.length === 1 ? "item" : "items"} 🎉`);
        go("home");
      });
    };
    draw();
  }

  function addItems(items) {
    const now = Date.now();
    for (const it of items) {
      pantry.push({
        id: uid(), addedAt: now,
        name: it.name, emoji: it.emoji, category: it.category,
        storage: it.shelfLife?.storage || "fridge",
        daysLeft: Number(it.shelfLife?.daysLeft) || 0,
        detail: it,
      });
    }
    savePantry();
    renderHome();
  }

  function openRecipe(r) {
    if (!r) return;
    openSheet(`<div class="recipe-detail">
      <div style="font-size:56px">${esc(r.emoji)}</div>
      <h2>${esc(r.title)}</h2>
      <div class="tags" style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px">
        <span class="tag">⏱ ${esc(r.timeMinutes)} min</span><span class="tag">${esc(r.difficulty)}</span>
        ${(r.uses || []).map((u) => `<span class="tag use">uses ${esc(u)}</span>`).join("")}
      </div>
      <div class="block-title">Ingredients</div>
      <ul class="ing">${(r.ingredients || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      <div class="block-title">Method</div>
      <ol class="steps">${(r.steps || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
      <div class="sheet-actions"><button class="btn btn-ghost btn-block" id="readRecipe">🔊 Read it to me</button></div>
    </div>`);
    $("#readRecipe", body).addEventListener("click", () => {
      speak(`${r.title}. ${(r.steps || []).map((s, i) => `Step ${i + 1}. ${s}`).join(" ")}`);
    });
  }

  // ---------- pantry ----------
  let filter = "all";
  $("#pantryFilters").addEventListener("click", (e) => {
    const c = e.target.closest("[data-filter]");
    if (!c) return;
    filter = c.dataset.filter;
    $$("#pantryFilters .chip").forEach((x) => x.classList.toggle("active", x === c));
    renderPantry();
  });
  function renderPantry() {
    const all = sortedPantry();
    const items = all.filter((p) => filter === "all" || p.storage === filter);
    $("#pantrySub").textContent = all.length ? `${all.length} items · sorted by what spoils first` : "Sorted by what spoils first";
    $("#pantryList").innerHTML = items.length
      ? items.map((p, i) => {
          const fc = freshClass(p.left);
          const total = Math.max(p.daysLeft, 1);
          return `<li><button class="item ${fc}" data-item="${esc(p.id)}" style="animation-delay:${i * 40}ms">
            <span class="emo">${esc(p.emoji)}</span>
            <span><div class="nm">${esc(p.name)}</div>
            <div class="meta">${STORAGE_ICON[p.storage] || ""} ${esc(STORAGE_LABEL[p.storage] || p.storage)}</div>
            <div class="bar"><i style="width:${clamp((p.left / total) * 100, 4, 100)}%"></i></div></span>
            <span class="pill">${daysText(p.left)}</span></button></li>`;
        }).join("")
      : `<div class="empty"><div class="big-emoji">🧺</div><p>${all.length ? "Nothing here." : "Your food will show up here after you scan it."}</p>
         ${all.length ? "" : `<button class="btn btn-primary" data-go="scan">Scan food</button>`}</div>`;
  }

  document.addEventListener("click", (e) => {
    const el = e.target.closest("[data-item]");
    if (!el) return;
    const p = sortedPantry().find((x) => x.id === el.dataset.item);
    if (p) openItemActions(p);
  });

  function openItemActions(p) {
    openSheet(`
      ${p.detail ? itemHTML({ ...p.detail, left: p.left }) : `<div class="res-head"><div class="emo">${esc(p.emoji)}</div><div><h2>${esc(p.name)}</h2><p class="${freshClass(p.left)}">${daysText(p.left)}</p></div></div>`}
      <div class="actions">
        <button class="action" data-act="ate"><span class="ico">😋</span>I ate it / used it</button>
        <button class="action" data-act="recipes"><span class="ico">🍳</span>Recipes that use it</button>
        <button class="action" data-act="toss"><span class="ico">🗑️</span>It went off</button>
      </div>`);
    animateRings();
    $$("[data-act]", body).forEach((b) => b.addEventListener("click", () => {
      const act = b.dataset.act;
      if (act === "recipes") {
        closeSheet();
        go("recipes");
        generateRecipes();
        return;
      }
      pantry = pantry.filter((x) => x.id !== p.id);
      savePantry();
      if (act === "ate") { stats.saved++; markActive(); toast("Saved from the bin 🌱"); }
      else { stats.tossed++; saveStats(); toast("Noted – we'll remind you sooner next time"); }
      closeSheet();
      renderPantry();
      renderHome();
    }));
  }

  // ---------- recipes ----------
  function renderRecipes(list) {
    const el = $("#recipeList");
    if (!list?.length) {
      el.innerHTML = `<div class="empty"><div class="big-emoji">🍳</div><p>Tap generate and I'll plan meals around what's about to go off.</p></div>`;
      return;
    }
    el.innerHTML = list.map(recipeCard).join("");
    $$("[data-recipe]", el).forEach((b) => b.addEventListener("click", () => openRecipe(list[+b.dataset.recipe])));
  }
  async function generateRecipes() {
    const btn = $("#genRecipes");
    if (!pantry.length) { toast("Scan some food first"); return; }
    btn.disabled = true;
    btn.querySelector("span").textContent = "Cooking up ideas…";
    $("#recipeList").innerHTML = '<div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>';
    let data;
    try {
      data = await api("/api/recipes", { pantry: pantryForAI() });
    } catch (e) {
      if (e instanceof DemoFallback) { await new Promise((r) => setTimeout(r, 900)); data = RipeDemo.recipes(pantryForAI()); }
      else toast(e.message);
    }
    btn.disabled = false;
    btn.querySelector("span").textContent = "Generate from my pantry";
    if (data?.recipes) { lastRecipes = data.recipes; store.set("ripe.recipes", lastRecipes); }
    renderRecipes(lastRecipes);
  }
  $("#genRecipes").addEventListener("click", generateRecipes);

  // ---------- voice mode ----------
  const voiceEl = $("#voice");
  const voiceOrb = new Orb($("#voiceOrb"), { size: 0.3 });
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let rec = null, listening = false, history = [], audioCtx, analyser, micStream, levelRaf;
  let speakingRaf;

  voiceOrb.onPoke = (n) => {
    if (n === 3 && !listening) setVoiceState("Okay okay! Tap the mic to talk 🎙️");
  };

  function setVoiceState(t) { $("#voiceState").textContent = t; }
  function openVoice() {
    closeSheet();
    voiceEl.classList.add("show");
    voiceEl.setAttribute("aria-hidden", "false");
    voiceOrb.setMode("idle");
    if (!SR) setVoiceState("Type a question below");
  }
  function closeVoice() {
    stopListening();
    speechSynthesis?.cancel();
    voiceEl.classList.remove("show");
    voiceEl.setAttribute("aria-hidden", "true");
  }
  $("#voiceClose").addEventListener("click", closeVoice);

  function bubble(text, who, interim = false) {
    const log = $("#voiceLog");
    let b = interim ? log.querySelector(".bubble.interim") : null;
    if (!b) { b = document.createElement("div"); log.appendChild(b); }
    b.className = `bubble ${who}${interim ? " interim" : ""}`;
    b.textContent = text;
    log.scrollTop = log.scrollHeight;
    $("#voiceSuggest").hidden = true;
    return b;
  }

  async function startMicLevel() {
    try {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      await audioCtx.resume();
      const src = audioCtx.createMediaStreamSource(micStream);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 512;
      src.connect(analyser);
      const buf = new Uint8Array(analyser.fftSize);
      const tick = () => {
        analyser.getByteTimeDomainData(buf);
        let sum = 0;
        for (const v of buf) sum += ((v - 128) / 128) ** 2;
        voiceOrb.setLevel(Math.min(1, Math.sqrt(sum / buf.length) * 4.5));
        levelRaf = requestAnimationFrame(tick);
      };
      tick();
    } catch { /* level is cosmetic – recognition may still work */ }
  }
  function stopMicLevel() {
    cancelAnimationFrame(levelRaf);
    micStream?.getTracks().forEach((t) => t.stop());
    micStream = null;
    voiceOrb.setLevel(0);
  }

  function startListening() {
    if (!SR) { $("#voiceText").focus(); toast("Voice input isn't supported here – type instead"); return; }
    speechSynthesis?.cancel();
    stopSpeakingAnim();
    rec = new SR();
    rec.lang = navigator.language || "en-US";
    rec.interimResults = true;
    rec.continuous = false;
    let finalText = "";
    rec.onresult = (e) => {
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = e.results[i][0].transcript;
        if (e.results[i].isFinal) finalText += t; else interim += t;
      }
      bubble((finalText + interim).trim(), "me", true);
    };
    rec.onerror = (e) => {
      if (e.error === "not-allowed") toast("Microphone permission needed");
      else if (e.error !== "no-speech" && e.error !== "aborted") toast("Didn't catch that");
    };
    rec.onend = () => {
      const wasListening = listening;
      stopListening();
      const text = finalText.trim();
      const interimB = $("#voiceLog .bubble.interim");
      if (text) { if (interimB) interimB.classList.remove("interim"); ask(text, false); }
      else { interimB?.remove(); if (wasListening) setVoiceState("Tap the mic and ask anything"); }
    };
    listening = true;
    $("#micBtn").classList.add("live");
    voiceOrb.setMode("listening");
    setVoiceState("Listening…");
    startMicLevel();
    try { rec.start(); } catch { stopListening(); }
  }
  function stopListening() {
    listening = false;
    $("#micBtn").classList.remove("live");
    stopMicLevel();
    try { rec?.stop(); } catch {}
    rec = null;
    if (voiceOrb.mode === "listening") voiceOrb.setMode("idle");
  }
  $("#micBtn").addEventListener("click", () => (listening ? rec?.stop() : startListening()));

  async function ask(text, addBubble = true) {
    if (addBubble) bubble(text, "me");
    voiceOrb.setMode("thinking");
    setVoiceState("Thinking…");
    let reply;
    try {
      reply = (await api("/api/assistant", { message: text, history, pantry: pantryForAI() }, 45000)).reply;
    } catch (e) {
      if (e instanceof DemoFallback) { await new Promise((r) => setTimeout(r, 700)); reply = RipeDemo.assistant(text, pantryForAI()); }
      else reply = "Hmm, I couldn't reach my brain just now. Try again in a sec?";
    }
    history = [...history, { role: "user", content: text }, { role: "assistant", content: reply }].slice(-10);
    bubble(reply, "ai");
    speak(reply);
  }
  $("#voiceForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const v = $("#voiceText").value.trim();
    if (!v) return;
    $("#voiceText").value = "";
    $("#voiceText").blur();
    ask(v);
  });
  $("#voiceSuggest").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) ask(b.textContent);
  });

  // Speech output. Browsers don't expose TTS audio levels, so we animate a
  // believable mouth level, spiking on word boundaries.
  let boundaryKick = 0;
  function startSpeakingAnim() {
    const orb = voiceEl.classList.contains("show") ? voiceOrb : homeOrb;
    orb.setMode("speaking");
    const t0 = performance.now();
    const tick = (now) => {
      const t = (now - t0) / 1000;
      boundaryKick *= 0.9;
      const lvl = 0.25 + 0.2 * Math.sin(t * 13) * Math.sin(t * 5.3) + boundaryKick + Math.random() * 0.12;
      orb.setLevel(clamp(lvl, 0, 1));
      speakingRaf = requestAnimationFrame(tick);
    };
    speakingRaf = requestAnimationFrame(tick);
  }
  function stopSpeakingAnim() {
    cancelAnimationFrame(speakingRaf);
    for (const o of [voiceOrb, homeOrb]) { o.setLevel(0); if (o.mode === "speaking") o.setMode("idle"); }
  }
  function pickVoice() {
    const voices = speechSynthesis.getVoices();
    const lang = (navigator.language || "en").slice(0, 2);
    return voices.find((v) => v.lang.startsWith(lang) && /natural|neural|samantha|google|premium|enhanced/i.test(v.name))
      || voices.find((v) => v.lang.startsWith(lang));
  }
  function speak(text) {
    if (!("speechSynthesis" in window)) { voiceOrb.setMode("idle"); setVoiceState("Tap the mic and ask anything"); return; }
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    const v = pickVoice();
    if (v) u.voice = v;
    u.rate = 1.03;
    u.pitch = 1.08;
    u.onstart = () => { startSpeakingAnim(); setVoiceState("Speaking… tap the mic to interrupt"); };
    u.onboundary = () => { boundaryKick = 0.35; };
    u.onend = u.onerror = () => { stopSpeakingAnim(); setVoiceState("Tap the mic and ask anything"); };
    speechSynthesis.speak(u);
    // Some browsers never fire onstart when audio is blocked.
    setTimeout(() => { if (!speechSynthesis.speaking && voiceOrb.mode === "thinking") { voiceOrb.setMode("idle"); setVoiceState("Tap the mic and ask anything"); } }, 1500);
  }
  if ("speechSynthesis" in window) speechSynthesis.onvoiceschanged = () => {};

  // ---------- boot ----------
  renderHome();
  renderRecipes(lastRecipes);
  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }
  window.Ripe = { go, openVoice, addItems, openResult, openRecipe, demoScan: () => openResult(RipeDemo.scan(), { demo: true }) };
})();
