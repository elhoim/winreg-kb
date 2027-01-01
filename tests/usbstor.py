#!/usr/bin/env python3
"""Tests for the USB storage device collector."""

import unittest

from winregrc import errors
from winregrc import usbstor

from tests import test_lib


class USBStorageDeviceCollectorTest(test_lib.BaseTestCase):
    """Tests for the USB storage device collector."""

    # pylint: disable=protected-access

    def _CollectDevices(self, registry):
        """Collects USB storage devices.

        Args:
          registry (dfwinreg.WinRegistry): Windows Registry.

        Returns:
          list[USBStorageDevice]: USB storage devices.
        """
        collector_object = usbstor.USBStorageDeviceCollector()
        return list(collector_object.Collect(registry))

    def testCollect(self):
        """Tests the Collect function."""
        property_value_keys = [
            test_lib.CreatePropertyValueKey("00000000", 0x07, b"\x05\x00\x00\x00"),
            test_lib.CreatePropertyValueKey(
                "00000001", 0x10, (116444736000000000).to_bytes(8, "little")
            ),
            test_lib.CreatePropertyValueKey(
                "00000002", 0x12, "text\x00".encode("utf-16-le")
            ),
        ]
        registry = test_lib.CreateUSBStorageRegistry(
            property_value_keys=property_value_keys
        )

        devices = self._CollectDevices(registry)

        self.assertEqual(len(devices), 1)
        device = devices[0]
        self.assertEqual(device.device_type, "Disk")
        self.assertEqual(device.vendor, "Ven_Vendor")
        self.assertEqual(device.product, "Prod_Product")
        self.assertEqual(device.revision, "Rev_1.0")
        self.assertEqual(device.display_name, "USB Drive")
        self.assertTrue(device.key_path.endswith("\\SERIAL"))

        self.assertEqual(
            [
                (item.property_set, item.identifier, item.value_type)
                for item in device.properties
            ],
            [
                ("{set}", "00000064", 0x07),
                ("{set}", "00000064", 0x10),
                ("{set}", "00000064", 0x12),
            ],
        )
        self.assertEqual(device.properties[0].value, 5)
        self.assertEqual(
            device.properties[1].value.CopyToDateTimeString(),
            "1970-01-01 00:00:00.0000000",
        )
        self.assertEqual(device.properties[2].value, "text")

    def testCollectWithShortDeviceName(self):
        """Tests the Collect function with a device name without all parts."""
        registry = test_lib.CreateUSBStorageRegistry(device_name="Other")

        devices = self._CollectDevices(registry)

        self.assertEqual(devices[0].device_type, "Other")
        self.assertIsNone(devices[0].vendor)
        self.assertIsNone(devices[0].product)
        self.assertIsNone(devices[0].revision)

    def testCollectWithInvalidProperty(self):
        """Tests the Collect function with invalid property values."""
        for value_type, data, expected_error in (
            (0x03, b"\x00", "Unsupported value type: 0x00000003"),
            (0x07, b"\x00", "Unable to parse value: Data"),
            (0x10, b"", "Unable to parse value: Data"),
        ):
            registry = test_lib.CreateUSBStorageRegistry(
                property_value_keys=[
                    test_lib.CreatePropertyValueKey("00000000", value_type, data)
                ]
            )
            with self.assertRaisesRegex(errors.ParseError, expected_error):
                self._CollectDevices(registry)

        # A property value key without a Type value.
        registry = test_lib.CreateUSBStorageRegistry(
            property_value_keys=[test_lib.CreateRegistryKey("00000000")]
        )
        with self.assertRaisesRegex(errors.ParseError, "Unable to parse value: Type"):
            self._CollectDevices(registry)

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        self.assertEqual(self._CollectDevices(test_lib.CreateRegistry()), [])

    def testGetValueFromKey(self):
        """Tests the _GetStringValueFromKey and _GetValueDataFromKey functions."""
        collector_object = usbstor.USBStorageDeviceCollector()
        registry_key = test_lib.CreateRegistryKey(
            "key", values=[test_lib.CreateIntegerValue("integer", 1)]
        )

        value = collector_object._GetStringValueFromKey(None, "name", "default")
        self.assertEqual(value, "default")

        value = collector_object._GetStringValueFromKey(
            registry_key, "missing", "default"
        )
        self.assertEqual(value, "default")

        value = collector_object._GetStringValueFromKey(
            registry_key, "integer", "default"
        )
        self.assertEqual(value, "default")

        self.assertIsNone(collector_object._GetValueDataFromKey(None, "integer"))
        self.assertIsNone(
            collector_object._GetValueDataFromKey(registry_key, "missing")
        )

    def testParseFiletime(self):
        """Tests the _ParseFiletime function."""
        collector_object = usbstor.USBStorageDeviceCollector()

        date_time = collector_object._ParseFiletime(0)
        self.assertEqual(date_time.string, "Not set")

        date_time = collector_object._ParseFiletime(0x7FFFFFFFFFFFFFFF)
        self.assertEqual(date_time.string, "Never")


if __name__ == "__main__":
    unittest.main()
