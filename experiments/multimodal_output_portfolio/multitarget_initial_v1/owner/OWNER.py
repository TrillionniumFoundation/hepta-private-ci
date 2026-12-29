"""One private deployment, supervised child and fixed complete archive."""
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import time
import zlib

CFG = json.loads('{"archive_cap":134217728,"archive_decoded_cap":134217728,"archive_members":["result/INTENT.json","result/PROFILES.json","result/RESULT.json","result/M0_asymmetric_initial.candidate.json","result/M0_asymmetric_initial.oracle.json","result/M0_asymmetric_initial.qualification.json","result/M1_four_targets_binding.candidate.json","result/M1_four_targets_binding.oracle.json","result/M1_four_targets_binding.qualification.json","result/M2_overshoot_stop.candidate.json","result/M2_overshoot_stop.oracle.json","result/M2_overshoot_stop.qualification.json","result/M3_distinct_D_L.candidate.json","result/M3_distinct_D_L.oracle.json","result/M3_distinct_D_L.qualification.json","result/initial_coordinate_0_minus.candidate.json","result/initial_coordinate_0_plus.candidate.json","result/initial_coordinate_1_minus.candidate.json","result/initial_coordinate_1_plus.candidate.json","result/initial_coordinate_2_minus.candidate.json","result/initial_coordinate_2_plus.candidate.json","result/initial_coordinate_3_minus.candidate.json","result/initial_coordinate_3_plus.candidate.json","result/initial_coordinate_0.qualification.json","result/initial_coordinate_1.qualification.json","result/initial_coordinate_2.qualification.json","result/initial_coordinate_3.qualification.json","result/WATER_BOUNDARIES.json","result/THRESHOLD_BOUNDARIES.json","logs/child.stdout","logs/child.stderr","logs/LAUNCHER_RESULT.json","inputs/SOURCE_BUNDLE.original.json","SOURCE_FREEZE.json","OBSERVATION_TIMEOUT.json"],"case_names":["M0_asymmetric_initial","M1_four_targets_binding","M2_overshoot_stop","M3_distinct_D_L","initial_coordinate_0","initial_coordinate_1","initial_coordinate_2","initial_coordinate_3","water_binding","water_carry_zero","water_unbound_positive","absolute_threshold_boundaries"],"deployed_members":["source/multitarget_control/__init__.py","source/multitarget_control/common.py","source/multitarget_control/config.py","source/multitarget_control/evidence.py","source/multitarget_control/model.py","source/multitarget_control/profile.py","source/multitarget_control/qualify.py","source/multitarget_control/reference.py","source/multitarget_control/solve.py","source/multitarget_control/waterfill.py","source/scalar_control.py","SOURCE_FREEZE.json"],"freeze_sha256":"f773252181d45f3031e08a1397daddb8043f80a7f025758bbb50a8bf760864a0","launcher":"\\"\\"\\"One isolated child, dependency identity, then one scientific runpy entry.\\"\\"\\"\\nimport json\\nimport os\\nfrom pathlib import Path\\nimport runpy\\nimport sys\\nimport time\\n\\nsource, output, freeze, freeze_sha, profile_file = sys.argv[1:]\\nstarted = time.monotonic()\\nrecord = {\\"schema\\": \\"ndu.multitarget-initial-launcher.v1\\", \\"complete\\": False,\\n          \\"first_error\\": None, \\"cleanup_errors\\": [], \\"scientific_runpy_calls\\": 0,\\n          \\"python\\": sys.version, \\"executable\\": sys.executable,\\n          \\"isolated\\": sys.flags.isolated, \\"dont_write_bytecode\\": sys.dont_write_bytecode}\\nstatus = 1\\ntry:\\n    if sys.version_info[:3] != (3, 14, 4) or not sys.flags.isolated or not sys.dont_write_bytecode:\\n        raise RuntimeError(\\"required Python 3.14.4 -I -B profile mismatch\\")\\n    import numpy\\n    import scipy\\n    record[\\"numpy\\"], record[\\"scipy\\"] = numpy.__version__, scipy.__version__\\n    if (record[\\"numpy\\"], record[\\"scipy\\"]) != (\\"2.3.5\\", \\"1.16.3\\"):\\n        raise RuntimeError(\\"required NumPy/SciPy profile mismatch; no fallback\\")\\n    sys.path.insert(0, source)\\n    sys.argv = [\\"multitarget_control.qualify\\", \\"--output\\", output,\\n                \\"--source-freeze\\", freeze, \\"--freeze-sha256\\", freeze_sha]\\n    record[\\"scientific_runpy_calls\\"] = 1\\n    record[\\"runpy_started_monotonic\\"] = time.monotonic()\\n    try:\\n        runpy.run_module(\\"multitarget_control.qualify\\", run_name=\\"__main__\\", alter_sys=True)\\n        status = 0\\n    except SystemExit as exit_result:\\n        if exit_result.code is None:\\n            status = 0\\n        elif isinstance(exit_result.code, int):\\n            status = exit_result.code\\n        else:\\n            raise RuntimeError(\\"noninteger scientific exit\\") from exit_result\\n    record[\\"complete\\"] = True\\nexcept BaseException as error:\\n    record[\\"first_error\\"] = {\\"type\\": type(error).__name__, \\"message\\": str(error)}\\nfinally:\\n    record[\\"returncode\\"] = status\\n    record[\\"wall_seconds\\"] = time.monotonic()-started\\n    fd, primary = None, None\\n    try:\\n        raw = (json.dumps(record, sort_keys=True, separators=(\\",\\", \\":\\"))+\\"\\\\n\\").encode()\\n        fd = os.open(profile_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)\\n        written = 0\\n        while written < len(raw):\\n            count = os.write(fd, raw[written:])\\n            if count <= 0:\\n                raise OSError(\\"launcher short write\\")\\n            written += count\\n        os.fsync(fd)\\n    except BaseException as error:\\n        primary = error\\n        record[\\"cleanup_errors\\"].append({\\"type\\": type(error).__name__, \\"message\\": str(error)})\\n        status = 1\\n    finally:\\n        if fd is not None:\\n            try:\\n                os.close(fd)\\n            except BaseException as error:\\n                record[\\"cleanup_errors\\"].append({\\"type\\": type(error).__name__, \\"message\\": str(error)})\\n                status = 1\\n        if record[\\"cleanup_errors\\"]:\\n            print(json.dumps({\\"launcher_primary\\": record[\\"first_error\\"],\\n                              \\"cleanup_errors\\": record[\\"cleanup_errors\\"]}), file=sys.stderr, flush=True)\\nraise SystemExit(status)\\n","launcher_pin":{"bytes":3051,"sha256":"53f948e7a2652f848d06a435fd5ef96b22ce2d01b5ac260b3113c1e5cc68b7a3"},"numpy_version":"2.3.5","optional_members":["OBSERVATION_TIMEOUT.json"],"python":"/usr/bin/python3.14","python_version":"3.14.4","read_cap":671088640,"root":"/home/qian-qi/ndu-multitarget-initial-afw-282018-v1","schema":"ndu.multitarget-initial-owner-cfg.v1","scipy_version":"1.16.3","source_git_blob":"766a6488a0e6fec82a02c8eaf64cdf1cd6981284","stdin_bytes":370818,"stdin_cap":1048576,"stdin_sha256":"8e22f4a3cdf92830e1b56b39ec3998f4ab15ae914366fbdf45f237d6649677ab","thread_environment":{"MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","PYTHONNOUSERSITE":"1"},"write_cap":201326592}')
START = time.monotonic()
ROOT = Path(CFG["root"])
READ, WRITTEN = 0, 0
CHILD = None
CREATED = False
STATE = {"schema": "ndu.multitarget-initial-owner.v1", "complete": False,
         "capture_complete": False, "scientific_pass": False, "first_error": None,
         "later_errors": [], "cleanup_errors": [], "child_attempts": 0,
         "source_before": [], "source_after": [], "counts": {}, "artifact_rows": [], "writes": []}


