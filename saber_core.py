"""
saber_core.py - low-level lighting protocol for SONiX 0C45:8006 keyboards.

EXPERIMENTAL. The command family (04 18 / 04 13 / 04 02 / 04 F0 over 64-byte
HID feature reports on interface 0) is known from public reverse-engineering
notes of other keyboards that share the generic 0C45:8006 USB ID. It has only
been verified on one Gamepower Saber RGB (static colour). Other keyboards that
share this ID may use a different layout, so before writing anything this module
checks the HID report descriptor and verifies the checksum the keyboard returns.

Every successful write is stored in the keyboard's own memory. Do not use this
for animations or rapid updates.
"""
import time

VID, PID = 0x0C45, 0x8006
DELAY = 0.03          # seconds between packets (10 ms makes ~40% of writes fail)
RETRY_WAIT = 0.5      # seconds before the second attempt
PAYLOAD_LEN = 0x480
# End of the HID report descriptor of interface 0 (64-byte feature report)
DESC_TAIL = bytes.fromhex("09001580257f75089540b102c0")

# Mode numbers/names come from another keyboard's software and may differ here.
MODES = {
    1: "Static", 2: "Colorful", 3: "Falling", 4: "Glittering", 5: "Breath",
    6: "Spectrum", 7: "Volcano", 8: "Scrolling", 9: "Rolling", 10: "Pinwheel",
    11: "Explode", 12: "Launch", 13: "Ripples", 14: "Flowing", 15: "Sine wave",
    16: "Tilt", 17: "Shuttle", 18: "Single on", 19: "Single off",
}


class SaberError(Exception):
    """Problems the user can act on (missing package, keyboard not found...)."""


def _hid(hid_module=None):
    if hid_module is not None:
        return hid_module
    try:
        import hid
    except ImportError as e:
        raise SaberError("The 'hidapi' package is missing. Install it with: "
                         "pip install hidapi") from e
    if not hasattr(hid, "enumerate"):
        raise SaberError("The wrong 'hid' package is installed. Run: "
                         "pip uninstall hid  and then  pip install hidapi")
    return hid


# ---------------------------------------------------------------- payload ---

def _entry(mode, rgb, spectrum, brightness, speed, direction=0):
    e = bytearray(16)
    e[0] = mode
    e[1], e[2], e[3] = rgb
    e[8] = 1 if spectrum else 0
    e[9] = brightness
    e[10] = speed
    e[11] = direction
    e[14], e[15] = 0xAA, 0x55
    return bytes(e)


def build_payload(mode, rgb, spectrum, brightness, speed):
    if mode not in MODES:
        raise SaberError(f"Unknown mode {mode}")
    if len(rgb) != 3 or any(not 0 <= int(c) <= 255 for c in rgb):
        raise SaberError("rgb must be three values between 0 and 255")
    if not 0 <= brightness <= 5:
        raise SaberError("brightness must be 0..5")
    if not 1 <= speed <= 9:
        raise SaberError("speed must be 1..9")
    rgb = tuple(int(c) for c in rgb)

    buf = bytearray(PAYLOAD_LEN)
    # 0x000: mode table, 20 x 16 bytes (unselected modes get defaults)
    defaults = {1: (255, 255, 255), 2: (0, 255, 255), 3: (255, 0, 0),
                4: (255, 255, 0), 5: (0, 0, 255)}
    for m in range(1, 20):
        e = _entry(m, defaults.get(m, (0xA0, 0x20, 0xF0)), m > 6, 5, 5)
        buf[(m - 1) * 16:m * 16] = e
    selected = _entry(mode, rgb, spectrum, brightness, speed)
    buf[(mode - 1) * 16:mode * 16] = selected
    # 0x200: 144 per-key slots [0x80, R, G, B], all unset
    for i in range(144):
        buf[0x200 + i * 4:0x200 + i * 4 + 4] = bytes([0x80, 0, 0, 0])
    # 0x440: copy of the selected mode entry
    buf[0x440:0x450] = selected
    return bytes(buf)


def checksum(payload):
    return sum(payload) & 0xFFFF


def _pkt(cmd, chunks=None):
    p = bytearray(64)
    p[0], p[1] = 0x04, cmd
    if chunks is not None:
        p[8] = chunks
    return bytes(p)


def build_transaction(payload):
    """List of (label, 64-byte packet, read_back?) in the order they are sent."""
    tx = [("04 18 begin", _pkt(0x18), True),
          ("04 13 header", _pkt(0x13, 0x12), True)]
    for i in range(0, PAYLOAD_LEN, 64):
        tx.append((f"data {i // 64 + 1}/18", payload[i:i + 64], False))
    tx.append(("04 02 end", _pkt(0x02), True))
    tx.append(("04 F0", _pkt(0xF0), True))
    return tx


# ----------------------------------------------------------------- device ---

def find_interfaces(hid_module=None):
    return list(_hid(hid_module).enumerate(VID, PID))


def keyboard_present(hid_module=None):
    return any(d["interface_number"] == 0 for d in find_interfaces(hid_module))


def open_keyboard(hid_module=None):
    hid = _hid(hid_module)
    cands = [d for d in hid.enumerate(VID, PID) if d["interface_number"] == 0]
    if not cands:
        raise SaberError("Keyboard (0C45:8006, interface 0) not found.")
    h = hid.device()
    try:
        h.open_path(cands[0]["path"])
        desc = bytes(h.get_report_descriptor())
    except Exception as e:
        try:
            h.close()
        except Exception:
            pass
        raise SaberError(f"Could not open the keyboard: {e}") from e
    if not desc.endswith(DESC_TAIL):
        h.close()
        raise SaberError("This keyboard's HID descriptor does not match the "
                         "known layout; refusing to write for safety.")
    return h


def _send(h, data, read_back):
    h.send_feature_report(b"\x00" + data)
    time.sleep(DELAY)
    if not read_back:
        return None
    return bytes(h.get_feature_report(0, 65))


def run_transaction(h, payload, log=None):
    log = log or (lambda m: None)
    want = checksum(payload)
    for attempt in (1, 2):
        ok = True
        reply_end = None
        for label, data, rb in build_transaction(payload):
            r = _send(h, data, rb)
            if r is None:
                continue
            status = r[4]  # data byte 3: 01 ok, 00 not ready, FF error
            if label.startswith("04 18") and status != 0x01:
                log(f"{label}: status {status:#04x}, keyboard refused to begin")
                return False
            if label.startswith("04 13") and status == 0xFF:
                log(f"{label}: status 0xFF (error)")
                ok = False
                break
            if label.startswith("04 02"):
                reply_end = r
        if ok and reply_end is not None:
            got = reply_end[5] | (reply_end[6] << 8)
            log(f"attempt {attempt}: expected checksum {want:#06x}, keyboard returned {got:#06x}")
            if got == want:
                return True
        else:
            log(f"attempt {attempt}: transaction aborted")
        time.sleep(RETRY_WAIT)
    return False


def apply_settings(mode, rgb, spectrum, brightness, speed, log=None, hid_module=None):
    """Write one lighting setting. Returns True only if the keyboard confirmed it."""
    payload = build_payload(mode, rgb, spectrum, brightness, speed)
    h = open_keyboard(hid_module)
    try:
        return run_transaction(h, payload, log)
    finally:
        h.close()
