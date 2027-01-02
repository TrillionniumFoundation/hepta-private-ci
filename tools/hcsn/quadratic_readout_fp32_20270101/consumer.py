"""Frozen P3 consumer; original HCSN core and source guards stay intact."""
import ctypes
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

WITNESS_SHA = "7e3f80e21acf499013afad6f20e40f37f251190354df1045b17615e13b51a0e5"
PARENT_SHA = "53a6d90aed6aceca8b24a690330bc03b2a8bf217e13b84e7818d942df98972be"
SCHEMA = "hepta.hcsn.q77.fp32-double-word.v1"
PROFILES = {"single_word": 1, "two_word": 2}
PAIRS = ((8, 9), (12, 13), (20, 21))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def split64(value):
    hi = np.ascontiguousarray(value, dtype="<f4")
    lo = np.ascontiguousarray(value - hi.astype(np.float64), dtype="<f4")
    return hi, lo


def witness(path):
    raw = Path(path).read_bytes()
    if sha(raw) != WITNESS_SHA:
        raise ValueError("frozen witness identity")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        value = archive["verified_vector"].copy()
    if value.shape != (77,) or value.dtype != np.dtype("<f8") or not np.isfinite(value).all():
        raise ValueError("frozen 77 coefficient shape/domain")
    return value


def prepare_words(witness_path, destination):
    hi, lo = split64(witness(witness_path))
    metadata = dict(schema=SCHEMA, source_witness_sha256=WITNESS_SHA,
                    parent_sha256=PARENT_SHA, coefficients=77, words_per_coefficient=2)
    raw_meta = np.frombuffer(json.dumps(metadata, sort_keys=True).encode(), dtype="u1")
    with Path(destination).open("xb") as stream:
        np.savez_compressed(stream, metadata=raw_meta, coeff_hi=hi, coeff_lo=lo)
    return sha(Path(destination).read_bytes())


def build_kernel(directory):
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    source = Path(__file__).with_name("fp32_kernel.c")
    library = directory / "q77.so"
    command = ["cc", "-std=c11", "-O2", "-shared", "-fPIC", "-fno-fast-math",
               "-ffp-contract=off", "-fexcess-precision=standard", str(source),
               "-o", str(library), "-lm"]
    process = subprocess.run(command, capture_output=True)
    (directory / "stdout.log").write_bytes(process.stdout)
    (directory / "stderr.log").write_bytes(process.stderr)
    receipt = dict(command=command, returncode=process.returncode,
                   source_sha256=sha(source.read_bytes()),
                   compiler=subprocess.run(["cc", "--version"], capture_output=True,
                                           text=True).stdout)
    if process.returncode == 0:
        receipt["library_sha256"] = sha(library.read_bytes())
    write_json(directory / "BUILD.json", receipt)
    process.check_returncode()
    return library


class Kernel:
    def __init__(self, library, artifact, witness_path):
        raw = Path(artifact).read_bytes()
        with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
            if set(archive.files) != {"metadata", "coeff_hi", "coeff_lo"}:
                raise ValueError("readout artifact fields")
            metadata = json.loads(archive["metadata"].tobytes())
            expected = dict(schema=SCHEMA, source_witness_sha256=WITNESS_SHA,
                            parent_sha256=PARENT_SHA, coefficients=77, words_per_coefficient=2)
            if metadata != expected:
                raise ValueError("readout artifact metadata")
            arrays = [archive[key].copy() for key in ("coeff_hi", "coeff_lo")]
        expected_arrays = split64(witness(witness_path))
        for value, expected in zip(arrays, expected_arrays):
            if (value.shape != (77,) or value.dtype != np.dtype("<f4")
                    or value.tobytes() != expected.tobytes()):
                raise ValueError("readout frozen words differ")
        self.hi, self.lo = [np.frombuffer(a.tobytes(), dtype="<f4") for a in arrays]
        self.artifact_sha256 = sha(raw)
        build = json.loads(Path(library).with_name("BUILD.json").read_text())
        if (build["library_sha256"] != sha(Path(library).read_bytes())
                or build["source_sha256"] != sha(Path(__file__).with_name("fp32_kernel.c").read_bytes())):
            raise ValueError("compiled kernel source/binary identity")
        self.source_sha256 = build["source_sha256"]
        self.lib = ctypes.CDLL(str(Path(library).resolve()))
        a2 = np.ctypeslib.ndpointer(dtype=np.float32, ndim=2, flags="C_CONTIGUOUS")
        a1 = np.ctypeslib.ndpointer(dtype=np.float32, ndim=1, flags="C_CONTIGUOUS")
        self.lib.q77_predict.argtypes = [ctypes.c_size_t, a2, a2, a1, a1, ctypes.c_int, a1]
        self.lib.q77_predict.restype = ctypes.c_int
        self.lib.q77_environment.restype = ctypes.c_int
        if self.lib.q77_environment() != 1:
            raise ValueError("unsupported binary32 arithmetic environment")

    def predict(self, features, profile="two_word"):
        h = np.asarray(features)
        if (profile not in PROFILES or h.ndim != 2 or h.shape[1] != 11
                or not 1 <= h.shape[0] <= 50000 or h.dtype != np.dtype("<f8")
                or not np.isfinite(h).all() or np.any(np.abs(h) > 16)):
            raise ValueError("readout input shape/domain/profile")
        hi, lo = split64(h)
        out = np.empty(h.shape[0], dtype="<f4")
        status = self.lib.q77_predict(len(h), hi, lo, self.hi, self.lo, PROFILES[profile], out)
        if status != 0 or not np.isfinite(out).all():
            raise ValueError("readout execution rejected: " + str(status))
        return out


class QuadraticStem:
    """Calls the unchanged F64-state producer, then replaces three binary heads."""
    def __init__(self, source_root, parent_path, kernel):
        raw = Path(parent_path).read_bytes()
        if sha(raw) != PARENT_SHA:
            raise ValueError("parent checkpoint identity")
        sys.path.insert(0, str(Path(source_root).resolve()))
        from tools.hcsn.leased_stem_20261230.model import Stem
        origin = Path(sys.modules[Stem.__module__].__file__).resolve()
        if origin != Path(source_root).resolve() / "tools/hcsn/leased_stem_20261230/model.py":
            raise ValueError("producer imported outside frozen snapshot")
        self.parent = Stem.loads(raw)
        w = self.parent.readout
        if (w.shape != (28, 11) or self.parent.backend != "numpy"
                or not all(np.array_equal(w[a:b+1], w[8:10]) for a, b in PAIRS)
                or not np.array_equal(w[8], -w[9])):
            raise ValueError("frozen parent head contract")
        self.kernel, self.steps, self.step_attempts = kernel, 0, 0
        self.core_id = self.parent.core_id
        self.identity = sha(":".join((SCHEMA, PARENT_SHA, kernel.artifact_sha256,
                                     kernel.source_sha256)).encode())

    def initial(self):
        return self.parent.initial()

    def step(self, inputs, state=None, *, elapsed=1.):
        output, next_state, features, _ = self.step_with_receipt(inputs, state, elapsed=elapsed)
        return output, next_state, features

    def step_with_receipt(self, inputs, state=None, *, elapsed=1.):
        self.step_attempts += 1
        old, next_state, features = self.parent.step(inputs, state, elapsed=elapsed)
        self.steps += 1
        score = self.kernel.predict(features.reshape(1, 11))[0]
        pair = np.asarray([-score * np.float32(.5), score * np.float32(.5)], dtype="<f4")
        result = old.copy()
        for a, b in PAIRS:
            result[a:b+1] = pair
        return result, next_state, features, old
