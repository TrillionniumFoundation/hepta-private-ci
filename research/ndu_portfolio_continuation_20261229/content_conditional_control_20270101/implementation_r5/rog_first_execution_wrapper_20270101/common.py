"""Stdlib pins and create-only I/O for the unchanged R5 owner qualification."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tarfile

FREEZE_SHA = "d21d06dd8e0566665b39b7b80226b746db402a0b6934236b199a42dd4c6830b8"
GENERATION = "830cf2011f373c0c77bfbac61597786b5e3e3afb5a6d70ff336cba2184f68d6c"
CONFIG_SHA = "14b081387608c5caab9f1cba57361a013afe19e8443db71d36f9846b74643734"
SUPERVISOR_SHA = "93f7bdc11eb7f1fc60ef07683aa40f2c3680a1b6616106c3beefafa3d5375278"
REL = "research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/implementation_r5"
ENTRY = REL + "/run_qualification.py"
SPEC = REL + "/INPUT_SPEC.json"
SPEC_PIN = dict(bytes=3302,sha256="ab87309d51743ee82b8fe00c3d632d683a42c3b648315f60135b3b1075429757")
FILE_CAP = 4*1024**2
LIMITS = dict(science_seconds=240,child_seconds=120,tree_seconds=300,h_seconds=360,
              cpus=1,threads=1,as_bytes=16*1024**3,memory_max_bytes=2*1024**3,
              cpu_quota_percent=100,nice=15)


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def decoded(raw):
    def pairs(items):
        result = {}
        for key,value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:
        (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def relative(name):
    if type(name) is not str:
        raise ValueError("string relative member")
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path)!=name or "\0" in name or name==".":
        raise ValueError("canonical relative member")
    return path


def read(path,expected=None,maximum=FILE_CAP,empty=False):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular nonsymlink file: "+str(path))
    before = path.stat()
    if not (0 if empty else 1)<=before.st_size<=maximum:
        raise ValueError("bounded regular file: "+str(path))
    raw = path.read_bytes()
    after = path.stat()
    if len(raw)!=before.st_size or any(getattr(before,k)!=getattr(after,k)
            for k in ("st_dev","st_ino","st_size","st_mtime_ns")):
        raise ValueError("file changed during read: "+str(path))
    if expected is not None and identity(raw)!=expected:
        raise ValueError("frozen identity differs: "+str(path))
    return raw


def put(path,raw,maximum=FILE_CAP):
    path = Path(path)
    if type(raw) is not bytes or len(raw)>maximum:
        raise ValueError("bounded create-only bytes")
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as stream:
        if stream.write(raw)!=len(raw):
            raise OSError("short write")
        stream.flush(); os.fsync(stream.fileno())
    if read(path,maximum=maximum,empty=True)!=raw:
        raise ValueError("create-only readback")
    return identity(raw)


def write(path,value):
    return put(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())


def source_pins(raw):
    if identity(raw)!=dict(bytes=27245,sha256=FREEZE_SHA):
        raise ValueError("exact published R5 source freeze")
    frozen = decoded(raw)
    if (frozen["schema"]!="hepta.content-dominance-source.v1"
            or frozen["source_generation"]!=GENERATION or len(frozen["files"])!=116
            or sum(p["bytes"] for p in frozen["files"].values())!=828609):
        raise ValueError("116-source R5 identity")
    body = {k:v for k,v in frozen.items() if k!="source_generation"}
    if identity(canonical(body))["sha256"]!=GENERATION:
        raise ValueError("canonical R5 generation")
    expected = {"SOURCE_FREEZE.json":identity(raw)}
    for name,pin in frozen["files"].items():
        relative(name)
        if name in expected or set(pin)!={"bytes","sha256"} or type(pin["bytes"]) is not int:
            raise ValueError("unique exact source map")
        if not 0<pin["bytes"]<=131072 or not re.fullmatch("[0-9a-f]{64}",pin["sha256"]):
            raise ValueError("bounded source pin")
        expected[name] = pin
    return frozen,expected


def unpack(raw,expected_archive,destination):
    if identity(raw)!=expected_archive or len(raw)>524288:
        raise ValueError("exact bounded locally assembled R5 archive")
    destination = Path(destination)
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
        members = archive.getmembers()
        if len(members)!=117 or len({x.name for x in members})!=117:
            raise ValueError("117 unique regular source archive members")
        for member in members:
            relative(member.name)
            if not member.isfile() or member.issym() or member.islnk():
                raise ValueError("no archive directories, links or special files")
        frozen,expected = source_pins(archive.extractfile("SOURCE_FREEZE.json").read(27246))
        if {x.name for x in members}!=set(expected) or sum(x.size for x in members)!=855854:
            raise ValueError("exact source payload and uncompressed size")
        destination.mkdir(mode=0o700,exist_ok=False)
        for member in members:
            body = archive.extractfile(member).read(131073)
            if identity(body)!=expected[member.name] or len(body)!=member.size:
                raise ValueError("source member differs")
            put(destination/member.name,body)
    return frozen,expected


def mappings(plan,config,spec):
    if (plan["schema"]!="hepta.content-dominance-rog-plan.v1" or plan["limits"]!=LIMITS
            or set(config)!={"original_inputs","python"} or plan["python"]!=config["python"]
            or plan["original_inputs"]!=config["original_inputs"]
            or plan["automatic_scientific_retry"] is not False
            or plan["prior_R4_or_cloud_run_replayed"] is not False
            or spec["schema"]!="hepta.content-dominance-inputs.v1"
            or len(spec["files"])!=17 or sum(p["bytes"] for p in spec["files"].values())!=859559
            or set(config["original_inputs"])!=set(spec["files"])
            or spec["future_target_files"]!=[]):
        raise ValueError("R5 exact 17-input source-only wrapper contract")
    original = {}
    for name,pin in spec["files"].items():
        relative(name)
        path = Path(config["original_inputs"][name])
        if not path.is_absolute() or ".." in path.parts:
            raise ValueError("original observed absolute input path")
        original[name] = (path,pin)
    return original


def snapshots(mapping):
    observed = {}
    for name,(path,pin) in sorted(mapping.items()):
        try:
            observed[name] = identity(read(path,maximum=max(FILE_CAP,pin["bytes"])))
        except BaseException as error:
            observed[name] = dict(error_type=type(error).__name__,error=str(error)[:512])
    return observed,observed=={name:pin for name,(_,pin) in mapping.items()}


def exact_namespace(root,expected):
    actual,links = set(),[]
    for path in Path(root).rglob("*"):
        name = str(path.relative_to(root))
        if path.is_symlink():
            links.append(name)
        elif path.is_file():
            actual.add(name)
    return dict(matches_expected=actual==set(expected) and not links,
                missing=sorted(set(expected)-actual),unexpected=sorted(actual-set(expected)),symlinks=links)
