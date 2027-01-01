#!/usr/bin/env python3
"""Tests for the script to extract Most Recently Used (MRU) information."""

import contextlib
import io
import unittest
import uuid

from dfvfs.lib import errors as dfvfs_errors

import pyfwps
import pyfwsi

from winregrc.scripts import mru

from tests import test_lib

_GUID = uuid.UUID("ed834ed6-4b5a-4bfe-8f11-a626dcb6a921")

# FAT date and time of 2024-01-01 09:17:02.
_FAT_DATE_TIME = (0x5821).to_bytes(2, "little") + (0x4A21).to_bytes(2, "little")


def _Integer(value, size):
    """Formats a little-endian integer.

    Args:
      value (int): value.
      size (int): size in bytes.

    Returns:
      bytes: integer data.
    """
    return value.to_bytes(size, "little")


def _ShellItem(class_type, data):
    """Creates shell item data.

    Args:
      class_type (int): class type.
      data (bytes): data that follows the class type.

    Returns:
      bytes: shell item data.
    """
    return b"".join([_Integer(len(data) + 3, 2), bytes([class_type]), data])


def _FileEntryShellItem(version=None, file_reference=0, localized_name=None):
    """Creates file entry shell item data.

    Args:
      version (Optional[int]): version of the file entry extension block (0xbeef0004),
          where None represents no extension block.
      file_reference (Optional[int]): file reference, stored as of version 7.
      localized_name (Optional[str]): localized name.

    Returns:
      bytes: shell item data.
    """
    data = b"".join(
        [
            b"\x00",
            _Integer(1234, 4),
            _FAT_DATE_TIME,
            _Integer(0x20, 2),
            b"file.txt\x00\x00",
        ]
    )
    if version is None:
        return _ShellItem(0x32, data)

    block = b"".join(
        [
            _Integer(version, 2),
            _Integer(0xBEEF0004, 4),
            _FAT_DATE_TIME,
            _FAT_DATE_TIME,
            _Integer(0x2A, 2),
        ]
    )
    if version >= 7:
        block += b"".join([bytes(2), _Integer(file_reference, 8), bytes(8)])

    long_name = "Long name\x00".encode("utf-16-le")
    localized = b""
    if localized_name:
        localized = f"{localized_name:s}\x00".encode("utf-16-le")

    trailing_size = (4 if version >= 9 else 0) + (4 if version >= 8 else 0)
    long_name_offset = 2 + len(block) + 2 + trailing_size

    long_string_size = 0
    if localized:
        long_string_size = long_name_offset + len(long_name)

    block += b"".join(
        [
            _Integer(long_string_size, 2),
            bytes(trailing_size),
            long_name,
            localized,
            # Offset of the first extension block relative to the shell item.
            _Integer(len(data) + 3, 2),
        ]
    )
    return _ShellItem(0x32, b"".join([data, _Integer(len(block) + 2, 2), block]))


def _CompressedFolderShellItem(name):
    """Creates compressed folder shell item data.

    Args:
      name (str): name.

    Returns:
      bytes: shell item data.
    """
    data = bytearray(0x5C + (len(name) * 2) + 4)
    data[0:2] = _Integer(len(data), 2)
    data[2] = 0x52
    data[0x24:0x4C] = "06/15/2020  12:00:00".encode("utf-16-le")
    data[0x54:0x58] = _Integer(len(name), 4)
    data[0x5C : 0x5C + (len(name) * 2)] = name.encode("utf-16-le")
    return bytes(data)


def _PropertyStore(values, format_class="b725f130-47ef-101a-a5f1-02608c9eebac"):
    """Creates serialized property store data.

    Args:
      values (list[tuple[int, int, bytes]]): property identifier, value type and
          value data per property.
      format_class (Optional[str]): format class identifier.

    Returns:
      bytes: property store data.
    """
    records = []
    for identifier, value_type, value_data in values:
        record = b"".join(
            [
                _Integer(identifier, 4),
                b"\x00",
                _Integer(value_type, 2),
                bytes(2),
                value_data,
            ]
        )
        records.append(_Integer(len(record) + 4, 4) + record)

    storage = b"".join([b"1SPS", uuid.UUID(format_class).bytes_le, *records, bytes(4)])
    return b"".join([_Integer(len(storage) + 4, 4), storage, bytes(4)])


