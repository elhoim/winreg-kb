#!/usr/bin/env python3
"""Tests for the services collector."""

import contextlib
import io
import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from winregrc import services

from tests import test_lib as shared_test_lib


class TestServicesOutputWriter(shared_test_lib.TestOutputWriter):
    """Output writer that records Windows services.

    Attributes:
      windows_services (list[WindowsService]): Windows services.
    """

    def __init__(self):
        """Initializes an output writer."""
        super().__init__()
        self.windows_services = []

    def WriteWindowsService(self, service):
        """Writes a Windows service.

        Args:
          service (WindowsService): Windows service.
        """
        self.windows_services.append(service)


class TestKeyWithDuplicates:
    """Windows Registry key stub of which sub keys can have the same name.

    Attributes:
      name (str): name of the key.
    """

    def __init__(self, name, subkeys):
        """Initializes a key stub.

        Args:
          name (str): name of the key.
          subkeys (list[object]): sub keys.
        """
        super().__init__()
        self._subkeys = subkeys
        self.name = name

    def GetSubkeyByName(self, unused_name):
        """Retrieves the Services sub key.

        Returns:
          object: sub key.
        """
        return self._subkeys[0]

    def GetSubkeys(self):
        """Retrieves the sub keys.

        Returns:
          list[object]: sub keys.
        """
        return self._subkeys


class TestRegistry:
    """Windows Registry stub with a single key."""

    def __init__(self, registry_key):
        """Initializes a Windows Registry stub.

        Args:
          registry_key (object): key returned by every look up.
        """
        super().__init__()
        self._registry_key = registry_key

    def GetKeyByPath(self, unused_key_path):
        """Retrieves the key.

        Returns:
          object: key.
        """
        return self._registry_key


class HashableWindowsService(services.WindowsService):
    """Windows service that can be added to a set.

    WindowsService defines __eq__ without __hash__, which Compare requires to
    collect the differences.
    """

    __hash__ = object.__hash__


