import re

from prompt_toolkit.formatted_text import StyleAndTextTuples


def format_bytes(bytes: int):
    return (bytes / 1024, bytes / 1024**2, bytes / 1024**3)


def autofmt_bytes(bytes: int):
    kb, mb, gb = format_bytes(bytes)
    if bytes < 1024:
        return f"{round(bytes, 1)} B"
    if kb < 1024:
        return f"{round(kb, 1)} KiB"
    if mb < 1024:
        return f"{round(mb, 1)} MiB"
    return f"{round(gb, 1)} GiB"


def autostyle_text(text: str, style_all: str = "") -> StyleAndTextTuples:
    res: StyleAndTextTuples = []
    for word in re.split(r"(\s+)", text):
        if word.isdigit():
            res.append((f"fg:ansigreen {style_all}", word))
        else:
            res.append((style_all, word))
    return res
