#!/usr/bin/env python3
"""Tests for the Windows versions."""

import unittest

from winregrc import versions

from tests import test_lib


class WindowsVersionsTest(test_lib.BaseTestCase):
    """Tests for the Windows versions."""

    def testKeyFunction(self):
        """Tests the KeyFunction function."""
        self.assertEqual(
            versions.WindowsVersions.KeyFunction("Windows 7"), (2009, "Windows 7")
        )
        self.assertEqual(
            versions.WindowsVersions.KeyFunction("Unknown"), (9999, "Unknown")
        )


if __name__ == "__main__":
    unittest.main()
