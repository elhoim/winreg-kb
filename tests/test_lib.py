"""Shared test case."""

import contextlib
import io
import logging
import os
import runpy
import sys
import tempfile
import unittest

from dfwinreg import definitions as dfwinreg_definitions
from dfwinreg import fake as dfwinreg_fake
from dfwinreg import registry as dfwinreg_registry

from dtfabric import errors as dtfabric_errors

import pyfcrypto
import pyhmac

from winregrc import output_writers
from winregrc import time_zones
from winregrc import volume_scanner

TASK_IDENTIFIER = "{01234567-89AB-CDEF-0123-456789ABCDEF}"


class BaseTestCase(unittest.TestCase):
    """The base test case."""

    _TEST_DATA_PATH = os.path.join(os.getcwd(), "test_data")

    # Show full diff results, part of TestCase so does not follow our naming
    # conventions.
    maxDiff = None

    def _GetTestFilePath(self, path_segments):
        """Retrieves the path of a test file in the test data directory.

        Args:
          path_segments (list[str]): path segments inside the test data directory.

        Returns:
          str: path of the test file.
        """
        # Note that we need to pass the individual path segments to os.path.join
        # and not a list.
        return os.path.join(self._TEST_DATA_PATH, *path_segments)

    def _SkipIfPathNotExists(self, path):
        """Skips the test if the path does not exist.

        Args:
          path (str): path of a test file.

        Raises:
          SkipTest: if the path does not exist and the test should be skipped.
        """
        if not os.path.exists(path):
            filename = os.path.basename(path)
            raise unittest.SkipTest(f"missing test file: {filename:s}")


class TestOutputWriter(output_writers.StdoutOutputWriter):
    """Test output writer.

    Attributes:
      output (list[str]): output written.
    """

    def __init__(self):
        """Initializes a test output writer."""
        super().__init__()
        self.output = []

    def Close(self):
        """Closes the output writer object."""
        return

    def Open(self):
        """Opens the output writer object."""
        return

    def WriteText(self, text):
        """Writes text to the output.

        Args:
          text (str): text to write.
        """
        self.output.append(text)


class ErrorDataTypeMap:
    """Data type map stub that fails to map."""

    def MapByteStream(self, unused_byte_stream, **unused_kwargs):
        """Maps the data type on a byte stream.

        Raises:
          MappingError: for testing.
        """
        raise dtfabric_errors.MappingError("Unable to map for testing purposes.")


class ErrorRegistry:
    """Windows Registry stub of which the key look up fails."""

    def GetKeyByPath(self, key_path):
        """Retrieves the key for a specific path.

        Args:
          key_path (str): Windows Registry key path.

        Raises:
          RuntimeError: for testing.
        """
        raise RuntimeError(f"Unable to retrieve: {key_path:s}")


class TestDateTime:
    """Date and time stub that has no date and time string."""

    def __init__(self, **unused_kwargs):
        """Initializes a date and time stub."""
        super().__init__()

    def CopyToDateTimeString(self):
        """Copies the date and time value to a string, of which there is none."""
        return None


class TestDateTimeModule:
    """Stub of the dfDateTime FAT date time and FILETIME modules."""

    FATDateTime = TestDateTime
    Filetime = TestDateTime


class TerminatedStringValue(dfwinreg_fake.FakeWinRegistryValue):
    """Fake string value with an end-of-string character.

    Like the values of a Windows Registry file, the end-of-string character is
    stored in the data but is not part of the data as an object.
    """

    def __init__(self, name, string):
        """Initializes a fake string value.

        Args:
          name (str): name of the value.
          string (str): string.
        """
        super().__init__(
            name,
            data=f"{string:s}\0".encode("utf-16-le"),
            data_type=dfwinreg_definitions.REG_SZ,
        )

    def GetDataAsObject(self):
        """Retrieves the data as an object.

        Returns:
          str: string without the end-of-string character.
        """
        return super().GetDataAsObject().rstrip("\0")


