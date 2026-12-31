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


def downloaded(page, label, filename):
    with page.expect_download() as output:
        page.locator(f".st-key-{Path(filename).stem}").get_by_role(
            "button", name=label, exact=True
        ).click()
    result = output.value
    assert result.suggested_filename == filename
    with result.path().open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fits(page):
    assert page.locator('[data-testid="stException"]').count() == 0
    assert page.locator(".stMain").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    assert page.locator(".st-key-view button p").evaluate_all(
        "nodes => nodes.every(e => e.scrollWidth <= e.clientWidth + 1)"
    )


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_report(server, width, height):
    url, browser = server
    page = browser.new_page(viewport={"width": width, "height": height})
    page.set_default_timeout(15000)
    page.goto(url)
    page.locator(".plot").wait_for()
    page.evaluate("document.fonts.ready")
    page.get_by_role("radio", name="Leakage").click()
    expect(page.locator(".fold")).to_have_count(15)
    assert page.locator(".protocol-name").all_text_contents() == [
        "No resampling Valid",
        "Inside fold Valid",
        "Before CV Invalid",
    ]
    fits(page)
    expect(page.locator(".value")).to_have_text("0.4972")
    assert page.evaluate("document.fonts.check('16px DM\\ Sans')")
    for label in page.locator(".queue .score").all():
        expect(label).to_be_in_viewport(ratio=1)
    order = page.locator(".order").bounding_box()
    plot = page.locator(".plot").bounding_box()
    if width >= 900:
        expect(page.locator(".verdict")).to_be_in_viewport(ratio=1)
        assert order["x"] >= plot["x"] + plot["width"]
    else:
        assert order["y"] >= plot["y"] + plot["height"]
        assert page.locator(".st-key-view button").first.bounding_box()["height"] >= 44
    page.locator(".queue .row").last.click()
    expect(page.locator(".value")).to_have_text("0.8823")
    expect(page.locator(".status")).to_have_text("Invalid protocol")
    page.get_by_role("button", name="Play folds").click()
    expect(page.locator(".unit")).to_have_text("Fold 1 AUC")
    expect(page.locator(".unit")).to_have_text("Fold 2 AUC")
    page.get_by_role("button", name="Pause folds").click()
    page.locator(".steps button").last.click()
    expect(page.locator(".value")).to_have_text("0.8879")
    page.locator(".prev").click()
    expect(page.locator(".unit")).to_have_text("Fold 4 AUC")
    canvas = page.locator(".art canvas")
    canvas.press("Home")
    expect(page.locator(".value")).to_have_text("0.8823")
    box = canvas.bounding_box()
    start = box["x"] + box["width"] * 0.35
    mid = box["y"] + box["height"] * 0.5
    page.mouse.move(start, mid)
    page.mouse.down()
    page.mouse.move(start + box["width"] * 0.25, mid - 5, steps=10)
    page.mouse.up()
    expect(canvas).to_have_attribute("aria-valuenow", "2")
    expect(page.locator(".value")).to_have_text("0.8834")
    page.locator(".queue .row").first.click()
    expect(page.locator(".value")).to_have_text("0.4973")
    page.locator(".plot").evaluate("e=>e.scrollIntoView({block:'center'})")
    for mark in page.locator(".fold").all():
        mark.focus()
        expect(mark.locator(".tip")).to_be_in_viewport(ratio=1)
    expect(page.locator(".invalid .tip").last).to_contain_text("Invalid · Fold 5")
    page.get_by_text("Show fold details").click()
    rows = downloaded(page, "Download fold results (CSV)", "leakage_folds.csv")
    assert len(rows) == 15 and rows[-1]["validity"] == "Invalid"
    assert float(rows[-1]["roc_auc"]) == 0.8878738667840453
    assert len(rows[-1]["dataset_sha256"]) == 64
    page.get_by_role("radio", name="Evidence").click()
    page.locator(".holdout").wait_for()
    page.locator(".stMain").evaluate("e=>e.scrollTop=0")
    comparison = page.locator('table[aria-label="Holdout comparison"]')
    expect(comparison).to_be_in_viewport(ratio=1 if width >= 900 else 0.05)
    page.get_by_role("radio", name="Brier loss").click()
    expect(page.locator(".holdout h3")).to_have_text("Brier loss improvement")
    expect(page.locator(".estimate strong")).to_have_text("-0.0009")
    before = comparison.inner_text()
    page.get_by_role("combobox").first.evaluate(
        "el=>el.scrollIntoView({block:'center'})"
    )
    page.get_by_role("combobox").first.click()
    page.get_by_role("option", name="Market", exact=True).click()
    expect(page.locator(".group-row")).to_have_count(8)
    page.locator(".st-key-churn_market").wait_for()
    assert comparison.inner_text() == before
    fits(page)
    groups = downloaded(page, "Download breakdown (CSV)", "churn_market.csv")
    assert (
        len(groups) == 8
        and "country" in groups[0]
        and "subscription_type" not in groups[0]
    )
    assert sum(int(row["churners"]) for row in groups) == 2071
    filt = page.get_by_role("combobox").last
    filt.evaluate("el=>el.scrollIntoView({block:'center'})")
    filt.click()
    page.get_by_role("option", name="Plan · Premium").click()
    page.locator(".st-key-churn_market_3").wait_for()
    segments = downloaded(page, "Download breakdown (CSV)", "churn_market_3.csv")
    assert sum(int(x["total"]) for x in segments) == 2115
    assert all(x["filter"] == "Plan · Premium" for x in segments)
    page.get_by_text("Archived notebook evidence").click()
    expect(page.locator('img[alt*="shuffled-label"]')).to_be_visible()
    page.get_by_role("radio", name="Costs").click()
    page.locator(".trend").wait_for()
    assert page.locator(".trend").evaluate(
        "e=>getComputedStyle(e).clipPath.startsWith('polygon')"
    )
    expect(page.locator(".fixed")).to_have_count(2)
    expect(page.get_by_text("1.183", exact=True)).to_be_visible()
    page.locator('input[type="range"]').first.press("End")
    expect(page.get_by_text("Tied for lowest cost", exact=True)).to_be_visible()
    page.get_by_role("button", name="Reset assumptions").click()
    expect(page.get_by_text("1.183", exact=True)).to_be_visible()
    page.get_by_text("Costly outreach", exact=True).click()
    expect(page.locator('input[type="range"]').last).to_have_value("8")
    expect(page.get_by_text("5.930", exact=True)).to_be_visible()
    fits(page)
    page.close()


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
