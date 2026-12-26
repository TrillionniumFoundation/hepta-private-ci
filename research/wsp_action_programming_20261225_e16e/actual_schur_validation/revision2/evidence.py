import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import sys
import sysconfig


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def file_identity(path):
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        while block := stream.read(1048576):
            digest.update(block)
            size += len(block)
    return {"bytes": size, "sha256": digest.hexdigest()}


def check_pin(observed, expected):
    require(all(observed[field] == expected[field] for field in ("bytes", "sha256")), "Artifact identity differs")


def read_bytes(path, expected=None):
    require(path.stat().st_size <= 4194304, "Input exceeds frozen per-file limit")
    payload = path.read_bytes()
    observed = identity(payload)
    if expected is not None:
        check_pin(observed, expected)
    return payload, observed


def read_json(path, expected=None):
    payload, observed = read_bytes(path, expected)
    return json.loads(gzip.decompress(payload) if payload[:2] == b"\x1f\x8b" else payload), observed


def member(root, relative):
    relative_path = Path(relative)
    require(not relative_path.is_absolute() and ".." not in relative_path.parts, "Unsafe member path")
    resolved = (root / relative_path).resolve(strict=True)
    require(resolved.is_relative_to(root.resolve()), "Member escapes declared root")
    return resolved


def code_tree_identity(root):
    digest, file_count, total_bytes = hashlib.sha256(), 0, 0
    for directory, subdirectories, filenames in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if name not in ("site-packages", "dist-packages", "__pycache__"))
        for filename in sorted(filenames):
            if not filename.endswith((".py", ".so")):
                continue
            path = Path(directory) / filename
            pin = file_identity(path)
            digest.update(json.dumps({"file": str(path.relative_to(root)), **pin}, sort_keys=True, separators=(",", ":")).encode() + b"\n")
            file_count += 1
            total_bytes += pin["bytes"]
    return {"files": file_count, "bytes": total_bytes, "ordered_source_identity_sha256": digest.hexdigest()}


def runtime_profile(numpy):
    import threadpoolctl
    pools = threadpoolctl.threadpool_info()
    require(pools and all(pool["num_threads"] == 1 for pool in pools), "Numerical runtime is not single threaded")
    images = {Path(pool["filepath"]).name: file_identity(Path(pool["filepath"])) for pool in pools}
    return {"python_version": list(sys.version_info[:3]), "python_executable": file_identity(Path(sys.executable).resolve()),
            "numpy_version": numpy.__version__, "numpy_core": file_identity(Path(numpy._core._multiarray_umath.__file__)),
            "threadpoolctl_source": file_identity(Path(threadpoolctl.__file__)), "threadpool_images": images,
            "numpy_package_code": code_tree_identity(Path(numpy.__file__).resolve().parent),
            "python_standard_library_code": code_tree_identity(Path(sysconfig.get_path("stdlib"))),
            "threadpool_apis": [{field: pool.get(field) for field in ("user_api", "internal_api", "num_threads", "version", "architecture")} for pool in pools],
            "machine": platform.machine(), "byteorder": sys.byteorder, "pointer_bits": struct.calcsize("P") * 8}


def resolve_descriptor(path, expected):
    descriptor, observed = read_json(path, expected)
    resolved = {name: (path.parent / value).resolve() for name, value in descriptor.items()}
    reference = resolved["reference"]
    if reference.is_file():
        mapping, unused_identity = read_json(reference)
        reference = (reference.parent / mapping["reference"]).resolve()
    resolved["reference"] = reference
    return resolved, observed


