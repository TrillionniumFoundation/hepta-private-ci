"""Admit exact manifest artifacts before the explicit native proposal route."""

import ctypes
import hashlib
import json
import platform
from pathlib import Path

from ._manifest_encoding_checks import NativeManifestError
from ._manifest_wire import OUTPUT_CAPACITY, encode_manifest

MODULE = "external_system_manifest_encoding"
SYMBOL = "codex_hia_" + MODULE
SELECTION_SCHEMA = "codex.hia.external-system-manifest-encoding.selection.v1"


def _identity(raw):
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(
            b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
        ).hexdigest(),
    }


class _Library:
    def __init__(self, package):
        self._inputs = {}
        try:
            root = Path(__file__).resolve().parents[4]
            selection_path = root / "hia" / (MODULE + ".selection.json")
            selection = json.loads(self._capture(selection_path))
            if (
                selection.get("schema") != SELECTION_SCHEMA
                or selection.get("module") != MODULE
                or selection.get("status") != "selected-exact-native-artifacts"
                or selection.get("entry_profile") != "borrowed-buffers-u32-v1"
                or selection.get("symbol") != SYMBOL
                or selection.get("target") != "x86_64-unknown-linux-gnu"
                or platform.system() != "Linux"
                or platform.machine() not in ("x86_64", "AMD64")
                or ctypes.sizeof(ctypes.c_void_p) != 8
            ):
                raise NativeManifestError("native manifest selection pending or invalid")
            if selection["source"]["path"] != "hia/" + MODULE + ".hepta":
                raise NativeManifestError("native manifest source path")
            if selection["toolchain"]["path"] != "hia/toolchain.json":
                raise NativeManifestError("native manifest toolchain path")
            source = self._bound(root, selection["source"])
            lock = json.loads(self._bound(root, selection["toolchain"]))
            if (
                lock["target"] != selection["target"]
                or MODULE not in lock["modules"]
                or lock["revision"] != selection["compiler_revision"]
                or lock["bootstrap_sha256"] != selection["compiler_sha256"]
                or _identity(source)["sha256"] != selection["source"]["sha256"]
            ):
                raise NativeManifestError("native manifest compiler/source selection")
            package = Path(package).resolve(strict=True)
            if selection["object"]["path"] != MODULE + ".namespaced.o":
                raise NativeManifestError("native manifest object path")
            if selection["library"]["path"] != "lib" + SYMBOL + ".so":
                raise NativeManifestError("native manifest library path")
            self._bound(package, selection["object"])
            self._bound(package, selection["library"])
            self.recheck()
            self._library = ctypes.CDLL(str(package / selection["library"]["path"]))
            self._function = getattr(self._library, SYMBOL)
            self._function.argtypes = [
                ctypes.c_void_p, ctypes.c_size_t,
                ctypes.c_void_p, ctypes.c_size_t,
                ctypes.c_void_p, ctypes.c_size_t,
            ]
            # The borrowed-buffer entry must zero-extend its u32 status.
            self._function.restype = ctypes.c_uint64
            self.recheck()
        except NativeManifestError:
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise NativeManifestError("native manifest artifact admission") from error

    def _capture(self, path):
        path = path.resolve(strict=True)
        raw = path.read_bytes()
        identity = _identity(raw)
        previous = self._inputs.setdefault(path, identity)
        if previous != identity:
            raise NativeManifestError("native manifest input changed")
        return raw

    def _bound(self, root, binding):
        relative = Path(binding["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise NativeManifestError("native manifest relative path")
        raw = self._capture(root / relative)
        if _identity(raw) != {key: binding[key] for key in ("bytes", "sha256", "git_blob")}:
            raise NativeManifestError("native manifest artifact identity")
        return raw

    def recheck(self):
        try:
            for path, expected in self._inputs.items():
                if _identity(path.read_bytes()) != expected:
                    raise NativeManifestError("native manifest input changed")
        except OSError as error:
            raise NativeManifestError("native manifest input unavailable") from error

    def invoke(self, source):
        guard = b"\xa5" * 16
        source_raw = guard + source + guard
        source_buffer = ctypes.create_string_buffer(source_raw, len(source_raw))
        output_raw = b"\xa5" * (OUTPUT_CAPACITY + 32)
        output_buffer = ctypes.create_string_buffer(output_raw, len(output_raw))
        workspace_raw = b"\xa5" * 32
        workspace = ctypes.create_string_buffer(workspace_raw, len(workspace_raw))
        result = self._function(
            ctypes.byref(source_buffer, 16), len(source),
            ctypes.byref(output_buffer, 16), OUTPUT_CAPACITY,
            ctypes.byref(workspace, 16), 0,
        )
        if source_buffer.raw != source_raw or workspace.raw != workspace_raw:
            raise NativeManifestError("native manifest input/workspace mutation")
        output = output_buffer.raw
        if result in (0xFFFFFFFF, 0xFFFFFFFE):
            if output != output_raw:
                raise NativeManifestError("native manifest failure wrote output")
            raise NativeManifestError("native manifest frame rejected")
        if result > OUTPUT_CAPACITY or result < 320:
            raise NativeManifestError("native manifest return extent")
        if output[:16] != guard or output[16 + result:] != output_raw[16 + result:]:
            raise NativeManifestError("native manifest output tail mutation")
        return output[16:16 + result]


def manifest_encoder(package):
    """Create a lazy private owner; invalid proposals retain original rejection."""
    library = None

    def encode(value):
        nonlocal library
        if library is None:
            library = _Library(package)
        try:
            library.recheck()
            return encode_manifest(value, library.invoke)
        except NativeManifestError:
            raise
        except (OSError, ValueError, TypeError, AttributeError) as error:
            raise NativeManifestError("native manifest boundary") from error
        finally:
            library.recheck()

    return encode

