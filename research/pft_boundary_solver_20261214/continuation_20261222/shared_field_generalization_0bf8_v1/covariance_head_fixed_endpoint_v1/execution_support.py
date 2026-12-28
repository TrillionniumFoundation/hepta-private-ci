"""Source/input identities, accounting and immutable outputs for two C stages."""
import contextlib
import ctypes
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sys
import time
import numpy as np

def digest_bytes(data):
    return hashlib.sha256(data).hexdigest()

def digest_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()

def array_identity(value):
    array = np.ascontiguousarray(value)
    return {"shape": list(array.shape), "dtype": array.dtype.str,
            "bytes": int(array.nbytes), "sha256": digest_bytes(array.tobytes())}

def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())

def save_npz(path, **arrays):
    with Path(path).open("xb") as out:
        np.savez_compressed(out, **arrays)
        out.flush()
        os.fsync(out.fileno())
    return {"bytes": Path(path).stat().st_size, "sha256": digest_file(path)}

def checked_file(path, expected_sha256):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing/nonregular input: " + str(path))
    actual = digest_file(path)
    if actual != expected_sha256:
        raise ValueError("input identity mismatch: " + str(path))
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": actual}

def source_contract(protocol_sha256, frozen_commit):
    root = Path(__file__).resolve().parent
    if re.fullmatch(r"[0-9a-f]{40}", frozen_commit) is None:
        raise ValueError("frozen source commit required")
    checked_file(root / "PROTOCOL.json", protocol_sha256)
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    identities = {}
    for name, expected in protocol["source_sha256"].items():
        identities[name] = checked_file(root / name, expected)
    return protocol, {"frozen_source_commit": frozen_commit,
                      "protocol_sha256": protocol_sha256,
                      "source_files": identities}

class Ledger:
    def __init__(self, path):
        self.path = Path(path)
        self.path.touch(exist_ok=False)
        self.records = []
        self.counters = {}

    def emit(self, value):
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()

    def add(self, name, count):
        self.counters[name] = self.counters.get(name, 0) + int(count)

    @contextlib.contextmanager
    def phase(self, name):
        item = {"id": len(self.records), "phase": name, "status": "started"}
        self.records.append(item)
        self.emit(dict(item))
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            yield item
        except BaseException as error:
            item.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        else:
            item["status"] = "completed"
        finally:
            item.update(wall_seconds=time.perf_counter() - wall,
                        cpu_seconds=time.process_time() - cpu)
            self.emit(dict(item))

    def summary(self):
        return {"phases": self.records, "counters": self.counters,
                "phase_times_are_nested": False,
                "full_child_lifecycle_in_separate_launch_receipt": True}

def package_versions():
    return {name: importlib.metadata.version(name)
            for name in ["numpy", "scipy", "torch", "transformers",
                         "tokenizers", "safetensors", "pyarrow"]}

def runtime_info(expected_threads):
    """Observe loaded OpenBLAS getters; never infer actual threads from env alone."""
    libraries = sorted({str(Path(line.split(maxsplit=5)[-1].strip()).resolve())
                        for line in Path('/proc/self/maps').read_text().splitlines()
                        if 'openblas' in line.lower() and '/' in line})
    pools = []
    for path in libraries:
        handle = ctypes.CDLL(path)
        found = False
        for prefix in ('scipy_openblas_', 'scipy_openblas64_', 'openblas_', 'openblas64_'):
            for suffix in ('64_', ''):
                name = prefix + 'get_num_threads' + suffix
                if not hasattr(handle, name):
                    continue
                function = getattr(handle, name)
                function.restype, function.argtypes = ctypes.c_int, []
                item = {'library': path, 'getter': name, 'num_threads': function()}
                for label, stem in (('configuration', 'get_config'), ('core', 'get_corename')):
                    if hasattr(handle, prefix + stem + suffix):
                        getter = getattr(handle, prefix + stem + suffix)
                        getter.restype, getter.argtypes = ctypes.c_char_p, []
                        value = getter()
                        item[label] = value.decode() if value else None
                pools.append(item)
                found = True
                break
            if found:
                break
    if any(p['num_threads'] != expected_threads for p in pools):
        raise RuntimeError('actual OpenBLAS thread count failed: ' + repr(pools))
    cgroup_text = Path('/proc/self/cgroup').read_text()
    limits = []
    for line in cgroup_text.splitlines():
        if line.startswith('0::'):
            cursor = Path('/sys/fs/cgroup') / line[3:].lstrip('/')
            while str(cursor).startswith('/sys/fs/cgroup'):
                limit = cursor / 'cpu.max'
                if limit.is_file():
                    raw = limit.read_text().strip()
                    quota, period = raw.split()
                    limits.append({'path': str(limit), 'value': raw,
                                   'cpu_budget': None if quota == 'max' else int(quota) / int(period)})
                if cursor == Path('/sys/fs/cgroup'):
                    break
                cursor = cursor.parent
    budgets = [x['cpu_budget'] for x in limits if x['cpu_budget'] is not None]
    budget = min(budgets) if budgets else None
    if budget is None or abs(budget - 2.0) > 1e-12:
        raise RuntimeError('registered whole-job cgroup CPU budget is not 2: ' + repr(limits))
    return {'pid': os.getpid(), 'python': sys.executable, 'python_version': sys.version,
            'numpy': np.__version__, 'openblas': pools, 'actual_openblas_getters_available': bool(pools), 'requested_blas_threads': expected_threads,
            'process_threads': len(list(Path('/proc/self/task').iterdir())),
            'affinity': sorted(os.sched_getaffinity(0)), 'cgroup': cgroup_text,
            'cgroup_cpu_limits': limits, 'effective_cgroup_cpu_budget': budget,
            'loadavg': list(os.getloadavg()), 'exclusive_host': False,
            'hostname_sha256': digest_bytes(os.uname().nodename.encode()),
            'boot_id_sha256': digest_bytes(Path('/proc/sys/kernel/random/boot_id').read_bytes()),
            'clock': 'CLOCK_MONOTONIC on one recorded host boot'}