def fail(error, phase, cleanup=False):
    row = {"phase": phase, "type": type(error).__name__, "message": str(error)}
    if cleanup:
        STATE["cleanup_errors"].append(row)
    elif STATE["first_error"] is None:
        STATE["first_error"] = row
    else:
        STATE["later_errors"].append(row)


def deadline(seconds):
    if time.monotonic() >= START+seconds:
        raise TimeoutError("original absolute phase deadline "+str(seconds))


def metadata(value):
    return {key: str(getattr(value, "st_"+key)) for key in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


@contextmanager
def closing(value, phase):
    primary = None
    try:
        yield value
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            value.close()
        except BaseException as error:
            if primary is None:
                raise
            fail(error, phase, cleanup=True)


def read(path, cap, expected=None, single=True, final=False):
    global READ
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or (single and first.st_nlink != 1) or first.st_size > cap:
            raise ValueError("bounded regular-file read rejected: "+str(path))
        parts, size = [], 0
        while size < first.st_size:
            deadline(590 if final else 570)
            allowance = min(65536, first.st_size-size, CFG["read_cap"]-READ)
            if allowance <= 0:
                raise RuntimeError("outer aggregate read cap before read")
            part = os.read(fd, allowance)
            READ += len(part)
            if READ > CFG["read_cap"]:
                raise RuntimeError("outer aggregate read cap")
            if not part:
                break
            parts.append(part)
            size += len(part)
            if size > cap:
                raise RuntimeError("outer per-file read cap")
        last = os.fstat(fd)
        if metadata(first) != metadata(last) or size != last.st_size:
            raise RuntimeError("file changed during whole read: "+str(path))
        raw = b"".join(parts)
        observed = {"path": str(path), "bytes": size, "sha256": hashlib.sha256(raw).hexdigest(),
                    "metadata_decimal": metadata(last)}
        if expected is not None and any(observed[k] != expected[k] for k in expected if k != "path"):
            raise RuntimeError("whole-file expected identity mismatch: "+str(path))
        return raw, observed
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            fail(error, "close:"+str(path), cleanup=True)


class Sink:
    def __init__(self, path, cap):
        self.row = {"path": str(path), "requested_bytes": 0, "written_bytes": 0,
                    "fsync": False, "closed": False, "cap": cap}
        STATE["writes"].append(self.row)
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)

    def write(self, raw):
        global WRITTEN
        self.row["requested_bytes"] += len(raw)
        if self.row["written_bytes"]+len(raw) > self.row["cap"] or WRITTEN+len(raw) > CFG["write_cap"]:
            raise RuntimeError("outer write cap")
        offset = 0
        while offset < len(raw):
            count = os.write(self.fd, raw[offset:])
            if count <= 0:
                raise OSError("outer nonpositive short write")
            offset += count
            WRITTEN += count
            self.row["written_bytes"] += count
        return len(raw)

    def tell(self):
        return self.row["written_bytes"]

    def flush(self):
        os.fsync(self.fd)
        self.row["fsync"] = True

    def close(self):
        os.close(self.fd)
        self.row["closed"] = True


