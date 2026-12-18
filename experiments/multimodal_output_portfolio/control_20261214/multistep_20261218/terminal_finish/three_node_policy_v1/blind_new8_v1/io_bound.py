"""Small file-bound IO helpers; no policy, target, fitting or model computation."""
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform

import numpy as np


def stamp():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked(path, expected):
    path = Path(path).resolve()
    if sha(path) != expected:
        raise ValueError("Frozen file identity differs: " + str(path))
    return path


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def protocol(path, expected):
    path = checked(path, expected)
    config = json.loads(path.read_text())
    if platform.python_version() != "3.12.16" or importlib.metadata.version("numpy") != "2.3.5":
        raise ValueError("Registered Python 3.12.16 and NumPy 2.3.5 are required")
    source_guard(path.parent, config)
    return config


def source_guard(here, config):
    for name, digest in config["source_sha256"].items():
        checked(Path(here) / name, digest)
    for row in config["dependencies"].values():
        checked(row["path"], row["sha256"])


def module(config, name):
    row = config["dependencies"][name]
    path = checked(row["path"], row["sha256"])
    spec = importlib.util.spec_from_file_location("sealed_new8_" + name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


class Bundle:
    def __init__(self, directory, expected_manifest, label):
        self.root, self.label, self.reads = Path(directory).resolve(), label, []
        path = checked(self.root / "artifact-manifest.json", expected_manifest)
        manifest = json.loads(path.read_text())
        if manifest["complete"] is not True:
            raise ValueError("A complete collection manifest is required")
        self.entries = {row["path"]: row for row in manifest["files"]}
        if len(self.entries) != len(manifest["files"]):
            raise ValueError("Duplicate manifest paths")
        self.manifest_sha256 = expected_manifest

    def read(self, name):
        row = self.entries[name]
        path = (self.root / name).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("A bundle member must remain inside its root")
        payload = path.read_bytes()
        if len(payload) != row["bytes"] or hashlib.sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError("Collected member identity differs: " + name)
        self.reads.append({"bundle": self.label, "path": name, "sha256": row["sha256"]})
        return payload

    def json(self, name):
        return json.loads(self.read(name))

    def arrays(self, name):
        with np.load(BytesIO(self.read(name)), allow_pickle=False) as archive:
            return {key: archive[key].copy() for key in archive.files}


def inputs(path, expected, config):
    binding = json.loads(checked(path, expected).read_text())
    if (binding["encoder_manifest_sha256"] != config["encoder_manifest_sha256"]
            or binding["generation_manifest_sha256"] != config["generation_manifest_sha256"]):
        raise ValueError("A different content encoding is not admitted")
    policy_path = checked(binding["policy_path"], config["policy_sha256"])
    policy = json.loads(policy_path.read_text())
    head0, head1 = (np.asarray(policy[name], dtype=np.float64) for name in ("head0", "head1"))
    if (head0.shape != (12, 3) or head1.shape != (12, 2)
            or not np.isfinite(head0).all() or not np.isfinite(head1).all()
            or hashlib.sha256(head0.tobytes()+head1.tobytes()).hexdigest() != config["coefficient_sha256"]):
        raise ValueError("Exact frozen finite coefficient bytes are required")
    encoder = Bundle(binding["encoder_root"], binding["encoder_manifest_sha256"], "encoder")
    generation = Bundle(binding["generation_root"], binding["generation_manifest_sha256"], "generation")
    return binding, policy, head0, head1, encoder, generation


class Checks:
    def __init__(self, path):
        self.stream = Path(path).open("x")
        self.counts, self.failures, self.total = {}, [], 0

    def add(self, kind, passed, **detail):
        row = {"kind": kind, "passed": bool(passed), **detail}
        self.total += 1
        self.counts[kind] = self.counts.get(kind, 0) + 1
        if not passed:
            self.failures.append(row)
        self.stream.write(json.dumps(row, allow_nan=False) + "\n")
        self.stream.flush()
        os.fsync(self.stream.fileno())

    def close(self):
        self.stream.close()
