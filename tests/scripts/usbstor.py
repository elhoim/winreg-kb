#!/usr/bin/env python3
"""Tests for the script to extract USB storage devices."""

import contextlib
import io
import unittest

from dfdatetime import filetime as dfdatetime_filetime

from winregrc import usbstor as usbstor_collector
from winregrc.scripts import usbstor

from tests import test_lib


class StdoutWriterTest(test_lib.BaseTestCase):
    """Tests for the stdout output writer."""

    def _CreateProperty(self, property_set, identifier, value_type, value):
        """Creates an USB storage device property.

        Args:
          property_set (str): identifier of the property set.
          identifier (str): identifier of the property.
          value_type (int): property value type.
          value (object): property value.

        Returns:
          USBStorageDeviceProperty: property.
        """
        storage_device_property = usbstor_collector.USBStorageDeviceProperty(
            property_set, identifier
        )
        storage_device_property.value_type = value_type
        storage_device_property.value = value
        return storage_device_property

    def _WriteUserProfile(self, storage_device):
        """Writes an USB storage device.

        Args:
          storage_device (USBStorageDevice): USB storage device.

        Returns:
          str: output.
        """
        output_writer = usbstor.StdoutWriter()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            output_writer.WriteUserProfile(storage_device)

        return output.getvalue()

    def testWriteUserProfile(self):
        """Tests the WriteUserProfile function."""
        storage_device = usbstor_collector.USBStorageDevice()
        storage_device.key_path = "key"
        storage_device.device_type = "Disk"
        storage_device.display_name = "Display"
        storage_device.product = "Prod"
        storage_device.revision = "Rev"
        storage_device.vendor = "Ven"
        storage_device.properties = [
            self._CreateProperty(
                "{83da6326-97a6-4088-9453-a1923f573b29}",
                "00000064",
                0x10,
                dfdatetime_filetime.Filetime(timestamp=116444736000000000),
            ),
            self._CreateProperty("{set}", "00000002", 0x07, 10),
            self._CreateProperty("{set}", "00000003", 0x12, "text"),
        ]

        output = self._WriteUserProfile(storage_device)

        self.assertEqual(
            output,
            "Key path\t: key\n"
            "Device type\t: Disk\n"
            "Display name\t: Display\n"
            "Product\t\t: Prod\n"
            "Revision\t: Rev\n"
            "Vendor\t\t: Ven\n"
            "Properties:\n"
            "\t{83da6326-97a6-4088-9453-a1923f573b29} 00000064 "
            "(System.Devices.InstallDate) (0x00000010): "
            "1970-01-01T00:00:00.0000000+00:00\n"
            "\t{set} 00000002 (0x00000007): 0x0000000a\n"
            "\t{set} 00000003 (0x00000012): text\n"
            "\n",
        )

        storage_device.revision = None
        storage_device.vendor = None
        storage_device.properties = []

        output = self._WriteUserProfile(storage_device)

        self.assertEqual(
            output,
            "Key path\t: key\n"
            "Device type\t: Disk\n"
            "Display name\t: Display\n"
            "Product\t\t: Prod\n"
            "\n",
        )


class USBStorageDevicesScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract USB storage devices."""

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateUSBStorageRegistry()

        output = self._RunWithRegistry(usbstor, registry)
        self.assertIn("Device type\t: Disk\n", output)
        self.assertIn("Display name\t: USB Drive\n", output)

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(usbstor, test_lib.CreateRegistry())
        self.assertEqual(output, "No USB storage devices found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(usbstor)


if __name__ == "__main__":
    unittest.main()
