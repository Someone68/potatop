from prompt_toolkit import Application
from prompt_toolkit.data_structures import Point
from prompt_toolkit.formatted_text import StyleAndTextTuples, to_formatted_text
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout.containers import HSplit, Window, VSplit
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.layout import Layout
import threading

from prompt_toolkit.shortcuts import yes_no_dialog
from psutil import AccessDenied, NoSuchProcess, Process, TimeoutExpired

from ptop.cpu import Cpu
from ptop.proc import ATTRS, Processes, get_table
from ptop.statusbar import Status
from ptop.table import render_table

cpu = Cpu()
proc = Processes()
stat = Status()

WARNING_THRESHOLDS = {"CPU%": (5, 25), "MEM%": (10, 25)}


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
        self._idx = 0
        self._procs = None
        self._header: list[StyleAndTextTuples] = []
        self._body: list[StyleAndTextTuples] = []
        self._pids: list[int] = []

    def _update(self):
        procs = proc.get_procs() or []
        if procs is self._procs:
            return
        self._procs = procs
        rendered = render_table(*get_table(ATTRS, procs))
        self._header, self._body = render_table(
            *get_table(ATTRS, procs), style=style_process
        )
        self._pids = [p["pid"] for p in procs]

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
                out += to_formatted_text(frags, style="bg:#3a3a3a")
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

root_container = HSplit(
    [
        Window(
            always_hide_cursor=True,
            content=FormattedTextControl(
                text=lambda: f"CPU: {cpu.used_percentage:.1f}% {cpu.temperature}°C"
            ),
        ),
        Window(height=1, char="─"),
        Window(content=FormattedTextControl(text=view.render_header)),
        body_window,
        Window(height=1, content=FormattedTextControl(text=stat.text)),
    ]
)

layout = Layout(root_container)
kb = KeyBindings()


@kb.add("q")
@kb.add("c-c")
def exit_(e):
    e.app.exit()


@kb.add("up")
@kb.add("k")
def _(e):
    view.move(-1)


@kb.add("down")
@kb.add("j")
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


@kb.add("x")
def _(e):
    if view.selected_pid is None:
        return
    proc = Process(view.selected_pid)

    try:
        proc.terminate()
        threading.Thread(
            target=check_killed, args=(view.selected_pid,), daemon=True
        ).start()
        stat.set(f"Sent SIGTERM to {view.selected_pid}")
    except NoSuchProcess:
        stat.set(f"No PID {view.selected_pid}", "fg:ansiyellow")
    except AccessDenied:
        stat.set(f"Access denied to PID {view.selected_pid}", "fg:ansired")


app = Application(key_bindings=kb, layout=layout, full_screen=True, refresh_interval=1)


def main():
    threading.Thread(target=cpu.poll, daemon=True).start()
    threading.Thread(target=proc.poll, daemon=True).start()
    app.run()


if __name__ == "__main__":
    main()