def CreateStringValue(name, string):
    """Creates a fake string Windows Registry value.

    Args:
      name (str): name of the value.
      string (str): string.

    Returns:
      dfwinreg.FakeWinRegistryValue: Windows Registry value.
    """
    # Note that the fake value does not strip an end-of-string character.
    data = string.encode("utf-16-le")
    return dfwinreg_fake.FakeWinRegistryValue(
        name, data=data, data_type=dfwinreg_definitions.REG_SZ
    )


def CreateIntegerValue(name, integer):
    """Creates a fake 32-bit integer Windows Registry value.

    Args:
      name (str): name of the value.
      integer (int): integer.

    Returns:
      dfwinreg.FakeWinRegistryValue: Windows Registry value.
    """
    return dfwinreg_fake.FakeWinRegistryValue(
        name,
        data=integer.to_bytes(4, "little"),
        data_type=dfwinreg_definitions.REG_DWORD,
    )


def CreateBinaryValue(name, data):
    """Creates a fake binary Windows Registry value.

    Args:
      name (str): name of the value.
      data (bytes): value data.

    Returns:
      dfwinreg.FakeWinRegistryValue: Windows Registry value.
    """
    return dfwinreg_fake.FakeWinRegistryValue(
        name, data=data, data_type=dfwinreg_definitions.REG_BINARY
    )


def CreateRegistryKey(name, subkeys=None, values=None, **kwargs):
    """Creates a fake Windows Registry key.

    Args:
      name (str): name of the key.
      subkeys (Optional[list[dfwinreg.FakeWinRegistryKey]]): subkeys.
      values (Optional[list[dfwinreg.FakeWinRegistryValue]]): values.
      kwargs (dict[str, object]): additional FakeWinRegistryKey arguments.

    Returns:
      dfwinreg.FakeWinRegistryKey: Windows Registry key.
    """
    return dfwinreg_fake.FakeWinRegistryKey(
        name, subkeys=subkeys, values=values, **kwargs
    )


