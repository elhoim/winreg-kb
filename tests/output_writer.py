#!/usr/bin/env python3
"""Tests for the output writer."""

import unittest

from winregrc import output_writers

from tests import test_lib as shared_test_lib


class StdoutOutputWriterTest(shared_test_lib.BaseTestCase):
    """Tests for the stdout output writer."""

    # pylint: disable=protected-access

    def testFormatDataInHexadecimal(self):
        """Tests the _FormatDataInHexadecimal function."""
        test_output_writer = output_writers.StdoutOutputWriter()

        data = b"\x00\x01\x02\x03\x04\x05\x06"
        expected_formatted_data = (
            "0x00000000  00 01 02 03 04 05 06                              "
            ".......\n"
            "\n"
        )
        formatted_data = test_output_writer._FormatDataInHexadecimal(data)
        self.assertEqual(formatted_data, expected_formatted_data)

        data = b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09"
        expected_formatted_data = (
            "0x00000000  00 01 02 03 04 05 06 07  08 09                    "
            "..........\n"
            "\n"
        )
        formatted_data = test_output_writer._FormatDataInHexadecimal(data)
        self.assertEqual(formatted_data, expected_formatted_data)

        data = b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
        expected_formatted_data = (
            "0x00000000  00 01 02 03 04 05 06 07  08 09 0a 0b 0c 0d 0e 0f  "
            "................\n"
            "\n"
        )
        formatted_data = test_output_writer._FormatDataInHexadecimal(data)
        self.assertEqual(formatted_data, expected_formatted_data)

        data = (
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f"
        )
        expected_formatted_data = (
            "0x00000000  00 01 02 03 04 05 06 07  08 09 0a 0b 0c 0d 0e 0f  "
            "................\n"
            "...\n"
            "0x00000020  00 01 02 03 04 05 06 07  08 09 0a 0b 0c 0d 0e 0f  "
            "................\n"
            "\n"
        )
        formatted_data = test_output_writer._FormatDataInHexadecimal(data)
        self.assertEqual(formatted_data, expected_formatted_data)

    def testOpenClose(self):
        """Tests the Open and Close functions."""
        test_output_writer = output_writers.StdoutOutputWriter()

        result = test_output_writer.Open()
        self.assertTrue(result)

        test_output_writer.Close()

    def testWriteDebugData(self):
        """Tests the WriteDebugData function."""
        test_output_writer = output_writers.StdoutOutputWriter()

        test_output_writer.WriteDebugData("Description", b"DATA")

    def testWriteValue(self):
        """Tests the WriteValue function."""
        test_output_writer = output_writers.StdoutOutputWriter()

        test_output_writer.WriteValue("Description", "Value")

    def testWriteText(self):
        """Tests the WriteText function."""
        test_output_writer = output_writers.StdoutOutputWriter()

        test_output_writer.WriteText("Test")

    def testDebugPrint(self):
        """Tests the DebugPrintData, DebugPrintValue and DebugPrintText functions."""
        test_output_writer = shared_test_lib.TestOutputWriter()

        test_output_writer.DebugPrintData("Data", b"AB")
        test_output_writer.DebugPrintValue("Description", "Value")
        test_output_writer.DebugPrintText("Text")

        self.assertEqual(
            test_output_writer.output,
            [
                "Data:\n",
                "0x00000000  41 42                                             "
                "AB\n\n",
                "Description\t\t\t\t\t\t\t\t: Value\n",
                "Text",
            ],
        )

    def testFormatDataInHexadecimalWithRepeatedLines(self):
        """Tests the _FormatDataInHexadecimal function with repeated lines."""
        # pylint: disable=protected-access
        test_output_writer = output_writers.StdoutOutputWriter()

        text = test_output_writer._FormatDataInHexadecimal(bytes(64) + b"A" * 8)

        lines = text.split("\n")
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[1], "...")
        self.assertTrue(lines[2].startswith("0x00000040  41 41"))

        # The last line is written even if it is the same as the one before.
        text = test_output_writer._FormatDataInHexadecimal(bytes(48))
        self.assertTrue(text.split("\n")[2].startswith("0x00000020  00 00"))

        self.assertEqual(
            test_output_writer._FormatDataInHexadecimal("AB"),
            test_output_writer._FormatDataInHexadecimal(b"AB"),
        )

    def testFormatFATDateTimeValue(self):
        """Tests the _FormatFATDateTimeValue function."""
        # pylint: disable=protected-access
        test_output_writer = output_writers.StdoutOutputWriter()

        date_time_string = test_output_writer._FormatFATDateTimeValue(0)
        self.assertEqual(date_time_string, "Not set (0)")

        date_time_string = test_output_writer._FormatFATDateTimeValue(0x00000021)
        self.assertEqual(date_time_string, "1980-01-01 00:00:00")

    def testWriteFiletimeValue(self):
        """Tests the WriteFiletimeValue function."""
        for value, expected_string in (
            (0, "Not set (0)"),
            (0x7FFFFFFFFFFFFFFF, "Never (0x7fffffffffffffff)"),
            (116444736000000000, "1970-01-01 00:00:00.0000000 UTC"),
        ):
            test_output_writer = shared_test_lib.TestOutputWriter()

            test_output_writer.WriteFiletimeValue("Time", value)

            self.assertEqual(
                test_output_writer.output,
                [f"Time\t\t\t\t\t\t\t\t\t: {expected_string:s}\n"],
            )

    def testWriteIntegerValueAsDecimal(self):
        """Tests the WriteIntegerValueAsDecimal function."""
        test_output_writer = shared_test_lib.TestOutputWriter()

        test_output_writer.WriteIntegerValueAsDecimal("\tIdentifier", 42)

        self.assertEqual(
            test_output_writer.output, ["\tIdentifier\t\t\t\t\t\t\t: 42\n"]
        )

    def testFormatValuesWithoutDateTimeString(self):
        """Tests the date and time functions without a date and time string."""
        # pylint: disable=protected-access
        test_output_writer = output_writers.StdoutOutputWriter()

        with shared_test_lib.ReplaceAttribute(
            output_writers,
            "dfdatetime_fat_date_time",
            shared_test_lib.TestDateTimeModule,
        ):
            date_time_string = test_output_writer._FormatFATDateTimeValue(0x12)

        self.assertEqual(date_time_string, "0x0012")

        with shared_test_lib.ReplaceAttribute(
            output_writers, "dfdatetime_filetime", shared_test_lib.TestDateTimeModule
        ):
            date_time_string = test_output_writer._FormatFiletimeValue(0x1234)

        self.assertEqual(date_time_string, "0x00001234")


if __name__ == "__main__":
    unittest.main()
