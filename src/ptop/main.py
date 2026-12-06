from functools import partial
from typing import Callable

from prompt_toolkit import Application
from prompt_toolkit.widgets import Frame, HorizontalLine, TextArea
from prompt_toolkit.application import get_app
from prompt_toolkit.filters import Condition, has_focus
from prompt_toolkit.data_structures import Point
from prompt_toolkit.formatted_text import StyleAndTextTuples, to_formatted_text
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout.containers import (
    ConditionalContainer,
    HSplit,
    VerticalAlign,
    Window,
    VSplit,
    WindowAlign,
)
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.layout import Layout
import threading

from prompt_toolkit.shortcuts import yes_no_dialog
from psutil import AccessDenied, NoSuchProcess, Process, TimeoutExpired

from ptop.cpu import Cpu
from ptop.memory import Memory
from ptop.proc import (
    ATTRS,
    ATTRS_MAP,
    COL_ALIGN_DISPLAY,
    COL_TRUNCATE_DISPLAY,
    COL_WIDTHS_DISPLAY,
    Processes,
    get_table,
)
from ptop.statusbar import Status
from ptop.table import render_table
from ptop.util import autofmt_bytes, autostyle_text

cpu = Cpu()
mem = Memory()
proc = Processes()
stat = Status()


SORTERS: dict[str, Callable] = {
    "cpu_percent": lambda i: i.get("cpu_percent") or 0,
    "memory_usage": lambda i: m.rss if (m := i.get("memory_info")) else 0,
    "pid": lambda i: i.get("pid") or 0,
    "num_threads": lambda i: i.get("num_threads") or 0,
    "name": lambda i: (i.get("name") or "").casefold(),
    "exe": lambda i: " ".join(i.get("exe") or []).casefold(),
    "username": lambda i: (i.get("username") or "").casefold(),
}

ASCENDING_DEFAULT = {"name", "command", "user"}

sorters_list: list = list(SORTERS.keys())

WARNING_THRESHOLDS = {"CPU%": (5, 25), "MEM%": (10, 25)}

KEYBIND_STYLE = "bold fg:ansimagenta"

DEFAULT_STATUSBAR: StyleAndTextTuples = [
    ("", " "),
    (KEYBIND_STYLE, "↑/↓/k/j"),
    ("bold", " Scroll "),
    (KEYBIND_STYLE, "←/→/h/l"),
    ("bold", " Sorting "),
    (KEYBIND_STYLE, "r"),
    ("bold", " Reverse "),
    (KEYBIND_STYLE, "/"),
    ("bold", " Filter "),
    (KEYBIND_STYLE, "x"),
    ("bold", " Kill "),
    (KEYBIND_STYLE, "q"),
    ("bold", " Quit "),
]

stat.default_message = DEFAULT_STATUSBAR


def style_process(col: str, text: str) -> str:
    if col in ("CPU%", "MEM%"):
        try:
            v = float(text)
        except ValueError:
            return "fg:ansibrightblack"
        if v >= WARNING_THRESHOLDS[col][1]:
            return "fg:ansired bold"
        if v >= WARNING_THRESHOLDS[col][0]:
            return "fg:ansiyellow"
        return "fg:ansigreen"
    if col == "User" and text == "root":
        return "fg:ansimagenta"
    if col == "PID":
        return "fg:ansiblue"
    return ""