def CreateRegistry(*registry_files):
    """Creates a fake Windows Registry.

    Args:
      registry_files (tuple[str, list[tuple[str, dfwinreg.FakeWinRegistryKey]]]):
          per Windows Registry file a key path prefix and a list of pairs of
          a parent key path and a key.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    registry = dfwinreg_registry.WinRegistry()

    for key_path_prefix, keys in registry_files:
        registry_file = dfwinreg_fake.FakeWinRegistryFile(
            key_path_prefix=key_path_prefix
        )
        for parent_key_path, registry_key in keys:
            registry_file.AddKeyByPath(parent_key_path, registry_key)

        registry_file.Open(None)
        registry.MapFile(key_path_prefix, registry_file)

    return registry


@contextlib.contextmanager
def ReplaceAttribute(namespace, name, value):
    """Temporarily replaces an attribute, such as with a test stub.

    Args:
      namespace (object): module or class that contains the attribute.
      name (str): name of the attribute.
      value (object): replacement value.

    Yields:
      object: replacement value.
    """
    is_defined = name in vars(namespace)
    original_value = vars(namespace).get(name)
    setattr(namespace, name, value)
    try:
        yield value
    finally:
        if is_defined:
            setattr(namespace, name, original_value)
        else:
            delattr(namespace, name)


class TestVolumeScanner:
    """Volume scanner stub that records the calls made to it.

    Attributes:
      options (list[VolumeScannerOptions]): options of the scan calls.
      registry (dfwinreg.WinRegistry): Windows Registry of the last scan.
      source_paths (list[str]): source paths of the scan calls.
    """

    def __init__(
        self, registry=None, registry_per_source=None, result=True, single_file=False
    ):
        """Initializes a volume scanner stub.

        Args:
          registry (Optional[dfwinreg.WinRegistry]): Windows Registry.
          registry_per_source (Optional[dict[str, dfwinreg.WinRegistry]]): Windows
              Registry per source path, where a missing source path fails to scan.
          result (Optional[bool|BaseException]): result of the scan or exception
              to raise.
          single_file (Optional[bool]): True if the source is a single file.
        """
        super().__init__()
        self._registry_per_source = registry_per_source
        self._result = result
        self._single_file = single_file
        self._source_registry = registry
        self.options = []
        self.registry = None
        self.source_paths = []

    def IsSingleFileRegistry(self):
        """Determines if the Registry consists of a single file.

        Returns:
          bool: True if the Registry consists of a single file.
        """
        return self._single_file

    def ScanForWindowsVolume(self, source_path, options=None):
        """Scans for a Windows volume.

        Args:
          source_path (str): source path.
          options (Optional[VolumeScannerOptions]): volume scanner options.

        Returns:
          bool: True if a Windows volume was found.
        """
        self.source_paths.append(source_path)
        self.options.append(options)

        if isinstance(self._result, BaseException):
            raise self._result

        if self._registry_per_source is not None:
            self.registry = self._registry_per_source.get(source_path)
            return self.registry is not None

        self.registry = self._source_registry
        return self._result


def RunScript(script_module, arguments, scanner=None, open_result=True):
    """Runs the Main function of a script.

    Args:
      script_module (module): script module.
      arguments (list[str]): command line arguments.
      scanner (Optional[TestVolumeScanner]): volume scanner stub that replaces
          the volume scanner, where None represents the volume scanner itself.
      open_result (Optional[bool]): False if opening of the output writer should
          fail.

    Returns:
      tuple[int, str]: exit code and output written to stdout and stderr.
    """
    output = io.StringIO()
    root_logger = logging.getLogger()
    handlers = list(root_logger.handlers)
    level = root_logger.level

    with contextlib.ExitStack() as context:
        context.enter_context(ReplaceAttribute(sys, "argv", ["script.py", *arguments]))
        if scanner:
            context.enter_context(
                ReplaceAttribute(
                    volume_scanner,
                    "WindowsRegistryVolumeScanner",
                    lambda **kwargs: scanner,
                )
            )
        if not open_result:
            for writer_class in (
                output_writers.StdoutOutputWriter,
                getattr(script_module, "CSVFileWriter", None),
            ):
                if writer_class:
                    context.enter_context(
                        ReplaceAttribute(writer_class, "Open", lambda self: False)
                    )

        context.enter_context(contextlib.redirect_stdout(output))
        context.enter_context(contextlib.redirect_stderr(output))

        # Without a handler logging.basicConfig of the script would add one that
        # writes to the output, which would make the output depend on the tests
        # that ran before.
        if not handlers:
            root_logger.addHandler(logging.NullHandler())

        try:
            exit_code = script_module.Main()
        finally:
            root_logger.handlers = handlers
            root_logger.setLevel(level)

    return exit_code, output.getvalue()


class ScriptTestCase(BaseTestCase):
    """The base test case for scripts."""

    def _TestRunAsScript(self, script_module):
        """Tests that running the script exits with the result of Main.

        Args:
          script_module (module): script module.
        """
        output = io.StringIO()
        with ReplaceAttribute(sys, "argv", ["script.py"]):
            with contextlib.redirect_stdout(output):
                with self.assertRaises(SystemExit) as context:
                    runpy.run_path(script_module.__file__, run_name="__main__")

        self.assertEqual(context.exception.code, 1)
        self.assertIn("Source value is missing.", output.getvalue())

    def _TestMissingSource(self, script_module):
        """Tests running the script without a source.

        Args:
          script_module (module): script module.
        """
        self._TestRunAsScript(script_module)

        exit_code, output = RunScript(script_module, [])
        self.assertEqual(exit_code, 1)
        self.assertIn("Source value is missing.", output)
        self.assertIn("usage: ", output)

    def _TestFailures(self, script_module):
        """Tests the failure cases that the scripts have in common.

        Args:
          script_module (module): script module.
        """
        self._TestMissingSource(script_module)

        scanner = TestVolumeScanner(result=False)
        exit_code, output = RunScript(script_module, ["source"], scanner=scanner)
        self.assertEqual(exit_code, 1)
        self.assertIn(
            "Unable to retrieve the volume with the Windows directory from: source.",
            output,
        )
        self.assertEqual(scanner.source_paths, ["source"])

        scanner = TestVolumeScanner(registry=dfwinreg_registry.WinRegistry())
        exit_code, output = RunScript(
            script_module, ["source"], scanner=scanner, open_result=False
        )
        self.assertEqual(exit_code, 1)
        self.assertIn("Unable to open output writer.", output)

    def _RunWithRegistry(self, script_module, registry, arguments=None):
        """Runs a script on a fake Windows Registry.

        Args:
          script_module (module): script module.
          registry (dfwinreg.WinRegistry): Windows Registry.
          arguments (Optional[list[str]]): arguments in addition to the source.

        Returns:
          str: output of the script.
        """
        scanner = TestVolumeScanner(registry=registry)
        exit_code, output = RunScript(
            script_module, [*(arguments or []), "source"], scanner=scanner
        )
        self.assertEqual(exit_code, 0)
        self.assertEqual(scanner.source_paths, ["source"])
        return output


class SourceDefinitionsScriptTestCase(ScriptTestCase):
    """The base test case for scripts that support a source definitions file."""

    # Windows version of every source in the source definitions file.
    _WINDOWS_VERSIONS = (
        "Windows 10 (1511)",
        "Windows 95",
        "Windows XP 32-bit",
        "Windows 7",
        "Windows Vista",
        "Windows 2000",
        "Windows 98",
    )

    def _RunWithDefinitions(self, script_module, registries):
        """Runs a script with a source definitions file.

        Args:
          script_module (module): script module.
          registries (list[dfwinreg.WinRegistry]): Windows Registry per Windows
              version, where None represents a source that cannot be scanned.

        Returns:
          str: output of the script.
        """
        self.assertEqual(len(registries), len(self._WINDOWS_VERSIONS))

        definitions = []
        expected_errors = []
        registry_per_source = {}
        for index, registry in enumerate(registries):
            source = f"source{index:d}"
            windows_version = self._WINDOWS_VERSIONS[index]
            definitions.append(
                f"source: {source:s}\nwindows_version: {windows_version:s}\n"
            )
            if registry:
                registry_per_source[source] = registry
            else:
                expected_errors.append(
                    "ERROR:root:Unable to retrieve the volume with the Windows "
                    f"directory from: {source:s}."
                )

        scanner = TestVolumeScanner(registry_per_source=registry_per_source)

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = os.path.join(temporary_directory, "sources.yaml")
            with open(path, "w", encoding="utf-8") as file_object:
                file_object.write("---\n".join(definitions))

            with self.assertLogs(level="ERROR") as log_context:
                exit_code, output = RunScript(script_module, [path], scanner=scanner)

        self.assertEqual(exit_code, 0)
        self.assertEqual(log_context.output, expected_errors)
        self.assertEqual(
            scanner.source_paths,
            [f"source{index:d}" for index in range(len(registries))],
        )
        return output

    def _RunWithSource(
        self, script_module, registry, arguments=None, exit_code=0, open_result=True
    ):
        """Runs a script on a single source that is not a definitions file.

        Args:
          script_module (module): script module.
          registry (dfwinreg.WinRegistry): Windows Registry.
          arguments (Optional[list[str]]): arguments in addition to the source.
          exit_code (Optional[int]): expected exit code.
          open_result (Optional[bool]): False if opening of the output writer
              should fail.

        Returns:
          str: output of the script.
        """
        scanner = TestVolumeScanner(registry=registry)

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = os.path.join(temporary_directory, "SOFTWARE")
            # Data that is not valid UTF-8, similar to a Registry file.
            with open(path, "wb") as file_object:
                file_object.write(b"regf\xff\xfe")

            result, output = RunScript(
                script_module,
                [*(arguments or []), path],
                scanner=scanner,
                open_result=open_result,
            )

        self.assertEqual(result, exit_code)
        self.assertEqual(scanner.source_paths, [path])
        return output

    def _TestFailuresWithSource(self, script_module, registry):
        """Tests the failure cases that the scripts have in common.

        Args:
          script_module (module): script module.
          registry (dfwinreg.WinRegistry): Windows Registry with results.
        """
        self._TestMissingSource(script_module)

        output = self._RunWithSource(
            script_module, registry, exit_code=1, open_result=False
        )
        self.assertIn("Unable to open output writer.", output)


def CreateLSAKey(class_names=("00010203", "04050607", "08090a0b", "0c0d0e0f")):
    """Creates the Lsa key of which the class names contain the system key.

    Args:
      class_names (Optional[tuple[str]]): class names of the JD, Skew1, GBG and
          Data sub keys.

    Returns:
      dfwinreg.FakeWinRegistryKey: Windows Registry key.
    """
    subkeys = [
        CreateRegistryKey(name, class_name=class_name)
        for name, class_name in zip(("JD", "Skew1", "GBG", "Data"), class_names)
    ]
    return CreateRegistryKey("Lsa", subkeys=subkeys)


def CreateSystemKeyRegistry(lsa_key=None):
    """Creates a Windows Registry with a system key.

    Args:
      lsa_key (Optional[dfwinreg.FakeWinRegistryKey]): Lsa key.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    return CreateRegistry(
        (
            "HKEY_LOCAL_MACHINE\\System",
            [("\\CurrentControlSet\\Control", lsa_key or CreateLSAKey())],
        )
    )


