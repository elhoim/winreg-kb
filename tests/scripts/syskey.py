#!/usr/bin/env python3
"""Tests for the script to extract the system key."""

import unittest

from winregrc.scripts import syskey

from tests import test_lib


class SystemKeyScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract the system key."""

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateSystemKeyRegistry()

        output = self._RunWithRegistry(syskey, registry)
        self.assertEqual(
            output,
            "Boot key\t\t\t\t\t\t\t\t: 080504020b090d030006010c0e0a0f07\n\n",
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(syskey, test_lib.CreateRegistry())
        self.assertEqual(output, "No LSA key found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(syskey)


if __name__ == "__main__":
    unittest.main()
