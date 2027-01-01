"""Trusted, whole-pinned torch.save archives -> immutable logical words.

The weights-only loader is not a sandbox for attacker-controlled files. Its process
must have separately admitted CPU/AS limits and the pinned Torch runtime.
"""
from io import BytesIO
from pathlib import Path
import importlib.util
import os
import pickletools
import re
import struct
import sys
import types
import zipfile
from saved_tensor_io import FILE_CAP, identity, read_pinned
from saved_reconstruction_words import TensorWords

GLOBALS = {"torch._utils _rebuild_tensor_v2", "torch DoubleStorage",
           "torch LongStorage", "torch BoolStorage", "collections OrderedDict"}
OPS = {"PROTO", "EMPTY_DICT", "EMPTY_LIST", "EMPTY_TUPLE", "MARK", "STOP",
       "BININT", "BININT1", "BININT2", "LONG1", "LONG4", "BINUNICODE",
       "BINPUT", "LONG_BINPUT", "BINGET", "LONG_BINGET", "GLOBAL", "REDUCE",
       "BINPERSID", "TUPLE", "TUPLE1", "TUPLE2", "TUPLE3", "APPEND", "APPENDS",
       "SETITEM", "SETITEMS", "NEWTRUE", "NEWFALSE", "NONE"}
METADATA = {"data.pkl", "byteorder", "version", ".data/serialization_id",
            ".format_version", ".storage_alignment"}


