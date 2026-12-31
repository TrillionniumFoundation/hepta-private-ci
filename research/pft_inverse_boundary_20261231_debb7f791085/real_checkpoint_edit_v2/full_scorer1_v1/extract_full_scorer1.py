"""Bounded read-only safetensors projection; standard library only, no model."""
import os, resource, signal, time
START, CPU_START = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
signal.alarm(120)
os.umask(0o077)
import argparse, hashlib, io, json, math, stat, struct, sys, zipfile
from pathlib import Path
MIB = 1024**2
BASE_ID = "24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7"
MODEL_SHA256 = "9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204"
MODEL_BYTES = 643835514
MANIFEST_SHA256 = "3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701"
HEADER_SHA256 = "22ab94329063133fdd2944997b906bb6076d2cfd3e43eb05d7ea92187e9c3984"
SELECTED = {
    "scorer.1.weight": {"shape": [768, 768], "dtype": "F16", "data_offsets": [642632208, 643811856]},
    "scorer.1.bias": {"shape": [768], "dtype": "F16", "data_offsets": [642630672, 642632208]},
}
def canonical(v): return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
def digest(raw): return hashlib.sha256(raw).hexdigest()
def identity(st): return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
def parse(raw):
    def unique(items):
        answer = {}
        for key, value in items:
            if key in answer: raise ValueError("DUPLICATE_JSON_KEY")
            answer[key] = value
        return answer
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))
def regular(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path: raise ValueError("NONSYMLINK_PATH_REQUIRED")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode):
        os.close(fd); raise ValueError("REGULAR_FILE_REQUIRED")
    return os.fdopen(fd, "rb"), st
def small_read(path, expected, maximum=MIB):
    stream, st = regular(path)
    with stream:
        if st.st_size > maximum: raise ValueError("SMALL_FILE_BOUND")
        raw = stream.read(maximum+1); after = os.fstat(stream.fileno())
    if identity(st) != identity(after) or identity(Path(path).stat()) != identity(st): raise ValueError("INPUT_CHANGED")
    if len(raw) != st.st_size or digest(raw) != expected: raise ValueError("SMALL_FILE_HASH_OR_SIZE")
    return raw
