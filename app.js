(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const content = window.LETTER_CONTENT;
  const music = window.LETTER_MUSIC || {};
  const audio = $("background-music");
  const body = $("letter-body");
  let toastTimer;
  let playRequest = 0;
  let settingsScrollY = 0;
  let settingsReturnFocus;
  let audioFailure = false;
  let autoStartEnabled = true;
  let autoplayBlocked = false;

  // Storage may be disabled in private mode or in some embedded browsers.
  function getPreference(name, fallback) {
    try { return localStorage.getItem("letter-" + name) || fallback; }
    catch (_) { return fallback; }
  }
  function setPreference(name, value) {
    try { localStorage.setItem("letter-" + name, String(value)); }
    catch (_) { /* Reading and audio do not depend on storage. */ }
  }
  function normalizeAddress(text) {
    return String(text || "").replace(/玖玖(?:老师)*/g, "玖玖老师");
  }
  function appendLetterText(node, text) {
    const pieces = normalizeAddress(text).split(/(玖玖老师)/g);
    pieces.forEach((piece) => {
      if (piece !== "玖玖老师") {
        node.appendChild(document.createTextNode(piece));
        return;
      }
      const name = document.createElement("span");
      name.className = "recipient-name";
      name.appendChild(document.createTextNode("玖玖"));
      const suffix = document.createElement("span");
      suffix.className = "teacher-suffix";
      suffix.textContent = "老师";
      name.appendChild(suffix);
      node.appendChild(name);
    });
  }
  function paragraph(text, className) {
    const node = document.createElement("p");
    appendLetterText(node, text);
    if (className) node.className = className;
    return node;
  }
  function renderContent() {
    const titleParts = content.title.match(/^(.{1,12}?[，。])(.*)$/);
    if (titleParts && titleParts[2]) {
      [titleParts[1], titleParts[2]].forEach((text) => {
        const part = document.createElement("span");
        part.className = "title-part";
        appendLetterText(part, text);
        $("letter-title").appendChild(part);
      });
    } else appendLetterText($("letter-title"), content.title);
    if (content.salutation) body.appendChild(paragraph(content.salutation, "letter-salutation"));
    (content.opening || []).forEach((text) => body.appendChild(paragraph(text)));
    (content.chapters || []).forEach((chapter, index) => {
      const section = document.createElement("section");
      section.className = "letter-chapter";
      const heading = document.createElement("h2");
      heading.id = "chapter-" + (index + 1);
      appendLetterText(heading, chapter.title);
      section.setAttribute("aria-labelledby", heading.id);
      section.appendChild(heading);
      chapter.paragraphs.forEach((text) => section.appendChild(paragraph(text)));
      if (chapter.aside) section.appendChild(paragraph(chapter.aside, "letter-aside"));
      body.appendChild(section);
    });
    const signoff = document.createElement("div");
    signoff.className = "letter-signoff";
    if (content.closing) signoff.appendChild(paragraph(content.closing));
    const signature = document.createElement("span");
    signature.className = "letter-signature";
    signature.id = "letter-signature";
    signature.tabIndex = -1;
    const signatureLines = content.signature.split("\n");
    const message = document.createElement("span");
    message.id = "signature-message";
    message.className = "signature-message";
    appendLetterText(message, signatureLines[0]);
    signature.appendChild(message);
    if (signatureLines.length > 1) {
      signature.appendChild(document.createTextNode("\n"));
      const author = document.createElement("span");
      author.id = "signature-author";
      author.className = "signature-author";
      author.textContent = signatureLines.slice(1).join("\n");
      signature.appendChild(author);
    }
    signoff.appendChild(signature);
    body.appendChild(signoff);
    if (content.postscript) body.appendChild(paragraph(content.postscript, "letter-postscript"));
  }

  function showToast(message) {
    clearTimeout(toastTimer);
    $("toast").textContent = message;
    $("toast").hidden = false;
    toastTimer = setTimeout(() => { $("toast").hidden = true; }, 4000);
  }

  function updateMusicUI() {
    const playing = !audio.paused && !audio.ended;
    $("music-player").classList.toggle("is-playing", playing);
    $("music-toggle").setAttribute("aria-pressed", String(playing));
    $("music-toggle").disabled = !music.ready;
    $("music-toggle").setAttribute("aria-label", !music.ready ? "音乐暂不可播放" : playing ? "暂停音乐" : "播放音乐");
    $("music-toggle").title = playing ? "暂停音乐" : "播放音乐";
    $("player-icon").setAttribute("href", playing ? "#i-pause" : "#i-play");
    const artist = music.artist || "杨丞琳";
    $("music-status").textContent = artist + " · " + (!music.ready ? "暂不可播放" : playing ? "正在播放" : audioFailure ? "轻点重试" : autoplayBlocked ? "轻触页面播放" : "轻点播放");
  }

  function stopAutoStart() {
    autoStartEnabled = false;
    document.removeEventListener("WeixinJSBridgeReady", attemptAutoStart);
    window.removeEventListener("load", attemptAutoStart);
    document.removeEventListener("touchend", onFirstInteraction);
    document.removeEventListener("click", onFirstInteraction);
    document.removeEventListener("keydown", onFirstInteraction);
  }
  function attemptAutoStart() {
    if (autoStartEnabled && !document.hidden && audio.paused) playMusic(true);
  }
  function onFirstInteraction(event) {
    if (!event.isTrusted || (event.type === "keydown" && event.key !== "Enter" && event.key !== " ")) return;
    attemptAutoStart();
  }

  async function playMusic(automatic = false) {
    if (!music.ready) return;
    if (!automatic) stopAutoStart();
    const request = ++playRequest;
    audioFailure = false;
    try {
      // Try on entry and bridge readiness; user gestures can also call play directly.
      const pending = audio.play();
      if (pending && typeof pending.then === "function") await pending;
      if (request !== playRequest) return;
      autoplayBlocked = false;
      stopAutoStart();
      updateMusicUI();
    } catch (error) {
      if (request !== playRequest || error.name === "AbortError") return;
      autoplayBlocked = automatic && error.name === "NotAllowedError";
      audioFailure = error.name !== "NotAllowedError";
      updateMusicUI();
      if (!automatic) showToast("音乐还没响起来，可以再点一下播放。你也可以先安静地读。");
    }
  }
  function pauseMusic() {
    stopAutoStart();
    autoplayBlocked = false;
    playRequest++;
    audio.pause();
    updateMusicUI();
  }

  function scrollToLetter() {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: reduceMotion ? "instant" : "smooth" });
  }

  function closeSettings(restoreFocus = true) {
    if ($("settings-layer").hidden) return;
    $("settings-layer").hidden = true;
    $("settings-toggle").setAttribute("aria-expanded", "false");
    document.body.style.position = "";
    document.body.style.top = "";
    document.body.style.width = "";
    window.scrollTo({ top: settingsScrollY, behavior: "instant" });
    if (restoreFocus && settingsReturnFocus) settingsReturnFocus.focus({ preventScroll: true });
  }
  function openSettings() {
    settingsReturnFocus = document.activeElement;
    settingsScrollY = window.scrollY;
    $("settings-layer").hidden = false;
    $("settings-toggle").setAttribute("aria-expanded", "true");
    // Fixed-body lock also works on iOS, where overflow:hidden is insufficient.
    document.body.style.position = "fixed";
    document.body.style.top = -settingsScrollY + "px";
    document.body.style.width = "100%";
    $("settings-panel").focus({ preventScroll: true });
  }

  function setFont(size, persist = true) {
    const allowed = [16, 18, 20, 22];
    if (!allowed.includes(size)) size = 18;
    document.documentElement.style.setProperty("--reader-font", (size / 16) + "rem");
    document.querySelectorAll("[data-font]").forEach((button) => button.setAttribute("aria-pressed", String(Number(button.dataset.font) === size)));
    if (persist) setPreference("font", size);
  }
  function setVolume(value, persist = true) {
    value = Number.isFinite(Number(value)) ? Math.min(100, Math.max(0, Number(value))) : 35;
    // iOS may reserve volume for its hardware controls; this remains best-effort.
    try { audio.volume = value / 100; } catch (_) { /* Native volume still works. */ }
    $("music-volume").value = value;
    $("volume-value").textContent = value + "%";
    if (persist) setPreference("volume", value);
  }

  $("music-toggle").addEventListener("click", () => { if (audio.paused) playMusic(); else pauseMusic(); });
  $("read-again").addEventListener("click", () => { closeSettings(); scrollToLetter(); });
  $("settings-toggle").addEventListener("click", openSettings);
  $("settings-close").addEventListener("click", () => closeSettings());
  $("settings-backdrop").addEventListener("click", () => closeSettings());
  $("music-volume").addEventListener("input", (event) => setVolume(event.target.value));
  document.querySelectorAll("[data-font]").forEach((button) => button.addEventListener("click", () => setFont(Number(button.dataset.font))));
  ["play", "pause", "ended", "loadeddata"].forEach((name) => audio.addEventListener(name, updateMusicUI));
  audio.addEventListener("error", () => {
    audioFailure = true;
    updateMusicUI();
    showToast("音乐暂时无法加载，可以先读信，再试一次播放。");
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      // Suspend pending startup without losing its first visible-page retry.
      // Successful playback and manual pause have already disabled auto-start.
      playRequest++;
      audio.pause();
      updateMusicUI();
    } else attemptAutoStart();
  });
  window.addEventListener("pagehide", pauseMusic);
  document.addEventListener("keydown", (event) => {
    if ($("settings-layer").hidden) return;
    if (event.key === "Escape") { event.preventDefault(); closeSettings(); }
    if (event.key === "Tab") {
      const controls = Array.from($("settings-panel").querySelectorAll("button, input")).filter((node) => node.getClientRects().length > 0);
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && (document.activeElement === first || document.activeElement === $("settings-panel"))) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });

  renderContent();
  setFont(Number(getPreference("font", 18)), false);
  setVolume(getPreference("volume", 35), false);
  const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  if (isIOS) {
    $("music-volume").hidden = true;
    $("volume-value").textContent = "请用手机音量键调节";
    $("volume-value").className = "ios-volume-note";
  }
  document.title = normalizeAddress(content.title);
  $("track-title").textContent = music.title || "少年维特的烦恼";
  if (music.ready && music.source) {
    audio.preload = "auto";
    audio.src = music.source;
    document.addEventListener("WeixinJSBridgeReady", attemptAutoStart);
    window.addEventListener("load", attemptAutoStart, { once: true });
    document.addEventListener("touchend", onFirstInteraction, { passive: true });
    document.addEventListener("click", onFirstInteraction);
    document.addEventListener("keydown", onFirstInteraction);
    attemptAutoStart();
  }
  updateMusicUI();
})();
