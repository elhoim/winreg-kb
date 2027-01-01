#!/usr/bin/env python3
"""Tests for the delegate folders collector."""

import unittest

from winregrc import delegatefolders

from tests import test_lib


class DelegateFoldersCollectorTest(test_lib.BaseTestCase):
    """Tests for the delegate folders collector."""

    def testCollect(self):
        """Tests the Collect function."""
        delegate_folders_key = test_lib.CreateRegistryKey(
            "DelegateFolders",
            subkeys=[
                test_lib.CreateRegistryKey(
                    "{GUID1}", values=[test_lib.CreateStringValue("", "Name")]
                ),
                test_lib.CreateRegistryKey("{GUID2}"),
            ],
        )
        explorer_key = test_lib.CreateRegistryKey(
            "Explorer",
            subkeys=[
                test_lib.CreateRegistryKey("Advanced"),
                test_lib.CreateRegistryKey(
                    "Desktop",
                    subkeys=[
                        test_lib.CreateRegistryKey(
                            "NameSpace", subkeys=[delegate_folders_key]
                        )
                    ],
                ),
            ],
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [("\\Microsoft\\Windows\\CurrentVersion", explorer_key)],
            )
        )
        collector_object = delegatefolders.DelegateFoldersCollector()

        folders = list(collector_object.Collect(registry))

        self.assertEqual(
            [(folder.identifier, folder.name, folder.namespace) for folder in folders],
            [("{GUID1}", "Name", "Desktop"), ("{GUID2}", None, "Desktop")],
        )

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        collector_object = delegatefolders.DelegateFoldersCollector()

        folders = list(collector_object.Collect(test_lib.CreateRegistry()))
        self.assertEqual(folders, [])


if __name__ == "__main__":
    unittest.main()
