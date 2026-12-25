"""Immutable inputs and shared helpers for a bounded serving-cost experiment."""
import hashlib
import json
import os
from pathlib import Path
import platform
import sys


HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
SEEDS = (1103, 2207, 3301)
POLICIES = ("confidence", "static", "original", "hia_confidence")
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
ROUNDS, WARMUP, COUNT = 4, 32, 3823


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def read_npz(path):
    import numpy as np
    with np.load(path, allow_pickle=False) as source:
        return {key: source[key].copy() for key in source.files}


def save_npz(path, **arrays):
    import numpy as np
    with Path(path).open("xb") as handle:
        np.savez_compressed(handle, **arrays)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_inputs(package, cohort, reference):
    import numpy as np
    frozen = read_json(HERE / "SOURCE_FREEZE.json")
    require(frozen["parameters"] == dict(seeds=list(SEEDS), policies=list(POLICIES),
            rounds=ROUNDS, warmup=WARMUP, rows=COUNT), "Changed fixed parameters")
    roots = dict(package=Path(package), cohort=Path(cohort), reference=Path(reference))
    for relative, expected in frozen["sources"].items():
        require(digest(PARENT / relative) == expected, "Changed source: " + relative)
    for relative, expected in frozen["inputs"].items():
        root, name = relative.split("/", 1)
        require(digest(roots[root] / name) == expected, "Changed artifact: " + relative)
    require(platform.system() == "Linux" and platform.machine() == "x86_64",
            "This experiment requires Linux x86_64")
    require(platform.python_version() == frozen["python_version"]
            and np.__version__ == frozen["numpy_version"], "Software versions differ")
    require(all(os.environ.get(key) == "1" for key in THREADS), "Thread environment differs")
    return frozen


def software_snapshot():
    import numpy as np
    import contextlib
    import io
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        np.show_config()
    runtime = io.StringIO()
    with contextlib.redirect_stdout(runtime):
        np.show_runtime()
    cpu_model = next((line.split(":", 1)[1].strip() for line in
                      Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), None)
    limits = {name: path.read_text().strip() for name in ("cpu.max", "memory.max", "memory.current")
              if (path := Path("/sys/fs/cgroup") / name).is_file()}
    return dict(python=platform.python_version(), executable=sys.executable,
                numpy=np.__version__, platform=platform.platform(), machine=platform.machine(),
                cpu_model=cpu_model, cgroup_limits_and_observation=limits,
                cpu_count=os.cpu_count(), affinity=sorted(os.sched_getaffinity(0)),
                load_average=list(os.getloadavg()), thread_environment={k: os.environ[k] for k in THREADS},
                numpy_configuration=output.getvalue(), numpy_runtime=runtime.getvalue())


def payload_digest(arrays, keys=("id", "token", "image", "macs", "route", "forced_stop")):
    """Canonical typed bytes; independent of NPZ container or timing values."""
    import numpy as np
    output = hashlib.sha256()
    for key in keys:
        value = np.asarray(arrays[key])
        output.update((key + "\0" + value.dtype.str + "\0" + str(value.shape) + "\0").encode())
        output.update(value.tobytes(order="C"))
    return output.hexdigest()


def moment(values):
    import numpy as np
    value = np.asarray(values, dtype=np.float64)
    return dict(count=value.size, total=float(value.sum()), mean=float(value.mean()),
                minimum=float(value.min()), p50=float(np.quantile(value, .5)),
                p90=float(np.quantile(value, .9)), p95=float(np.quantile(value, .95)),
                p99=float(np.quantile(value, .99)), maximum=float(value.max()))
