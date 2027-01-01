#!/usr/bin/env python3
"""Tests for the script to extract services information."""

import contextlib
import io
import unittest

from winregrc import services as services_collector
from winregrc.scripts import services

from tests import test_lib


class StdoutWriterTest(test_lib.BaseTestCase):
    """Tests for the stdout output writer."""

    def _WriteWindowsServices(self, windows_services, use_tsv=False):
        """Writes Windows services.

        Args:
          windows_services (list[WindowsService]): Windows services.
          use_tsv (Optional[bool]): True to write tab separated values.

        Returns:
          str: output.
        """
        output_writer = services.StdoutWriter(use_tsv=use_tsv)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            for windows_service in windows_services:
                output_writer.WriteWindowsService(windows_service)

        return output.getvalue()

    def testWriteWindowsService(self):
        """Tests the WriteWindowsService function."""
        windows_service = services_collector.WindowsService(
            "name", 0x10, "Display", "Description", "image.exe", "LocalSystem", 0
        )

        output = self._WriteWindowsServices([windows_service])
        self.assertEqual(
            output,
            "name\n"
            "\tType\t\t\t: Stand-alone service\n"
            "\tDisplay name\t\t: Display\n"
            "\tDescription\t\t: Description\n"
            "\tExecutable\t\t: image.exe\n"
            "\tAccount name\t\t: LocalSystem\n"
            "\tStart\t\t\t: Boot\n"
            "\n",
        )

        empty_service = services_collector.WindowsService(
            "empty", None, None, None, None, None, None
        )
        output = self._WriteWindowsServices([empty_service])
        self.assertEqual(output, "empty\n\n")

    def testWriteWindowsServiceAsTSV(self):
        """Tests the WriteWindowsService function with tab separated values."""
        windows_service = services_collector.WindowsService(
            "name", 0x20, "Display", "Description", "image.exe", None, 4
        )
        empty_service = services_collector.WindowsService(
            "empty", None, None, None, None, None, None
        )

        output = self._WriteWindowsServices(
            [windows_service, empty_service], use_tsv=True
        )
        self.assertEqual(
            output,
            "Service\tType\tDisplay name\tDescription\tExecutable\tStart\n"
            "name\tShared service\tDisplay\tDescription\timage.exe\tDisabled\n"
            "empty\t\t\t\t\t\n",
        )


class ServicesScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract services information."""

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateControlSetsRegistry(["first"], ["second"])

        output = self._RunWithRegistry(services, registry)
        self.assertEqual(output, "first\n\n")

        output = self._RunWithRegistry(services, registry, ["--all"])
        self.assertEqual(output, "first\n\nsecond\n\n")

        output = self._RunWithRegistry(services, registry, ["--tsv"])
        self.assertTrue(output.startswith("Service\t"))
        self.assertTrue(output.endswith("\nfirst\t\t\t\t\t\n"))

    def testMainWithDiff(self):
        """Tests the Main function comparing control sets."""
        registry = test_lib.CreateControlSetsRegistry(["same"], ["same"])

        output = self._RunWithRegistry(services, registry, ["--diff"])
        self.assertEqual(output, "")

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        registry = test_lib.CreateRegistry()

        output = self._RunWithRegistry(services, registry)
        self.assertEqual(output, "No Services key found.\n")

        output = self._RunWithRegistry(services, registry, ["--diff"])
        self.assertEqual(output, "No Services key found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(services)


if __name__ == "__main__":
    unittest.main()
