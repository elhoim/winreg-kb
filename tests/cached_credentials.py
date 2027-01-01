#!/usr/bin/env python3
"""Tests for the domain cached credentials collector."""

import contextlib
import io
import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from winregrc import cached_credentials
from winregrc import hexdump
from winregrc import output_writers

from tests import test_lib


class TestOutputWriter(output_writers.StdoutOutputWriter):
    """Output writer for testing.

    Attributes:
      cached_entries (list[AppCompatCacheCachedEntry]): Application Compatibility
          Cache cached entries.
    """

    def __init__(self):
        """Initializes an output writer object."""
        super().__init__()
        self.cached_entries = []

    def WriteCachedEntry(self, cached_entry):
        """Writes the Application Compatibility Cache cached entry to stdout.

        Args:
          cached_entry (AppCompatCacheCachedEntry): Application Compatibility
              Cache cached entry.
        """
        self.cached_entries.append(cached_entry)


class TestCollectorWithKeys(cached_credentials.CachedCredentialsKeyCollector):
    """Collector with predefined keys."""

    def __init__(self, boot_key, lsa_key, nl_key):
        """Initializes a collector.

        Args:
          boot_key (bytes): boot key or None if not available.
          lsa_key (bytes): LSA key or None if not available.
          nl_key (bytes): NL key or None if not available.
        """
        super().__init__()
        self._boot_key = boot_key
        self._lsa_key = lsa_key
        self._nl_key = nl_key

    def _GetBootKey(self, registry):
        """Retrieves the boot key.

        Args:
          registry (dfwinreg.WinRegistry): Windows Registry.

        Returns:
          bytes: boot key or None if not available.
        """
        return self._boot_key

    def _GetLSAKey(self, registry, boot_key):
        """Retrieves the LSA key.

        Args:
          registry (dfwinreg.WinRegistry): Windows Registry.
          boot_key (bytes): boot key.

        Returns:
          bytes: LSA key or None if not available.
        """
        return self._lsa_key

    def _GetNLKey(self, registry, lsa_key):
        """Retrieves the NL key.

        Args:
          registry (dfwinreg.WinRegistry): Windows Registry.
          lsa_key (bytes): LSA key.

        Returns:
          bytes: NL key or None if not available.
        """
        return self._nl_key


class TestKeyRecorder(cached_credentials.CachedCredentialsKeyCollector):
    """Collector that records the LSA key parts used as decryption key.

    Attributes:
      key_parts (list[bytes]): LSA key parts.
    """

    def __init__(self):
        """Initializes a collector."""
        super().__init__()
        self.key_parts = []

    def _UnpackLSAKey(self, lsa_key):
        """Records 7 bytes of the LSA key.

        Args:
          lsa_key (bytes): LSA key.

        Returns:
          bytes: Triple DES decryption key.
        """
        self.key_parts.append(lsa_key)
        return super()._UnpackLSAKey(lsa_key)


