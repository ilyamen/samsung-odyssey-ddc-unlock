"""
Samsung Odyssey G91SD — DDC/CI Hidden VCP Code Tool
Прямой доступ к скрытым VCP-кодам через Windows API (dxva2.dll)
Обходит проверку capability string — пишет/читает любые коды.

Использование:
  python samsung_ddc_hack.py scan          — сканировать все VCP коды 0x00-0xFF
  python samsung_ddc_hack.py read E9       — прочитать VCP код 0xE9
  python samsung_ddc_hack.py write E9 1    — записать значение 1 в VCP код 0xE9
  python samsung_ddc_hack.py lemon         — попробовать прочитать все коды LEMON24 профиля
"""

import ctypes
import ctypes.wintypes as wintypes
import sys
import time

# Windows API
dxva2 = ctypes.windll.dxva2
user32 = ctypes.windll.user32

# Типы
PHYSICAL_MONITOR = type('PHYSICAL_MONITOR', (ctypes.Structure,), {
    '_fields_': [
        ('hPhysicalMonitor', wintypes.HANDLE),
        ('szPhysicalMonitorDescription', wintypes.WCHAR * 128),
    ]
})

MC_VCP_CODE_TYPE = ctypes.c_uint  # 0 = momentary, 1 = set parameter

# Callback для EnumDisplayMonitors
MONITORENUMPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    wintypes.LPARAM,
)

def get_physical_monitors():
    """Получить список физических мониторов"""
    monitors = []
    
    def callback(hMonitor, hdcMonitor, lprcMonitor, dwData):
        # Получаем количество физических мониторов
        count = wintypes.DWORD()
        if dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hMonitor, ctypes.byref(count)):
            # Создаём массив
            arr = (PHYSICAL_MONITOR * count.value)()
            if dxva2.GetPhysicalMonitorsFromHMONITOR(hMonitor, count.value, arr):
                for i in range(count.value):
                    monitors.append({
                        'handle': arr[i].hPhysicalMonitor,
                        'name': arr[i].szPhysicalMonitorDescription,
                        'hMonitor': hMonitor,
                    })
        return True
    
    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(callback), 0)
    return monitors


def read_vcp(handle, code):
    """Прочитать VCP код. Возвращает (current, max) или None"""
    vcp_type = MC_VCP_CODE_TYPE()
    current = wintypes.DWORD()
    maximum = wintypes.DWORD()
    
    result = dxva2.GetVCPFeatureAndVCPFeatureReply(
        handle,
        ctypes.c_byte(code),
        ctypes.byref(vcp_type),
        ctypes.byref(current),
        ctypes.byref(maximum),
    )
    
    if result:
        return current.value, maximum.value
    return None


def write_vcp(handle, code, value):
    """Записать значение в VCP код"""
    result = dxva2.SetVCPFeature(
        handle,
        ctypes.c_byte(code),
        wintypes.DWORD(value),
    )
    return bool(result)


def select_monitor(monitors):
    """Выбрать монитор из списка"""
    print("\nНайденные мониторы:")
    for i, m in enumerate(monitors):
        print(f"  [{i}] {m['name']}")
    
    # Ищем Odyssey
    odyssey_idx = None
    for i, m in enumerate(monitors):
        if 'Odyssey' in m['name'] or 'G91' in m['name']:
            odyssey_idx = i
            break
    
    if odyssey_idx is not None:
        print(f"\n  → Автоматически выбран [{odyssey_idx}] {monitors[odyssey_idx]['name']}")
        return monitors[odyssey_idx]
    
    if len(monitors) == 1:
        print(f"\n  → Единственный монитор: {monitors[0]['name']}")
        return monitors[0]
    
    idx = int(input("\nВыбери номер монитора: "))
    return monitors[idx]


def cmd_scan(handle):
    """Сканировать все VCP коды 0x00-0xFF"""
    print("\n=== СКАНИРОВАНИЕ ВСЕХ VCP КОДОВ ===\n")
    print(f"{'Код':>5}  {'Текущее':>10}  {'Максимум':>10}")
    print("-" * 35)
    
    found = 0
    for code in range(0x00, 0x100):
        result = read_vcp(handle, code)
        if result is not None:
            cur, mx = result
            # Пропускаем коды с нулевыми значениями, которые скорее всего не поддерживаются
            marker = ""
            if code in [0xE0, 0xE2, 0xE3, 0xE4, 0xE8, 0xE9, 0xEB, 0xED, 0xEE, 0xEF, 0xF2, 0xFC]:
                marker = "  ← LEMON24"
            print(f"  0x{code:02X}  {cur:>10}  {mx:>10}{marker}")
            found += 1
        
        # Небольшая пауза чтобы не спамить DDC/CI
        if code % 16 == 15:
            time.sleep(0.1)
    
    print(f"\nНайдено {found} доступных VCP кодов")


