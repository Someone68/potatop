from typing import Any, Callable, Literal

from prompt_toolkit.formatted_text import StyleAndTextTuples

ColWidth = int | tuple[int | None, int | None]
Align = Literal["left", "right"]
Side = Literal["left", "right"]


def render_table(
    cols: list[str],
    rows: list[list[Any]],
    style: Callable[[str, str], str] | None = None,
    header_style: str = "bold fg:ansiyellow",
    widths: dict[str, ColWidth] | None = None,
    max_width: int | None = None,
    align: dict[str, Align] | None = None,
    trunc: dict[str, Side] | None = None,
):
    aligns = align or {}
    truncs = trunc or {}
    cells = [[str(c) for c in row] for row in [cols, *rows]]
    natural_widths = [max(len(r[i]) for r in cells) for i in range(len(cols))]
    spec = widths or {}

    def resolve(i: int) -> int:
        s = spec.get(cols[i])
        n = natural_widths[i]
        if s is None:
            return n
        if isinstance(s, int):
            return s

        low, high = s
        if low is not None:
            n = max(n, low)
        if high is not None:
            n = min(n, high)
        return n

    col_widths = [resolve(i) for i in range(len(cols))]

    if max_width is not None:
        sep = 2 * (len(cols) - 1)

        def floor(i: int) -> int | None:
            s = spec.get(cols[i])
            if isinstance(s, int):
                return None
            lo = s[0] if isinstance(s, tuple) and s[0] is not None else 1
            return lo

        overflow = sum(col_widths) + sep - max_width
        while overflow > 0:
            cands = [
                i
                for i in range(len(cols))
                if (f := floor(i)) is not None and col_widths[i] > f
            ]
            if not cands:
                break
            i = max(cands, key=lambda x: col_widths[x])
            col_widths[i] -= 1
            overflow -= 1

    def fit(s: str, w: int, al: Align, side: Side):
        if len(s) > w:
            if w <= 0:
                return ""
            if side == "left":
                s = "…" + s[len(s) - (w - 1) :]
            else:
                s = s[: w - 1] + "…"
            return s.ljust(w)
        return s.rjust(w) if al == "right" else s.ljust(w)

    def line(row: list[str], styler: Callable[[str, str], str]):
        res: StyleAndTextTuples = []
        for i, (c, w) in enumerate(zip(row, col_widths)):
            if i:
                res.append(("", "  "))
            name = cols[i]
            res.append(
                (
                    styler(cols[i], c),
                    fit(c, w, aligns.get(name, "left"), truncs.get(name, "right")),
                )
            )
        return res

    header = [line(cells[0], lambda a, b: header_style)]
    body = [line(r, style or (lambda a, b: "")) for r in cells[1:]]

    return header, body
