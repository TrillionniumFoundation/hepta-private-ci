"""Bounded exact identity checks, normalization and cache validation only."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def safe_relative(value):
    path = PurePosixPath(value)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in value
            and bool(path.parts), "relative pinned path")
    return path


def read_exact(path, expected, label, maximum=4 * 1024 * 1024):
    path = Path(path)
    require(path.resolve() == path, "no symlink path or ancestor")
    require(type(expected["bytes"]) is int and 0 < expected["bytes"] <= maximum,
            "fixed read byte cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size == expected["bytes"],
                "regular file and exact source size")
        chunks, remaining = [], expected["bytes"] + 1
        while remaining:
            chunk = os.read(fd, min(remaining, 1024 * 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        after = os.fstat(fd)
    finally:
        os.close(fd)
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode)
    require(stamp(before) == stamp(after) and stamp(after) == stamp(path.stat()),
            "file identity changed during exact read")
    digest = hashlib.sha256(raw).hexdigest()
    require(len(raw) == expected["bytes"] and digest == expected["sha256"], "fixed bytes/SHA binding")
    return raw, {"relative_path": label, "bytes": len(raw), "sha256": digest,
                 "mode": stat.S_IMODE(after.st_mode),
                 "version": ":".join(str(v) for v in stamp(after)[:5])}


def inventory(inputs):
    root = Path(inputs["original_root"])
    rows = list(inputs["raw_input_files"]) + list(inputs["evaluations"]) + list(inputs["reconstruction_caches"])
    rows += [inputs[name] for name in ("source_freeze", "artifact_manifest", "normalized_identity_file")]
    rows += [{**row, "relative_path": inputs["original_source_root"] + "/" + row["relative_path"]}
             for row in inputs["source_files"]]
    result = {}
    for row in rows:
        relative = str(safe_relative(row["relative_path"]))
        require(relative not in result, "unique original file inventory")
        _, identity = read_exact(root / relative, row, relative)
        result[relative] = identity
    interpreter = inputs["interpreter"]
    _, identity = read_exact(interpreter["resolved_path"], interpreter,
                             "original_python_interpreter", 16 * 1024 * 1024)
    result["original_python_interpreter"] = identity
    return result


def load_json(root, pin):
    raw, _ = read_exact(Path(root) / safe_relative(pin["relative_path"]), pin, pin["relative_path"])
    return json.loads(raw)


def tensor_identity(torch, value):
    raw = value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
    return {"shape": list(value.shape), "dtype": str(value.dtype), "device": str(value.device),
            "sha256": hashlib.sha256(raw).hexdigest()}


def prepared_targets(torch, inputs):
    root = Path(inputs["original_root"])
    pins = {Path(row["relative_path"]).name: row for row in inputs["raw_input_files"]}
    manifest = load_json(root, pins["INPUT_MANIFEST.json"])
    require(manifest["schema"] == "hepta.global-ndu-development64-inputs.v1"
            and manifest["samples_per_modality_per_split"] == 64
            and manifest["heldout_kind"] == "development_heldout"
            and manifest["validation_test_previously_exposed"] is True
            and manifest["pristine_confirmation"] is False, "original exposed development contract")
    normalized = load_json(root, inputs["normalized_identity_file"])
    require({s: normalized[s] for s in ("validation", "test")} == inputs["normalized_expected"],
            "original normalized metadata binding")
    datasets = {}
    for split in ("validation", "test"):
        payloads = {}
        for name in (f"image.{split}.u8", f"speech.{split}.s16le", f"speech.{split}.valid.u32le"):
            pin = pins[name]
            require(manifest["files"][name] == {k: pin[k] for k in ("bytes", "sha256")},
                    "raw data pin matches original input manifest")
            payloads[name], _ = read_exact(root / pin["relative_path"], pin, pin["relative_path"])
        image = torch.frombuffer(bytearray(payloads[f"image.{split}.u8"]), dtype=torch.uint8)
        image = image.reshape(64, 28, 28).float().div(255).double()
        speech = torch.frombuffer(bytearray(payloads[f"speech.{split}.s16le"]), dtype=torch.int16)
        speech = speech.reshape(64, 4096).float().div(32768).double()
        lengths = torch.tensor(struct.unpack("<64I", payloads[f"speech.{split}.valid.u32le"]), dtype=torch.int64)
        require(bool(((lengths > 0) & (lengths <= 4096)).all()), "valid original lengths")
        mask = torch.arange(4096)[None, :] < lengths[:, None]
        require(bool((speech[~mask] == 0).all()), "original target zero padding")
        irecord = manifest["image"]["split_records"][split]
        srecord = manifest["speech"]["split_records"][split]
        require(irecord["source_rows"] == list(range(64)) and srecord["source_rows"] == list(range(64)),
                "fixed exposed sample row order")
        require(irecord["output"] == f"image.{split}.u8"
                and srecord["pcm_output"] == f"speech.{split}.s16le"
                and srecord["valid_output"] == f"speech.{split}.valid.u32le", "original raw input name mapping")
        require(len(srecord["selected_records"]) == 64, "speech record count")
        for i, row in enumerate(srecord["selected_records"]):
            require(row["source_row"] == i and row["valid_samples"] == int(lengths[i]), "speech mask/row binding")
        actual = {"image.target": tensor_identity(torch, image),
                  "speech.target": tensor_identity(torch, speech),
                  "speech.lengths": tensor_identity(torch, lengths)}
        require(all(actual[k] == normalized[split][k] for k in actual), "original normalized target/length bytes")
        datasets[split] = {"image": image, "speech": speech, "lengths": lengths, "identities": actual}
    return datasets


def load_cache(torch, inputs, pin, targets):
    raw, identity = read_exact(Path(inputs["original_root"]) / safe_relative(pin["relative_path"]),
                               pin, pin["relative_path"])
    cache = torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")
    require(type(cache) is dict and set(cache) == {
        "reconstruction", "per_example_mse", "continuation", "lengths", "rows", "generation"}, "fixed cache keys")
    require(cache["rows"] == pin["expected_rows"] and type(cache["rows"]) is list
            and all(type(i) is int for i in cache["rows"]), "cached row sequence")
    require(cache["generation"] == pin["expected_generation"], "saved generation binding")
    for name, shape in (("reconstruction", pin["expected_shape"]),
                        ("per_example_mse", [64]), ("continuation", [64])):
        value = cache[name]
        require(type(value) is torch.Tensor and value.device.type == "cpu" and value.dtype == torch.float64
                and list(value.shape) == shape and value.requires_grad is False
                and bool(torch.isfinite(value).all()), "finite fixed-shape CPU float64 cache tensor")
    reconstruction = cache["reconstruction"]
    if pin["modality"] == "image":
        require(cache["lengths"] is None and bool(((reconstruction >= 0) & (reconstruction <= 1)).all()),
                "original image support and no image mask")
    else:
        lengths = cache["lengths"]
        require(type(lengths) is torch.Tensor and lengths.dtype == torch.int64
                and lengths.device.type == "cpu" and list(lengths.shape) == [64]
                and torch.equal(lengths, targets["lengths"])
                and bool((reconstruction.abs() <= 1).all()), "original speech support and exact saved mask")
    return cache, identity


def cgroup_observation():
    line = next((s for s in Path("/proc/self/cgroup").read_text().splitlines() if s.startswith("0::")), None)
    require(line is not None, "self cgroup v2 membership")
    path = Path("/sys/fs/cgroup") / line[3:].lstrip("/")
    require(str(os.getpid()) in (path / "cgroup.procs").read_text().split(), "own pid in measured cgroup")
    values = {name: (path / name).read_text().strip()
              for name in ("memory.max", "memory.peak", "memory.events", "cpu.max")}
    require(values["memory.max"].isdigit() and int(values["memory.max"]) <= 2 * 1024 ** 3,
            "at most 2 GiB measured hard memory")
    quota, period = values["cpu.max"].split()
    require(quota != "max" and 0 < int(quota) <= int(period), "at most one CPU measured quota")
    require(len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) >= 15,
            "single CPU affinity and nice at least 15")
    return values


def write_json_new(path, value, cap=8 * 1024 * 1024):
    raw = encode(value)
    require(len(raw) <= cap, "bounded public JSON result")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
