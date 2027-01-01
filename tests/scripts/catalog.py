#!/usr/bin/env python3
"""Tests for the script to extract a catalog of Windows Registry keys and values."""

import os
import tempfile
import unittest

from dfwinreg import creg as dfwinreg_creg
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import regf as dfwinreg_regf

from winregrc.scripts import catalog

from tests import test_lib


class TestRegistryFile(dfwinreg_fake.FakeWinRegistryFile):
    """Windows Registry file stub with keys that have at most one value."""

    def Open(self, file_object):
        """Opens the Windows Registry file.

        Args:
          file_object (file): file-like object.

        Returns:
          bool: True if successful or False if not.
        """
        for name in ("key1", "key2"):
            registry_key = test_lib.CreateRegistryKey(
                name, values=[test_lib.CreateStringValue("value", "data")]
            )
            self.AddKeyByPath("\\", registry_key)

        return super().Open(file_object)


class ErrorRegistryFile(dfwinreg_fake.FakeWinRegistryFile):
    """Windows Registry file stub that cannot be opened."""

    def Open(self, file_object):
        """Opens the Windows Registry file.

        Args:
          file_object (file): file-like object.

        Raises:
          OSError: for testing.
        """
        raise OSError("Unable to open for testing purposes.")


class CatalogScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract a catalog of keys and values."""

    def _RunScript(self, arguments, data=b"data", open_result=True):
        """Runs the script on a temporary source file.

        Args:
          arguments (list[str]): arguments in addition to the source.
          data (Optional[bytes]): content of the source file.
          open_result (Optional[bool]): False if opening the output writer should
              fail.

        Returns:
          tuple[int, str]: exit code and output.
        """
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = os.path.join(temporary_directory, "source")
            with open(path, "wb") as file_object:
                file_object.write(data)

            return test_lib.RunScript(
                catalog, [*arguments, path], open_result=open_result
            )

    def testMain(self):
        """Tests the Main function."""
        with test_lib.ReplaceAttribute(
            dfwinreg_regf, "REGFWinRegistryFile", TestRegistryFile
        ):
            exit_code, output = self._RunScript([])
            self.assertEqual(exit_code, 0)
            self.assertEqual(
                output, "\\\n\\key1\n\tvalue\tREG_SZ\n\\key2\n\tvalue\tREG_SZ\n"
            )

            exit_code, output = self._RunScript(["--group-keys"])
            self.assertEqual(exit_code, 0)
            self.assertEqual(output, "\\\n\n\\key1\n\\key2\n\tvalue\tREG_SZ\n\n")

    def testMainWithCREGFile(self):
        """Tests the Main function with a Windows 9x/Me Registry file."""
        with test_lib.ReplaceAttribute(
            dfwinreg_regf, "REGFWinRegistryFile", ErrorRegistryFile
        ):
            with test_lib.ReplaceAttribute(
                dfwinreg_creg, "CREGWinRegistryFile", TestRegistryFile
            ):
                exit_code, output = self._RunScript([])

        self.assertEqual(exit_code, 0)
        self.assertIn("\\key2\n", output)

    def testMainWithoutResults(self):
        """Tests the Main function without keys and values."""

        class TestCollector:
            """Catalog collector stub without results."""

            def __init__(self, **unused_kwargs):
                """Initializes a catalog collector stub."""
                super().__init__()

            def Collect(self, unused_root_key):
                """Collects nothing.

                Returns:
                  list[CatalogKeyDescriptor]: empty list.
                """
                return []

        with test_lib.ReplaceAttribute(
            dfwinreg_regf, "REGFWinRegistryFile", TestRegistryFile
        ):
            with test_lib.ReplaceAttribute(
                catalog.catalog, "CatalogCollector", TestCollector
            ):
                exit_code, output = self._RunScript([])

        self.assertEqual(exit_code, 0)
        self.assertEqual(output, "No keys and values found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestMissingSource(catalog)

        exit_code, output = self._RunScript([], data=b"not a Registry file")
        self.assertEqual(exit_code, 1)
        self.assertEqual(output, "Unable to open Windows Registry file.\n")

        with test_lib.ReplaceAttribute(
            dfwinreg_regf, "REGFWinRegistryFile", TestRegistryFile
        ):
            exit_code, output = self._RunScript([], open_result=False)

        self.assertEqual(exit_code, 1)
        self.assertIn("Unable to open output writer.", output)


if __name__ == "__main__":
    unittest.main()
