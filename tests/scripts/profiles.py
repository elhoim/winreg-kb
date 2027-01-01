#!/usr/bin/env python3
"""Tests for the script to extract user profiles."""

import unittest

from winregrc.scripts import profiles

from tests import test_lib


class UserProfilesScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract user profiles."""

    def testMain(self):
        """Tests the Main function."""
        profile_key = test_lib.CreateRegistryKey(
            "S-1-5-18",
            values=[test_lib.CreateStringValue("ProfileImagePath", "C:\\profile")],
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [
                    (
                        "\\Microsoft\\Windows NT\\CurrentVersion\\ProfileList",
                        profile_key,
                    )
                ],
            )
        )
        written = []

        # TODO: compare the output of WriteUserProfile.
        with test_lib.ReplaceAttribute(
            profiles.StdoutWriter,
            "WriteUserProfile",
            lambda self, user_profile: written.append(
                (user_profile.security_identifier, user_profile.profile_path)
            ),
        ):
            output = self._RunWithRegistry(profiles, registry)

        self.assertEqual(written, [("S-1-5-18", "C:\\profile")])
        self.assertEqual(output, "\n")

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(profiles, test_lib.CreateRegistry())
        self.assertEqual(output, "No user profiles found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(profiles)


if __name__ == "__main__":
    unittest.main()
