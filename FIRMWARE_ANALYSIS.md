# Samsung Odyssey G91SD (NT68500) — Firmware Reverse Engineering

## Цель
Программно управлять PBP/PIP режимом монитора Samsung Odyssey G91SD с ПК через DDC/CI, минуя ограничения розничной прошивки.

## Контекст
Samsung Odyssey G91SD использует скалер Novatek NT68500 (архитектура 8051).
В прошивке обнаружены два DDC/CI профиля:

### Профиль LEMON24 (девелоперский, скрытый)
```
HDMI: (prot(monitor)type(lcd)model(LEMON24)cmds(01 02 03 07 0C E3 F3)vcp(02 04 05 08 0A 10 12 14(05 08 0B 0C) 16 18 1A 2D 52 2F 60(0F 11 12 ) 62 87 8D CC E0 E2 E3 E8 E4 EB ED EE EF F2 FC mswhql(1)mccs_ver(2.0)asset_eep(32)mpu_ver(01))
DP:   (prot(monitor)type(lcd)model(LEMON24)cmds(01 02 03 07 0C E3 F3)vcp(02 04 05 06 08 0A 0E 10 12 14(05 08 0B 0C) 16 18 1A 1E 20 2D 30 3E 52 2F 60(0F 11 12 ) 62 87 8D CC E0 E2 E3 E8 E4 EB ED EE EF F2 FC mswhql(1)mccs_ver(2.0)asset_eep(32)mpu_ver(01))
```

### Профиль SEC (розничный, активный)
```
HDMI: (prot(monitor)type(lcd)model(SEC)cmds(01 02 03 07 0C E3 F3)vcp(02 04 05 08 10 12 14(05 08 0B 0C) 16 18 1A 52 60(11 12 0F ) 62 87 8D CC mswhql(1)mccs_ver(2.0)asset_eep(32)mpu_ver(01))
DP:   (prot(monitor)type(lcd)model(SEC)cmds(01 02 03 07 0C E3 F3)vcp(02 04 05 06 08 0E 10 12 14(05 08 0B 0C) 16 18 1A 1E 20 30 3E 52 60(11 12 0F ) 62 87 8D CC mswhql(1)mccs_ver(2.0)asset_eep(32)mpu_ver(01))
```

## Экспериментальные результаты

### DDC/CI поведение
- **GetVCP (чтение)** — работает для ВСЕХ кодов (54 из 256 отвечают), whitelist НЕ применяется
- **SetVCP (запись)** — Windows API возвращает OK, но монитор **молча игнорирует** запись в скрытые коды. GetVCP иногда показывает изменённое значение, но дисплей не меняется
- Профиль SEC активен, профиль выбирается через `SecConfModel_GetModelType`

### VCP Full Scan (54 кода отвечают)
```
Код    PBP OFF   PBP ON    Описание
───────────────────────────────────────────────────
0x02   255/0     255/0     New Control Value
0x08   0/0       0/0       Restore Factory Color
0x09   120/1     120/1     ?
0x0A   1/2       1/2       Color Saturation
0x0C   1/2       1/2       ?
0x0D   3/6       3/6       ?
0x0F   3/6       3/6       ?
0x10   253/50    253/50    Brightness
0x12   50/50     50/50     Contrast
0x14   253/4     253/4     Select Color Preset
0x16   50/100    50/100    Video Gain (Red)
0x18   50/100    ПРОПАЛ    Video Gain (Green) ← пропадает в PBP!
0x1A   50/100    50/100    Video Gain (Blue)
0x23   2/3       2/3       ?
0x25   4/23      4/23      ?
0x2B   1/1       1/1       ?
0x2C   1/1       1/1       ?
0x2D   253/10    253/10    Flat Panel Sub-Pixel Layout
0x2E   255/3     255/3     ?
0x2F   253/10    253/10    Flat Panel Display Technology
0x60   15/18     15/18     Input Source
0x62   50/100    50/100    Audio Speaker Volume
0x87   10/20     10/20     Sharpness
0x8D   0/255     0/255     Audio Mute
0xB0   0/0       0/0       ?
0xB6   3/9       3/9       ?
0xC6   1/1       1/1       ?
0xC8   5/16      5/16      ?
0xC9   1/1       1/1       ?
0xCA   2/2       2/2       ?
0xCC   9/38      9/38      OSD Language
0xD6   0/0       0/0       ?
0xDB   0/9       0/9       ?
0xDC   8/255     8/255     ?
0xDF   512/514   512/514   ?
0xE0   0/0       0/0       Samsung Custom
0xE1   0/0       0/0       ?
0xE2   13761/127 13760/127 Samsung Custom ← меняется при PBP!
0xE3   4096/20817          Samsung Custom
0xE4   0/1       0/1       Samsung Custom (binary toggle)
0xE5   0/1       0/1       ?
0xE6   0/0       0/0       ?
0xE8   нестаб.   нестаб.   PBP Toggle (не всегда читается)
0xE9   0/1       0/1       PIP Source Select
0xEB   160/177   160/177   Samsung Custom
0xEC   0/0       0/0       ?
0xED   253/7     0/7       Samsung Custom ← меняется при PBP!
0xEE   253/3     8669/3    Samsung Custom ← меняется при PBP!
0xEF   253/16383 8912/16383 Samsung Custom ← меняется при PBP!
0xF2   17/1      17/1      Samsung Custom
0xF5   0/0       0/0       ?
0xF7   0/3       0/3       ?
0xFC   0/15      0/15      Samsung Custom
0xFD   0/254     0/254     ?
0xFE   1/2       1/2       ?
```

