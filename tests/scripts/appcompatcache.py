#!/usr/bin/env python3
"""Tests for the script to extract Application Compatibility Cache information."""

import unittest

from winregrc.scripts import appcompatcache

from tests import test_lib


class AppCompatCacheScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Application Compatibility Cache information."""

    def _CreateRegistry(self, values):
        """Creates a Windows Registry with a Windows XP AppCompatibility key.

        Args:
          values (list[dfwinreg.FakeWinRegistryValue]): values of the key.

        Returns:
          dfwinreg.WinRegistry: Windows Registry.
        """
        cache_key = test_lib.CreateRegistryKey("AppCompatibility", values=values)
        return test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\System",
                [("\\CurrentControlSet\\Control\\Session Manager", cache_key)],
            )
        )

    def testMain(self):
        """Tests the Main function."""
        # Windows XP cache with a single entry: header, LRU entries padding up to
        # offset 400 and a cached entry of 552 bytes.
        header = b"".join(
            value.to_bytes(4, "little") for value in (0xDEADBEEF, 1, 0, 0)
        )
        cached_entry = b"".join(
            [
                "C:\\test.exe".encode("utf-16-le").ljust(528, b"\0"),
                (116444736000000000).to_bytes(8, "little"),
                (1024).to_bytes(8, "little"),
                bytes(8),
            ]
        )
        value_data = b"".join([header.ljust(400, b"\0"), cached_entry])

        registry = self._CreateRegistry(
            [test_lib.CreateBinaryValue("AppCompatCache", value_data)]
        )
        expected_output = (
            "Last modification time\t\t\t\t\t\t\t: 1970-01-01 00:00:00.0000000 UTC\n"
            "Path\t\t\t\t\t\t\t\t\t: C:\\test.exe\n"
            "\n"
        )

        output = self._RunWithRegistry(appcompatcache, registry)
        self.assertEqual(output, expected_output)

        # There is no numbered control set to process.
        output = self._RunWithRegistry(appcompatcache, registry, ["--all"])
        self.assertEqual(output, "No application compatibility cache entries found.\n")

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(appcompatcache, test_lib.CreateRegistry())
        self.assertEqual(output, "No application compatibility cache entries found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(appcompatcache)


if __name__ == "__main__":
    unittest.main()