class ProcessView:
    def __init__(self) -> None:
        self.selected_pid = None
        self.track_proc = False
        self._width = 0
        self._idx = 0
        self._procs = None
        self._header: list[StyleAndTextTuples] = []
        self._body: list[StyleAndTextTuples] = []
        self._pids: list[int] = []
        self.sort_by: int = 0
        self._sorted_by = -1
        self._reversed = False
        self._query = ""
        self.num_procs = 0
        self.reverse_sort = False

    def _update(self):
        procs = proc.get_procs() or []
        width = get_app().output.get_size().columns
        q = search.text.lower()
        if (
            procs is self._procs
            and width == self._width
            and self.sort_by == self._sorted_by
            and self.reverse_sort == self._reversed
            and q == self._query
        ):
            return
        self._procs, self._width, self._sorted_by, self._reversed, self._query = (
            procs,
            width,
            self.sort_by,
            self.reverse_sort,
            q,
        )

        self.num_procs = len(self._procs)

        sorted_procs = procs
        if q:
            sorted_procs = [
                p
                for p in procs
                if q in (p.get("name") or "").lower()
                or q in " ".join(p.get("exe") or []).lower()
                or q == str(p["pid"])
            ]
        sort_key = sorters_list[self.sort_by]
        og_rev = sort_key not in ASCENDING_DEFAULT
        sorted_procs = sorted(
            sorted_procs,
            key=SORTERS[sort_key],
            reverse=not og_rev if self.reverse_sort else og_rev,
        )
        self._header, self._body = render_table(
            *get_table(ATTRS, sorted_procs),
            style=style_process,
            widths=COL_WIDTHS_DISPLAY,
            align=COL_ALIGN_DISPLAY,
            trunc=COL_TRUNCATE_DISPLAY,
            max_width=width,
        )
        self._pids = [p["pid"] for p in sorted_procs]

    def idx(self) -> int:
        self._update()
        if not self._pids:
            return 0
        if self.track_proc and self.selected_pid in self._pids:
            self._idx = self._pids.index(self.selected_pid)
        else:
            self._idx = min(self._idx, len(self._pids) - 1)
        self.selected_pid = self._pids[self._idx]
        return self._idx

    def move(self, d):
        if not self._pids:
            return
        i = max(0, min(self.idx() + d, len(self._pids) - 1))
        self._idx = i
        self.selected_pid = self._pids[i]

    def render_header(self):
        self._update()
        return self._header[0] if self._header else []

    def render_body(self) -> StyleAndTextTuples:
        i = self.idx()
        out: StyleAndTextTuples = []
        for n, frags in enumerate(self._body):
            if n == i:
                out += to_formatted_text(frags, style="bg:#3a3a3a bold")
            else:
                out += frags
            out.append(("", "\n"))
        return out


view = ProcessView()
body_window = Window(
    always_hide_cursor=True,
    content=FormattedTextControl(
        text=view.render_body,
        focusable=True,
        get_cursor_position=lambda: Point(0, view.idx()),
    ),
)

search = TextArea(
    multiline=False,
    prompt=" /",
    height=1,
)

searching = has_focus(search)
search_bar = ConditionalContainer(
    search,
    filter=searching | Condition(lambda: bool(search.text)),
)

root_container = HSplit(
    [
        VSplit(
            [
                Frame(
                    title="CPU",
                    body=HSplit(
                        [
                            Window(
                                content=FormattedTextControl(
                                    text=lambda: f"Used: {cpu.used_percentage:.1f}% Temp: {cpu.temperature}°C"
                                )
                            ),
                        ]
                    ),
                ),
                Frame(
                    title="Memory",
                    body=HSplit(
                        [
                            Window(
                                content=FormattedTextControl(
                                    text=lambda: f"Used: {autofmt_bytes(mem.data.used)} ({mem.data.percent}%) Total: {autofmt_bytes(mem.data.total)}\nAvailable: {autofmt_bytes(mem.data.available)} Free: {autofmt_bytes(mem.data.free)}"
                                )
                            ),
                        ]
                    ),
                ),
            ],
            height=4,
        ),
        Frame(
            title="Processes",
            body=HSplit(
                [
                    VSplit(
                        [
                            ConditionalContainer(
                                Window(
                                    content=FormattedTextControl(
                                        text=lambda: autostyle_text(
                                            text=f" {view.num_procs} processes",
                                            style_all="bold",
                                        )
                                    )
                                ),
                                filter=~(
                                    searching | Condition(lambda: bool(search.text))
                                ),
                            ),
                            search_bar,
                            Window(
                                align=WindowAlign.RIGHT,
                                content=FormattedTextControl(
                                    text=lambda: [
                                        ("bold", " Sort by: "),
                                        ("ansibrightblack", "❮"),
                                        (
                                            "ansicyan bold",
                                            ATTRS_MAP.get(
                                                sorters_list[view.sort_by], ""
                                            ),
                                        ),
                                        (
                                            ("bold fg:ansired", " (rev)")
                                            if view.reverse_sort
                                            else ("", "")
                                        ),
                                        ("ansibrightblack", "❯ "),
                                    ]
                                ),
                            ),
                        ],
                        height=1,
                    ),
                    Window(
                        content=FormattedTextControl(text=view.render_header), height=1
                    ),
                    body_window,
                    Window(height=1, content=FormattedTextControl(text=stat.text)),
                ]
            ),
        ),
    ],
)

