"""Pinned CPU environment and byte admission for the new-content experiment."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import resource
import sys
import time


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while block := handle.read(1048576):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def checked(path, digest):
    if sha(path) != digest:
        raise AssertionError("Pinned file changed: " + str(path))
    return Path(path)


def git_blob(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def finite(value, shape):
    import torch
    if (not isinstance(value, torch.Tensor) or value.dtype != torch.float32
            or value.device.type != "cpu" or tuple(value.shape) != shape
            or not torch.isfinite(value).all()):
        raise AssertionError("Finite original CPU float32 geometry required")


def verify_sources(ctx):
    for name, digest in ctx["protocol"]["source_git_blobs"].items():
        if git_blob(ctx["here"] / name) != digest:
            raise AssertionError("Frozen new source changed: " + name)
    for name, digest in ctx["pp"]["new_sources"].items():
        checked(ctx["prefix"] / "sources" / name, digest)
    for name, digest in ctx["pp"]["cached_sources"].items():
        checked(ctx["asset"] / name, digest)
    for name, digest in ctx["protocol"]["finish_source_git_blobs"].items():
        if git_blob(ctx["finish"] / "sources" / name) != digest:
            raise AssertionError("Original FINISH source changed: " + name)
    for row in ctx["admission"]["source_files"]:
        checked(row["path"], row["sha256"])
    for name, digest in ctx["pp"]["original_files"].items():
        checked(ctx["original"] / name, digest)
    for name, digest in ctx["protocol"]["acquisition_files"].items():
        checked(ctx["images"] / name, digest)


def prepare(args, here):
    p = read_json(here / "PROTOCOL.json")
    asset, prefix, finish, images = (getattr(args, name).resolve()
                                     for name in ("asset_root", "prefix_root", "finish_root", "images_root"))
    pp = read_json(checked(prefix / "sources/PROTOCOL.json", p["prefix_protocol_sha256"]))
    admission = read_json(checked(asset / pp["original_admission_relative_path"],
                                  pp["original_admission_sha256"]))
    ctx = {"protocol": p, "pp": pp, "asset": asset, "prefix": prefix,
           "finish": finish, "images": images, "here": here, "admission": admission,
           "original": Path(admission["scientific_output"])}
    verify_sources(ctx)
    acquisition = read_json(images / "ACQUISITION.json")
    if (not acquisition["complete"] or acquisition["errors"]
            or acquisition["old_content_byte_collisions"] != 0
            or acquisition["new_rgb_unique"] != 8 or acquisition["new_preprocessed_unique"] != 8):
        raise AssertionError("All frozen new content must have passed admission")
    versions = {name: importlib.metadata.version(name) for name in pp["packages"]}
    if (sys.platform != "linux" or platform.python_version() != "3.12.3"
            or Path(sys.prefix).resolve() != (asset / "venv").resolve()
            or versions != pp["packages"] or versions != admission["package_versions"]
            or versions != p["runtime"]["packages"]):
        raise AssertionError("Exact original CPU venv and package versions required")
    import numpy as np
    import torch
    sys.path.insert(0, str(asset / "sources"))
    sys.path.insert(0, str(prefix / "sources"))
    sys.path.insert(0, str(finish / "sources"))
    import quality_components as Q
    import quality_precision as P
    sys.path.insert(0, str(here))
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    precision = P.configure(torch, "cpu_reference")
    if precision != admission["precision_profile"] or admission["route"] != "cpu_reference":
        raise AssertionError("Exact original CPU precision required")
    ctx.update(np=np, torch=torch, Q=Q, P=P, versions=versions,
               precision=precision, acquisition=acquisition)
    return ctx


def new_output(args, forbidden):
    output = args.output.resolve()
    if any(output.is_relative_to(root) for root in forbidden):
        raise ValueError("Old inputs and earlier phase outputs must remain read only")
    output.mkdir(parents=True, exist_ok=False)
    return output


def guard(ctx, started, seconds):
    if (time.perf_counter() - started > seconds
            or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > 4294967296):
        raise RuntimeError("Frozen source time/memory limit exceeded")
    if ctx["P"].check(ctx["torch"], "cpu_reference") != ctx["precision"]:
        raise RuntimeError("Original precision changed")


def save_npz(ctx, path, arrays):
    if sum(value.nbytes for value in arrays.values()) > 67108864:
        raise ValueError("Finite numerical archive bound exceeded")
    with Path(path).open("xb") as stream:
        ctx["np"].savez_compressed(stream, **arrays)


def publish(output, result, started, deadline):
    write_json(output / "RESULT.json", result)
    files = [{"path": str(path.relative_to(output)), "bytes": path.stat().st_size,
              "sha256": sha(path)} for path in sorted(output.rglob("*"))
             if path.is_file() and path.name != "artifact-manifest.json"]
    write_json(output / "artifact-manifest.json", {"complete": result["complete"], "files": files})
    if time.perf_counter() - started > deadline and result["complete"]:
        result["complete"] = False
        result["failures"].append("Final result publication exceeded the source deadline")
        write_json(output / "RESULT.json", result)
        for row in files:
            if row["path"] == "RESULT.json":
                row.update(bytes=(output / "RESULT.json").stat().st_size, sha256=sha(output / "RESULT.json"))
        write_json(output / "artifact-manifest.json", {"complete": False, "files": files})


def common_args(parser):
    for name in ("asset-root", "prefix-root", "finish-root", "images-root", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
