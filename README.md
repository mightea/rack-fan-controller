# Rack fan controller — rev H

ESPHome fan controller for the 24U rack, designed by **mightea**. One main board (rev H, 134 × 59 mm) in a
double-width (140 mm) 3D-printed tray of the 1U rack. Wired Ethernet, no Wi-Fi. Home Assistant integration
through the ESPHome API.

![Main board rev H, 3D render from KiCad](preview/board-render.png)

![Tray with the board, display and encoder (CAD fit check)](preview/tray_revH_assembly.png)

## Hardware

- **Main board rev H**: carrier for an ESP32-S3-ETH module (Waveshare design, ESP32-S3R8, 16 MB flash, W5500,
  RJ45), plugged into two 1×20 female headers, Ethernet jack overhanging the rear edge.
- **12 V in** on a 5.5 × 2.1 mm barrel jack, reverse-polarity FET, 5 V buck for the module.
- **Four 4-pin PWM fan headers FAN 1–4** (KF2510, keyed). Fans 1 + 2 share one PWM (zone "Top"), fans 3 + 4 the
  other ("Bottom"); every fan has its own tach input. One open-drain MOSFET per zone, so the fans run at full
  speed while the controller is off or restarting. A 2.6 A PTC per zone.
- **SHT40** temperature/humidity sensor on a slotted tongue at the rear edge (I2C 0x44).
- **Display**: 1.9" 170×320 ST7789 IPS module (8 pins) on an XH-8 → Dupont cable.
- **Encoder**: KY-040 module on an XH-5 → Dupont cable.
- **Door contact** (normally open reed switch to GND) on XH-2, piezo buzzer, optional I2C header (XH-4).

### Pins (ESP32-S3)

| Function | GPIO | | Function | GPIO |
|---|---|---|---|---|
| PWM zone A (fans 1+2) | 48 | | Display SCL / SDA | 16 / 18 |
| PWM zone B (fans 3+4) | 17 | | Display DC / RES / BLK | 15 / 40 / 3 |
| Tach fan 1 / 2 / 3 / 4 | 42 / 41 / 39 / 38 | | Encoder CLK / DT / SW | 1 / 2 / 44 |
| I2C SDA / SCL | 47 / 0 | | Door contact | 43 |
| Buzzer | 46 | | Module RGB LED | 21 |

W5500 Ethernet on GPIO 9–14 (fixed by the module). GPIO0 (boot strap) only carries the I2C clock with its
4.7 k pull-up; the module's RUN pin and GPIO45 are not used.

## What else you need

The board comes from JLCPCB with the SMD parts fitted (`production/main_h/`). Everything below is bought
separately. Prices and links are from the November 2026 AliExpress orders.

### Soldered onto the board

