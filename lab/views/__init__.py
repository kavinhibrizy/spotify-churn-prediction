"""Shared, responsive report elements. Only pass static markup or escaped text."""

from html import escape

import streamlit as st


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
    st.html(
        f'<table class="results" aria-label="{escape(label)}"><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(body)}</tbody></table>"
    )


def download(data, title, filename):
    st.download_button(
        title,
        data.to_csv(index=False),
        file_name=filename,
        key=filename.removesuffix(".csv"),
        mime="text/csv",
        on_click="ignore",
    )
