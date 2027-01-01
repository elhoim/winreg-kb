#!/usr/bin/env python3
"""Tests for the script to extract system information."""

import unittest

from winregrc.scripts import sysinfo

from tests import test_lib


class SystemInfoScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract system information."""

    def testMain(self):
        """Tests the Main function."""
        string_values = {
            "CSDVersion": "Service Pack 1",
            "CurrentBuildNumber": "7601",
            "CurrentType": "Multiprocessor Free",
            "CurrentVersion": "6.1",
            "PathName": "C:\\Windows",
            "ProductId": "00000-000",
            "ProductName": "Windows 7",
            "RegisteredOrganization": "Organization",
            "RegisteredOwner": "Owner",
            "SystemRoot": "C:\\WINDOWS",
        }
        values = [
            test_lib.CreateStringValue(name, value)
            for name, value in string_values.items()
        ]
        values.append(test_lib.CreateIntegerValue("InstallDate", 86400))

        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [
                    (
                        "\\Microsoft\\Windows NT",
                        test_lib.CreateRegistryKey("CurrentVersion", values=values),
                    )
                ],
            )
        )

        output = self._RunWithRegistry(sysinfo, registry)

        lines = [
            (description.rstrip("\t"), value)
            for description, _, value in (
                line.partition(": ") for line in output.splitlines() if line
            )
        ]
        self.assertEqual(
            lines,
            [
                ("Product name", "Windows 7"),
                ("Product identifier", "00000-000"),
                ("Current version", "6.1"),
                ("Current type", "Multiprocessor Free"),
                ("Current build number", "7601"),
                ("CSD version", "Service Pack 1"),
                ("Registered organization", "Organization"),
                ("Registered owner", "Owner"),
                ("Installation date", "1970-01-02 00:00:00"),
                ("Path name", "C:\\Windows"),
                ("%SystemRoot%", "C:\\WINDOWS"),
            ],
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(sysinfo, test_lib.CreateRegistry())
        self.assertEqual(output, "No Current Version key found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(sysinfo)


if __name__ == "__main__":
    unittest.main()
