#!/usr/bin/env python3
"""Tests for the Programs Cache information collector."""

import unittest

from dfwinreg import regf as dfwinreg_regf
from dfwinreg import registry as dfwinreg_registry

from winregrc import errors
from winregrc import output_writers
from winregrc import programscache

from tests import test_lib


class TestOutputWriter(output_writers.StdoutOutputWriter):
    """Output writer for testing.

    Attributes:
      text (list[str]): text.
    """

    def __init__(self):
        """Initializes an output writer object."""
        super().__init__()
        self.text = []

    def WriteText(self, text):
        """Writes text to stdout.

        Args:
          text (str): text to write.
        """
        self.text.append(text)


def _Integer(value, size):
    """Formats a little-endian integer.

    Args:
      value (int): value.
      size (int): size in bytes.

    Returns:
      bytes: integer data.
    """
    return value.to_bytes(size, "little")


# A root folder and a file entry shell item followed by the list terminator.
_SHELL_ITEM_LIST_DATA = b"".join(
    [
        _Integer(20, 2),
        b"\x1f\x50",
        bytes(range(16)),
        _Integer(23, 2),
        b"\x32\x00",
        bytes(10),
        b"file.txt\x00",
        bytes(2),
    ]
)


# An entry consists of the data size, the data and a footer with a sentinel.
_ENTRY_DATA = b"".join(
    [_Integer(len(_SHELL_ITEM_LIST_DATA), 4), _SHELL_ITEM_LIST_DATA, b"\x00"]
)


class ProgramsCacheDataParserTest(test_lib.BaseTestCase):
    """Tests for the Programs Cache data parser."""

    def _ParseDebug(self, value_data):
        """Parses value data with debug output.

        Args:
          value_data (bytes): value data.

        Returns:
          str: debug output.
        """
        output_writer = test_lib.TestOutputWriter()
        data_parser = programscache.ProgramsCacheDataParser(
            debug=True, output_writer=output_writer
        )
        data_parser.Parse(value_data)

        return "".join(output_writer.output)

    def testParse(self):
        """Tests the Parse function."""
        data_parser = programscache.ProgramsCacheDataParser()

        with self.assertRaises(errors.ParseError):
            data_parser.Parse(b"")

    def testParseFormats(self):
        """Tests the Parse function with the supported formats."""
        known_folder_identifier = bytes(range(16))

        for header, expected_line in (
            (_Integer(1, 4) + bytes(4) + b"\x00", ": 1\n"),
            (_Integer(9, 4) + _Integer(0x1234, 2), ": 0x00001234\n"),
            (
                _Integer(12, 4) + known_folder_identifier + b"\x00",
                ": 03020100-0504-0706-0809-0a0b0c0d0e0f\n",
            ),
            (
                _Integer(19, 4) + known_folder_identifier + b"\x01",
                ": 03020100-0504-0706-0809-0a0b0c0d0e0f\n",
            ),
        ):
            output = self._ParseDebug(header + _ENTRY_DATA + _ENTRY_DATA)

            self.assertIn(expected_line, output)
            self.assertEqual(output.count("Entry data size"), 2)
            self.assertEqual(output.count("Shell item class type"), 4)
            self.assertIn(": 0x1f\n", output)
            self.assertIn(": file.txt\n", output)
            self.assertNotIn("Trailing data", output)

    def testParseTrailingData(self):
        """Tests the Parse function with trailing data."""
        value_data = _Integer(1, 4) + bytes(4) + b"\x02" + b"trailing"

        output = self._ParseDebug(value_data)

        self.assertRegex(output, "Trailing data offset\\t+: 0x00000009\n")
        self.assertRegex(output, "Trailing data:+\n0x00000000  74 72 61 69 6c 69 6e 67")
        self.assertNotIn("Entry data size", output)

    def testParseWithInvalidData(self):
        """Tests the Parse function with invalid data."""
        data_parser = programscache.ProgramsCacheDataParser()

        for value_data, expected_error in (
            (b"\x01\x00", "header value"),
            (_Integer(2, 4), "Unsupported format"),
            (_Integer(9, 4), "header9 value"),
            (_Integer(9, 4) + b"\x00", "header9 value"),
            (_Integer(1, 4) + bytes(4), "entry footer value"),
            (_Integer(1, 4) + bytes(5) + b"\x01", "entry header value"),
            (_Integer(9, 4) + bytes(2) + _ENTRY_DATA[:-1], "entry footer value"),
        ):
            with self.assertRaisesRegex(errors.ParseError, expected_error):
                data_parser.Parse(value_data)


