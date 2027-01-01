#!/usr/bin/env python3
"""Tests for the Windows User Assist collector."""

import codecs
import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from winregrc import errors
from winregrc import userassist

from tests import test_lib

_ENTRY_DATA_V3 = bytes(
    bytearray(
        [
            0x01,
            0x00,
            0x00,
            0x00,
            0x06,
            0x00,
            0x00,
            0x00,
            0xB0,
            0xE3,
            0x6E,
            0x4B,
            0x17,
            0x15,
            0xCA,
            0x01,
        ]
    )
)

_ENTRY_DATA_V5 = bytes(
    bytearray(
        [
            0x00,
            0x00,
            0x00,
            0x00,
            0x0C,
            0x00,
            0x00,
            0x00,
            0x11,
            0x00,
            0x00,
            0x00,
            0x20,
            0x30,
            0x05,
            0x00,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0x00,
            0x00,
            0x80,
            0xBF,
            0xFF,
            0xFF,
            0xFF,
            0xFF,
            0x04,
            0xA8,
            0x92,
            0xD2,
            0xAB,
            0x80,
            0xCB,
            0x01,
            0x00,
            0x00,
            0x00,
            0x00,
        ]
    )
)


class TestCodecs:
    """Codecs stub of which rot-13 fails on some characters.

    The rot-13 codec of Python does not raise UnicodeEncodeError, which the
    collector has a fallback for.
    """

    @staticmethod
    def decode(string, encoding):  # pylint: disable=invalid-name
        """Decodes a string.

        Args:
          string (str): string.
          encoding (str): encoding.

        Returns:
          str: decoded string.

        Raises:
          UnicodeEncodeError: if the string contains "!" or a non-ASCII character.
        """
        if "!" in string or not string.isascii():
            raise UnicodeEncodeError(encoding, string, 0, 1, "for testing")

        return codecs.decode(string, encoding)


class UserAssistDataParserTest(test_lib.BaseTestCase):
    """Tests for the User Assist data parser."""

    def testParseEntry(self):
        """Tests the ParseEntry function."""
        data_parser = userassist.UserAssistDataParser()

        data_parser.ParseEntry(3, _ENTRY_DATA_V3)

        data_parser.ParseEntry(5, _ENTRY_DATA_V5)

    def testParseEntryDebug(self):
        """Tests the ParseEntry function with debug output."""
        output_writer = test_lib.TestOutputWriter()
        data_parser = userassist.UserAssistDataParser(
            debug=True, output_writer=output_writer
        )

        entry = data_parser.ParseEntry(3, _ENTRY_DATA_V3)

        self.assertEqual(entry.number_of_executions, 6)
        output = "".join(output_writer.output)
        self.assertIn(": 6\n", output)
        self.assertNotIn("Application focus count", output)

        output_writer.output = []
        entry = data_parser.ParseEntry(5, _ENTRY_DATA_V5)

        self.assertEqual(entry.number_of_executions, 12)
        self.assertEqual(entry.application_focus_count, 17)
        output = "".join(output_writer.output)
        for description, value in (
            ("Number of executions", "12"),
            ("Application focus count", "17"),
            ("Application focus duration", "340000"),
            ("Unknown2", "-1.00"),
            ("Unknown11", "-1.00"),
            ("Unknown12", "0xffffffff"),
        ):
            self.assertRegex(output, f"{description:s}\\t+: {value:s}\n")

    def testParseEntryWithInvalidData(self):
        """Tests the ParseEntry function with invalid data."""
        data_parser = userassist.UserAssistDataParser()

        with self.assertRaisesRegex(errors.ParseError, "size mismatch"):
            data_parser.ParseEntry(3, _ENTRY_DATA_V5)

        with self.assertRaisesRegex(errors.ParseError, "size mismatch"):
            data_parser.ParseEntry(5, _ENTRY_DATA_V3)

        # Unsupported format version.
        with self.assertRaisesRegex(errors.ParseError, "Unable to parse"):
            data_parser.ParseEntry(4, b"")