def _NamedPropertyStore(name, value_type, value_data):
    """Creates serialized property store data with a named property.

    Args:
      name (str): name of the property.
      value_type (int): value type.
      value_data (bytes): value data.

    Returns:
      bytes: property store data.
    """
    name_data = f"{name:s}\x00".encode("utf-16-le")
    record = b"".join(
        [
            _Integer(len(name_data), 4),
            b"\x00",
            name_data,
            _Integer(value_type, 2),
            bytes(2),
            value_data,
        ]
    )
    storage = b"".join(
        [
            b"1SPS",
            uuid.UUID("d5cdd505-2e9c-101b-9397-08002b2cf9ae").bytes_le,
            _Integer(len(record) + 4, 4),
            record,
            bytes(4),
        ]
    )
    return b"".join([_Integer(len(storage) + 4, 4), storage, bytes(4)])


def _UsersPropertyViewShellItem(store_data):
    """Creates users property view shell item data.

    Args:
      store_data (bytes): property store data.

    Returns:
      bytes: shell item data.
    """
    return _ShellItem(
        0x00,
        b"".join(
            [
                b"\x00",
                _Integer(len(store_data) + 30, 2),
                _Integer(0x23FEBBEE, 4),
                _Integer(len(store_data), 2),
                _Integer(16, 2),
                _GUID.bytes_le,
                store_data,
                bytes(2),
            ]
        ),
    )


def _GetLines(output):
    """Retrieves the output lines with the alignment removed.

    Args:
      output (str): output.

    Returns:
      list[str]: non-empty lines, where the description and value are separated
          by a single colon.
    """
    lines = []
    for line in output.splitlines():
        description, separator, value = line.strip().partition(": ")
        if separator:
            line = f"{description.rstrip():s}: {value:s}"
        if line.strip():
            lines.append(line.strip())

    return lines