def CreateCachedCredentialsRegistry():
    """Creates a Windows Registry with cached domain credentials.

    The encrypted values are created with an all zero LSA key, of which every
    Triple DES key consists of 0x01 bytes.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    # The system key that corresponds with the class names of CreateLSAKey.
    boot_key = bytes.fromhex("080504020b090d030006010c0e0a0f07")

    policy_key_salt = bytes(range(16))
    digest_context = pyhmac.md5_context()
    digest_context.update(boot_key + (policy_key_salt * 1000))

    rc4_context = pyfcrypto.rc4_context()
    rc4_context.set_key(digest_context.finalize())
    lsa_key = bytes(16)
    encrypted_lsa_key = pyfcrypto.crypt_rc4(
        rc4_context, b"".join([bytes(16), lsa_key, bytes(16)])
    )
    policy_data = b"".join([bytes(12), encrypted_lsa_key, policy_key_salt])

    nl_key = b"NL key material."
    des3_context = pyfcrypto.des3_context()
    des3_context.set_key(b"\x01" * 8)
    plaintext = b"".join([len(nl_key).to_bytes(4, "little"), bytes(4), nl_key])
    encrypted_nl_key = b"".join(
        pyfcrypto.crypt_des3(
            des3_context,
            pyfcrypto.crypt_modes.ENCRYPT,
            plaintext[offset : offset + 8],
        )
        for offset in range(0, len(plaintext), 8)
    )

    initialization_vector = bytes(range(16, 32))
    rc4_context = pyfcrypto.rc4_context()
    rc4_context.set_key(pyhmac.md5_calculate_hmac(nl_key, initialization_vector))
    encrypted_entry = pyfcrypto.crypt_rc4(rc4_context, b"cached entry data")
    cache_data = b"".join(
        [bytes(64), initialization_vector, bytes(16), encrypted_entry]
    )

    cache_key = CreateRegistryKey(
        "Cache",
        values=[
            CreateBinaryValue("NL$Control", b"\x01\x00\x00\x00"),
            CreateBinaryValue("NL$1", cache_data),
        ],
    )
    policy_key = CreateRegistryKey(
        "PolSecretEncryptionKey", values=[CreateBinaryValue("", policy_data)]
    )
    nl_key_material_key = CreateRegistryKey(
        "CurrVal",
        values=[CreateBinaryValue("", bytes(12) + encrypted_nl_key)],
    )

    return CreateRegistry(
        (
            "HKEY_LOCAL_MACHINE\\Security",
            [
                ("\\", cache_key),
                ("\\Policy", policy_key),
                ("\\Policy\\Secrets\\NL$KM", nl_key_material_key),
            ],
        ),
        (
            "HKEY_LOCAL_MACHINE\\System",
            [("\\CurrentControlSet\\Control", CreateLSAKey())],
        ),
    )


def CreateFValueData(last_login_time=0, codepage=0, user_account_control_flags=0x11):
    """Creates Security Accounts Manager F value data.

    Args:
      last_login_time (Optional[int]): last log-in FILETIME timestamp.
      codepage (Optional[int]): code page.
      user_account_control_flags (Optional[int]): user account control flags.

    Returns:
      bytes: F value data.
    """
    # Pairs of value and size as defined by the f_value structure.
    members = [
        (2, 2),
        (0, 2),
        (0, 4),
        (last_login_time, 8),
        (0, 8),
        (0, 8),
        (0x7FFFFFFFFFFFFFFF, 8),
        (0, 8),
        (1001, 4),
        (513, 4),
        (user_account_control_flags, 4),
        (0, 2),
        (codepage, 2),
        (2, 2),
        (3, 2),
        (0, 4),
        (0, 4),
        (0, 4),
    ]
    return b"".join(value.to_bytes(size, "little") for value, size in members)


def CreateVValueData(strings, security_descriptor=b""):
    """Creates Security Accounts Manager V value data.

    Args:
      strings (list[str]): username, full name, comment and user comment, where
          trailing strings can be omitted.
      security_descriptor (Optional[bytes]): security descriptor.

    Returns:
      bytes: V value data.
    """
    entries = [security_descriptor]
    entries.extend(string.encode("utf-16-le") for string in strings)
    entries.extend([b""] * (17 - len(entries)))

    descriptors = []
    data = b""
    for entry in entries:
        descriptors.extend([len(data), len(entry), 0])
        data += entry

    return b"".join(value.to_bytes(4, "little") for value in descriptors) + data


def CreateUserAccountRegistry(f_value_data, v_value_data):
    """Creates a Windows Registry with a single user account.

    Args:
      f_value_data (bytes): F value data.
      v_value_data (bytes): V value data.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    user_key = CreateRegistryKey(
        "000003E9",
        values=[
            CreateBinaryValue("F", f_value_data),
            CreateBinaryValue("V", v_value_data),
        ],
    )
    return CreateRegistry(
        (
            "HKEY_LOCAL_MACHINE\\SAM",
            [("\\SAM\\Domains\\Account\\Users", user_key)],
        )
    )


