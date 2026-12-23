# Handheld

A personal build. An ESP32-S3 board with a 2.0" screen, speaker and joystick runs a small game console (Snake, Pong, Invaders, Breakout, Tetris, Asteroids and a spinning Globe with rain and two clocks). A phone web app acts as a remote and landscape game controller.

Migrated from AIT Foundry on 23/11/2026. Foundry ran a small Python server. This version has no server: the phone page talks to the board's data store directly.

## How it fits together

```
iPhone (index.html on GitHub Pages)  ──HTTPS──▶  Statevec key-value store  ◀──HTTPS──  ESP32 board (mOS, board/program.py)
         │                                                                                  ▲
         └──── NASA GIBS rain map (fetched by the phone, packed, sent as a command) ──────────┘
Claude / tools/board.py ──HTTPS──▶ Statevec (status, readings, push program, commands)
```

- **Board program:** `board/program.py` is the source of truth. The board picks up new code within a few seconds of a push.
- **Phone app:** `index.html`, served by GitHub Pages. You paste the private board link once on the phone and it stays in that browser's storage. The page itself holds no keys, so the repo can be public.
- **Maintenance tool:** `tools/board.py` reads status, pushes programs (backing up the live one first and restoring it if the new one crashes), rolls back and sends commands. It reads the board link from `BOARD_LINK` or `private/board-link.txt`.

## Files

| Path | What it is |
|---|---|
| `index.html` | Phone app: an "On the handheld" panel, game tiles that start a game on the board, a Controller tile that opens the landscape controller, settings, board link setup. `#snake` etc. in the address starts that game (used by the widget) |
| `manifest.webmanifest`, `icon*.svg/png` | Home Screen name and icon |
| `board/program.py` | Current board program |
| `board/original.py` | mOS starter program, the clean restore point |
| `board/archive/program-with-kart-and-morse.py` | Earlier version with Kart, Morse and Disco, kept for reference |
| `tools/board.py` | Command-line tool for status, push, rollback and commands |
| `private/` | Gitignored. Board link and program backups. Never commit |

## Hardware and pins

From the board program. GPIO 19, 20 and 26 to 37 are off limits on this board.

| Part | Pins |
|---|---|
| Screen, ST7789 240 × 320 | DC 39, CS 47, CLK 41, SDA 40, backlight 42 |
| Audio codec (I²C address 0x18 or 0x19) | SDA 1, SCL 2, PA_EN 48, DIN 12, WS 13, BCLK 14, MCLK 38 |
| Joystick | X 4, Y 5, press 6. Power from 3V3, not 5V |
| Boot button | 0 |

## Data sources

| Data | Source | Notes |
|---|---|---|
| Board status, readings, program, commands | Statevec, via the board's private card | Rate-limited. The app polls the feed every 12 s, every 2.5 s with the controller open |
| Rain on the globe | NASA GIBS WMS, layer `IMERG_Precipitation_Rate`, 96 × 48 global PNG | The app tries hourly snapshots from 2 to 59 hours back and uses the newest one with data |
| Rain intensity bands | Colour thresholds on the GIBS palette, carried over from the Foundry build | **Needs verification.** These are colour cut-offs, not calibrated mm/h values |
| Globe clocks | The board's own internet time (NTP), plus the time the app sends with each game start | Daylight-saving rules for Sydney (first Sunday in October to first Sunday in April) and London (last Sunday in March to last Sunday in October) |
| Land outline on the globe | 96 × 48 bitmap embedded in the program, carried over from Foundry | Origin not recorded. Needs verification if it matters. The widget uses the same map |
| Day and night on the globe | The point under the sun, from the approximate solar coordinates of the US Naval Observatory, worked out on the board from its clock | Checked against PyEphem: within 0.02° for 2026 to 2028, also at the board's 32-bit precision |
| Sunrise and sunset (widget, extra large) | Same sun position, sun 0.833° below the horizon | Spot-checked for 22/12/2026: Sydney 05:41 to 20:06, London 08:04 to 15:54 |

## Command format

Every command is `{"seq": n+1, ...}` written to the command key after reading the current `seq`. The board acknowledges by setting `ack` in its status.