class StdoutWriterTest(test_lib.BaseTestCase):
    """Tests for the stdout output writer."""

    # pylint: disable=protected-access

    def _CaptureOutput(self, function, argument):
        """Captures the output of a function.

        Args:
          function (function): function.
          argument (object): argument of the function.

        Returns:
          list[str]: output lines.
        """
        with contextlib.redirect_stdout(io.StringIO()) as output:
            function(argument)

        return _GetLines(output.getvalue())

    def _WriteShellItem(self, data):
        """Writes a shell item.

        Args:
          data (bytes): shell item data.

        Returns:
          list[str]: output lines.
        """
        fwsi_item = pyfwsi.item()
        fwsi_item.copy_from_byte_stream(data)

        lines = self._CaptureOutput(mru.StdoutWriter().WriteShellItem, fwsi_item)
        self.assertEqual(lines[0], "Shell item:")
        return lines[1:]

    def _WriteFileEntryShellItem(self, **kwargs):
        """Writes a file entry shell item.

        Args:
          kwargs (dict[str, object]): arguments of _FileEntryShellItem.

        Returns:
          list[str]: output lines without the file attribute flags.
        """
        lines = self._WriteShellItem(_FileEntryShellItem(**kwargs))

        # Only the digits of the flags are checked and not the format of the prefix.
        flags_line = lines.pop(3)
        self.assertRegex(flags_line, "^File attribute flags: 0x[0-9]*00000020$")
        return lines

    def _CreatePropertyStore(self, data):
        """Creates a property store.

        Args:
          data (bytes): property store data.

        Returns:
          pyfwps.store: property store.
        """
        fwps_store = pyfwps.store()
        fwps_store.copy_from_byte_stream(data)
        return fwps_store

    def testWritePropertyStore(self):
        """Tests the _WritePropertyStore function."""
        string_data = _Integer(4, 4) + "abc\x00".encode("utf-16-le")
        values = [
            (1, 0x0001, b""),
            (2, 0x0003, _Integer(3, 4)),
            (3, 0x0013, _Integer(19, 4)),
            (4, 0x0014, _Integer(20, 8)),
            (5, 0x0015, _Integer(21, 8)),
            (6, 0x001F, string_data),
            (8, 0x000B, b"\xff\xff\x00\x00"),
            (9, 0x0040, _Integer(116444736000000000, 8)),
            (10, 0x0042, string_data + bytes(4)),
            (11, 0x0048, _GUID.bytes_le),
            (12, 0x101F, _Integer(0, 4)),
        ]
        fwps_store = self._CreatePropertyStore(_PropertyStore(values))

        lines = self._CaptureOutput(mru.StdoutWriter()._WritePropertyStore, fwps_store)

        property_set = "{b725f130-47ef-101a-a5f1-02608c9eebac}"
        self.assertEqual(
            lines[0],
            f"Property: {property_set:s}/1 (Unknown)",
        )
        # The property with a known name.
        self.assertIn(f"Property: {property_set:s}/10 (PKEY_DisplayName)", lines)
        self.assertEqual(
            lines[1::2],
            [
                "Value (0x0001): <VT_NULL>",
                "Value (0x0003): 3",
                "Value (0x0013): 19",
                "Value (0x0014): 20",
                "Value (0x0015): 21",
                "Value (0x001f): abc",
                "Value (0x000b): True",
                "Value (0x0040): 1970-01-01 00:00:00.0000000 UTC",
                "Value (0x0042): <VT_STREAM>",
                f"Value (0x0048): {_GUID!s}",
                "Value (0x101f): <VT_VECTOR>",
            ],
        )

    def testWritePropertyStoreWithNamedProperty(self):
        """Tests the _WritePropertyStore function with a named property."""
        fwps_store = self._CreatePropertyStore(
            _NamedPropertyStore("Name", 0x0003, _Integer(5, 4))
        )

        lines = self._CaptureOutput(mru.StdoutWriter()._WritePropertyStore, fwps_store)
        self.assertEqual(
            lines,
            [
                "Property: {d5cdd505-2e9c-101b-9397-08002b2cf9ae}/Name (Unknown)",
                "Value (0x0003): 5",
            ],
        )

    def testWritePropertyStoreWithUnsupportedValueType(self):
        """Tests the _WritePropertyStore function with an unsupported value type."""
        fwps_store = self._CreatePropertyStore(
            _PropertyStore([(2, 0x0002, _Integer(1, 4))])
        )

        with self.assertRaisesRegex(RuntimeError, "Unsupported value type: 0x0002"):
            mru.StdoutWriter()._WritePropertyStore(fwps_store)

    def testWriteShellItem(self):
        """Tests the WriteShellItem function."""
        lines = self._WriteShellItem(_ShellItem(0x1F, b"\x50" + _GUID.bytes_le))
        self.assertEqual(
            lines,
            [
                "Item type: Root Folder",
                f"Root shell folder identifier: {_GUID!s}",
            ],
        )

        lines = self._WriteShellItem(_ShellItem(0x2F, b"C:\\\x00" + bytes(18)))
        self.assertEqual(lines, ["Item type: Volume", "Volume name: C:\\"])

        lines = self._WriteShellItem(_ShellItem(0x2E, b"\x80" + _GUID.bytes_le))
        self.assertEqual(lines, ["Item type: Volume", f"Volume identifier: {_GUID!s}"])

        lines = self._WriteShellItem(
            _ShellItem(0x2F, b"C:\\\x00" + bytes(18) + _GUID.bytes_le)
        )
        self.assertEqual(
            lines,
            [
                "Item type: Volume",
                "Volume name: C:\\",
                f"Volume shell folder identifier: {_GUID!s}",
            ],
        )

        lines = self._WriteShellItem(_CompressedFolderShellItem("folder"))
        self.assertEqual(lines, ["Item type: Compressed Folder", "Name: folder"])

        lines = self._WriteShellItem(
            _ShellItem(0x01, b"\x00" + _Integer(0x39DE2184, 4) + _Integer(5, 4))
        )
        self.assertEqual(
            lines,
            [
                "Item type: Control Panel Category",
                "Control panel category identifier: 5",
            ],
        )

        lines = self._WriteShellItem(
            _ShellItem(0x71, b"\x80" + bytes(10) + _GUID.bytes_le)
        )
        self.assertEqual(
            lines,
            [
                "Item type: Control Panel Item",
                f"Control panel item identifier: {_GUID!s}",
            ],
        )

        lines = self._WriteShellItem(_ShellItem(0x99, bytes(20)))
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], "^Item type: Unknown \\(0x[0-9a-f]{2}\\)$")

    def testWriteShellItemWithNetworkLocation(self):
        """Tests the WriteShellItem function with a network location."""
        lines = self._WriteShellItem(
            _ShellItem(0x41, b"\x00\xc0\\\\server\x00Description\x00Comments\x00")
        )
        self.assertEqual(
            lines,
            [
                "Item type: Network Location",
                "Network location: \\\\server",
                "Description: Description",
                "Comments: Comments",
            ],
        )

        lines = self._WriteShellItem(_ShellItem(0x41, b"\x00\x00\\\\server\x00"))
        self.assertEqual(
            lines, ["Item type: Network Location", "Network location: \\\\server"]
        )

    def testWriteShellItemWithDelegateFolder(self):
        """Tests the WriteShellItem function with a delegate folder."""
        file_entry_data = _FileEntryShellItem()[3:]
        data = _ShellItem(
            0x74,
            b"".join(
                [
                    b"\x00",
                    _Integer(len(file_entry_data) + 5, 2),
                    b"CFSF",
                    _Integer(len(file_entry_data) + 2, 2),
                    b"\x31",
                    file_entry_data,
                    uuid.UUID("5e591a74-df96-48d3-8d67-1733bcee28ba").bytes_le,
                    _GUID.bytes_le,
                ]
            ),
        )

        lines = self._WriteShellItem(data)
        self.assertIn(f"Delegate folder: {_GUID!s}", lines)

    def testWriteShellItemWithFileEntry(self):
        """Tests the WriteShellItem function with a file entry."""
        file_entry_lines = [
            "Item type: File Entry",
            "File size: 1234",
            "Modification time: 2024-01-01 09:17:02",
            "Name: file.txt",
        ]

        lines = self._WriteFileEntryShellItem()
        self.assertEqual(lines, file_entry_lines)

        extension_lines = [
            *file_entry_lines,
            "Number of extension blocks: 1",
            "Extension block: 1",
            "Signature: 0xbeef0004",
            "Creation time: 2024-01-01 09:17:02",
            "Access time: 2024-01-01 09:17:02",
            "Long name: Long name",
        ]

        # A NTFS file reference consists of a MFT entry and sequence number.
        lines = self._WriteFileEntryShellItem(version=9, file_reference=(3 << 48) | 5)
        self.assertEqual(lines, [*extension_lines, "File reference: 5-3"])

        lines = self._WriteFileEntryShellItem(
            version=7, file_reference=0x1234, localized_name="Local"
        )
        self.assertEqual(
            lines,
            [*extension_lines, "Localized name: Local", "File reference: 0x1234"],
        )

        lines = self._WriteFileEntryShellItem(version=3)
        self.assertEqual(lines, extension_lines)

    def testWriteShellItemWithUsersPropertyView(self):
        """Tests the WriteShellItem function with an users property view."""
        property_store = _PropertyStore([(2, 0x0003, _Integer(7, 4))])
        lines = self._WriteShellItem(_UsersPropertyViewShellItem(property_store))
        self.assertEqual(
            lines,
            [
                "Item type: Users Property View",
                "Property: {b725f130-47ef-101a-a5f1-02608c9eebac}/2 "
                "(PKEY_ItemFolderNameDisplay)",
                "Value (0x0003): 7",
            ],
        )

        lines = self._WriteShellItem(_UsersPropertyViewShellItem(b""))
        self.assertEqual(lines, ["Item type: Users Property View"])

    def testWriteShellItemList(self):
        """Tests the WriteShellItemList function."""
        fwsi_item_list = pyfwsi.item_list()
        fwsi_item_list.copy_from_byte_stream(
            b"".join(
                [
                    _ShellItem(0x1F, b"\x50" + _GUID.bytes_le),
                    _ShellItem(0x2F, b"C:\\\x00" + bytes(18)),
                    bytes(2),
                ]
            )
        )

        lines = self._CaptureOutput(
            mru.StdoutWriter().WriteShellItemList, fwsi_item_list
        )
        self.assertEqual(
            lines,
            [
                "Shell item list:",
                "Number of items: 2",
                "Shell item: 1",
                "Item type: Root Folder",
                f"Root shell folder identifier: {_GUID!s}",
                "Shell item: 2",
                "Item type: Volume",
                "Volume name: C:\\",
            ],
        )


class MostRecentlyUsedScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Most Recently Used (MRU) information."""

    def _CreateRegistry(self, keys):
        """Creates a Windows Registry with MRU keys.

        Args:
          keys (list[tuple[str, dfwinreg.FakeWinRegistryKey]]): parent key path
              and key.

        Returns:
          dfwinreg.WinRegistry: Windows Registry.
        """
        return test_lib.CreateRegistry(("HKEY_CURRENT_USER", keys))

    def _CreateMRUKey(self, name, value_data):
        """Creates a Windows Registry key with a MRUList value.

        Args:
          name (str): name of the key.
          value_data (bytes): data of the MRU entry.

        Returns:
          dfwinreg.FakeWinRegistryKey: Windows Registry key.
        """
        return test_lib.CreateRegistryKey(
            name,
            values=[
                test_lib.CreateBinaryValue("MRUList", "a".encode("utf-16-le")),
                test_lib.CreateBinaryValue("a", value_data),
            ],
        )

    def testMain(self):
        """Tests the Main function."""
        explorer_key_path = "\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer"
        shell_item = _ShellItem(0x2F, b"C:\\\x00" + bytes(18))
        registry = self._CreateRegistry(
            [
                (
                    explorer_key_path,
                    self._CreateMRUKey("RunMRU", "command\x00".encode("utf-16-le")),
                ),
                (
                    "\\Software\\Microsoft\\Windows\\Shell",
                    self._CreateMRUKey("BagMRU", shell_item),
                ),
                (
                    explorer_key_path,
                    self._CreateMRUKey("StreamMRU", shell_item + bytes(2)),
                ),
            ]
        )

        output = self._RunWithRegistry(mru, registry)

        lines = _GetLines(output)
        self.assertEqual(
            [line for line in lines if line.startswith("Value name: ")],
            ["Value name: a"] * 3,
        )
        self.assertIn("String: command", lines)
        self.assertIn("Shell item:", lines)
        self.assertIn("Shell item list:", lines)
        self.assertEqual(lines.count("Volume name: C:\\"), 2)

    def testMainWithoutResults(self):
        """Tests the Main function without MRU keys or entries."""
        output = self._RunWithRegistry(mru, test_lib.CreateRegistry())
        self.assertEqual(output, "No Most Recently Used keys found.\n")

        registry = self._CreateRegistry(
            [
                (
                    "\\Software",
                    test_lib.CreateRegistryKey(
                        "Empty",
                        values=[test_lib.CreateBinaryValue("MRUList", b"\x00\x00")],
                    ),
                )
            ]
        )
        output = self._RunWithRegistry(mru, registry)
        self.assertEqual(output, "No Most Recently Used entries found.\n")

    def testMainWithUsername(self):
        """Tests the Main function with a username."""
        scanner = test_lib.TestVolumeScanner(registry=test_lib.CreateRegistry())

        exit_code, _ = test_lib.RunScript(
            mru, ["--username", "user", "source"], scanner=scanner
        )
        self.assertEqual(exit_code, 0)
        self.assertEqual(scanner.options[0].username, "user")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(mru)

        for exception, expected_output in (
            (dfvfs_errors.ScannerError("bad source"), "[ERROR] bad source\n\n"),
            (KeyboardInterrupt(), "Aborted by user.\n\n"),
        ):
            scanner = test_lib.TestVolumeScanner(result=exception)
            exit_code, output = test_lib.RunScript(mru, ["source"], scanner=scanner)
            self.assertEqual(exit_code, 1)
            self.assertEqual(output, expected_output)


if __name__ == "__main__":
    unittest.main()
