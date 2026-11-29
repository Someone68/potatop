import time

from prompt_toolkit.formatted_text import StyleAndTextTuples


class Status:
    def __init__(self) -> None:
        self.msg = ""
        self.style = ""
        self.display_until = 0.0

    def set(self, msg, style="", display_time=3):
        self.msg = msg
        self.style = style
        self.display_until = time.monotonic() + display_time

    def text(self) -> StyleAndTextTuples:
        if time.monotonic() > self.display_until:
            return []
        return [(self.style, self.msg)]
