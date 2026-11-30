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
