"""Pinned source reuse, bounded I/O and exact stored-law evaluation support."""

import array
import ast
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import sys
import time
import types


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "unique JSON keys")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


class Assets:
    def __init__(self, root, contract):
        self.root, self.contract, self.reads = Path(root).absolute(), contract, {}
        need(self.root.resolve() == self.root, "canonical asset root")

    def read(self, name):
        pin = self.contract["assets"][name]
        path = self.root
        for part in name.split("/"):
            need(part not in ("", ".", ".."), "relative asset components")
            path /= part
            need(not path.is_symlink(), "no asset symlinks")
        before = path.stat()
        need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"]
             and before.st_nlink == 1 and before.st_size <= 4 << 20, "bounded regular asset")
        with path.open("rb") as stream:
            raw = stream.read(pin["bytes"] + 1)
        after = path.stat()
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(stamp(before) == stamp(after) and len(raw) == pin["bytes"]
             and digest(raw) == pin["sha256"], "complete pinned stable asset")
        self.reads[name] = {"bytes": len(raw), "sha256": digest(raw)}
        need(sum(row["bytes"] for row in self.reads.values()) <= 64 << 20, "input cap")
        return raw

    def json(self, name):
        return parse(self.read(name))


class Output:
    def __init__(self, root, limits):
        self.root, self.limits = Path(root).absolute(), limits
        self.root.mkdir(parents=False, exist_ok=False)
        self.start, self.cpu = time.monotonic(), time.process_time()
        self.files, self.total = {}, 0

    def check(self, final=False):
        key = "publication_wall_seconds" if final else "work_wall_seconds"
        need(time.monotonic() - self.start < self.limits[key], "fixed wall budget")

    def write(self, name, raw, cap=None, final=False):
        self.check(final)
        need(name not in self.files and all(p not in ("", ".", "..") for p in name.split("/")),
             "new relative output only")
        cap = self.limits["max_file_bytes"] if cap is None else min(cap, self.limits["max_file_bytes"])
        maximum = self.limits["max_output_bytes"] - (0 if final else 512 * 1024)
        need(len(raw) <= cap and self.total + len(raw) <= maximum, "output cap with failure reserve")
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        row = {"name": name, "bytes": len(raw), "sha256": digest(raw)}
        self.files[name] = row
        self.total += len(raw)
        return row

    def json(self, name, value, cap=None, final=False):
        return self.write(name, canonical(value), cap, final)


def qualify_runtime(contract):
    need(sys.platform == "linux" and sys.byteorder == "little", "Linux F32LE runtime")
    wanted = contract["runtime"]
    need(platform.python_version() == wanted["python"], "fixed Python version")
    executable = Path(sys.executable).resolve(strict=True)
    need(digest(executable.read_bytes()) == wanted["python_binary_sha256"], "original Python executable")
    limits = contract["limits"]
    scope = next(line.split("::", 1)[1] for line in Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::"))
    cg = Path("/sys/fs/cgroup") / scope.lstrip("/")
    memory = (cg / "memory.max").read_text().strip()
    quota = (cg / "cpu.max").read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= limits["memory_max_bytes"], "actual memory cgroup")
    need(len(quota) == 2 and all(x.isdecimal() for x in quota)
         and 0 < int(quota[0]) <= int(quota[1]), "actual at-most-one-CPU quota")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(max(0, 15 - os.nice(0)))
    resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_soft_seconds"], limits["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["max_file_bytes"], limits["max_file_bytes"]))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def exhausted(_signum, _frame):
        raise TimeoutError("fixed CPU budget")
    signal.signal(signal.SIGXCPU, exhausted)
    import torch
    need(torch.__version__ == wanted["torch"] and torch.get_default_dtype() == torch.float32,
         "original CPU Torch implementation")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    need(torch.get_num_threads() == 1 and torch.get_num_interop_threads() == 1,
         "actual intra-op and inter-op single-thread readback")
    torch.use_deterministic_algorithms(True)
    torch.set_grad_enabled(False)
    return torch, {"python": platform.python_version(), "torch": torch.__version__,
                   "memory_max": int(memory), "cpu_max": quota,
                   "affinity": sorted(os.sched_getaffinity(0)), "threads": torch.get_num_threads(),
                   "interop_threads": torch.get_num_interop_threads()}