class UserAssistCollectorTest(test_lib.BaseTestCase):
    """Tests for the Windows User Assist collector."""

    _GUID = "{5E6AB780-7743-11CF-A12B-00AA004AE837}"

    _UEME_CTLSESSION_VALUE_DATA = bytes(
        bytearray([0xB0, 0xA8, 0x50, 0x0E, 0x01, 0x00, 0x00, 0x00])
    )

    _ENTRY_VALUE_DATA = bytes(
        bytearray(
            [
                0x01,
                0x00,
                0x00,
                0x00,
                0x11,
                0x00,
                0x00,
                0x00,
                0x54,
                0x4B,
                0xF6,
                0xD3,
                0x15,
                0x15,
                0xCA,
                0x01,
            ]
        )
    )

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_CURRENT_USER"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey(self._GUID)
        registry_file.AddKeyByPath(
            "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\UserAssist",
            registry_key,
        )

        value_data = b"\x03\x00\x00\x00"
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Version", data=value_data, data_type=dfwinreg_definitions.REG_DWORD
        )
        registry_key.AddValue(registry_value)

        subkey = dfwinreg_fake.FakeWinRegistryKey("Count")
        registry_key.AddSubkey("Count", subkey)

        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "HRZR_PGYFRFFVBA",
            data=self._UEME_CTLSESSION_VALUE_DATA,
            data_type=dfwinreg_definitions.REG_BINARY,
        )
        subkey.AddValue(registry_value)

        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "HRZR_EHACVQY:%pfvqy2%\\Jvaqbjf Zrffratre.yax",
            data=self._ENTRY_VALUE_DATA,
            data_type=dfwinreg_definitions.REG_BINARY,
        )
        subkey.AddValue(registry_value)

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)
        return registry

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        test_output_writer = test_lib.TestOutputWriter()
        collector_object = userassist.UserAssistCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertTrue(result)

        test_output_writer.Close()

        self.assertEqual(len(collector_object.user_assist_entries), 1)

        # TODO: test user assist entry values.

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        test_output_writer = test_lib.TestOutputWriter()
        collector_object = userassist.UserAssistCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertFalse(result)

        test_output_writer.Close()

        self.assertEqual(len(collector_object.user_assist_entries), 0)

    def testCollectDebug(self):
        """Tests the Collect function with debug output."""
        registry = self._CreateTestRegistry()
        output_writer = test_lib.TestOutputWriter()
        collector_object = userassist.UserAssistCollector(
            debug=True, output_writer=output_writer
        )

        result = collector_object.Collect(registry)

        self.assertTrue(result)
        entry = collector_object.user_assist_entries[0]
        self.assertEqual(entry.guid, self._GUID)
        self.assertEqual(entry.name, "UEME_RUNPIDL:%csidl2%\\Windows Messenger.lnk")
        self.assertEqual(
            entry.value_name, "HRZR_EHACVQY:%pfvqy2%\\Jvaqbjf Zrffratre.yax"
        )

        output = "".join(output_writer.output)
        self.assertIn(f": {self._GUID:s}\n", output)
        self.assertIn(": UEME_CTLSESSION\n", output)
        self.assertIn(f": {entry.name:s}\n", output)
        self.assertIn("Value data:", output)

    def testCollectWithoutVersion(self):
        """Tests the Collect function with a GUID key without a Version value."""
        registry = test_lib.CreateRegistry(
            (
                "HKEY_CURRENT_USER",
                [
                    (
                        "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\"
                        "UserAssist",
                        test_lib.CreateRegistryKey(self._GUID),
                    )
                ],
            )
        )
        collector_object = userassist.UserAssistCollector()

        with self.assertLogs(level="WARNING") as log_context:
            result = collector_object.Collect(registry)

        self.assertTrue(result)
        self.assertIn("Missing Version value", log_context.output[0])
        self.assertEqual(collector_object.user_assist_entries, [])

    def testCollectWithDecodeError(self):
        """Tests the Collect function converts per character on a codec error."""
        count_key = test_lib.CreateRegistryKey(
            "Count", values=[test_lib.CreateBinaryValue("n!\xe9o", bytes(16))]
        )
        guid_key = test_lib.CreateRegistryKey(
            self._GUID,
            subkeys=[count_key],
            values=[test_lib.CreateIntegerValue("Version", 3)],
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_CURRENT_USER",
                [
                    (
                        "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\"
                        "UserAssist",
                        guid_key,
                    )
                ],
            )
        )
        collector_object = userassist.UserAssistCollector()

        with test_lib.ReplaceAttribute(userassist, "codecs", TestCodecs):
            result = collector_object.Collect(registry)

        self.assertTrue(result)
        # Only the ASCII characters that can be converted are converted.
        self.assertEqual(
            [entry.name for entry in collector_object.user_assist_entries],
            ["a!\xe9b"],
        )


if __name__ == "__main__":
    unittest.main()
