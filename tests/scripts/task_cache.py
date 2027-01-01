#!/usr/bin/env python3
"""Tests for the script to extract Task Scheduler Task Cache information."""

import unittest

from winregrc.scripts import task_cache

from tests import test_lib


class TaskCacheScriptTest(test_lib.ScriptTestCase):
    """Tests for the script to extract Task Scheduler Task Cache information."""

    def testMain(self):
        """Tests the Main function."""
        registry = test_lib.CreateTaskCacheRegistry()

        output = self._RunWithRegistry(task_cache, registry)
        self.assertEqual(output, "")

        output = self._RunWithRegistry(task_cache, registry, ["--debug"])
        self.assertIn(f": {test_lib.TASK_IDENTIFIER:s}\n", output)

    def testMainWithoutResults(self):
        """Tests the Main function on an empty Registry."""
        output = self._RunWithRegistry(task_cache, test_lib.CreateRegistry())
        self.assertEqual(output, "No Task Cache key found.\n")

    def testMainWithFailures(self):
        """Tests the Main function with failures."""
        self._TestFailures(task_cache)


if __name__ == "__main__":
    unittest.main()
