#!/usr/bin/env python3
"""Tests for the time zones collector."""

import unittest

from winregrc import errors
from winregrc import time_zones

from tests import test_lib


class TestTimeZoneOutputWriter(test_lib.TestOutputWriter):
    """Output writer that records time zones.

    Attributes:
      time_zones (list[TimeZone]): time zones.
    """

    def __init__(self):
        """Initializes an output writer."""
        super().__init__()
        self.time_zones = []

    def WriteTimeZone(self, time_zone):
        """Writes a time zone.

        Args:
          time_zone (TimeZone): time zone.
        """
        self.time_zones.append(time_zone)


def _CreateTZIData(bias=0, standard_bias=0, standard_date=(0, 0, 0, 0, 0)):
    """Creates Time Zone Information (TZI) data.

    Args:
      bias (Optional[int]): bias in minutes.
      standard_bias (Optional[int]): standard bias in minutes.
      standard_date (Optional[tuple[int]]): year, month, weekday, day of month and
          hours of the standard date.

    Returns:
      bytes: TZI data.
    """
    # A SYSTEMTIME consists of 8 16-bit integers.
    system_time = b"".join(value.to_bytes(2, "little") for value in standard_date)
    return b"".join(
        [
            bias.to_bytes(4, "little", signed=True),
            standard_bias.to_bytes(4, "little", signed=True),
            bytes(4),
            system_time.ljust(16, b"\0"),
            bytes(16),
        ]
    )


class TimeZoneInformationDataParserTest(test_lib.BaseTestCase):
    """Tests for the Time Zone Information (TZI) data parser."""

    # pylint: disable=protected-access

    def _CreateParser(self, debug=False, output_writer=None):
        """Creates a parser.

        Args:
          debug (Optional[bool]): True to write debug output.
          output_writer (Optional[OutputWriter]): output writer.

        Returns:
          TimeZoneInformationDataParser: parser.
        """
        with test_lib.UseTimeZoneDefinitionWithoutAlias():
            return time_zones.TimeZoneInformationDataParser(
                debug=debug, output_writer=output_writer
            )

    def testFormatSystemTime(self):
        """Tests the _FormatSystemTime function."""

        class TestSystemTime:
            """SYSTEMTIME structure stub."""

            year = 0
            month = 10
            weekday = 0
            day_of_month = 5
            hours = 3
            minutes = 0

        data_parser = self._CreateParser()

        date_string = data_parser._FormatSystemTime(TestSystemTime())
        self.assertEqual(date_string, "last Sunday of October at 03:00")

        system_time = TestSystemTime()
        system_time.month = 0

        date_string = data_parser._FormatSystemTime(system_time)
        self.assertEqual(date_string, "Not set")

    def testParseTZIValue(self):
        """Tests the ParseTZIValue function."""
        data_parser = self._CreateParser()

        # Only the magnitude of the offset is checked, the sign of the bias is the
        # opposite of that of an offset from UTC.
        for bias, standard_bias, expected_offset in (
            (0, 0, 0),
            (-60, 0, 60),
            (0, -30, 30),
        ):
            time_zone = time_zones.TimeZone("name")
            data_parser.ParseTZIValue(_CreateTZIData(bias, standard_bias), time_zone)
            self.assertEqual(abs(time_zone.offset), expected_offset)

    def testParseTZIValueDebug(self):
        """Tests the ParseTZIValue function with debug output."""
        output_writer = test_lib.TestOutputWriter()
        data_parser = self._CreateParser(debug=True, output_writer=output_writer)

        value_data = _CreateTZIData(bias=120, standard_date=(0, 10, 0, 5, 3))
        data_parser.ParseTZIValue(value_data, time_zones.TimeZone("name"))

        output = "".join(output_writer.output)
        self.assertRegex(output, "Bias\\t+: 120\n")
        self.assertRegex(output, "Standard date\\t+: last Sunday of October at 03:00\n")
        self.assertRegex(output, "Daylight date\\t+: Not set\n")

    def testParseTZIValueWithInvalidData(self):
        """Tests the ParseTZIValue function with invalid data."""
        data_parser = self._CreateParser()

        time_zone = time_zones.TimeZone("name")
        for value_data in (None, b"", bytes(43)):
            with self.assertRaisesRegex(errors.ParseError, "TZI record"):
                data_parser.ParseTZIValue(value_data, time_zone)

        self.assertEqual(time_zone.offset, 0)


class TimeZonesCollectorTest(test_lib.BaseTestCase):
    """Tests for the time zones collector."""

    _VALUE_NAMES = (
        "Display",
        "Dlt",
        "Std",
        "MapID",
        "MUI_Display",
        "MUI_Dlt",
        "MUI_Std",
    )

    def _Collect(self, registry, debug=False):
        """Collects the time zones.

        Args:
          registry (dfwinreg.WinRegistry): Windows Registry.
          debug (Optional[bool]): True to write debug output.

        Returns:
          TestTimeZoneOutputWriter: output writer.
        """
        output_writer = TestTimeZoneOutputWriter()
        collector_object = time_zones.TimeZonesCollector(debug=debug)

        with test_lib.UseTimeZoneDefinitionWithoutAlias():
            result = collector_object.Collect(registry, output_writer)

        self.assertTrue(result)
        self.assertEqual([item.name for item in output_writer.time_zones], ["UTC"])
        return output_writer

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        output_writer = test_lib.TestOutputWriter()
        collector_object = time_zones.TimeZonesCollector()

        result = collector_object.Collect(test_lib.CreateRegistry(), output_writer)

        self.assertFalse(result)
        self.assertEqual(output_writer.output, [])

    def testCollect(self):
        """Tests the Collect function."""
        output_writer = self._Collect(test_lib.CreateTimeZonesRegistry())

        self.assertEqual(output_writer.time_zones[0].offset, 0)
        self.assertEqual(output_writer.output, [])

    def testCollectDebug(self):
        """Tests the Collect function with debug output."""
        values = [
            test_lib.CreateStringValue(name, f"{name:s} string")
            for name in self._VALUE_NAMES
        ]
        values.append(test_lib.CreateBinaryValue("Index", b"INDEX"))
        values.append(test_lib.CreateBinaryValue("TZI", bytes(44)))

        output_writer = self._Collect(
            test_lib.CreateTimeZonesRegistry(values), debug=True
        )

        output = "".join(output_writer.output)
        for name in self._VALUE_NAMES:
            self.assertRegex(output, f"{name:s}\\t+: {name:s} string\n")

        self.assertIn("Index:\n0x00000000  49 4e 44 45 58", output)
        self.assertIn("TZI:\n0x00000000  00 00", output)

        # Values that are not present are not written.
        output_writer = self._Collect(test_lib.CreateTimeZonesRegistry(), debug=True)

        output = "".join(output_writer.output)
        self.assertRegex(output, "Name\\t+: UTC\n")
        self.assertNotIn("Display", output)
        self.assertNotIn("Index", output)


if __name__ == "__main__":
    unittest.main()
