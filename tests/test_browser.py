"""Exercise real Streamlit controls, downloads and responsive layout in Chromium."""

import csv
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def server():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "app.py",
            "--server.headless=true",
            "--server.address=127.0.0.1",
            f"--server.port={port}",
            "--browser.gatherUsageStats=false",
            "--server.fileWatcherType=none",
        ],
        cwd=ROOT,
    )
    try:
        for _ in range(150):
            if process.poll() is not None:
                pytest.fail("Streamlit stopped during startup")
            try:
                with urlopen(url + "/_stcore/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("Streamlit did not become ready")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            yield url, browser
            browser.close()
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.parametrize("w", [390, 1440])
def test_linked_study(server, w):
    url, browser = server
    p = browser.new_page(
        viewport={"width": w, "height": 844 if w == 390 else 900},
        reduced_motion="reduce",
    )
    errors = []
    p.on(
        "console",
        lambda msg: errors.append(msg.text[:160]) if msg.type == "error" else None,
    )
    p.on("pageerror", lambda err: errors.append(err.stack[:300]))
    p.set_default_timeout(10000)
    p.goto(url)
    l = p.locator
    l("#why svg").wait_for(timeout=20000)
    assert l("#home").is_visible()
    p.evaluate("document.fonts.ready")

    def fits():
        assert not errors, errors
        assert l(".stMain").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        assert l(".study").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        assert l(".analysis").evaluate_all(
            "els=>els.filter(e=>e.offsetHeight).every(e=>e.children.length===3&&e.scrollWidth<=e.clientWidth+1)"
        )

    def click(q, i=0):
        l(q).nth(i).click()
        fits()

    def nav(name):
        click(f'[data-id="{name}"]')

    def text(q):
        return l(q).first.inner_text()

    def key(q, k):
        l(q).first.press(k)
        fits()

    def download(q):
        with p.expect_download() as event:
            click(q)
        with event.value.path().open() as f:
            return list(csv.DictReader(f))

    def cohort():
        def verify():
            on = {
                k: list(
                    map(
                        int,
                        l(f'#chf [data-k="{k}"][aria-pressed=true]').evaluate_all(
                            "els=>els.map(e=>e.dataset.i)"
                        ),
                    )
                )
                for k in "cpd"
            }
            lo, hi, skip = [
                float(l("#" + el).input_value()) for el in ["a0", "a1", "sk"]
            ]
            f = [
                r
                for r in R
                if all(not on[k] or r[i] in on[k] for i, k in enumerate("cpd"))
                and lo <= r[3] <= hi
                and r[4] <= skip
            ]
            y = sum(r[5] for r in f)
            for idx in ["#rateNote", "#cellNote"]:
                assert (f"{y:,} of {len(f):,}" if f else "No matching") in text(idx), (
                    idx,
                    text(idx),
                    len(f),
                    y,
                )
            assert (
                "No listeners" in text("#chk")
                if not f
                else f"{len(f):,}" in text("#chk")
            )
            return len(f)

        from lab.dashboard import ROOT, cohort_records
        from lab.evidence import load_report

        R = cohort_records(load_report(ROOT)[1])["rows"]
        nav("cohort")
        assert verify() == 8000
        for i in range(3):
            click("#dims button", i)
            for j in range(l(".rate").count()):
                click(".rate", j)
                assert l(".rate").nth(j).get_attribute("aria-pressed") == "true"
                verify()
            click("#chr")
        for i in range(15):
            click("#chf button", i)
            verify()
            click("#chf button", i)
        for i in range(32):
            click("#chm button", i)
            assert verify() == int(l("#chm small").nth(i).inner_text()[2:])
            if i == 18:
                assert len(download("#chx")) == verify()
        for el, k in [("a0", "End"), ("a1", "Home"), ("sk", "Home"), ("sk", "End")]:
            l("#" + el).click()
            key("#" + el, k)
            verify()
        click("#chr")
        key(".rate", "Enter")
        verify()
        click("#chr")
        assert verify() == 8000

    def science():
        nav("science")
        expect(l("#tp b")).to_have_text("195")
        expect(l("#fp b")).to_have_text("544")
        for i in range(4):
            click(".tabs [data-page]", i)
            if i == 0:
                for t in [500, 10, 260]:
                    click(f'[data-t="{t}"]')
                    tp, fp = {500: (0, 0), 10: (414, 1186), 260: (195, 544)}[t]
                    assert text("#tp b") == str(tp) and text("#fp b") == f"{fp:,}"
                    assert f"{tp + fp:,} of 1,600" in text("#histNote")
                for k in ["tn", "tp", "fp", "fn"]:
                    click("#" + k)
                    assert text("#" + k + " b") in text("#matrixNote")
                for chart in ["#cutoff", "#hist", "#roc", "#pr"]:
                    click(chart)
                    key(chart, "ArrowLeft")
                    assert text("#threshold-text") in text("#histNote")
                click(".resetScience")
                assert text("#threshold-text") == "0.260"
            if i == 1:
                for j in range(5):
                    for k in range(5):
                        l("#feature").select_option(index=j)
                        l("#plan").select_option(index=k)
                        assert l("#feature-chart button").count() == 16
                        fits()
                for j in range(16):
                    click("#feature-chart button", j)
                    assert l("#feature-chart button").nth(j).get_attribute(
                        "aria-label"
                    ) in text("#binNote")
                click(".resetScience")
                assert "8,000" in text("#f-title")
            if i == 2:
                for j in range(6):
                    l("#ranking").select_option(index=j)
                    for k in range(5):
                        click(".model", k)
                        assert l(".model").nth(k).locator(
                            "span"
                        ).first.inner_text() in text("#modelNote")
                click(".archive-link")
                assert "Five-model" in l("#notebook-image").get_attribute("alt")
            if i == 3:
                for j in range(12):
                    l("#figure").select_option(index=j)
                    l("#notebook-image").evaluate("el=>el.decode()")
                    assert l("#notebook-image").evaluate("e=>e.naturalWidth") > 0
                    click(".zoom")
                    assert "Enlarged" in text("#figureNote")
                    click("#notebook-image")
                    assert "Enlarged" not in text("#figureNote")
                    click("#notebook summary")
                    assert text("#notebook code")
                    click("#notebook summary")
                    click(".linked")
                    if j in (10, 11):
                        nav("science")
                    click('[data-page="notebook"]')
                click(".back")
                click(".forward")
                click(".resetScience")

    def evidence():
        nav("home")
        click("#quality")
        for selector in ["#metric button", "#scores button"]:
            for i, score in enumerate(["0.4965", "0.2535", "0.1927"]):
                click(selector, i)
                assert score in text("#scoreNote")
                click("#interval")
                key("#interval", "Enter")
        click("#evidence summary")
        click("#evidence summary")
        for i in range(3):
            l("#group").select_option(index=i)
            for j in [0, 1, l("#within option").count() - 1]:
                l("#within").select_option(index=j)
                for k in range(l(".group-row").count()):
                    click(".group-row", k)
                    assert l(".group-row").nth(k).locator(
                        "span"
                    ).last.inner_text() in text("#groupNote")
                if j == 1:
                    assert len(download("#cohorts .save")) == l(".group-row").count()
                rows = l("#cohorts tbody tr")
                expected = int(
                    rows.last.locator("td").nth(2).inner_text().replace(",", "")
                )
                click("#inspectGroup")
                assert text("#chk strong") == f"{expected:,}", (text("#chk"), expected)
                nav("evidence")
        l("#group").select_option(label="Market")
        l("#within").select_option(label="Plan · Premium")
        subset = download("#cohorts .save")
        assert sum(int(x["total"]) for x in subset) == 2115
        assert all(x["filter"] == "Plan · Premium" for x in subset)
        click("#resetEvidence")
        assert "0.4965" in text("#scoreNote") and "8,000" in text("#groupNote")
        key(".group-row", "Enter")

    def costs():
        nav("home")
        click("#price")

        def verify():
            a, b, c, d = [float(x.input_value()) for x in l("#form input").all()]
            vals = [a * c, (1 - b / 100) * a * c + b / 100 * (1 - a) * d, (1 - a) * d]
            for i, n in enumerate(["Nobody", "Random", "Everybody"]):
                assert (n in text("#winner")) == (abs(vals[i] - min(vals)) <= 1e-12)
                assert (
                    abs(
                        float(
                            l("#policy tbody tr").nth(i).locator("td").last.inner_text()
                        )
                        - vals[i]
                    )
                    < 0.00051
                )
            assert text("#winner") in text("#costNote")
            fits()

        verify()
        for i in range(3):
            click("#policyKeys button", i)
            verify()
            click("#presets button", i)
            verify()
        click("#reset")
        assert l("#prev").input_value() == "0.25875"
        assert "1.183" in text("#policy tbody")
        click("#prev")
        l("#prev").fill("0.4")
        verify()
        for i in range(1, 4):
            click("#form input", i)
            verify()
        click("#surface")
        key("#surface", "ArrowRight")
        verify()
        l("#surface").evaluate("e=>e.scrollIntoView({block:'center'})")
        box = l("#surface").bounding_box()
        p.mouse.move(box["x"] + 44, box["y"] + 120)
        p.mouse.down()
        p.mouse.move(box["x"] + box["width"] - 17, box["y"] + 80, steps=14)
        p.mouse.up()
        assert l("#surface").get_attribute("aria-valuenow") == "100"
        verify()
        for i in (2, 3):
            l("#form input").nth(i).press("Home")
        verify()
        assert "Tied" in text("#winner")
        nav("home")
        assert "Tied" in text("#priceNote")
        nav("costs")
        assert l("#prev").input_value() == "0.4"
        nav("home")
        click("#resetAll")
        assert "Tied" not in text("#priceNote")
        nav("costs")
        verify()

    def predict():
        import json

        inputs = json.loads((ROOT / "audit_results.json").read_text())["predictions"]
        nav("predict")
        assert "251 expected" in text("#expectedCount")
        assert "99.40 predicted vs 96 observed" in text("#calNote")
        for index, (name, model) in enumerate(inputs["models"].items()):
            click("#pickModel button", index)
            for dim, groups in model["groups"].items():
                l("#predictDimension").select_option(label=dim)
                for i, (keyname, group) in enumerate(groups.items()):
                    click("#predGroups button", i)
                    assert l("#segment").input_value() == keyname
                    assert (
                        f"{group['expected']:.2f} predicted vs {group['actual']} observed"
                        in text("#calNote")
                    )
                    assert name in text("#populationLabel")
                    assert (
                        abs(
                            float(text("#mixCompare button[aria-pressed=true] em")[:-1])
                            - 100 * group["expected"] / group["n"]
                        )
                        < 0.0051
                    )
                l("#segment").select_option(index=0)
                expect(l("#predGroups button").first).to_have_attribute(
                    "aria-pressed", "true"
                )
        click("#resetPrediction")
        l("#predictDimension").select_option(label="Free · ads/week")
        assert "Small sample" in text("#calNote")
        key("#size", "End")
        key("#share", "Home")
        key("#share", "ArrowRight")
        assert text("#shareValue") == "1%"
        csv_rows = download("#downloadScenario")
        assert len(csv_rows) == 3
        for row in csv_rows:
            if row["method"] == "Training prior":
                predicted = inputs["prior"]
            else:
                groups = inputs["models"][row["method"]]["groups"]["Free · ads/week"]
                first, *others = groups.values()
                predicted = 0.01 * first["expected"] / first["n"] + 0.99 * sum(
                    o["expected"] for o in others
                ) / sum(o["n"] for o in others)
            assert float(row["expected_churn"]) == pytest.approx(10000 * predicted)
        for i in [2, 1, 0]:
            click("#mixCompare button", i)
            assert csv_rows[i]["method"] in text("#scenarioNote")
        click("#predict summary")
        click("#openThreshold")
        expect(l("#threshold-text")).to_have_text("0.260")
        nav("home")
        click("#resetAll")
        nav("predict")
        assert text("#sizeValue") == "1,000" and text("#shareValue") == "100%"
        assert text("#expectedCount").startswith("251")

    def leak():
        nav("home")
        click("#why")
        assert "Invalid" in text("#leakNote")
        expect(l(".fold")).to_have_count(15)
        expect(l(".fold .tip").first).to_have_css("color", "rgb(16, 16, 16)")
        for j in range(3):
            click(".protocol-name", j)
            click(".mean b", j)
            for i in range(5):
                click(".fold", 5 * j + i)
                assert text(".value") in text("#leakNote") and f"Fold {i + 1}" in text(
                    "#deckNote"
                )
                assert ("Invalid" in text("#leakNote")) == (j == 2)
            click(".queue .row", j)
            for i in range(6):
                click(".steps button", i)
                assert text(".value") in text("#leakNote")
        click(".play")
        expect(l(".unit")).to_have_text("Fold 2 AUC", timeout=6000)
        click(".play")
        click(".prev")
        click(".next")
        key("canvas", "Home")
        assert text(".value") == "0.8823"
        click("canvas")
        expect(l("canvas")).to_have_attribute("aria-valuenow", "1")
        key("canvas", "Home")
        l("canvas").evaluate('el=>el.scrollIntoView({block:"center"})')
        r = l("canvas").bounding_box()
        p.mouse.move(r["x"] + r["width"] * 0.3, r["y"] + r["height"] * 0.5)
        p.mouse.down()
        p.mouse.move(r["x"] + r["width"] * 0.55, r["y"] + r["height"] * 0.5, steps=10)
        p.mouse.up()
        assert text(".value") in text("#leakNote")
        expect(l("canvas")).to_have_attribute("aria-valuenow", "2")
        key("canvas", "ArrowRight")
        key(".fold", "Space")
        click("#leak summary", 0)
        click("#leak summary", 1)
        folds = download("#leak .save")
        assert len(folds) == 15 and folds[-1]["validity"] == "Invalid"
        assert float(folds[-1]["roc_auc"]) == 0.8878738667840453
        assert len(folds[-1]["dataset_sha256"]) == 64
        click("#resetLeak")
        assert "0.4972" in text("#leakNote")

    try:
        for exercise in (predict, leak, cohort, costs, science, evidence):
            exercise()
            fits()
    finally:
        p.close()


def test_dark_palette_contrast():
    css = (ROOT / "assets/app.css").read_text().upper()
    for color in ("F7F7F7", "B6B6B6", "1ED760", "FFA795"):
        assert f"#{color}" in css
        rgb = [c / 255 for c in bytes.fromhex(color)]
        linear = [
            c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb
        ]
        lum = sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722), strict=True))
        background = ((37 / 255 + 0.055) / 1.055) ** 2.4
        assert (lum + 0.05) / (background + 0.05) >= 4.5