class ProgramsCacheCollectorTest(test_lib.BaseTestCase):
    """Tests for the Programs Cache information collector."""

    def testCollect(self):
        """Tests the Collect function."""
        test_path = self._GetTestFilePath(["NTUSER.DAT"])
        self._SkipIfPathNotExists(test_path)

        registry = dfwinreg_registry.WinRegistry()

        with open(test_path, "rb") as file_object:
            registry_file = dfwinreg_regf.REGFWinRegistryFile(ascii_codepage="cp1252")
            registry_file.Open(file_object)

            key_path_prefix = registry.GetRegistryFileMapping(registry_file)
            registry_file.SetKeyPathPrefix(key_path_prefix)
            registry.MapFile(key_path_prefix, registry_file)

            test_output_writer = test_lib.TestOutputWriter()
            collector_object = programscache.ProgramsCacheCollector(
                output_writer=test_output_writer
            )

            result = collector_object.Collect(registry)

        self.assertTrue(result)

        test_output_writer.Close()

        # TODO: test program cache values.

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        test_output_writer = test_lib.TestOutputWriter()
        collector_object = programscache.ProgramsCacheCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertFalse(result)

        test_output_writer.Close()

    def testCollectValues(self):
        """Tests the Collect function parses every Programs Cache value."""
        value_data = _Integer(9, 4) + bytes(2) + _ENTRY_DATA
        startpage_key = test_lib.CreateRegistryKey(
            "StartPage",
            values=[test_lib.CreateBinaryValue("ProgramsCache", value_data)],
        )
        startpage2_key = test_lib.CreateRegistryKey(
            "StartPage2",
            values=[
                test_lib.CreateBinaryValue(name, value_data)
                for name in ("ProgramsCache", "ProgramsCacheSMP", "ProgramsCacheTBP")
            ],
        )

        explorer_path = "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer"

        for registry_keys, expected_count in (
            ([startpage_key, startpage2_key], 4),
            ([startpage_key], 1),
        ):
            registry = test_lib.CreateRegistry(
                (
                    "HKEY_CURRENT_USER",
                    [(explorer_path, registry_key) for registry_key in registry_keys],
                )
            )
            output_writer = test_lib.TestOutputWriter()
            collector_object = programscache.ProgramsCacheCollector(
                debug=True, output_writer=output_writer
            )

            result = collector_object.Collect(registry)

            self.assertTrue(result)
            output = "".join(output_writer.output)
            self.assertEqual(output.count("Value data:\n"), expected_count)

    def testCollectWithoutValues(self):
        """Tests the Collect function on keys without Programs Cache values."""
        explorer_path = "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer"
        registry = test_lib.CreateRegistry(
            (
                "HKEY_CURRENT_USER",
                [(explorer_path, test_lib.CreateRegistryKey("StartPage2"))],
            )
        )
        collector_object = programscache.ProgramsCacheCollector()

        with self.assertLogs(level="WARNING") as log_context:
            result = collector_object.Collect(registry)

        self.assertTrue(result)
        self.assertEqual(
            [message.split(" value in key")[0] for message in log_context.output],
            [
                f"WARNING:root:Missing {name:s}"
                for name in ("ProgramsCache", "ProgramsCacheSMP", "ProgramsCacheTBP")
            ],
        )


if __name__ == "__main__":
    unittest.main()
