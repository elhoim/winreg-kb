"""Tests for binary data format and file."""

import io
import unittest

from dtfabric import errors as dtfabric_errors
from dtfabric.runtime import data_maps as dtfabric_data_maps
from dtfabric.runtime import fabric as dtfabric_fabric

from winregrc import data_format
from winregrc import errors

from tests import test_lib


class ErrorBytesIO(io.BytesIO):
    """Bytes IO that errors."""

    # The following methods are part of the file-like object interface.
    # pylint: disable=invalid-name

    def read(self, size=None):  # pylint: disable=redundant-returns-doc,unused-argument
        """Reads bytes.

        Args:
          size (Optional[int]): number of bytes to read, where None represents
              all remaining bytes.

        Returns:
          bytes: bytes read.

        Raises:
          OSError: for testing.
        """
        raise OSError("Unable to read for testing purposes.")


class ErrorDataTypeMap(dtfabric_data_maps.DataTypeMap):
    """Data type map that errors."""

    # pylint: disable=redundant-returns-doc

    def FoldByteStream(self, mapped_value, **unused_kwargs):
        """Folds the data type into a byte stream.

        Args:
          mapped_value (object): mapped value.

        Returns:
          bytes: byte stream.

        Raises:
          FoldingError: if the data type definition cannot be folded into
              the byte stream.
        """
        raise dtfabric_errors.FoldingError(
            "Unable to fold to byte stream for testing purposes."
        )

    def MapByteStream(self, byte_stream, **unused_kwargs):
        """Maps the data type on a byte stream.

        Args:
          byte_stream (bytes): byte stream.

        Returns:
          object: mapped value.

        Raises:
          dtfabric.MappingError: if the data type definition cannot be mapped on
              the byte stream.
        """
        raise dtfabric_errors.MappingError(
            "Unable to map byte stream for testing purposes."
        )


