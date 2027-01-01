#!/usr/bin/env python3
"""Tests for the script to extract time zone information."""

import os
import tempfile
import unittest

from winregrc import time_zones as time_zones_collector
from winregrc.scripts import time_zones

from tests import test_lib


class OutputWriterTest(test_lib.BaseTestCase):
    """Tests for the time zone output writers."""

    def _CreateTimeZones(self):
        """Creates time zones.

        Returns:
          list[TimeZone]: time zones.
        """
        first_time_zone = time_zones_collector.TimeZone("First")
        first_time_zone.offset = 60

        second_time_zone = time_zones_collector.TimeZone("Second")
        second_time_zone.offset = -600

        return [first_time_zone, second_time_zone]

    def testCSVFileWriter(self):
        """Tests the CSV file writer."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = os.path.join(temporary_directory, "time_zones.csv")
            output_writer = time_zones.CSVFileWriter(path)

            output_writer.Open()
            output_writer.WriteText("not written")
            for time_zone in self._CreateTimeZones():
                output_writer.WriteTimeZone(time_zone)
            output_writer.Close()

            with open(path, "r", encoding="utf-8") as file_object:
                content = file_object.read()

        self.assertEqual(content, "First,+01:00\nSecond,-10:00\n")

    def testStdoutWriter(self):
        """Tests the stdout writer."""
        output_writer = test_lib.TestOutputWriter()
        for time_zone in self._CreateTimeZones():
            time_zones.StdoutWriter.WriteTimeZone(output_writer, time_zone)

        self.assertEqual(output_writer.output, ["First\t+01:00\n", "Second\t-10:00\n"])


class TimeZonesScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract time zone information."""

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateTimeZonesRegistry()

        with test_lib.UseTimeZoneDefinitionWithoutAlias():
            output = self._RunWithRegistry(time_zones, registry)

        self.assertEqual(output, "UTC\t+00:00\n")

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(time_zones, test_lib.CreateRegistry())
        self.assertEqual(output, 'No "Time Zones" key found.\n')

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(time_zones)

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = os.path.join(temporary_directory, "time_zones.csv")
            exit_code, output = test_lib.RunScript(
                time_zones, ["--csv", path, "source"], open_result=False
            )

        self.assertEqual(exit_code, 1)
        self.assertIn("Unable to open output writer.", output)


if __name__ == "__main__":
    unittest.main()
