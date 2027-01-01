#!/usr/bin/env python3
"""Tests for the Most Recently Used (MRU) collector."""

import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from winregrc import errors
from winregrc import mru

from tests import test_lib


class MostRecentlyUsedCollectorTest(test_lib.BaseTestCase):
    """Tests for the Most Recently Used (MRU) collector."""

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_CURRENT_USER"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("RecentDocs")
        registry_file.AddKeyByPath(
            "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer", registry_key
        )

        value_data = b"a\x00\x00\x00"
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "MRUList", data=value_data, data_type=dfwinreg_definitions.REG_BINARY
        )
        registry_key.AddValue(registry_value)

        value_data = "MyFile.txt\x00".encode("utf_16_le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "a", data=value_data, data_type=dfwinreg_definitions.REG_BINARY
        )
        registry_key.AddValue(registry_value)

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)
        return registry

    _EXPLORER_PATH = "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer"

    _STRING_DATA = "ab\0".encode("utf-16-le")

    def _CollectKey(self, list_name, parent_key_path, name, value_data, debug=False):
        """Collects the MRU entries of a single MRU key.

        Args:
          list_name (str): "MRUList" or "MRUListEx".
          parent_key_path (str): path of the parent key.
          name (str): name of the key.
          value_data (bytes): data of the MRU entry.
          debug (Optional[bool]): True to write debug output.

        Returns:
          tuple[MostRecentlyUsedCollector, str]: collector and debug output.
        """
        if list_name == "MRUList":
            entry_name = "a"
            list_data = "a\0".encode("utf-16-le")
        else:
            entry_name = "0"
            # Entry 1 followed by entry 0 and the end of list marker.
            list_data = b"".join([b"\x01\x00\x00\x00", bytes(4), b"\xff\xff\xff\xff"])

        values = [test_lib.CreateBinaryValue(list_name, list_data)]
        # Values that are not MRU entries.
        values.extend(
            test_lib.CreateBinaryValue(other_name, b"\x01\x00")
            for other_name in ("NodeSlot", "NodeSlots", "ViewStream")
        )
        values.append(test_lib.CreateBinaryValue(entry_name, value_data))

        registry_key = test_lib.CreateRegistryKey(name, values=values)
        registry = test_lib.CreateRegistry(
            ("HKEY_CURRENT_USER", [(parent_key_path, registry_key)])
        )

        output_writer = test_lib.TestOutputWriter()
        collector_object = mru.MostRecentlyUsedCollector(
            debug=debug, output_writer=output_writer
        )

        self.assertTrue(collector_object.Collect(registry))
        self.assertEqual(len(collector_object.mru_entries), 1)

        mru_entry = collector_object.mru_entries[0]
        self.assertEqual(mru_entry.value_name, entry_name)
        self.assertTrue(mru_entry.key_path.endswith(f"\\{name:s}"))

        return collector_object, "".join(output_writer.output)

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        test_output_writer = test_lib.TestOutputWriter()
        collector_object = mru.MostRecentlyUsedCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertTrue(result)

        test_output_writer.Close()

        self.assertEqual(len(collector_object.mru_entries), 1)

        mru_entry = collector_object.mru_entries[0]
        self.assertIsNotNone(mru_entry)
        self.assertEqual(mru_entry.string, "MyFile.txt")

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        test_output_writer = test_lib.TestOutputWriter()
        collector_object = mru.MostRecentlyUsedCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertFalse(result)

        test_output_writer.Close()

        self.assertEqual(len(collector_object.mru_entries), 0)

    def testCollectShellItems(self):
        """Tests the Collect function with shell items and shell item lists."""
        for list_name in ("MRUList", "MRUListEx"):
            for parent_key_path, name, is_list in (
                ("\\Software\\Microsoft\\Windows\\Shell", "BagMRU", False),
                (self._EXPLORER_PATH, "StreamMRU", True),
            ):
                collector_object, output = self._CollectKey(
                    list_name, parent_key_path, name, b"item data", debug=True
                )
                mru_entry = collector_object.mru_entries[0]
                self.assertIsNone(mru_entry.string)

                if is_list:
                    self.assertEqual(mru_entry.shell_item_list_data, b"item data")
                    self.assertIsNone(mru_entry.shell_item_data)
                    self.assertIn("Shell item list data\n", output)
                else:
                    self.assertEqual(mru_entry.shell_item_data, b"item data")
                    self.assertIsNone(mru_entry.shell_item_list_data)
                    self.assertIn("Shell item data\n", output)

                self.assertIn(f"\\{name:s}\nValue: ", output)

    def testCollectStrings(self):
        """Tests the Collect function with strings."""
        for list_name in ("MRUList", "MRUListEx"):
            collector_object, output = self._CollectKey(
                list_name,
                self._EXPLORER_PATH,
                "RunMRU",
                self._STRING_DATA + b"trailing",
                debug=True,
            )
            self.assertEqual(collector_object.mru_entries[0].string, "ab")
            self.assertIn(": ab\n", output)
            self.assertIn("Trailing data\n", output)

    def testCollectStringsWithShellItems(self):
        """Tests the Collect function with strings followed by shell items."""
        for list_name in ("MRUList", "MRUListEx"):
            for parent_key_path, name, attribute_name, description in (
                (
                    self._EXPLORER_PATH,
                    "RecentDocs",
                    "shell_item_data",
                    "Shell item data\n",
                ),
                (
                    f"{self._EXPLORER_PATH:s}\\ComDlg32",
                    "LastVisitedPidlMRU",
                    "shell_item_list_data",
                    "Shell item list data\n",
                ),
            ):
                collector_object, output = self._CollectKey(
                    list_name,
                    parent_key_path,
                    name,
                    self._STRING_DATA + b"item data",
                    debug=True,
                )
                mru_entry = collector_object.mru_entries[0]
                self.assertEqual(mru_entry.string, "ab")
                self.assertEqual(getattr(mru_entry, attribute_name), b"item data")
                self.assertIn(description, output)
                self.assertIn(": ab\n", output)

                # Without data after the string.
                collector_object, output = self._CollectKey(
                    list_name,
                    parent_key_path,
                    name,
                    self._STRING_DATA,
                    debug=True,
                )
                mru_entry = collector_object.mru_entries[0]
                self.assertEqual(getattr(mru_entry, attribute_name), b"")
                self.assertNotIn(description, output)

    def testCollectUserClasses(self):
        """Tests the Collect function falls back to the user classes key."""
        software_key = test_lib.CreateRegistryKey("Software")
        mru_key = test_lib.CreateRegistryKey(
            "Test",
            values=[
                test_lib.CreateBinaryValue("MRUList", "a\0".encode("utf-16-le")),
                test_lib.CreateBinaryValue("a", self._STRING_DATA),
            ],
        )
        registry = test_lib.CreateRegistry(
            ("HKEY_CURRENT_USER", [("\\", software_key)]),
            ("HKEY_CURRENT_USER\\Software\\Classes", [("\\", mru_key)]),
        )
        collector_object = mru.MostRecentlyUsedCollector()

        result = collector_object.Collect(registry)

        self.assertTrue(result)
        self.assertEqual(
            [entry.string for entry in collector_object.mru_entries], ["ab"]
        )

    def testCollectWithInvalidList(self):
        """Tests the Collect function with invalid MRU list values."""
        for list_name, list_data, expected_error in (
            ("MRUList", b"", "MRUList entries"),
            ("MRUListEx", b"", "MRUListEx entries"),
        ):
            registry_key = test_lib.CreateRegistryKey(
                "Test", values=[test_lib.CreateBinaryValue(list_name, list_data)]
            )
            registry = test_lib.CreateRegistry(
                ("HKEY_CURRENT_USER", [("\\", registry_key)])
            )
            collector_object = mru.MostRecentlyUsedCollector()

            with self.assertRaisesRegex(errors.ParseError, expected_error):
                collector_object.Collect(registry)

            self.assertEqual(collector_object.mru_entries, [])


if __name__ == "__main__":
    unittest.main()
