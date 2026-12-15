# Saber RGB (unofficial)

![Saber RGB](assets/screenshot.png)

A small Windows app to control the lighting of the **Gamepower Saber RGB**
mechanical keyboard (USB ID `0C45:8006`) without Fn-key shortcuts. The keyboard
has no official software.

> **Experimental.** Verified on one keyboard (Gamepower Saber RGB, blue switch):
> static colour works. Other effects are untested and their names/numbers may not
> match your keyboard. Not affiliated with Gamepower or SONiX. Use at your own risk.

## Download

Get `SaberRGB-Setup-x.y.z.exe` (installer) or `SaberRGB.exe` (portable) from the
[Releases](../../releases) page.

The files are not code-signed, so Windows SmartScreen may warn you
("Windows protected your PC" → *More info* → *Run anyway*). If you prefer, run
from source (below) or build the exe yourself.

## Features

- Pick an effect, colour (presets or custom, or full spectrum), brightness, speed
- Shows whether the keyboard is connected
- Safety checks before every write: the HID report descriptor must match, and the
  checksum returned by the keyboard must match the data that was sent
- Writes are rate-limited (the keyboard stores every write in its own memory)

## Run from source

Requires Python 3.9+ (with tkinter, included in the standard Windows installer).

```
pip install -r requirements.txt
python saber_gui.py
```

Command line (dry run by default, nothing is sent without `--send`):

```
python saber_cli.py --list-modes
python saber_cli.py --info                         # read-only diagnostics
python saber_cli.py --mode 1 --rgb 00ff00          # dry run
python saber_cli.py --mode 1 --rgb 00ff00 --send   # really write
```

## Build the exe and installer

- **Automatically:** push a tag such as `v0.2.0`; the GitHub Actions workflow
  (`.github/workflows/build.yml`) builds `SaberRGB.exe` and the installer and
  attaches them to a release.
- **Locally:** run `build.bat` (creates `dist\SaberRGB.exe`), then open
  `installer\SaberRGB.iss` in [Inno Setup 6](https://jrsoftware.org/isinfo.php)
  and press *Compile* (creates `dist\SaberRGB-Setup-*.exe`).

## Important notes

- **Every write is stored in the keyboard's own memory.** Don't script animations
  with it.
- **Edge light strip:** the strip around the keyboard cycles through its own
  built-in patterns with **Fn + Page Down** (three animated rainbow patterns, then
  two single-colour states). This app does **not** control it: applying a colour
  here changes the key backlight only (tested on one Gamepower Saber RGB). It looks
  like a separate setting inside the firmware. If you know how it can be
  controlled, please open an issue.
- Many cheap keyboards share the generic `0C45:8006` ID with *different* firmware.
  If your keyboard's descriptor doesn't match, the app refuses to write. Run
  `python saber_cli.py --info` (read-only) and include the output in a
  [hardware report](../../issues/new?template=hardware-report.md).
- If lighting looks wrong after a failed write, unplug and replug the keyboard.
- Not tested: macOS, Linux.

## How it works

The keyboard exposes a 64-byte HID feature report (no report ID) on interface 0.
A lighting update is one transaction: `04 18` (begin), `04 13` (header), 18 data
chunks of 64 bytes (mode table, per-key slots), `04 02` (end; the reply contains a
16-bit sum of the data), `04 F0`. Packets are sent 30 ms apart.

This command family was documented by public reverse-engineering work on other
keyboards that use the same chip ID, notably the Cloud Nine C989M OpenRGB driver
notes by BenJonesVA. This project's code was written independently and no code was
copied. Thanks to those authors.

## Status

| Area | Status |
| --- | --- |
| Static colour, brightness | Verified on a Gamepower Saber RGB (blue switch), Windows, Python 3.11 |
| Other effects (names/numbers) | Untested, may differ on your keyboard |
| Edge light strip | Not controllable from this app |
| macOS / Linux | Not tested |

## Contributing

Issues and pull requests are welcome. The most useful contribution is a
[hardware report](../../issues/new?template=hardware-report.md): tell us whether the
app works on your keyboard and attach the output of `python saber_cli.py --info`.

## Tests

```
python -m unittest discover tests
```

The tests use a fake keyboard; no hardware is needed.

## License

MIT, see `LICENSE`. Copyright (c) 2026 Hoykan.