### Коды реагирующие на PBP (OSD toggle)
| Код  | PBP OFF | PBP ON | Интерпретация |
|------|---------|--------|---------------|
| 0x18 | 50/100  | пропал | Green Gain отключается |
| 0xE2 | 13761   | 13760  | Минимальное изменение |
| 0xED | 0       | 253    | Значительное изменение |
| 0xEE | 8669    | 253    | Значительное изменение |
| 0xEF | 8912    | 253    | Значительное изменение |
| 0xE8 | нестаб. | нестаб.| Иногда отвечает, иногда нет |

### Результаты SetVCP тестов
- `SetVCP E8=0/1` — API OK, GetVCP меняется, **экран НЕ меняется**
- `SetVCP ED=253` — API OK, GetVCP НЕ меняется, экран НЕ меняется
- Вывод: **SetVCP для скрытых кодов полностью заблокирован firmware whitelist**

### Наблюдение: окно после прошивки
После прошивки firmware через USB flash (service порт) — программа мониторинга DDC/CI **временно показывает больше VCP кодов** (вероятно, активируется LEMON24 профиль). Через несколько секунд возвращается SEC профиль.

## Файл прошивки
- **Формат:** NVTSC_IMG (Novatek Scaler Image)
- **Файл:** `M-D9149GGAA-1003.2[9224].img`
- **Размер:** 3,124,576 байт (0x2FAD60)
- **Архитектура:** 8051 (extended, с банкированной памятью, 16K банки, base 0x40)
- **Чип:** Novatek NT68500
- **EXE-файл:** `G91SD_S49DG91xS.exe` — драйверный инсталлятор (UPX-packed EGGA), НЕ содержит прошивку

## Ключевые смещения в файле прошивки

### Capability strings (4 штуки, последовательно)
| Профиль | Тип | Offset | Длина |
|---------|-----|--------|-------|
| LEMON24 | HDMI | 0x1B70E8 | 228 |
| LEMON24 | DP | 0x1B71D0 | 246 |
| SEC | HDMI | 0x1B72C8 | 182 |
| SEC | DP | 0x1B7380 | 200 |

### VCP Descriptor Table (0x1B7000)
Внутренняя таблица: 33 записи по 6 байт (`00 VCP 00 handler_id 00 max_value`), терминатор `FF FF FF`.
**Это НЕ whitelist для SetVCP** — содержит 18 кодов вне любого профиля, не содержит E8/E9/8D и DP-коды.
Скорее всего OSD adjustment mapping table.

### Ключевые строки функций
| Строка | Offset | Описание |
|--------|--------|----------|
| `SecLibCommon_DddCmdSetVcp` | 0x1B7468 | Главный обработчик SetVCP |
| `SecLibCommon_DdcCmdGetVcp` | 0x1B74B0 | Главный обработчик GetVCP |
| `__setVcpOffTimer` | 0x1B7450 | Сеттер VCP таймера |
| `__setVcpPbpPipSoundSelect` | 0x1B7508 | Сеттер PBP/PIP звука через VCP |
| `APPActionDispatcher->DDCCiEvent` | 0x185181 | Диспатчер DDC/CI событий |
| `DATA_DDCCI OOR` | 0x00EAB6 | "Out of Range" для DDC/CI |
| `SecConfModel_GetModelType` | 0x1B3AD8 | Определение типа модели (SEC/LEMON24) |
| `SecLibScreen_ApplyPIPMode` | в коде | Применение PIP/PBP режима |
| `SecLibScreen_SelectPIPSource` | в коде | Выбор источника PIP |
| `BINGO!!! MAGICKEY!!!!` | 0x1C0050 | FANet UART magic key unlock |
| `%d th key is %c` | 0x1C0038 | Посимвольная проверка magic key |
| `[SecHal System debug Menu]` | 0x1BFB08 | UART debug menu |

