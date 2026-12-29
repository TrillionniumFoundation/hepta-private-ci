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


def inspect_proposal(base, tag, expected, src):
    d = REFERENCE[tag][0]
    art = (base / "proposal" / "candidate").read_bytes()
    ds = (base / "proposal" / "dataset").read_bytes()
    key = (base / "state" / "key-2").read_bytes()
    with zipfile.ZipFile(src / "results" / tag / "weights.npz") as z:
        old = array(z, "head", "<f4", (28, d+1), 28*(d+1)*4)
    receipt = expected["receipt"]
    require(ds[:8] == b"HCSNDAT1" and ds[8:40].hex() == receipt["bundle"] and
            ds[40:72].hex() == receipt["checkpoint"] and ds[72:76] == struct.pack("<f", .75)
            and ds[76:] == key and len(key) == 4*d, "dataset")
    require(art[:8] == b"HCSNCAN1" and art[8:16] == struct.pack("<Q", 2), "generation")
    require(art[16:48].hex() == receipt["bundle"] and art[80:112].hex() == sha(old)
            and art[112:144].hex() == sha(ds), "artifact input pin")
    idx = 8*(d+1)+d
    require(int.from_bytes(art[208:216], "little") == idx and len(art) == 216+len(old), "shape")
    new = art[216:]
    require(len(old) == (d+1)*28*4 and old[:4*idx] == new[:4*idx] and
            old[4*idx+4:] == new[4*idx+4:] and old != new, "one bias only")

    def f32(x):
        return struct.unpack("<f", struct.pack("<f", x))[0]

    def evaluate(h):
        y = 0.
        row = struct.unpack_from(f"<{d+1}f", h, (d+1)*8*4)
        for x, w in zip(struct.unpack(f"<{d}f", key), row[:-1], strict=True):
            y = f32(y + f32(x*w))
        return f32(y + row[-1]), row[-1]

    y0, b0 = evaluate(old)
    y1, b1 = evaluate(new)
    delta = max(-.125, min(.125, f32(.75-y0)))
    require(b1 == f32(b0 + delta) and abs(.75-y1) < abs(.75-y0), "local response")
    require(int(abs(f32(y0*2**24))+.5) * (1 if y0 >= 0 else -1) == receipt["drive_q24"][0],
            "PRED coordinate")
    r = expected["update"]["proposal"]["artifact"]
    require(sha(art) == r["candidate"] and sha(new) == r["candidate_head"] and
            f32(r["old_score"]) == y0 and f32(r["new_score"]) == y1, "proposal binding")
    return dict(old=y0, new=y1, original_bias=b0, proposed_bias=b1, changed=1)


def trial(binary, src, row, tag):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        meta = create(binary, src, row, tag, root)
        results = {}
        for mode in ["frozen", "proposal"]:
            print("mode", tag, mode, file=sys.stderr, flush=True)
            base = root / mode
            shutil.copytree(root / "model", base / "model")
            (base / "state").mkdir()
            (base / "proposal").mkdir()
            start = time.monotonic()
            first = child(binary, base, tag, "seed", mode)
            journal = base / "state" / "journal"
            old_journal = journal.read_bytes()
            second = child(binary, base, tag, "resume", mode, ack=first)
            existing = snapshot(base)
            cold = child(binary, base, tag, "verify", mode, ack=second)
            elapsed = time.monotonic()-start
            require(existing == snapshot(base) and snapshot(base / "model") == meta["files"], "cold writes")
            require(first["receipt"] == second["replayed"] and second["receipt"] == cold["replayed"] and
                    second["frontier"] == cold["frontier"] and cold["new_model_calls"] == 0, "replay")
            require(second["receipt"]["prediction_q24"] == first["frontier"]["trace_q24"], "trace input")
            for seq, step in enumerate([first, second], start=1):
                require(step["new_model_calls"] == 1 and step["frontier"]["sequence"] == seq, "dispatch")
                require(step["receipt"]["checkpoint"] == step["frontier"]["checkpoint"]
                        and step["receipt"]["deny_all"], "commit")
            for step in (first, second, cold):
                u = step["update"]
                require(u["live_generation"] == 1 and u["snapshot_unchanged"] and u["port_calls"] ==
                        int(mode == "proposal"), "mode")
            negative = {}
            review = None
            cases = [("role", "journal binding"), ("stale", "frontier mismatch"),
                     ("physical", "frontier mismatch"), ("key", "frontier mismatch"),
                     ("rollback", "journal binding")]
            if mode == "proposal":
                review = inspect_proposal(base, tag, second, src)
                require(cold["update"]["proposal"] == second["update"]["proposal"]["artifact"], "readback")
                cases.extend([("candidate", "candidate mismatch"), ("dataset", "dataset mismatch")])
            else:
                require(not list((base / "proposal").iterdir()), "frozen dispatch")
            for k, why in cases:
                damaged = root / (mode + "-" + k)
                shutil.copytree(base, damaged)
                which, ack = mode, second
                if k == "role":
                    which = "proposal" if mode == "frozen" else "frozen"
                elif k == "stale":
                    ack = first
                elif k == "rollback":
                    (damaged / "state" / "journal").write_bytes(old_journal)
                elif k in ("key", "physical"):
                    flip(damaged / "state" / ("key-2" if k == "key" else "pairs-2"))
                else:
                    flip(damaged / "proposal" / k)
                before = snapshot(damaged)
                negative[k] = child(binary, damaged, tag, "verify", which, ack=ack, reason=why)
                require(snapshot(damaged) == before, ("refusal changed files", k))
                shutil.rmtree(damaged)
            results[mode] = dict(first=first, second=second, cold=cold, seconds=elapsed, files=existing,
                                 refusal=negative, candidate_check=review)
        for phase in ("first", "second"):
            x, y = [results[m][phase]["frontier"] for m in ("proposal", "frozen")]
            require(x["definition"] != y["definition"] and x["head"] == y["head"] and
                    x["trace_q61"] == y["trace_q61"] and x["key"] == y["key"] and
                    x["physical"] == y["physical"], "only role mode should differ")
        return dict(size=tag, metadata=meta, roles=results)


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
