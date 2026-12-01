"""DRAFT local-only authentication for fixed public AdaRound4 inputs.
No downloader, model import, quantization, normalization or optimizer is here.
Original archive MD5 is the predeclared official identity; observed whole SHA256
is retained, not falsely presented as an independently published SHA256.
"""
import hashlib
import io
import os
from pathlib import Path
import stat
import tarfile
import zipfile

PINS = {
    "float32_folded.npz": (84126, "296deb8edbc5fcc36aa3f01296702b382259c14837b3def6ed392ef7e0fa4e76"),
    "rtn_int4.npz": (85796, "1817cb09157236e919fd024a52b930966722a0e3eb7a19e1a971b4205eb2ce40"),
    "val_idx.npy": (40128, "5d022908e18a0ded2d83c69668c9801b0b901b91bf5206b6ef16bfefea3ec1d5"),
}
LAYERS = ("conv1", "conv2", "conv3", "conv4", "fc")
SHAPES = {"conv1": (8,3,3,3), "conv2": (16,8,3,3), "conv3": (32,16,3,3),
          "conv4": (48,32,3,3), "fc": (10,48)}
DATA_MD5 = {
    "data_batch_1": "c99cafc152244af753f735de768cd75f",
    "data_batch_2": "d4bba439e000b95fd0a9bffe97cbabec",
    "data_batch_3": "54ebc095f3ab1f0389bbae665268c751",
    "data_batch_4": "634d18415352ddfa80567beed471001a",
    "data_batch_5": "482c414d41f54cd18b22e5b47cb7c3cb",
    "test_batch": "40351d587109b95175f43aff81a1287e",
}
ARCHIVE_MD5 = "c58f30108f718f92721af3b95e74349a"
GIT_BLOBS = {
    "float32_folded.npz": "59603f569bc5500bdb9845f3eca197022231b334",
    "rtn_int4.npz": "9ee2c9e4993225dd817e97ee1e452e36665ab492",
    "val_idx.npy": "f44d80a257d945b0c23ffcddf8be435f8114dceb",
}


def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def regular(path, cap, budget):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("bounded regular input")
        chunks, extent = [], 0
        while True:
            budget()
            chunk = stream.read(min(1 << 20, cap + 1 - extent))
            if not chunk:
                break
            chunks.append(chunk); extent += len(chunk)
            if extent > cap:
                raise ValueError("input cap")
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if extent != before.st_size or any(getattr(before,k) != getattr(after,k) for k in fields):
        raise ValueError("input changed while read")
    return b"".join(chunks)


def authenticate(root, archive_path, budget, sink):
    originals = {}
    for name, (size, sha) in PINS.items():
        raw = regular(Path(root)/name, size, budget)
        if pin(raw) != {"bytes": size, "sha256": sha}:
            raise ValueError("original public artifact: " + name)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != GIT_BLOBS[name]:
            raise ValueError("same original Git object: " + name)
        originals[name] = raw
    archive = regular(archive_path, 256 << 20, budget)
    if hashlib.md5(archive).hexdigest() != ARCHIVE_MD5:
        raise ValueError("official complete archive MD5")
    member_bytes = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        all_members = tar.getmembers()
        if len(all_members) > 64 or sum(x.size for x in all_members) > 256 << 20:
            raise ValueError("fixed public tar envelope")
        for name, md5 in DATA_MD5.items():
            budget()
            selected = [x for x in all_members if x.name == "cifar-10-batches-py/" + name]
            if len(selected) != 1 or not selected[0].isfile() or selected[0].size > 64 << 20:
                raise ValueError("one regular fixed batch")
            stream = tar.extractfile(selected[0])
            if stream is None:
                raise ValueError("batch unavailable")
            raw = stream.read((64 << 20) + 1)
            if len(raw) != selected[0].size or hashlib.md5(raw).hexdigest() != md5:
                raise ValueError("complete original batch MD5")
            member_bytes[name] = raw
    receipt = {"public_artifacts": {n: pin(b) for n,b in originals.items()},
               "archive": {**pin(archive), "md5": ARCHIVE_MD5},
               "batches": {n: {**pin(b), "md5": DATA_MD5[n]} for n,b in member_bytes.items()},
               "pickle_or_array_decode_before_this_receipt": 0}
    sink("ALL_PUBLIC_INPUT_BYTES_AUTHENTICATED", receipt)
    return originals, member_bytes


def decode_weights(np, originals, budget, sink):
    result = []
    for name, fields in (("float32_folded.npz", ("weight", "bias")),
                         ("rtn_int4.npz", ("q", "scale", "bias"))):
        keys = {n+"."+k for n in LAYERS for k in fields}
        raw = originals[name]
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if (len(z.infolist()) != len(keys) or set(z.namelist()) != {k+".npy" for k in keys}
                or z.testzip() is not None or
                any(i.is_dir() or i.file_size > 1 << 20 for i in z.infolist())):
                raise ValueError("original NPZ inventory/CRC")
        decoded = {}
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            if set(z.files) != keys:
                raise ValueError("original logical NPZ inventory")
            for key in sorted(keys):
                budget()
                value = z[key]
                sink("RETURNED_ORIGINAL_ARRAY", {"file": name, "key": key, "array": value})
                n, k = key.split(".",1)
                shape = SHAPES[n] if k in ("weight", "q") else (SHAPES[n][0],)
                dtype = np.dtype("<i4" if k == "q" else "<f4")
                if value.shape != shape or value.dtype != dtype or not np.isfinite(value).all():
                    raise ValueError("original finite array shape/type")
                if k == "q" and not ((value >= -7) & (value <= 7)).all():
                    raise ValueError("fixed four-bit original codes")
                if k == "scale" and not (value > 0).all():
                    raise ValueError("positive stored scales")
                value.flags.writeable = False
                decoded[key] = value
        result.append({n: {k: decoded[n+"."+k] for k in fields} for n in LAYERS})
    val = np.load(io.BytesIO(originals["val_idx.npy"]), allow_pickle=False)
    sink("RETURNED_ORIGINAL_VALIDATION_INDICES", val)
    if (val.dtype != np.dtype("<i8") or val.shape != (5000,) or
        len(np.unique(val)) != 5000 or val.min() < 0 or val.max() >= 50000):
        raise ValueError("original validation-index structure")
    val.flags.writeable = False
    for n in LAYERS:
        if result[0][n]["bias"].tobytes() != result[1][n]["bias"].tobytes():
            raise ValueError("stored bias identity")
    return result[0], result[1], val


def memory_open(batches, data_root, progress):
    expected = tuple("data_batch_"+str(i) for i in range(1,6)) + ("test_batch",)
    next_index = 0
    def open_batch(path, mode):
        nonlocal next_index
        if (mode != "rb" or next_index >= len(expected) or
            Path(path) != Path(data_root)/expected[next_index]):
            raise ValueError("six fixed authenticated batch reads, no reopen")
        name = expected[next_index]; next_index += 1
        progress["original_batch_pickle_opens"] = next_index
        return io.BytesIO(batches[name])
    return open_batch
