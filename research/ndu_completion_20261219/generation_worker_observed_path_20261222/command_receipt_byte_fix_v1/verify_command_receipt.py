"""Eight real-owned-child receipt regressions; no Cargo, model or fake wait."""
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
LIMIT = 8 * 1024 ** 2
NAMES = ("R01_original_tuple_comparison_rejects","R02_fixed_tuple_byte_roundtrip",
    "R03_returned_nested_field_change_rejects","R04_saved_whitespace_change_rejects",
    "R05_returned_nan_rejects","R06_returned_positive_infinity_rejects",
    "R07_returned_negative_infinity_rejects","R08_expected_nonzero_owner_path")
MODE = ("old","fixed","field","space","nan","inf","negative_inf","nonzero")


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def clock(limit=45):
    need(time.monotonic()-START < limit, "receipt_fixture_deadline")


def bounded(path, cap):
    clock(55)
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
            clock(55)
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


class FixtureDisk:
    aggregate_limit = LIMIT

    def __init__(self, bio):
        self.bio, self.assets, self.peak = bio, OUTPUT, 0
        self.marker = OUTPUT/"marker.bin"
        bio.write_new(self.marker,b"real-stat\n")
        self.link = OUTPUT/"marker.link"
        self.link.symlink_to("marker.bin")

    def __call__(self, root):
        need(Path(root) == OUTPUT,"fixture_disk_fixed_root")
        total, entries = 0, 0
        for base, dirs, files in os.walk(OUTPUT,followlinks=False):
            clock()
            need(not any((Path(base)/n).is_symlink() for n in dirs),"fixture_directory_symlink")
            for name in files:
                entries += 1
                need(entries <= 64,"fixture_disk_file_cap")
                path = Path(base)/name
                info = path.lstat()
                need(stat.S_ISREG(info.st_mode) or
                     (path == self.link and stat.S_ISLNK(info.st_mode)
                      and os.readlink(path) == "marker.bin"),"fixture_disk_member")
                total += info.st_size
                need(total <= LIMIT,"fixture_disk_byte_cap")
        self.peak = max(self.peak,total)
        return total

    def report(self):
        identity = {"link":self.bio.stamp(self.link.lstat()),
                    "target":list(self.bio.stamp(self.marker.lstat()))}
        return {"schema":"ndu.receipt-fixture.actual-stat.v1",
                "sampled_bytes_peak":self.peak,
                "new_license_identity":identity,
                "retained_license_identities":{"fixture":identity}}


