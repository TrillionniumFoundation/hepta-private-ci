"""Independent byte oracle. Standard library only; no candidate/NumPy import."""
import ast
import hashlib
import math
import struct
import zipfile

def need(ok, message):
    if not ok:
        raise AssertionError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def synthetic():
    defs = {
        "small64": (64, lambda i: (i % 17 - 8) / 8),
        "span6000": (6000, lambda i: ((13 * i) % 257 - 128) / 16),
        "cold128": (128, lambda i: (i % 9 - 4) / 4),
    }
    return {name: b"".join(struct.pack("<f", f(i)) for i in range(n))
            for name, (n, f) in defs.items()}

def npy(data):
    need(type(data) is bytes and data[:6] == b"\x93NUMPY", "NPY magic")
    version = data[6:8]
    need(version in {b"\x01\x00", b"\x02\x00"}, "NPY version")
    size_bytes = 2 if version == b"\x01\x00" else 4
    need(len(data) >= 8 + size_bytes, "NPY size field")
    n = int.from_bytes(data[8:8 + size_bytes], "little")
    offset = 8 + size_bytes + n
    need(0 < n <= 65536 and offset <= len(data), "NPY header bound")
    header = data[8 + size_bytes:offset]
    need(header.endswith(b"\n"), "header terminator")
    h = ast.literal_eval(header.decode("latin1"))
    need(type(h) is dict and set(h) == {"descr", "fortran_order", "shape"},
         "header fields")
    need(type(h["descr"]) is str and type(h["fortran_order"]) is bool,
         "simple dtype and order")
    need(type(h["shape"]) is tuple and
         all(type(x) is int and x >= 0 for x in h["shape"]), "shape")
    body = data[offset:]
    if h["descr"] in {"<f4", "<f8"}:
        width = 4 if h["descr"] == "<f4" else 8
        need(len(body) == math.prod(h["shape"]) * width, "float payload")
    return dict(version=list(version), dtype=h["descr"], shape=list(h["shape"]),
                fortran=h["fortran_order"], offset=offset, payload=body)

def projection(manifest, bodies, expected):
    need(set(expected) == {t["name"] for t in manifest["tensors"]}, "tensor set")
    observations = []
    for t in manifest["tensors"]:
        chunks, offset, nonzero = [], 0, 0
        for c in t["chunks"]:
            body = bodies[c["sha256"]]
            need(len(body) == c["file_bytes"] and sha(body) == c["sha256"],
                 "physical chunk identity")
            a = npy(body)
            need(a["version"] == [1, 0] and a["dtype"] == "<f4"
                 and not a["fortran"] and a["shape"] == [c["count"]], "chunk format")
            need(c["offset"] == offset, "coverage")
            values = [v for (v,) in struct.iter_unpack("<f", a["payload"])]
            need(all(math.isfinite(v) for v in values), "finite values")
            nz = sum(v != 0 for v in values)
            need(nz == c["nonzero"], "chunk nonzero")
            nonzero += nz
            offset += c["count"]
            chunks.append(a["payload"])
        body = b"".join(chunks)
        need(body == expected[t["name"]], "independent expected scalar bytes")
        need(sha(body) == t["payload_sha256"], "aggregate payload")
        need(offset == t["numel"] == len(body) // 4, "scalar count")
        need(nonzero == t["nonzero"], "tensor nonzero")
        observations.append(dict(name=t["name"], bytes=len(body), sha256=sha(body),
                                 chunks=len(chunks), nonzero=nonzero))
    return observations

def retained(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        need(len(names) == len(set(names)), "duplicate NPZ name")
        need(all(not n.startswith("/") and ".." not in n.split("/")
                 and n.endswith(".npy") for n in names), "NPZ members")
        arrays = {n[:-4]: npy(z.read(n)) for n in names}
    floats = {n:a for n,a in arrays.items() if a["dtype"] in {"<f4", "<f8"}}
    need(sum(a["dtype"] == "<f4" for a in floats.values()) == 19, "19 F32")
    need(sum(a["dtype"] == "<f8" for a in floats.values()) == 2, "2 F64")
    r = floats["readout"]
    need(r["shape"] == [28,71] and r["dtype"] == "<f4"
         and not r["fortran"], "readout contract")
    return floats

def models(path0, path1):
    left, right = retained(path0), retained(path1)
    need(set(left) == set(right), "model array names")
    index, identities = 8 * 71 + 70, []
    for name in sorted(left):
        a, b = left[name], right[name]
        need((a["dtype"],a["shape"],a["fortran"]) ==
             (b["dtype"],b["shape"],b["fortran"]), "array contract")
        p, q = a["payload"], b["payload"]
        if name == "readout":
            need(p[index*4:(index+1)*4] == struct.pack("<f",0.0), "old value")
            need(q[index*4:(index+1)*4] == struct.pack("<f",1/16), "new value")
            need(p[:index*4] == q[:index*4] and
                 p[(index+1)*4:] == q[(index+1)*4:], "single scalar edit")
        else:
            need(p == q, "other parameter bytes unchanged")
        identities.append(dict(name=name,dtype=a["dtype"],shape=a["shape"],
                               bytes=len(p),model0_sha256=sha(p),model1_sha256=sha(q)))
    return left["readout"]["payload"], right["readout"]["payload"], identities