def cmd_lemon(handle):
    """Попробовать прочитать все коды из LEMON24 профиля"""
    lemon_codes = {
        0x02: "New control value",
        0x04: "Restore factory defaults",
        0x05: "Restore factory brightness",
        0x08: "Restore color defaults",
        0x0A: "Restore factory TV defaults",
        0x10: "Brightness",
        0x12: "Contrast",
        0x14: "Color preset",
        0x16: "Video gain Red",
        0x18: "Video gain Green",
        0x1A: "Video gain Blue",
        0x2D: "???",
        0x2F: "???",
        0x52: "Active control",
        0x60: "Input Source",
        0x62: "Speaker volume",
        0x87: "Sharpness",
        0x8D: "Audio mute",
        0xCC: "OSD language",
        0xE0: "Manufacturer: ???",
        0xE2: "Manufacturer: ???",
        0xE3: "Manufacturer: ???",
        0xE4: "Manufacturer: ???",
        0xE8: "Manufacturer: PIP/PBP Source? (Dell=secondary input)",
        0xE9: "Manufacturer: PIP/PBP Mode? (Dell=PIP toggle)",
        0xEB: "Manufacturer: ???",
        0xED: "Manufacturer: ???",
        0xEE: "Manufacturer: ???",
        0xEF: "Manufacturer: ???",
        0xF2: "Manufacturer: ???",
        0xFC: "Manufacturer: ???",
    }
    
    print("\n=== ЧТЕНИЕ КОДОВ LEMON24 ПРОФИЛЯ ===\n")
    print(f"{'Код':>5}  {'Текущее':>10}  {'Максимум':>10}  Описание")
    print("-" * 70)
    
    for code, desc in lemon_codes.items():
        result = read_vcp(handle, code)
        if result is not None:
            cur, mx = result
            status = "✓"
        else:
            cur, mx = "-", "-"
            status = "✗"
        print(f"  0x{code:02X}  {str(cur):>10}  {str(mx):>10}  {status} {desc}")
        time.sleep(0.05)


def cmd_read(handle, code_str):
    """Прочитать один VCP код"""
    code = int(code_str, 16)
    print(f"\nЧтение VCP 0x{code:02X}...")
    result = read_vcp(handle, code)
    if result:
        cur, mx = result
        print(f"  Текущее значение: {cur}")
        print(f"  Максимум: {mx}")
    else:
        print("  ✗ Не удалось прочитать (код не поддерживается или DDC/CI ошибка)")


def cmd_write(handle, code_str, value_str):
    """Записать значение в VCP код"""
    code = int(code_str, 16)
    value = int(value_str)
    
    print(f"\nЗапись VCP 0x{code:02X} = {value}...")
    
    # Сначала читаем текущее значение
    before = read_vcp(handle, code)
    if before:
        print(f"  До: {before[0]} (max {before[1]})")
    
    # Пишем
    success = write_vcp(handle, code, value)
    if success:
        print(f"  ✓ Команда отправлена успешно")
    else:
        error = ctypes.GetLastError()
        print(f"  ✗ Ошибка записи (Windows error: {error})")
    
    # Читаем после записи
    time.sleep(0.3)
    after = read_vcp(handle, code)
    if after:
        print(f"  После: {after[0]} (max {after[1]})")
        if before and after[0] != before[0]:
            print(f"  → Значение ИЗМЕНИЛОСЬ!")
        elif before and after[0] == before[0]:
            print(f"  → Значение не изменилось (монитор мог проигнорировать)")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    
    cmd = sys.argv[1].lower()
    
    # Получаем мониторы
    monitors = get_physical_monitors()
    if not monitors:
        print("Мониторы не найдены!")
        sys.exit(1)
    
    monitor = select_monitor(monitors)
    handle = monitor['handle']
    
    if cmd == 'scan':
        cmd_scan(handle)
    elif cmd == 'lemon':
        cmd_lemon(handle)
    elif cmd == 'read' and len(sys.argv) >= 3:
        cmd_read(handle, sys.argv[2])
    elif cmd == 'write' and len(sys.argv) >= 4:
        cmd_write(handle, sys.argv[2], sys.argv[3])
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
