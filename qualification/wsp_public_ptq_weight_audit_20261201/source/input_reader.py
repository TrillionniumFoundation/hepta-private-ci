"""DRAFT exact input reader for three public author artifacts, without model code."""
import hashlib
import io
from pathlib import Path
import stat
import zipfile

PINS = {
    "float32_folded.npz": (84126, "296deb8edbc5fcc36aa3f01296702b382259c14837b3def6ed392ef7e0fa4e76"),
    "rtn_int4.npz": (85796, "1817cb09157236e919fd024a52b930966722a0e3eb7a19e1a971b4205eb2ce40"),
    "opus_int4.txt": (25941, "9592b96d65c800606ef808cc39f0031ad9e55c1998346a531c28df9afed67023"),
}
LAYERS = ("conv1", "conv2", "conv3", "conv4", "fc")


def load_three(np, root, budget, save):
    raw = {}
    for name, (size, digest) in PINS.items():
        budget()
        path = Path(root) / name
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_size != size:
            raise ValueError("exact regular input extent: " + name)
        with path.open("rb") as stream:
            data = stream.read(size + 1)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("whole original input: " + name)
        raw[name] = data
    save("INPUTS_AUTHENTICATED", {n: {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in raw.items()})
    save("INPUT_ORIGINAL_BYTES", raw)
    # All three whole identities precede any NPZ, array or stored-edit parsing.
    layers = []
    for name, fields in (("float32_folded.npz", ("weight", "bias")),
                         ("rtn_int4.npz", ("q", "scale", "bias"))):
        expected = {n + "." + k for n in LAYERS for k in fields}
        with zipfile.ZipFile(io.BytesIO(raw[name])) as archive:
            members = archive.infolist()
            if len(members) != len(expected) or {x.filename for x in members} != {k + ".npy" for k in expected}:
                raise ValueError("exact original NPZ members")
            if any(x.is_dir() or x.file_size > 2**20 for x in members) or sum(x.file_size for x in members) > 4*2**20:
                raise ValueError("bounded original NPZ payload")
            if archive.testzip() is not None:
                raise ValueError("original NPZ CRC")
        budget()
        with np.load(io.BytesIO(raw[name]), allow_pickle=False) as archive:
            if set(archive.files) != expected:
                raise ValueError("exact logical array keys")
            decoded = {}
            for key in sorted(expected):
                budget()
                value = archive[key]
                save("ARRAY_MEMBER_RETURNED_" + name + "_" + key, value)
                decoded[key] = value
        layers.append({n: {k: decoded[n + "." + k] for k in fields} for n in LAYERS})
        save("ARRAY_DECODE_RETURNED_" + name, layers[-1])
        budget()
    return layers[0], layers[1], raw["opus_int4.txt"].decode("utf-8")