### Debug Menu (UART, строки из прошивки)
```
[SecHal System debug Menu]
1. SecHalScaler_IsWakeupByOtherSourceCableConnection()
2. SecHalScaler_GetBootReason()
3. SecHalScaler_IsFakeDPMSOn()
4. SecHalScaler_SetSystemPowerState(SECAPP_APPSTATE_PWR_ON)
5. SecHalScaler_SetSystemPowerState(SECAPP_APPSTATE_FORCE_PWR_SAVING)
6. SecHalScaler_SetSystemPowerState(SECAPP_APPSTATE_PWR_OFF)

[Power boost debug Menu]
1. Turn on/off

[Print level]
1. essential  2. color  3. osd  4. inputTiming  5. appEVT
6. compatibility  7. etc  8. tcon  9. sensor  10. source
11. common  12. sound  13. referenceCodeLog  14. dimming
15. localdimming
20. show all log level value
21-24. set log levels and save eeprom
25. clear All save eerpom

Magic key: BINGO!!! MAGICKEY!!!! unlock serial input.
```

## Выводы анализа

### Как SetVCP валидирует VCP-коды
**Вариант A подтверждён: Capability string = whitelist.**

Доказательства:
1. SetVCP заблокирован точно для кодов отсутствующих в SEC профиле
2. GetVCP не проверяет whitelist — читает все 54 кода
3. VCP descriptor table (0x1B7000) не совпадает ни с одним профилем — не она фильтрует
4. Handler'ы для скрытых кодов существуют (E8/E9 имеют `__setVcpPbpPipSoundSelect`)
5. Профиль выбирается через `SecConfModel_GetModelType`
6. После прошивки временно виден LEMON24 профиль

### Банкирование памяти
- 16K банки, base offset 0x40
- Fixed bank: 0x0040-0x4040 → code 0x0000-0x3FFF
- Bank N: 0x0040 + N*0x4000 → code 0x4000-0x7FFF
- Строки ссылаются через непрямую адресацию (не простой MOV DPTR), что затрудняет xref-анализ без Ghidra

### Magic Key
Код проверки в другом банке, символы ключа не извлечены. Требуется Ghidra с настроенным банкированием.

## План действий

### Путь 1: UART Debug (основной)
**Статус: ожидание железа**
- CH340G USB-UART адаптер — заказан, доставка завтра
- Type-C breakout board — заказан, доставка сегодня/завтра
- Подключение: CH340G TX→RX, RX→TX, GND→GND через breakout к порту "service"
- Параметры: 115200 8N1 (стандарт Novatek)
- Цель: получить доступ к debug menu, сменить профиль SEC→LEMON24 или найти magic key

### Путь 2: Ghidra (параллельно)
- Загрузить .img как Raw Binary, 8051, base 0x0000
- Настроить 16K banking
- Найти SecLibCommon_DddCmdSetVcp через xrefs
- Извлечь magic key из кода проверки
- Определить точный механизм whitelist

### Путь 3: Патч capability string (рискованный, отложен)
- Добавить E8 E9 в SEC HDMI/DP cap strings
- Риски: checksum, сдвиг данных, брик монитора
- Только после полного понимания формата через Ghidra

## Утилиты

### device_monitor.py
Мониторит подключение/отключение USB/COM устройств в реальном времени. Звуковые оповещения.
```
python device_monitor.py
```

### pbp_hammer.py
SetVCP brute-forcer + VCP scanner. Звук только при реальном подтверждённом изменении.
```
python pbp_hammer.py --scan --monitor 0          # Полный скан VCP
python pbp_hammer.py --monitor 0 --code 0xE8 --value 1 --interval 0.5  # Hammer mode
```

### fw_analyze.py
8051 дизассемблер для анализа прошивки.
```
python fw_analyze.py M-D9149GGAA-1003.2[9224].img
```
