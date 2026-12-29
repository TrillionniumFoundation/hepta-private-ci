"""Named runtime observations; no scanning, installation or model import."""
import os, sys, struct, hashlib, shutil
from pathlib import Path

TOOL_SELECTORS=("GCC_EXEC_PREFIX","COMPILER_PATH","LIBRARY_PATH","CPATH",
                "C_INCLUDE_PATH","CPLUS_INCLUDE_PATH","OBJC_INCLUDE_PATH",
                "LD_PRELOAD","LD_LIBRARY_PATH")

def pinned_inputs(e,preflight,selectors):
    if preflight.get("schema")!="ndu.hia-fp64-leaves.preflight.v1":
        raise ValueError("exact preflight schema")
    if (preflight.get("complete") is not True or preflight.get("first_error") is not None
            or preflight.get("late_errors") or preflight.get("selectors_nonempty")):
        raise ValueError("preflight not accepted")
    p=preflight["python"]
    if (sys.executable!=p["executable"] or sys.version!=p["version"]
            or sys.prefix!=p["prefix"] or sys.base_prefix!=p["base_prefix"]
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode
            or sys.platform!="linux" or os.uname().machine!="x86_64"
            or sys.byteorder!="little" or struct.calcsize("P")!=8
            or struct.calcsize("l")!=8):
        raise ValueError("actual Python/LP64 changed")
    nonempty=[name for name in tuple(selectors)+TOOL_SELECTORS if os.environ.get(name)]
    if nonempty:
        raise ValueError("nonempty execution selectors: "+repr(nonempty))
    rows=preflight["files"]
    if not 1<=len(rows)<=256 or len({x["path"] for x in rows})!=len(rows):
        raise ValueError("bounded unique preflight identities")
    py=next(row for row in rows if row["role"]=="python-executable")
    if (str(Path(sys.executable).resolve(strict=True))!=py["path"]
            or str(Path("/proc/self/exe").resolve(strict=True))!=py["path"]):
        raise ValueError("launcher/current Python image resolution changed")
    for name in ("cc1","as","collect2","ld","liblto_plugin"):
        option=("-print-file-name=liblto_plugin.so" if name=="liblto_plugin"
                else "-print-prog-name="+name)
        command=next(x for x in preflight["commands"] if x["argv"][-1]==option)
        value=command["stdout"].strip()
        resolved=value if os.path.isabs(value) else shutil.which(value,path="/usr/bin:/bin")
        if not resolved or str(Path(resolved).resolve(strict=True))!=preflight["tools"][name]["path"]:
            raise ValueError("original GCC-discovered path resolution changed: "+name)
    observed=[]
    for row in rows:
        _,actual=e.read(row["path"],row)
        observed.append(actual)
    for name in ("gcc","cc1","as","collect2","ld","liblto_plugin"):
        tool=preflight["tools"][name]
        if not any(all(tool[k]==x[k] for k in ("path","bytes","sha256","metadata_decimal"))
                   for x in observed):
            raise ValueError("tool absent from observed preflight identities")
    if not preflight["ld_version"].startswith("GNU ld "):
        raise ValueError("GNU ld identity")
    return observed

def source_guard(e,root,freeze,created):
    observed=[]
    if len(freeze["files"])!=len(created):
        raise ValueError("complete materialized source set")
    for row in freeze["files"]:
        path=Path(root)/row["filename"]
        expected=dict(row,metadata_decimal=created[row["filename"]]["metadata_decimal"])
        _,actual=e.read(path,expected,maximum=2*1024*1024)
        observed.append(actual)
    return observed

def loaded_snapshot(e,root,exclude):
    """Actual module/maps paths only; not a complete OS-read closure."""
    paths={}
    for name,module in sorted(tuple(sys.modules.items())):
        for field in ("__file__","__cached__"):
            value=getattr(module,field,None)
            if value and os.path.isfile(value):
                p=str(Path(value).resolve(strict=True))
                if p not in exclude and not Path(p).is_relative_to(root):
                    paths.setdefault(p,[]).append("module:"+name+":"+field)
    fd=os.open("/proc/self/maps",os.O_RDONLY|os.O_CLOEXEC)
    primary=None;raw=b""
    try:
        while len(raw)<=1024*1024:
            e.check();part=os.read(fd,65536)
            if not part:break
            raw+=part;e.read_bytes+=len(part)
        if len(raw)>1024*1024:raise ValueError("bounded process maps")
    except BaseException as error:
        primary=error;e.fail("maps-read",error)
    finally:
        try:os.close(fd)
        except BaseException as error:
            e.fail("maps-close",error)
            if primary is None:primary=error
    if primary is not None:raise primary
    for line in raw.decode("utf-8","strict").splitlines():
        fields=line.split(None,5)
        if len(fields)==6 and fields[-1].startswith("/"):
            value=fields[-1]
            if value.endswith(" (deleted)"):continue
            p=str(Path(value).resolve(strict=True))
            if p not in exclude and not Path(p).is_relative_to(root):
                paths.setdefault(p,[]).append("mapped-file")
    if len(paths)>256:raise ValueError("additional runtime file cap")
    rows=[]
    for p,roles in sorted(paths.items()):
        _,row=e.read(p)
        rows.append(dict(row,roles=roles))
    return {"files":rows,"maps_text":raw.decode("utf-8","strict"),
            "maps_bytes":len(raw),"maps_sha256":hashlib.sha256(raw).hexdigest(),
            "scope":"actual loaded files beyond preflight/private sources; not complete compiler OS-read closure"}

def preserve_loaded(before,after):
    indexed={x["path"]:x for x in after["files"]}
    for row in before["files"]:
        current=indexed.get(row["path"])
        if current is None or any(row[k]!=current[k] for k in
                                  ("bytes","sha256","metadata_decimal")):
            raise ValueError("pre-build loaded runtime identity changed")