| Fields | Effect |
|---|---|
| `menu: 1` | Back to the menu |
| `<game>: 1, cfg: 1` | Start a game (`snake`, `pong`, `invaders`, `breakout`, `tetris`, `asteroids`, `globe`) |
| `in: u/d/l/r/p/b, n: 1–8` | Tap a direction, press (`p`) or B (`b`, zoom out on the Globe) |
| `hd: u/d/l/r/""` | Hold a direction for 3 s, refreshed every 1.5 s by the app |
| `fx, fy, sw, sd, js` | Flip left/right, flip up/down, swap axes, sound, physical joystick (0 or 1) |
| `pr, prt` | Packed rain grid (base64, 2 bits per cell) and its time |
| `ut, sy, ld` | Unix time and whole-hour UTC offsets for Sydney and London |
| `soundlab: 1` | Plays the eight sound set-ups with TRY 1 to TRY 8 on screen |
| `sndtest: 1` | Plays three set-ups (BCLK clock, PWM clock, BCLK again) from a fresh start, TEST 1 to TEST 3 on screen |
| `jtest: 1` | Shows live joystick X, Y and press values for 12 s |

## Conventions

- Board code: MicroPython, `mos` is provided. Every loop waits with `mos.sleep()` or `mos.every()`. No bare `except:`. Post readings at most a few times a second.
- Push board changes with `tools/board.py push board/program.py`, then commit the same file, so the repo always matches the board.
- Design language: personal build, so `my-design-language.md` applies. The current look was carried over from Foundry and hasn't been checked against it yet.
- UI copy follows H's writing rules: British English, no em dashes.

## Known gaps

- At the end of the Foundry work the board had gone offline after a program update, and the screen was blank. It needs a power cycle and a status check.
- In-game sound is silent. On 23/11/2026 the same set-ups that played in the Foundry sound test were also silent, and the codec still answers on I²C (0x18). The status light isn't on the amplifier pin (`mos.led.pin` reports none). Likely physical: module seating, speaker wiring or power.
- Storm data now refreshes only when Globe is opened from the app or you tap "Update globe storms". Foundry refreshed it every 30 minutes.
- Globe clocks: confirmed on 23/11/2026 that the board fetches internet time itself at boot (readings show `ck: ntp`). `ck: app` means the app's time was used last.
- On iPhone, a Home Screen app keeps its own storage, separate from Safari. Paste the board link inside the Home Screen app.

## QA note

23/11/2026, migration build.

Checked:
- Phone app loaded in headless Chrome against a mock Statevec: setup, saving the link, status, tiles, settings toggles, controller layout in landscape and portrait, command sequence numbers and the game-start command shape.
- Rain packing: the browser decoder gives the same bytes as the Foundry server's Python decoder on a test image.
- Daylight-saving maths for the board clocks against Python's time zone database, every half hour from 2024 to 2027, no mismatches.
- Board program parses as Python, no bare `except:`, and the repo has no keys or board links in it.

Not checked:
- Storm refresh from the iPhone app (rain on the globe) not yet confirmed on the screen.

Checked later, 23/11/2026: board running the migrated program and posting readings; iPhone app connects and starts games from GitHub Pages; board clock from internet time.

23/12/2026, select-then-controller update.

Checked in headless Chrome against a mock data store: tapping a game starts it and marks its tile On screen without opening the controller; the panel shows the game, its state and score; the Controller tile opens on the game on screen and sends nothing by itself; Close keeps the game, Menu returns the board to its menu; a `#globe` link starts Globe; the saved board link now survives the store having no readings (before, it was wiped and setup shown). Not checked on an iPhone.

23/12/2026, globe and widget update.

- Board Globe: night side shaded (darker sea and land), with Sydney and London marked and labelled in yellow. Checked the shading in a stand-in renderer at 00:19, 06:00 and 12:00 UTC (night, dawn edge, day as expected), pushed and confirmed running on the board.
- App: tiles made compact so the whole home screen fits an iPhone screen in Safari without scrolling (checked at 390 × 664).
- Widget (`widget/`): now a globe in the handheld's look, with no outside data: dotted land, night side, both cities, live Sydney and London clocks, and in extra large today's sunrise, sunset and daylight. Passed the widget checker in all sizes. Not checked on an iPhone. Rain isn't shown in the widget, because the widget can't decode NASA's map images.
