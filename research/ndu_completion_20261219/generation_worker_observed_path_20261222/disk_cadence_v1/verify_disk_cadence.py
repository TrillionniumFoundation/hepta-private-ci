"""Six fixed real owned-child disk cadence cases; no Cargo or model."""
import time
START = time.monotonic()
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
import types

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
OUTPUT = ROOT / "fixture_run_v1"
PYTHON = Path("/usr/bin/python3.14")
PYTHON_PIN = {"bytes":7477160,"sha256":"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
BOOT = {"reads":0,"bytes":0}
ARTIFACT = {"write_calls":0,"write_bytes":0}
LIMIT = 16 * 1024 ** 2

def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def clock(limit=70):
    need(time.monotonic()-START < limit, "cadence_fixture_deadline")


def bounded(path, cap):
    clock(80)
    path = Path(path)
    need(path.resolve(strict=True) == path,"fixture_canonical_input")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap,"fixture_regular_extent")
    def stamp(st):
        return (st.st_dev,st.st_ino,st.st_mode,st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    need(BOOT["reads"] < 256 and before.st_size+1 <= 64*1024**2-BOOT["bytes"],
         "fixture_explicit_read_budget")
    fd, primary = os.open(path,os.O_RDONLY|os.O_NOFOLLOW), None
    raw = bytearray()
    BOOT["reads"] += 1
    try:
        need(stamp(os.fstat(fd)) == stamp(before),"fixture_opened_identity")
        while True:
            clock(80)
            chunk = os.read(fd,min(65536,before.st_size+1-len(raw)))
            BOOT["bytes"] += len(chunk)
            raw.extend(chunk)
            need(len(raw) <= before.st_size,"fixture_read_extent_changed")
            if not chunk:
                break
        need(len(raw) == before.st_size and stamp(os.fstat(fd)) == stamp(before),
             "fixture_complete_read_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            if primary is None:
                raise
            primary.add_note("fixture input close: "+repr(exc))
    need(stamp(path.lstat()) == stamp(before),"fixture_final_input_identity")
    return bytes(raw)


def pin(raw):
    return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw) <= 1024**2 and "/" not in name,"fixture_metadata_bound")
    fd, primary = os.open(OUTPUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600), None
    try:
        used = 0
        while used < len(raw):
            count = os.write(fd,raw[used:])
            ARTIFACT["write_calls"] += 1
            ARTIFACT["write_bytes"] += count
            need(0 < count <= len(raw)-used and ARTIFACT["write_bytes"] <= 2*1024**2,
                 "fixture_metadata_write_budget")
            used += count
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            if primary is None:
                raise
            primary.add_note("fixture metadata close: "+repr(exc))
    return pin(raw)


def load(name, path, raw):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw,str(path),"exec"),module.__dict__)
    return module


def inventory():
    rows, total = [], 0
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_dir():
            continue
        relative = path.relative_to(OUTPUT).as_posix()
        need(not path.is_symlink(),"fixture_no_output_symlink")
        raw = bounded(path,3*1024**2)
        rows.append({"path":relative,"kind":"regular",**pin(raw)})
        total += len(raw)
        need(len(rows) <= 64 and total <= LIMIT,"fixture_complete_output_cap")
    return rows,total


