#!/usr/bin/env python3
"""Tests for the Windows Registry key and value filters."""

import unittest

from dfwinreg import fake as dfwinreg_fake

from winregrc import filters

from tests import test_lib as shared_test_lib


class TestRegistryKey:
    """Windows Registry key stub with a path and values.

    Attributes:
      path (str): key path.
    """

    def __init__(self, path, value_names=()):
        """Initializes a Windows Registry key stub.

        Args:
          path (str): key path.
          value_names (Optional[tuple[str]]): names of the values.
        """
        super().__init__()
        self._value_names = value_names
        self.path = path

    def GetValues(self):
        """Retrieves the values.

        Yields:
          dfwinreg.WinRegistryValue: value.
        """
        for name in self._value_names:
            yield dfwinreg_fake.FakeWinRegistryValue(name)


class WindowsRegistryKeyPathFilterTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows Registry key path filter."""

    def testInitialize(self):
        """Tests the initialize function."""
        test_filter = filters.WindowsRegistryKeyPathFilter("test")
        self.assertIsNotNone(test_filter)

    def testKeyPaths(self):
        """Tests the key_paths property."""
        test_filter = filters.WindowsRegistryKeyPathFilter("HKEY_USERS\\Test")
        self.assertEqual(test_filter.key_paths, ["HKEY_USERS\\Test"])

        for key_path, wow64_key_path in (
            (
                "HKEY_LOCAL_MACHINE\\Software\\Test",
                "HKEY_LOCAL_MACHINE\\Software\\Wow6432Node\\Test",
            ),
            (
                "HKEY_CURRENT_USER\\Software\\Classes\\Test",
                "HKEY_CURRENT_USER\\Software\\Classes\\Wow6432Node\\Test",
            ),
        ):
            test_filter = filters.WindowsRegistryKeyPathFilter(key_path)
            self.assertEqual(test_filter.key_paths, [key_path, wow64_key_path])

    def testMatch(self):
        """Tests the Match function."""
        test_filter = filters.WindowsRegistryKeyPathFilter(
            "HKEY_LOCAL_MACHINE\\Software\\Test"
        )
        for key_path, expected_result in (
            ("hkey_local_machine\\software\\test", True),
            ("HKEY_LOCAL_MACHINE\\Software\\Wow6432Node\\Test", True),
            ("HKEY_LOCAL_MACHINE\\Software\\Other", False),
        ):
            result = test_filter.Match(TestRegistryKey(key_path))
            self.assertEqual(result, expected_result, key_path)

    def testMatchWithControlSet(self):
        """Tests the Match function with a current control set key path."""
        test_filter = filters.WindowsRegistryKeyPathFilter(
            "HKEY_LOCAL_MACHINE\\System\\CurrentControlSet\\Services"
        )
        for key_path, expected_result in (
            ("HKEY_LOCAL_MACHINE\\System\\CurrentControlSet\\Services", True),
            ("HKEY_LOCAL_MACHINE\\System\\ControlSet002\\Services", True),
            ("HKEY_LOCAL_MACHINE\\System\\ControlSetXYZ\\Services", False),
            ("HKEY_LOCAL_MACHINE\\System\\ControlSetX01\\Services", False),
            ("HKEY_LOCAL_MACHINE\\System\\Other\\Services", False),
            ("HKEY_LOCAL_MACHINE\\System\\ControlSet001\\Enum", False),
        ):
            result = test_filter.Match(TestRegistryKey(key_path))
            self.assertEqual(result, expected_result, key_path)


class WindowsRegistryKeyPathPrefixFilterTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows Registry key path prefix filter."""

    def testInitialize(self):
        """Tests the initialize function."""
        test_filter = filters.WindowsRegistryKeyPathPrefixFilter("test")
        self.assertIsNotNone(test_filter)

    # TODO: add test for Match.


class WindowsRegistryKeyPathSuffixFilterTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows Registry key path suffix filter."""

    def testInitialize(self):
        """Tests the initialize function."""
        test_filter = filters.WindowsRegistryKeyPathSuffixFilter("test")
        self.assertIsNotNone(test_filter)

    def testMatch(self):
        """Tests the Match function."""
        test_filter = filters.WindowsRegistryKeyPathSuffixFilter("\\Test")

        self.assertTrue(test_filter.Match(TestRegistryKey("HKEY_USERS\\Test")))
        self.assertFalse(test_filter.Match(TestRegistryKey("HKEY_USERS\\Other")))
        self.assertEqual(test_filter.key_paths, [])


class WindowsRegistryKeyWithValuesFilterTest(shared_test_lib.BaseTestCase):
    """Tests for the Windows Registry key with values filter."""

    def testInitialize(self):
        """Tests the initialize function."""
        test_filter = filters.WindowsRegistryKeyWithValuesFilter(["test"])
        self.assertIsNotNone(test_filter)

    def testMatch(self):
        """Tests the Match function."""
        test_filter = filters.WindowsRegistryKeyWithValuesFilter(["a", "b"])

        registry_key = TestRegistryKey("key", value_names=("a", "b", "c"))
        self.assertTrue(test_filter.Match(registry_key))

        registry_key = TestRegistryKey("key", value_names=("a",))
        self.assertFalse(test_filter.Match(registry_key))


if __name__ == "__main__":
    unittest.main()
