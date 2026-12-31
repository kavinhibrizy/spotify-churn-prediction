"""Shared, responsive report elements. Only pass static markup or escaped text."""

import base64
from html import escape


def table(label, headers, rows):
    """Keep all fields readable on narrow screens using labeled cells."""
    head = "".join(f'<th scope="col">{escape(k)}</th>' for k in headers)
    body = []
    for row in rows:
        cells = "".join(
            f'<td data-label="{escape(name)}">{escape(str(value))}</td>'
            for name, value in zip(headers, row, strict=True)
        )
        body.append(f"<tr>{cells}</tr>")
    return (
        f'<table class="results" aria-label="{escape(label)}"><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(body)}</tbody></table>"
    )


def download(data, title, filename):
    encoded = base64.b64encode(data.to_csv(index=False).encode()).decode("ascii")
    return f'<a class="save" download="{escape(filename)}" href="data:text/csv;base64,{encoded}">{escape(title)}</a>'
