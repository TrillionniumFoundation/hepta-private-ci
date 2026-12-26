"""Fixed v4 independent-record wire format. No model or QP implementation."""
import hashlib
import json
import re
import struct

MAGIC=b"GTQPF4\r\n"
HEADER=struct.Struct("<8sB3xIQQQ32s32s")
METADATA_CAP=2048
RAW_RECORD_CAP=64<<20
PHYSICAL_ROLE_CAP=256<<20
PHYSICAL_CHANNEL_CAP=64<<20
LOGICAL_ROLE_CAP=1<<30
LOGICAL_CHANNEL_CAP=64<<20
FRAME_COUNT_CAP=1<<20
CHANNEL_COUNT_CAP=33
FRAME_CAP=HEADER.size+METADATA_CAP+RAW_RECORD_CAP
WIRE_SCHEMA="hepta.qp-record-frame.v4"


def positive_limit(value,maximum,allow_zero=False):
    if type(value) is not int or value<0 or (value==0 and not allow_zero) or value>maximum:
        raise ValueError("A fixed bounded integer limit is required")
    return value


def channel_name(value):
    if type(value) is not str or re.fullmatch("[a-z0-9_-]{1,128}",value) is None:
        raise ValueError("Fixed safe channel name required")
    return value


def artifact_name(value):
    if (type(value) is not str or not value or len(value)>256 or "\\" in value
            or value.startswith("/") or any(ord(c)<32 for c in value)
            or any(p in ("",".","..") for p in value.split("/"))
            or value in ("journal.jsonl","records.hqf")):
        raise ValueError("Safe distinct logical artifact name required")
    return value


def metadata_bytes(value):
    if type(value) is not dict or set(value)!={"channel","kind","name","record_index","event_sequence"}:
        raise ValueError("Exact frame metadata fields required")
    channel_name(value["channel"])
    for key in ("record_index","event_sequence"):
        if type(value[key]) is not int or not 0<=value[key]<FRAME_COUNT_CAP:
            raise ValueError("Bounded local record/event sequence required")
    if value["kind"]=="event":
        if value["name"]!="journal.jsonl":
            raise ValueError("An event belongs to the logical journal")
    elif value["kind"]=="artifact":
        artifact_name(value["name"])
    else:
        raise ValueError("Unknown frame kind")
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,
                    separators=(",",":"))+"\n").encode("utf-8")
    if len(raw)>METADATA_CAP:
        raise ValueError("Frame metadata cap")
    return raw


def digest(raw):
    return hashlib.sha256(raw).digest()


def _runtime_file_record(path):
    from pathlib import Path
    p=Path(path).resolve(strict=True)
    size=p.stat().st_size
    if not p.is_file() or size>64<<20:
        raise ValueError("Bounded normal runtime file required")
    value=hashlib.sha256()
    total=0
    with p.open("rb") as f:
        for block in iter(lambda:f.read(65536),b""):
            total+=len(block)
            if total>64<<20:
                raise ValueError("Runtime file exceeds the identity read bound")
            value.update(block)
    if total!=size:
        raise ValueError("Runtime file changed during identity read")
    return {"path":str(p),"bytes":size,"sha256":value.hexdigest()}


def _zlib_module_identity(executable):
    """Normal ModuleSpec/loader binding, including the CPython built-in case."""
    import importlib.machinery
    from pathlib import Path
    import sys
    import zlib
    spec=getattr(zlib,"__spec__",None)
    if (zlib.__name__!="zlib" or type(spec) is not importlib.machinery.ModuleSpec
            or spec.name!="zlib" or spec.submodule_search_locations is not None
            or getattr(zlib,"__loader__",None) is not spec.loader):
        raise ValueError("The actual zlib module/spec/loader identity differs")
    builtin="zlib" in sys.builtin_module_names
    if spec.origin=="built-in":
        if (spec.loader is not importlib.machinery.BuiltinImporter or not builtin
                or spec.has_location is not False or hasattr(zlib,"__file__")):
            raise ValueError("The actual built-in zlib identity is inconsistent")
        module={"kind":"built-in","module":"zlib","origin":"built-in",
            "loader_module":spec.loader.__module__,"loader_name":spec.loader.__qualname__,
            "in_builtin_module_names":True,"has_location":False,
            "executable":dict(executable)}
        return module,None
    filename=getattr(zlib,"__file__",None)
    if (type(spec.loader) is not importlib.machinery.ExtensionFileLoader or builtin
            or spec.has_location is not True or type(filename) is not str
            or type(spec.origin) is not str
            or Path(filename).resolve(strict=True)!=Path(spec.origin).resolve(strict=True)):
        raise ValueError("The actual zlib extension identity is inconsistent")
    extension=_runtime_file_record(filename)
    module={"kind":"extension","module":"zlib","origin":str(Path(spec.origin).resolve()),
        "loader_module":type(spec.loader).__module__,"loader_name":type(spec.loader).__qualname__,
        "in_builtin_module_names":False,"has_location":True,"file":dict(extension)}
    return module,extension


def environment_identity():
    import sys
    import zlib
    from pathlib import Path
    if sys.platform!="linux":
        raise ValueError("The declared codec profile requires Linux module mapping")
    executable=_runtime_file_record(sys.executable)
    module,extension=_zlib_module_identity(executable)
    with Path("/proc/self/maps").open("rb") as f:
        maps=f.read((1<<20)+1)
    if len(maps)>1<<20:
        raise ValueError("Bounded process mapping identity")
    paths=set()
    for line in maps.decode("utf-8").splitlines():
        parts=line.split(maxsplit=5)
        if (len(parts)==6 and parts[5].startswith("/")
                and Path(parts[5]).name.startswith(("libz.so","libz-ng.so"))):
            paths.add(parts[5])
    if len(paths)>16:
        raise ValueError("Bounded mapped zlib file count")
    mapped=[_runtime_file_record(path) for path in sorted(paths)]
    return {"wire_schema":WIRE_SCHEMA,"python":sys.version,
        "executable":executable,"zlib_module":module,
        "zlib_version":zlib.ZLIB_VERSION,"zlib_runtime_version":zlib.ZLIB_RUNTIME_VERSION,
        "zlib_extension_path":None if extension is None else extension["path"],
        "zlib_extension_sha256":None if extension is None else extension["sha256"],
        "mapped_named_libz":mapped,
        "mapped_named_libz_observation":"present" if mapped else "none_observed",
        "empty_mapping_does_not_prove_static_linking":True,
        "zlib_level":1,"zlib_wbits":15,"cross_record_dictionary":False,
        "raw_fallback_if_compressed_not_smaller":True}