def inspect_archive(raw, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh archive journal")
    journal.update(status="STARTED", members=[], current_member=None, pickle_prefix=[])
    try:
        if type(raw) is not bytes or not 1 <= len(raw) <= FILE_CAP or not raw.startswith(b"PK\x03\x04"):
            raise ValueError("bounded modern torch.save ZIP")
        journal["input_pin"] = identity(raw)
        tail = raw.rfind(b"PK\x05\x06", max(0, len(raw) - 65557))
        if tail < 0 or tail + 22 != len(raw):
            raise ValueError("ZIP end record without trailing bytes or comment")
        end = struct.unpack_from("<4s4H2IH", raw, tail)
        if end[1] or end[2] or end[-1]:
            raise ValueError("single disk unannotated ZIP")
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if not 4 <= len(entries) <= 64 or archive.comment:
                raise ValueError("bounded archive member count")
            names, root, total, data_pickle, extents = set(), None, 0, None, []
            for index, entry in enumerate(entries):
                row = dict(index=index, name=entry.filename, status="STARTED", bytes_returned=0)
                journal["current_member"] = row
                name = entry.filename
                if (type(name) is not str or len(name) > 160 or not name.isascii()
                        or name in names or "\\" in name or entry.is_dir()):
                    raise ValueError("unique bounded file member name")
                parts = name.split("/")
                if len(parts) < 2 or any(x in ("", ".", "..") for x in parts):
                    raise ValueError("safe single archive root")
                if root is None:
                    root = parts[0]
                if parts[0] != root:
                    raise ValueError("one archive root")
                relative = "/".join(parts[1:])
                if relative not in METADATA and re.fullmatch(r"data/(0|[1-9][0-9]{0,3})", relative) is None:
                    raise ValueError("declared Tensor archive records only")
                if (entry.compress_type != zipfile.ZIP_STORED or entry.flag_bits & 1
                        or entry.file_size != entry.compress_size or not 0 <= entry.file_size <= FILE_CAP):
                    raise ValueError("unencrypted stored bounded archive member")
                total += entry.file_size
                if total > FILE_CAP:
                    raise ValueError("aggregate archive payload cap")
                if not 0 <= entry.header_offset <= len(raw) - 30:
                    raise ValueError("bounded ZIP local header")
                header = struct.unpack_from("<4s5H3I2H", raw, entry.header_offset)
                if header[0] != b"PK\x03\x04" or header[2] & 1 or header[3] != 0:
                    raise ValueError("stored ZIP local header")
                begin = entry.header_offset + 30 + header[-2] + header[-1]
                finish = begin + entry.compress_size
                if finish > archive.start_dir:
                    raise ValueError("member does not overlap central directory")
                local_name = raw[entry.header_offset + 30:entry.header_offset + 30 + header[-2]]
                if local_name != name.encode("ascii"):
                    raise ValueError("local and central member name equality")
                extents.append((entry.header_offset, finish))
                pieces = []
                row["returned_prefix"] = pieces
                with archive.open(entry, "r") as stream:
                    while True:
                        piece = stream.read(65536)
                        if not piece:
                            break
                        pieces.append(piece)
                        row["bytes_returned"] += len(piece)
                        if row["bytes_returned"] > entry.file_size:
                            raise ValueError("archive member exceeded declared size")
                payload = b"".join(pieces)
                if len(payload) != entry.file_size:
                    raise ValueError("complete archive member bytes")
                row["pin"] = identity(payload)
                if relative == "data.pkl":
                    if not 1 <= len(payload) <= 262144:
                        raise ValueError("bounded Tensor pickle metadata")
                    data_pickle = payload
                elif relative == "byteorder":
                    if payload != b"little":
                        raise ValueError("original little endian Tensor words")
                elif relative in METADATA and (not 1 <= len(payload) <= 128
                                               or not payload.strip().isdigit()):
                    raise ValueError("bounded numeric archive metadata")
                names.add(name)
                row.pop("returned_prefix")
                row.update(status="COMPLETE", relative=relative)
                journal["members"].append(row)
            if not {root + "/" + x for x in ("data.pkl", "byteorder", "version")} <= names:
                raise ValueError("required Tensor archive records")
            storage_count = sum(x["relative"].startswith("data/") for x in journal["members"])
            if not 1 <= storage_count <= 32:
                raise ValueError("bounded Tensor storage count")
            extents.sort()
            if any(left[1] > right[0] for left, right in zip(extents, extents[1:])):
                raise ValueError("nonoverlapping local archive records")
            journal.update(aggregate_payload_bytes=total, storage_count=storage_count,
                           current_member=None, current_pickle_operation=None)
            stopped = False
            for index, (operation, argument, position) in enumerate(pickletools.genops(data_pickle)):
                row = dict(index=index, position=position, opcode=operation.name)
                journal["current_pickle_operation"] = row
                if index > 50000 or operation.name not in OPS:
                    raise ValueError("bounded declared pickle opcode")
                if index == 0 and (operation.name != "PROTO" or argument != 2):
                    raise ValueError("original pickle protocol two")
                if operation.name == "GLOBAL":
                    row["global"] = argument
                    if argument not in GLOBALS:
                        raise ValueError("declared plain Tensor reconstruction globals")
                if operation.name == "BINUNICODE" and (type(argument) is not str or len(argument) > 4096):
                    raise ValueError("bounded pickle string")
                if operation.name in ("LONG1", "LONG4") and abs(argument).bit_length() > 64:
                    raise ValueError("bounded pickle integer metadata")
                if operation.name == "STOP":
                    stopped = position + 1 == len(data_pickle)
                journal["pickle_prefix"].append(row)
            if not stopped:
                raise ValueError("complete single pickle record")
        journal.update(status="COMPLETE", current_pickle_operation=None)
        return journal["input_pin"]
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise


DEFAULT_REGISTRY_SOURCES = {
    "__init__.py": (102969, "3caf7f40140ede2465bde40b9003af10cbbc8f7bcf436fa1de026471daa1b288"),
    "serialization.py": (85086, "7fe6755ba65409b510e75e0435a33f444c893a82ea817ff618a5be5943298a3c"),
    "_weights_only_unpickler.py": (22378, "76b2eafeda2078538987d5cf18e99d6371b2f747eb4f059a513fcf0ef81cf10e"),
    "nested/__init__.py": (22077, "edb10fc1d29928572fcf636df878d0c749c2273895f3f2cac293f7dcf63110b5"),
    "nested/_internal/nested_tensor.py": (25064, "3e3dce2199718d3ef034c05e38ad86db9a774b7d6f20b2b743ffbb098647e3d2"),
}


def _default_globals(torch, journal):
    """Allow the two observed package defaults by object identity, never by name."""
    journal.update(status="STARTED", observed=[], registry_mutation_calls=0)
    try:
        items = torch.serialization.get_safe_globals()
        if type(items) is not list:
            raise ValueError("runtime safe-global list")
        describe = lambda x: dict(type=type(x).__module__ + "." + type(x).__qualname__,
                                  module=getattr(x, "__module__", None), qualname=getattr(x, "__qualname__", None))
        for index, item in enumerate(items):
            journal["observed"].append(dict(index=index, **describe(item)))
        module = sys.modules.get("torch.nested._internal.nested_tensor")
        if type(module) is not types.ModuleType:
            raise ValueError("already imported canonical nested Tensor module")
        expected = (module.NestedTensor, module._rebuild_njt)
        journal["expected_exports"] = [describe(x) for x in expected]
        if (len(items) != 2 or expected[0] is expected[1]
                or not all(any(item is export for export in expected) for item in items)
                or not all(any(export is item for item in items) for export in expected)):
            raise ValueError("exact package-default globals; caller additions forbidden")
        journal.update(status="COMPLETE", exact_identity_set=True)
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise


def torch_runtime(expected_version="2.9.1+cpu", journal=None):
    if journal is None:
        journal = {}
    if type(journal) is not dict or journal:
        raise ValueError("fresh runtime admission journal")
    journal.update(status="STARTED", sources_before={}, sources_after={}, globals={}, secondary_errors=[])
    package, primary, torch = None, None, None
    try:
        if sys.byteorder != "little":
            raise ValueError("fixed little endian host")
        if any(os.environ.get(k) not in (None, "", "0") for k in
               ("TORCH_FORCE_WEIGHTS_ONLY_LOAD", "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD")):
            raise ValueError("explicit unchanged weights-only environment")
        journal["existing_runtime"] = {name: name in sys.modules for name in ("torch", "numpy")}
        specification = importlib.util.find_spec("torch")
        if specification is None or specification.origin is None:
            raise ValueError("installed Torch source location")
        package = Path(specification.origin).parent
        for name, (size, sha256) in DEFAULT_REGISTRY_SOURCES.items():
            row = {}
            journal["sources_before"][name] = row
            read_pinned(package / name, dict(bytes=size, sha256=sha256), row, private=False)
        import torch
        import numpy
        if str(torch.__version__) != expected_version or numpy.__version__ != "2.3.5":
            raise ValueError("bound Torch and NumPy versions")
        for module_name, relative in (("torch", "__init__.py"), ("torch.serialization", "serialization.py"),
                ("torch._weights_only_unpickler", "_weights_only_unpickler.py"),
                ("torch.nested", "nested/__init__.py"),
                ("torch.nested._internal.nested_tensor", "nested/_internal/nested_tensor.py")):
            module = sys.modules.get(module_name)
            if type(module) is not types.ModuleType or Path(module.__file__) != package / relative:
                raise ValueError("loaded default-global module is the pinned source")
        _default_globals(torch, journal["globals"])
    except BaseException as error:
        primary = error
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
    finally:
        if package is not None:
            for name, (size, sha256) in DEFAULT_REGISTRY_SOURCES.items():
                row = {}
                journal["sources_after"][name] = row
                try:
                    read_pinned(package / name, dict(bytes=size, sha256=sha256), row, private=False)
                except BaseException as error:
                    if primary is None:
                        primary = error
                        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
                    else:
                        journal["secondary_errors"].append(dict(scope=name, type=type(error).__name__, message=str(error)))
    if primary is not None:
        raise primary
    journal["status"] = "COMPLETE"
    return torch


def _plain_metadata(value, depth=0):
    if depth > 6:
        raise ValueError("bounded plain Tensor metadata depth")
    if value is None or type(value) is bool:
        return value
    if type(value) is int and abs(value).bit_length() <= 32:
        return value
    if type(value) is str and len(value) <= 4096:
        return value
    if type(value) is list and len(value) <= 64:
        return [_plain_metadata(x, depth + 1) for x in value]
    if type(value) is dict and len(value) <= 32 and all(type(k) is str and len(k) <= 128 for k in value):
        return {k: _plain_metadata(v, depth + 1) for k, v in value.items()}
    raise ValueError("plain bounded Tensor metadata only")


def _words(torch, value, shape, dtype, origin, journal):
    journal.update(status="STARTED", origin=origin)
    if (type(value) is not torch.Tensor or tuple(value.shape) != shape
            or str(value.dtype) != dtype or str(value.device) != "cpu"
            or value.layout is not torch.strided or value.requires_grad
            or value.is_conj() or value.is_neg()):
        raise ValueError("plain CPU saved Tensor signature")
    count = value.numel()
    logical_bytes = count * value.element_size()
    journal.update(shape=list(value.shape), dtype=str(value.dtype), device=str(value.device),
                   stride=list(value.stride()), storage_offset=value.storage_offset(),
                   storage_bytes=value.untyped_storage().nbytes(), logical_bytes=logical_bytes)
    if logical_bytes > FILE_CAP or value.untyped_storage().nbytes() > FILE_CAP:
        raise ValueError("bounded Tensor logical and storage bytes")
    contiguous = value.detach().contiguous()
    journal["explicit_contiguous_copy_bytes"] = 0 if value.is_contiguous() else logical_bytes
    raw = contiguous.reshape(-1).view(torch.uint8).numpy().tobytes()
    journal["returned_raw"] = raw
    if len(raw) != logical_bytes:
        raise ValueError("complete logical Tensor words")
    result = TensorWords(shape, dtype, "cpu", raw, origin)
    journal.update(status="COMPLETE", identity=result.identity(), word_copy_bytes=len(raw))
    journal.pop("returned_raw")
    return result


def load_words(raw, role, kind, origin, journal, torch):
    if type(journal) is not dict or journal:
        raise ValueError("fresh Tensor load journal")
    journal.update(status="STARTED", archive={}, load_entered=False, load_returned=False,
                   tensors={}, current_field=None, forward_calls=0)
    try:
        if role not in ("input", "initial", "final") or kind not in ("image", "speech"):
            raise ValueError("fixed saved Tensor role")
        inspect_archive(raw, journal["archive"])

        def cpu_storage(storage, location):
            if location != "cpu":
                raise ValueError("original CPU storage required without remapping")
            return storage

        journal["load_entered"] = True
        obj = torch.load(BytesIO(raw), weights_only=True, map_location=cpu_storage, mmap=False)
        journal["load_returned"] = True
        fields = ({"target", "mask", "lengths", "rows", "normalized_inputs", "generation"}
                  if role == "input" else
                  {"reconstruction", "per_example_mse", "continuation", "lengths", "rows", "generation"})
        if type(obj) is not dict or set(obj) != fields:
            raise ValueError("exact saved Tensor dictionary fields")
        if (type(obj["generation"]) is not str or re.fullmatch("[0-9a-f]{64}", obj["generation"]) is None
                or type(obj["rows"]) is not list or obj["rows"] != list(range(64))
                or any(type(x) is not int for x in obj["rows"])):
            raise ValueError("frozen generation and heldout row order")
        shape = (64, 28, 28) if kind == "image" else (64, 4096)
        specs = [("target", shape, "torch.float64"), ("mask", shape, "torch.bool")] if role == "input" else [
            ("reconstruction", shape, "torch.float64"), ("per_example_mse", (64,), "torch.float64"),
            ("continuation", (64,), "torch.float64")]
        result = dict(rows=list(obj["rows"]), generation=obj["generation"])
        if kind == "speech":
            specs.append(("lengths", (64,), "torch.int64"))
        elif obj["lengths"] is not None:
            raise ValueError("image None lengths")
        else:
            result["lengths"] = None
        for name, shape, dtype in specs:
            journal["current_field"] = name
            child = {}
            journal["tensors"][name] = child
            result[name] = _words(torch, obj[name], shape, dtype, origin + ":" + name, child)
        if role == "input":
            # The binding layer validates this small plain metadata tree against the pinned JSON.
            result["normalized_inputs"] = _plain_metadata(obj["normalized_inputs"])
        journal.update(status="COMPLETE", current_field=None,
                       result_keys=sorted(result), partial_loader_internal_state_observable=False)
        return result
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