def CreateControlSetsRegistry(*control_sets):
    """Creates a Windows Registry with services in multiple control sets.

    The first control set is also available as the current control set.

    Args:
      control_sets (tuple[list[str|dfwinreg.FakeWinRegistryKey]]): per control set
          the names or keys of the services.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    names = [f"ControlSet{index + 1:03d}" for index in range(len(control_sets))]

    keys = []
    for name, services in zip(
        ["CurrentControlSet", *names], [control_sets[0], *control_sets]
    ):
        subkeys = [
            CreateRegistryKey(service) if isinstance(service, str) else service
            for service in services
        ]
        keys.append((f"\\{name:s}", CreateRegistryKey("Services", subkeys=subkeys)))

    return CreateRegistry(("HKEY_LOCAL_MACHINE\\System", keys))


def CreateSRUMExtensionsRegistry():
    """Creates a Windows Registry with a SRUM extension.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    extension_key = CreateRegistryKey(
        "{guid}", values=[CreateStringValue("DllName", "extension.dll")]
    )
    return CreateRegistry(
        (
            "HKEY_LOCAL_MACHINE\\Software",
            [
                (
                    "\\Microsoft\\Windows NT\\CurrentVersion\\SRUM\\Extensions",
                    extension_key,
                )
            ],
        )
    )


