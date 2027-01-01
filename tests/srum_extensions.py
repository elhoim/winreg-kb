#!/usr/bin/env python3
"""Tests for the SRUM extensions collector."""

import unittest

from winregrc import srum_extensions

from tests import test_lib


class TestSRUMExtensionOutputWriter(test_lib.TestOutputWriter):
    """Output writer that records SRUM extensions.

    Attributes:
      srum_extensions (list[SRUMExtension]): SRUM extensions.
    """

    def __init__(self):
        """Initializes an output writer."""
        super().__init__()
        self.srum_extensions = []

    def WriteSRUMExtension(self, srum_extension):
        """Writes a SRUM extension.

        Args:
          srum_extension (SRUMExtension): SRUM extension.
        """
        self.srum_extensions.append(srum_extension)


class SRUMExtensionsCollectorTest(test_lib.BaseTestCase):
    """Tests for the SRUM extensions collector."""

    def testCollect(self):
        """Tests the Collect function."""
        registry = test_lib.CreateSRUMExtensionsRegistry()
        output_writer = TestSRUMExtensionOutputWriter()
        collector_object = srum_extensions.SRUMExtensionsCollector()

        result = collector_object.Collect(registry, output_writer)

        self.assertTrue(result)
        self.assertEqual(len(output_writer.srum_extensions), 1)
        self.assertEqual(output_writer.srum_extensions[0].guid, "{GUID}")
        self.assertEqual(output_writer.srum_extensions[0].dll_name, "extension.dll")

    def testCollectEmpty(self):
        """Tests the Collect function on an empty Registry."""
        output_writer = TestSRUMExtensionOutputWriter()
        collector_object = srum_extensions.SRUMExtensionsCollector()

        result = collector_object.Collect(test_lib.CreateRegistry(), output_writer)

        self.assertFalse(result)
        self.assertEqual(output_writer.srum_extensions, [])


if __name__ == "__main__":
    unittest.main()