def isolated(raw, names, scope, filename):
    tree = ast.parse(raw.decode())
    chosen = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))
              and node.name in names]
    need({node.name for node in chosen} == set(names), "complete explicit helper selection")
    scope["__name__"] = filename
    exec(compile(ast.Module(body=chosen, type_ignores=[]), filename, "exec"), scope)
    return types.SimpleNamespace(**scope)


def sources(assets, torch, out):
    raw = {name: assets.read("sources/" + name + ".py") for name in
           ("codec", "legacy_model", "tree", "interval", "worker_helpers", "policy_coordinate_inner")}
    loaded = {}
    for role, name in (("codec", "neural_media_codecs"), ("legacy_model", "neural_media_model"),
                       ("tree", "neural_media_tree"), ("interval", "pinned_entropic_interval")):
        module = types.ModuleType(name)
        module.__file__ = str(assets.root / ("sources/" + role + ".py"))
        sys.modules[name] = module
        source = raw[role].split(b"def soft_partition(", 1)[0] if role == "legacy_model" else raw[role]
        exec(compile(source, module.__file__, "exec"), module.__dict__)
        loaded[role] = module
    common = {"array": array, "F": F, "hashlib": hashlib, "json": json, "math": math,
              "os": os, "Path": Path, "resource": resource, "stat": stat, "struct": struct,
              "sys": sys, "time": time, "torch": torch, "TF": torch.nn.functional,
              "codec": loaded["codec"], "check": out.check, "R": defaultdict(int),
              "ONE_BITS": "3ff0000000000000", "ZERO_BITS": "0000000000000000",
              "UNQUANTIZED_MARGIN": F(1, 1 << 32), "POLICY_OFFSET": 57088, "POLICY_BYTES": 460}
    names = ("need", "digest", "canonical", "hex_word", "pair", "rational", "legal_actions",
             "integer_policy", "strict_batch", "improvement", "tensor_words", "Policy", "f32",
             "ratio_pair", "leaf_counts", "replay", "as_law_trees", "quantities", "CachedIntervals")
    helper = isolated(raw["policy_coordinate_inner"], names, dict(common), "fixed_policy_inner_helpers")
    def method(source, cls, name):
        node = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == cls)
        return ast.dump(next(n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == name))
    for name in ("policy", "linear"):
        need(method(raw["legacy_model"], "NeuralMedia", name)
             == method(raw["policy_coordinate_inner"], "Policy", name), "old helper is actual policy source")
    worker_scope = dict(common, START=out.start, REPORT=defaultdict(int))
    worker_scope["CANDIDATES"] = tuple((v, s) for s, key in (("eval", "dev_ids"), ("train", "train_ids"))
                                        for v in assets.contract[key])
    worker = isolated(raw["worker_helpers"], ("need", "sha", "canonical", "no_duplicates", "parse",
                      "read_relative", "load_bank", "unchanged", "fresh_batch", "cohort_metrics",
                      "law_floor_gate", "comparable_record"), worker_scope, "fixed_worker_helpers")
    return loaded, helper, worker


def cohort(assets, prefix, ids, helper):
    trees, states = [], []
    for i, video in enumerate(ids):
        tree = assets.json(f"{prefix}/tree_{i:02d}.json")
        need(tree["video_id"] == video and tree["schema"] == "neural-media-complete-tree-payload-v1"
             and tree["source_record_schema"] == "neural-media-actual-tree-text-initial-memory-v1"
             and tree["decoder_route"] == "text-initial-memory-v1" and tree["payloads_fully_saved"] is True,
             "pinned actual memory-tree cohort")
        bundle = assets.read(f"{prefix}/tree_{i:02d}.payloads.bin")
        need(digest(bundle) == tree["payload_storage"]["bundle"]["sha256"], "original media bundle")
        nodes = tree["policy_nodes"]
        need(len(nodes) == 9 and len(tree["leaves"]) == 73 and len(tree["payloads"]) == 76,
             "complete fixed H2 tree")
        need(all(n["legal_actions"] == [0, 1, 2, 3, 4] and n["completed_modalities"] == [True] * 4
                 and n["remaining_refines"] == (2 if j == 0 else 1) for j, n in enumerate(nodes)),
             "full five-action completion domain")
        need(helper.leaf_counts([n["integer_counts"] for n in nodes])
             == [leaf["count"] for leaf in tree["leaves"]], "original full integer law")
        states.append([(helper.f32(bytes.fromhex(n["state_f32_hex"])), n["remaining_refines"],
                        tuple(n["legal_actions"])) for n in nodes])
        trees.append(tree)
    return trees, states