def one_case(checks, bio, meter, row, mode, deadline, work):
    clock()
    case = OUTPUT/row["name"]
    case.mkdir(mode=0o700)
    code = 1 if mode == "nonzero" else 0
    argv = [str(PYTHON),"-I","-S","-B","-c",
            "import sys; sys.stdout.write('receipt-fixture\\n'); sys.exit("+str(code)+")"]
    env = {"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONHASHSEED":"0"}
    real_run = checks.run
    saved_name = "owned.receipt.json"
    previous = len(checks.OBSERVED)

    def observe(*args, **kwargs):
        work["owned_calls_started"] += 1
        returned, primary = None, None
        try:
            returned = real_run(*args,**kwargs)
            work["owned_calls_returned"] += 1
        except BaseException as exc:
            primary = exc
            row["real_owner_exception"] = {"type":type(exc).__name__,"message":str(exc)}
        try:
            raw = bio.raw_file(case/saved_name,deadline,32768)
            original = json.loads(raw)
            need(original["returncode"] == code and original["eof"] ==
                 {"stdout":True,"stderr":True} and
                 all(original[k] is True for k in
                     ("started","wait_returned","waitpid_ECHILD","process_group_absent")) and
                 original["cleanup_error"] is None,"fixture_real_closed_child")
            need(original["passed"] is (code == 0),"fixture_actual_owner_pass_not_forged")
            bio.write_new(case/"original.receipt.json",raw)
            row["original_receipt"] = pin(raw)
            row["original_returncode"] = code
            row["original_owner_passed"] = original["passed"]
            row["real_closure_observed"] = True
        except BaseException as exc:
            row["capture_error"] = {"type":type(exc).__name__,"message":str(exc)}
            if primary is None:
                raise
            primary.add_note("fixture receipt capture: "+repr(exc))
        if primary is not None:
            raise primary
        if returned is not None:
            native = returned["receipt"]["disk_measurement"]["new_license_identity"]["link"]
            need(type(native) is tuple and len(native) == 9,"fixture_real_native_stat_tuple")
            row["returned_identity_type"] = type(native).__name__
            if mode == "field":
                returned["receipt"]["disk_measurement"]["sampled_bytes_peak"] += 1
            elif mode in ("nan","inf","negative_inf"):
                returned["receipt"]["disk_measurement"]["injected_nonfinite"] = {
                    "nan":float("nan"),"inf":float("inf"),"negative_inf":float("-inf")}[mode]
            elif mode == "space":
                path = case/saved_name
                need(path.resolve(strict=True) == path,"fixture_owned_tamper_path")
                need(1 <= bio.WRITE_CAP-bio.IO["write_bytes"],"fixture_append_reservation")
                stream, primary = path.open("ab"), None
                try:
                    count = stream.write(b" ")
                    bio.IO["write_calls"] += 1
                    bio.IO["write_bytes"] += count
                    need(count == 1 and bio.IO["write_bytes"] <= bio.WRITE_CAP,"fixture_append")
                    stream.flush()
                    os.fsync(stream.fileno())
                except BaseException as exc:
                    primary = exc
                    raise
                finally:
                    bio.close_one(stream,primary)
            return returned

    checks.run = observe
    error, value = None, None
    try:
        value = checks.command(argv,case,env,case,"owned",deadline,3,65536,meter,code)
    except BaseException as exc:
        error = exc
    finally:
        checks.run = real_run
        row["observed"] = checks.OBSERVED[-1] if len(checks.OBSERVED) > previous else None
    row["caught"] = None if error is None else {"type":type(error).__name__,"message":str(error)}
    if mode in ("fixed","nonzero"):
        need(error is None and value is not None and value[0]["stdout"] == b"receipt-fixture\n"
             and value[1]["complete"] is True,"fixture_expected_complete_command")
    elif mode in ("nan","inf","negative_inf"):
        need(type(error) is ValueError and "Out of range float values" in str(error),
             "fixture_nonfinite_rejected")
    else:
        need(type(error) is RuntimeError and str(error) == "returned_and_persisted_command_same",
             "fixture_exact_byte_rejection")
    row.update(passed=True,status="passed")
    clock()


def inventory():
    rows, total = [], 0
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_dir():
            continue
        relative = path.relative_to(OUTPUT).as_posix()
        if path.is_symlink():
            need(relative == "marker.link" and os.readlink(path) == "marker.bin","fixture_only_link")
            raw = os.readlink(path).encode()
        else:
            raw = bounded(path,1024**2)
        rows.append({"path":relative,"kind":"symlink" if path.is_symlink() else "regular",**pin(raw)})
        total += len(raw)
        need(len(rows) <= 64 and total <= LIMIT,"fixture_complete_output_cap")
    return rows,total


