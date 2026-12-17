"""Stdlib storage and source admission for one frozen synthetic policy round."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import types

GLOBAL = "global_ndu_20261216/"
CORE_PINS = {
    GLOBAL+"policy_only_training/policy_only_step.py": "e608fb62e6bfd9df7615c1b3eb3be48bbd24cae5",
    GLOBAL+"policy_only_training/held_clock_features.py": "ab1ab98344b197e59ffae591afb2c5a2ec3bfba3",
    GLOBAL+"budgeted_action_reference/budgeted_four_neuron.py": "39a098712a83959c9484a92588299a60b7d1aa37",
    GLOBAL+"trajectory_partition/partition_utility.py": "a30362c156377ba8538e813210a15735d5bf9fc8",
    GLOBAL+"polynomial_cotangent/torch_polynomial.py": "ec64289e24a55b77cf9fda5291ff1102721af491",
    GLOBAL+"polynomial_cotangent/polynomial_cotangent.py": "4288aef86f1b57718c6d499f5feaf88127c36c4f",
    "renewal/initial_gap_20261217/torch_initial_gap.py": "9934243e291e1d5f78091b75c786f09694052bb7",
    "renewal/initial_gap_20261217/initial_gap_kernel.py": "607ec103d97a4abb6fa4805a658b5abbfb5fc996",
    "neural/step_projection/ci/requirements_cpu.lock": "289f1d16a94510d97255b08926dca12d01303c1f",
    GLOBAL+"policy_only_training/ONE_ROUND_PLAN_ZH.md": "d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c",
    GLOBAL+"policy_only_training/README.md": "36677e96cf78a5979f7a0ef9d658d7be3afa142a",
}
THREADS = {name: "1" for name in (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "NUMEXPR_MAX_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")}
RSS_LIMIT = 1024**3
OUTPUT_LIMIT, PUBLICATION_RESERVE = 256*1024**2, 4*1024**2


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def file_identity(path):
    need(path.is_file() and not path.is_symlink(), "ordinary file required for identity")
    size = path.stat().st_size
    need(size <= OUTPUT_LIMIT, "individual artifact cap exceeded")
    sha, git, count = hashlib.sha256(), hashlib.sha1(b"blob "+str(size).encode()+b"\0"), 0
    with path.open("rb") as stream:
        while block := stream.read(1024**2):
            count += len(block)
            sha.update(block)
            git.update(block)
    need(count == size, "artifact changed length while hashing")
    return {"bytes": count, "sha256": sha.hexdigest(), "git_blob": git.hexdigest()}


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()


def source_bytes(root):
    content, records = {}, {}
    for name, expected in CORE_PINS.items():
        path = root/name
        need(path.is_file() and not path.is_symlink() and path.resolve() == root/name,
             "ordinary canonical source required: "+name)
        with path.open("rb") as stream:
            raw = stream.read(262145)
        record = identity(raw)
        need(len(raw) <= 262144 and record["git_blob"] == expected, "source pin differs: "+name)
        content[name], records[name] = raw, record
    return content, records


def load_core(root, content):
    """Compile admitted bytes; no cache/import substitution for the eight core files."""
    namespaces = ("renewal", "renewal.initial_gap_20261217",
        "global_ndu_20261216", "global_ndu_20261216.polynomial_cotangent",
        "global_ndu_20261216.trajectory_partition", "global_ndu_20261216.budgeted_action_reference",
        "global_ndu_20261216.policy_only_training")
    for name in namespaces:
        need(name not in sys.modules, "preexisting candidate namespace: "+name)
        module = types.ModuleType(name)
        module.__path__ = [str(root/name.replace(".", "/"))]
        module.__package__ = name
        sys.modules[name] = module
        if "." in name:
            parent, leaf = name.rsplit(".", 1)
            setattr(sys.modules[parent], leaf, module)
    names = (
        "renewal.initial_gap_20261217.torch_initial_gap",
        "global_ndu_20261216.polynomial_cotangent.polynomial_cotangent",
        "global_ndu_20261216.polynomial_cotangent.torch_polynomial",
        "global_ndu_20261216.trajectory_partition.partition_utility",
        "global_ndu_20261216.budgeted_action_reference.budgeted_four_neuron",
        "global_ndu_20261216.policy_only_training.policy_only_step",
        "global_ndu_20261216.policy_only_training.held_clock_features")
    loaded = {}
    for name in names:
        relative = name.replace(".", "/")+".py"
        need(name not in sys.modules, "preexisting candidate module: "+name)
        module = types.ModuleType(name)
        module.__file__, module.__package__ = str(root/relative), name.rsplit(".", 1)[0]
        sys.modules[name] = module
        exec(compile(content[relative], module.__file__, "exec"), module.__dict__)
        setattr(sys.modules[module.__package__], name.rsplit(".", 1)[1], module)
        loaded[name.rsplit(".", 1)[1]] = module
    # The bridge independently hashes and compiles initial_gap_kernel's exact bytes.
    return loaded


def memory_observation():
    status = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.split(":", 1)[0] in ("VmSize", "VmRSS", "VmHWM", "VmPeak"):
            key, value = line.split(":", 1)
            status[key+"_bytes"] = int(value.split()[0])*1024
    status["ru_maxrss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    status["rlimit_as"] = list(resource.getrlimit(resource.RLIMIT_AS))
    status["rlimit_cpu"] = list(resource.getrlimit(resource.RLIMIT_CPU))
    status["affinity"] = sorted(os.sched_getaffinity(0))
    status["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
    status["cgroup_membership"] = Path("/proc/self/cgroup").read_text()
    status["cgroup_v2_observations"] = []
    for line in status["cgroup_membership"].splitlines():
        if not line.startswith("0::"):
            continue
        mount = Path("/sys/fs/cgroup").resolve()
        path = (mount/line[3:].lstrip("/")).resolve()
        if path != mount and mount not in path.parents:
            continue
        for _ in range(65):
            row = {"path": str(path)}
            for name in ("memory.max", "memory.current", "memory.peak", "memory.events"):
                file = path/name
                if file.is_file():
                    with file.open() as stream:
                        row[name] = stream.read(4096)
            status["cgroup_v2_observations"].append(row)
            if path == mount:
                break
            path = path.parent
    return status


class Store:
    """Owned artifacts; only the two explicit status files may be replaced."""
    def __init__(self, root):
        root.mkdir(mode=0o700, parents=False, exist_ok=False)
        self.root, self.records, self.written = root, {}, 0

    def raw(self, name, raw):
        need("/" not in name and name not in (".", ".."), "flat owned artifact name required")
        need(self.written+len(raw) <= OUTPUT_LIMIT-PUBLICATION_RESERVE, "artifact byte cap exceeded")
        with (self.root/name).open("xb") as stream:
            need(stream.write(raw) == len(raw), "short artifact write")
            stream.flush()
            os.fsync(stream.fileno())
        self.written += len(raw)
        self.records[name] = identity(raw)

    def json(self, name, value):
        self.raw(name, encode(value))

    def replace_status(self, name, value):
        need(name in ("progress.json", "round_result.json"), "only status files may be replaced")
        raw = encode(value)
        need(len(raw) <= PUBLICATION_RESERVE//2, "status publication reserve exceeded")
        temporary = self.root/("."+name+".tmp")
        with temporary.open("xb") as stream:
            need(stream.write(raw) == len(raw), "short status write")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.root/name)

    def trace(self, name):
        need(name.endswith(".jsonl") and "/" not in name, "owned trace name required")
        return (self.root/name).open("xb", buffering=0)

    def append_trace(self, stream, value):
        raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()
        need(self.written+len(raw) <= OUTPUT_LIMIT-PUBLICATION_RESERVE, "trace cap exceeded")
        need(stream.write(raw) == len(raw), "short trace write")
        self.written += len(raw)

    def inventory(self):
        rows, total = {}, 0
        for path in sorted(self.root.iterdir()):
            if path.name in ("artifact_inventory.json", "round_result.json"):
                continue
            need(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
                 "ordinary artifact required")
            rows[path.name] = file_identity(path)
            total += rows[path.name]["bytes"]
        need(total <= OUTPUT_LIMIT-PUBLICATION_RESERVE, "final artifact cap exceeded")
        return {"files": rows, "bytes_before_inventory_and_result": total,
                "inventory_and_result_are_separately_anchored": True}
