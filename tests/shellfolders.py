#!/usr/bin/env python3
"""Tests for the Windows shell folders collector."""

import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from winregrc import shellfolders

from tests import test_lib as shared_test_lib


class ShellFoldersCollectorTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows shell folders collector."""

    _GUID1 = "{2227a280-3aea-1069-a2de-08002b30309d}"
    _GUID2 = "{e7de9b1a-7533-4556-9484-b26fb486475e}"
    _LOCALIZED_STRING1 = "@%SystemRoot%\\system32\\prnfldr.dll,-8036"
    _NAME1 = "Printers"

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_LOCAL_MACHINE\\Software"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("CLSID")
        registry_file.AddKeyByPath("\\Classes", registry_key)

        subkey = dfwinreg_fake.FakeWinRegistryKey(self._GUID1)
        registry_key.AddSubkey(self._GUID1, subkey)

        shell_folder_key = dfwinreg_fake.FakeWinRegistryKey("ShellFolder")
        subkey.AddSubkey("ShellFolder", shell_folder_key)

        value_data = self._NAME1.encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        subkey.AddValue(registry_value)

        value_data = self._LOCALIZED_STRING1.encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "LocalizedString", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        subkey.AddValue(registry_value)

        subkey = dfwinreg_fake.FakeWinRegistryKey(self._GUID2)
        registry_key.AddSubkey(self._GUID2, subkey)

        shell_folder_key = dfwinreg_fake.FakeWinRegistryKey("ShellFolder")
        subkey.AddSubkey("ShellFolder", shell_folder_key)

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)
        return registry

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        collector_object = shellfolders.ShellFoldersCollector()

        test_results = sorted(
            collector_object.Collect(registry), key=lambda folder: folder.identifier
        )
        self.assertEqual(len(test_results), 2)

        shell_folder = test_results[0]
        self.assertIsNotNone(shell_folder)
        self.assertEqual(shell_folder.identifier, self._GUID1)
        self.assertEqual(shell_folder.name, self._NAME1)
        self.assertEqual(shell_folder.localized_string, self._LOCALIZED_STRING1)

        shell_folder = test_results[1]
        self.assertIsNotNone(shell_folder)
        self.assertEqual(shell_folder.identifier, self._GUID2)
        self.assertIsNone(shell_folder.name)
        self.assertIsNone(shell_folder.localized_string)

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        collector_object = shellfolders.ShellFoldersCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 0)

    def testCollectWithNameVariants(self):
        """Tests the Collect function with different kinds of names."""
        class_identifier_keys = []
        for identifier, data in (
            ("{1}", "CLSID_Test\0".encode("utf-16-le")),
            # A name that is an ASCII string.
            ("{2}", b"abc"),
            # A name that is not defined in the codepage.
            ("{3}", b"\x81\x81\x81"),
            ("{4}", None),
        ):
            values = []
            if data is not None:
                values.append(shared_test_lib.CreateBinaryValue("", data))
            if identifier == "{1}":
                values.append(
                    shared_test_lib.CreateBinaryValue(
                        "LocalizedString", "Localized\0".encode("utf-16-le")
                    )
                )

            class_identifier_keys.append(
                shared_test_lib.CreateRegistryKey(
                    identifier,
                    subkeys=[shared_test_lib.CreateRegistryKey("ShellFolder")],
                    values=values,
                )
            )

        # A class identifier that is not a shell folder.
        class_identifier_keys.append(shared_test_lib.CreateRegistryKey("{5}"))

        registry = shared_test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [("\\Classes\\CLSID", key) for key in class_identifier_keys],
            )
        )
        collector_object = shellfolders.ShellFoldersCollector()

        results = list(collector_object.Collect(registry))

        self.assertEqual(
            [
                (item.identifier, item.class_name, item.name, item.localized_string)
                for item in results
            ],
            [
                ("{1}", "CLSID_Test", None, "Localized"),
                ("{2}", None, "abc", None),
                ("{3}", None, None, None),
                ("{4}", None, None, None),
            ],
        )


if __name__ == "__main__":
    unittest.main()
