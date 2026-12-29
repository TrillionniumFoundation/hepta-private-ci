"""Offline replay. Reads pinned files as data. No imports from the model source."""
import argparse
import sys
import shutil
import time
import ast
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zipfile

STEM = "4b022b2287d34e19db6cb57604ebe4563e519f546c6a117ecd7b2c0e23de2239"
REFERENCE = {
    "0.1B": (1024, 24, "41a03b8bef369ba16e43e6dad44727caeef4a1c9032c6af6cbe34ba7c789b58c",
             "e28d5767ee48f529a786d856edeaba5470c76c559e9d5cabab4ad50061384fcd"),
    "0.5B": (2048, 30, "9608726242d8ed2666b0bb22767d1b50e2ca80a7b7502e21bf3a11715437fb32",
             "9ba5e9bbf1895deed2c974b3d6c90f1eae9e468f7cd70f8ce9c8b7ee8b7e98bd"),
    "1B": (2560, 38, "a70b49f54a0c117c788e6109436ec5736b17eccb4a3e4fcd4e16a0aa18c94304",
           "41183a61177b14fc8a1c15f86f9708e25459da5d70a79d5c27678f982245a7c5"),
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode("ascii")


def array(z, name, dtype, shape, size):
    raw = z.read(name + ".npy")
    require(raw[:8] == b"\x93NUMPY\x01\x00", "npy1")
    n = int.from_bytes(raw[8:10], "little")
    meta = ast.literal_eval(raw[10:10+n].decode("ascii"))
    require(meta == dict(descr=dtype, shape=shape, fortran_order=False), "tensor spec")
    data = raw[10+n:]
    require(len(data) == size, "tensor size")
    return data


def create(binary, src, row, tag, work):
    width, layers, archive, manifest = REFERENCE[tag]
    path = src / "results" / tag
    raw = (path / "weights.npz").read_bytes()
    spec = (path / "manifest.json").read_bytes()
    require(sha(spec) == manifest and sha(raw) == archive, "registered artifacts")
    source = json.loads(spec)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(len(z.infolist()) == 5, "field count")
        require(array(z, "version", "<i8", (), 8) == struct.pack("<q", 1), "version")
        require(array(z, "preset", "<U%d" % len(tag), (), len(tag)*4).decode("utf-32-le") == tag, "preset")
        require(array(z, "gain", "<f4", (), 4) == struct.pack("<f", .25), "gain")
        book = array(z, "book", "<f4", (4*width+1,), (4*width+1)*4)
        head = array(z, "head", "<f4", (28, width+1), 28*(width+1)*4)
    require(source["tensors"][-1] == ["head", [28, width+1], len(head)//4, sha(head)], "head")
    graph = dict(schema="offline.hcsn.fit.v1", version=1, preset=tag, gain_f32le="0000803e",
                 layers=layers, width=width, book_bytes=len(book), head_bytes=len(head),
                 encoder_algorithm="Stem.tensors/input/4-sites-per-layer/row-bias-last-head",
                 stem_py_sha256=STEM, npz_sha256=archive, manifest_sha256=manifest,
                 scalar="IEEE-754 binary32 LE C-order", physical_state="i64 Q24 [layers,2,batch,width]",
                 roles=["PERC","MEM","PRED","CTRL","VERIFY","ACT","LEARN"], proposals=4,
                 book_sha256=sha(book), head_sha256=sha(head), full_stream_sha256=source["sha256"],
                 full_bytes=source["bytes"], owner_order=["book","head"], chunk_bytes=1 << 26)
    graph_bytes = canonical(graph)
    require(row["graph"] == graph and sha(graph_bytes) == row["graph_digest"], "graph")
    m = bytes.fromhex(row["compact"]["manifest_hex"])
    require(sha(m) == row["compact"]["manifest_digest"], "registered PFT")
    stage = work / "staging"
    model = work / "model"
    stage.mkdir()
    model.mkdir()
    for root, name, block in [
        (stage, "book.f32", book), (stage, "head.f32", head),
        (model, "graph.json", graph_bytes), (model, "manifest.json", spec), (model, "pft.bin", m)
    ]:
        (root / name).write_bytes(block)
    record = child(binary, work, tag, "stage")
    require(record["graph"] == row["graph_digest"] and record["full"] == source["sha256"], "pinned release")
    shutil.rmtree(stage)
    return dict(package=record, compact_sha256=sha(m), bytes=source["bytes"],
                width=width, layers=layers, tensor_count=len(source["tensors"]),
                files=snapshot(model))


def snapshot(root):
    return {str(p.relative_to(root)): sha(p.read_bytes()) for p in sorted(root.rglob("*")) if p.is_file()}


def child(binary, work, tag, *args, ack=None, reason=None):
    p = subprocess.run([str(binary), tag, *map(str, args)], cwd=work,
                       env={"HOME": str(work), "TMPDIR": str(work)}, input=canonical(ack),
                       capture_output=True, timeout=1200)
    if reason is not None:
        require(p.returncode != 0 and not p.stdout and reason.encode() in p.stderr,
                ("unexpected negative", reason, p.returncode, p.stderr[-500:]))
        return reason
    require(p.returncode == 0 and not p.stderr, (tag, args, p.returncode, p.stderr[-640:]))
    return json.loads(p.stdout)


def flip(path):
    b = bytearray(path.read_bytes())
    b[-1] ^= 1
    path.write_bytes(b)


def check_negatives(binary, cold, root, tag, first_ack, last_ack):
    # All intentionally damaged copies are children of this fresh temporary directory.
    notes = {}
    for case, reason in [
        ("old_generation", "frontier version"), ("wrong_release", "frontier version"),
        ("wrong_model", "frontier version"), ("old_receipt", "retention mismatch"),
        ("book_byte", "PFT load"), ("head_byte", "PFT load"), ("graph_byte", "graph pin"),
        ("manifest_byte", "PFT manifest"), ("state_byte", "sidecar bytes"),
        ("missing_state", "missing sidecar"), ("payload_byte", "payload bytes"),
        ("different_payload", "native replay"), ("wrong_checkpoint", "frontier anchor"),
        ("stale_prefix", "stale frontier"), ("truncated_journal", "frontier anchor"),
        ("first_again", "genesis file"),
    ]:
        base = root / case
        shutil.copytree(cold, base)
        ack = dict(last_ack)
        model, state = base / "model", base / "state"
        block = state / (ack["state"] + ".bin")
        payload = state / (ack["payload"] + ".json")
        start = 4
        if case == "old_generation":
            ack["generation"] = 0
        elif case == "wrong_release":
            ack["release"] = "f" * 64
        elif case == "wrong_model":
            ack["model"] = "f" * 64
        elif case == "old_receipt":
            path = model / "retention.json"
            data = json.loads(path.read_bytes())
            require(data[13] == 1, "generation")
            data[13] = 0
            path.write_bytes(canonical(data))
        elif case in ("head_byte", "book_byte", "graph_byte", "manifest_byte"):
            flip(model / {"head_byte": "owner1.bin", "book_byte": "owner0.bin",
                          "graph_byte": "graph.json", "manifest_byte": "pft.bin"}[case])
        elif case == "state_byte":
            flip(block)
        elif case == "missing_state":
            block.unlink()
        elif case == "payload_byte":
            flip(payload)
        elif case == "different_payload":
            data = payload.read_bytes()
            i = data.index(b'"selected":') + len(b'"selected":')
            changed = data[:i] + str((int(chr(data[i])) + 1) % 5).encode() + data[i+1:]
            ack["payload"] = sha(changed)
            (state / (ack["payload"] + ".json")).write_bytes(changed)
        elif case == "wrong_checkpoint":
            ack["checkpoint"] = "f" * 64
        elif case == "stale_prefix":
            ack, start = first_ack, 1
        elif case == "truncated_journal":
            j = state / "journal"
            j.write_bytes(j.read_bytes()[:-1])
        elif case == "first_again":
            start, ack = 0, None
        before = snapshot(base)
        notes[case] = child(binary, base, tag, start, 0, ack=ack, reason=reason)
        require(before == snapshot(base), ("refusal wrote bytes", case))
        shutil.rmtree(base)
    return notes


def trial(binary, src, row, tag):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        metadata = create(binary, src, row, tag, root)
        warm, cold = root / "warm", root / "cold"
        for work in [warm, cold]:
            shutil.copytree(root / "model", work / "model")
            (work / "state").mkdir()
        shutil.rmtree(root / "model")
        start = time.monotonic()
        reference = child(binary, warm, tag, 0, 4)
        warm_seconds = time.monotonic() - start
        start = time.monotonic()
        first = child(binary, cold, tag, 0, 1)
        require(len(first["steps"]) == 1 and first["ack"] == first["steps"][0]["ack"], "first")
        first_files = snapshot(cold / "state")
        second = child(binary, cold, tag, 1, 3, ack=first["ack"])
        cold_seconds = time.monotonic() - start
        require(first["steps"] + second["steps"] == reference["steps"], "cold divergence")
        require(second["ack"] == reference["ack"] and len(reference["steps"]) == 4, "frontier")
        state_files = snapshot(cold / "state")
        require(snapshot(warm) == snapshot(cold), "files diverged")
        require(snapshot(cold / "model") == metadata["files"], "modified model")
        require(all(state_files[p] == s for p, s in first_files.items() if p != "journal"), "changed first sidecars")
        final = child(binary, cold, tag, 4, 0, ack=second["ack"])
        require(not final["steps"] and final["ack"] == reference["ack"] and
                snapshot(warm) == snapshot(cold), "cold duplicate changed files")
        refusals = check_negatives(binary, cold, root, tag, first["ack"], second["ack"])
        journal = cold / "state" / "journal"
        return dict(size=tag, metadata=metadata, warm_seconds=warm_seconds, cold_seconds=cold_seconds,
                    steps=reference["steps"], cold_replay=[second["recovery"], final["recovery"]],
                    warm_cold_byte_equal=True, cold_noop_unchanged=True, negative_files_unchanged=True,
                    state_files=state_files, journal_bytes=journal.stat().st_size,
                    state_bytes_per_step=next(journal.parent.glob("*.bin")).stat().st_size,
                    unchanged_on_rejection=refusals)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("binary", type=Path)
    ap.add_argument("stem", type=Path)
    ap.add_argument("shards", type=Path)
    ap.add_argument("--sha256", required=True)
    opts = ap.parse_args()
    binary, src = opts.binary.resolve(strict=True), opts.stem.resolve(strict=True)
    require(sha(binary.read_bytes()) == opts.sha256, "binary")
    require(sha((src / "stem.py").read_bytes()) == STEM, "generator")
    data = opts.shards.read_bytes()
    require(sha(data) == "08360a81db61c13bb5a7a20808a4804861c0d9c2bc3c88f8802e9cd058f96e89", "native PFT")
    shards = json.loads(data)["rows"]
    rows = []
    for tag, row in zip(REFERENCE, shards, strict=True):
        print("start", tag, file=sys.stderr, flush=True)
        rows.append(trial(binary, src, row, tag))
        print("passed", tag, file=sys.stderr, flush=True)
    print(json.dumps(dict(binary_sha256=opts.sha256, shards_sha256=sha(data), rows=rows),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
