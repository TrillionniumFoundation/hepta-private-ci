"""Fixed experiment constants and create-only I/O; safe for identity-only import."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
SEEDS = (1103, 2207, 3301)
CONFIGS = ("static_T", "legacy_F64_softmax", "F64_direct_logits", "guarded_NumPy", "guarded_HIA_fused")
COUNT, ROUNDS, WARMUP = 3823, 5, 32
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
ASSETS = {
    "inputs.npz": "5815b8e163dfa3f27d6bce56391cd3c5b0f19a7197798da96226bf0ec0cc193d",
    "train_inputs.npz": "ee2b209ec2df9e8580d9cfee52003ad20843b772d4767b28db8f940cb29626af",
    "seed_1103_joint.npz": "f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5",
    "seed_2207_joint.npz": "605ff058ed4c02f375e159d3c9ffdd8287ce5e92f067687e07deff76c8a72070",
    "seed_3301_joint.npz": "24bf2abf02cf870087282be435ecb0fde70fb9ec972f35e33a315ac66d382e0e",
}
PARENTS = ("frozen_generator.py", "single_path.py", "hia_wrapper_v2_20261221/ownership.py")
SOURCES = ("numeric.py", "controller.py", "native_loader.py", "path.py",
    "common.py", "environment.py", "identity.py", "fixtures.py", "qualify.py",
    "timing_worker.py", "compare.py", "timing_driver.py", "outer.py",
    "NUMERIC_CONTRACT_ZH.md", "PATH_CONTRACT_ZH.md", "QUALIFICATION_PROTOCOL.md", "PROTOCOL_ZH.md")
PLAN = dict(rows=COUNT, seeds=list(SEEDS), configurations=list(CONFIGS), rounds=ROUNDS,
    warmups_per_worker=WARMUP, fresh_workers=75, formal_paths=286725,
    warmup_paths=2400, worker_path_total=289125, parameter_updates=0,
    qualification_total_paths=102, qualification_real_configuration_paths=30,
    qualification_route_override_paths=30, qualification_old_reference_paths=42,
    python="3.14.4", numpy="2.3.5", actual_budget=18000,
    worker_wait_seconds=600, qualification_wait_seconds=300, whole_driver_seconds=10800)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Regular file required: " + str(path))
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            digest.update(chunk)
            count += len(chunk)
    return dict(bytes=count, sha256=digest.hexdigest())


def read_json(path):
    return json.loads(Path(path).read_bytes())


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as output:
        json.dump(value, output, sort_keys=True, indent=2, allow_nan=False)
        output.write("\n")


def finish(directory, record):
    directory = Path(directory)
    write_json(directory / "RESULT.json", record)
    files = {p.relative_to(directory).as_posix(): identity(p)
             for p in sorted(directory.rglob("*")) if p.is_file()}
    require("MANIFEST.json" not in files, "A new artifact manifest must exclude itself")
    write_json(directory / "MANIFEST.json", dict(output_complete=True, files=files))


def read_plan(path):
    plan = read_json(path)
    require(plan["schema"] == "hepta.raw96.wholepath.locations.v1"
            and set(plan) == {"schema", "assets", "audit_root", "audit_terminal", "python"},
            "Exact predeclared source and data locations")
    require(all(Path(plan[k]).is_absolute() for k in plan if k != "schema"), "Absolute planned locations")
    require(identity(plan["python"])["sha256"] == PYTHON_SHA, "Fixed existing copied 3.14 interpreter")
    return plan


def read_inputs(path, first_two=False):
    import numpy as np
    if not first_two:
        with np.load(path, allow_pickle=False) as source:
            require(set(source.files) == {"id", "x"}, "Only previously fixed observed inputs")
            result = {name: source[name].copy() for name in ("id", "x")}
        require(result["id"].dtype == np.int64 and result["x"].dtype == np.float32
                and result["x"].shape == (COUNT, 128)
                and np.array_equal(result["id"], np.arange(1000000, 1000000 + COUNT)), "Fixed 3823 row cohort")
        return result
    import zipfile
    result = {}
    with zipfile.ZipFile(path) as archive:
        require(set(archive.namelist()) == {"id.npy", "x.npy"}, "Training-input NPZ members")
        for name, tail, accepted in (("id", (), ("<i8",)), ("x", (128,), ("<f4", "<f8"))):
            with archive.open(name + ".npy") as source:
                version = np.lib.format.read_magic(source)
                require(version in ((1, 0), (2, 0)), "Frozen supported NPY header")
                reader = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
                shape, fortran, dtype = reader(source)
                require(not fortran and dtype.str in accepted and shape == (1078, *tail), "Old train inputs")
                count = 2 * (128 if tail else 1)
                raw = source.read(count * dtype.itemsize)
                require(len(raw) == count * dtype.itemsize, "Complete first two training rows")
                result[name] = np.frombuffer(raw, dtype=dtype).copy().reshape((2, *tail))
    require(result["id"].tolist() == [1059, 205], "Fixed two previously used training rows")
    return result


def frozen_generator(checkpoint):
    import numpy as np
    sys.path.insert(0, str(PARENT))
    import frozen_generator as module
    require(Path(module.__file__).resolve() == PARENT / "frozen_generator.py", "Exact retained generator module")
    result = module.FrozenGenerator(checkpoint)
    for value in result.weights.values():
        value.setflags(write=False)
    decoded = {key: dict(shape=list(value.shape), dtype=value.dtype.str)
               for key, value in result.weights.items()}
    require(all(np.isfinite(value).all() for value in result.weights.values()), "Finite checkpoint arrays")
    return result, decoded


def moments(values):
    import numpy as np
    x = np.asarray(values, dtype=np.float64)
    require(x.ndim == 1 and x.size and np.isfinite(x).all() and (x >= 0).all(), "Observed nonnegative timings")
    return dict(count=int(x.size), sum=float(x.sum()), mean=float(x.mean()),
        min=float(x.min()), p50=float(np.quantile(x, .5)), p90=float(np.quantile(x, .9)),
        p95=float(np.quantile(x, .95)), p99=float(np.quantile(x, .99)), max=float(x.max()))
