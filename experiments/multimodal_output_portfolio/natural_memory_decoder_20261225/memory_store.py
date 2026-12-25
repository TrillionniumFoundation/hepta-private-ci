"""Create-only private originals with complete enumeration and byte identities."""
import hashlib
import json
import os
from pathlib import Path
import time
from memory_rollout import ACTUAL, tensor_bytes
from memory_codec import PROFILE as MEMORY_PROFILE


class Store:
    def __init__(self, root, *, total_cap=256 << 20, file_cap=20000, work_seconds=None, journal=None):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.files, self.total = {}, 0
        if not 0 < total_cap <= 256 << 20 or not 0 < file_cap <= 20000:
            raise ValueError("Finite output cap within the full study maximum")
        self.total_cap, self.file_cap = total_cap, file_cap
        self.started, self.work_seconds = time.perf_counter(), work_seconds
        self.journal = journal

    def check_time(self, label):
        if self.work_seconds is not None and time.perf_counter()-self.started >= self.work_seconds:
            raise TimeoutError("Cooperative work limit reached before " + label)

    def write(self, name, raw):
        path = Path(name)
        if (path.is_absolute() or ".." in path.parts or str(path) != name or name in self.files
                or type(raw) is not bytes or len(raw) > 4 << 20
                or self.total+len(raw) > self.total_cap or len(self.files) >= self.file_cap):
            raise ValueError("Create-only bounded private output namespace")
        destination = self.root/path
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            if stream.write(raw) != len(raw):
                raise OSError("Short original write")
            stream.flush()
            os.fsync(stream.fileno())
        record = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if self.journal is not None:
            self.journal.add(name, raw)
        self.files[name] = record
        self.total += len(raw)
        return record

    def json(self, name, value):
        return self.write(name, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())

    def seal(self):
        for name, record in self.files.items():
            raw = (self.root/name).read_bytes()
            if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != record:
                raise ValueError("Previously retained original changed")
        self.json("FILE_MANIFEST.json", {"files": dict(self.files), "raw_bytes_before_manifest": self.total})


def retain_tree(store, prefix, tree, model, *, parameter_sha256):
    if tree.representation != ACTUAL:
        raise ValueError("Store actual payloads; soft tensors have a separate objective receipt")
    if len(parameter_sha256) != 64 or any(c not in "0123456789abcdef" for c in parameter_sha256):
        raise ValueError("Complete 22-block model identity required")
    payloads = []
    for i, output in enumerate(tree.outputs):
        name = f"{prefix}/payload_{i:03d}.bin"
        identity = store.write(name, output.raw)
        payloads.append({"mode": output.mode, "source_node": output.source,
            "innovation": output.innovation, "file": name, **identity,
            "head_sha256": output.head_sha256, "valid": output.decoded[0],
            "decoded_length": len(output.decoded[1]), "feedback_f64_hex": tensor_bytes(output.feedback).hex()})
    nodes = []
    for node in tree.nodes:
        nodes.append({"physical_f64_hex": tensor_bytes(node.state.physical).hex(),
            "readout_f32_hex": tensor_bytes(model.readout32(node.state)).hex(),
            "remaining": node.state.remaining, "macro_steps": node.state.physical_macro_steps,
            "policy_f32_hex": node.policy_words.hex(), "counts": [int(p*16) for p in node.policy],
            "cache": node.cache, "history": node.history})
    leaves = [{"cache": leaf.cache, "path": leaf.path, "depth": leaf.depth,
               "count": int(leaf.probability*1024)} for leaf in tree.leaves]
    steps = [{"features_f64_hex": tensor_bytes(s.features).hex(),
              "held_input_f64_hex": tensor_bytes(s.held_input).hex()} for s in tree.steps]
    return store.json(prefix+"/TREE.json", {"representation": tree.representation, "decoder": tree.decoder,
        "decoder_profile": MEMORY_PROFILE if tree.decoder == "memory" else "stateful-f64-count16-actual-two-step-v1",
        "model_parameter_sha256": parameter_sha256,
        "input_identity": tree.input_identity, "payloads": payloads, "nodes": nodes,
        "leaves": leaves, "continuations": steps,
        "complete_work": {"initial_heads": 4, "refinement_heads": 72, "actors": 9,
            "carry_calls": 9, "initial_carry": 1, "continuation_carry": 8,
            "macro_steps": 36, "terminal_caches": 73, "terminal_outputs_each": 4,
            "full_tree_enumeration_is_not_single_path_inference": True}})
