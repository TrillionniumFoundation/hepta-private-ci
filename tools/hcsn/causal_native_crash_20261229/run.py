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
    if reason == "cut":
        require(p.returncode == 86 and not p.stdout and not p.stderr, ("process stop", args, p.returncode, p.stderr[-360:]))
        return None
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


def check_ack(binary, tag, case, reply):
    before = snapshot(case)
    final = child(binary, case, tag, "check", "none", ack=reply["ack"])
    require(before == snapshot(case) and final == dict(confirmed=reply["ack"], no_new_frame=True),
            "reopening changed bytes")


def controls(binary, tag, complete, seed, root, reply, previous):
    negatives = {}
    for name, message in [
        ("empty_witness", "empty witness"), ("missing_witness", "existing file"),
        ("witness_tail", "witness open"), ("witness_checksum", "witness open"),
        ("witness_rollback", "witness frontier"), ("journal_rollback", "journal anchor"),
        ("both_rollback", "witness frontier"), ("journal_tail", "journal anchor"),
        ("journal_checksum", "journal anchor"), ("state_damage", "sidecar bytes"),
        ("state_missing", "missing sidecar"), ("payload_missing", "missing payload"),
        ("intent_damage", "intent mismatch"), ("stale_ack", "witness frontier"),
        ("old_release", "wrong release"), ("unwitnessed_tail", "unexpected journal tail"),
        ("lost_ack_plus_rollback", "journal anchor"),
    ]:
        case = root / ("negative-" + name)
        shutil.copytree(complete, case)
        ack = dict(reply["ack"])
        s = case / "state"
        j, w = s / "journal", case / "witness" / "anchors"
        b = s / (ack["state"] + ".bin")
        cmd = "check"
        if name == "empty_witness":
            w.write_bytes(b"")
        elif name == "missing_witness":
            w.unlink()
        elif name == "witness_tail":
            w.write_bytes(w.read_bytes()[:-1])
        elif name == "witness_checksum":
            flip(w)
        elif name == "journal_tail":
            j.write_bytes(j.read_bytes()[:-1])
        elif name == "journal_checksum":
            flip(j)
        elif name == "state_damage":
            flip(b)
        elif name == "state_missing":
            b.unlink()
        elif name == "payload_missing":
            (s / (ack["payload"] + ".json")).unlink()
        elif name == "intent_damage":
            flip(s / "txn-2")
        elif name == "old_release":
            ack["release"] = "f" * 64
        if name in ("witness_rollback", "both_rollback", "unwitnessed_tail"):
            shutil.copyfile(seed / "witness" / "anchors", w)
        if name in ("journal_rollback", "both_rollback", "lost_ack_plus_rollback"):
            shutil.copyfile(seed / "state" / "journal", j)
        if name in ("stale_ack", "unwitnessed_tail", "lost_ack_plus_rollback"):
            ack = previous
        if name == "lost_ack_plus_rollback":
            cmd = "retry"
        before = snapshot(case)
        negatives[name] = child(binary, case, tag, cmd, "none", ack=ack, reason=message)
        require(before == snapshot(case), ("failed writes", name))
        shutil.rmtree(case)
    return negatives


