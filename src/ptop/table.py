from typing import Any, Callable

from prompt_toolkit.formatted_text import StyleAndTextTuples


def render_table(
    cols: list[str],
    rows: list[list[Any]],
    style: Callable[[str, str], str] | None = None,
    header_style: str = "bold fg:ansiyellow",
):
    cells = [[str(c) for c in row] for row in [cols, *rows]]
    widths = [max(len(r[i]) for r in cells) for i in range(len(cols))]

    def line(row: list[str], styler: Callable[[str, str], str]):
        res: StyleAndTextTuples = []
        for i, (c, w) in enumerate(zip(row, widths)):
            if i:
                res.append(("", "  "))
            res.append((styler(cols[i], c), c.ljust(w)))
        return res

    header = [line(cells[0], lambda a, b: header_style)]
    body = [line(r, style or (lambda a, b: "")) for r in cells[1:]]

    return header, body