layout = Layout(root_container, focused_element=body_window)
kb = KeyBindings()

confirming = Condition(lambda: stat.in_confirmation)

nor = ~confirming & ~searching


@kb.add("r", filter=nor)
def _(e):
    view.reverse_sort = not view.reverse_sort


@kb.add("/", filter=nor)
def _(e):
    e.app.layout.focus(search)


@kb.add("enter", filter=searching)
def _(e):
    e.app.layout.focus(body_window)


@kb.add("escape")
@kb.add("delete")
def _(e):
    search.text = ""
    e.app.layout.focus(body_window)


@kb.add("y", filter=confirming)
def _(e):
    stat.recieve_user_input(True)


@kb.add("n", filter=confirming)
def _(e):
    stat.recieve_user_input(False)


@kb.add("q", filter=nor)
@kb.add("c-c", filter=nor)
def exit_(e):
    e.app.exit()


@kb.add("up", filter=nor)
@kb.add("k", filter=nor)
def _(e):
    view.move(-1)


@kb.add("left", filter=nor)
@kb.add("h", filter=nor)
def _(e):
    view.sort_by = (view.sort_by - 1) % len(SORTERS)


@kb.add("right", filter=nor)
@kb.add("l", filter=nor)
def _(e):
    view.sort_by = (view.sort_by + 1) % len(SORTERS)


@kb.add("down", filter=nor)
@kb.add("j", filter=nor)
def _(e):
    view.move(1)


def check_killed(pid):
    try:
        Process(pid).wait(timeout=3)
        stat.set(f"{pid} exited")
    except TimeoutExpired:
        stat.set(f"{pid} still running after SIGTERM", "fg:ansired")
    except NoSuchProcess:
        stat.set(f"{pid} exited")
    app.invalidate()


def kill_proc(pid, yes: bool):
    if not yes:
        stat.set("Cancelled", "", 1)
        return
    proc = Process(pid)

    try:
        proc.terminate()
        threading.Thread(target=check_killed, args=(pid,), daemon=True).start()
        stat.set(f"Sent SIGTERM to {pid}")
    except NoSuchProcess:
        stat.set(f"No PID {pid}", "fg:ansiyellow")
    except AccessDenied:
        stat.set(f"Access denied to PID {pid}", "fg:ansired")


@kb.add("x", filter=nor)
def _(e):
    if view.selected_pid is None:
        return
    stat.start_yes_no(
        f"Send SIGTERM to PID {view.selected_pid}? (y/n) ",
        partial(kill_proc, view.selected_pid),
        "fg:ansiblack bg:ansiwhite",
    )


app = Application(key_bindings=kb, layout=layout, full_screen=True, refresh_interval=1)
app.ttimeoutlen = 0
app.timeoutlen = 0


def main():
    threading.Thread(target=cpu.poll, daemon=True).start()
    threading.Thread(target=mem.poll, daemon=True).start()
    threading.Thread(target=proc.poll, daemon=True).start()
    app.run()


if __name__ == "__main__":
    main()
