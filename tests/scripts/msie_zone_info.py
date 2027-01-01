#!/usr/bin/env python3
"""Tests for the script to extract MSIE zone information."""

import unittest

from winregrc import msie_zone_info as msie_zone_info_collector
from winregrc.scripts import msie_zone_info

from tests import test_lib


class StdoutWriterTest(test_lib.BaseTestCase):
    """Tests for the stdout output writer."""

    def _WriteZoneInformation(self, zone, zone_name, control, control_value):
        """Writes zone information.

        Args:
          zone (str): identifier of the zone.
          zone_name (str): name of the zone.
          control (str): control.
          control_value (int): value of the control.

        Returns:
          str: output.
        """
        zone_information = msie_zone_info_collector.MSIEZoneInformation(
            zone, zone_name, control, control_value
        )
        output_writer = msie_zone_info.StdoutWriter()
        test_output_writer = test_lib.TestOutputWriter()
        with test_lib.ReplaceAttribute(
            output_writer, "WriteText", test_output_writer.WriteText
        ):
            output_writer.WriteZoneInformation(zone_information)

        return "".join(test_output_writer.output)

    def testWriteZoneInformation(self):
        """Tests the WriteZoneInformation function."""
        output = self._WriteZoneInformation("3", "Zone name", "1001", 3)
        self.assertEqual(
            output,
            "Zone\t\t\t: 3 (Zone name)\n"
            "Control\t\t\t: 1001 (Download signed ActiveX controls)\n"
            "Value\t\t\t: 3 (Disable)\n"
            "\n",
        )

        # The default zone name is used when the zone has no name.
        output = self._WriteZoneInformation("1", None, "9999", 7)
        self.assertEqual(
            output,
            "Zone\t\t\t: 1 (Local Intranet)\n"
            "Control\t\t\t: 9999\n"
            "Value\t\t\t: 7\n"
            "\n",
        )

        output = self._WriteZoneInformation("9", None, "Flags", None)
        self.assertEqual(
            output,
            "Zone\t\t\t: 9\nControl\t\t\t: Flags\nValue\t\t\t: None\n\n",
        )

    def testGetControlValueDescription(self):
        """Tests the _GetControlValueDescription function."""
        # pylint: disable=protected-access
        output_writer = msie_zone_info.StdoutWriter()

        for control, control_value, expected_description in (
            ("1200", 0x00000000, "Enable"),
            ("2300", 0x00010000, "Administrator approved"),
            ("1A00", 0x00020000, "Automatic logon only in Intranet zone"),
            ("1C00", 0x00800000, "Custom"),
            ("1E05", 0x00020000, "Medium safety"),
            ("1605", 0x00000000, None),
        ):
            description = output_writer._GetControlValueDescription(
                control, control_value
            )
            self.assertEqual(description, expected_description)


class MSIEZoneInformationScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract MSIE zone information."""

    def testMain(self):
        """Tests the Main function."""
        zone_key = test_lib.CreateRegistryKey(
            "2", values=[test_lib.CreateIntegerValue("1400", 1)]
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_CURRENT_USER",
                [
                    (
                        "\\Software\\Microsoft\\Windows\\CurrentVersion\\"
                        "Internet Settings\\Zones",
                        zone_key,
                    )
                ],
            )
        )

        output = self._RunWithRegistry(msie_zone_info, registry)
        self.assertEqual(
            output,
            "Zone\t\t\t: 2 (Trusted sites)\n"
            "Control\t\t\t: 1400 (Active scripting)\n"
            "Value\t\t\t: 1 (Prompt)\n"
            "\n",
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(msie_zone_info, test_lib.CreateRegistry())
        self.assertEqual(output, "No MSIE zone information found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(msie_zone_info)


if __name__ == "__main__":
    unittest.main()
