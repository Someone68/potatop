import sys
import time
from typing import Callable
from rich import print
from rich.table import Table
from rich.live import Live
from rich.control import Control
from rich.text import Text
from ptop.console import console, term
import threading
from psutil import cpu_percent

try:
    from psutil import sensors_temperatures
except ImportError:
    sensors_temperatures = None

IS_WINDOWS = sys.platform == "win32"
if IS_WINDOWS:
    import wmi
    import pythoncom


def cpu_temp_linux() -> float | None:
    if sensors_temperatures is None:
        return None
    temps = sensors_temperatures()
    for name in ("coretemp", "k10temp", "zenpower", "cpu_thermal", "acpitz"):
        if name in temps and temps[name]:
            entries = temps[name]
            for e in entries:
                if e.label in ("Package id 0", "Tctl", "Tdie"):
                    return e.current
            return entries[0].current
    return None


# used claude bc i aint doing ts
class WinCpuTemp:
    def __init__(self) -> None:
        self.conn = None
        self.mode: str | None = None
        for ns in ("root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor"):
            try:
                c = wmi.WMI(namespace=ns)
                c.Sensor()
                self.conn, self.mode = c, "lhm"
                return
            except wmi.x_wmi:
                continue
        try:
            c = wmi.WMI(namespace="root\\wmi")
            c.MSAcpi_ThermalZoneTemperature()
            self.conn, self.mode = c, "acpi"
        except wmi.x_wmi:
            pass

    def read(self) -> float | None:
        try:
            if self.mode == "lhm":
                sensors = [
                    s
                    for s in self.conn.Sensor(SensorType="Temperature")
                    if "cpu" in s.Identifier.lower()
                ]
                if not sensors:
                    return None
                for key in ("Package", "Tctl/Tdie", "Tdie", "Tctl"):
                    for s in sensors:
                        if key in s.Name:
                            return float(s.Value)
                return float(max(s.Value for s in sensors))
            if self.mode == "acpi":
                zones = self.conn.MSAcpi_ThermalZoneTemperature()
                return max(z.CurrentTemperature for z in zones) / 10.0 - 273.15
        except wmi.x_wmi:
            pass
        return None


class Cpu:
    def __init__(self) -> None:
        self.used_percentage: float = cpu_percent(interval=None)
        self.temperature: float | None = None
        self.lock = threading.Lock()
        self._stop = threading.Event()

    def poll(self):
        if IS_WINDOWS:
            pythoncom.CoInitialize()
            read_temp = WinCpuTemp().read
        else:
            read_temp = cpu_temp_linux
        try:
            while not self._stop.is_set():
                percent = cpu_percent(interval=None)
                temp = read_temp()
                with self.lock:
                    self.used_percentage = percent
                    self.temperature = temp
                self._stop.wait(1)
        finally:
            if IS_WINDOWS:
                pythoncom.CoUninitialize()
