#!/usr/bin/env python3
"""Tests for the script to extract cached credentials."""

import unittest

from winregrc.scripts import cached_credentials

from tests import test_lib


class CachedCredentialsScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract cached credentials."""

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateCachedCredentialsRegistry()

        output = self._RunWithRegistry(cached_credentials, registry)
        self.assertIn("NL$1\n", output)
        self.assertNotIn("No Cache key found.", output)
        self.assertTrue(output.endswith("\n\n"))

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(cached_credentials, test_lib.CreateRegistry())
        self.assertEqual(output, "No Cache key found.\n")

    def testMainWithSingleFile(self):
        """Tests the Main function with a single Registry file."""
        scanner = test_lib.TestVolumeScanner(
            registry=test_lib.CreateRegistry(), single_file=True
        )

        exit_code, output = test_lib.RunScript(
            cached_credentials, ["source"], scanner=scanner
        )
        self.assertEqual(exit_code, 1)
        self.assertEqual(
            output, "Both SECURITY and SYSTEM Registry files are required.\n\n"
        )

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(cached_credentials)


if __name__ == "__main__":
    unittest.main()
