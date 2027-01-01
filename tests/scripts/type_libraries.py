#!/usr/bin/env python3
"""Tests for the script to extract type libraries."""

import unittest

from winregrc.scripts import type_libraries

from tests import test_lib


class TypeLibrariesScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract type libraries."""

    def testMain(self):
        """Tests the Main function."""
        version_key = test_lib.CreateRegistryKey(
            "1.0",
            subkeys=[
                test_lib.CreateRegistryKey(
                    "0",
                    subkeys=[
                        test_lib.CreateRegistryKey(
                            "win32",
                            values=[test_lib.CreateStringValue("", "library.tlb")],
                        )
                    ],
                )
            ],
            values=[test_lib.CreateStringValue("", "Library")],
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [("\\Classes\\TypeLib\\{GUID}", version_key)],
            )
        )

        output = self._RunWithRegistry(type_libraries, registry)
        self.assertEqual(output, "{guid}\t1.0\tLibrary\tlibrary.tlb\n")

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(type_libraries, test_lib.CreateRegistry())
        self.assertEqual(output, "No TypeLib key found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(type_libraries)


if __name__ == "__main__":
    unittest.main()
