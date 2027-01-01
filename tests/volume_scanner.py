#!/usr/bin/env python3
"""Tests for the Windows Registry volume scanner."""

import os
import tempfile
import unittest

from dfvfs.lib import errors as dfvfs_errors

from winregrc import volume_scanner

from tests import test_lib


class TestInputReader:
    """Input reader stub that returns predefined strings."""

    def __init__(self, strings):
        """Initializes an input reader.

        Args:
          strings (list[str|Exception]): strings to return or errors to raise.
        """
        super().__init__()
        self._strings = list(strings)

    def Read(self):
        """Reads a string.

        Returns:
          str: string.

        Raises:
          Exception: if the next item is an error.
        """
        string = self._strings.pop(0)
        if isinstance(string, BaseException):
            raise string

        return string


class TestStringOutputWriter:
    """Output writer stub that records the text written.

    Attributes:
      output (str): output written.
    """

    def __init__(self):
        """Initializes an output writer."""
        super().__init__()
        self.output = ""

    def Write(self, string):
        """Writes a string.

        Args:
          string (str): string.
        """
        self.output += string


class TestMediator:
    """Volume scanner mediator stub.

    Attributes:
      usernames (list[str]): usernames passed to GetUsername.
    """

    def __init__(self, result):
        """Initializes a mediator.

        Args:
          result (str|BaseException): username to return or error to raise.
        """
        super().__init__()
        self._result = result
        self.usernames = None

    def GetUsername(self, usernames):
        """Retrieves a username.

        Args:
          usernames (list[str]): usernames.

        Returns:
          str: username.
        """
        self.usernames = sorted(usernames)
        if isinstance(self._result, BaseException):
            raise self._result

        return self._result


