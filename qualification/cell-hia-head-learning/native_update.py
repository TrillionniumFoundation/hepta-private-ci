"""Candidate-only composition of already qualified native HIA arithmetic.

The archived vector body emits deltas; the archived scalar body adds each delta
to a parameter and enforces its box. Neither body is a Python training fallback.
"""

import ctypes
import hashlib
import json
from pathlib import Path
import platform
import struct
import sys
import tarfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
Q, WIDTH, BOUND, RATE = 1 << 24, 5, 8 << 24, 1 << 18
PINS = {
    "manifest": "8fb1b5812da48434f80f2c097b50b5042a2671dcb0751c8a517165fa86f5e55e",
    "archive": "7f4cd7b146a658b372c75047e49509174a837c508c1647301249301a6ced75f1",
    "compiler": "1f42d962952a9ab76ac9d09be453d074e587b7fb",
    "state_source": "abba524371dc4cb59b939b4fae9449b15001ba463eb1976aeb80abdff046c977",
    "score_wrapper": "5dc5287305b698420673f96b9263de22cb8a85152c5a5c1634120351d6a1c1eb",
    "score_source": "2b8f14b513331c19881874b17d88b7156938f08e50ccb8cf51e970e11eed6bbf",
    "score_core": "67ffc628dab2ca0f18b7e66eec9ca3c19d2214a5dea25d212b9f8e9be613cd6d",
    "score_machine": "d63de313eeb38008d980a88616f0ce9e351cd9a84bed98b79e0805d1f509f6ee",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def retained(cache):
    """Verify every original archive member before loading either shared object."""
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "native host differs")
    source = HERE.parent / "cell_biomimetic_kernel"
    raw = (source / "evidence/MANIFEST.json").read_bytes()
    require(sha(raw) == PINS["manifest"], "old manifest differs")
    manifest = json.loads(raw)
    archive = source / "evidence" / manifest["archive"]
    require(sha(archive.read_bytes()) == PINS["archive"] == manifest["sha256"], "old archive differs")
    members = {}
    with tarfile.open(archive, "r:gz") as stream:
        entries = stream.getmembers()
        require(len(entries) == len(manifest["members"]) and
                {entry.name for entry in entries} == set(manifest["members"]), "archive members differ")
        for entry in entries:
            require(entry.isfile(), "archive contains a non-file")
            value = stream.extractfile(entry).read()
            expected = manifest["members"][entry.name]
            require(len(value) == expected["bytes"] and sha(value) == expected["sha256"], "archive member differs")
            members[entry.name] = value
    report = json.loads(members["RESULT.json"])
    require(report["status"] == "PASS_FINITE_STATE_PLASTICITY_CHAIN" and
            report["hepta_commit"] == PINS["compiler"], "old qualification identity differs")
    require(sha((source / "state_q24.hepta").read_bytes()) == PINS["state_source"], "scalar source differs")
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    identities = {}
    for name in ("state", "vector"):
        build = report["builds"][name + ".shared"]
        value = members[name + ".so"]
        require(sha(value) == build["artifact_sha256"], "build identity differs")
        path = cache / (name + ".so")
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(value)
        require(path.read_bytes() == value, "cached native bytes differ")
        identities[name] = {key: build[key] for key in
                            ("artifact_sha256", "core_sha256", "machine_text_sha256", "profile")}
    return cache, identities


class NativeHead:
    """All five parameter coordinates update through native scalar calls."""

    def __init__(self, score_root, cache):
        cache, identities = retained(cache)
        score_source = HERE.parent / "cell-hia-local-credit"
        require(sha((score_source / "native_score.py").read_bytes()) == PINS["score_wrapper"], "score wrapper differs")
        require(sha((score_source / "score_q24.hepta").read_bytes()) == PINS["score_source"], "score source differs")
        sys.path.insert(0, str(score_source))
        from native_score import NativeScore
        self.score = NativeScore(Path(score_root) / "score.so", artifact_sha256=PINS["score_machine"],
                                 source_sha256=PINS["score_source"], core_sha256=PINS["score_core"])
        self.libraries = {name: ctypes.CDLL(str(cache / (name + ".so"))) for name in identities}
        self.delta = self.libraries["vector"].plasticity_probe
        self.delta.argtypes, self.delta.restype = [ctypes.c_void_p, ctypes.c_uint64], ctypes.c_uint64
        self.add = self.libraries["state"].cell_homeostasis
        self.add.argtypes, self.add.restype = [ctypes.c_int64] * 6, ctypes.c_int64
        self.vector_calls, self.scalar_calls = 0, 0
        self.identity = {"schema": "hepta.native-supervised-head.v1", "score": self.score.identity,
                         "delta_and_add": identities, "archive_sha256": PINS["archive"],
                         "compiler_commit": PINS["compiler"], "fresh_compilation": False}

    def counts(self):
        return {"score": self.score.native_calls, "plasticity": self.vector_calls, "parameter_add": self.scalar_calls}

    def step(self, theta, features, probability, label, rate=RATE):
        require(len(theta) == len(features) == WIDTH and all(type(x) is int for x in (*theta, *features)), "five integer coordinates required")
        require(all(abs(x) <= BOUND for x in theta), "parameter outside admitted box")
        require(features[-1] == Q and all(abs(x) <= 4 * Q for x in features[:-1]), "feature contract differs")
        require(type(probability) is int and 1 <= probability < Q and type(label) is int and label in (0, 1), "supervised probability or label differs")
        require(type(rate) is int and 0 <= rate <= RATE, "learning rate outside frozen domain")
        raw_score = self.score.score(features, probability, label)
        scores = raw_score["scores"]
        raw = struct.pack("<8Q", 1, WIDTH, rate, Q // 16, WIDTH * Q // 16, 0, 111, 222)
        raw += b"".join(struct.pack("<3q", value, Q, 333) for value in scores)
        owned = ctypes.create_string_buffer(b"A" + raw + b"Z")
        self.vector_calls += 1
        status = self.delta(ctypes.addressof(owned) + 1, len(raw))
        output = owned.raw[1:1 + len(raw)]
        require(status == 0 and owned.raw[:1] == b"A" and owned.raw[-2:-1] == b"Z", "native plasticity failed")
        clips, norm = struct.unpack_from("<2Q", output, 48)
        require(clips == 0, "unexpected gradient clipping in admitted domain")
        deltas = [struct.unpack_from("<q", output, 80 + 24 * index)[0] for index in range(WIDTH)]
        updated = []
        for old, delta in zip(theta, deltas):
            # Sign splitting marshals native delta; addition is done by HIA.
            self.scalar_calls += 1
            value = int(self.add(old, max(delta, 0), max(-delta, 0), Q, -BOUND, BOUND))
            require(-BOUND <= value <= BOUND, "native bounded parameter addition failed")
            updated.append(value)
        return {"parameters": updated, "scores": scores, "deltas": deltas, "delta_l1": norm,
                "score_input_sha256": raw_score["input_sha256"], "score_output_sha256": raw_score["output_sha256"],
                "delta_input_sha256": sha(raw), "delta_output_sha256": sha(output)}
