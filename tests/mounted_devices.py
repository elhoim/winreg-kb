#!/usr/bin/env python3
"""Tests for the Windows mounted devices collector."""

import unittest
import uuid

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from winregrc import errors
from winregrc import mounted_devices

from tests import test_lib as shared_test_lib


class MountedDevicesCollectorTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows mounted devices collector."""

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_LOCAL_MACHINE\\System"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("MountedDevices")
        registry_file.AddKeyByPath("\\", registry_key)

        value_data = b"\x78\x56\x34\x12\x00\x10\x00\x00\x00\x00\x00\x00"
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "\\DosDevices\\C:",
            data=value_data,
            data_type=dfwinreg_definitions.REG_BINARY,
        )
        registry_key.AddValue(registry_value)

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)
        return registry

    def _CollectValue(self, data):
        """Collects a single mounted devices value.

        Args:
          data (bytes): value data.

        Returns:
          MountedDevice: mounted device.
        """
        registry_key = shared_test_lib.CreateRegistryKey(
            "MountedDevices",
            values=[shared_test_lib.CreateBinaryValue("name", data)],
        )
        registry = shared_test_lib.CreateRegistry(
            ("HKEY_LOCAL_MACHINE\\System", [("\\", registry_key)])
        )
        collector_object = mounted_devices.MountedDevicesCollector()

        mounted_devices_list = list(collector_object.Collect(registry))

        self.assertEqual(len(mounted_devices_list), 1)
        self.assertEqual(mounted_devices_list[0].identifier, "name")
        return mounted_devices_list[0]

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        collector_object = mounted_devices.MountedDevicesCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 1)

        mounted_device = test_results[0]
        self.assertIsNotNone(mounted_device)
        self.assertEqual(mounted_device.identifier, "\\DosDevices\\C:")
        self.assertEqual(mounted_device.disk_identity, 0x12345678)
        self.assertEqual(mounted_device.partition_offset, 0x1000)

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        collector_object = mounted_devices.MountedDevicesCollector()

        test_results = list(collector_object.Collect(registry))
        self.assertEqual(len(test_results), 0)

    def testCollectPartitionTypes(self):
        """Tests the Collect function with the different kinds of values."""
        mounted_device = self._CollectValue(
            b"\x78\x56\x34\x12\x00\x00\x10\x00\x00\x00\x00\x00"
        )
        self.assertEqual(mounted_device.disk_identity, 0x12345678)
        self.assertEqual(mounted_device.partition_offset, 0x100000)
        self.assertIsNone(mounted_device.device)

        partition_identifier = uuid.UUID("00112233-4455-6677-8899-aabbccddeeff")
        mounted_device = self._CollectValue(b"DMIO:ID:" + partition_identifier.bytes_le)
        self.assertEqual(mounted_device.partition_identifier, partition_identifier)
        self.assertIsNone(mounted_device.disk_identity)

        mounted_device = self._CollectValue("\\??\\Device".encode("utf-16-le"))
        self.assertEqual(mounted_device.device, "\\??\\Device")

    def testParseMountedDevicesValueWithInvalidData(self):
        """Tests the _ParseMountedDevicesValue function with invalid data."""
        # pylint: disable=protected-access
        with self.assertRaisesRegex(errors.ParseError, "GPT partition"):
            self._CollectValue(b"BOGUS:::" + bytes(16))

        collector_object = mounted_devices.MountedDevicesCollector()
        collector_object._data_type_maps["mounted_devices_mbr_partition"] = (
            shared_test_lib.ErrorDataTypeMap()
        )
        registry_value = shared_test_lib.CreateBinaryValue("name", bytes(12))

        with self.assertRaisesRegex(errors.ParseError, "MBR partition"):
            collector_object._ParseMountedDevicesValue(registry_value)


if __name__ == "__main__":
    unittest.main()