def write(path, raw, final=False):
    with closing(Sink(path, len(raw)), "close:"+str(path)) as sink:
        sink.write(raw)
        sink.flush()
    return read(path, len(raw), {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, final=final)[1]


def write_json(path, value, final=False):
    return write(path, (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode(), final=final)


def supervise():
    reported = False
    observation_end = min(START+535, STATE["child_started_monotonic"]+490)
    while True:
        try:
            code = CHILD.poll()
        except BaseException as error:
            fail(error, "child_terminal_unknown")
            # An uncertain child cannot be abandoned. Only the original H600 ends this wait.
            while True:
                time.sleep(.5)
        if code is not None:
            STATE["child_returncode"] = code
            STATE["child_wall_seconds"] = time.monotonic()-STATE["child_started_monotonic"]
            return
        if not reported and time.monotonic() >= observation_end:
            reported = True
            fail(TimeoutError("CHILD_UNFINISHED; original H600 retains process-group supervision"), "observation")
            try:
                write_json(ROOT/"OBSERVATION_TIMEOUT.json", {"first_error": STATE["first_error"],
                           "child_terminal": False, "H_hard_seconds": 600})
            except BaseException as error:
                fail(error, "save_timeout_prefix", cleanup=True)
        time.sleep(.25)


def semantic(name, raw):
    value = json.loads(raw)
    if name == "result/RESULT.json":
        STATE["scientific_result"] = {k: value.get(k) for k in
            ("complete", "passed", "first_error", "cleanup_errors", "wall_seconds", "dependencies",
             "candidate_solves", "direct_threshold_calls", "slsqp_calls", "vertex_support_calls")}
        if (not value.get("complete") or not value.get("passed") or value.get("first_error") is not None
                or value.get("cleanup_errors")
                or [row.get("name") for row in value.get("cases", [])] != CFG["case_names"]
                or value.get("dependencies") != {"numpy": "2.3.5", "scipy": "1.16.3"}
                or value.get("candidate_solves") != 12 or value.get("direct_threshold_calls") != 68
                or value.get("slsqp_calls") != 8 or not 0 <= value.get("vertex_support_calls", -1) <= 20
                or value.get("encoder_forward_backward") != 0 or value.get("neural_forward_backward") != 0
                or value.get("physical_generation") != 0 or value.get("old_qualification_replays") != 0
                or value.get("law_parameter_derivatives_supported") is not False
                or value.get("formal_interval_certificate") is not False):
            raise RuntimeError("fixed multi-target initial-state scientific protocol did not pass")
        STATE["scientific_pass"] = True
    elif name.endswith(".candidate.json"):
        count = value["counts"]
        STATE["counts"][name] = {"counts": count, "outer_updates": value["outer_updates"],
                                 "line_bisections": value["line_bisections"], "status": value["status"]}
        if (not value["complete"] or value["status"] != "ObservedGapAccepted"
                or not value["final_gate"]["accepted"]
                or count["evaluation_attempts"] > 10753 or value["outer_updates"] > 256
                or value["line_bisections"] > 10240 or count["water_row_attempts"] > 4*10753
                or count["water_demand_calls"] > 4*50*10753 or count["threshold_calls"] > 4*4*50*10753):
            raise RuntimeError("candidate original acceptance/count gate failed")
    elif name.endswith(".oracle.json"):
        STATE["counts"][name] = value["counts"]
        if value["counts"]["value_attempts"] > 900:
            raise RuntimeError("oracle actual count exceeded fixed cap")
    elif name == "logs/LAUNCHER_RESULT.json":
        STATE["launcher"] = value
        if (not value["complete"] or value["first_error"] is not None or value["cleanup_errors"]
                or value["scientific_runpy_calls"] != 1 or value["numpy"] != "2.3.5" or value["scipy"] != "1.16.3"):
            raise RuntimeError("launcher identity or single-entry gate failed")


def verify_archive(raw, rows):
    if len(raw) < 18 or raw[:4] != b"\x1f\x8b\x08\x00" or raw[4:8] != b"\x00"*4:
        raise RuntimeError("archive gzip header is not the fixed format")
    decoder = zlib.decompressobj(-15)
    data = decoder.decompress(raw[10:], CFG["archive_decoded_cap"])
    trailer = decoder.unused_data
    if (not decoder.eof or decoder.unconsumed_tail or len(trailer) != 8
            or len(data) > CFG["archive_decoded_cap"]
            or zlib.crc32(data) != int.from_bytes(trailer[:4], "little")
            or len(data) != int.from_bytes(trailer[4:], "little")):
        raise RuntimeError("archive single-member/CRC/decoded-byte gate failed")
    expected = {row["member"]: row for row in rows if not row.get("missing")}
    seen = set()
    with closing(tarfile.open(fileobj=io.BytesIO(data), mode="r:"), "roundtrip_tar_close") as archive:
        for member in archive:
            deadline(570)
            if (member.name not in expected or member.name in seen or not member.isfile()
                    or member.size != expected[member.name]["bytes"]):
                raise RuntimeError("archive fixed member identity mismatch")
            with closing(archive.extractfile(member), "roundtrip_member_close") as stream:
                body = stream.read(member.size+1)
            if len(body) != member.size or hashlib.sha256(body).hexdigest() != expected[member.name]["sha256"]:
                raise RuntimeError("archive member whole-byte roundtrip mismatch")
            seen.add(member.name)
    if seen != set(expected):
        raise RuntimeError("archive missing fixed members")
    return {"member_count": len(seen), "decoded_bytes": len(data), "crc32": format(zlib.crc32(data), "08x"),
            "whole_member_roundtrip": True, "single_gzip_member": True}


try:
    os.umask(0o077)
    if sys.version_info[:3] != (3, 14, 4) or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("qualified outer Python 3.14.4 -I -B required")
    payload = sys.stdin.buffer.read(CFG["stdin_cap"]+1)
    if len(payload) != CFG["stdin_bytes"] or hashlib.sha256(payload).hexdigest() != CFG["stdin_sha256"]:
        raise ValueError("original deployment stdin pin mismatch")
    package = json.loads(payload)
    members = {r["filename"]: r for r in package["files"]}
    if (len(members) != 43 or len(package["files"]) != 43 or package["entry"]["source_freeze"]["sha256"] != CFG["freeze_sha256"]
            or package["entry"]["module"] != "multitarget_control.qualify"):
        raise ValueError("source bundle/freeze binding mismatch")
    for row in members.values():
        raw = row["content"].encode()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("package member pin mismatch")
    deadline(45)
    ROOT.mkdir(mode=0o700, exist_ok=False)
    CREATED = True
    for name in ("inputs", "source", "source/multitarget_control", "logs", "artifacts"):
        (ROOT/name).mkdir(mode=0o700)
    STATE["input_original"] = write(ROOT/"inputs/SOURCE_BUNDLE.original.json", payload)
    for name in CFG["deployed_members"]:
        STATE["source_before"].append(write(ROOT/name, members[name]["content"].encode()))
    STATE["launcher_before"] = write(ROOT/"inputs/LAUNCHER.py", CFG["launcher"].encode())
    raw, STATE["interpreter_before"] = read(Path(CFG["python"]), 128*1024*1024, single=False)
    del raw
    deadline(45)
    child_args = [CFG["python"], "-I", "-B", str(ROOT/"inputs/LAUNCHER.py"), str(ROOT/"source"),
                  str(ROOT/"result"), str(ROOT/"SOURCE_FREEZE.json"), CFG["freeze_sha256"],
                  str(ROOT/"logs/LAUNCHER_RESULT.json")]
    environment = dict(os.environ)
    for name in ("PYTHONPATH", "PYTHONSTARTUP"):
        environment.pop(name, None)
    environment.update(CFG["thread_environment"])
    STATE["child_args"] = child_args
    with closing(Sink(ROOT/"logs/child.stdout", 1024*1024), "stdout_close") as stdout:
        with closing(Sink(ROOT/"logs/child.stderr", 1024*1024), "stderr_close") as stderr:
            for sink in (stdout, stderr):
                sink.row["writer"] = "child; bytes measured by post-terminal whole-file read"
                sink.row["cap_scope"] = "post-terminal bounded read; no truncation"
            STATE["child_attempts"] = 1
            STATE["child_started_monotonic"] = time.monotonic()
            CHILD = subprocess.Popen(child_args, cwd=ROOT/"source", env=environment, stdin=subprocess.DEVNULL,
                                     stdout=stdout.fd, stderr=stderr.fd, start_new_session=False)
            supervise()
            stdout.flush()
            stderr.flush()
    if CHILD.returncode != 0:
        fail(RuntimeError("original child returncode "+str(CHILD.returncode)), "child")
except BaseException as error:
    fail(error, "prepare_or_child")
finally:
    if CHILD is not None and CHILD.returncode is None:
        supervise()

if CREATED:
    try:
        deadline(570)
        for before in STATE["source_before"]:
            raw, after = read(Path(before["path"]), before["bytes"], before)
            del raw
            STATE["source_after"].append(after)
        if len(STATE["source_before"]) != 12 or STATE["source_after"] != STATE["source_before"]:
            raise RuntimeError("twelve source/freeze records before/after mismatch")
        for label, cap, single in (("launcher", 65536, True), ("interpreter", 128*1024*1024, False)):
            before = STATE[label+"_before"]
            raw, STATE[label+"_after"] = read(Path(before["path"]), cap, before, single=single)
            del raw
    except BaseException as error:
        fail(error, "source_after", cleanup=STATE["first_error"] is not None)
    try:
        expected = {Path(n).name for n in CFG["archive_members"] if n.startswith("result/")}
        if (ROOT/"result").exists():
            with closing(os.scandir(ROOT/"result"), "inventory_close") as entries:
                seen = []
                for entry in entries:
                    seen.append(entry.name)
                    if len(seen) > 29 or entry.name not in expected:
                        raise RuntimeError("unexpected scientific artifact; no silent omission")
        for name in CFG["archive_members"]:
            path = ROOT/name
            if not path.exists():
                STATE["artifact_rows"].append({"member": name, "missing": True, "optional": name in CFG["optional_members"]})
                continue
            raw, observed = read(path, 1024*1024 if name.startswith("logs/") else 16*1024*1024)
            STATE["artifact_rows"].append({"member": name, **observed})
            if name.endswith(".json") and (name.startswith("result/") or name.startswith("logs/")):
                try:
                    semantic(name, raw)
                except BaseException as error:
                    fail(error, "semantic:"+name)
            del raw
        missing = [r["member"] for r in STATE["artifact_rows"] if r.get("missing") and not r.get("optional")]
        if missing:
            fail(RuntimeError("fixed artifacts absent: "+repr(missing)), "inventory")
        index = write_json(ROOT/"ARTIFACT_INDEX.json", {"schema": "ndu.multitarget-initial-index.v1",
                           "files": STATE["artifact_rows"], "first_error": STATE["first_error"],
                           "scientific_pass": STATE["scientific_pass"], "child_attempts": STATE["child_attempts"]})
        archive_path = ROOT/"artifacts/MULTITARGET_INITIAL_COMPLETE.tar.gz"
        with closing(Sink(archive_path, CFG["archive_cap"]), "archive_fd_close") as sink:
            with closing(gzip.GzipFile(filename="", mode="wb", fileobj=sink, compresslevel=6, mtime=0), "gzip_close") as zipped:
                with closing(tarfile.open(fileobj=zipped, mode="w|"), "tar_close") as archive:
                    for row in STATE["artifact_rows"]+[{"member": "ARTIFACT_INDEX.json", **index}]:
                        if row.get("missing"):
                            continue
                        raw, unused = read(Path(row["path"]), row["bytes"],
                                           {k: row[k] for k in ("bytes", "sha256", "metadata_decimal")})
                        info = tarfile.TarInfo(row["member"])
                        info.size, info.mode, info.mtime = len(raw), 0o600, 0
                        archive.addfile(info, io.BytesIO(raw))
                        del raw
            sink.flush()
        raw, STATE["archive"] = read(archive_path, CFG["archive_cap"])
        STATE["archive_roundtrip"] = verify_archive(raw, STATE["artifact_rows"]+[{"member": "ARTIFACT_INDEX.json", **index}])
        del raw
        STATE["artifact_index"] = index
        STATE["capture_complete"] = True
    except BaseException as error:
        fail(error, "collection_or_archive", cleanup=STATE["first_error"] is not None)
    STATE["read_bytes"], STATE["own_write_bytes"] = READ, WRITTEN
    STATE["wall_seconds"] = time.monotonic()-START
    STATE["complete"] = (STATE["capture_complete"] and STATE["scientific_pass"]
                          and STATE["first_error"] is None and not STATE["cleanup_errors"])
    try:
        receipt = write_json(ROOT/"OUTER_RESULT.json", STATE, final=True)
        print(json.dumps({"complete": STATE["complete"], "capture_complete": STATE["capture_complete"],
                          "scientific_pass": STATE["scientific_pass"], "first_error": STATE["first_error"],
                          "receipt": receipt, "archive": STATE.get("archive")}, separators=(",", ":")), flush=True)
    except BaseException as error:
        fail(error, "outer_result", cleanup=True)
        print(json.dumps({"complete": False, "first_error": STATE["first_error"],
                          "cleanup_errors": STATE["cleanup_errors"]}, separators=(",", ":")), flush=True)
        STATE["complete"] = False
else:
    print(json.dumps({"complete": False, "first_error": STATE["first_error"]}, separators=(",", ":")), flush=True)
raise SystemExit(0 if STATE["complete"] else 1)
