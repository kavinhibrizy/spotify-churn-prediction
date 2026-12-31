// Orthographic projection of five vinyl cylinders. Light stays fixed as the labels turn.
function turntable(canvas, onFold) {
  const ctx = canvas.getContext("2d");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  let tilt = 0.47,
    roll = -0.27,
    angle = 0,
    selected = 0,
    frame,
    drag;

  // Precompute the radial grooves and studio highlights once per material.
  function vinyl(green) {
    const image = document.createElement("canvas");
    image.width = image.height = 1024;
    const c = image.getContext("2d");
    c.translate(512, 512);
    c.beginPath();
    c.arc(0, 0, 510, 0, 2 * Math.PI);
    c.clip();
    const light = c.createConicGradient(0, 0, 0);
    const colors = green
      ? ["#03712d", "#19cf57", "#85f799", "#13bc47", "#04652a"]
      : ["#0a0a0a", "#303030", "#696969", "#282828", "#090909"];
    for (const [at, col] of [
      [0, 1],
      [0.06, 2],
      [0.09, 1],
      [0.17, 0],
      [0.25, 1],
      [0.31, 3],
      [0.39, 4],
      [0.47, 1],
      [0.53, 2],
      [0.59, 1],
      [0.67, 4],
      [0.78, 3],
      [0.86, 2],
      [0.93, 0],
      [1, 1],
    ]) {
      light.addColorStop(at, colors[col]);
    }
    c.fillStyle = light;
    c.fillRect(-512, -512, 1024, 1024);
    for (let r = 168; r <= 504; r += 3) {
      c.beginPath();
      c.arc(0, 0, r, 0, Math.PI * 2);
      c.lineWidth = 1.5;
      c.strokeStyle = r % 15 ? "rgba(0,0,0,.24)" : "rgba(0,0,0,.42)";
      c.stroke();
    }
    for (const r of [161, 169, 191, 265, 341, 412, 485, 500, 508]) {
      c.beginPath();
      c.arc(0, 0, r, 0, Math.PI * 2);
      c.lineWidth = r === 508 ? 5 : 2;
      c.strokeStyle = green ? "#a6ffb993" : "#ffffff47";
      c.stroke();
    }
    const label = c.createLinearGradient(-50, -150, 50, 150);
    label.addColorStop(0, "#272727");
    label.addColorStop(1, "#060606");
    c.beginPath();
    c.arc(0, 0, 158, 0, Math.PI * 2);
    c.fillStyle = label;
    c.fill();
    return image;
  }
  const materials = [vinyl(false), vinyl(true)];
  function draw() {
    const width = canvas.clientWidth,
      height = canvas.clientHeight;
    if (!width || !height) return;
    const scale = Math.min(3, window.devicePixelRatio * 1.5);
    if (
      canvas.width !== Math.round(width * scale) ||
      canvas.height !== Math.round(height * scale)
    ) {
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
    }
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const ratio = Math.hypot(Math.sin(roll), Math.cos(roll) * tilt);
    const radius = Math.min(
      width * 0.432,
      (height - (height > 235 ? 54 : 32)) / (2 * ratio + 0.48),
    );
    ctx.translate(width / 2, height * 0.45);
    ctx.scale(radius, radius);
    ctx.save();
    ctx.translate(0.04, ratio + 0.16);
    ctx.scale(1, 0.16);
    const shadow = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    shadow.addColorStop(0, "rgba(0,0,0,.88)");
    shadow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = shadow;
    ctx.fillRect(-1, -1, 2, 2);
    ctx.restore();
    ctx.rotate(roll);
    const depth = Math.sqrt(1 - tilt * tilt);
    for (let i = 4; i >= 0; i--) {
      ctx.save();
      const active = i === (selected || 1) - 1;
      const gap = selected && i >= selected - 1 && i > 0 ? 0.065 : 0;
      ctx.translate(active && i > 0 ? 0.075 : 0, ((i - 2) * 0.116 + gap) * depth);
      ctx.scale(1, tilt);
      const edge = ctx.createLinearGradient(-1, 0, 1, 0);
      const shades = active
        ? ["#09491a", "#1ba946", "#02280d", "#168a37", "#073716"]
        : ["#383838", "#555", "#060606", "#292929", "#050505"];
      shades.forEach((v, j) => edge.addColorStop(j / 4, v));
      ctx.fillStyle = edge;
      ctx.beginPath();
      ctx.arc(0, (0.042 * depth) / tilt, 1, 0, Math.PI * 2);
      ctx.fill();
      ctx.drawImage(materials[+active], -1, -1, 2, 2);
      // The pressing label rotates independently of the reflected light.
      ctx.rotate(angle + i * 0.28);
      ctx.fillStyle = "#1ed760";
      for (let j = 0; j < 5; j++) {
        const h = [0.07, 0.13, 0.18, 0.12, 0.07][j];
        ctx.beginPath();
        ctx.roundRect((j - 2) * 0.046 - 0.013, -0.116 - h / 2, 0.026, h, 0.013);
        ctx.fill();
      }
      ctx.save();
      ctx.scale(0.001, 0.001);
      ctx.font = '600 68px "DM Sans", sans-serif';
      ctx.textAlign = "center";
      ctx.fillStyle = "#eee";
      ctx.fillText(i === 0 && !selected ? "MEAN" : "FOLD  0" + (i + 1), 0, 165);
      ctx.restore();
      ctx.beginPath();
      ctx.arc(0, 0, 0.022, 0, Math.PI * 2);
      ctx.fillStyle = "#080808";
      ctx.fill();
      ctx.lineWidth = 0.005;
      ctx.strokeStyle = "#999";
      ctx.stroke();
      ctx.restore();
    }
  }
  function choose(fold) {
    selected = fold;
    canvas.setAttribute("aria-valuenow", String(fold));
    canvas.setAttribute("aria-valuetext", fold ? "Fold " + fold : "Mean of five folds");
    cancelAnimationFrame(frame);
    const start = angle,
      end = fold * 1.25664,
      time = performance.now();
    function animate(now) {
      const t = reduce.matches ? 1 : Math.min(1, (now - time) / 340);
      angle = start + (end - start) * (1 - (1 - t) ** 3);
      draw();
      if (t < 1) frame = requestAnimationFrame(animate);
    }
    animate(time);
  }
  canvas.onpointerdown = (e) => {
    canvas.setPointerCapture(e.pointerId);
    cancelAnimationFrame(frame);
    drag = { x: e.clientX, y: e.clientY, angle, tilt, roll, selected };
  };
  canvas.onpointermove = (e) => {
    if (!drag) return;
    const dx = (e.clientX - drag.x) / canvas.clientWidth;
    const dy = (e.clientY - drag.y) / canvas.clientHeight;
    angle = drag.angle + dx * 6.28;
    roll = Math.max(-0.6, Math.min(0.55, drag.roll + dx * 0.7));
    tilt = Math.max(0.26, Math.min(0.8, drag.tilt + dy));
    const step = Math.round(dx * 8);
    const index = (((drag.selected + step) % 6) + 6) % 6;
    if (index !== selected) {
      onFold(index);
      cancelAnimationFrame(frame);
    }
    draw();
  };
  canvas.onpointercancel = () => {
    drag = null;
  };
  canvas.onpointerup = (e) => {
    if (drag && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 4) onFold((selected + 1) % 6);
    drag = null;
  };
  canvas.onkeydown = (e) => {
    const keys = {
      ArrowLeft: -1,
      ArrowDown: -1,
      ArrowRight: 1,
      ArrowUp: 1,
      Home: -selected,
      End: 5 - selected,
    };
    if (Object.hasOwn(keys, e.key)) {
      e.preventDefault();
      onFold((selected + keys[e.key] + 6) % 6);
    }
  };
  const observer = new ResizeObserver(draw);
  observer.observe(canvas);
  return {
    choose,
    close() {
      observer.disconnect();
      cancelAnimationFrame(frame);
    },
  };
}

