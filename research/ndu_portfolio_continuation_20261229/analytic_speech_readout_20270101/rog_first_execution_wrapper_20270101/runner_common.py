"""Stdlib identities and create-only I/O for the frozen speech ROG wrapper."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tarfile

FILE_CAP = 4 * 1024**2
SOURCE_COUNT, SOURCE_BYTES = 36, 227917
FREEZE_SHA = "9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474"
INPUT_SHA = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"
TAR_SHA = "a0c56512222b37b59f99b7759b74736a81f456a83196f37df3b1b8cf5cb2d887"
SUPERVISOR_SHA = "93f7bdc11eb7f1fc60ef07683aa40f2c3680a1b6616106c3beefafa3d5375278"
ENTRY = "research/ndu_portfolio_continuation_20261229/analytic_speech_readout_20270101/run_readout.py"
INPUT_NAMES = {"INPUT_MANIFEST.json", "image.pt", "image.config.json", "speech.pt", "speech.config.json",
    *("image."+s+".u8" for s in ("train","validation","test")),
    *("speech."+s+".s16le" for s in ("train","validation","test")),
    *("speech."+s+".valid.u32le" for s in ("train","validation","test"))}


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def decode(raw):
    def pairs(items):
        result = {}
        for k,v in items:
            if k in result:
                raise ValueError("duplicate JSON field")
            result[k] = v
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))


def regular(path, expected=None, cap=FILE_CAP, empty=False):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular nonsymlink file required: "+str(path))
    before = path.stat()
    if not (0 if empty else 1) <= before.st_size <= cap:
        raise ValueError("bounded exact file: "+str(path))
    raw = path.read_bytes()
    after = path.stat()
    if len(raw) != before.st_size or any(getattr(before,k) != getattr(after,k)
            for k in ("st_dev","st_ino","st_size","st_mtime_ns")):
        raise ValueError("file changed during read: "+str(path))
    if expected is not None and identity(raw) != expected:
        raise ValueError("pinned file identity differs: "+str(path))
    return raw


def write_once(path, raw):
    path = Path(path)
    if type(raw) is not bytes or len(raw) > FILE_CAP:
        raise ValueError("bounded create-only document")
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short create-only write")
        stream.flush(); os.fsync(stream.fileno())
    if regular(path,empty=True) != raw:
        raise ValueError("create-only readback differs")
    return identity(raw)


def document(path, value):
    return write_once(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())


def relative(name):
    p = Path(name)
    if (type(name) is not str or not name or p.is_absolute() or ".." in p.parts
            or str(p) != name or name in (".","..") or "\x00" in name):
        raise ValueError("canonical relative member")
    return p


def source_expected(raw):
    if identity(raw) != {"bytes":9117,"sha256":FREEZE_SHA}:
        raise ValueError("exact original speech source-freeze bytes")
    frozen = decode(raw)
    if (frozen["schema"] != "hepta.analytic-speech-readout-source.v1"
            or len(frozen["files"]) != SOURCE_COUNT or frozen["entry"] != ENTRY
            or sum(r["bytes"] for r in frozen["files"]) != SOURCE_BYTES
            or (frozen["scientific_seconds"],frozen["tree_seconds"],frozen["external_seconds"]) != (450,540,600)
            or frozen["automatic_scientific_retry"] is not False):
        raise ValueError("original 36-source and timing contract")
    result = {"SOURCE_FREEZE.json":identity(raw)}
    for row in frozen["files"]:
        name = "science_repo/"+str(relative(row["path"]))
        if name in result or type(row["bytes"]) is not int or not 0 < row["bytes"] <= FILE_CAP:
            raise ValueError("unique bounded frozen source path field")
        if type(row["sha256"]) is not str or not re.fullmatch("[0-9a-f]{64}",row["sha256"]):
            raise ValueError("source SHA256")
        result[name] = {k:row[k] for k in ("bytes","sha256")}
    return frozen,result


def unpack_sources(raw, destination):
    if identity(raw) != {"bytes":73766,"sha256":TAR_SHA}:
        raise ValueError("original source tar identity")
    destination = Path(destination)
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
        members = archive.getmembers()
        if not 37 <= len(members) <= 128 or len({m.name for m in members}) != len(members):
            raise ValueError("bounded unique source archive")
        for m in members:
            relative(m.name)
            if not (m.isfile() or m.isdir()) or m.issym() or m.islnk():
                raise ValueError("no archive links or special files")
        item = archive.getmember("SOURCE_FREEZE.json")
        if not item.isfile() or item.size != 9117:
            raise ValueError("source freeze archive entry")
        frozen,expected = source_expected(archive.extractfile(item).read())
        if {m.name for m in members if m.isfile()} != set(expected):
            raise ValueError("exact source payload namespace")
        dirs = {str(p) for name in expected for p in Path(name).parents if str(p) != "."}
        if any(m.name not in dirs for m in members if m.isdir()):
            raise ValueError("unexpected source directory")
        if sum(m.size for m in members if m.isfile()) > 262144:
            raise ValueError("uncompressed source bound")
        destination.mkdir(mode=0o700,exist_ok=False)
        for m in members:
            if m.isdir():
                (destination/m.name).mkdir(mode=0o700,parents=True,exist_ok=True)
            else:
                body = archive.extractfile(m).read(FILE_CAP+1)
                if len(body) != m.size or identity(body) != expected[m.name]:
                    raise ValueError("source member bytes")
                write_once(destination/m.name,body)
    return frozen,expected


def mappings(plan, manifest):
    if (plan["schema"] != "hepta.analytic-readout-rog-plan.v1"
            or manifest["schema"] != "hepta-private-input-manifest-v1"
            or len(manifest["files"]) != 15 or manifest["total_bytes"] != 3321815
            or plan["automatic_scientific_retry"] is not False
            or plan["replay_prior_cloud_request"] is not False
            or plan["original_input_copy_performed"] is not False):
        raise ValueError("new original-input-only wrapper plan")
    rows = {r["name"]:r for r in manifest["files"]}
    if set(rows) != INPUT_NAMES | {"SOURCE.tar.gz"}:
        raise ValueError("exact 14 inputs plus original source archive")
    original = {}
    for name in INPUT_NAMES:
        row = rows[name]
        if Path(row["path"]) != Path(plan["input_root"])/name:
            raise ValueError("original manifest path differs from fixed input root")
        original[name] = (Path(row["path"]),{k:row[k] for k in ("bytes","sha256")})
    archive = rows["SOURCE.tar.gz"]
    if archive != plan["source_archive"] or archive["sha256"] != TAR_SHA or archive["bytes"] != 73766:
        raise ValueError("original archive locator and identity")
    if sum(pin["bytes"] for _,pin in original.values()) != 3248049:
        raise ValueError("original 14-input total")
    return original,(Path(archive["path"]),{k:archive[k] for k in ("bytes","sha256")})


def snapshots(mapping):
    observed = {}
    for name,(path,pin) in sorted(mapping.items()):
        try:
            observed[name] = identity(regular(path))
        except BaseException as error:
            observed[name] = dict(error_type=type(error).__name__,error=str(error)[:512])
    expected = {name:pin for name,(_,pin) in mapping.items()}
    return observed,observed == expected
