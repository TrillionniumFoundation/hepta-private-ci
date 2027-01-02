"""Predeclared bounded-size byte transport; no scientific tolerance changes."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import numpy as np

CHUNK_BYTES = 3_670_016
OUTPUT_SLOTS = 20
NPZ_RECEIPTS = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save_npz(path, **arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    raw, path = stream.getvalue(), Path(path).resolve()
    chunks = [raw[i:i + CHUNK_BYTES] for i in range(0, len(raw), CHUNK_BYTES)]
    parts = []
    for index, chunk in enumerate(chunks):
        target = path if len(chunks) == 1 else path.with_name(path.name + ".part" + str(index).zfill(3))
        target.write_bytes(chunk)
        parts.append(dict(name=target.name, bytes=len(chunk), sha256=sha(chunk)))
    receipt = dict(logical_path=str(path), bytes=len(raw), sha256=sha(raw), parts=parts)
    NPZ_RECEIPTS.append(receipt)
    return receipt


class NumpyWithSplitArchives:
    def __getattr__(self, name):
        return save_npz if name == "savez_compressed" else getattr(np, name)


def recover_panel(root, output, data):
    sys.path.insert(0, str(root / "frozen_source"))
    from tools.hcsn.evidence_cell_20261230.qualify import episode_pair, array_hash
    from consumer import write_json
    episodes = [e for family in ("static", "markov", "forced_switch")
                for pair in range(128, 256) for e in episode_pair(family, pair)]
    receipt = save_npz(output / "RECOVERED_FIXED_INPUTS.npz",
        inputs=np.stack([e["inputs"] for e in episodes]), truth=np.stack([e["truth"] for e in episodes]),
        observations=np.stack([e["observations"] for e in episodes]))
    if receipt["sha256"] != "5e84a9af37e05a9c4f82db3b493798d19d674758ff18d3a46296260466300b7e":
        raise AssertionError("whole regenerated input NPZ differs from original frozen bytes")
    if [int(e["truth"][-1]) for e in episodes] != data["LP_INPUT_ARRAYS"]["all_terminal_truth"].tolist():
        raise AssertionError("original terminal truth identity")
    for row in data["rows"][:-1]:
        episode = row["episode"]
        if array_hash(episodes[episode["index"]]["inputs"]) != episode["input_hash"]:
            raise AssertionError("original constrained input identity")
    write_json(output / "INPUT_RECOVERY.json", dict(receipt, episodes=768, model_steps=0))
    return episodes


def package(output, destination):
    buffer = io.BytesIO()
    members = []
    with tarfile.open(fileobj=buffer, mode="w:gz", compresslevel=1) as archive:
        for path in sorted(Path(output).rglob("*")):
            if path.is_file():
                raw = path.read_bytes()
                members.append(dict(path=str(path.relative_to(output)), bytes=len(raw), sha256=sha(raw)))
                archive.add(path, arcname=str(path.relative_to(output)), recursive=False)
    raw = buffer.getvalue()
    if len(raw) > CHUNK_BYTES * OUTPUT_SLOTS:
        raise ValueError("predeclared output slot budget exceeded; do not drop evidence")
    slots = []
    for i in range(OUTPUT_SLOTS):
        chunk = raw[i * CHUNK_BYTES:(i + 1) * CHUNK_BYTES]
        path = Path(destination) / ("ARTIFACTS.part" + str(i).zfill(2))
        path.write_bytes(chunk)
        slots.append(dict(name=path.name, used=bool(chunk), bytes=len(chunk), sha256=sha(chunk)))
    result = dict(format="Concatenate used slots in listed order to reconstruct one tar.gz",
                  whole_bytes=len(raw), whole_sha256=sha(raw), slots=slots, members=members)
    (Path(destination) / "INDEX.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result