def main():
    need(len(sys.argv) == 2,"expected source-freeze SHA")
    OUTPUT.mkdir(parents=False,exist_ok=False,mode=0o700)
    result = {"schema":"ndu.worker-command-receipt-fixture.v1","passed":False,
        "cases":[],"first_error":None,"cleanup_errors":[],"new_Cargo":0,"new_models":0,
        "historical_v4_reclassified":False,"work":{"owned_calls_started":0,"owned_calls_returned":0}}
    bio = freeze = sources = old = new = None
    try:
        raw = bounded(SOURCE/"SOURCE_FREEZE.json",16384)
        need(sha256(raw).hexdigest() == sys.argv[1],"fixture_source_freeze")
        freeze = json.loads(raw)
        need(set(freeze["files"]) == {"byte_inputs.py","owned_command.py",
             "worker_checks.before.py","worker_checks.after.py","verify_command_receipt.py"},
             "fixture_exact_five_sources")
        sources = {n:bounded(SOURCE/n,32768) for n in freeze["files"]}
        need(all(pin(raw) == freeze["files"][n] for n,raw in sources.items()),"fixture_source_pins")
        need(Path(sys.executable).resolve(strict=True) == PYTHON and
             pin(bounded(PYTHON,8*1024**2)) == PYTHON_PIN,"fixture_fixed_python")
        bio = load("byte_inputs",SOURCE/"byte_inputs.py",sources["byte_inputs.py"])
        bio.READ_CAP, bio.WRITE_CAP, bio.METADATA_LIMIT = 64*1024**2, 4*1024**2, 32768
        load("owned_command",SOURCE/"owned_command.py",sources["owned_command.py"])
        old = load("receipt_before_checks",SOURCE/"worker_checks.before.py",sources["worker_checks.before.py"])
        new = load("receipt_after_checks",SOURCE/"worker_checks.after.py",sources["worker_checks.after.py"])
        meter, deadline = FixtureDisk(bio), START+45
        for name,mode in zip(NAMES,MODE):
            row = {"name":name,"mode":mode,"attempted":True,"passed":False,"status":"incomplete"}
            result["cases"].append(row)
            one_case(old if mode == "old" else new,bio,meter,row,mode,deadline,result["work"])
        need(len(result["cases"]) == 8 and all(r["passed"] for r in result["cases"])
             and result["work"] == {"owned_calls_started":8,"owned_calls_returned":7},
             "fixture_complete_eight_real_owner_calls")
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type":type(exc).__name__,"message":str(exc),
                                "notes":list(getattr(exc,"__notes__",[]))}
    finally:
        try:
            if sources is not None:
                need(all(bounded(SOURCE/n,32768) == raw for n,raw in sources.items()),
                     "fixture_source_after_equal")
                result["source_before_after_equal"] = True
                need(sha256(bounded(SOURCE/"SOURCE_FREEZE.json",16384)).hexdigest() == sys.argv[1]
                     and pin(bounded(PYTHON,8*1024**2)) == PYTHON_PIN,"fixture_runtime_after_equal")
                result["python_before_after_equal"] = True
            if bio is not None:
                result["original_IO"] = dict(bio.IO)
                need(bio.CLEANUP == [],"fixture_original_IO_cleanup")
            result["command_reservations"] = {
                "before":None if old is None else list(old.RESERVATIONS),
                "after":None if new is None else list(new.RESERVATIONS)}
        except BaseException as exc:
            result["cleanup_errors"].append({"type":type(exc).__name__,"message":str(exc)})
            result["passed"] = False
            if result["first_error"] is None:
                result["first_error"] = result["cleanup_errors"][0]
    result["not_run"] = 8-len(result["cases"])
    result["bootstrap_IO_before_inventory"] = dict(BOOT)
    try:
        rows,total = inventory()
        result["retained_before_metadata"] = {"files":len(rows),"bytes":total}
        clock(55)
    except BaseException as exc:
        result["passed"] = False
        if result["first_error"] is None:
            result["first_error"] = {"type":type(exc).__name__,"message":str(exc)}
    save("RESULT.json",result)
    rows,total = inventory()
    save("OUTPUT_MANIFEST.json",{"files":rows,"bytes":total,"manifest_excludes_itself":True})
    final,amount = inventory()
    clock(55)
    print(json.dumps({"passed":result["passed"],"cases":len(result["cases"]),
        "files":len(final),"bytes":amount,"elapsed_seconds":time.monotonic()-START,
        "bootstrap_IO_final":dict(BOOT),"metadata_write_IO":dict(ARTIFACT)}),flush=True)
    clock(55)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
