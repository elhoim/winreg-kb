#!/usr/bin/env python3
"""Tests for the script to extract environment variables."""

import unittest

from winregrc.scripts import environment_variables

from tests import test_lib


class EnvironmentVariablesScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract environment variables."""

    def testMain(self):
        """Tests the Main function."""
        environment_key = test_lib.CreateRegistryKey(
            "Environment",
            values=[
                test_lib.CreateStringValue("windir", "C:\\Windows"),
                test_lib.CreateStringValue("OS", "Windows_NT"),
            ],
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\System",
                [("\\CurrentControlSet\\Control\\Session Manager", environment_key)],
            )
        )

        output = self._RunWithRegistry(environment_variables, registry)

        # The environment variables are sorted by name.
        lines = output.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("%OS%\t"))
        self.assertTrue(lines[0].endswith(": Windows_NT"))
        self.assertTrue(lines[1].startswith("%windir%\t"))
        self.assertTrue(lines[1].endswith(": C:\\Windows"))

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(environment_variables, test_lib.CreateRegistry())
        self.assertEqual(output, "No environment variables found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(environment_variables)


if __name__ == "__main__":
    unittest.main()
