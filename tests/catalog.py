#!/usr/bin/env python3
"""Tests for the catalog collector."""

import unittest

from winregrc import catalog

from tests import test_lib


class CatalogCollectorTest(test_lib.BaseTestCase):
    """Tests for the catalog collector."""

    def _CreateRootKey(self):
        """Creates a root Windows Registry key for testing.

        Returns:
          dfwinreg.WinRegistryKey: root Windows Registry key.
        """
        subkeys = [
            test_lib.CreateRegistryKey(
                name, values=[test_lib.CreateStringValue(value_name, "data")]
            )
            for name, value_name in (("a", "value"), ("b", "value"), ("c", ""))
        ]
        return test_lib.CreateRegistryKey("root", subkeys=subkeys)

    def testCollect(self):
        """Tests the Collect function."""
        collector_object = catalog.CatalogCollector()

        key_descriptors = list(collector_object.Collect(self._CreateRootKey()))

        self.assertEqual(
            [
                (descriptor.key_path, descriptor.value_descriptors)
                for descriptor in key_descriptors
            ],
            [
                ("\\", []),
                ("\\a", [("value", "REG_SZ")]),
                ("\\b", [("value", "REG_SZ")]),
                ("\\c", [("(default)", "REG_SZ")]),
            ],
        )

    def testCollectWithGroupKeys(self):
        """Tests the Collect function with grouping of keys."""
        collector_object = catalog.CatalogCollector(group_keys=True)

        key_descriptors = list(collector_object.Collect(self._CreateRootKey()))

        self.assertEqual(
            [
                (descriptor.key_path, descriptor.grouped_key_paths)
                for descriptor in key_descriptors
            ],
            [("\\", []), ("\\a", ["\\b"]), ("\\c", [])],
        )


if __name__ == "__main__":
    unittest.main()
