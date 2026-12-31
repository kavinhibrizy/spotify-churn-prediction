export default function mountStudy({ parentElement, data }) {
  const root = parentElement.querySelector(".study");
  const controls = {};
  const { metrics, groups, scores } = data.evidence;
  const { presets, prevalence } = data.costs;
  const $ = (q) => root.querySelector(q),
    all = (q) => [...root.querySelectorAll(q)];
  const num = (n) => n.toLocaleString("en-US"),
    percent = (v) => (100 * v).toFixed(1) + "%",
    diff = (v) => (v > 0 ? "+" : "") + v.toFixed(4);
  function explain(el, ...lines) {
    el.replaceChildren(
      ...lines.map((v, i) => {
        const d = document.createElement("div"),
          b = document.createElement("b");
        b.textContent = ["What you see", "What it means", "What not to conclude"][i];
        d.append(b, v);
        return d;
      }),
    );
  }
  function action(el, run) {
    el.tabIndex = 0;
    el.setAttribute("role", "button");
    el.onclick = run;
    el.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        el.click();
      }
    };
  }
  function go(name) {
    if (name !== "leak") controls.stopDeck?.();
    all("nav button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === name));
    all("main>section").forEach((s) => (s.hidden = s.id !== name));
    root.scrollIntoView({ block: "start" });
  }
  all("nav button").forEach((b) => (b.onclick = () => go(b.dataset.id)));
  function openView(name) {
    const b = $('nav [data-id="' + name + '"]');
    b.click();
    b.focus({ preventScroll: true });
  }
  function mini(id, rows, max, mark, foot) {
    const step = 120 / rows.length;
    $(id + " .mini").innerHTML =
      `<svg viewBox="0 0 310 163" role="img" aria-label="${rows.map((r) => r.slice(0, 2).join(" ")).join(", ")}" font-family="inherit" fill="#eee" font-size="14">
  ${rows.map(([key, val, color], i) => `<g transform="translate(0 ${step * i + 4})"><text y="13">${key}</text><text x="309" y="13" text-anchor="end" font-weight="600">${val}</text><rect y="21" width="310" height="10" rx="5" fill="#393939"/><rect y="21" width="${(310 * val) / max}" height="10" rx="5" fill="${color}"/></g>`).join("")}
  ${mark == null ? "" : rows.map((_, i) => `<path d="M${(mark / max) * 310} ${step * i + 21}v18" stroke="white" stroke-width="2"/>`).join("")}
  <text y="154" fill="#bbb">${foot}</text></svg>`;
  }
  const green = "#1ed760",
    blue = "#a3adff",
    coral = "#ffad96";
  $("#rowCount").textContent = num(data.cohort.rows.length);
  $("#foldData").innerHTML = data.leakage.folds;
  $("#protocolChart").innerHTML = data.leakage.chart;
  $("#holdoutTable").innerHTML = data.evidence.summary;
  $("#prev").defaultValue = prevalence;
  $("#form").onsubmit = (e) => e.preventDefault();
  const auc = scores[0];
  mini(
    "#quality",
    [
      ["Model AUC", auc.v, green],
      ["Chance", auc.base, blue],
    ],
    1,
    0.5,
    "ROC-AUC  ·  0 to 1",
  );
  function verdict(s) {
    return s.lo > 0
      ? "Interval favors the model."
      : s.hi < 0
        ? "Interval favors the baseline."
        : "The interval includes zero improvement.";
  }
  explain(
    $("#qualityNote"),
    `AUC ${auc.v} against ${auc.base} for chance.`,
    `The model ranks near chance. ${verdict(auc)}`,
    "These scores do not support targeting individuals.",
  );
  $("#quality").onclick = () => {
    selectScore(0);
    openView("evidence");
  };
  $("#scores").innerHTML = scores
    .map(
      (s) =>
        `<button><strong>${s.name} · ${s.better} is better</strong>${[s.v, s.base].map((x, i) => `<span>${i ? "Baseline" : "Model"}</span><i><b style="width:${100 * x}%"></b></i><em>${x}</em>`).join("")}</button>`,
    )
    .join("");
  function selectScore(i) {
    const s = scores[i];
    all("#scores button,#metric button").forEach((b, n) =>
      b.setAttribute("aria-pressed", n % 3 === i),
    );
    $("#interval").innerHTML = metrics[s.name];
    const tip = $("#interval .tip").textContent;
    const ref = i === 0 ? 0.5 : 0;
    const [low, high] = s.bounds;
    const note = high < ref ? "lies below" : low > ref ? "lies above" : "includes";
    explain(
      $("#scoreNote"),
      `${s.name} · ${s.v} model vs ${s.base} baseline.`,
      `${s.better} is better. Improvement ${diff(s.d)}. ${verdict(s)}`,
      "The reused holdout cannot establish future performance.",
    );
    function inspect(active) {
      $("#interval .point").classList.toggle("active", active);
      $("#interval").setAttribute("aria-pressed", active);
      explain(
        $("#intervalNote"),
        `${active ? tip.split(" · ")[0] : $("#interval h3").textContent + " " + $("#interval strong").textContent} · 95% interval [${low.toFixed(4)}, ${high.toFixed(4)}].`,
        `The interval ${note} ${i ? "zero improvement" : "chance (0.50)"}.`,
        "The interval covers test-row resampling for one fit, excluding retraining uncertainty.",
      );
    }
    $("#interval .point").removeAttribute("tabindex");
    $("#interval").setAttribute("aria-label", "Inspect exact " + tip);
    action($("#interval"), () => inspect($("#interval").getAttribute("aria-pressed") !== "true"));
    inspect(false);
  }
  scores.forEach((s, i) => {
    const b = document.createElement("button");
    b.textContent = s.name;
    $("#metric").append(b);
    b.onclick = all("#scores button")[i].onclick = () => selectScore(i);
  });
  selectScore(0);
  function fill(id, options) {
    $(id).replaceChildren(...Object.keys(options).map((i) => new Option(i, i)));
  }
  fill("#group", groups);
  $("#within").onchange = () => {
    const host = $("#cohorts");
    host.innerHTML = groups[$("#group").value][$("#within").value];
    const a = all("#cohorts .group-row"),
      rows = all("#cohorts tbody tr");
    const total = rows.reduce((n, r) => n + Number(r.cells[2].textContent.replaceAll(",", "")), 0);
    a.forEach((el, i) => {
      const [group, n, size, rate, low, hi] = Array.from(rows[i].cells, (c) => c.textContent);
      const count = Number(size.replaceAll(",", ""));
      action(el, () => {
        a.forEach((b, j) => {
          b.classList.toggle("active", i === j);
          b.setAttribute("aria-pressed", j === i);
          rows[j].style.background = j === i ? "#303030" : "";
        });
        $("#inspectGroup").onclick = () => {
          const within = $("#within").value;
          controls.applyFilters([
            [$("#group").value, el.firstElementChild.textContent],
            ...(within === "All listeners" ? [] : [within.split(" · ")]),
          ]);
          openView("cohort");
        };
        explain(
          $("#groupNote"),
          `${group} · ${n} of ${size} churned (${rate}).`,
          `95% interval ${low}–${hi}. The current filter covers ${num(total)} listeners.`,
          (count < 100 || +n < 10 || count - n < 10 ? "Small sample. " : "") +
            "Descriptive only. Holdout results stay fixed.",
        );
      });
    });
    if (a.length) a[0].click();
  };
  $("#group").onchange = () => {
    fill("#within", groups[$("#group").value]);
    $("#within").onchange();
  };
  $("#group").onchange();
  $("#resetEvidence").onclick = () => {
    selectScore(0);
    $("#group").selectedIndex = 0;
    $("#group").onchange();
  };
  let initLeak = false;
  controls.syncFold = (tracks, t, f) => {
    const run = tracks[t],
      bad = run.validity === "Invalid",
      high = tracks.findIndex((r) => r.validity === "Invalid");
    if (!initLeak) {
      mini(
        "#why",
        tracks.map((r, j) => [
          r.name + " · " + r.validity,
          r.mean.toFixed(4),
          j === high ? coral : green,
        ]),
        1,
        0.5,
        "Five-fold mean AUC  ·  white mark = 0.50",
      );
      explain(
        $("#whyNote"),
        `Before CV · ${tracks[high].mean.toFixed(4)} AUC, Invalid. Inside fold · ${tracks[1].mean.toFixed(4)}.`,
        "Sampling before splitting lets folds share source records.",
        "Synthetic validation rows change the population. This is not a performance gain.",
      );
      $("#why").onclick = () => {
        controls.chooseFold(high, 0);
        openView("leak");
      };
      all(".protocol").forEach((el, i) => {
        const label = el.querySelector(".protocol-name");
        const select = () => controls.chooseFold(i, 0);
        action(label, select);
        el.onclick = (e) => {
          if (e.target === el || e.target.matches(".marks")) select();
        };
        const mean = el.querySelector(".mean");
        mean.setAttribute("aria-label", label.textContent + " mean " + tracks[i].mean.toFixed(4));
        action(mean, select);
        el.querySelectorAll(".fold").forEach((dot, j) =>
          action(dot, () => controls.chooseFold(i, j + 1)),
        );
      });
      initLeak = true;
    }
    const out = f ? run.folds[f - 1] : run.mean;
    const ct = f
      ? run.validation[f - 1]
      : run.validation.reduce(
          (x, y) => ({ rows: x.rows + y.rows, positives: x.positives + y.positives }),
          { rows: 0, positives: 0 },
        );
    all(".protocol").forEach((el, i) => {
      el.classList.toggle("chosen", t === i);
      el.querySelector(".protocol-name").setAttribute("aria-pressed", t === i);
      const points = [el.querySelector(".mean"), ...el.querySelectorAll(".fold")];
      points.forEach((dot, n) => {
        dot.classList.toggle("chosen", i === t && n === f);
        dot.setAttribute("aria-pressed", i === t && n === f);
      });
    });
    const title =
      run.name +
      " · " +
      run.validity +
      " · " +
      (f ? "Fold " + f : "Mean") +
      " AUC " +
      out.toFixed(4);
    explain(
      $("#leakNote"),
      title,
      bad
        ? "Synthetic data was created before the split. Training and validation can share sources."
        : `The score is ${Math.abs(out - 0.5).toFixed(4)} ${out < 0.5 ? "below" : "above"} chance on original validation rows.`,
      bad
        ? "Invalid for performance claims. The validation mix changed too."
        : "Fold variation cannot establish an advantage on new users.",
    );
    explain(
      $("#deckNote"),
      title,
      `${num(ct.positives)} positives among ${num(ct.rows)} ${bad ? "resampled" : "original"} validation rows.`,
      bad
        ? "These fold numbers cannot be paired with valid folds."
        : "This is development cross-validation, separate from the holdout.",
    );
    const order = bad
      ? ["Fit preprocessing", "Create synthetic rows", "Split into folds", "Score balanced folds"]
      : [
          "Split into folds",
          "Fit preprocessing on train",
          t ? "Sample training rows only" : "Keep original balance",
          "Score original validation rows",
        ];
    $("#steps").innerHTML =
      `<h3>${run.name} · <span class="${bad ? "invalid" : "valid"}">${run.validity}</span></h3><ol class="flow">${order.map((v, i) => `<li class="${v.startsWith("Split") ? "split " + (bad ? "invalid" : "valid") : ""}"><small>${i + 1}</small>${v}</li>`).join("")}</ol>`;
  };
  $("#resetLeak").onclick = () => controls.chooseFold(1);
  const [p, q, m, u] = all("#form input");
  const names = ["Nobody", "Random", "Everybody"],
    colors = [blue, green, coral];
  let focusLine = 1;
  $("#policyKeys").innerHTML = names
    .map((n, i) => `<button>${["┄", "━", "┈"][i]} ${n}</button>`)
    .join("");
  const surface = $("#surface");
  function calculate() {
    all("#form output").forEach((o, i) => (o.textContent = [q.value + "%", m.value, u.value][i]));
    if (!p.checkValidity()) {
      $("#policy").hidden = true;
      $("#price").disabled = true;
      $("#price .mini").textContent = "Enter a prevalence from 0 to 1 in Costs.";
      explain(
        $("#priceNote"),
        "Missing or invalid prevalence.",
        "Costs require a probability from zero to one.",
        "No comparison is available.",
      );
      return;
    }
    $("#policy").hidden = false;
    $("#price").disabled = false;
    const a = p.value * m.value,
      c = (1 - p.value) * u.value,
      x = +q.value,
      b = a * (1 - x / 100) + (c * x) / 100,
      vals = [a, b, c];
    const winners = names.filter((_, i) => Math.abs(vals[i] - Math.min(...vals)) <= 1e-12);
    const decision =
      (winners.length > 1 ? "Tied for lowest cost · " : "Lowest cost · ") +
      winners.join(" / ") +
      " at " +
      Math.min(...vals).toFixed(3) +
      " per listener.";
    $("#winner").textContent = decision;
    $("#policy tbody").innerHTML = vals
      .map(
        (v, i) =>
          `<tr style="background:${focusLine === i ? "#272727" : "transparent"}"><td data-label="Policy">${["Contact nobody", "Random contact", "Contact everyone"][i]}</td><td data-label="Cost per user">${v.toFixed(3)}</td></tr>`,
      )
      .join("");
    const ceiling = Math.max(a, c) * 1.15 || 1;
    const W = Math.max(242, surface.clientWidth || 600),
      width = W - 61,
      X = (n) => 44 + (width * n) / 100,
      Y = (n) => 188 - (170 * n) / ceiling;
    const text = (x, y, t, align = "middle") =>
      `<text x="${x}" y="${y}" text-anchor="${align}" fill="#cfcfcf" font-size="12">${t}</text>`;
    const lines = [0, 1, 2].filter((i) => i !== focusLine).concat(focusLine);
    surface.innerHTML = `<svg width="100%" height="222" viewBox="0 0 ${W} 222" aria-hidden="true">
 ${[0, 0.25, 0.5, 0.75, 1].map((z) => `<path d="M44 ${Y(z * ceiling)}h${width}" stroke="#454545"/>` + text(36, Y(z * ceiling) + 4, (z * ceiling).toFixed(2), "end") + text(X(z * 100), 212, z * 100 + "%")).join("")}
 <path d="M${X(x)} 12V188" stroke="#ddd" stroke-dasharray="4 4"/>
 ${lines.map((i) => `<path d="M44 ${Y(i === 2 ? c : a)}L${X(100)} ${Y(i ? c : a)}" fill="none" stroke="${colors[i]}" stroke-width="${i === focusLine ? 4 : 2.5}" stroke-dasharray="${["10 6", "none", "2 5"][i]}"/>`).join("")}
 ${lines.map((i) => `<g transform="translate(${X(x)} ${Y(vals[i])})" stroke="${i === focusLine ? "white" : "#151515"}" stroke-width="2" fill="${colors[i]}">${['<rect x="-5" y="-5" width="10" height="10"/>', '<circle r="6"/>', '<path d="M0 -7L7 0 0 7 -7 0Z"/>'][i]}</g>`).join("")}</svg>`;
    surface.setAttribute("aria-valuenow", x);
    surface.setAttribute("aria-valuetext", x + "% random coverage. " + decision);
    all("#policyKeys button").forEach((el, i) => {
      el.setAttribute("aria-pressed", i === focusLine);
      el.onclick = () => {
        focusLine = i;
        calculate();
      };
    });
    mini(
      "#price",
      names.map((n, i) => [i === 1 ? n + " · " + x + "%" : n, vals[i].toFixed(3), colors[i]]),
      ceiling,
      null,
      "Hypothetical cost per listener",
    );
    explain(
      $("#priceNote"),
      `Random coverage ${x}% · prevalence ${percent(+p.value)}.`,
      decision,
      "These costs are hypothetical. They measure no retention effect.",
    );
    explain(
      $("#costNote"),
      `${names[focusLine]} · ${vals[focusLine].toFixed(3)} per listener. Random coverage ${x}%.`,
      decision,
      "These assumptions cannot establish ROI or uplift.",
    );
  }
  function slide(e, select = false) {
    const r = surface.getBoundingClientRect();
    const z = Math.max(0, Math.min(1, (e.clientX - r.left - 44) / (r.width - 61)));
    if (select) {
      const a = p.value * m.value,
        c = (1 - p.value) * u.value,
        top = Math.max(a, c) * 1.15 || 1;
      const distance = [a, a * (1 - z) + c * z, c].map((v) =>
        Math.abs(188 - (170 * v) / top - e.clientY + r.top),
      );
      focusLine = Math.min(...distance) < 14 ? distance.indexOf(Math.min(...distance)) : 1;
    }
    q.value = Math.round(z * 20) * 5;
    calculate();
  }
  surface.onpointerdown = (e) => {
    surface.setPointerCapture(e.pointerId);
    slide(e, true);
  };
  surface.onpointermove = (e) => {
    if (surface.hasPointerCapture(e.pointerId)) slide(e);
  };
  surface.onkeydown = (e) => {
    const k = { ArrowLeft: -5, ArrowRight: 5, ArrowUp: 5, ArrowDown: -5, End: 100, Home: -100 };
    if (Object.hasOwn(k, e.key)) {
      e.preventDefault();
      q.value = +q.value + k[e.key];
      calculate();
    }
  };
  for (const [name, values] of Object.entries(presets)) {
    const btn = document.createElement("button");
    btn.textContent = name;
    btn.onclick = () => {
      [m.value, u.value] = values;
      calculate();
    };
    $("#presets").append(btn);
  }
  $("#form").oninput = () => {
    if (!p.checkValidity()) p.reportValidity();
    calculate();
  };
  $("#reset").onclick = () => {
    $("#form").reset();
    focusLine = 1;
    calculate();
  };
  $("#price").onclick = () => {
    openView("costs");
    calculate();
  };
  const resize = new ResizeObserver(() => {
    if (surface.clientWidth) calculate();
  });
  resize.observe(surface);
  calculate();
  $("#resetAll").onclick = () => {
    for (const id of ["resetLeak", "resetEvidence", "reset", "chr", "resetPrediction"])
      $("#" + id).click();
    controls.resetExplorer();
    controls.defaultPage();
    go("home");
  };

  function panel(id) {
    const host = $(id + "Host");
    const shadow = host.shadowRoot || host.attachShadow({ mode: "open" });
    shadow.innerHTML = data.panels[id.slice(1)];
    return shadow;
  }
  mountCohorts(data.cohort);
  mountPrediction(data.predictions);
  mountExplore({ parentElement: panel("#explore"), data: data.explore });
  const disposeDeck = mountDeck({ parentElement: panel("#deck"), data: data.leakage.deck });
  return () => {
    resize.disconnect();
    disposeDeck();
  };
  // Panel functions share this component's scope only.
  /* PANELS */
}