def main():
    need(len(sys.argv)==2,"expected source-freeze SHA")
    OUTPUT.mkdir(parents=False,exist_ok=False,mode=0o700)
    result={"schema":"ndu.worker-disk-cadence-fixture.v1","passed":False,
        "cases":[],"first_error":None,"cleanup_errors":[],"new_Cargo":0,"new_models":0,
        "historical_v5_reclassified":False,
        "work":{"owner_calls_started":0,"owner_calls_returned":0,"actual_child_starts":0,
                "owner_unmetered_stdout_return_bytes":0}}
    bio=freeze=sources=None
    try:
        raw=bounded(SOURCE/"SOURCE_FREEZE.json",16384)
        need(sha256(raw).hexdigest()==sys.argv[1],"fixture_source_freeze")
        freeze=json.loads(raw)
        need(set(freeze["files"])=={"byte_inputs.py","owned_command.before.py",
             "owned_command.after.py","cadence_cases.py","verify_disk_cadence.py"},
             "fixture_exact_five_sources")
        sources={n:bounded(SOURCE/n,32768) for n in freeze["files"]}
        need(all(pin(raw)==freeze["files"][n] for n,raw in sources.items()),"fixture_source_pins")
        need(Path(sys.executable).resolve(strict=True)==PYTHON and
             pin(bounded(PYTHON,8*1024**2))==PYTHON_PIN,"fixture_fixed_python")
        bio=load("byte_inputs",SOURCE/"byte_inputs.py",sources["byte_inputs.py"])
        bio.READ_CAP,bio.WRITE_CAP,bio.METADATA_LIMIT=64*1024**2,16*1024**2,65536
        old=load("cadence_original",SOURCE/"owned_command.before.py",sources["owned_command.before.py"])
        new=load("cadence_successor",SOURCE/"owned_command.after.py",sources["owned_command.after.py"])
        cases=load("cadence_cases",SOURCE/"cadence_cases.py",sources["cadence_cases.py"])
        need(new.DISK_INTERVAL_NS==10_000_000_000,"fixed_ten_second_interval")
        for index,name in enumerate(cases.NAMES):
            row={"name":name,"attempted":True,"passed":False,"status":"incomplete"}
            result["cases"].append(row)
            cases.one(index,row,old,new,bio,OUTPUT,PYTHON,START+70,bounded,pin,result["work"])
        need(len(result["cases"])==6 and all(r["passed"] for r in result["cases"]) and
             result["work"]["owner_calls_started"]==6 and
             result["work"]["owner_calls_returned"]==3 and
             result["work"]["actual_child_starts"]==5 and
             result["work"]["owner_unmetered_stdout_return_bytes"]<=9*1024**2,
             "fixture_complete_six_cases")
        result["passed"]=True
    except BaseException as exc:
        result["first_error"]={"type":type(exc).__name__,"message":str(exc),
                              "notes":list(getattr(exc,"__notes__",[]))}
    finally:
        try:
            if sources is not None:
                need(all(bounded(SOURCE/n,32768)==raw for n,raw in sources.items()),
                     "fixture_source_after_equal")
                result["source_before_after_equal"]=True
                need(sha256(bounded(SOURCE/"SOURCE_FREEZE.json",16384)).hexdigest()==sys.argv[1]
                     and pin(bounded(PYTHON,8*1024**2))==PYTHON_PIN,"fixture_runtime_after_equal")
                result["python_before_after_equal"]=True
            if bio is not None:
                result["original_IO"]=dict(bio.IO)
                need(bio.CLEANUP==[],"fixture_original_IO_cleanup")
        except BaseException as exc:
            result["cleanup_errors"].append({"type":type(exc).__name__,"message":str(exc)})
            result["passed"]=False
            if result["first_error"] is None:
                result["first_error"]=result["cleanup_errors"][0]
    result["not_run"]=6-len(result["cases"])
    result["bootstrap_IO_before_inventory"]=dict(BOOT)
    try:
        rows,total=inventory()
        result["retained_before_metadata"]={"files":len(rows),"bytes":total}
        clock(80)
    except BaseException as exc:
        result["passed"]=False
        if result["first_error"] is None:
            result["first_error"]={"type":type(exc).__name__,"message":str(exc)}
    save("RESULT.json",result)
    rows,total=inventory()
    save("OUTPUT_MANIFEST.json",{"files":rows,"bytes":total,"manifest_excludes_itself":True})
    final,amount=inventory()
    clock(80)
    print(json.dumps({"passed":result["passed"],"cases":len(result["cases"]),
        "files":len(final),"bytes":amount,"elapsed_seconds":time.monotonic()-START,
        "bootstrap_IO_final":dict(BOOT),"metadata_write_IO":dict(ARTIFACT)}),flush=True)
    clock(80)
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
