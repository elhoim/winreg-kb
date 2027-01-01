#!/usr/bin/env python3
"""Tests for the script to extract the program cache."""

import unittest

from winregrc.scripts import programscache

from tests import test_lib


class ProgramsCacheScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract the program cache."""

    def testMain(self):
        """Tests the Main function."""
        startpage_key = test_lib.CreateRegistryKey("StartPage")
        registry = test_lib.CreateRegistry(
            (
                "HKEY_CURRENT_USER",
                [
                    (
                        "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer",
                        startpage_key,
                    )
                ],
            )
        )

        with self.assertLogs(level="WARNING") as log_context:
            output = self._RunWithRegistry(programscache, registry)

        self.assertEqual(output, "")
        self.assertEqual(len(log_context.output), 1)
        self.assertIn("Missing ProgramsCache value in key", log_context.output[0])

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(programscache, test_lib.CreateRegistry())
        self.assertEqual(output, "No program cache entries found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(programscache)


if __name__ == "__main__":
    unittest.main()
