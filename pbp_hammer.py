"""
PBP Hammer — непрерывно пытается включить PBP через SetVCP E8.
Запусти ДО начала прошивки. Скрипт будет молотить SetVCP E8=1 каждую секунду.
Когда после прошивки временно активируется LEMON24 профиль — команда пройдёт.

Также мониторит GetVCP для E8 и показывает текущее значение.
Играет звук при изменении состояния.

Использование:
  pip install monitorcontrol
  python pbp_hammer.py

Параметры:
  --value 1      Значение для E8 (1=PBP on, 0=PBP off)
  --interval 0.5 Интервал между попытками (секунды)
  --monitor 0    Индекс монитора (0=первый)
  --scan         Просто сканировать все VCP коды и выйти
"""

import time
import sys
import struct
import ctypes
import ctypes.wintypes
import winsound
import argparse
from datetime import datetime


# === Low-level Windows Monitor API ===

# Physical monitor handle functions
_dxva2 = ctypes.windll.dxva2
_user32 = ctypes.windll.user32


class PHYSICAL_MONITOR(ctypes.Structure):
    _fields_ = [
        ('hPhysicalMonitor', ctypes.wintypes.HANDLE),
        ('szPhysicalMonitorDescription', ctypes.c_wchar * 128),
    ]


def get_physical_monitors():
    """Get all physical monitor handles"""
    monitors = []

    def _callback(hMonitor, hdcMonitor, lprcMonitor, dwData):
        count = ctypes.wintypes.DWORD()
        if _dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hMonitor, ctypes.byref(count)):
            arr = (PHYSICAL_MONITOR * count.value)()
            if _dxva2.GetPhysicalMonitorsFromHMONITOR(hMonitor, count.value, arr):
                for pm in arr:
                    monitors.append((pm.hPhysicalMonitor, pm.szPhysicalMonitorDescription))
        return True

    MONITORENUMPROC = ctypes.WINFUNCTYPE(
        ctypes.c_int,
        ctypes.wintypes.HMONITOR,
        ctypes.wintypes.HDC,
        ctypes.POINTER(ctypes.wintypes.RECT),
        ctypes.wintypes.LPARAM,
    )
    _user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(_callback), 0)
    return monitors


def get_vcp(handle, code):
    """GetVCPFeatureAndVCPFeatureReply — read VCP value"""
    vcp_type = ctypes.wintypes.DWORD()
    current = ctypes.wintypes.DWORD()
    maximum = ctypes.wintypes.DWORD()
    ok = _dxva2.GetVCPFeatureAndVCPFeatureReply(
        handle, ctypes.wintypes.DWORD(code),
        ctypes.byref(vcp_type), ctypes.byref(current), ctypes.byref(maximum)
    )
    if ok:
        return current.value, maximum.value
    return None, None


def set_vcp(handle, code, value):
    """SetVCPFeature — write VCP value"""
    ok = _dxva2.SetVCPFeature(
        handle, ctypes.wintypes.DWORD(code), ctypes.wintypes.DWORD(value)
    )
    return bool(ok)


def beep_success():
    winsound.Beep(1000, 100)
    winsound.Beep(1500, 100)
    winsound.Beep(2000, 200)


def beep_change():
    winsound.Beep(1200, 200)


def beep_fail():
    winsound.Beep(300, 100)


def scan_all_vcp(handle):
    """Scan all 256 VCP codes and report which ones respond"""
    print("\n=== VCP Full Scan ===\n")
    print(f"{'Code':>6s}  {'Current':>8s}  {'Maximum':>8s}  {'Description'}")
    print("-" * 60)

    known_codes = {
        0x02: "New Control Value",
        0x04: "Restore Factory Defaults",
        0x05: "Restore Factory Brightness/Contrast",
        0x08: "Restore Factory Color",
        0x0A: "Color Saturation",
        0x10: "Brightness",
        0x12: "Contrast",
        0x14: "Select Color Preset",
        0x16: "Video Gain (Red)",
        0x18: "Video Gain (Green)",
        0x1A: "Video Gain (Blue)",
        0x2D: "Flat Panel Sub-Pixel Layout",
        0x2F: "Flat Panel Display Technology Type",
        0x52: "Active Control",
        0x60: "Input Source",
        0x62: "Audio Speaker Volume",
        0x87: "Sharpness",
        0x8D: "Audio Mute",
        0xCC: "OSD Language",
        0xE0: "? (Samsung Custom)",
        0xE2: "? (Samsung Custom)",
        0xE3: "? (Samsung Custom)",
        0xE4: "? (Samsung Custom)",
        0xE8: "PBP Toggle",
        0xE9: "PIP Source Select",
        0xEB: "? (Samsung Custom)",
        0xED: "? (Samsung Custom)",
        0xEE: "? (Samsung Custom)",
        0xEF: "? (Samsung Custom)",
        0xF2: "? (Samsung Custom)",
        0xFC: "? (Samsung Custom)",
    }

    responding = []
    for code in range(0x00, 0x100):
        cur, mx = get_vcp(handle, code)
        if cur is not None:
            desc = known_codes.get(code, "")
            print(f"  0x{code:02X}  {cur:>8d}  {mx:>8d}  {desc}")
            responding.append((code, cur, mx))

    print(f"\n{len(responding)} codes responded out of 256")

    # Highlight LEMON24-only codes
    lemon_only = {0xE0, 0xE2, 0xE3, 0xE4, 0xE8, 0xE9, 0xEB, 0xED, 0xEE, 0xEF, 0xF2, 0xFC}
    found_lemon = [c for c, _, _ in responding if c in lemon_only]
    if found_lemon:
        print(f"\nLEMON24-only codes responding: {' '.join(f'0x{c:02X}' for c in found_lemon)}")
    else:
        print("\nНи один LEMON24-only код не отвечает")

    return responding


