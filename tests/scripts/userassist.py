#!/usr/bin/env python3
"""Tests for the script to extract UserAssist information."""

import codecs
import unittest

from winregrc.scripts import userassist

from tests import test_lib


class UserAssistScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract UserAssist information."""

    def testMain(self):
        """Tests the Main function."""
        guid_keys = []
        for guid, names in (("{GUID1}", ["a.exe", "b.exe"]), ("{GUID2}", ["c.exe"])):
            values = [
                test_lib.CreateBinaryValue(codecs.encode(name, "rot-13"), bytes(16))
                for name in names
            ]
            guid_keys.append(
                test_lib.CreateRegistryKey(
                    guid,
                    subkeys=[test_lib.CreateRegistryKey("Count", values=values)],
                    values=[test_lib.CreateIntegerValue("Version", 3)],
                )
            )

        registry = test_lib.CreateRegistry(
            (
                "HKEY_CURRENT_USER",
                [
                    (
                        "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer",
                        test_lib.CreateRegistryKey("UserAssist", subkeys=guid_keys),
                    )
                ],
            )
        )

        output = self._RunWithRegistry(userassist, registry)
        self.assertEqual(
            output,
            "GUID\t\t: {GUID1}\n"
            "Name\t\t: a.exe\n"
            "Original name\t: n.rkr\n"
            "Name\t\t: b.exe\n"
            "Original name\t: o.rkr\n"
            "GUID\t\t: {GUID2}\n"
            "Name\t\t: c.exe\n"
            "Original name\t: p.rkr\n"
            "\n",
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(userassist, test_lib.CreateRegistry())
        self.assertEqual(output, "No UserAssist key found.\n\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(userassist)


if __name__ == "__main__":
    unittest.main()
