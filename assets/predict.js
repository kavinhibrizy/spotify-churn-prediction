// Rates come from aggregate predictions computed by leakage_audit.py.
// Model fitting, scoring and access to the outcome labels happen offline.
function mountPrediction({ models, prior }) {
  const names = Object.keys(models),
    methods = [...names, "Training prior"];
  const size = $("#size"),
    share = $("#share"),
    dimension = $("#predictDimension"),
    segment = $("#segment");
  let active = names[0],
    selected = "Free",
    inspected = active;
  const groups = (name) => models[name].groups[dimension.value];
  const isAds = () => dimension.value === "Free · ads/week";
  const isBand = () => dimension.value === "Score bands";
  const label = () => (isAds() ? selected + " ads/week" : selected);
  const decimal = (n) => Number(n).toFixed(2);
  const rate = (n) => decimal(100 * n) + "%";
  const small = (row) => row.n < 100 || row.actual < 10 || row.n - row.actual < 10;
  const dataRow = (name) => groups(name)[selected];

  function project(name) {
    if (name === "Training prior") return prior;
    const rows = Object.entries(groups(name)),
      row = dataRow(name);
    const rest = rows.filter(([key]) => key !== selected).map(([, r]) => r);
    const remaining = rest.reduce((t, r) => t + r.n, 0);
    const others = rest.reduce((t, r) => t + r.expected, 0);
    const weight = +share.value / 100;
    return (weight * row.expected) / row.n + ((1 - weight) * others) / remaining;
  }

  function choose(name) {
    inspected = name;
    if (name !== methods[2]) active = name;
    showGroups();
  }

  for (const item of Object.keys(models[active].groups)) {
    dimension.add(new Option(item, item));
  }
  for (const name of names) {
    const b = document.createElement("button");
    b.textContent = name;
    b.onclick = () => choose(name);
    $("#pickModel").append(b);
  }
  for (const method of methods) {
    const button = document.createElement("button");
    button.innerHTML = "<span></span><i><b></b></i><em></em>";
    button.firstElementChild.textContent = method;
    button.onclick = () => choose(method);
    $("#mixCompare").append(button);
  }
  function update() {
    const n = +size.value,
      w = +share.value,
      row = dataRow(active),
      predict = project(inspected);
    const count = Math.round(n * predict);
    $("#populationLabel").textContent = inspected + " · " + rate(predict);
    $("#expectedCount").textContent = num(count) + " expected to churn";
    $("#otherCount").textContent = num(n - count) + " expected to stay";
    $("#sizeValue").textContent = num(n);
    $("#shareValue").textContent = w + "%";
    $("#selectedLabel").textContent = label() + " share";
    $("#mixDescription").textContent =
      `${w}% ${label()} · ${100 - w}% other ${isAds() ? "Free users" : isBand() ? "score bands" : "groups"} at their original mix. Bars span 0–100%.`;
    all("#mixCompare button").forEach((el, i) => {
      const value = project(methods[i]);
      el.setAttribute("aria-pressed", methods[i] === inspected);
      el.querySelector("b").style.width = 100 * value + "%";
      el.querySelector("em").textContent = rate(value);
      el.title = methods[i] + " · " + num(Math.round(n * value)) + " of " + num(n);
    });
    const delta = count - Math.round(n * prior);
    const metric = models[active];
    const warning = small(row) && w > 0 ? "Small selected sample. " : "";
    explain(
      $("#scenarioNote"),
      `${inspected} estimates ${num(count)} of ${num(n)} listeners (${rate(predict)}).`,
      inspected === methods[2]
        ? `This benchmark always uses ${rate(prior)} from the training set.`
        : `${delta === 0 ? "Same rounded count as" : num(Math.abs(delta)) + (delta < 0 ? " fewer than" : " more than")} the training prior. Full holdout AUC ${metric.auc.toFixed(4)}.`,
      warning + "This mix is hypothetical. No time horizon or individual targeting is supported.",
    );
  }
  segment.onchange = () => {
    selected = segment.value;
    inspected = active;
    showGroups();
  };
  function showGroups() {
    const options = Object.keys(groups(active));
    if (Array.from(segment.options, (o) => o.value).join("|") !== options.join("|")) {
      segment.replaceChildren(...options.map((label) => new Option(label, label)));
    }
    segment.value = selected;

    const rows = groups(active),
      keys = Object.keys(rows),
      m = models[active];
    const cap = Math.min(
      1,
      Math.max(
        0.4,
        ...Object.values(rows).map((r) => Math.max(r.interval[1], r.expected / r.n) * 1.1),
      ),
    );
    const pct = (x) => (100 * x) / cap + "%";
    all("#pickModel button").forEach((el) =>
      el.setAttribute("aria-pressed", el.textContent === active),
    );
    const area = $("#predGroups");
    if (area.childElementCount !== keys.length) {
      area.replaceChildren(...keys.map(() => document.createElement("button")));
    }
    Array.from(area.children).forEach((button, i) => {
      const key = keys[i],
        r = rows[key],
        [lo, hi] = r.interval;
      const description = `${key} · ${rate(r.expected / r.n)} predicted · ${rate(r.actual / r.n)} observed · ${num(r.n)} listeners`;
      button.title = description;
      button.setAttribute("aria-label", description);
      button.setAttribute("aria-pressed", selected === key);
      button.innerHTML = `<span></span><i><b style="width:${pct(r.expected / r.n)}"></b><u style="left:${pct(lo)};width:${pct(hi - lo)}"></u><s style="left:${pct(r.actual / r.n)}"></s></i><em>${percent(r.actual / r.n)}</em>`;
      button.firstElementChild.textContent = key + " · " + num(r.n);
      button.onclick = () => {
        selected = key;
        inspected = active;
        showGroups();
      };
    });
    $("#predMid").textContent = percent(cap / 2);
    $("#predMax").textContent = percent(cap);
    const t = m.total,
      row = rows[selected],
      gap = (100 * (row.expected - row.actual)) / row.n;
    $("#sampleNote").textContent =
      `${active} · ${num(t.n)} reused holdout rows · ${decimal(t.expected)} expected vs ${t.actual} observed. Brier loss ${m.brier.toFixed(4)}. ` +
      (isBand()
        ? "Bands run from low to high score. Membership differs by model."
        : isAds()
          ? "Only Free listeners are grouped by weekly ads."
          : "Select a row to change the simulated mix.");
    explain(
      $("#calNote"),
      `${label()} · ${decimal(row.expected)} predicted vs ${row.actual} observed among ${row.n}.`,
      `${rate(row.expected / row.n)} vs ${rate(row.actual / row.n)} (${gap >= 0 ? "+" : ""}${decimal(gap)} pts). Observed interval ${rate(row.interval[0])}–${rate(row.interval[1])}.`,
      (small(row) ? "Small sample. " : "") +
        (isAds()
          ? "Ad exposure does not establish causation."
          : "Matching totals does not prove ranking skill."),
    );
    update();
  }
  dimension.onchange = () => {
    selected = Object.keys(groups(active))[0];
    inspected = active;
    showGroups();
  };
  $("#resetPrediction").onclick = () => {
    dimension.value = "Plan";
    size.value = 1000;
    share.value = 100;
    selected = "Free";
    choose(names[0]);
  };
  size.oninput = share.oninput = update;
  $("#openThreshold").onclick = () => {
    controls.openThreshold();
    openView("science");
  };
  $("#downloadScenario").onclick = () => {
    const csv = [
      [
        "method",
        "dimension",
        "segment",
        "share",
        "simulated_listeners",
        "expected_rate",
        "expected_churn",
        "observed_segment_n",
        "observed_segment_churn",
        "holdout_auc",
        "holdout_brier",
        "scope",
      ],
    ];
    for (const name of methods) {
      const row = models[name] && dataRow(name);
      csv.push([
        name,
        dimension.value,
        selected,
        +share.value / 100,
        +size.value,
        project(name),
        project(name) * size.value,
        row?.n ?? "",
        row?.actual ?? "",
        models[name]?.auc ?? "",
        models[name]?.brier ?? "",
        "Hypothetical mix using reused holdout or training prior",
      ]);
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob(
        [
          csv
            .map((r) => r.map((v) => '"' + String(v).replaceAll('"', '""') + '"').join(","))
            .join("\r\n"),
        ],
        { type: "text/csv;charset=utf-8" },
      ),
    );
    link.download = "churn_scenario.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  showGroups();
}
