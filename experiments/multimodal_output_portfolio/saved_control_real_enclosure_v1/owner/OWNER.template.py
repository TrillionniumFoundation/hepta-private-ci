"""One private deployment, supervised child and fixed complete archive."""
from contextlib import contextmanager
import base64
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

CFG = json.loads(__CFG_JSON_LITERAL__)
START = time.monotonic()
ROOT = Path(CFG["root"])
READ, WRITTEN = 0, 0
CHILD = None
CREATED = False
SCIENTIFIC = {}
STATE = {"schema": "ndu.saved-control.enclosure-owner.v1", "complete": False,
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


def work_check(row):
    if (type(row.get("operation_calls")) is not int or not 0 <= row["operation_calls"] <= 2000000
            or type(row.get("max_integer_bits")) is not int or not 0 <= row["max_integer_bits"] <= 4096
            or any(type(v) is not int or v < 0 for v in row["by_kind"].values())
            or sum(row["by_kind"].values()) != row["operation_calls"]):
        raise RuntimeError("explicit checkpoint inventory inconsistent")


def case_check(row, name):
    if (row.get("name") != name or row.get("attempted") is not True
            or row.get("complete") is not True or row.get("passed") is not True
            or row.get("stage") != "returned" or row.get("first_error") is not None
            or row.get("input") != CFG["input_pins"][name]
            or row.get("unreturned_core_local_root_records_available") is not False):
        raise RuntimeError("fixed saved case did not complete with a passing enclosure")
    work_check(row["work"])
    forward, certificate = row["forward"], row["certificate"]
    if (len(forward["root_records"]) != 5 or len(forward["control_gradient"]) != 5
            or any(len(v) != 4 for v in forward["control_gradient"])
            or any(forward[k] != 0 for k in ("new_control_solves", "new_root_searches", "model_calls"))
            or certificate["certified_gap_meets_original_observed_threshold"] is not True
            or certificate["all_integer_bounds_have_denominator_power_of_two"] != 160
            or int(certificate["mu_F_positive_lower_integer"]) <= 0
            or any(int(certificate[k]) < 0 for k in CFG["nonnegative_certificate_fields"])
            or certificate["distance_formula"] != "sqrt(Gamma / (2 * mu_F))"
            or certificate["encoder_or_neural_jacobian_error_included"] is not False
            or certificate["alpha_saved_floating_comparison"] is not False):
        raise RuntimeError("fixed real enclosure certificate gate failed")


def auxiliary_check(value):
    groups = value.get("groups", [])
    if (value.get("complete") is not True or value.get("passed") is not True
            or value.get("not_attempted") is not False
            or [r.get("name") for r in groups] != CFG["auxiliary_names"]
            or any(r.get("attempted") is not True or r.get("complete") is not True
                   or r.get("passed") is not True or r.get("first_error") is not None
                   or any(v.get("passed") is not True for v in r["checks"]) for r in groups)
            or [len(r["checks"]) for r in groups] != [12, 8, 4, 4, 4, 8, 1, 1, 1, 1, 1, 1, 1]
            or value["oracle_counts"]["checks_attempted"] != 47
            or any(value[k] != 0 for k in ("scientific_forward_calls", "new_control_solves", "new_root_searches", "model_calls"))
            or any(r.get("expected_error") != r.get("observed_error") for r in groups[6:])):
        raise RuntimeError("fixed six arithmetic/seven refusal inventory did not pass")
    work_check(value["work"])
    if len(value["foreign_work"]) != 1:
        raise RuntimeError("mixed-context check requires one separately reported context")
    work_check(value["foreign_work"][0])
    if value["foreign_work"][0]["operation_calls"] != 1:
        raise RuntimeError("foreign context must contain exactly the declared construction")


def binding_check(value):
    if (value.get("complete") is not True or value.get("first_error") is not None
            or value.get("source_freeze") != CFG["freeze_pin"]
            or value.get("core_bundle") != CFG["core_bundle_pin"]
            or value.get("files") != CFG["frozen_files"]):
        raise RuntimeError("fixed seventeen source/input identities did not bind")


def semantic(name, raw):
    value = json.loads(raw)
    if name == "result/RESULT.json":
        cases = value.get("cases", [])
        if (value.get("schema") != "ndu.saved-control.enclosure-qualification.v1"
                or value.get("complete") is not True or value.get("passed") is not True
                or value.get("first_error") is not None or value.get("cleanup_errors")
                or [r.get("name") for r in cases] != CFG["case_names"]
                or value.get("counts") != CFG["expected_counts"]
                or value.get("plan") != CFG["scientific_plan"]):
            raise RuntimeError("fixed saved-control qualification did not pass")
        for row, case in zip(cases, CFG["case_names"]):
            case_check(row, case)
        auxiliary_check(value["auxiliary"])
        binding_check(value["input_binding"])
        total = sum(r["work"]["operation_calls"] for r in cases)
        total += value["auxiliary"]["work"]["operation_calls"] + 1
        if value.get("checkpoint_calls_total") != total or total > 10000006:
            raise RuntimeError("aggregate explicit checkpoint inventory mismatch")
        STATE["scientific_result"] = {k: value[k] for k in
            ("complete", "passed", "first_error", "cleanup_errors", "elapsed_main_seconds", "counts", "checkpoint_calls_total")}
    elif name == "result/AUXILIARY.json":
        auxiliary_check(value)
    elif name == "result/INPUT_BINDING.json":
        binding_check(value)
    elif name.startswith("result/") and name.endswith(".enclosure.json"):
        case_check(value, Path(name).name[:-len(".enclosure.json")])
        STATE["counts"][name] = value["work"]
    elif name == "logs/LAUNCHER_RESULT.json":
        STATE["launcher"] = value
        if (value["complete"] is not True or value["first_error"] is not None or value["cleanup_errors"]
                or value["returncode"] != 0 or value["scientific_runpy_calls"] != 1
                or value["stdlib_only"] is not True or value["third_party_imports"] != 0
                or value["isolated"] != 1 or value["dont_write_bytecode"] is not True):
            raise RuntimeError("launcher identity or single-entry gate failed")
    SCIENTIFIC[name] = value


def finish_semantic():
    expected = {"result/" + n for n in CFG["scientific_output_allowlist"]} | {"logs/LAUNCHER_RESULT.json"}
    if set(SCIENTIFIC) != expected:
        raise RuntimeError("incomplete successful semantic inventory")
    result = SCIENTIFIC["result/RESULT.json"]
    if (any(SCIENTIFIC["result/" + row["name"] + ".enclosure.json"] != row for row in result["cases"])
            or SCIENTIFIC["result/AUXILIARY.json"] != result["auxiliary"]
            or SCIENTIFIC["result/INPUT_BINDING.json"] != result["input_binding"]):
        raise RuntimeError("case/auxiliary/binding files disagree with complete RESULT")
    STATE["scientific_pass"] = True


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
    transport = json.loads(payload)
    if (set(transport) != {"schema", "encoding", "decoded", "compressed", "data"}
            or transport["schema"] != "ndu.saved-control.enclosure-transport.v1"
            or transport["encoding"] != "zlib-base64" or transport["decoded"] != CFG["source_bundle_pin"]
            or transport["compressed"] != CFG["compressed_pin"]):
        raise ValueError("bounded source transport metadata mismatch")
    compressed = base64.b64decode(transport["data"], validate=True)
    if len(compressed) != CFG["compressed_pin"]["bytes"] or hashlib.sha256(compressed).hexdigest() != CFG["compressed_pin"]["sha256"]:
        raise ValueError("compressed source pin mismatch")
    decoder = zlib.decompressobj()
    decoded = decoder.decompress(compressed, CFG["decoded_source_cap"]+1)
    if (not decoder.eof or decoder.unconsumed_tail or decoder.unused_data
            or len(decoded) != CFG["source_bundle_pin"]["bytes"] or len(decoded) > CFG["decoded_source_cap"]
            or hashlib.sha256(decoded).hexdigest() != CFG["source_bundle_pin"]["sha256"]):
        raise ValueError("source whole-byte decompression mismatch")
    package = json.loads(decoded)
    members = {r["filename"]: r for r in package["files"]}
    if (len(members) != CFG["source_member_count"] or len(package["files"]) != CFG["source_member_count"]
            or package["entry"]["source_freeze"] != CFG["freeze_pin"]
            or package["entry"]["module"] != "interval_qualify"):
        raise ValueError("source bundle/freeze binding mismatch")
    for row in members.values():
        raw = row["content"].encode()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("package member pin mismatch")
    deadline(45)
    ROOT.mkdir(mode=0o700, exist_ok=False)
    CREATED = True
    for name in ("inputs", "source", "source/enclosure", "logs", "artifacts"):
        (ROOT/name).mkdir(mode=0o700)
    STATE["transport_original"] = write(ROOT/"inputs/DEPLOYMENT.transport.json", payload)
    STATE["input_original"] = write(ROOT/"inputs/SOURCE_BUNDLE.original.json", decoded)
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
        if len(STATE["source_before"]) != 18 or STATE["source_after"] != STATE["source_before"]:
            raise RuntimeError("eighteen source/input/freeze records before/after mismatch")
        for label, cap, single in (("input_original", 2097152, True), ("transport_original", 1048576, True),
                                   ("launcher", 65536, True), ("interpreter", 128*1024*1024, False)):
            before = STATE[label if label.endswith("_original") else label+"_before"]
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
                    if len(seen) > 7 or entry.name not in expected:
                        raise RuntimeError("unexpected scientific artifact; no silent omission")
        for name in CFG["archive_members"]:
            path = ROOT/name
            if not path.exists():
                STATE["artifact_rows"].append({"member": name, "missing": True, "optional": name in CFG["optional_members"]})
                continue
            raw, observed = read(path, CFG["artifact_read_caps"][name])
            STATE["artifact_rows"].append({"member": name, **observed})
            if name.endswith(".json") and (name.startswith("result/") or name.startswith("logs/")):
                try:
                    semantic(name, raw)
                except BaseException as error:
                    fail(error, "semantic:"+name)
            del raw
        try:
            finish_semantic()
        except BaseException as error:
            fail(error, "complete_semantic_join")
        missing = [r["member"] for r in STATE["artifact_rows"] if r.get("missing") and not r.get("optional")]
        if missing:
            fail(RuntimeError("fixed artifacts absent: "+repr(missing)), "inventory")
        index = write_json(ROOT/"ARTIFACT_INDEX.json", {"schema": "ndu.saved-control.enclosure-index.v1",
                           "files": STATE["artifact_rows"], "first_error": STATE["first_error"],
                           "scientific_pass": STATE["scientific_pass"], "child_attempts": STATE["child_attempts"]})
        archive_path = ROOT/"artifacts/REAL_ENCLOSURE_COMPLETE.tar.gz"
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
