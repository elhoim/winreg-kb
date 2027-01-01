#!/usr/bin/env python3
"""Tests for the script to extract Windows delegate folders."""

import unittest

from winregrc.scripts import delegatefolders

from tests import test_lib


class DelegateFoldersScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Windows delegate folders."""

    def testMain(self):
        """Tests the Main function."""
        folder_key = test_lib.CreateRegistryKey(
            "{folder}", values=[test_lib.CreateStringValue("", "Printers")]
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [
                    (
                        "\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Desktop\\"
                        "NameSpace\\DelegateFolders",
                        folder_key,
                    )
                ],
            )
        )

        output = self._RunWithRegistry(delegatefolders, registry)
        self.assertEqual(
            output,
            "Identifier\t\t\t\t\t\t\t\t: {folder}\n"
            "Name\t\t\t\t\t\t\t\t\t: Printers\n"
            "Namespace\t\t\t\t\t\t\t\t: Desktop\n"
            "\n",
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(delegatefolders, test_lib.CreateRegistry())
        self.assertEqual(output, "No Windows delegate folders found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(delegatefolders)


if __name__ == "__main__":
    unittest.main()
