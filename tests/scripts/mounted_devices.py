#!/usr/bin/env python3
"""Tests for the script to extract Windows mounted devices."""

import unittest
import uuid

from winregrc import mounted_devices as mounted_devices_collector
from winregrc.scripts import mounted_devices

from tests import test_lib


class StdoutWriterTest(test_lib.BaseTestCase):
    """Tests for the stdout output writer."""

    def _WriteMountedDevice(self, **attributes):
        """Writes a mounted device.

        Args:
          attributes (dict[str, object]): mounted device attributes.

        Returns:
          str: output.
        """
        mounted_device = mounted_devices_collector.MountedDevice("name")
        for name, value in attributes.items():
            setattr(mounted_device, name, value)

        output_writer = test_lib.TestOutputWriter()
        mounted_devices.StdoutWriter.WriteMountedDevice(output_writer, mounted_device)
        return "".join(output_writer.output)

    def testWriteMountedDevice(self):
        """Tests the WriteMountedDevice function."""
        output = self._WriteMountedDevice(
            disk_identity=0x1234, partition_offset=1048576
        )
        self.assertEqual(
            output,
            "Identifier\t\t\t: name\n"
            "MBR disk identity\t\t: 0x00001234\n"
            "MBR partition offset\t\t: 1048576 (0x00100000)\n"
            "\n",
        )

        partition_identifier = uuid.UUID("00112233-4455-6677-8899-aabbccddeeff")
        output = self._WriteMountedDevice(partition_identifier=partition_identifier)
        self.assertEqual(
            output,
            "Identifier\t\t\t: name\n"
            "GPT partition identifier\t: 00112233-4455-6677-8899-aabbccddeeff\n"
            "\n",
        )

        output = self._WriteMountedDevice(device="\\??\\USBSTOR")
        self.assertEqual(
            output, "Identifier\t\t\t: name\nDevice\t\t\t\t: \\??\\USBSTOR\n\n"
        )

        output = self._WriteMountedDevice()
        self.assertEqual(output, "Identifier\t\t\t: name\n\n")


class MountedDevicesScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Windows mounted devices."""

    def testMain(self):
        """Tests the Main function."""
        mounted_devices_key = test_lib.CreateRegistryKey(
            "MountedDevices",
            values=[
                test_lib.CreateBinaryValue(
                    "\\DosDevices\\D:", "\\??\\device".encode("utf-16-le")
                )
            ],
        )
        registry = test_lib.CreateRegistry(
            ("HKEY_LOCAL_MACHINE\\System", [("\\", mounted_devices_key)])
        )

        output = self._RunWithRegistry(mounted_devices, registry)
        self.assertEqual(
            output,
            "Identifier\t\t\t: \\DosDevices\\D:\nDevice\t\t\t\t: \\??\\device\n\n",
        )

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(mounted_devices, test_lib.CreateRegistry())
        self.assertEqual(output, "No Windows mounted devices found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(mounted_devices)


if __name__ == "__main__":
    unittest.main()
