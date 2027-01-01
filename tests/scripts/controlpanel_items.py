#!/usr/bin/env python3
"""Tests for the script to extract Windows control panel items."""

import unittest

from winregrc.scripts import controlpanel_items

from tests import test_lib


class ControlPanelItemsScriptTest(test_lib.SourceDefinitionsScriptTestCase):
    """Tests for the script to extract Windows control panel items."""

    def _CreateRegistry(self, module_names):
        """Creates a Windows Registry with control panel items.

        Args:
          module_names (dict[str, str]): module name per identifier.

        Returns:
          dfwinreg.WinRegistry: Windows Registry.
        """
        keys = []
        for identifier, module_name in module_names.items():
            values = []
            if module_name:
                values.append(test_lib.CreateStringValue("", module_name))

            keys.append(
                (
                    "\\Microsoft\\Windows\\CurrentVersion\\Explorer\\ControlPanel\\"
                    "NameSpace",
                    test_lib.CreateRegistryKey(identifier, values=values),
                )
            )

        return test_lib.CreateRegistry(("HKEY_LOCAL_MACHINE\\Software", keys))

    def testMain(self):
        """Tests the Main function."""
        registry = self._CreateRegistry({"{B}": "b.dll", "{A}": "{A}"})

        output = self._RunWithSource(
            controlpanel_items, registry, ["--windows-version", "Windows 10"]
        )
        # A module name that is the same as the identifier is ignored.
        self.assertEqual(
            output,
            "# winreg-kb controlpanel items definitions\n"
            "---\n"
            'identifier: "{a}"\n'
            'windows_versions: ["Windows 10"]\n'
            "---\n"
            'identifier: "{b}"\n'
            'module_name: "b.dll"\n'
            'windows_versions: ["Windows 10"]\n',
        )

    def testMainWithSourceDefinitions(self):
        """Tests the Main function with a source definitions file."""
        registries = [
            self._CreateRegistry({"{a}": None}),
            None,
            self._CreateRegistry({"{a}": "first.dll"}),
            self._CreateRegistry({"{a}": "second.dll"}),
            self._CreateRegistry({"{a}": "second.dll"}),
            self._CreateRegistry({"{a}": "first.dll"}),
            self._CreateRegistry({"{a}": None}),
        ]

        output = self._RunWithDefinitions(controlpanel_items, registries)

        # The Windows versions are sorted by release year.
        self.assertEqual(
            output,
            "# winreg-kb controlpanel items definitions\n"
            "---\n"
            'identifier: "{a}"\n'
            'module_name: "first.dll"\n'
            'alternate_module_names: ["second.dll"]\n'
            'windows_versions: ["Windows 98", "Windows 2000", "Windows XP 32-bit", '
            '"Windows Vista", "Windows 7", "Windows 10 (1511)"]\n',
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithSource(controlpanel_items, test_lib.CreateRegistry())
        self.assertEqual(output, "No control panel items found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailuresWithSource(
            controlpanel_items, self._CreateRegistry({"{a}": None})
        )


if __name__ == "__main__":
    unittest.main()