function mountDeck({ parentElement, data }) {
  const find = (selector) => parentElement.querySelector(selector);
  const key = "churn-deck-" + data.digest;
  const tracks = data.tracks;
  let track = 1,
    fold = 0,
    timer = null;
  try {
    const saved = JSON.parse(sessionStorage.getItem(key));
    if (saved && tracks[saved[0]] && Number.isInteger(saved[1]) && saved[1] >= 0 && saved[1] <= 5)
      [track, fold] = saved;
  } catch {
    /* Storage is optional. */
  }
  function stop() {
    clearTimeout(timer);
    timer = null;
    find(".play").classList.remove("playing");
    find(".play span").textContent = "Play folds";
    find(".play").setAttribute("aria-label", "Play folds");
  }
  function seek(f) {
    stop();
    fold = f;
    paint();
  }
  const discs = turntable(find("canvas"), seek);
  const steps = Array.from({ length: 6 }, (_, n) => {
    const button = document.createElement("button");
    button.textContent = n || "Mean";
    button.setAttribute("aria-label", n ? "Fold " + n : "Five-fold mean");
    button.onclick = () => seek(n);
    return button;
  });
  find(".steps").replaceChildren(...steps);
  const rows = tracks.map((run, i) => {
    const button = document.createElement("button");
    button.className = "row" + (run.validity === "Invalid" ? " invalid" : "");
    button.innerHTML =
      '<span class="rank"><span></span><svg viewBox="0 0 20 20"><path d="M1 8h3v9H1zm5-5h3v14H6zm5 4h3v10h-3zm5-2h3v12h-3z"/></svg></span><span class="title"><span></span><small></small></span><span class="rail"><span class="fill"></span></span><span class="score"></span>';
    button.querySelector(".rank span").textContent = String(i + 1).padStart(2, "0");
    button.querySelector(".title span").textContent = run.name;
    button.querySelector("small").textContent = run.validity;
    button.querySelector(".fill").style.width = 100 * run.mean + "%";
    button.querySelector(".score").textContent = run.mean.toFixed(4);
    button.onclick = () => {
      track = i;
      seek(0);
    };
    return button;
  });
  find(".queue").replaceChildren(...rows);
  function paint() {
    const run = tracks[track],
      sample = run.validation[fold - 1];
    find(".deck").classList.toggle("invalid", run.validity === "Invalid");
    find(".status").textContent = run.validity + " protocol";
    find(".track-title").textContent = run.title;
    find(".story").textContent = run.story;
    find(".value").textContent = (fold ? run.folds[fold - 1] : run.mean).toFixed(4);
    find(".unit").textContent = fold ? "Fold " + fold + " AUC" : "Mean ROC-AUC";
    const all = run.validation.reduce((n, r) => n + r.rows, 0);
    find(".counts").textContent = sample
      ? sample.rows.toLocaleString("en-US") +
        " rows · " +
        sample.positives.toLocaleString("en-US") +
        " positives"
      : "5 folds · " + all.toLocaleString("en-US") + " rows";
    rows.forEach((b, i) => b.setAttribute("aria-pressed", String(i === track)));
    steps.forEach((b, i) => b.setAttribute("aria-pressed", String(i === fold)));
    discs.choose(fold);
    controls.syncFold(tracks, track, fold);
    try {
      sessionStorage.setItem(key, JSON.stringify([track, fold]));
    } catch {}
  }
  function advance() {
    if (fold === 5) {
      stop();
      return;
    }
    fold++;
    paint();
    timer = setTimeout(advance, 2200);
  }
  find(".play").onclick = () => {
    if (timer) {
      stop();
      return;
    }
    if (fold === 5) fold = 0;
    find(".play").classList.add("playing");
    find(".play span").textContent = "Pause";
    find(".play").setAttribute("aria-label", "Pause folds");
    advance();
  };
  find(".next").onclick = () => seek((fold + 1) % 6);
  find(".prev").onclick = () => seek((fold + 5) % 6);
  controls.chooseFold = (t, f = 0) => {
    track = t;
    seek(f);
  };
  controls.stopDeck = stop;
  stop();
  paint();
  return () => {
    clearTimeout(timer);
    discs.close();
  };
}
