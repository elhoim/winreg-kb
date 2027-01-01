#!/usr/bin/env python3
"""Tests for the script to extract Security Account Manager (SAM) information."""

import unittest

from winregrc.scripts import sam

from tests import test_lib


class SecurityAccountManagerScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Security Account Manager (SAM) information."""

    def _GetValues(self, output):
        """Retrieves the values from the output.

        Args:
          output (str): output.

        Returns:
          dict[str, str]: values per description.
        """
        values = {}
        for line in output.splitlines():
            if line:
                description, _, value = line.partition(": ")
                values[description.rstrip("\t")] = value

        return values

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateUserAccountRegistry(
            test_lib.CreateFValueData(
                last_login_time=116444736000000000, codepage=1252
            ),
            test_lib.CreateVValueData(
                ["user", "Full Name", "A comment", "A user comment"]
            ),
        )

        output = self._RunWithRegistry(sam, registry)

        self.assertEqual(
            self._GetValues(output),
            {
                "Username": "user",
                "Relative identifier (RID)": "1001",
                "Primary group identifier": "513",
                "Full name": "Full Name",
                "Comment": "A comment",
                "User comment": "A user comment",
                "Last log-in time": "1970-01-01 00:00:00.0000000 UTC",
                "Last password set time": "Not set (0)",
                "Account expiration time": "Never (0x7fffffffffffffff)",
                "Last password failure time": "Not set (0)",
                "Number of log-ons": "3",
                "Number of password failures": "2",
                "Codepage": "1252",
            },
        )

    def testMainWithoutOptionalValues(self):
        """Tests the Main function with an user account without optional values."""
        registry = test_lib.CreateUserAccountRegistry(
            test_lib.CreateFValueData(), test_lib.CreateVValueData(["user"])
        )

        output = self._RunWithRegistry(sam, registry)

        values = self._GetValues(output)
        self.assertEqual(values["Username"], "user")
        for description in ("Full name", "Comment", "User comment", "Codepage"):
            self.assertNotIn(description, values)

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(sam, test_lib.CreateRegistry())
        self.assertEqual(output, "No Security Account Manager key found.")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(sam)


if __name__ == "__main__":
    unittest.main()
