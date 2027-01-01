#!/usr/bin/env python3
"""Tests for the Windows Event Log providers collector."""

import unittest

from dfwinreg import regf as dfwinreg_regf
from dfwinreg import registry as dfwinreg_registry

from winregrc import eventlog_providers

from tests import test_lib as shared_test_lib


class TestPublishersKey:
    """WINEVT publishers key stub with sub keys that differ in case."""

    def GetSubkeys(self):
        """Retrieves the sub keys.

        Yields:
          dfwinreg.WinRegistryKey: sub key.
        """
        for name, message_file in (("{ABC}", "a.dll"), ("{abc}", "b.dll")):
            yield shared_test_lib.CreateRegistryKey(
                name,
                values=[
                    shared_test_lib.CreateStringValue("MessageFileName", message_file)
                ],
            )


class EventLogProvidersCollectorTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows Event Log providers collector."""

    def _CreateProviderKey(self, name, **values):
        """Creates an Event Log provider key.

        Args:
          name (str): name of the key.
          values (dict[str, str]): string values.

        Returns:
          dfwinreg.FakeWinRegistryKey: Windows Registry key.
        """
        return shared_test_lib.CreateRegistryKey(
            name,
            values=[
                shared_test_lib.CreateStringValue(value_name, value)
                for value_name, value in values.items()
            ],
        )

    def testCollect(self):
        """Tests the Collect function."""
        software_test_path = self._GetTestFilePath(["SOFTWARE"])
        self._SkipIfPathNotExists(software_test_path)

        system_test_path = self._GetTestFilePath(["SYSTEM"])
        self._SkipIfPathNotExists(system_test_path)

        registry = dfwinreg_registry.WinRegistry()

        with open(software_test_path, "rb") as software_file_object:
            with open(system_test_path, "rb") as system_file_object:
                registry_file = dfwinreg_regf.REGFWinRegistryFile(
                    ascii_codepage="cp1252"
                )
                registry_file.Open(software_file_object)

                key_path_prefix = registry.GetRegistryFileMapping(registry_file)
                registry_file.SetKeyPathPrefix(key_path_prefix)
                registry.MapFile(key_path_prefix, registry_file)

                registry_file = dfwinreg_regf.REGFWinRegistryFile(
                    ascii_codepage="cp1252"
                )
                registry_file.Open(system_file_object)

                key_path_prefix = registry.GetRegistryFileMapping(registry_file)
                registry_file.SetKeyPathPrefix(key_path_prefix)
                registry.MapFile(key_path_prefix, registry_file)

                collector_object = eventlog_providers.EventLogProvidersCollector()

                test_results = list(collector_object.Collect(registry))

        self.assertEqual(len(test_results), 974)

        eventlog_provider = test_results[0]
        self.assertIsNone(eventlog_provider.identifier)
        self.assertIsNone(eventlog_provider.name)
        self.assertEqual(eventlog_provider.log_sources, [".NET Runtime"])
        self.assertEqual(eventlog_provider.log_types, ["Application"])
        self.assertEqual(eventlog_provider.category_message_files, set())
        self.assertEqual(
            eventlog_provider.event_message_files,
            set(["C:\\Windows\\System32\\mscoree.dll"]),
        )
        self.assertEqual(eventlog_provider.parameter_message_files, set())

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        collector_object = eventlog_providers.EventLogProvidersCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 0)

    def testCollectWithMergedProviders(self):
        """Tests the Collect function with providers from both sources."""
        publisher_keys = [
            self._CreateProviderKey(
                "{GUID-1}", **{"": "Publisher1", "MessageFileName": "one.dll"}
            ),
            self._CreateProviderKey("{guid-2}", **{"": "Publisher2"}),
            self._CreateProviderKey("{guid-3}", **{"": "Publisher3"}),
        ]
        application_key = shared_test_lib.CreateRegistryKey(
            "Application",
            subkeys=[
                # Matches a publisher by identifier.
                self._CreateProviderKey(
                    "Source1",
                    ProviderGuid="{GUID-1}",
                    CategoryMessageFile="category.dll",
                    ParameterMessageFile="parameter.dll",
                ),
                # Matches a publisher by name with another identifier.
                self._CreateProviderKey("Publisher2", ProviderGuid="{guid-9}"),
                # Matches a publisher by name without identifier.
                self._CreateProviderKey(
                    "Publisher3", EventMessageFile=" a.dll ; ;b.dll;"
                ),
                self._CreateProviderKey("Standalone"),
            ],
        )
        system_key = shared_test_lib.CreateRegistryKey(
            "System",
            subkeys=[
                self._CreateProviderKey("Source1", ProviderGuid="{guid-1}"),
                self._CreateProviderKey("Publisher3"),
            ],
        )
        registry = shared_test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [
                    ("\\Microsoft\\Windows\\CurrentVersion\\WINEVT\\Publishers", key)
                    for key in publisher_keys
                ],
            ),
            (
                "HKEY_LOCAL_MACHINE\\System",
                [
                    ("\\CurrentControlSet\\Services\\EventLog", key)
                    for key in (application_key, system_key)
                ],
            ),
        )
        collector_object = eventlog_providers.EventLogProvidersCollector()

        results = list(collector_object.Collect(registry))

        self.assertEqual(
            [
                (
                    provider.name,
                    provider.identifier,
                    provider.additional_identifier,
                    provider.log_sources,
                    provider.log_types,
                )
                for provider in results
            ],
            [
                ("Publisher2", "{guid-2}", "{guid-9}", ["Publisher2"], ["Application"]),
                (
                    "Publisher3",
                    "{guid-3}",
                    None,
                    ["Publisher3"],
                    ["Application", "System"],
                ),
                (
                    "Publisher1",
                    "{guid-1}",
                    None,
                    ["Source1"],
                    ["Application", "System"],
                ),
                (None, None, None, ["Standalone"], ["Application"]),
            ],
        )
        self.assertEqual(results[1].event_message_files, {"a.dll", "b.dll"})
        self.assertEqual(results[2].category_message_files, {"category.dll"})
        self.assertEqual(results[2].event_message_files, {"one.dll"})
        self.assertEqual(results[2].parameter_message_files, {"parameter.dll"})

    def testCollectEventLogProvidersWithDuplicatePublishers(self):
        """Tests merging publishers that have the same identifier."""
        # pylint: disable=protected-access
        collector_object = eventlog_providers.EventLogProvidersCollector()

        results = list(
            collector_object._CollectEventLogProviders(None, TestPublishersKey())
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].identifier, "{abc}")
        self.assertEqual(results[0].event_message_files, {"a.dll", "b.dll"})

    def testNormalizeMessageFiles(self):
        """Tests the _NormalizeMessageFiles function."""
        # pylint: disable=protected-access
        collector_object = eventlog_providers.EventLogProvidersCollector()

        message_files = collector_object._NormalizeMessageFiles(
            ["File.dll", "file.DLL", "other.dll"]
        )

        self.assertEqual(message_files, {"File.dll", "other.dll"})


if __name__ == "__main__":
    unittest.main()
