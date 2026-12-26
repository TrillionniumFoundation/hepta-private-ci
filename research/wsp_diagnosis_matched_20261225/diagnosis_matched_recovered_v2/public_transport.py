"""Pinned public inputs and unmodified numerical function bodies; no editor calls."""
import ast
import gzip
import hashlib
import io
import json
import math
import os
import struct
import sys
import time
import types
import urllib.error
import urllib.request
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path

DOWNLOAD_WALL_USED = 0.0
DOWNLOAD_WALL_BUDGET = 150.0
DOWNLOAD_JOURNAL = Path(__file__).resolve().with_name("PUBLIC_DOWNLOAD_RECEIPTS.json")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    temp = path.with_suffix(path.suffix + ".partial")
    with temp.open("wb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    os.replace(temp, path)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def download(url, limit, receipts, name):
    """Sequential bounded GETs; retry only explicit temporary HTTP responses.

    Policy adapted from root/icl_replay_v2/prepare.py after observed GitHub 503s.
    This changes transport only; every downloaded model/input retains its pins.
    """
    global DOWNLOAD_WALL_USED
    begin = time.perf_counter()
    try:
        for attempt in range(1, 4):
            item = {"record_type": "HTTP_attempt", "name": name, "url": url,
                    "attempt": attempt, "status": "dispatched"}
            receipts.append(item); atomic_json(DOWNLOAD_JOURNAL, receipts)
            try:
                remaining = DOWNLOAD_WALL_BUDGET - DOWNLOAD_WALL_USED - (time.perf_counter() - begin)
                if remaining <= 0:
                    raise RuntimeError("DOWNLOAD_WALL_BUDGET_EXHAUSTED")
                request = urllib.request.Request(url, headers={"User-Agent": "Hepta-WSP-reproduction/1"})
                blocks = []; size = 0
                with urllib.request.urlopen(request, timeout=min(35, remaining)) as response:
                    if response.status != 200:
                        raise RuntimeError("DOWNLOAD_STATUS:" + str(response.status))
                    while True:
                        if DOWNLOAD_WALL_USED + time.perf_counter() - begin > DOWNLOAD_WALL_BUDGET:
                            raise RuntimeError("DOWNLOAD_WALL_BUDGET_EXHAUSTED")
                        block = response.read(1 << 20)
                        if not block:
                            break
                        size += len(block)
                        if size > limit:
                            raise RuntimeError("DOWNLOAD_SIZE_LIMIT:" + name)
                        blocks.append(block)
                raw = b"".join(blocks)
                item.update(status="received", bytes=size, sha256=sha(raw),
                            wall_seconds=time.perf_counter() - begin)
                return raw
            except urllib.error.HTTPError as error:
                item.update(status="HTTP_error", status_code=error.code)
                if error.code not in (429, 502, 503, 504) or attempt == 3:
                    raise
                delay = float(2 ** (attempt - 1))
                header = error.headers.get("Retry-After") if error.headers else None
                if header:
                    try:
                        requested = float(header)
                    except ValueError:
                        requested = parsedate_to_datetime(header).timestamp() - time.time()
                    if not math.isfinite(requested):
                        raise RuntimeError("INVALID_RETRY_AFTER")
                    delay = max(delay, requested)
                item["required_backoff_seconds"] = delay
                if not 0 <= delay <= 30 or DOWNLOAD_WALL_USED + time.perf_counter() - begin + delay >= DOWNLOAD_WALL_BUDGET:
                    raise RuntimeError("RETRY_AFTER_EXCEEDS_FROZEN_BUDGET") from error
                atomic_json(DOWNLOAD_JOURNAL, receipts)
                time.sleep(delay)
            except BaseException as error:
                item.update(status="nonretryable_error", error_type=type(error).__name__)
                raise
            finally:
                atomic_json(DOWNLOAD_JOURNAL, receipts)
        raise AssertionError("UNREACHABLE_DOWNLOAD_RETRY")
    finally:
        DOWNLOAD_WALL_USED += time.perf_counter() - begin


def get_author_files(root, spec, receipts):
    repo = spec["repository"]; commit = spec["commit"]
    for item in spec["sources"] + spec["checkpoints"]:
        path = root / "original" / item["path"]
        if path.exists():
            raw = path.read_bytes()
        else:
            url = "https://raw.githubusercontent.com/" + repo + "/" + commit + "/" + item["path"]
            raw = download(url, max(item["bytes"] + 1024, 1 << 20), receipts, item["path"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        assert len(raw) == item["bytes"], "SOURCE_SIZE:" + item["path"]
        assert sha(raw) == item["sha256"], "SOURCE_SHA:" + item["path"]
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert blob == item["Git_blob_sha1"], "SOURCE_GIT_BLOB:" + item["path"]


def selected_module(name, path, names, namespace, audits):
    """Compile exactly the selected original AST nodes, excluding unrelated CLI imports."""
    tree = ast.parse(path.read_text(), filename=str(path))
    nodes = []
    for node in tree.body:
        node_name = node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            node_name = node.targets[0].id
        if node_name in names:
            nodes.append(node)
            audits.append({"file": str(path), "name": node_name,
                           "AST_sha256": sha(ast.dump(node, include_attributes=False).encode())})
    assert len(nodes) == len(names), (name, names, len(nodes))
    module = types.ModuleType(name); module.__dict__.update(namespace)
    module.__file__ = str(path); sys.modules[name] = module
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), module.__dict__)
    return module


def load_methods(root, torch, np, scipy):
    from scipy.optimize import LinearConstraint, Bounds, minimize
    audits = []
    network = selected_module("hepta_author_network", root / "original/train_small_models.py",
                              {"MLP32"}, {"nn": torch.nn}, audits)
    baselines = selected_module("hepta_author_baselines", root / "original/confirmatory/baselines.py",
                                {"CONFIG", "clone", "candidates"},
                                {"torch": torch, "MLP32": network.MLP32}, audits)
    methods = selected_module("hepta_author_methods", root / "original/review_followup/methods.py",
        {"WEIGHT", "BIAS", "activation", "metric", "diagnose", "byte_equal", "valid_weight",
         "Proposal", "directions", "analytical_grid", "adam", "qp", "constrained_grid"},
        {"torch": torch, "F": torch.nn.functional, "np": np, "scipy": scipy,
         "LinearConstraint": LinearConstraint, "Bounds": Bounds, "minimize": minimize,
         "dataclass": dataclass, "math": math, "baselines": baselines, "MLP32": network.MLP32}, audits)
    ranking = selected_module("hepta_author_ranking", root / "original/submission_analysis/numerics.py",
                              {"rank_pass"}, {"np": np}, audits)
    return network.MLP32, methods, baselines, ranking.rank_pass, audits


def raw_dataset(dataset, train, spec, receipts, np):
    prefix = "train" if train else "t10k"
    arrays = []
    for kind, magic, header in [("images", 2051, 16), ("labels", 2049, 8)]:
        file = prefix + ("-images-idx3-ubyte" if kind == "images" else "-labels-idx1-ubyte")
        item = spec[dataset][file]
        compressed = download(item["url"], 40 << 20, receipts, dataset + "/" + file + ".gz")
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
            raw = stream.read((60 << 20) + 1)
        assert len(raw) <= 60 << 20, "DECOMPRESSED_SIZE"
        assert sha(raw) == item["sha256"], "DATA_SHA:" + dataset + "/" + file
        expected = 60000 if train else 10000
        assert struct.unpack(">II", raw[:8]) == (magic, expected), "IDX_HEADER"
        if kind == "images":
            assert struct.unpack(">II", raw[8:16]) == (28, 28), "IMAGE_SHAPE"
            assert len(raw) == 16 + expected * 784
            array = np.frombuffer(raw, dtype=np.uint8, offset=header).reshape(expected, 28, 28)
        else:
            assert len(raw) == 8 + expected
            array = np.frombuffer(raw, dtype=np.uint8, offset=header)
            assert int(array.min()) == 0 and int(array.max()) == 9
        receipts.append({"name": dataset + "/" + file, "sha256": sha(raw),
                         "bytes": len(raw), "rows": expected, "source": "verified decompression in memory"})
        arrays.append(array)
    return arrays


def tensors(images, labels, ids, torch, np):
    ids = np.asarray(ids, dtype=np.int64)
    x = torch.from_numpy(np.array(images[ids], copy=True)).float().unsqueeze(1).div_(255)
    y = torch.from_numpy(np.array(labels[ids], dtype=np.int64, copy=True))
    return x, y
