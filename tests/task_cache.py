#!/usr/bin/env python3
"""Tests for the Task Cache information collector."""

import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from winregrc import errors
from winregrc import task_cache

from tests import test_lib

_DYNAMIC_INFO_DATA = bytes(
    bytearray(
        [
            0x03,
            0x00,
            0x00,
            0x00,
            0x0C,
            0x1C,
            0x7D,
            0x12,
            0x3F,
            0x04,
            0xCA,
            0x01,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
        ]
    )
)

_DYNAMIC_INFO2_DATA = bytes(
    bytearray(
        [
            0x03,
            0x00,
            0x00,
            0x00,
            0x0C,
            0x1C,
            0x7D,
            0x12,
            0x3F,
            0x04,
            0xCA,
            0x01,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x00,
            0x0C,
            0x1C,
            0x7D,
            0x12,
            0x3F,
            0x04,
            0xCA,
            0x01,
        ]
    )
)


class TaskCacheDataParserTest(test_lib.BaseTestCase):
    """Tests for the Task Cache data parser."""

    def testParseDynamicInfo(self):
        """Tests the ParseDynamicInfo function."""
        data_parser = task_cache.TaskCacheDataParser()

        cached_task = task_cache.CachedTask()
        data_parser.ParseDynamicInfo(_DYNAMIC_INFO_DATA, cached_task)

        # TODO: compare date time value.
        self.assertIsNotNone(cached_task.last_registered_time)
        # TODO: compare date time value.
        self.assertIsNotNone(cached_task.launch_time)

        cached_task = task_cache.CachedTask()
        data_parser.ParseDynamicInfo(_DYNAMIC_INFO2_DATA, cached_task)

        # TODO: compare date time value.
        self.assertIsNotNone(cached_task.last_registered_time)
        # TODO: compare date time value.
        self.assertIsNotNone(cached_task.launch_time)

    def testParseDynamicInfoDebug(self):
        """Tests the ParseDynamicInfo function with debug output."""
        value_data = b"".join(
            value.to_bytes(size, "little")
            for value, size in (
                (1, 4),
                (116444736000000000, 8),
                (0x7FFFFFFFFFFFFFFF, 8),
                (2, 4),
                (3, 4),
                (0, 8),
            )
        )
        output_writer = test_lib.TestOutputWriter()
        data_parser = task_cache.TaskCacheDataParser(
            debug=True, output_writer=output_writer
        )
        cached_task = task_cache.CachedTask()

        data_parser.ParseDynamicInfo(value_data, cached_task)

        self.assertEqual(
            cached_task.last_registered_time.CopyToDateTimeString(),
            "1970-01-01 00:00:00.0000000",
        )
        self.assertEqual(cached_task.launch_time.string, "Never")

        output = "".join(output_writer.output)
        self.assertIn("DynamicInfo value data:", output)
        for line in (
            "Unknown1\t\t\t\t\t\t\t\t: 0x00000001\n",
            "Unknown2\t\t\t\t\t\t\t\t: 0x00000002\n",
            "Unknown3\t\t\t\t\t\t\t\t: 0x00000003\n",
        ):
            self.assertIn(line, output)

        self.assertIn("Unknown time", output)

    def testParseFiletime(self):
        """Tests the _ParseFiletime function."""
        # pylint: disable=protected-access
        data_parser = task_cache.TaskCacheDataParser()

        self.assertEqual(data_parser._ParseFiletime(0).string, "Not set")

    def testParseDynamicInfoWithInvalidData(self):
        """Tests the ParseDynamicInfo function with invalid data."""
        # pylint: disable=protected-access
        data_parser = task_cache.TaskCacheDataParser()
        cached_task = task_cache.CachedTask()

        with self.assertRaisesRegex(errors.ParseError, "Unsupported value data size"):
            data_parser.ParseDynamicInfo(bytes(27), cached_task)

        data_parser._data_type_maps["dynamic_info_record"] = test_lib.ErrorDataTypeMap()
        with self.assertRaisesRegex(errors.ParseError, "Unable to map"):
            data_parser.ParseDynamicInfo(bytes(28), cached_task)

        self.assertIsNone(cached_task.last_registered_time)
        self.assertIsNone(cached_task.launch_time)


