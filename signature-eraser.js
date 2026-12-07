(function () {
  "use strict";

  window.animateLetterSignature = function (signature, replacementText, onComplete) {
    const message = signature.querySelector("#signature-message") || signature;
    const replacementMessage = replacementText.split("\n")[0];
    const originalText = message.textContent;
    const originalRect = signature.getBoundingClientRect();
    signature.style.minHeight = originalRect.height + "px";
    const lines = originalText.split("\n");
    const fragment = document.createDocumentFragment();
    const spans = lines.map((text, index) => {
      if (index) fragment.appendChild(document.createTextNode("\n"));
      const line = document.createElement("span");
      line.className = "signature-ink-line";
      line.textContent = text;
      fragment.appendChild(line);
      return line;
    });
    message.replaceChildren(fragment);
    signature.dataset.signatureStage = "erasing";

    const anchor = signature.getBoundingClientRect();
    let cursor = 200;
    const rows = spans.map((line, index) => {
      const rect = line.getBoundingClientRect();
      const duration = index === 0 ? Math.min(1550, Math.max(1100, rect.width * 4.8)) : Math.min(950, Math.max(650, rect.width * 5));
      const row = { line, x: rect.left - anchor.left, y: rect.top - anchor.top + rect.height / 2, width: rect.width, start: cursor, duration, reverse: index % 2 === 1, erased: 0 };
      cursor += duration + 180;
      return row;
    });
    const eraseDuration = cursor + 100;
    const supportsMask = window.CSS && (CSS.supports("mask-image", "linear-gradient(black, transparent)") || CSS.supports("-webkit-mask-image", "linear-gradient(black, transparent)"));

    const layer = document.createElement("div");
    layer.className = "signature-animation-layer";
    layer.setAttribute("aria-hidden", "true");
    const tool = document.createElement("div");
    tool.className = "signature-eraser";
    tool.innerHTML = '<svg viewBox="0 0 68 46" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="eraser-pink" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#efc4ba"/><stop offset="1" stop-color="#dca49a"/></linearGradient></defs><path d="M11 33c2 4 43 5 47 0" fill="none" stroke="#7a7264" stroke-opacity=".12" stroke-width="5" stroke-linecap="round"/><rect x="7" y="9" width="53" height="27" rx="6" fill="url(#eraser-pink)" stroke="#c48f84" stroke-width=".8"/><path d="M12 9h19v27H12a5 5 0 0 1-5-5V14a5 5 0 0 1 5-5Z" fill="#f5eee2"/><path d="M31 10v25" stroke="#d2c3b2" stroke-width=".8"/><path d="M13 13h40" stroke="#fff" stroke-opacity=".55" stroke-width="2" stroke-linecap="round"/><path d="M12 32h40" stroke="#b78076" stroke-opacity=".2" stroke-width="1" stroke-linecap="round"/></svg>';
    const dust = document.createElement("canvas");
    dust.className = "signature-eraser-dust";
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    dust.width = Math.round(window.innerWidth * ratio);
    dust.height = Math.round(window.innerHeight * ratio);
    const ink = dust.getContext("2d");
    if (ink) ink.scale(ratio, ratio);
    layer.appendChild(dust);
    layer.appendChild(tool);
    document.body.appendChild(layer);

    let frame;
    let started;
    let fadeTimer;
    let safetyTimer;
    let finished = false;
    let fading = false;
    let crumbs = [];
    let lastCrumb = 0;
    let replacement;
    const ease = (value) => value < .5 ? 2 * value * value : 1 - Math.pow(-2 * value + 2, 2) / 2;

    function cleanUp() {
      window.cancelAnimationFrame(frame);
      clearTimeout(safetyTimer);
      clearTimeout(fadeTimer);
      window.removeEventListener("resize", finishImmediately);
      window.removeEventListener("pagehide", finishImmediately);
      layer.remove();
    }
    function finish() {
      if (finished) return;
      finished = true;
      cleanUp();
      if (replacement) {
        replacement.classList.remove("is-revealing");
        replacement.style.opacity = "1";
      } else message.textContent = replacementMessage;
      signature.dataset.signatureStage = "complete";
      onComplete();
    }
    function finishImmediately() {
      if (finished) return;
      message.textContent = replacementMessage;
      replacement = null;
      finish();
    }
    function beginFade() {
      if (fading || finished) return;
      fading = true;
      window.cancelAnimationFrame(frame);
      layer.remove();
      replacement = document.createElement("span");
      replacement.className = "signature-replacement is-revealing";
      replacement.textContent = replacementMessage;
      message.replaceChildren(replacement);
      signature.dataset.signatureStage = "fading";
      replacement.addEventListener("animationend", (event) => {
        if (event.animationName === "signature-fade-in") finish();
      }, { once: true });
      fadeTimer = setTimeout(finish, 1800);
    }
    function eraseTo(row, amount) {
      row.erased = Math.min(row.width + 12, Math.max(row.erased, amount));
      if (row.erased <= 0) return;
      if (supportsMask) {
        const edge = row.erased;
        const mask = "linear-gradient(to " + (row.reverse ? "left" : "right") + ", transparent " + Math.max(0, edge - 5) + "px, #000 " + (edge + 3) + "px)";
        row.line.style.maskImage = mask;
        row.line.style.webkitMaskImage = mask;
      } else row.line.style.clipPath = row.reverse ? "inset(0 " + row.erased + "px 0 0)" : "inset(0 0 0 " + row.erased + "px)";
    }
    function point(row, progress) {
      const fraction = ease(Math.min(1, Math.max(0, progress)));
      const wobble = Math.sin(progress * Math.PI * 12) * 7 * Math.sin(Math.PI * Math.min(1, Math.max(0, progress)));
      const distance = -17 + (row.width + 40) * fraction + wobble;
      return { x: row.x + (row.reverse ? row.width - distance : distance), y: row.y + Math.sin(progress * Math.PI * 12 + .4) * 4, distance };
    }
    function draw(time) {
      if (finished || fading) return;
      if (started === undefined) started = time;
      const elapsed = time - started;
      const rect = signature.getBoundingClientRect();
      if (Math.abs(rect.width - anchor.width) > 1 || Math.abs(rect.height - anchor.height) > 1) { finishImmediately(); return; }
      let activeRow = rows[0];
      let location = point(activeRow, 0);
      let rubbing = false;
      let tilt = -19;
      let opacity = Math.min(1, elapsed / 170);

      rows.forEach((row, index) => {
        if (elapsed < row.start) return;
        const progress = (elapsed - row.start) / row.duration;
        activeRow = row;
        if (progress <= 1) {
          location = point(row, progress);
          eraseTo(row, location.distance + 11);
          rubbing = true;
          tilt = (row.reverse ? -11 : -19) + Math.sin(progress * Math.PI * 12) * 7;
        } else {
          eraseTo(row, row.width + 12);
          location = point(row, 1);
          if (index + 1 < rows.length && elapsed < rows[index + 1].start) {
            const next = point(rows[index + 1], 0);
            const transition = Math.min(1, (elapsed - row.start - row.duration) / 180);
            location.x += (next.x - location.x) * ease(transition);
            location.y += (next.y - location.y) * ease(transition) - Math.sin(transition * Math.PI) * 13;
          }
        }
      });
      const last = rows[rows.length - 1];
      const lastEnd = last.start + last.duration;
      if (elapsed > lastEnd) {
        const leaving = Math.min(1, (elapsed - lastEnd) / 220);
        opacity = 1 - leaving;
        location.y -= leaving * 13;
      }
      tool.style.transform = "translate(" + (rect.left + location.x - 27) + "px," + (rect.top + location.y - 25) + "px) rotate(" + tilt + "deg)";
      tool.style.opacity = String(opacity);
      if (ink) {
        ink.clearRect(0, 0, window.innerWidth, window.innerHeight);
        if (rubbing && elapsed - lastCrumb > 26) {
          lastCrumb = elapsed;
          for (let i = 0; i < 2; i++) crumbs.push({ x: location.x + (Math.random() - .5) * 21, y: location.y + 7, born: elapsed, life: 350 + Math.random() * 250, vx: Math.random() * 28 - 14, size: 1 + Math.random() * 1.2 });
        }
        crumbs = crumbs.filter((crumb) => elapsed - crumb.born < crumb.life);
        crumbs.forEach((crumb) => {
          const age = (elapsed - crumb.born) / 1000;
          ink.globalAlpha = .55 * (1 - (elapsed - crumb.born) / crumb.life);
          ink.fillStyle = "#aaa99a";
          ink.fillRect(rect.left + crumb.x + crumb.vx * age, rect.top + crumb.y + 15 * age + 35 * age * age, crumb.size * 2, crumb.size);
        });
      }
      if (elapsed >= eraseDuration) beginFade();
      else frame = window.requestAnimationFrame(draw);
    }
    window.addEventListener("resize", finishImmediately, { once: true });
    window.addEventListener("pagehide", finishImmediately, { once: true });
    safetyTimer = setTimeout(finishImmediately, eraseDuration + 2300);
    frame = window.requestAnimationFrame(draw);
    return finishImmediately;
  };
})();
