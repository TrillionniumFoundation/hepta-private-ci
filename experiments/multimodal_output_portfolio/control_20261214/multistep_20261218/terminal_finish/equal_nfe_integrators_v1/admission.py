"""Exact old-runtime admission; generation receives contexts/noise, never targets."""
import gc
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import sys


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block := stream.read(1048576):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def checked(path, expected):
    if sha(path) != expected:
        raise AssertionError("Frozen file identity differs: " + str(path))


def verify_git_sources(directory, expected):
    for name, digest in expected.items():
        data = (Path(directory) / name).read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if actual != digest:
            raise AssertionError("Frozen source Git identity differs: " + name)


def verify_inputs(ctx):
    for name, digest in ctx["prefix_protocol"]["original_files"].items():
        checked(ctx["original"] / name, digest)
    for name, digest in ctx["protocol"]["prefix_files"].items():
        checked(ctx["prefix"] / name, digest)
    for name, digest in ctx["protocol"]["finish_files"].items():
        checked(ctx["finish"] / name, digest)
    verify_git_sources(ctx["here"], ctx["protocol"]["source_git_blobs"])
    verify_git_sources(ctx["finish"] / "sources", ctx["protocol"]["legacy_source_git_blobs"])


def prepare(asset, prefix, finish, here):
    protocol = read_json(here / "PROTOCOL.json")
    verify_git_sources(here, protocol["source_git_blobs"])
    verify_git_sources(finish / "sources", protocol["legacy_source_git_blobs"])
    pp_path = prefix / "sources/PROTOCOL.json"
    checked(pp_path, protocol["prefix_protocol_sha256"])
    pp = read_json(pp_path)
    for name, digest in pp["new_sources"].items():
        checked(prefix / "sources" / name, digest)
    for name, digest in pp["cached_sources"].items():
        checked(asset / name, digest)
    admission_path = asset / pp["original_admission_relative_path"]
    checked(admission_path, pp["original_admission_sha256"])
    admission = read_json(admission_path)
    runtime = protocol["runtime"]
    if (sys.platform != "linux" or Path(sys.prefix).resolve() != (asset / "venv").resolve()
            or platform.python_version() != runtime["python"]):
        raise AssertionError("Exact existing Linux Python venv required")
    versions = {name: importlib.metadata.version(name) for name in pp["packages"]}
    if versions != pp["packages"] or versions != admission["package_versions"] or versions != runtime["packages"]:
        raise AssertionError("Exact original package versions required")
    ctx = {
        "protocol": protocol, "prefix_protocol": pp, "asset": asset,
        "prefix": prefix, "finish": finish, "here": here,
        "original": Path(admission["scientific_output"]), "versions": versions,
    }
    verify_inputs(ctx)
    prefix_result = read_json(prefix / "results/RESULT.json")
    if not prefix_result["complete"] or prefix_result["failures"]:
        raise AssertionError("Successful frozen shared-prefix execution required")
    expected_keys = [
        f"seed{seed}_{posterior}_{condition}_steps25"
        for seed in protocol["cohorts"]["seeds"]
        for posterior in protocol["cohorts"]["posteriors"]
        for condition in protocol["cohorts"]["contexts"]
    ]
    if [row["key"] for row in prefix_result["cases"]] != expected_keys:
        raise AssertionError("The exact twelve ordered original cohorts are required")

    import numpy as np
    import torch
    sys.path.insert(0, str(asset / "sources"))
    sys.path.insert(0, str(prefix / "sources"))
    import quality_components as Q
    import quality_precision as P
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    precision = P.configure(torch, "cpu_reference")
    if precision != admission["precision_profile"] or admission["route"] != "cpu_reference":
        raise AssertionError("Original CPU precision profile required")
    with np.load(ctx["original"] / "inputs.npz", allow_pickle=False) as arrays:
        contexts = {key: arrays[key].copy() for key in arrays.files if key.endswith("__context")}
    with np.load(ctx["original"] / "noises.npz", allow_pickle=False) as arrays:
        noises = {key: arrays[key].copy() for key in arrays.files if key.endswith("__flow_noise")}
    models, space, definition = Q.load_muni(admission["paths"], torch.device("cpu"))
    model = models["image_decoder_net"]
    del models
    gc.collect()
    hashes = Q.module_hashes(model)
    previous = read_json(prefix / "results/MODEL_BINDING.json")
    finish_binding = read_json(finish / "results/MODEL_BINDING.json")
    if (len(hashes) != 75 or hashes != previous["before"] or hashes != previous["after"]
            or hashes != finish_binding["before"] or hashes != finish_binding["after"]):
        raise AssertionError("The same 75 frozen decoder tensors are required")
    for name in ("definition_ast_sha256", "sampler_ast_sha256"):
        if definition[name] != previous["definition"][name]:
            raise AssertionError("Frozen original model/sampler AST differs")
    ctx.update(
        contexts=contexts, noises=noises, model=model, space=space,
        hashes=hashes, definition=definition, binding=previous["binding"],
        precision=precision, Q=Q, P=P, np=np, torch=torch,
        prefix_result=prefix_result,
    )
    return ctx


def evaluation_inputs(ctx):
    """Only called after all generation has ended; no model call occurs here."""
    np = ctx["np"]
    data = {}
    for name in ("inputs", "outputs"):
        with np.load(ctx["original"] / (name + ".npz"), allow_pickle=False) as arrays:
            data[name] = {key: arrays[key].copy() for key in arrays.files}
    with np.load(ctx["finish"] / "results/OUTPUTS.npz", allow_pickle=False) as arrays:
        data["finish"] = {key: arrays[key].copy() for key in arrays.files}
    source = ctx["finish"] / "sources/finish_metrics.py"
    spec = importlib.util.spec_from_file_location("equal_nfe_frozen_metrics", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return data, module
