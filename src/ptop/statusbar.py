import threading
import time
import asyncio
from typing import Callable

from prompt_toolkit.formatted_text import StyleAndTextTuples
from prompt_toolkit.application import get_app


class Status:
    def __init__(self) -> None:
        self.msg = ""
        self.style = ""
        self.default_message: StyleAndTextTuples | None = []
        self.in_confirmation = False
        self.display_until = 0.0
        self._on_answer: Callable[[bool], None] | None = None
        self._timeout_handle: asyncio.TimerHandle | None = None

    def start_yes_no(
        self, msg, on_answer: Callable[[bool], None], style="", timeout=30.0
    ):
        self._cancel_timeout()
        self.in_confirmation = True
        self._on_answer = on_answer
        self.set(msg, style, display_time=timeout)
        loop = asyncio.get_running_loop()
        self._timeout_handle = loop.call_later(timeout, self._expire)

    def _expire(self) -> None:
        self._finish(False)
        get_app().invalidate()

    def _finish(self, ans: bool) -> None:
        self._cancel_timeout()
        self.in_confirmation = False
        self.display_until = 0.0
        cb, self._on_answer = self._on_answer, None
        if cb:
            cb(ans)

    def _cancel_timeout(self) -> None:
        if self._timeout_handle:
            self._timeout_handle.cancel()
            self._timeout_handle = None

    def set(self, msg, style="", display_time=3.0):
        self.msg = msg
        self.style = style
        self.display_until = time.monotonic() + display_time

    def recieve_user_input(self, ans: bool):
        if not self.in_confirmation:
            return
        self._finish(ans)

    def text(self) -> StyleAndTextTuples:
        if time.monotonic() > self.display_until:
            self.in_confirmation = False
            return self.default_message or []
        return [(self.style, self.msg)]
