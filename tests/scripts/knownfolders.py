#!/usr/bin/env python3
"""Tests for the script to extract Windows known folders."""

import unittest

from winregrc.scripts import knownfolders

from tests import test_lib


class KnownFoldersScriptTest(test_lib.SourceDefinitionsScriptTestCase):
    """Tests for the script to extract Windows known folders."""

    def _CreateRegistry(self, folders):
        """Creates a Windows Registry with known folders.

        Args:
          folders (dict[str, tuple[str, str]]): name and localized name per
              identifier.

        Returns:
          dfwinreg.WinRegistry: Windows Registry.
        """
        keys = []
        for identifier, (name, localized_name) in folders.items():
            values = [test_lib.CreateStringValue("Name", name)]
            if localized_name:
                values.append(
                    test_lib.CreateStringValue("LocalizedName", localized_name)
                )

            keys.append(
                (
                    "\\Microsoft\\Windows\\CurrentVersion\\Explorer\\"
                    "FolderDescriptions",
                    test_lib.CreateRegistryKey(identifier, values=values),
                )
            )

        return test_lib.CreateRegistry(("HKEY_LOCAL_MACHINE\\Software", keys))

    def testMain(self):
        """Tests the Main function."""
        registry = self._CreateRegistry(
            {"{B}": ("Music", "@shell32.dll,-1"), "{A}": ("Desktop", None)}
        )

        output = self._RunWithSource(
            knownfolders, registry, ["--windows-version", "Windows 10"]
        )
        self.assertEqual(
            output,
            "# winreg-kb knownfolder definitions\n"
            "---\n"
            'identifier: "{a}"\n'
            'display_name: "Desktop"\n'
            'windows_versions: ["Windows 10"]\n'
            "---\n"
            'identifier: "{b}"\n'
            'display_name: "Music"\n'
            'localized_display_name: "@shell32.dll,-1"\n'
            'windows_versions: ["Windows 10"]\n',
        )

    def testMainWithSourceDefinitions(self):
        """Tests the Main function with a source definitions file."""
        registries = [
            self._CreateRegistry({"{a}": ("", None)}),
            None,
            self._CreateRegistry({"{a}": ("First", None)}),
            self._CreateRegistry({"{a}": ("Second", None)}),
            self._CreateRegistry({"{a}": ("Second", None)}),
            self._CreateRegistry({"{a}": ("First", None)}),
            self._CreateRegistry({"{a}": ("", None)}),
        ]

        output = self._RunWithDefinitions(knownfolders, registries)

        # The Windows versions are sorted by release year.
        self.assertEqual(
            output,
            "# winreg-kb knownfolder definitions\n"
            "---\n"
            'identifier: "{a}"\n'
            'display_name: "First"\n'
            'alternate_display_names: ["Second"]\n'
            'windows_versions: ["Windows 98", "Windows 2000", "Windows XP 32-bit", '
            '"Windows Vista", "Windows 7", "Windows 10 (1511)"]\n',
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithSource(knownfolders, test_lib.CreateRegistry())
        self.assertEqual(output, "No known folders found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailuresWithSource(
            knownfolders, self._CreateRegistry({"{a}": ("Name", None)})
        )


if __name__ == "__main__":
    unittest.main()
