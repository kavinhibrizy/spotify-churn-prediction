function mountCohorts({ labels: L, rows: R }) {
  const base = R.filter((r) => r[5]).length / R.length;
  const F = { c: new Set(), p: new Set(), d: new Set() },
    I = { c: 0, p: 1, d: 2 },
    N = { c: "Market", p: "Plan", d: "Device" };
  let age = [0, 200],
    skip = 1;
  const amin = Math.min(...R.map((r) => r[3])),
    amax = Math.max(...R.map((r) => r[3]));
  const ok = (r, no = "") =>
    Object.keys(F).every((k) => no.includes(k) || !F[k].size || F[k].has(r[I[k]])) &&
    r[3] >= age[0] &&
    r[3] <= age[1] &&
    r[4] <= skip + 1e-9;
  function st(a) {
    const n = a.length,
      y = a.filter((r) => r[5]).length;
    if (!n) return { n, y };
    const p = y / n,
      z = 1.959964,
      q = 1 + (z * z) / n,
      c = (p + (z * z) / 2 / n) / q,
      h = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / 4 / n / n)) / q;
    return { n, y, p, l: c - h, u: c + h };
  }
  const pc = (x) => (100 * Math.max(0, Math.min(1, x))).toFixed(1) + "%";
  $("#chf").innerHTML =
    Object.keys(F)
      .map(
        (k) =>
          `<div class="chips"><b>${N[k]}</b>${L[k].map((v, i) => `<button data-k="${k}" data-i="${i}">${v}</button>`).join("")}</div>`,
      )
      .join("") +
    [
      ["a0", "Minimum age", amin, amax, 1, amin],
      ["a1", "Maximum age", amin, amax, 1, amax],
      ["sk", "Maximum skip rate", 0, 1, 0.01, 1],
    ]
      .map(
        ([id, t, a, b, s, v]) =>
          `<div class="chips"><label for="${id}">${t}</label><input type="range" id="${id}" min="${a}" max="${b}" step="${s}" value="${v}"><output id="${id}o" style="float:none">${v}</output></div>`,
      )
      .join("");
  let dimension = "p";
  controls.applyFilters = (pairs) => {
    $("#chr").click();
    for (const [label, value] of pairs) {
      const k = Object.keys(N).find((x) => N[x] === label);
      const index = L[k].indexOf(value);
      if (index >= 0) F[k].add(index);
    }
    dimension = Object.keys(N).find((k) => N[k] === pairs[0][0]);
    draw();
  };
  const facts = (t) =>
    t.n ? num(t.y) + " of " + num(t.n) + " churned (" + pc(t.p) + ")." : "No matching listeners.";
  const offset = (t) =>
    t.n
      ? ((t.p - base) * 100 > 0 ? "+" : "") +
        ((t.p - base) * 100).toFixed(2) +
        " pts vs all (" +
        pc(base) +
        ")."
      : "";
  const warn = (t) =>
    !t.n
      ? "An empty group has no observed rate."
      : t.n < 100 || t.y < 10 || t.n - t.y < 10
        ? "Small sample. No causal inference."
        : "Descriptive only. No causal inference.";
  $("#dims").innerHTML = ["p", "c", "d"]
    .map((k) => `<button data-dim="${k}">${N[k]}</button>`)
    .join("");
  function barView(s) {
    const pool = R.filter((r) => ok(r, dimension));
    const stats = L[dimension].map((v, i) => st(pool.filter((r) => r[I[dimension]] === i)));
    const cap = Math.min(1, Math.max(0.4, ...stats.map((t) => (t.n ? t.u * 1.1 : 0))));
    $("#dims")
      .querySelectorAll("button")
      .forEach((b) => b.setAttribute("aria-pressed", b.dataset.dim === dimension));
    $("#rates").innerHTML =
      stats
        .map((t, i) => {
          const v = L[dimension][i],
            lo = Math.max(0, t.l || 0),
            hi = Math.min(1, t.u || 0);
          const interval = t.n ? "95% interval " + pc(lo) + " to " + pc(hi) : "";
          const tip = v + " · " + facts(t) + " " + interval + " " + warn(t);
          return `<button class="rate" title="${tip}" aria-label="${tip}" aria-pressed="${F[dimension].has(i)}" data-bar="${i}"><span>${v}</span><i><b style="width:${(100 * (t.p || 0)) / cap}%"></b><s style="left:${(100 * base) / cap}%"></s>${t.n ? `<u style="left:${(100 * lo) / cap}%;width:${(100 * (hi - lo)) / cap}%"></u>` : ""}</i><em>${t.n ? pc(t.p) : "—"}</em></button>`;
        })
        .join("") +
      `<div class="ticks" style="margin:0 74px 0 84px"><span>0%</span><span>${pc(cap)}</span></div>`;
    const chosen =
      Object.keys(F)
        .flatMap((k) => Array.from(F[k], (i) => L[k][i]))
        .join(" · ") || "All " + N[dimension].toLowerCase() + "s";
    explain(
      $("#rateNote"),
      chosen + " · " + facts(s),
      s.n
        ? offset(s) + " 95% interval " + pc(s.l) + "–" + pc(s.u) + "."
        : "Try widening the age or skip range.",
      warn(s) + " Holdout results stay fixed.",
    );
  }

  function draw() {
    const prevFocus = root.getRootNode().activeElement?.dataset;

    root
      .querySelectorAll("#chf [data-k]")
      .forEach((b) => b.setAttribute("aria-pressed", F[b.dataset.k].has(+b.dataset.i)));
    const s = st(R.filter((r) => ok(r)));
    $("#chk").innerHTML = s.n
      ? `<div>Listeners<strong>${s.n.toLocaleString("en")}</strong></div><div>Churners<strong>${s.y.toLocaleString("en")}</strong></div><div>Churn rate<strong>${pc(s.p)}</strong>95% interval ${pc(s.l)} to ${pc(s.u)}</div><div>Versus all (${pc(base)})<strong>${s.p >= base ? "+" : ""}${(100 * (s.p - base)).toFixed(1)} pts</strong>${s.n < 100 || s.y < 10 || s.n - s.y < 10 ? "Small sample" : s.l > base ? "Interval above overall" : s.u < base ? "Interval below overall" : "Interval includes overall"}</div>`
      : "<div>No listeners match. Reset or widen the filters.</div>";
    barView(s);
    const pool = R.filter((r) => ok(r, "cp"));
    $("#chm").innerHTML =
      "<table><tr><th></th>" +
      L.p.map((v) => `<th>${v}</th>`).join("") +
      "</tr>" +
      L.c
        .map(
          (c, i) =>
            `<tr><th>${c}</th>` +
            L.p
              .map((p, j) => {
                const t = st(pool.filter((r) => r[0] == i && r[1] == j)),
                  small = t.n < 100 || t.y < 10 || t.n - t.y < 10,
                  cl = !t.n || t.y < 10 ? "" : t.l > base ? "hi" : t.u < base ? "lo" : "";
                return `<td><button style="background:rgba(30,215,96,${t.n ? Math.max(0, Math.min(0.55, (t.p - 0.17) * 2.75)) : 0})" aria-label="${c} ${p} ${facts(t)} ${warn(t)}" data-c="${i}" data-p="${j}" aria-pressed="${F.c.has(i) && F.p.has(j)}">${t.n ? (cl == "hi" ? "<sup>▲</sup>" : cl == "lo" ? "<sup>▼</sup>" : "") + pc(t.p) : "–"}<br><small>n=${t.n}</small></button></td>`;
              })
              .join("") +
            "</tr>",
        )
        .join("") +
      "</table>";
    const smallCells = Array.from($("#chm").querySelectorAll("button")).filter(
      (b) => +b.querySelector("small").textContent.slice(2) < 100,
    ).length;
    explain(
      $("#cellNote"),
      (F.c.size && F.p.size
        ? Array.from(F.c, (i) => L.c[i]).join(", ") +
          " × " +
          Array.from(F.p, (i) => L.p[i]).join(", ")
        : "Current selection") +
        " · " +
        facts(s),
      s.n
        ? offset(s) + " " + smallCells + " cells have fewer than 100 listeners."
        : "Widen the filters to see observations.",
      warn(s) + " Comparing many groups can produce chance differences.",
    );
    const key =
      prevFocus?.bar != null
        ? '[data-bar="' + prevFocus.bar + '"]'
        : prevFocus?.c != null
          ? '[data-c="' + prevFocus.c + '"][data-p="' + prevFocus.p + '"]'
          : null;
    if (key) $("#cohort").querySelector(key)?.focus({ preventScroll: true });
  }
  $("#cohort").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    const x = b.dataset;
    if (x.dim) {
      dimension = x.dim;
    } else if (x.bar != null) {
      const v = +x.bar,
        set = F[dimension],
        on = set.has(v) && set.size === 1;
      set.clear();
      if (!on) set.add(v);
    } else if (x.k) {
      const i = +x.i;
      F[x.k].has(i) ? F[x.k].delete(i) : F[x.k].add(i);
    } else if (x.c) {
      const c = +x.c,
        p = +x.p,
        on = b.getAttribute("aria-pressed") == "true";
      F.c.clear();
      F.p.clear();
      if (!on) {
        F.c.add(c);
        F.p.add(p);
      }
    } else if (b.id == "chr") {
      dimension = "p";
      Object.values(F).forEach((v) => v.clear());
      age = [0, 200];
      skip = 1;
      $("#a0").value = amin;
      $("#a1").value = amax;
      $("#sk").value = 1;
      ["a0", "a1", "sk"].forEach((i) => ($("#" + i + "o").textContent = $("#" + i).value));
    } else if (b.id == "chx") {
      const t =
          "country,plan,device,age,skip_rate,is_churned\n" +
          R.filter((r) => ok(r))
            .map((r) => [L.c[r[0]], L.p[r[1]], L.d[r[2]], r[3], r[4], r[5]].join())
            .join("\n"),
        a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([t], { type: "text/csv" }));
      a.download = "cohort.csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      return;
    }
    draw();
  });
  $("#chf").addEventListener("input", (e) => {
    const v = +e.target.value;
    if (e.target.id == "sk") skip = v;
    else {
      const lo = $("#a0"),
        hi = $("#a1");
      if (+lo.value > +hi.value) (e.target == lo ? hi : lo).value = v;
      age = [+lo.value, +hi.value];
      $("#a0o").textContent = lo.value;
      $("#a1o").textContent = hi.value;
    }
    $("#" + e.target.id + "o").textContent = e.target.value;
    draw();
  });
  draw();
}