def CreateTaskCacheRegistry(dynamic_info=(bytes(36),), id_values=None):
    """Creates a Windows Registry with a Task Cache.

    Args:
      dynamic_info (Optional[tuple[bytes]]): DynamicInfo value data per task, where
          None represents a task without a DynamicInfo value.
      id_values (Optional[list[str]]): Id values of the tree keys, where None
          represents the identifier of the first task.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    task_keys = []
    for index, data in enumerate(dynamic_info):
        name = TASK_IDENTIFIER if not index else f"Task{index:d}"
        values = []
        if data is not None:
            values.append(CreateBinaryValue("DynamicInfo", data))
        task_keys.append(CreateRegistryKey(name, values=values))

    if id_values is None:
        id_values = [TASK_IDENTIFIER]

    tree_subkeys = [
        CreateRegistryKey(
            f"Name{index:d}", values=[TerminatedStringValue("Id", id_value)]
        )
        for index, id_value in enumerate(id_values)
    ]
    task_cache_key = CreateRegistryKey(
        "TaskCache",
        subkeys=[
            CreateRegistryKey("Tasks", subkeys=task_keys),
            CreateRegistryKey(
                "Tree",
                subkeys=[CreateRegistryKey("Folder", subkeys=tree_subkeys)],
            ),
        ],
        last_written_time=116444736000000000,
    )
    return CreateRegistry(
        (
            "HKEY_LOCAL_MACHINE\\Software",
            [("\\Microsoft\\Windows NT\\CurrentVersion\\Schedule", task_cache_key)],
        )
    )


def CreatePropertyValueKey(name, value_type, data):
    """Creates an USB storage device property value key.

    Args:
      name (str): name of the key.
      value_type (int): property value type.
      data (bytes): property value data.

    Returns:
      dfwinreg.FakeWinRegistryKey: Windows Registry key.
    """
    return CreateRegistryKey(
        name,
        values=[
            CreateBinaryValue("Type", value_type.to_bytes(4, "little")),
            CreateBinaryValue("Data", data),
        ],
    )


def CreateUSBStorageRegistry(
    device_name="Disk&Ven_Vendor&Prod_Product&Rev_1.0", property_value_keys=None
):
    """Creates a Windows Registry with an USB storage device.

    Args:
      device_name (Optional[str]): name of the device key.
      property_value_keys (Optional[list[dfwinreg.FakeWinRegistryKey]]): property
          value keys.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    subkeys = []
    if property_value_keys:
        property_key = CreateRegistryKey("00000064", subkeys=property_value_keys)
        property_set_key = CreateRegistryKey("{set}", subkeys=[property_key])
        subkeys.append(CreateRegistryKey("Properties", subkeys=[property_set_key]))

    instance_key = CreateRegistryKey(
        "SERIAL",
        subkeys=subkeys,
        values=[CreateStringValue("FriendlyName", "USB Drive")],
    )
    device_key = CreateRegistryKey(device_name, subkeys=[instance_key])

    return CreateRegistry(
        (
            "HKEY_LOCAL_MACHINE\\System",
            [("\\CurrentControlSet\\Enum\\USBSTOR", device_key)],
        )
    )


