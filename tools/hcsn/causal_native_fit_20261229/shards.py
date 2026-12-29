"""Offline replay. Reads pinned files as data. No imports from the model source."""
import argparse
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


def inspect(binary, src, files, tag):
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
    f = files / (tag + ".f32")
    require(f.stat().st_size == source["bytes"] and not f.is_symlink(), "expanded size")
    h = hashlib.sha256()
    chunks = []
    with f.open("rb") as flat:
        while block := flat.read(1 << 26):
            chunks.append(sha(block))
            h.update(block)
    require(h.hexdigest() == source["sha256"], "expanded digest")
    stamp = f.stat()
    with tempfile.TemporaryDirectory() as cwd:
        work = Path(cwd)
        for name, data in [("book.f32", book), ("head.f32", head), ("graph.json", graph_bytes),
                           ("chunks.txt", ("\n".join(chunks)+"\n").encode())]:
            (work/name).write_bytes(data)
        p = subprocess.run([str(binary), str(f), sha(graph_bytes), source["sha256"], str(width), str(layers)],
                           cwd=cwd, env={"HOME": cwd, "TMPDIR": cwd}, timeout=600, check=True,
                           stdout=subprocess.PIPE, text=True)
    final = f.stat()
    require((stamp.st_size, stamp.st_mtime_ns, stamp.st_ino) ==
            (final.st_size, final.st_mtime_ns, final.st_ino), "weight file changed")
    lines = [s.split() for s in p.stdout.splitlines()]
    require([v[0] for v in lines] == ["full","roles","compact","expanded"], "protocol")
    require(lines[-1][1:] == [str(len(source["tensors"])),str(source["bytes"])], "expansion")
    result = dict(graph=graph, graph_digest=sha(graph_bytes), chunks=chunks,
                  full_check=lines[0][1:], expanded_tensor_count=int(lines[3][1]),
                  expanded_equal_bytes=int(lines[3][2]))
    for key, count, length, layout, digest, encoded in lines[1:3]:
        require(sha(bytes.fromhex(encoded)) == digest, "manifest")
        result[key] = dict(owners=int(count), bytes=int(length), variable_layout_digest=layout,
                           manifest_digest=digest, manifest_hex=encoded)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("binary", type=Path)
    ap.add_argument("weights", type=Path)
    ap.add_argument("stem", type=Path)
    ap.add_argument("--sha256", required=True)
    args = ap.parse_args()
    binary, files, src = (p.resolve(strict=True) for p in (args.binary, args.weights, args.stem))
    require(sha(binary.read_bytes()) == args.sha256, "binary")
    require(sha((src/"stem.py").read_bytes()) == STEM, "generator")
    rows = [inspect(binary, src, files, tag) for tag in REFERENCE]
    print(json.dumps(dict(binary_sha256=args.sha256, rows=rows), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