class ModelAccounting:
    def __init__(self, frozen):
        self.frozen = frozen
        self.counts = {"backbone_calls": 0, "head_calls": 0, "head_rows": 0,
                       "input_tokens": 0, "full_model_calls": 0,
                       "backbone_backward_calls": 0, "optimizer_steps": 0,
                       "functional_head_calls": 0, "functional_head_rows": 0,
                       "head_parameter_writes": 0}
        self.observed = {"backbone_calls": 0, "head_module_calls": 0,
                         "head_module_rows": 0, "full_model_calls": 0, "input_tokens": 0}
        def backbone_hook(module, args, output):
            self.observed["backbone_calls"] += 1
            self.observed["input_tokens"] += int(np.prod(output.last_hidden_state.shape[:-1]))
        def head_hook(module, args, output):
            self.observed["head_module_calls"] += 1
            self.observed["head_module_rows"] += int(np.prod(output.shape[:-1]))
        def model_hook(module, args, output):
            self.observed["full_model_calls"] += 1
        self.hooks = [frozen.model.gpt_neox.register_forward_hook(backbone_hook),
                      frozen.output_head.register_forward_hook(head_hook),
                      frozen.model.register_forward_hook(model_hook)]

    def functional_scores(self, weight, hidden):
        torch = self.frozen.torch
        with torch.inference_mode():
            scores = torch.nn.functional.linear(
                torch.tensor(hidden, dtype=torch.float32),
                torch.tensor(weight, dtype=torch.float32)).cpu().numpy().copy()
        self.counts["functional_head_calls"] += 1
        self.counts["functional_head_rows"] += len(hidden)
        self.counts["head_calls"] += 1
        self.counts["head_rows"] += len(hidden)
        return scores

    def module_scores(self, hidden):
        torch = self.frozen.torch
        with torch.inference_mode():
            scores = self.frozen.output_head(
                torch.tensor(hidden, dtype=torch.float32)).cpu().numpy().copy()
        self.counts["head_calls"] += 1
        self.counts["head_rows"] += len(hidden)
        return scores

    def install(self, weight):
        torch = self.frozen.torch
        with torch.no_grad():
            self.frozen.output_head.weight.copy_(torch.from_numpy(weight))
        self.counts["head_parameter_writes"] += 1
        actual = self.frozen.output_head.weight.detach().cpu().numpy()
        if not np.array_equal(actual, weight):
            raise ValueError("actual output-head write mismatch")

    def check(self):
        c, o = self.counts, self.observed
        for key in ("backbone_calls", "input_tokens", "full_model_calls"):
            if c[key] != o[key]:
                raise ValueError("instrumented model count mismatch: " + key)
        if o["head_module_calls"] + c["functional_head_calls"] != c["head_calls"]:
            raise ValueError("head call accounting mismatch")
        if o["head_module_rows"] + c["functional_head_rows"] != c["head_rows"]:
            raise ValueError("head row accounting mismatch")
        return {"manual": dict(c), "instrumented": dict(o), "all_count_equalities_passed": True}

    def close(self):
        for handle in self.hooks:
            handle.remove()

def load_parent(protocol):
    from data_model import FrozenModel
    from prior_run_boundary import backbone_hash
    cache = Path(protocol["paths"]["model_cache"])
    for name in protocol["model"]["files"]:
        if not (cache / name).is_file():
            raise ValueError("registered model cache missing; no download fallback")
    frozen = FrozenModel(cache, {"model": protocol["model"], "target_positions": [63, 127]})
    if frozen.before != protocol["parent"]["full_state_sha256"]:
        raise ValueError("frozen parent state mismatch")
    backbone, head_name = backbone_hash(frozen)
    if backbone != protocol["parent"]["backbone_sha256"]:
        raise ValueError("frozen backbone mismatch")
    parent = frozen.output_head.weight.detach().cpu().numpy().copy()
    if array_identity(parent)["sha256"] != protocol["parent"]["head_array_sha256"]:
        raise ValueError("frozen parent head mismatch")
    return frozen, parent, {"full_state_sha256": frozen.before,
                            "backbone_sha256": backbone,
                            "head_parameter_name": head_name,
                            "public_file_identities": frozen.identities}