def CreateTimeZonesRegistry(values=None):
    """Creates a Windows Registry with a time zone.

    Args:
      values (Optional[list[dfwinreg.FakeWinRegistryValue]]): values of the time
          zone key, where None represents a TZI value of UTC.

    Returns:
      dfwinreg.WinRegistry: Windows Registry.
    """
    if values is None:
        values = [CreateBinaryValue("TZI", bytes(44))]

    return CreateRegistry(
        (
            "HKEY_LOCAL_MACHINE\\Software",
            [
                (
                    "\\Microsoft\\Windows NT\\CurrentVersion\\Time Zones",
                    CreateRegistryKey("UTC", values=values),
                )
            ],
        )
    )


@contextlib.contextmanager
def UseTimeZoneDefinitionWithoutAlias():
    """Lets the TZI data parser read its definition without the structure aliases.

    Some dtFabric versions refuse the TIME_ZONE_INFORMATION alias of tzi_record,
    since it only differs in case from the name of the format. With such a version
    the parser cannot be created from the definition file of the project.

    Yields:
      None: while the parser reads a copy of the definition without the aliases.
    """
    parser_class = time_zones.TimeZoneInformationDataParser
    # pylint: disable=protected-access
    filename = parser_class._DEFINITION_FILE
    path = os.path.join(parser_class._DEFINITION_FILES_PATH, filename)

    with open(path, "r", encoding="utf-8") as file_object:
        lines = file_object.readlines()

    with tempfile.TemporaryDirectory() as temporary_directory:
        path = os.path.join(temporary_directory, filename)
        with open(path, "w", encoding="utf-8") as file_object:
            file_object.writelines(
                line
                for line in lines
                if not line.startswith("aliases: ['TIME_ZONE_INFORMATION'")
            )

        with ReplaceAttribute(
            parser_class, "_DEFINITION_FILES_PATH", temporary_directory
        ):
            yield