def widen_f16(raw):
    """All finite binary16 values are represented exactly in binary32."""
    if len(raw) % 2: raise ValueError("ODD_F16_PAYLOAD")
    result = bytearray()
    for offset in range(0, len(raw), 8192):
        part = raw[offset:offset+8192]
        values = struct.unpack("<"+str(len(part)//2)+"e", part)
        if not all(map(math.isfinite, values)): raise ValueError("NONFINITE_SOURCE_TENSOR")
        result.extend(struct.pack("<"+str(len(values))+"f", *values))
    return bytes(result)
def npy(raw, shape, descriptor):
    if math.prod(shape)*{"<f4": 4, "|u1": 1}[descriptor] != len(raw): raise ValueError("NPY_SIZE")
    header = repr({"descr": descriptor, "fortran_order": False, "shape": tuple(shape)}).encode("ascii")
    header += b" "*((-(10+len(header)+1)) % 64)+b"\n"
    if len(header) >= 65536: raise ValueError("NPY_HEADER_BOUND")
    return b"\x93NUMPY\x01\x00"+struct.pack("<H", len(header))+header+raw
def write_new(path, raw):
    if len(raw) > 4*MIB: raise ValueError("OUTPUT_FILE_BOUND")
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw): raise OSError("SHORT_OUTPUT_WRITE")
def check_header(header, payload_bytes):
    if type(header) is not dict or not 1 <= len(header) <= 1024: raise ValueError("HEADER_ENTRY_BOUND")
    intervals = []
    for name, spec in header.items():
        if name == "__metadata__":
            if type(spec) is not dict or any(type(k) is not str or type(v) is not str for k,v in spec.items()): raise ValueError("METADATA_TYPE")
            continue
        if type(name) is not str or type(spec) is not dict or set(spec) != {"dtype", "shape", "data_offsets"}: raise ValueError("TENSOR_SCHEMA")
        shape, offsets = spec["shape"], spec["data_offsets"]
        if (type(shape) is not list or len(shape) > 8 or any(type(v) is not int or v < 0 for v in shape)
            or type(offsets) is not list or len(offsets) != 2 or any(type(v) is not int for v in offsets)
            or spec["dtype"] not in {"F16", "F32"}): raise ValueError("TENSOR_DIMENSION_OR_DTYPE")
        start, end = offsets
        if not 0 <= start <= end <= payload_bytes: raise ValueError("TENSOR_OFFSETS")
        if end-start != math.prod(shape)*{"F16": 2, "F32": 4}[spec["dtype"]]: raise ValueError("TENSOR_SIZE")
        intervals.append((start, end, name))
    last = 0
    for start, end, _ in sorted(intervals):
        if start != last: raise ValueError("TENSOR_LAYOUT_GAP_OR_OVERLAP")
        last = end
    if last != payload_bytes or len(intervals) != 170: raise ValueError("INCOMPLETE_TENSOR_LAYOUT")
    for name, expected in SELECTED.items():
        if header.get(name) != expected: raise ValueError("SELECTED_TENSOR_DIFFERS:"+name)
    return len(intervals)

def execute(plan, plan_sha256):
    source_raw = small_read(Path(__file__).absolute(), plan["extractor_sha256"], 128*1024)
    manifest_raw = small_read(plan["base_manifest_path"], MANIFEST_SHA256, 65536)
    manifest = parse(manifest_raw)
    if digest(canonical(manifest)) != BASE_ID: raise ValueError("BASE_MANIFEST_IDENTITY")
    pin = manifest["files"]["model.safetensors"]
    if pin["sha256"] != MODEL_SHA256 or pin["size"] != MODEL_BYTES: raise ValueError("MODEL_PIN")
    model_path = Path(plan["base_directory"])/"model.safetensors"
    if str(model_path) != plan["model_path"]: raise ValueError("MODEL_PATH_BINDING")
    stream, st = regular(model_path)
    if st.st_size != MODEL_BYTES or identity(st) != plan["expected_model_version"]:
        stream.close(); raise ValueError("MODEL_VERSION_OR_SIZE_DIFFERS")
    tensors = {}
    with stream:
        hasher, read_bytes = hashlib.sha256(), 0
        while True:
            chunk = stream.read(MIB)
            if not chunk: break
            hasher.update(chunk); read_bytes += len(chunk)
        if hasher.hexdigest() != MODEL_SHA256 or read_bytes != MODEL_BYTES: raise ValueError("COMPLETE_MODEL_HASH_DIFFERS")
        stream.seek(0); header_bytes = struct.unpack("<Q", stream.read(8))[0]
        if not 0 < header_bytes <= 65536: raise ValueError("HEADER_LENGTH_BOUND")
        header_raw = stream.read(header_bytes)
        if len(header_raw) != header_bytes or digest(header_raw) != HEADER_SHA256: raise ValueError("HEADER_HASH_DIFFERS")
        tensor_count = check_header(parse(header_raw), MODEL_BYTES-8-header_bytes)
        for name, spec in SELECTED.items():
            start, end = spec["data_offsets"]; stream.seek(8+header_bytes+start)
            raw = stream.read(end-start)
            if len(raw) != end-start: raise ValueError("SHORT_SELECTED_TENSOR")
            wide = widen_f16(raw)
            tensors[name] = {"raw": raw, "f32": wide, "source": {"name": name, **spec,
                "absolute_offsets": [8+header_bytes+start, 8+header_bytes+end],
                "source_bytes": len(raw), "source_sha256": digest(raw),
                "float32_bytes": len(wide), "float32_sha256": digest(wide)}}
        if identity(os.fstat(stream.fileno())) != identity(st) or identity(model_path.stat()) != identity(st): raise ValueError("MODEL_CHANGED")
    if len(list(Path("/proc/self/task").iterdir())) != 1: raise ValueError("THREAD_COUNT_DIFFERS")
    output, task_root = Path(plan["output_directory"]), Path(plan["task_root"])
    if task_root.resolve(strict=True) != task_root or output.parent != task_root or output.name != "full-scorer1-v1": raise ValueError("TASK_OUTPUT_PATH")
    if output.resolve().is_relative_to(Path(plan["base_directory"]).resolve()): raise ValueError("OUTPUT_INSIDE_BASE")
    output.mkdir(mode=0o700, exist_ok=False)
    binding = {"schema": "pft.full-scorer1-base-projection.v1", "base_canonical_identity": BASE_ID,
        "base_manifest_sha256": MANIFEST_SHA256, "model_sha256": MODEL_SHA256,
        "model_bytes": MODEL_BYTES, "model_version": identity(st), "model_path": str(model_path),
        "whole_model_file_hashed": True, "all_other_snapshot_files_rehashed": False,
        "header_sha256": HEADER_SHA256, "header_bytes": header_bytes, "tensor_count": tensor_count,
        "tensors": {name: value["source"] for name,value in tensors.items()},
        "widening": "finite binary16 to binary32, exact; no weight arithmetic or network evaluation",
        "source_sha256": digest(source_raw), "plan_sha256": plan_sha256,
        "existing_feature_source": plan["existing_feature_source"],
        "deployment_source_review": plan["deployment_source_review"],
        "bias_edit_authorized": False, "new_profile_qualified": False,
        "torch_imported": "torch" in sys.modules, "numpy_imported": "numpy" in sys.modules,
        "model_loads": 0, "head_forwards": 0, "encoder_forwards": 0, "production_mutated": False}
    binding_raw = canonical(binding); archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as writer:
        for name in SELECTED:
            key = "base_scorer1_"+name.rsplit(".", 1)[1]
            writer.writestr(key+".npy", npy(tensors[name]["f32"], SELECTED[name]["shape"], "<f4"))
        writer.writestr("binding_json.npy", npy(binding_raw, [len(binding_raw)], "|u1"))
    artifact = archive.getvalue()
    write_new(output/"full_scorer1_base.private.npz", artifact)
    write_new(output/"source_header.private.json", header_raw)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    binding.update(status="READONLY_TENSOR_PROJECTION_COMPLETED",
        artifact={"name": "full_scorer1_base.private.npz", "bytes": len(artifact), "sha256": digest(artifact)},
        limits={"address_space_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
            "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)), "wall_seconds": 120,
            "threads": len(list(Path("/proc/self/task").iterdir())), "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0)},
        cost={"wall_seconds": time.monotonic()-START, "cpu_seconds": time.process_time()-CPU_START,
            "peak_rss_bytes": usage.ru_maxrss*1024, "full_model_hash_bytes": read_bytes,
            "tensor_payload_bytes": sum(len(x["raw"]) for x in tensors.values())})
    write_new(output/"projection_receipt.private.json", canonical(binding)+b"\n")
    print(json.dumps({"status": binding["status"], "artifact": binding["artifact"], "cost": binding["cost"],
        "limits": binding["limits"], "torch_imported": binding["torch_imported"],
        "numpy_imported": binding["numpy_imported"], "model_loads": 0, "head_forwards": 0,
        "encoder_forwards": 0, "output_directory": str(output)}, sort_keys=True))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--plan", required=True); parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    try:
        raw = small_read(args.plan, args.plan_sha256, 65536)
        execute(parse(raw), digest(raw))
    except BaseException as error:
        print(json.dumps({"status": "READONLY_PROJECTION_FAILED", "error_type": type(error).__name__,
            "message": str(error)[:1024], "model_loads": 0, "head_forwards": 0, "encoder_forwards": 0}, sort_keys=True), file=sys.stderr)
        raise
