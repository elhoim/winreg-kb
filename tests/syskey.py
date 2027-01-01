#!/usr/bin/env python3
"""Tests for the system key (syskey) collector."""

import unittest

from winregrc import syskey

from tests import test_lib


class SystemKeyCollectorTest(test_lib.BaseTestCase):
    """Tests for the system key (syskey) collector."""

    def testCollect(self):
        """Tests the Collect function."""
        collector_object = syskey.SystemKeyCollector()

        result = collector_object.Collect(test_lib.CreateSystemKeyRegistry())

        self.assertTrue(result)
        # The class names are the bytes 0 to 15, hence the boot key is the order
        # in which the bytes are descrambled.
        self.assertEqual(
            collector_object.system_key.boot_key,
            bytes([8, 5, 4, 2, 11, 9, 13, 3, 0, 6, 1, 12, 14, 10, 15, 7]),
        )

    def testCollectWithMissingData(self):
        """Tests the Collect function with missing keys or class names."""
        lsa_keys = [
            test_lib.CreateRegistryKey("Lsa"),
            test_lib.CreateLSAKey(
                class_names=("00010203", "04050607", "08090a0b", None)
            ),
        ]
        registries = [test_lib.CreateSystemKeyRegistry(lsa_key) for lsa_key in lsa_keys]
        registries.extend([test_lib.CreateRegistry(), test_lib.ErrorRegistry()])

        for registry in registries:
            collector_object = syskey.SystemKeyCollector()

            result = collector_object.Collect(registry)

            self.assertFalse(result)
            self.assertIsNone(collector_object.system_key)


if __name__ == "__main__":
    unittest.main()
