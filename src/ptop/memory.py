import time

import psutil


class Memory:
    def __init__(self) -> None:
        self._mem = psutil.virtual_memory()

    def poll(self) -> None:
        while True:
            self._mem = psutil.virtual_memory()
            time.sleep(1)

    @property
    def data(self):
        return self._mem