class WindowsServicesCollectorTest(shared_test_lib.BaseTestCase):
    """Tests for the services collector."""

    _DESCRIPTION = "@%SystemRoot%\\System32\\wwansvc.dll,-258"
    _DISPLAY_NAME = "@%SystemRoot%\\System32\\wwansvc.dll,-257"
    _IMAGE_PATH = "%SystemRoot%\\system32\\svchost.exe -k LocalServiceNoNetwork"
    _OBJECT_NAME = "NT Authority\\LocalService"

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_LOCAL_MACHINE\\System"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("Services")
        registry_file.AddKeyByPath("\\CurrentControlSet", registry_key)

        subkey = dfwinreg_fake.FakeWinRegistryKey("WwanSvc")
        registry_key.AddSubkey("WwanSvc", subkey)

        value_data = self._DESCRIPTION.encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Description", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        subkey.AddValue(registry_value)

        value_data = self._DISPLAY_NAME.encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "DisplayName", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        subkey.AddValue(registry_value)

        value_data = self._IMAGE_PATH.encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "ImagePath", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        subkey.AddValue(registry_value)

        value_data = self._OBJECT_NAME.encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "ObjectName", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        subkey.AddValue(registry_value)

        value_data = b"\x03\x00\x00\x00"
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Start", data=value_data, data_type=dfwinreg_definitions.REG_DWORD
        )
        subkey.AddValue(registry_value)

        value_data = b"\x20\x00\x00\x00"
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Type", data=value_data, data_type=dfwinreg_definitions.REG_DWORD
        )
        subkey.AddValue(registry_value)

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)
        return registry

    def _CreateServiceKey(self, name, start_value):
        """Creates a service key.

        Args:
          name (str): name of the service.
          start_value (int): start value.

        Returns:
          dfwinreg.FakeWinRegistryKey: Windows Registry key.
        """
        return shared_test_lib.CreateRegistryKey(
            name, values=[shared_test_lib.CreateIntegerValue("Start", start_value)]
        )

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        collector_object = services.WindowsServicesCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 1)

        windows_service = test_results[0]
        self.assertIsNotNone(windows_service)
        self.assertEqual(windows_service.description, self._DESCRIPTION)
        self.assertEqual(windows_service.display_name, self._DISPLAY_NAME)
        self.assertEqual(windows_service.image_path, self._IMAGE_PATH)
        self.assertEqual(windows_service.name, "WwanSvc")
        self.assertEqual(windows_service.object_name, self._OBJECT_NAME)
        self.assertEqual(windows_service.service_type, 32)
        self.assertEqual(windows_service.start_value, 3)

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        collector_object = services.WindowsServicesCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 0)

    def testCollectAllControlSets(self):
        """Tests the Collect function on all control sets."""
        registry = shared_test_lib.CreateControlSetsRegistry(["first"], ["second"])
        collector_object = services.WindowsServicesCollector()

        # A key that is not a control set is ignored.
        registry.GetKeyByPath("HKEY_LOCAL_MACHINE\\System").AddSubkey(
            "Control",
            shared_test_lib.CreateRegistryKey(
                "Control",
                subkeys=[
                    shared_test_lib.CreateRegistryKey(
                        "Services",
                        subkeys=[shared_test_lib.CreateRegistryKey("other")],
                    )
                ],
            ),
        )

        results = list(collector_object.Collect(registry, all_control_sets=True))
        self.assertEqual([item.name for item in results], ["first", "second"])

        results = list(
            collector_object.Collect(
                shared_test_lib.CreateRegistry(), all_control_sets=True
            )
        )
        self.assertEqual(results, [])

    def testCompare(self):
        """Tests the Compare function."""
        output_writer = TestServicesOutputWriter()
        collector_object = services.WindowsServicesCollector()

        registry = shared_test_lib.CreateControlSetsRegistry(["Same"], ["Same"])
        # A control set without a Services key is ignored.
        registry.GetKeyByPath("HKEY_LOCAL_MACHINE\\System").AddSubkey(
            "ControlSet003", shared_test_lib.CreateRegistryKey("ControlSet003")
        )

        result = collector_object.Compare(registry, output_writer)

        self.assertTrue(result)
        self.assertEqual(output_writer.windows_services, [])

    def testCompareWithDuplicateServices(self):
        """Tests the Compare function with duplicate service names."""
        # Only the first service with the same name is compared, hence there are no
        # differences between the control sets.
        control_set_keys = [
            TestKeyWithDuplicates(
                name,
                [
                    TestKeyWithDuplicates(
                        "Services",
                        [
                            self._CreateServiceKey("name", start_value)
                            for start_value in start_values
                        ],
                    )
                ],
            )
            for name, start_values in (
                ("ControlSet001", (1, 2)),
                ("ControlSet002", (1,)),
            )
        ]
        system_key = TestKeyWithDuplicates("System", control_set_keys)
        output_writer = TestServicesOutputWriter()
        collector_object = services.WindowsServicesCollector()

        result = collector_object.Compare(TestRegistry(system_key), output_writer)

        self.assertTrue(result)
        self.assertEqual(output_writer.windows_services, [])

    def testCompareEmpty(self):
        """Tests the Compare function on an empty Registry."""
        collector_object = services.WindowsServicesCollector()

        result = collector_object.Compare(
            shared_test_lib.CreateRegistry(), TestServicesOutputWriter()
        )

        self.assertFalse(result)

    def testCompareWithDifferences(self):
        """Tests the Compare function with differences between control sets."""
        registry = shared_test_lib.CreateControlSetsRegistry(
            [
                self._CreateServiceKey("changed", 2),
                self._CreateServiceKey("removed", 3),
                self._CreateServiceKey("same", 1),
            ],
            [
                self._CreateServiceKey("added", 0),
                self._CreateServiceKey("changed", 4),
                self._CreateServiceKey("same", 1),
            ],
        )

        for debug, expected_output in ((False, ""), (True, "Not defined\n" * 2)):
            output_writer = TestServicesOutputWriter()
            collector_object = services.WindowsServicesCollector(debug=debug)

            with contextlib.redirect_stdout(io.StringIO()) as output:
                with shared_test_lib.ReplaceAttribute(
                    services, "WindowsService", HashableWindowsService
                ):
                    result = collector_object.Compare(registry, output_writer)

            self.assertTrue(result)
            self.assertEqual(output.getvalue(), expected_output)
            self.assertEqual(
                sorted(
                    (service.name, service.start_value)
                    for service in output_writer.windows_services
                ),
                [("added", 0), ("changed", 2), ("changed", 4), ("removed", 3)],
            )


class WindowsServiceTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows service."""

    _ARGUMENTS = ("name", 0x10, "display", "description", "path", "object", 2)

    def testEquality(self):
        """Tests the __eq__ and __ne__ functions."""
        windows_service = services.WindowsService(*self._ARGUMENTS)
        same_service = services.WindowsService(*self._ARGUMENTS)

        # pylint: disable=unnecessary-dunder-call
        self.assertTrue(windows_service.__eq__(same_service))
        self.assertFalse(windows_service.__ne__(same_service))
        self.assertFalse(windows_service.__eq__(None))
        self.assertTrue(windows_service.__ne__(None))

        for index in range(len(self._ARGUMENTS)):
            arguments = list(self._ARGUMENTS)
            arguments[index] = "other"
            other_service = services.WindowsService(*arguments)

            self.assertFalse(windows_service.__eq__(other_service), index)
            self.assertTrue(windows_service.__ne__(other_service), index)

    def testGetDescriptions(self):
        """Tests the description functions."""
        windows_service = services.WindowsService(*self._ARGUMENTS)

        self.assertEqual(windows_service.GetObjectNameDescription(), "Account name")
        self.assertEqual(
            windows_service.GetServiceTypeDescription(), "Stand-alone service"
        )
        self.assertEqual(windows_service.GetStartValueDescription(), "Automatic")

        windows_service.service_type = 0x100
        windows_service.start_value = 9

        self.assertEqual(windows_service.GetObjectNameDescription(), "Object name")
        self.assertEqual(
            windows_service.GetServiceTypeDescription(), "Unknown 0x00000100"
        )
        self.assertEqual(
            windows_service.GetStartValueDescription(), "Unknown 0x00000009"
        )


if __name__ == "__main__":
    unittest.main()
