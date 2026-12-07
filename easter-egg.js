(function () {
  "use strict";

  const button = document.getElementById("easter-egg");
  const signature = document.getElementById("letter-signature");
  const main = document.getElementById("reader-main");
  let opened = false;

  function burstWords(suffixes, onComplete) {
    const canvas = document.createElement("canvas");
    canvas.className = "word-explosion";
    canvas.setAttribute("aria-hidden", "true");
    const context = canvas.getContext("2d");
    if (!context) return null;

    const width = window.innerWidth;
    const height = window.innerHeight;
    const initialScrollY = window.scrollY;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    context.scale(ratio, ratio);
    const particles = [];
    let visibleIndex = 0;
    const visibleNames = suffixes.filter((suffix) => {
      const rect = suffix.getBoundingClientRect();
      return rect.bottom > 0 && rect.top < height && rect.width > 0;
    });
    // Long letters may have no recipient names near their ending. In that case
    // the clicked label dissolves, keeping the particle cue visible in place.
    const useButton = visibleNames.length === 0;
    const sources = useButton ? [button] : visibleNames;

    sources.forEach((suffix) => {
      let rect = suffix.getBoundingClientRect();
      if (suffix === button) {
        const range = document.createRange();
        range.selectNodeContents(button);
        rect = range.getBoundingClientRect();
      }
      // Only the actual visible strokes dissolve; offscreen names still change.
      if (rect.bottom <= 0 || rect.top >= height || rect.width <= 0) return;
      const style = getComputedStyle(suffix);
      const size = parseFloat(style.fontSize);
      const padding = 3;
      const scale = 2;
      const mask = document.createElement("canvas");
      mask.width = Math.ceil((rect.width + padding * 2) * scale);
      mask.height = Math.ceil((rect.height + padding * 2) * scale);
      const ink = mask.getContext("2d", { willReadFrequently: true });
      if (!ink) return;
      ink.scale(scale, scale);
      ink.font = style.fontStyle + " " + style.fontWeight + " " + size + "px " + style.fontFamily;
      ink.textBaseline = "alphabetic";
      ink.fillStyle = style.color;
      const metrics = ink.measureText(suffix.textContent);
      const ascent = metrics.actualBoundingBoxAscent || size * .85;
      const descent = metrics.actualBoundingBoxDescent || size * .15;
      const baseline = padding + (rect.height - ascent - descent) / 2 + ascent;
      const spacing = parseFloat(style.letterSpacing) || 0;
      let pen = padding;
      Array.from(suffix.textContent).forEach((character) => {
        ink.fillText(character, pen, baseline);
        pen += ink.measureText(character).width + spacing;
      });

      const pixels = ink.getImageData(0, 0, mask.width, mask.height).data;
      const centerX = rect.left + rect.width / 2;
      const centerY = rect.top + rect.height / 2;
      // One CSS-pixel sample keeps the original ink shape, then breaks into dust.
      for (let y = 1; y < mask.height; y += 2) {
        for (let x = 1; x < mask.width; x += 2) {
          const offset = (y * mask.width + x) * 4;
          const alpha = pixels[offset + 3] / 255;
          if (alpha < .28) continue;
          const px = rect.left + x / scale - padding;
          const py = rect.top + y / scale - padding;
          const localX = px - centerX;
          const localY = py - centerY;
          const angle = Math.atan2(localY, localX) + (Math.random() - .5) * 1.6;
          const speed = 75 + Math.random() * 165;
          const shade = Math.random() < .18 ? 1.23 : 1;
          const red = Math.min(255, Math.round(pixels[offset] * shade));
          const green = Math.min(255, Math.round(pixels[offset + 1] * shade));
          const blue = Math.min(255, Math.round(pixels[offset + 2] * shade));
          particles.push({
            x: px, y: py, centerX, centerY,
            vx: Math.cos(angle) * speed + 16,
            vy: Math.sin(angle) * speed - 24,
            drift: (Math.random() - .5) * 65,
            size: .85 + Math.random() * .95,
            alpha, color: "rgb(" + red + "," + green + "," + blue + ")",
            delay: 55 + visibleIndex * 26 + Math.random() * 90,
            life: .58 + Math.random() * .42
          });
        }
      }
      visibleIndex++;
    });

    if (!particles.length) return null;
    if (useButton) button.style.visibility = "hidden";
    canvas.dataset.particleCount = String(particles.length);
    document.body.appendChild(canvas);
    let frame;
    let started;
    let stopped = false;
    function stop() {
      if (stopped) return;
      stopped = true;
      window.cancelAnimationFrame(frame);
      window.removeEventListener("resize", complete);
      canvas.remove();
    }
    function complete() {
      stop();
      onComplete();
    }
    function draw(time) {
      if (stopped) return;
      if (started === undefined) started = time;
      const elapsed = time - started;
      const scrollOffset = initialScrollY - window.scrollY;
      context.clearRect(0, 0, width, height);
      let active = false;
      particles.forEach((particle) => {
        const age = (elapsed - particle.delay) / 1000;
        if (age > particle.life) return;
        active = true;
        let x, y, opacity, dotSize;
        if (age < 0) {
          const compression = 1 - .045 * Math.min(1, elapsed / 65);
          x = particle.centerX + (particle.x - particle.centerX) * compression;
          y = particle.centerY + (particle.y - particle.centerY) * compression;
          opacity = particle.alpha;
          dotSize = 1.05;
        } else {
          const progress = age / particle.life;
          const travel = (1 - Math.exp(-2.6 * age)) / 2.6;
          x = particle.x + particle.vx * travel + particle.drift * age * age;
          y = particle.y + particle.vy * travel + 40 * age * age;
          opacity = particle.alpha * Math.pow(1 - progress, .9);
          dotSize = particle.size * (1 - .78 * progress);
        }
        context.globalAlpha = opacity;
        context.fillStyle = particle.color;
        context.fillRect(x - dotSize / 2, y + scrollOffset - dotSize / 2, dotSize, dotSize);
      });
      if (active) frame = window.requestAnimationFrame(draw);
      else complete();
    }
    window.addEventListener("resize", complete, { once: true });
    frame = window.requestAnimationFrame(draw);
    return stop;
  }

  function completeReveal() {
    document.title = document.getElementById("letter-title").textContent;
    main.classList.remove("is-exploding");
    main.dataset.easterEgg = "opened";
    button.hidden = true;
    button.removeAttribute("aria-busy");
    document.getElementById("easter-egg-status").textContent = "彩蛋已打开。" + signature.textContent;
    signature.focus({ preventScroll: true });
  }

  function revealFriendship(suffixes) {
    suffixes.forEach((suffix) => suffix.remove());
    setFriendMessage();
    signature.dataset.signatureStage = "complete";
    completeReveal();
  }

  function setFriendMessage() {
    const message = signature.querySelector("#signature-message");
    if (message) message.textContent = window.LETTER_CONTENT.easterEggSignature.split("\n")[0];
    else signature.textContent = window.LETTER_CONTENT.easterEggSignature;
  }

  button.addEventListener("click", () => {
    if (opened) return;
    opened = true;
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    const suffixes = Array.from(main.querySelectorAll(".teacher-suffix"));
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reducedMotion) { revealFriendship(suffixes); return; }
    main.dataset.easterEgg = "exploding";
    signature.dataset.signatureStage = "waiting";
    let stopBurst;
    let titleTimer;
    let titlesFinished = false;
    let signatureFinished = false;
    const finishIfReady = () => {
      if (titlesFinished && signatureFinished) completeReveal();
    };
    const finishTitles = () => {
      if (titlesFinished) return;
      titlesFinished = true;
      clearTimeout(titleTimer);
      if (stopBurst) stopBurst();
      suffixes.forEach((suffix) => suffix.remove());
      document.title = document.getElementById("letter-title").textContent;
      main.classList.remove("is-exploding");
      if (!signatureFinished) main.dataset.easterEgg = "signing";
      setTimeout(beginSignature, 120);
    };
    const finishSignature = () => {
      signatureFinished = true;
      finishIfReady();
    };
    const beginSignature = () => {
      try {
        if (typeof window.animateLetterSignature === "function") {
          window.animateLetterSignature(signature, window.LETTER_CONTENT.easterEggSignature, finishSignature);
        } else {
          setFriendMessage();
          finishSignature();
        }
      } catch (_) {
        document.querySelectorAll(".signature-animation-layer").forEach((layer) => layer.remove());
        setFriendMessage();
        finishSignature();
      }
    };
    try { stopBurst = burstWords(suffixes, finishTitles); } catch (_) { /* Reveal also works without pixel sampling. */ }
    if (stopBurst) {
      main.classList.add("is-exploding");
      titleTimer = setTimeout(finishTitles, 1600);
    } else finishTitles();
  });
})();
