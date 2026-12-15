#!/usr/bin/env python3
"""
saber_cli.py - command-line lighting control for SONiX 0C45:8006 keyboards.
EXPERIMENTAL. Default is a dry run: nothing is sent without --send.

  python saber_cli.py --list-modes
  python saber_cli.py --info                      (read-only diagnostics)
  python saber_cli.py --mode 1 --rgb 00ff00       (dry run)
  python saber_cli.py --mode 1 --rgb 00ff00 --send
"""
import argparse
import sys

import saber_core as core


def parse_rgb(s):
    s = s.lstrip("#")
    if len(s) != 6:
        raise argparse.ArgumentTypeError("use RRGGBB, e.g. ff8800")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def show_info():
    """Read-only: print interfaces and the descriptor of interface 0."""
    ifaces = core.find_interfaces()
    if not ifaces:
        print("No 0C45:8006 device found.")
        return
    for d in ifaces:
        print(f"interface {d['interface_number']}  usage_page {d['usage_page']:#06x}  "
              f"usage {d['usage']:#x}  manufacturer {d.get('manufacturer_string')!r}  "
              f"product {d.get('product_string')!r}")
    import hid
    for d in ifaces:
        if d["interface_number"] == 0:
            h = hid.device()
            h.open_path(d["path"])
            try:
                desc = bytes(h.get_report_descriptor())
                print("interface 0 descriptor:", desc.hex())
                print("matches known layout:", desc.endswith(core.DESC_TAIL))
            finally:
                h.close()
            break


def main():
    ap = argparse.ArgumentParser(description="Saber RGB command line (experimental)")
    ap.add_argument("--list-modes", action="store_true")
    ap.add_argument("--info", action="store_true", help="read-only diagnostics")
    ap.add_argument("--mode", type=int, default=1, choices=sorted(core.MODES))
    ap.add_argument("--rgb", type=parse_rgb, default=(255, 255, 255))
    ap.add_argument("--spectrum", action="store_true")
    ap.add_argument("--brightness", type=int, default=5, choices=range(0, 6))
    ap.add_argument("--speed", type=int, default=5, choices=range(1, 10))
    ap.add_argument("--send", action="store_true", help="actually write to the keyboard")
    a = ap.parse_args()

    try:
        if a.list_modes:
            for k, v in core.MODES.items():
                print(f"{k:2d}  {v}")
            return
        if a.info:
            show_info()
            return

        payload = core.build_payload(a.mode, a.rgb, a.spectrum, a.brightness, a.speed)
        print(f"mode {a.mode} ({core.MODES[a.mode]})  rgb {a.rgb}  spectrum {a.spectrum}  "
              f"brightness {a.brightness}  speed {a.speed}")
        print(f"payload {len(payload):#x} bytes, checksum {core.checksum(payload):#06x}")
        if not a.send:
            print("DRY RUN: nothing was sent. Add --send to write to the keyboard.")
            return

        print("WARNING: this writes to the keyboard's persistent memory (one write).")
        if input("Type YES to continue: ").strip() != "YES":
            print("Cancelled.")
            return
        ok = core.apply_settings(a.mode, a.rgb, a.spectrum, a.brightness, a.speed,
                                 log=print)
        print("Done: the keyboard accepted the setting." if ok else
              "The keyboard did not confirm the write.")
        sys.exit(0 if ok else 1)
    except core.SaberError as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
