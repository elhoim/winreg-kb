#!/usr/bin/env python3
"""Tests for the script to extract Windows Event Log providers."""

import unittest

from winregrc import eventlog_providers as eventlog_providers_collector
from winregrc.scripts import eventlog_providers

from tests import test_lib


class StdoutWriterTest(test_lib.BaseTestCase):
    """Tests for the stdout output writer."""

    def testWriteEventLogProvider(self):
        """Tests the WriteEventLogProvider function."""
        provider = eventlog_providers_collector.EventLogProvider()
        provider.name = "Provider"
        provider.identifier = "{guid1}"
        provider.additional_identifier = "{guid2}"
        provider.log_types = ["System", "Application"]
        provider.log_sources = ["b", "a"]
        provider.category_message_files = {"c2.dll", "c1.dll"}
        provider.event_message_files = {"e2.dll", "e1.dll"}
        provider.parameter_message_files = {"p2.dll", "p1.dll"}

        output_writer = test_lib.TestOutputWriter()
        eventlog_providers.StdoutWriter.WriteEventLogProvider(output_writer, provider)

        self.assertEqual(
            "".join(output_writer.output),
            "Name\t\t\t\t: Provider\n"
            "Identifier\t\t\t: {guid1}\n"
            "Additional identifier\t\t: {guid2}\n"
            "Log type(s)\t\t\t: Application\n"
            "\t\t\t\t: System\n"
            "Log source(s)\t\t\t: a\n"
            "\t\t\t\t: b\n"
            "Category message file(s)\t: c1.dll\n"
            "\t\t\t\t: c2.dll\n"
            "Event message file(s)\t\t: e1.dll\n"
            "\t\t\t\t: e2.dll\n"
            "Parameter message file(s)\t: p1.dll\n"
            "\t\t\t\t: p2.dll\n"
            "\n",
        )

    def testWriteEventLogProviderWithoutValues(self):
        """Tests the WriteEventLogProvider function on an empty provider."""
        provider = eventlog_providers_collector.EventLogProvider()

        output_writer = test_lib.TestOutputWriter()
        eventlog_providers.StdoutWriter.WriteEventLogProvider(output_writer, provider)

        self.assertEqual(output_writer.output, ["\n"])


class EventLogProvidersScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Windows Event Log providers."""

    def testMain(self):
        """Tests the Main function."""
        publisher_key = test_lib.CreateRegistryKey(
            "{GUID}", values=[test_lib.CreateStringValue("", "Publisher")]
        )
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [
                    (
                        "\\Microsoft\\Windows\\CurrentVersion\\WINEVT\\Publishers",
                        publisher_key,
                    )
                ],
            )
        )

        output = self._RunWithRegistry(eventlog_providers, registry)
        self.assertEqual(
            output, "Name\t\t\t\t: Publisher\nIdentifier\t\t\t: {guid}\n\n"
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(eventlog_providers, test_lib.CreateRegistry())
        self.assertEqual(output, "No Windows Event Log providers found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(eventlog_providers)


if __name__ == "__main__":
    unittest.main()