| Qty | Part | Ref. | Link |
|---|---|---|---|
| 1 | ESP32-S3-ETH module, plain version without camera or PoE ("Only Main-Board") | – | [AliExpress](https://www.aliexpress.com/item/1005008069448845.html) |
| 2 | 1×20 female pin header, 2.54 mm (socket for the module) | J11, J12 | [AliExpress](https://www.aliexpress.com/item/4001198421663.html) |
| 4 | 4-pin PWM fan header, keyed (KF2510 3+1P / Molex 47053 type) | J21–J24 | [AliExpress](https://www.aliexpress.com/item/1005003241022331.html) |
| 1 | DC-005 barrel jack, 5.5 × 2.1 mm | J1 | [AliExpress](https://www.aliexpress.com/item/1005002631533365.html) |
| 1 | XH2.54 8-pin header, straight | J5 (display) | [AliExpress](https://www.aliexpress.com/item/1005005593342590.html) |
| 1 | XH2.54 5-pin header, straight | J6 (encoder) | [AliExpress](https://www.aliexpress.com/item/1005005593342590.html) |
| 1 | XH2.54 2-pin header, straight | J8 (door) | comes with the 2-pin leads below |
| 1 | TDK PS1240P02BT piezo buzzer, 12.2 mm | BZ1 | [AliExpress](https://www.aliexpress.com/item/1005009329997127.html) |
| (1) | XH2.54 4-pin header, only for an external I2C sensor | J7 | optional |

### Modules and cables

| Qty | Part | Note |
|---|---|---|
| 1 | 1.9" IPS display, 170×320, ST7789, 8 pins (GND VCC SCL SDA RES DC CS BLK), board 62 × 29 mm | the IPS version, not the plain TFT one |
| 1 | KY-040 rotary encoder module (EC11, M7 × 0.75 bushing, nut) | |
| 1 | XH2.54 → Dupont cable, 8-pin, 20 cm (display) | [AliExpress](https://www.aliexpress.com/item/1005003655283848.html) |
| 1 | XH2.54 → Dupont cable, 5-pin, 20 cm (encoder) | same listing |
| 1 | Wired door contact, normally open reed switch + magnet (MC-38 type) | joined to an XH2.54 2-pin lead ([AliExpress](https://www.aliexpress.com/item/32869189894.html)) |
| up to 4 | 12 V 4-pin PWM fans (e.g. Noctua) | |
| 2 per fan | 4-pin PWM fan extension cable, 100 cm, male to female | [AliExpress](https://www.aliexpress.com/item/1005007257460942.html) |
| 1 | 12 V power supply with 5.5 × 2.1 mm plug, at least 2 A for four fans | |
| 1 | Ethernet patch cable | |

### Tray and mounting

| Qty | Part | Note |
|---|---|---|
| ~45 g | Prusament PETG, black, plus a little of an accent colour | tray (`tray/print/tray/`) |
| ~5 g | the same PETG | knob (`Knob - two colour.3mf`) |
| 4 | M3 × 6 mm pan-head screws (no washer on the front-left one) | board on the tray posts |
| 1 | 30 mm piece of 1.75 mm filament | stop pin for the display |
| 2 | small cable ties (up to 3.5 mm wide) | fan cables at the rear |

## Firmware

`esphome/rack-fan-controller.yaml` (ESPHome 2026.11 or newer, ESP-IDF). Copy `esphome/secrets.example.yaml` to
`esphome/secrets.yaml` and fill in an API encryption key (`openssl rand -base64 32`) and an OTA password. Flash
the first time over the module's USB-C socket (under its Ethernet jack); later updates go over the network.

LVGL user interface (home, speed dials, settings, screensaver); problems are shown in yellow **and** in words.
Auto mode sets both zones from the rack temperature; an over-temperature alarm and per-fan "stopped" alarms
sound the buzzer (silence with a knob press or "Silence Alarm"). Fan headers without a fan are switched off
with the "Fan n Installed" switches. The fan RPMs are sent to Home Assistant as one-minute averages.

## Folders

| Path | Content |
|---|---|
| `gen/` | Python scripts that generate the board (`main_board_h.py`), route it (`run.py main_h`), complete the KiCad project with a schematic (`finalize.py`) and write the production files (`export.py`) |
| `kicad/main_h/` | KiCad 7 project of the main board rev H |
| `production/main_h/` | JLCPCB gerbers, BOM and CPL, plus the list of hand-soldered parts with links |
| `tray/` | Tray, front inlay and knob: generator scripts (`tray.py`, `bezel.py`, `knob.py`, `fit_check.py`) and STLs |
| `tray/print/` | PrusaSlicer projects: tray in two colours (black on tool 1, accent on tool 2) and knob |
| `esphome/` | Firmware config and a secrets template |
| `preview/` | Board renders, tray fit check and front preview |

## Tray

Prusament PETG, 0.15 mm, printed front plate down. Assembly order: slide the display in from the right between
the rails behind the window, drop 30 mm of 1.75 mm filament into the hole in the top rail as a stop, then mount
the KY-040 with its bushing nut (header pointing left). Fan cables leave at the rear left and are held with
cable ties on the two bridges behind the board.

## Rebuilding the board

Needs KiCad 7 (`pcbnew` Python module and `kicad-cli`), Java with Freerouting 1.9.0 (set `FREEROUTING_JAR`
to the jar's path) and Python 3. From `gen/`: `python run.py main_h` builds, routes and checks the board, then
`python export.py` writes `production/main_h/`. The tray scripts need `trimesh`, `manifold3d`, `shapely` and
`matplotlib`, plus the blank 70 mm tray STL of the rack (not included, see below).

## Credits and licence

Designed by mightea. The tray is built from the blank 70 mm tray of a 3D-printed 1U rack ("Pi Rack"),
which is not part of this repository; check that design's licence before publishing the tray STLs.

Licence: **non-commercial use only** (see `LICENSE`).

- Hardware, 3D models and documentation (`kicad/`, `production/`, tray STLs and print projects, `preview/`,
  this README): [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), full text in
  `LICENSE-HARDWARE.txt`.
- Software and firmware (`gen/`, the tray scripts, `esphome/`):
  [PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0), full text in
  `LICENSE-SOFTWARE.md`.

For commercial use, contact the author.
