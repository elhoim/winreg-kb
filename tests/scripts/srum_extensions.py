#!/usr/bin/env python3
"""Tests for the script to extract SRUM extensions."""

import unittest

from winregrc.scripts import srum_extensions

from tests import test_lib


class SRUMExtensionsScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract SRUM extensions."""

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateSRUMExtensionsRegistry()

        output = self._RunWithRegistry(srum_extensions, registry)
        self.assertEqual(output, "{GUID}\textension.dll\n")

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(srum_extensions, test_lib.CreateRegistry())
        self.assertEqual(output, "No SRUM extensions key found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(srum_extensions)


if __name__ == "__main__":
    unittest.main()
