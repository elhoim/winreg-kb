#!/usr/bin/env python3
"""Tests for the hexadecimal representation functions."""

import unittest

from winregrc import hexdump

from tests import test_lib as shared_test_lib


class HexdumpTest(shared_test_lib.BaseTestCase):
    """Tests for the hexadecimal representation functions."""

    def testHexdump(self):
        """Tests the Collect function."""
        hexdump.Hexdump(b"")

        hexdump.Hexdump(b"\x00\x01\x02\x03\x04\x05\x06")

        hexdump.Hexdump(b"\x00\x01\x02\x03\x04\x05\x06\x07\x08")

        hexdump.Hexdump(
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
        )

        hexdump.Hexdump(
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
        )

    def testHexdumpWithString(self):
        """Tests the Hexdump function with a string."""
        self.assertEqual(hexdump.Hexdump("AB"), hexdump.Hexdump(b"AB"))

    def testHexdumpWithRepeatedLines(self):
        """Tests the Hexdump function with repeated lines."""
        lines = hexdump.Hexdump(bytes(48)).split("\n")

        # The last line is written even if it is the same as the one before.
        self.assertEqual(lines[1], "...")
        self.assertTrue(lines[2].startswith("0x00000020  00 00"))


if __name__ == "__main__":
    unittest.main()
