"""Export the same Streamlit component and public dataset as an offline demo."""

import argparse
import base64
import json
from pathlib import Path

from lab.dashboard import ROOT, asset, report_data, script


def standalone():
    data = json.dumps(report_data(ROOT), separators=(",", ":")).replace("<", r"\u003c")
    font = base64.b64encode((ROOT / "static/dm-sans.woff2").read_bytes()).decode(
        "ascii"
    )
    license_text = (ROOT / "static/DM-Sans-LICENSE.txt").read_text(encoding="utf-8")
    template = f"<style>{asset('app.css')}</style>{asset('study.html')}"
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Churn Reliability Lab</title>
<style>
@font-face {{ font-family:"DM Sans"; font-weight:100 900; src:url(data:font/woff2;base64,{font}) format("woff2") }}
body {{ background:#101010; color:#fafafa; margin:0; padding:16px 0 }}
</style></head>
<body><div id="lab"></div><template id="study">{template}</template>
<script type="module">
{script}
const root=document.getElementById("lab").attachShadow({{mode:"open"}});
root.append(document.getElementById("study").content.cloneNode(true));
mountStudy({{parentElement:root,data:{data}}});
</script>
<!--{license_text}-->
</body></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New .html file to create")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("Choose a .html output file.")
    with args.output.open("x", encoding="utf-8") as f:
        f.write(standalone())
