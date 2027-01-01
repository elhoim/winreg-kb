#!/usr/bin/env python3
"""Tests for the Microsoft Internet Explorer (MSIE) zone collector."""

import contextlib
import io
import unittest

from dfwinreg import regf as dfwinreg_regf
from dfwinreg import registry as dfwinreg_registry

from winregrc import msie_zone_info

from tests import test_lib as shared_test_lib


class MSIEZoneInformationCollectorTest(shared_test_lib.BaseTestCase):
    """Tests for the Microsoft Internet Explorer (MSIE) zone collector."""

    def testCollect(self):
        """Tests the Collect function."""
        test_path = self._GetTestFilePath(["SOFTWARE"])
        self._SkipIfPathNotExists(test_path)

        registry = dfwinreg_registry.WinRegistry()

        with open(test_path, "rb") as file_object:
            registry_file = dfwinreg_regf.REGFWinRegistryFile(ascii_codepage="cp1252")
            registry_file.Open(file_object)

            key_path_prefix = registry.GetRegistryFileMapping(registry_file)
            registry_file.SetKeyPathPrefix(key_path_prefix)
            registry.MapFile(key_path_prefix, registry_file)

            collector_object = msie_zone_info.MSIEZoneInformationCollector()

            test_results = list(collector_object.Collect(registry))

        self.assertEqual(len(test_results), 1724)

        zone_information = test_results[0]
        self.assertEqual(zone_information.zone, "0")
        self.assertEqual(zone_information.zone_name, "Computer")
        self.assertEqual(zone_information.control, "1809")
        self.assertEqual(zone_information.control_value, 3)

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        collector_object = msie_zone_info.MSIEZoneInformationCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 0)

    def testCollectWithFakeRegistry(self):
        """Tests the Collect function on a fake Registry."""
        lockdown_key = shared_test_lib.CreateRegistryKey(
            "FEATURE_LOCALMACHINE_LOCKDOWN",
            values=[shared_test_lib.CreateIntegerValue("iexplore.exe", 1)],
        )
        zone_key = shared_test_lib.CreateRegistryKey(
            "1",
            values=[
                # The default value of a Windows Registry key has no name.
                shared_test_lib.CreateStringValue(None, "default"),
                shared_test_lib.CreateStringValue("Description", "description"),
                shared_test_lib.CreateStringValue("DisplayName", "Intranet"),
                shared_test_lib.CreateStringValue("PMDisplayName", "Protected"),
                shared_test_lib.CreateStringValue("Icon", "icon"),
                shared_test_lib.CreateIntegerValue("1001", 3),
                shared_test_lib.CreateIntegerValue("Flags", 1),
            ],
        )
        lockdown_path = "\\Software\\Microsoft\\Internet Explorer\\Main\\FeatureControl"
        zones_path = (
            "\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings\\Zones"
        )
        registry = shared_test_lib.CreateRegistry(
            (
                "HKEY_CURRENT_USER",
                [(lockdown_path, lockdown_key), (zones_path, zone_key)],
            ),
        )
        collector_object = msie_zone_info.MSIEZoneInformationCollector(debug=True)

        with contextlib.redirect_stdout(io.StringIO()) as output:
            results = list(collector_object.Collect(registry))

        self.assertEqual(
            output.getvalue(), "Local Machine lockdown for iexplore.exe: True\n\n"
        )
        self.assertEqual(
            [
                (item.zone, item.zone_name, item.control, item.control_value)
                for item in results
            ],
            [
                ("1", "Intranet", "Icon", None),
                ("1", "Intranet", "1001", 3),
                ("1", "Intranet", "Flags", None),
            ],
        )

    def testCollectZoneInformationFromLockdownKey(self):
        """Tests the _CollectZoneInformationFromLockdownKey function."""
        # pylint: disable=protected-access
        registry_key = shared_test_lib.CreateRegistryKey("lockdown")
        collector_object = msie_zone_info.MSIEZoneInformationCollector(debug=True)

        with contextlib.redirect_stdout(io.StringIO()) as output:
            collector_object._CollectZoneInformationFromLockdownKey(registry_key)

        self.assertEqual(
            output.getvalue(), "Local Machine lockdown for iexplore.exe: False\n\n"
        )


if __name__ == "__main__":
    unittest.main()