class SingleFileWindowsRegistryFileReaderTest(test_lib.BaseTestCase):
    """Tests for the single file Windows Registry file reader."""

    def testOpen(self):
        """Tests the Open function."""
        test_path = self._GetTestFilePath(["SAM"])
        self._SkipIfPathNotExists(test_path)

        file_reader = volume_scanner.SingleFileWindowsRegistryFileReader(test_path)
        registry_file = file_reader.Open("C:\\Windows\\System32\\config\\SAM")

        self.assertIsNotNone(registry_file)
        self.assertIsNotNone(registry_file.GetKeyByPath("\\SAM\\Domains"))
        registry_file.Close()

    def testOpenWithUnsupportedFile(self):
        """Tests the Open function with a file that is not a Registry file."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = os.path.join(temporary_directory, "file")
            with open(path, "wb") as file_object:
                file_object.write(bytes(64))

            file_reader = volume_scanner.SingleFileWindowsRegistryFileReader(path)
            registry_file = file_reader.Open("SYSTEM")

        self.assertIsNone(registry_file)

    def testOpenWithoutFileObject(self):
        """Tests the Open function where opening returns no file object."""
        file_reader = volume_scanner.SingleFileWindowsRegistryFileReader("path")

        with test_lib.ReplaceAttribute(
            volume_scanner, "open", lambda *unused_arguments: None
        ):
            registry_file = file_reader.Open("SYSTEM")

        self.assertIsNone(registry_file)


class WindowsRegistryVolumeScannerTest(test_lib.BaseTestCase):
    """Tests for the Windows Registry volume scanner."""

    # pylint: disable=protected-access

    def _ScanDirectory(self, users_directory, usernames, options, mediator=None):
        """Scans a temporary directory that contains a Windows directory.

        Args:
          users_directory (str): name of the directory with the user profiles,
              where None represents no such directory.
          usernames (list[str]): names of the user profile directories.
          options (VolumeScannerOptions): volume scanner options.
          mediator (Optional[TestMediator]): mediator.

        Returns:
          str: value of the UserProfile environment variable or None if not set.
        """
        scanner = volume_scanner.WindowsRegistryVolumeScanner(mediator=mediator)

        with tempfile.TemporaryDirectory() as temporary_directory:
            os.makedirs(os.path.join(temporary_directory, "Windows", "System32"))
            if users_directory:
                users_path = os.path.join(temporary_directory, users_directory)
                os.makedirs(users_path)
                for username in usernames:
                    os.mkdir(os.path.join(users_path, username))

                # A file is not considered to be an user profile.
                with open(os.path.join(users_path, "desktop.ini"), "wb"):
                    pass

            result = scanner.ScanForWindowsVolume(temporary_directory, options=options)

        self.assertTrue(result)
        self.assertFalse(scanner.IsSingleFileRegistry())
        self.assertIsNotNone(scanner.registry)
        return scanner._path_resolver._environment_variables.get("USERPROFILE")

    def _CreateOptions(self, username):
        """Creates volume scanner options.

        Args:
          username (object): username option.

        Returns:
          VolumeScannerOptions: volume scanner options.
        """
        options = volume_scanner.VolumeScannerOptions()
        options.username = username
        return options

    def testScanForWindowsVolumeWithSingleFile(self):
        """Tests the ScanForWindowsVolume function with a single Registry file."""
        test_path = self._GetTestFilePath(["SAM"])
        self._SkipIfPathNotExists(test_path)

        scanner = volume_scanner.WindowsRegistryVolumeScanner()

        result = scanner.ScanForWindowsVolume(test_path)

        self.assertTrue(result)
        self.assertTrue(scanner.IsSingleFileRegistry())
        self.assertIsNotNone(
            scanner.registry.GetKeyByPath("HKEY_LOCAL_MACHINE\\SAM\\SAM\\Domains")
        )

    def testScanForWindowsVolumeWithoutWindowsDirectory(self):
        """Tests the ScanForWindowsVolume function without a Windows directory."""
        scanner = volume_scanner.WindowsRegistryVolumeScanner()

        with tempfile.TemporaryDirectory() as temporary_directory:
            result = scanner.ScanForWindowsVolume(temporary_directory)

        self.assertFalse(result)
        self.assertIsNone(scanner.registry)

    def testScanForWindowsVolumeWithUsername(self):
        """Tests the ScanForWindowsVolume function with a username."""
        for users_directory in ("Users", "Documents and Settings"):
            user_profile = self._ScanDirectory(
                users_directory,
                ["alice", "bob"],
                self._CreateOptions("bob"),
            )
            self.assertEqual(user_profile, f"{users_directory:s}\\bob")

    def testScanForWindowsVolumeWithoutUsername(self):
        """Tests the ScanForWindowsVolume function without selecting a username."""
        # No user profiles directory.
        user_profile = self._ScanDirectory(None, [], self._CreateOptions("bob"))
        self.assertIsNone(user_profile)

        # The username "none" disables the selection.
        user_profile = self._ScanDirectory(
            "Users", ["alice"], self._CreateOptions(["none"])
        )
        self.assertIsNone(user_profile)

        # Options without an username attribute and a single user profile.
        user_profile = self._ScanDirectory("Users", ["alice"], None)
        self.assertEqual(user_profile, "Users\\alice")

    def testScanForWindowsVolumeWithMediator(self):
        """Tests the ScanForWindowsVolume function with a mediator."""
        for username_option in (None, "unknown"):
            mediator = TestMediator("alice")
            user_profile = self._ScanDirectory(
                "Users",
                ["alice", "bob"],
                self._CreateOptions(username_option),
                mediator=mediator,
            )
            self.assertEqual(user_profile, "Users\\alice")
            self.assertEqual(mediator.usernames, ["alice", "bob"])

    def testScanForWindowsVolumeWithMediatorFailures(self):
        """Tests the ScanForWindowsVolume function without a usable mediator."""
        with self.assertRaisesRegex(dfvfs_errors.ScannerError, "no mediator"):
            self._ScanDirectory("Users", ["alice", "bob"], None)

        mediator = TestMediator(KeyboardInterrupt())
        with self.assertRaisesRegex(dfvfs_errors.UserAbort, "Volume scan aborted"):
            self._ScanDirectory("Users", ["alice", "bob"], None, mediator=mediator)


class WindowsRegistryVolumeScannerMediatorTest(test_lib.BaseTestCase):
    """Tests for the Windows Registry volume scanner mediator."""

    def testGetUsername(self):
        """Tests the GetUsername function."""
        input_reader = TestInputReader([ValueError(), "unknown", " Bob \n"])
        output_writer = TestStringOutputWriter()
        mediator = volume_scanner.WindowsRegistryVolumeScannerMediator(
            input_reader=input_reader, output_writer=output_writer
        )

        username = mediator.GetUsername(["Bob", "alice"])

        self.assertEqual(username, "Bob")
        self.assertEqual(output_writer.output.count("Unsupported username"), 2)
        self.assertIn("C:\\Users\\Bob", output_writer.output)
        # The usernames are sorted regardless of case.
        self.assertLess(
            output_writer.output.index("alice"), output_writer.output.index("Bob")
        )


if __name__ == "__main__":
    unittest.main()
