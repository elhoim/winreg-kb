#!/usr/bin/env python3
"""Tests for the control panel items collector."""

import unittest

from winregrc import controlpanel_items

from tests import test_lib


class ControlPanelItemsCollectorTest(test_lib.BaseTestCase):
    """Tests for the control panel items collector."""

    def testCollect(self):
        """Tests the Collect function."""
        subkeys = [
            test_lib.CreateRegistryKey(
                "{ABC}", values=[test_lib.CreateStringValue("", "module.dll")]
            ),
            test_lib.CreateRegistryKey("{DEF}"),
            test_lib.CreateRegistryKey("{GHI"),
            test_lib.CreateRegistryKey("JKL}"),
        ]
        namespace_key = test_lib.CreateRegistryKey("NameSpace", subkeys=subkeys)
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [
                    (
                        "\\Microsoft\\Windows\\CurrentVersion\\Explorer\\"
                        "ControlPanel",
                        namespace_key,
                    )
                ],
            )
        )
        collector_object = controlpanel_items.ControlPanelItemsCollector()

        items = list(collector_object.Collect(registry))

        self.assertEqual(
            [(item.identifier, item.module_name) for item in items],
            [("{abc}", "module.dll"), ("{def}", None)],
        )
        self.assertEqual(items[0].alternate_module_names, [])

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        collector_object = controlpanel_items.ControlPanelItemsCollector()

        items = list(collector_object.Collect(test_lib.CreateRegistry()))
        self.assertEqual(items, [])


if __name__ == "__main__":
    unittest.main()