def trial(binary, src, row, tag):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        seed = root / "seed"
        seed.mkdir()
        metadata = create(binary, src, row, tag, seed)
        (seed / "state").mkdir()
        (seed / "witness").mkdir()
        start = time.monotonic()
        first = child(binary, seed, tag, "seed", "none")
        check_ack(binary, tag, seed, first)
        prior = first["ack"]
        test = lambda cwd: child(binary, cwd, tag, "retry", "none", ack=prior)
        j1 = (seed / "state" / "journal").read_bytes()
        w1 = (seed / "witness" / "anchors").read_bytes()
        cases = {}
        complete = root / "complete"
        points = ["journal"]
        if tag == "0.1B":
            shutil.copytree(seed, complete)
            expected = test(complete)
            require(not expected["journal_replayed"] and expected["witness_appended"], "baseline")
            points += ["partial-state", "ready-state", "partial-payload", "ready-payload",
                       "partial-intent", "ready-intent", "witness"]
        for point in points:
            print("cut", tag, point, file=sys.stderr, flush=True)
            case = root / point
            shutil.copytree(seed, case)
            child(binary, case, tag, "retry", point, ack=prior, reason="cut")
            j2 = (case / "state" / "journal").read_bytes()
            w2 = (case / "witness" / "anchors").read_bytes()
            journal = point in ("journal", "witness")
            witnessed = point == "witness"
            require(j2.startswith(j1) and (j2 != j1) == journal, "journal order")
            require(w2.startswith(w1) and (w2 != w1) == witnessed, "witness order")
            before = snapshot(case)
            if point == "journal" and tag == "0.1B":
                shutil.copytree(case, root / "unwitnessed")
            reply = test(case)
            require(reply["journal_replayed"] == journal and reply["witness_appended"] != witnessed and
                    reply["stale_cas_refused"] and reply["deny_all"] and reply["trimmed"] == 0,
                    ("recovery", tag, point))
            require(not list((case / "state").glob("*.part")), "orphan")
            check_ack(binary, tag, case, reply)
            if tag == "0.1B":
                require(reply["ack"] == expected["ack"] and snapshot(case) == snapshot(complete), "reference")
            else:
                shutil.copytree(case, complete)
                expected = reply
            cases[point] = dict(exit_code=86, log_advanced=journal, witness_advanced=witnessed,
                                duplicate_receipt=reply["journal_replayed"], cas=reply["witness_appended"],
                                prior_files_sha256=sha(canonical(before)), result_sha256=sha(canonical(snapshot(case))))
            shutil.rmtree(case)
        trims = []
        j = (complete / "state" / "journal").read_bytes()
        w = (complete / "witness" / "anchors").read_bytes()
        if tag == "0.1B":
            frame_bytes = len(j)-len(j1)
            for length in (1, frame_bytes//2, frame_bytes-1):
                case = root / ("torn-" + str(length))
                shutil.copytree(root / "unwitnessed", case)
                (case / "state" / "journal").write_bytes(j[:len(j1)+length])
                result = test(case)
                require(result["trimmed"] == length and not result["journal_replayed"] and
                        result["witness_appended"] and snapshot(case) == snapshot(complete), "tail repair")
                check_ack(binary, tag, case, result)
                trims.append(length)
            case = root / "partial-conflict"
            shutil.copytree(seed, case)
            path = case / "state" / (expected["ack"]["state"] + ".bin.part")
            path.write_bytes(b"bad")
            before = snapshot(case)
            child(binary, case, tag, "retry", "none", ack=prior, reason="partial conflict")
            require(snapshot(case) == before, "conflicting partial")
        negatives = controls(binary, tag, complete, seed, root, expected, prior)
        if trims:
            negatives["partial-conflict"] = "partial conflict"
        require(snapshot(complete / "model") == metadata["files"] and len(w) == len(w1)+112, "PFT/witness")
        return dict(size=tag, metadata=metadata, first=first, second=expected, files=snapshot(complete),
                    controls=negatives, seconds=time.monotonic()-start, cut_points=cases, repaired_bytes=trims,
                    journal_bytes=[len(j1), len(j)], witness_bytes=[len(w1), len(w)],
                    matched_no_crash_reference=(tag == "0.1B"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("binary", type=Path)
    ap.add_argument("stem", type=Path)
    ap.add_argument("shards", type=Path)
    ap.add_argument("release", type=Path)
    ap.add_argument("--sha256", required=True)
    opts = ap.parse_args()
    binary, src = opts.binary.resolve(strict=True), opts.stem.resolve(strict=True)
    require(sha(binary.read_bytes()) == opts.sha256, "binary")
    require(sha((src / "stem.py").read_bytes()) == STEM, "generator")
    data = opts.shards.read_bytes()
    require(sha(data) == "08360a81db61c13bb5a7a20808a4804861c0d9c2bc3c88f8802e9cd058f96e89", "native PFT")
    release = opts.release.read_bytes()
    require(sha(release) == "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2", "release")
    pins = json.loads(release)["files"]
    for tag, (_, _, a, m) in REFERENCE.items():
        require(pins["stem.py"][1] == STEM and pins[f"results/{tag}/weights.npz"][1] == a
                and pins[f"results/{tag}/manifest.json"][1] == m, "release inputs")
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
