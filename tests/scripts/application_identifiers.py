#!/usr/bin/env python3
"""Tests for the script to extract Windows application identifiers (AppID)."""

import unittest

from winregrc.scripts import application_identifiers

from tests import test_lib


class ApplicationIdentifiersScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Windows application identifiers (AppID)."""

    _GUID = "{00000000-0000-0000-0000-000000000001}"

    def testMain(self):
        """Tests the Main function."""
        application_key = test_lib.CreateRegistryKey(
            self._GUID, values=[test_lib.CreateStringValue("", "Calculator")]
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [("\\Classes\\AppID", application_key)],
            )
        )

        output = self._RunWithRegistry(application_identifiers, registry)
        self.assertEqual(output, f"{self._GUID:s}\t\t\t\t\t: Calculator\n")

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(
            application_identifiers, test_lib.CreateRegistry()
        )
        self.assertEqual(output, "No Windows application identifiers (AppID) found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(application_identifiers)


if __name__ == "__main__":
    unittest.main()