def hammer_mode(handle, vcp_code, value, interval, monitor_name):
    """Continuously try SetVCP and monitor GetVCP"""
    print(f"\n{'='*60}")
    print(f"  PBP HAMMER MODE")
    print(f"  Монитор: {monitor_name}")
    print(f"  VCP 0x{vcp_code:02X} = {value}")
    print(f"  Интервал: {interval}s")
    print(f"  Ctrl+C для остановки")
    print(f"{'='*60}\n")

    last_value = None
    last_set_result = None
    attempt = 0

    # Initial read
    cur, mx = get_vcp(handle, vcp_code)
    print(f"[*] Начальное значение VCP 0x{vcp_code:02X}: current={cur}, max={mx}")
    if cur == value:
        print(f"[!] Уже установлено в {value}!")
    print()

    while True:
        attempt += 1
        ts = datetime.now().strftime('%H:%M:%S.%f')[:-3]

        # Try SetVCP
        set_ok = set_vcp(handle, vcp_code, value)

        # Read back
        cur, mx = get_vcp(handle, vcp_code)

        # Detect real change: read back must match what we wrote
        # AND be different from what it was before
        actually_changed = (cur == value) and (cur != last_value) and (last_value is not None) and (cur is not None)

        # Show status on real change or every 10th attempt
        if actually_changed or attempt % 10 == 1:
            status = "OK" if set_ok else "FAIL"
            marker = ""
            if actually_changed:
                marker = " <<< РЕАЛЬНО ИЗМЕНИЛОСЬ!"

            print(f"  [{ts}] #{attempt:>5d}  Set={status:<8s}  "
                  f"Get=0x{vcp_code:02X}:{cur}/{mx}{marker}")

        # Sound ONLY on real confirmed change
        if actually_changed:
            print(f"\n  !!! РЕАЛЬНЫЙ УСПЕХ! VCP 0x{vcp_code:02X} изменился на {value} !!!")
            beep_success()
            beep_success()
            beep_success()

            # Also try E9 if we just set E8
            if vcp_code == 0xE8:
                print(f"\n  Пробуем другие LEMON24 коды...")
                for test_code in [0xE9, 0xE0, 0xE2, 0xE3, 0xE4]:
                    tc, tm = get_vcp(handle, test_code)
                    print(f"    VCP 0x{test_code:02X}: current={tc}, max={tm}")

        last_value = cur
        last_set_result = set_ok

        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description='PBP Hammer — SetVCP E8 brute forcer')
    parser.add_argument('--value', type=int, default=1, help='Value to set (default: 1)')
    parser.add_argument('--code', type=lambda x: int(x, 0), default=0xE8,
                        help='VCP code (default: 0xE8)')
    parser.add_argument('--interval', type=float, default=1.0, help='Interval in seconds')
    parser.add_argument('--monitor', type=int, default=0, help='Monitor index')
    parser.add_argument('--scan', action='store_true', help='Scan all VCP codes and exit')
    args = parser.parse_args()

    monitors = get_physical_monitors()
    if not monitors:
        print("[!] Мониторы не найдены")
        sys.exit(1)

    print(f"[*] Найдено мониторов: {len(monitors)}")
    for i, (h, name) in enumerate(monitors):
        marker = " <<<" if i == args.monitor else ""
        print(f"  [{i}] {name}{marker}")

    if args.monitor >= len(monitors):
        print(f"[!] Монитор {args.monitor} не существует")
        sys.exit(1)

    handle, name = monitors[args.monitor]

    if args.scan:
        scan_all_vcp(handle)
    else:
        hammer_mode(handle, args.code, args.value, args.interval, name)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n[*] Остановлено.")
