import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import saber_core as core  # noqa: E402

core.DELAY = 0
core.RETRY_WAIT = 0


class FakeDevice:
    """Behaves like the keyboard: echoes commands, returns the payload checksum."""

    def __init__(self, fail_first=False, bad_descriptor=False):
        self.fail_first = fail_first
        self.bad_descriptor = bad_descriptor
        self.bulk_left = 0
        self.chunks = []
        self.last = None
        self.end_count = 0

    def open_path(self, path):
        pass

    def get_report_descriptor(self):
        return b"\x05\x01" + (b"\x00" if self.bad_descriptor else core.DESC_TAIL)

    def close(self):
        pass

    def send_feature_report(self, data):
        assert len(data) == 65 and data[0] == 0
        d = bytes(data[1:])
        if self.bulk_left > 0:
            self.chunks.append(d)
            self.bulk_left -= 1
            return len(data)
        self.last = d
        if d[1] == 0x13:
            self.bulk_left = 18
            self.chunks = []
        return len(data)

    def get_feature_report(self, report_id, length):
        r = bytearray(65)
        r[1:65] = self.last
        r[4] = 0x01
        if self.last[1] == 0x02:
            self.end_count += 1
            if self.fail_first and self.end_count == 1:
                r[4] = 0xFF
                r[5] = r[6] = 0
            else:
                total = sum(sum(c) for c in self.chunks) & 0xFFFF
                r[5], r[6] = total & 0xFF, total >> 8
        return bytes(r)


class FakeHid:
    def __init__(self, dev):
        self.dev = dev

    def enumerate(self, vid, pid):
        return [{"interface_number": 0, "path": b"fake", "usage_page": 1, "usage": 6}]

    def device(self):
        return self.dev


class CoreTests(unittest.TestCase):
    def test_known_checksum_from_hardware_run(self):
        # Static green, brightness 5, speed 5: the value seen on the real keyboard
        p = core.build_payload(1, (0, 255, 0), False, 5, 5)
        self.assertEqual(len(p), 0x480)
        self.assertEqual(core.checksum(p), 0x7D18)

    def test_input_validation(self):
        for bad in [dict(mode=99), dict(rgb=(0, 0, 300)), dict(brightness=6),
                    dict(speed=0)]:
            args = dict(mode=1, rgb=(0, 0, 0), spectrum=False, brightness=5, speed=5)
            args.update(bad)
            with self.assertRaises(core.SaberError):
                core.build_payload(**args)

    def test_successful_write_sends_exact_payload(self):
        dev = FakeDevice()
        ok = core.apply_settings(1, (0, 255, 0), False, 5, 5, hid_module=FakeHid(dev))
        self.assertTrue(ok)
        self.assertEqual(b"".join(dev.chunks),
                         core.build_payload(1, (0, 255, 0), False, 5, 5))

    def test_retry_after_rejected_first_attempt(self):
        dev = FakeDevice(fail_first=True)
        logs = []
        ok = core.apply_settings(5, (255, 0, 0), False, 3, 4,
                                 log=logs.append, hid_module=FakeHid(dev))
        self.assertTrue(ok)
        self.assertEqual(dev.end_count, 2)

    def test_refuses_unknown_descriptor(self):
        dev = FakeDevice(bad_descriptor=True)
        with self.assertRaises(core.SaberError):
            core.apply_settings(1, (0, 0, 0), False, 5, 5, hid_module=FakeHid(dev))


if __name__ == "__main__":
    unittest.main()
