#!/usr/bin/env python3
"""Tests for the script to extract shell folder identifiers."""

import contextlib
import io
import unittest

from winregrc.scripts import shellfolders

from tests import test_lib


class ShellFoldersScriptTest(test_lib.SourceDefinitionsScriptTestCase):
    """Tests for the script to extract shell folder identifiers."""

    def _CreateRegistry(self, names):
        """Creates a Windows Registry with shell folders.

        Args:
          names (dict[str, str]): name per identifier.

        Returns:
          dfwinreg.WinRegistry: Windows Registry.
        """
        keys = []
        for identifier, name in names.items():
            values = []
            if name is not None:
                values.append(test_lib.CreateStringValue("", name))

            class_identifier_key = test_lib.CreateRegistryKey(
                identifier,
                subkeys=[test_lib.CreateRegistryKey("ShellFolder")],
                values=values,
            )
            keys.append(("\\Classes\\CLSID", class_identifier_key))

        return test_lib.CreateRegistry(("HKEY_LOCAL_MACHINE\\Software", keys))

    def testMain(self):
        """Tests the Main function."""
        registry = self._CreateRegistry({"{B}": "a\\b", "{A}": "\x00"})

        output = self._RunWithSource(
            shellfolders, registry, ["--windows-version", "Windows 10"]
        )
        # Backslashes in the name are escaped and an empty name is not written.
        self.assertEqual(
            output,
            "# winreg-kb shellfolder definitions\n"
            "---\n"
            'identifier: "{a}"\n'
            'windows_versions: ["Windows 10"]\n'
            "---\n"
            'identifier: "{b}"\n'
            'name: "a\\\\b"\n'
            'windows_versions: ["Windows 10"]\n',
        )

        output = self._RunWithSource(shellfolders, registry)
        self.assertEqual(output, "# winreg-kb shellfolder definitions\n")

    def testMainWithSourceDefinitions(self):
        """Tests the Main function with a source definitions file."""
        registries = [
            self._CreateRegistry({"{a}": ""}),
            None,
            self._CreateRegistry({"{a}": "First"}),
            self._CreateRegistry({"{a}": "Second"}),
            self._CreateRegistry({"{a}": "Second"}),
            self._CreateRegistry({"{a}": "First"}),
            self._CreateRegistry({"{a}": ""}),
        ]

        output = self._RunWithDefinitions(shellfolders, registries)

        # The Windows versions are sorted by release year.
        self.assertEqual(
            output,
            "# winreg-kb shellfolder definitions\n"
            "---\n"
            'identifier: "{a}"\n'
            'name: "First"\n'
            'alternate_names: ["Second"]\n'
            'windows_versions: ["Windows 98", "Windows 2000", "Windows XP 32-bit", '
            '"Windows Vista", "Windows 7", "Windows 10 (1511)"]\n',
        )

    def testWriteShellFolderWithClassName(self):
        """Tests the WriteShellFolder function with a class name."""

        class TestShellFolder:
            """Shell folder with both a class name and a name."""

            alternate_names = []
            class_name = "CLSID_Test"
            identifier = "{a}"
            name = "Name"

        with contextlib.redirect_stdout(io.StringIO()) as output:
            shellfolders.StdoutWriter().WriteShellFolder(TestShellFolder(), [])

        self.assertEqual(
            output.getvalue(),
            "---\n"
            'identifier: "{a}"\n'
            "class_name: CLSID_Test\n"
            'name: "Name"\n'
            "windows_versions: []\n",
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithSource(shellfolders, test_lib.CreateRegistry())
        self.assertEqual(output, "No shell folder identifiers found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailuresWithSource(
            shellfolders, self._CreateRegistry({"{a}": "Name"})
        )


if __name__ == "__main__":
    unittest.main()