def bind_inputs(options, numpy, protocol, source_freeze):
    code = Path(__file__).resolve().parent
    for name, expected in source_freeze["validation_sources"].items():
        read_bytes(code / name, expected)
    require(runtime_profile(numpy) == source_freeze["numerical_runtime"], "Prebound numerical runtime differs")
    descriptor, descriptor_identity = resolve_descriptor(options.inputs, protocol["input_descriptor"])
    for name, expected in protocol["original_code_sources"].items():
        relative_source = Path(name)
        require(not relative_source.is_absolute() and ".." not in relative_source.parts, "Unsafe pinned source path")
        read_bytes(options.code_root / relative_source, expected)
    for name, expected in protocol["reference_protocols"].items():
        read_bytes(descriptor["reference"] / name, expected)
    closure = descriptor["materials"] / "source_closure"
    source_identity, unused_identity = read_json(closure / "SOURCE_IDENTITY.json", protocol["source_identity"])
    require(source_identity["files"] == protocol["original_transitive_files"], "Original source closure changed")
    for name, expected in source_identity["files"].items():
        read_bytes(member(closure, name), expected)
    read_bytes(descriptor["materials"] / "fresh_interfaces_4304.py", protocol["interface_wrapper"])
    model, model_identity = read_json(descriptor["model"], protocol["base_model"])
    originals = {name: read_json(options.source / name, expected)[0] for name, expected in protocol["original_run_documents"].items()}
    for name, expected in protocol["fresh_documents"].items():
        read_bytes(options.fresh / name, expected)
    members, member_identity = read_json(code / "MEMBERS.private.json", protocol["member_manifest"])
    require(len(members["cases"]) == 32 and members["labels"] == protocol["labels"], "Frozen validation family differs")
    probe = originals["PROBE_INTENT.json"]
    require(probe["labels"] == protocol["labels"], "Original six labels differ")
    for planned, original in zip(members["cases"], probe["cases"], strict=True):
        require(all(planned[field] == original[field] for field in ("name", "split", "states", "world", "action")), "Original32-world binding differs")
        for key in ("world", "action"):
            read_bytes(member(options.fresh, planned[key]["file"]), planned[key])
    parent = numpy.asarray(model["network"]["w2"], dtype="<f8")
    require(parent.shape == (4, 48), "Original readout dimensions differ")
    readouts, models = {"original": parent}, {"original": model}
    for selection, specification in protocol["selected_readouts"].items():
        payload, unused_identity = read_bytes(member(options.source, specification["file"]), specification)
        frozen = numpy.frombuffer(payload, dtype="<f8").reshape(4, 48)
        neuron = specification["neuron"]
        retained = [index for index in range(48) if index != neuron]
        rounded_delta = frozen - parent
        compensated = parent + rounded_delta
        require(compensated.tobytes() == frozen.tobytes(), "Original selected readout roundtrip changed")
        removed = parent.copy()
        removed[:, neuron] = 0
        permuted = removed.copy()
        permuted[:, retained] += numpy.roll(rounded_delta[:, retained], 1, axis=1)
        for variant, values in (("compensated", compensated), ("uncompensated", removed), ("permuted", permuted)):
            label = selection + "__" + variant
            copy_model = json.loads(json.dumps(model))
            copy_model["network"]["w2"] = values.tolist()
            check_pin(identity(values.astype("<f8").tobytes()), protocol["parameter_family"][label]["readout"])
            check_pin(identity(json.dumps(copy_model, sort_keys=True).encode()), protocol["parameter_family"][label]["model"])
            require(numpy.all(values[:, neuron] == 0), "Selected outgoing column is not zero")
            readouts[label], models[label] = values, copy_model
    check_pin(identity(parent.tobytes()), protocol["original_readout"])
    return descriptor, originals, members, readouts, models, {"input_descriptor": descriptor_identity, "model": model_identity, "members": member_identity}


class Evidence:
    def __init__(self, root, maximum_bytes):
        self.root, self.maximum_bytes, self.used = root, maximum_bytes, 0

    def save(self, relative, value, binary=False, final=False):
        payload = value if binary else (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        allowance = self.maximum_bytes if final else self.maximum_bytes - 131072
        require(len(payload) <= 4194304 and self.used + len(payload) <= allowance, "Fixed validation output allowance exhausted")
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        directory_descriptor = os.open(path.parent, os.O_RDONLY)
        os.fsync(directory_descriptor)
        os.close(directory_descriptor)
        self.used += len(payload)
        return {"file": relative, **identity(payload)}