class CachedCredentialsKeyCollectorTest(test_lib.BaseTestCase):
    """Tests for the Application Compatibility Cache collector."""

    # pylint: disable=protected-access

    _NL_KEY_MATERIAL_DATA = bytes(
        bytearray(
            [
                0x48,
                0x00,
                0x00,
                0x00,
                0x48,
                0x00,
                0x00,
                0x20,
                0x9C,
                0xC3,
                0x0C,
                0x00,
                0xC2,
                0x0D,
                0x08,
                0x10,
                0x9A,
                0x04,
                0x04,
                0xBF,
                0x14,
                0x8B,
                0xC7,
                0xD0,
                0x0B,
                0xE2,
                0x9C,
                0x40,
                0x52,
                0xA7,
                0x8E,
                0xAA,
                0x01,
                0x49,
                0x25,
                0x70,
                0x71,
                0xDC,
                0xA0,
                0x69,
                0x8E,
                0x6C,
                0x03,
                0x1C,
                0xB7,
                0xDB,
                0x19,
                0x5C,
                0x8F,
                0xF4,
                0x11,
                0xD1,
                0x8D,
                0x73,
                0x07,
                0xB0,
                0x6F,
                0x1A,
                0xDB,
                0x0B,
                0xEE,
                0xCB,
                0x69,
                0x7F,
                0x73,
                0x50,
                0x24,
                0x82,
                0xF8,
                0xE1,
                0xA6,
                0x27,
                0x97,
                0xA9,
                0xCC,
                0x04,
                0x8E,
                0xE4,
                0xCA,
                0xBB,
                0x33,
                0x68,
                0x00,
                0x7C,
            ]
        )
    )

    _POLICY_ENCRYPTION_DATA = bytes(
        bytearray(
            [
                0x01,
                0x00,
                0x00,
                0x00,
                0x01,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0x00,
                0xFD,
                0xD4,
                0x3F,
                0xB3,
                0xEE,
                0x4F,
                0xCD,
                0x45,
                0x2D,
                0x02,
                0xE8,
                0x1E,
                0xF2,
                0xAC,
                0xBD,
                0x4F,
                0xFC,
                0x15,
                0x12,
                0x09,
                0x0A,
                0xB5,
                0x48,
                0x17,
                0x33,
                0x8F,
                0x42,
                0x79,
                0x8B,
                0x89,
                0x11,
                0xD8,
                0xEC,
                0x6E,
                0x1C,
                0xEC,
                0x38,
                0x5F,
                0x27,
                0xDF,
                0x72,
                0xCA,
                0x57,
                0x96,
                0x8D,
                0x16,
                0xD9,
                0x37,
                0xC4,
                0x14,
                0x64,
                0xD1,
                0xA8,
                0x47,
                0x7A,
                0xD4,
                0x4B,
                0xA3,
                0x62,
                0xD8,
                0xE7,
                0x2B,
                0xEF,
                0x76,
            ]
        )
    )

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        registry = dfwinreg_registry.WinRegistry()

        key_path_prefix = "HKEY_LOCAL_MACHINE\\Security"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("Cache")
        registry_file.AddKeyByPath("\\", registry_key)

        registry_key = dfwinreg_fake.FakeWinRegistryKey("PolSecretEncryptionKey")
        registry_file.AddKeyByPath("\\Policy", registry_key)

        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "",
            data=self._POLICY_ENCRYPTION_DATA,
            data_type=dfwinreg_definitions.REG_BINARY,
        )
        registry_key.AddValue(registry_value)

        registry_key = dfwinreg_fake.FakeWinRegistryKey("CurrVal")
        registry_file.AddKeyByPath("\\Policy\\Secrets\\NL$KM", registry_key)

        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "",
            data=self._NL_KEY_MATERIAL_DATA,
            data_type=dfwinreg_definitions.REG_BINARY,
        )
        registry_key.AddValue(registry_value)

        registry_file.Open(None)
        registry.MapFile(key_path_prefix, registry_file)

        key_path_prefix = "HKEY_LOCAL_MACHINE\\System"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("Data", class_name="902a3f2c")
        registry_file.AddKeyByPath("\\CurrentControlSet\\Control\\Lsa", registry_key)

        registry_key = dfwinreg_fake.FakeWinRegistryKey("GBG", class_name="c0d054a4")
        registry_file.AddKeyByPath("\\CurrentControlSet\\Control\\Lsa", registry_key)

        registry_key = dfwinreg_fake.FakeWinRegistryKey("JD", class_name="1ae33251")
        registry_file.AddKeyByPath("\\CurrentControlSet\\Control\\Lsa", registry_key)

        registry_key = dfwinreg_fake.FakeWinRegistryKey("Skew1", class_name="be6a589c")
        registry_file.AddKeyByPath("\\CurrentControlSet\\Control\\Lsa", registry_key)

        registry_file.Open(None)
        registry.MapFile(key_path_prefix, registry_file)

        return registry

    def testGetBootKey(self):
        """Tests the _GetBootKey function."""
        registry = self._CreateTestRegistry()

        collector_object = cached_credentials.CachedCredentialsKeyCollector()

        boot_key = collector_object._GetBootKey(registry)
        self.assertEqual(boot_key, b"\xc0j\xbe2\xa4\xd0*Q\x1aX\xe3\x90?T,\x9c")

    def testGetLSAKey(self):
        """Tests the _GetLSAKey function."""
        registry = self._CreateTestRegistry()

        collector_object = cached_credentials.CachedCredentialsKeyCollector()

        lsa_key = collector_object._GetLSAKey(
            registry, b"\xc0j\xbe2\xa4\xd0*Q\x1aX\xe3\x90?T,\x9c"
        )
        self.assertEqual(lsa_key, b"\x01\xd6]\xf4C\xaa\n\x86\xd9B\xd1\x174\xcef|")

    def testGetNLKey(self):
        """Tests the _GetNLKey function."""
        registry = self._CreateTestRegistry()

        collector_object = cached_credentials.CachedCredentialsKeyCollector()

        expected_nl_key = (
            b"\t\xfeDH\x1b5s\xb7;\x1d\xfc\xf7H\x9f\xc9`;`}\xcfb5P\xfd\xb5\xd8\x8f!u"
            b"\xec\x01\xe9\x85%\x96lhR\xc90\xfb\x1d\xb6\x9d\xcd\x8c\x14\x90\x91\xde"
            b"\xf1\xdd]\xd7d*\xce@\x97Z\xf1Yq "
        )

        nl_key = collector_object._GetNLKey(
            registry, b"\x01\xd6]\xf4C\xaa\n\x86\xd9B\xd1\x174\xcef|"
        )
        self.assertEqual(nl_key, expected_nl_key)

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        test_output_writer = TestOutputWriter()
        collector_object = cached_credentials.CachedCredentialsKeyCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertTrue(result)

        test_output_writer.Close()

        # TODO:
        # self.assertEqual(len(collector_object.cached_entries), 1)

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        test_output_writer = TestOutputWriter()
        collector_object = cached_credentials.CachedCredentialsKeyCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertFalse(result)

        test_output_writer.Close()

        # TODO:
        # self.assertEqual(len(collector_object.cached_entries), 0)

    def testGetBootKeyWithMissingData(self):
        """Tests the _GetBootKey function with missing keys or class names."""
        registries = [
            test_lib.CreateSystemKeyRegistry(test_lib.CreateRegistryKey("Lsa")),
            test_lib.CreateSystemKeyRegistry(
                test_lib.CreateLSAKey(
                    class_names=(None, "04050607", "08090a0b", "0c0d0e0f")
                )
            ),
            test_lib.CreateRegistry(),
            test_lib.ErrorRegistry(),
        ]
        collector_object = cached_credentials.CachedCredentialsKeyCollector()

        for registry in registries:
            self.assertIsNone(collector_object._GetBootKey(registry))

    def testGetLSAKeyAndNLKeyWithMissingData(self):
        """Tests the _GetLSAKey and _GetNLKey functions with missing data."""
        registries = [
            test_lib.CreateRegistry(),
            test_lib.CreateRegistry(
                (
                    "HKEY_LOCAL_MACHINE\\Security",
                    [
                        (
                            "\\Policy",
                            test_lib.CreateRegistryKey("PolSecretEncryptionKey"),
                        ),
                        (
                            "\\Policy\\Secrets\\NL$KM",
                            test_lib.CreateRegistryKey("CurrVal"),
                        ),
                    ],
                )
            ),
        ]
        collector_object = cached_credentials.CachedCredentialsKeyCollector()

        for registry in registries:
            self.assertIsNone(collector_object._GetLSAKey(registry, bytes(16)))
            self.assertIsNone(collector_object._GetNLKey(registry, bytes(16)))

    def testGetNLKeyKeyParts(self):
        """Tests which parts of the LSA key _GetNLKey uses."""
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Security",
                [
                    (
                        "\\Policy\\Secrets\\NL$KM",
                        test_lib.CreateRegistryKey(
                            "CurrVal",
                            # 12 bytes of header and 4 encrypted blocks.
                            values=[test_lib.CreateBinaryValue("", bytes(44))],
                        ),
                    )
                ],
            )
        )
        lsa_key = bytes(range(16))
        collector_object = TestKeyRecorder()

        with contextlib.redirect_stdout(io.StringIO()):
            collector_object._GetNLKey(registry, lsa_key)

        self.assertEqual(
            collector_object.key_parts,
            [lsa_key[0:7], lsa_key[7:14], lsa_key[2:9], lsa_key[9:16]],
        )

    def testUnpackLSAKey(self):
        """Tests the _UnpackLSAKey function."""
        collector_object = cached_credentials.CachedCredentialsKeyCollector()

        # Every byte of a DES key has odd parity.
        des_key = collector_object._UnpackLSAKey(bytes(7))
        self.assertEqual(des_key, b"\x01" * 8)

        des_key = collector_object._UnpackLSAKey(b"\xff" * 7)
        self.assertEqual(des_key, b"\xfe" * 8)

        des_key = collector_object._UnpackLSAKey(b"\x80" + bytes(5) + b"\x01")
        self.assertEqual(des_key, b"\x80\x01\x01\x01\x01\x01\x01\x02")

    def testCollectWithGeneratedData(self):
        """Tests the Collect function decrypts the cached entries."""
        registry = test_lib.CreateCachedCredentialsRegistry()
        collector_object = cached_credentials.CachedCredentialsKeyCollector()

        with contextlib.redirect_stdout(io.StringIO()) as output:
            result = collector_object.Collect(registry)

        self.assertTrue(result)
        self.assertIn(hexdump.Hexdump(b"cached entry data"), output.getvalue())
        self.assertIn("NL$1\n", output.getvalue())
        self.assertNotIn("NL$Control", output.getvalue())

    def testCollectWithMissingKeys(self):
        """Tests the Collect function with missing keys."""
        registry = test_lib.CreateCachedCredentialsRegistry()

        for keys in ((None, b"k", b"k"), (b"k", None, b"k"), (b"k", b"k", b"")):
            collector_object = TestCollectorWithKeys(*keys)

            with contextlib.redirect_stdout(io.StringIO()) as output:
                result = collector_object.Collect(registry)

            self.assertFalse(result, keys)
            self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
