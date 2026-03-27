"""
USB/COM Device Monitor — отслеживает подключение/отключение устройств.
Играет звук при каждом изменении.
Запусти и подключай/отключай кабели — скрипт покажет что появилось/исчезло.

Требования: pip install wmi pywin32
"""

import time
import winsound
import subprocess
import re
from datetime import datetime


def get_com_ports():
    """Получить COM-порты через mode command"""
    try:
        result = subprocess.run(['mode'], capture_output=True, text=True, timeout=5)
        ports = set()
        for line in result.stdout.split('\n'):
            line = line.strip()
            if line.startswith('Status for device COM'):
                port = line.replace('Status for device ', '').rstrip(':')
                ports.add(port)
        return ports
    except Exception:
        return set()


def get_usb_devices():
    """Получить USB-устройства через pnputil"""
    devices = set()
    try:
        result = subprocess.run(
            ['powershell', '-Command',
             'Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match "^USB|^HID" } | '
             'Select-Object Status,Class,FriendlyName,InstanceId | Format-List'],
            capture_output=True, text=True, timeout=15
        )
        current = {}
        for line in result.stdout.split('\n'):
            line = line.strip()
            if ':' in line:
                key, _, val = line.partition(':')
                current[key.strip()] = val.strip()
            elif not line and current:
                name = current.get('FriendlyName', '?')
                iid = current.get('InstanceId', '?')
                cls = current.get('Class', '?')
                status = current.get('Status', '?')
                if name and name != '?':
                    devices.add((name, cls, iid, status))
                current = {}
    except Exception as e:
        print(f"  [!] PowerShell error: {e}")
    return devices


def beep_added():
    """Звук при добавлении устройства — восходящий"""
    winsound.Beep(800, 150)
    winsound.Beep(1200, 150)
    winsound.Beep(1600, 200)


def beep_removed():
    """Звук при удалении устройства — нисходящий"""
    winsound.Beep(1200, 150)
    winsound.Beep(800, 150)
    winsound.Beep(400, 200)


def main():
    print("=" * 60)
    print("  USB/COM Device Monitor")
    print("  Подключай/отключай кабели — увидишь изменения")
    print("  Ctrl+C для выхода")
    print("=" * 60)
    print()
    print("[*] Сканирую текущие устройства...")

    prev_com = get_com_ports()
    prev_usb = get_usb_devices()

    print(f"[*] COM-порты: {sorted(prev_com) if prev_com else 'нет'}")
    print(f"[*] USB-устройств: {len(prev_usb)}")
    print()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Мониторинг запущен. Жду изменений...\n")

    poll_interval = 2  # секунды

    while True:
        time.sleep(poll_interval)

        cur_com = get_com_ports()
        cur_usb = get_usb_devices()

        # COM-порты
        new_com = cur_com - prev_com
        gone_com = prev_com - cur_com

        for port in new_com:
            ts = datetime.now().strftime('%H:%M:%S')
            print(f"  [{ts}] +++ COM ДОБАВЛЕН: {port}")
            print(f"         ^^^ ЕСТЬ COM-ПОРТ! Попробуй PuTTY: {port}, 115200 8N1")
            beep_added()

        for port in gone_com:
            ts = datetime.now().strftime('%H:%M:%S')
            print(f"  [{ts}] --- COM УДАЛЁН:   {port}")
            beep_removed()

        # USB-устройства (сравниваем по InstanceId)
        prev_ids = {d[2]: d for d in prev_usb}
        cur_ids = {d[2]: d for d in cur_usb}

        new_ids = set(cur_ids.keys()) - set(prev_ids.keys())
        gone_ids = set(prev_ids.keys()) - set(cur_ids.keys())

        for iid in new_ids:
            name, cls, _, status = cur_ids[iid]
            ts = datetime.now().strftime('%H:%M:%S')
            print(f"  [{ts}] +++ ДОБАВЛЕНО:  {name}")
            print(f"         Класс: {cls} | Статус: {status}")
            print(f"         ID: {iid}")
            if 'COM' in name.upper() or 'SERIAL' in name.upper():
                print(f"         ^^^ ПОХОЖЕ НА UART/COM!")
            beep_added()

        for iid in gone_ids:
            name, cls, _, status = prev_ids[iid]
            ts = datetime.now().strftime('%H:%M:%S')
            print(f"  [{ts}] --- УДАЛЕНО:    {name}")
            print(f"         Класс: {cls} | ID: {iid}")
            beep_removed()

        if new_com or gone_com or new_ids or gone_ids:
            print()

        prev_com = cur_com
        prev_usb = cur_usb


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n[*] Мониторинг остановлен.")