class BinaryDataFormatTest(test_lib.BaseTestCase):
    """Binary data format tests."""

    # pylint: disable=protected-access

    _DATA_TYPE_FABRIC_DEFINITION = b"""\
name: uint32
type: integer
attributes:
  format: unsigned
  size: 4
  units: bytes
---
name: point3d
type: structure
attributes:
  byte_order: little-endian
members:
- name: x
  data_type: uint32
- name: y
  data_type: uint32
- name: z
  data_type: uint32
---
name: shape3d
type: structure
attributes:
  byte_order: little-endian
members:
- name: number_of_points
  data_type: uint32
- name: points
  type: sequence
  element_data_type: point3d
  number_of_elements: shape3d.number_of_points
"""

    _DATA_TYPE_FABRIC = dtfabric_fabric.DataTypeFabric(
        yaml_definition=_DATA_TYPE_FABRIC_DEFINITION
    )

    def testDebugPrintData(self):
        """Tests the _DebugPrintData function."""
        output_writer = test_lib.TestOutputWriter()
        test_format = data_format.BinaryDataFormat(output_writer=output_writer)

        data = b"\x00\x01\x02\x03\x04\x05\x06"
        test_format._DebugPrintData("Description", data)

        expected_output = [
            "Description:\n",
            (
                "0x00000000  00 01 02 03 04 05 06                              "
                ".......\n\n"
            ),
        ]
        self.assertEqual(output_writer.output, expected_output)

    def testDebugPrintDecimalValue(self):
        """Tests the _DebugPrintDecimalValue function."""
        output_writer = test_lib.TestOutputWriter()
        test_format = data_format.BinaryDataFormat(output_writer=output_writer)

        test_format._DebugPrintDecimalValue("Description", 1)

        expected_output = ["Description\t\t\t\t\t\t\t\t: 1\n"]
        self.assertEqual(output_writer.output, expected_output)

    def testDebugPrintValue(self):
        """Tests the _DebugPrintValue function."""
        output_writer = test_lib.TestOutputWriter()
        test_format = data_format.BinaryDataFormat(output_writer=output_writer)

        test_format._DebugPrintValue("Description", "Value")

        expected_output = ["Description\t\t\t\t\t\t\t\t: Value\n"]
        self.assertEqual(output_writer.output, expected_output)

    def testDebugPrintText(self):
        """Tests the _DebugPrintText function."""
        output_writer = test_lib.TestOutputWriter()
        test_format = data_format.BinaryDataFormat(output_writer=output_writer)

        test_format._DebugPrintText("Text")

        expected_output = ["Text"]
        self.assertEqual(output_writer.output, expected_output)

    def testReadStructureFromByteStream(self):
        """Tests the _ReadStructureFromByteStream function."""
        output_writer = test_lib.TestOutputWriter()
        test_format = data_format.BinaryDataFormat(
            debug=True, output_writer=output_writer
        )

        data_type_map = self._DATA_TYPE_FABRIC.CreateDataTypeMap("point3d")

        test_format._ReadStructureFromByteStream(
            b"\x01\x00\x00\x00\x02\x00\x00\x00\x03\x00\x00\x00",
            0,
            data_type_map,
            "point3d",
        )

        # Test with missing byte stream.
        with self.assertRaises(ValueError):
            test_format._ReadStructureFromByteStream(None, 0, data_type_map, "point3d")

        # Test with missing data map type.
        with self.assertRaises(ValueError):
            test_format._ReadStructureFromByteStream(
                b"\x01\x00\x00\x00\x02\x00\x00\x00\x03\x00\x00\x00", 0, None, "point3d"
            )

        # Test with data type map that raises an dtfabric.MappingError.
        data_type_map = ErrorDataTypeMap(None)

        with self.assertRaises(errors.ParseError):
            test_format._ReadStructureFromByteStream(
                b"\x01\x00\x00\x00\x02\x00\x00\x00\x03\x00\x00\x00",
                0,
                data_type_map,
                "point3d",
            )

    def testDebugPrintFiletimeValue(self):
        """Tests the _DebugPrintFiletimeValue function."""
        for value, expected_string in (
            (0, "Not set (0)"),
            (0x7FFFFFFFFFFFFFFF, "Never (0x7fffffffffffffff)"),
            (116444736000000000, "1970-01-01 00:00:00.0000000 UTC"),
        ):
            output_writer = test_lib.TestOutputWriter()
            test_format = data_format.BinaryDataFormat(output_writer=output_writer)

            test_format._DebugPrintFiletimeValue("Time", value)

            self.assertEqual(
                output_writer.output, [f"Time\t\t\t\t\t\t\t\t\t: {expected_string:s}\n"]
            )

    def testDebugPrintStructureObject(self):
        """Tests the _DebugPrintStructureObject function."""

        class TestStructure:
            """Structure object stub."""

            first = 5
            second = None
            third = "line1\nline2\n"
            fourth = "text"

        debug_info = [
            ("first", "First", "_FormatIntegerAsDecimal"),
            ("second", "Second", "_FormatIntegerAsDecimal"),
            ("third", "Third", None),
            ("third", None, None),
            ("fourth", "Fourth", "_Bogus"),
        ]
        output_writer = test_lib.TestOutputWriter()
        test_format = data_format.BinaryDataFormat(output_writer=output_writer)

        test_format._DebugPrintStructureObject(TestStructure(), debug_info)

        self.assertEqual(
            output_writer.output,
            [
                "First\t\t\t\t\t\t\t\t\t: 5\n"
                "Third:\nline1\nline2\n"
                "line1\nline2\n"
                "Fourth\t\t\t\t\t\t\t\t\t: text\n"
                "\n"
            ],
        )

    def testFormatDataInHexadecimalWithRepeatedLines(self):
        """Tests the _FormatDataInHexadecimal function with repeated lines."""
        test_format = data_format.BinaryDataFormat()

        text = test_format._FormatDataInHexadecimal(bytes(64) + b"A" * 8)

        lines = text.split("\n")
        self.assertEqual(len(lines), 5)
        self.assertTrue(lines[0].startswith("0x00000000  00 00"))
        self.assertEqual(lines[1], "...")
        self.assertEqual(
            lines[2],
            "0x00000040  41 41 41 41 41 41 41 41                           AAAAAAAA",
        )

        # The last line is written even if it is the same as the one before.
        lines = test_format._FormatDataInHexadecimal(bytes(48)).split("\n")
        self.assertEqual(lines[1], "...")
        self.assertTrue(lines[2].startswith("0x00000020  00 00"))

        # Characters of a string are formatted the same as bytes.
        self.assertEqual(
            test_format._FormatDataInHexadecimal("AB"),
            test_format._FormatDataInHexadecimal(b"AB"),
        )

    def testFormatIntegers(self):
        """Tests the integer format functions."""
        test_format = data_format.BinaryDataFormat()

        self.assertEqual(test_format._FormatIntegerAsDecimal(10), "10")
        self.assertEqual(test_format._FormatIntegerAsHexadecimal2(10), "0x0a")
        self.assertEqual(test_format._FormatIntegerAsHexadecimal4(10), "0x000a")
        self.assertEqual(test_format._FormatIntegerAsHexadecimal8(10), "0x0000000a")
        self.assertEqual(test_format._FormatIntegerAsFiletime(0), "Not set (0)")
        self.assertEqual(
            test_format._FormatIntegerAsFiletime(0x7FFFFFFFFFFFFFFF),
            "Never (0x7fffffffffffffff)",
        )
        self.assertEqual(
            test_format._FormatIntegerAsFiletime(116444736000000000),
            "1970-01-01 00:00:00.0000000 UTC",
        )

    def testGetDataTypeMap(self):
        """Tests the _GetDataTypeMap function."""
        test_format = data_format.BinaryDataFormat()
        test_format._fabric = self._DATA_TYPE_FABRIC

        data_type_map = test_format._GetDataTypeMap("point3d")

        self.assertIsNotNone(data_type_map)
        self.assertIs(test_format._GetDataTypeMap("point3d"), data_type_map)

    def testReadDefinitionFile(self):
        """Tests the _ReadDefinitionFile function."""
        test_format = data_format.BinaryDataFormat()

        self.assertIsNone(test_format._ReadDefinitionFile(None))

        fabric = test_format._ReadDefinitionFile("mru.yaml")
        self.assertIsNotNone(fabric.CreateDataTypeMap("utf16le_string"))

    def testFormatFiletimeWithoutDateTimeString(self):
        """Tests the FILETIME functions without a date and time string."""
        output_writer = test_lib.TestOutputWriter()
        test_format = data_format.BinaryDataFormat(output_writer=output_writer)

        with test_lib.ReplaceAttribute(
            data_format, "dfdatetime_filetime", test_lib.TestDateTimeModule
        ):
            test_format._DebugPrintFiletimeValue("Time", 0x1234)
            date_time_string = test_format._FormatIntegerAsFiletime(0x1234)

        self.assertEqual(date_time_string, "0x00001234")
        self.assertEqual(output_writer.output, ["Time\t\t\t\t\t\t\t\t\t: 0x00001234\n"])


if __name__ == "__main__":
    unittest.main()