class TaskCacheCollectorTest(test_lib.BaseTestCase):
    """Tests for the Task Cache information collector."""

    _GUID1 = "{8905ECD8-016F-4DC2-90E6-A5F1FA6A841A}"
    _GUID2 = "{F93C7104-998A-4A38-B935-775A3138B3C3}"
    _GUID3 = "{FE7B674F-2430-40A1-9162-AFC3727E3DC3}"

    _NAME1 = "AD RMS Rights Policy Template Management (Automated)"
    _NAME2 = "Notifications"
    _NAME3 = "AutoWake"

    _PATH = (
        "\\Microsoft\\Windows\\Active Directory Rights Management Services "
        "Client\\AD RMS Rights Policy Template Management (Automated)"
    )

    def _CreateTestRegistry(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_LOCAL_MACHINE\\Software"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey(self._GUID1)
        registry_file.AddKeyByPath(
            "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule\\TaskCache\\Tasks",
            registry_key,
        )

        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "DynamicInfo",
            data=_DYNAMIC_INFO_DATA,
            data_type=dfwinreg_definitions.REG_BINARY,
        )
        registry_key.AddValue(registry_value)

        value_data = self._PATH.encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Path", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        registry_key.AddValue(registry_value)

        registry_key = dfwinreg_fake.FakeWinRegistryKey(self._NAME1)
        registry_file.AddKeyByPath(
            (
                "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule\\TaskCache\\Tree\\"
                "Microsoft\\Windows\\Active Directory Rights Management Services "
                "Client"
            ),
            registry_key,
        )

        value_data = "{8905ECD8-016F-4DC2-90E6-A5F1FA6A841A}\x00".encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Id", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        registry_key.AddValue(registry_value)

        registry_key = dfwinreg_fake.FakeWinRegistryKey(self._GUID2)
        registry_file.AddKeyByPath(
            "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule\\TaskCache\\Tasks",
            registry_key,
        )

        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "DynamicInfo",
            data=_DYNAMIC_INFO2_DATA,
            data_type=dfwinreg_definitions.REG_BINARY,
        )
        registry_key.AddValue(registry_value)

        registry_key = dfwinreg_fake.FakeWinRegistryKey(self._NAME2)
        registry_file.AddKeyByPath(
            (
                "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule\\TaskCache\\Tree\\"
                "Microsoft\\Windows\\Location"
            ),
            registry_key,
        )

        value_data = "{F93C7104-998A-4A38-B935-775A3138B3C3}\x00".encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Id", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        registry_key.AddValue(registry_value)

        registry_key = dfwinreg_fake.FakeWinRegistryKey(self._GUID3)
        registry_file.AddKeyByPath(
            "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule\\TaskCache\\Tasks",
            registry_key,
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey(self._NAME3)
        registry_file.AddKeyByPath(
            (
                "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule\\TaskCache\\Tree\\"
                "Microsoft\\Windows\\SideShow"
            ),
            registry_key,
        )

        value_data = "{FE7B674F-2430-40A1-9162-AFC3727E3DC3}\x00".encode("utf-16-le")
        registry_value = dfwinreg_fake.FakeWinRegistryValue(
            "Id", data=value_data, data_type=dfwinreg_definitions.REG_SZ
        )
        registry_key.AddValue(registry_value)

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)
        return registry

    def _CreateTestRegistryEmpty(self):
        """Creates Registry keys and values for testing.

        Returns:
          dfwinreg.WinRegistry: Windows Registry for testing.
        """
        key_path_prefix = "HKEY_LOCAL_MACHINE\\Software"

        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )

        registry_key = dfwinreg_fake.FakeWinRegistryKey("Tasks")
        registry_file.AddKeyByPath(
            "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule\\TaskCache", registry_key
        )

        registry_file.Open(None)

        registry = dfwinreg_registry.WinRegistry()
        registry.MapFile(key_path_prefix, registry_file)
        return registry

    def testCollect(self):
        """Tests the Collect function."""
        registry = self._CreateTestRegistry()

        test_output_writer = test_lib.TestOutputWriter()
        collector_object = task_cache.TaskCacheCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertTrue(result)

        test_output_writer.Close()

        self.assertEqual(len(collector_object.cached_tasks), 2)

        cached_tasks = sorted(
            collector_object.cached_tasks, key=lambda task: task.identifier
        )

        cached_task = cached_tasks[0]

        self.assertIsNotNone(cached_task)
        self.assertEqual(cached_task.identifier, self._GUID1)
        # TODO: fix test
        # self.assertEqual(cached_task.name, self._NAME1)

        cached_task = cached_tasks[1]

        self.assertIsNotNone(cached_task)
        self.assertEqual(cached_task.identifier, self._GUID2)
        # TODO: fix test
        # self.assertEqual(cached_task.name, self._NAME2)

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        registry = dfwinreg_registry.WinRegistry()

        test_output_writer = test_lib.TestOutputWriter()
        collector_object = task_cache.TaskCacheCollector(
            output_writer=test_output_writer
        )

        result = collector_object.Collect(registry)
        self.assertFalse(result)

        test_output_writer.Close()

        self.assertEqual(len(collector_object.cached_tasks), 0)

    def testCollectWithTaskNames(self):
        """Tests the Collect function determines the names of the tasks."""
        registry = test_lib.CreateTaskCacheRegistry(
            dynamic_info=(bytes(36), None, bytes(36))
        )
        collector_object = task_cache.TaskCacheCollector()

        result = collector_object.Collect(registry)

        self.assertTrue(result)
        self.assertEqual(
            [(task.identifier, task.name) for task in collector_object.cached_tasks],
            [(test_lib.TASK_IDENTIFIER, "Name0"), ("Task2", "Task2")],
        )

    def testCollectWithInvalidData(self):
        """Tests the Collect function with invalid values."""
        registry = test_lib.CreateTaskCacheRegistry(
            dynamic_info=(bytes(36), bytes(1), bytes(2)), id_values=["short"]
        )
        collector_object = task_cache.TaskCacheCollector()

        with self.assertLogs(level="ERROR") as log_context:
            result = collector_object.Collect(registry)

        self.assertTrue(result)
        # The error about the DynamicInfo value is only reported once.
        self.assertEqual(len(log_context.output), 2)
        self.assertIn("Unsupported Id value data size", log_context.output[0])
        self.assertIn("Unsupported value data size: 1.", log_context.output[1])
        # The invalid Id value is ignored.
        self.assertEqual(
            [task.name for task in collector_object.cached_tasks],
            [test_lib.TASK_IDENTIFIER],
        )

    def testCollectDebug(self):
        """Tests the Collect function with debug output."""
        registry = test_lib.CreateTaskCacheRegistry()
        output_writer = test_lib.TestOutputWriter()
        collector_object = task_cache.TaskCacheCollector(
            debug=True, output_writer=output_writer
        )

        result = collector_object.Collect(registry)

        self.assertTrue(result)
        output = "".join(output_writer.output)
        self.assertIn(": 1970-01-01 00:00:00.0000000 UTC\n", output)
        self.assertIn(": Name0\n", output)
        self.assertIn(f": {test_lib.TASK_IDENTIFIER:s}\n", output)

    def testCollectWithoutSubkeys(self):
        """Tests the Collect function without the Tasks and Tree keys."""
        registry = test_lib.CreateRegistry(
            (
                "HKEY_LOCAL_MACHINE\\Software",
                [
                    (
                        "\\Microsoft\\Windows NT\\CurrentVersion\\Schedule",
                        test_lib.CreateRegistryKey(
                            "TaskCache",
                            subkeys=[test_lib.CreateRegistryKey("Tasks")],
                        ),
                    )
                ],
            )
        )
        collector_object = task_cache.TaskCacheCollector()

        result = collector_object.Collect(registry)

        self.assertFalse(result)
        self.assertEqual(collector_object.cached_tasks, [])


if __name__ == "__main__":
    unittest.main()
