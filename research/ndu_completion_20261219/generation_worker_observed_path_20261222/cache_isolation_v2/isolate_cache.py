"""Fixed six-name cache isolation; Root is the sole dispatcher."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
ROOT = Path("/home/qian-qi/.cache/ndu-worker-v9-cache-isolation-282018167c22-v1")
SOURCE, OUTPUT = ROOT / "source_v2", ROOT / "repair_v2"
AUTH = ROOT / "AUTH_v2.json"
PLAN_PIN = {"bytes":3935,"sha256":"df8c44acec4b9802f4a5c87f820fd0cd1f0b3706f17f8917463fabbb48f7cd12"}
B = 30241817
DIGEST = "e99fa02d528f1a44d1e371af92cd63c149ead8952a7146ab6bd539c6e8cf2dab"
CAPS = {"h_seconds":120,"work_seconds":90,"final_seconds":110,"rss_bytes":268435456,"cpu_percent":100,"chunk_bytes":1048576,"read_bytes":402653184,"write_requested_bytes":134217728,"read_calls":512,"write_calls":512,"opens":512,"metadata_calls":4096,"namespace_mutations":64,"fsync_calls":128,"journal_bytes":1048576,"result_bytes":1048576,"manifest_bytes":65536,"new_payload_bytes":90725451,"peak_extra_payload_bytes_by_name":211692719,"work_read_bytes":369098752,"work_write_requested_bytes":100663296,"work_read_calls":448,"work_write_calls":448,"work_opens":448,"work_metadata_calls":3584,"work_namespace_mutations":48,"work_fsync_calls":112}
FDS, ERRORS = set(), []
OLD = None
START = time.monotonic()
CLOSING = False
WORK = dict(read_requested=0, read_returned=0, write_requested=0, write_returned=0,
            read_calls=0, write_calls=0, opens=0, metadata_calls=0,
            namespace_mutations=0, fsync_calls=0)
STATE = dict(phase="admission", steps=[], old_removed=0, copies=0,
             installed_groups=0, groups=[], before=[], after=[], old_before=None,
             old_after=None, first_error=None, source_after=None)
def need(ok, message):
    if not ok:
        raise RuntimeError(message)
def clock():
    need(time.monotonic() - START < (110 if CLOSING else 90), "isolation_deadline")
def charge(key, amount, cap):
    clock()
    body = {"read_requested":CAPS["work_read_bytes"], "write_requested":CAPS["work_write_requested_bytes"],
            "read_calls":448, "write_calls":448, "opens":448, "metadata_calls":3584,
            "namespace_mutations":48, "fsync_calls":112}
    if not CLOSING:
        cap = min(cap, body.get(key, cap))
    need(type(amount) is int and amount >= 0 and WORK[key] + amount <= cap,
         "budget:" + key)
    WORK[key] += amount
def meta(call):
    charge("metadata_calls", 1, 4096)
    return call()
def fst(fd):
    return meta(lambda: os.fstat(fd))
def lst(parent, name):
    return meta(lambda: os.stat(name, dir_fd=parent, follow_symlinks=False))
def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]
def shown(s):
    return [str(n) for n in stamp(s)]
def opened(path, flags, mode=0o600, parent=None):
    charge("opens", 1, 512)
    fd = os.open(path, flags | os.O_CLOEXEC | os.O_NOFOLLOW, mode, dir_fd=parent)
    FDS.add(fd)
    return fd
def closed(fd):
    if fd in FDS:
        try:
            os.close(fd)
        except BaseException as exc:
            row = {"phase":"close", "type":type(exc).__name__, "message":str(exc)}
            ERRORS.append(row)
            STATE["first_error"] = STATE["first_error"] or row
        finally:
            FDS.remove(fd)
def directory(path):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "fixed_absolute_path")
    fd = opened("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            nxt = opened(part, os.O_RDONLY | os.O_DIRECTORY, parent=fd)
            closed(fd)
            fd = nxt
        return fd
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__, "message":str(exc)}
        closed(fd)
        raise
def read_at(fd, offset, count):
    charge("read_calls", 1, 512)
    charge("read_requested", count, 384 * 1024**2)
    data = os.pread(fd, count, offset)
    WORK["read_returned"] += len(data)
    need(len(data) <= count, "read_return_bound")
    return data
def write_all(fd, data):
    offset = 0
    while offset < len(data):
        chunk = data[offset:]
        charge("write_calls", 1, 512)
        charge("write_requested", len(chunk), 128 * 1024**2)
        n = os.write(fd, chunk)
        need(0 < n <= len(chunk), "positive_bounded_write")
        WORK["write_returned"] += n
        offset += n
def sync(fd):
    charge("fsync_calls", 1, 128)
    os.fsync(fd)
def hash_fd(fd, limit, keep=False):
    before = fst(fd)
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= limit, "regular_bounded_file")
    digest, chunks, offset = hashlib.sha256(), [], 0
    while offset < before.st_size:
        data = read_at(fd, offset, min(1048576, before.st_size - offset))
        need(data, "short_payload")
        digest.update(data)
        if keep:
            chunks.append(data)
        offset += len(data)
    need(read_at(fd, offset, 1) == b"", "exact_file_eof")
    need(stamp(before) == stamp(fst(fd)), "file_metadata_changed_during_read")
    return {"bytes": offset, "sha256": digest.hexdigest()}, b"".join(chunks), shown(before)
def file_read(path, limit, expected=None, keep=False):
    parent = directory(Path(path).parent)
    fd = None
    try:
        fd = opened(Path(path).name, os.O_RDONLY | os.O_NONBLOCK, parent=parent)
        found, raw, identity = hash_fd(fd, limit, keep)
        need(expected is None or found == expected, "fixed_input_pin:" + str(path))
        return found, raw, identity
    except BaseException as exc:
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__, "message":str(exc)}
        raise
    finally:
        if fd is not None:
            closed(fd)
        closed(parent)
def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()
def parse(raw):
    def invalid(value):
        raise RuntimeError("nonfinite_json:" + value)
    return json.loads(raw, parse_constant=invalid)
class Journal:
    def __init__(self, out):
        self.out, self.bytes, self.written, self.durable = out, 0, 0, 0
        charge("namespace_mutations", 1, 64)
        self.fd = opened("JOURNAL.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL, parent=out)
        sync(out)
    def emit(self, event, detail):
        raw = encode(dict(sequence=self.written, event=event, detail=detail))
        need(self.bytes + len(raw) <= 1048576, "journal_cap")
        self.bytes += len(raw)
        write_all(self.fd, raw)
        self.written += 1
        sync(self.fd)
        self.durable += 1
def old_check(fd, expected, removed):
    s = fst(fd)
    a, b = stamp(s), [int(x) for x in expected]
    need(a[:5] == b[:5] and a[6:8] == b[6:8] and a[5] == 17 - removed,
         "old_inode_content_fields_or_link_count_changed")
    need(meta(lambda: os.listxattr(fd)) == [], "old_xattrs_unchanged")
    return s
def mutate(journal, label, paths, operation, dirs, old_fd, expected, removed=0):
    need(STATE["first_error"] is None and not ERRORS, "no_prior_error_before_namespace_mutation")
    step = dict(index=len(STATE["steps"]), action=label, paths=paths,
                syscall_returned=False, directory_sync_complete=False,
                old_before=shown(old_check(old_fd, expected, STATE["old_removed"])),
                old_after=None)
    STATE["steps"].append(step)
    journal.emit("intent", step)
    charge("namespace_mutations", 1, 64)
    value = operation()
    step["syscall_returned"] = True
    STATE["old_removed"] += removed
    for fd in dirs:
        sync(fd)
    step["directory_sync_complete"] = True
    step["old_after"] = shown(old_check(old_fd, expected, STATE["old_removed"]))
    journal.emit("done", step)
    return value
def regular(s, links):
    need(stat.S_ISREG(s.st_mode) and stat.S_IMODE(s.st_mode) == 0o600 and
         s.st_uid == s.st_gid == 1000 and s.st_size == B and s.st_nlink == links,
         "fixed_regular_payload_metadata")
def same_name(parent, name, fd, links):
    a, b = lst(parent, name), fst(fd)
    regular(a, links)
    need(stamp(a) == stamp(b), "name_fd_exact_metadata")
    return a
def absent(parent, name):
    try:
        lst(parent, name)
    except FileNotFoundError:
        return
    raise RuntimeError("create_only_name_exists:" + name)
def new_check(group, links):
    a = same_name(group["primary_parent"], group["primary_name"], group["new_fd"], links)
    same_name(group["alias_parent"], group["alias_name"], group["new_fd"], links)
    need(meta(lambda: os.listxattr(group["new_fd"])) == [], "new_xattrs_empty")
    return a
INPUTS = {}
def fixed_input(path, limit, expected=None, keep=False):
    pin, raw, identity = file_read(path, limit, expected, keep)
    INPUTS[str(path)] = dict(pin=pin, metadata=identity, limit=limit)
    return raw
def admission(auth_sha):
    need(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
         "isolated_stdlib_no_bytecode")
    need(sys.executable == "/usr/bin/python3.14" and os.getuid() == os.getgid() == 1000,
         "fixed_interpreter_and_owner")
    need(re.fullmatch("[0-9a-f]{64}", auth_sha), "authority_sha256")
    raw = fixed_input(AUTH, 16384, keep=True)
    need(hashlib.sha256(raw).hexdigest() == auth_sha, "authority_exact_bytes")
    authority = parse(raw)
    need(set(authority) == {"schema", "key", "source_freeze", "source_publication", "root_only_known_dispatcher",
         "known_H_inventory_complete", "known_H_statuses", "shared_inode_effect_ack", "external_writer_exclusion"}, "authority_fields")
    need(authority["schema"] == "ndu.worker-cache-isolation.authority.v2" and authority["key"] == "ndu-worker-v9-cache-isolation-282018167c22-v2" and
         re.fullmatch("[0-9a-f]{40}", authority["source_publication"]) and
         all(authority[k] is True for k in ("root_only_known_dispatcher",
         "known_H_inventory_complete", "shared_inode_effect_ack")) and
         authority["external_writer_exclusion"] is None, "explicit_known_scope_authority")
    jobs = authority["known_H_statuses"]
    fields = {"job_id","request_digest","exit_code","terminal_confirmed","complete","durable","stdout_eof","stderr_eof"}
    need(type(jobs) is list and 1 <= len(jobs) <= 32, "finite_known_H_inventory")
    for row in jobs:
        need(set(row) == fields and type(row["job_id"]) is str and
             re.fullmatch("[0-9a-z-]{1,96}", row["job_id"]) and
             re.fullmatch("[0-9a-f]{64}", row["request_digest"]) and
             type(row["exit_code"]) is int and all(row[k] is True for k in
             ("terminal_confirmed","complete","durable","stdout_eof","stderr_eof")),
             "known_H_terminal_receipt")
    need(len({row["job_id"] for row in jobs}) == len(jobs) and
         any(row["job_id"] == "1a2ad708b9a-d253-26c75" and row["exit_code"] == 1 for row in jobs), "distinct_receipts_include_v9")
    STATE["known_H_statuses"] = jobs
    STATE["external_writer_exclusion"] = None
    freeze = parse(fixed_input(SOURCE / "SOURCE_FREEZE.json", 65536,
                              authority["source_freeze"], True))
    need(freeze["schema"] == "ndu.worker-cache-isolation.source-freeze.v1" and set(freeze["files"]) == {"isolate_cache.py", "PLAN.json"}, "fixed_two_sources")
    fixed_input(SOURCE / "isolate_cache.py", 65536, freeze["files"]["isolate_cache.py"])
    raw = fixed_input(SOURCE / "PLAN.json", 65536, freeze["files"]["PLAN.json"], True)
    need({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == PLAN_PIN,
         "fixed_isolation_plan")
    plan = parse(raw)
    need(plan["caps"] == CAPS and plan["output_root"] == str(OUTPUT) and
         plan["source_root"] == str(SOURCE) and plan["authority"] == str(AUTH), "fixed_locations_caps")
    p = plan["python"]
    fixed_input(p["path"], p["bytes"], {k:p[k] for k in ("bytes", "sha256")})
    p = plan["original_result"]
    previous = parse(fixed_input(p["path"], p["bytes"],
                                {k:p[k] for k in ("bytes", "sha256")}, True))
    need(previous["passed"] is False and previous["first_error"] ==
         {"type":"RuntimeError", "message":"actual_expected_exit"} and
         [x["message"] for x in previous["cleanup_errors"]] ==
         ["exact_two_owned_names_same_regular_inode", "single_new_cache_file",
          "only_fixed_old_pack_alias", "retained_failed_root_unchanged"] and
         previous["source_before"] == previous["source_after"], "v9_failure_preserved")
    need([x["name"] for x in previous["commands"]] == ["six_explicit_profile_tests","compile_real_worker_host"] and
         [x["receipt"]["returncode"] for x in previous["commands"]] == [0, 101], "v9_two_known_owned_commands")
    for row in previous["commands"]:
        c = row["receipt"]
        need(all(c[k] is True for k in ("wait_returned","waitpid_ECHILD","process_group_absent")) and
             c["eof"] == {"stdout":True,"stderr":True} and c["cleanup_error"] is None, "v9_known_owned_child_closed")
    STATE["v9_closed_commands"] = [{"name":x["name"], "returncode":x["receipt"]["returncode"]} for x in previous["commands"]]
    STATE["v9_process_observations"] = previous["current_old_process_observations"]
    STATE.update(authority_pin=INPUTS[str(AUTH)]["pin"], source_publication=authority["source_publication"])
    return plan
def prepare_groups(plan):
    groups = []
    expected = [int(x) for x in plan["current_observation"]["stamp"]]
    for row in plan["groups"]:
        root = Path(row["root"])
        g = dict(row, root_fd=directory(root), stage=root / plan["stage_name"],
                 stage_name=plan["stage_name"], stage_fd=None, new_fd=None)
        need(fst(g["root_fd"]).st_dev == expected[0], "same_filesystem_for_backups")
        absent(g["root_fd"], g["stage_name"])
        for role, relative in (("primary", plan["primary_relative"]), ("alias", plan["alias_relative"])):
            path = root / relative
            g[role + "_path"], g[role + "_name"] = str(path), path.name
            g[role + "_parent"] = directory(path.parent)
            st = lst(g[role + "_parent"], path.name)
            need(stamp(st) == expected, "six_current_observations_still_exact:" + str(path))
            STATE["before"].append(dict(path=str(path), metadata=shown(st)))
        groups.append(g)
    info = meta(lambda: os.fstatvfs(groups[0]["root_fd"]))
    STATE["available_bytes_before"] = info.f_bavail * info.f_frsize
    need(STATE["available_bytes_before"] >= 3 * B + 8 * 1024**2, "temporary_space_reservation")
    return groups
def isolate(plan, groups, journal):
    global OLD
    expected = plan["current_observation"]["stamp"]
    old = opened(groups[0]["primary_name"], os.O_RDONLY | os.O_NOATIME | os.O_NONBLOCK,
                 parent=groups[0]["primary_parent"])
    OLD = old
    need(shown(fst(old)) == expected, "old_fd_matches_current_observation")
    need(meta(lambda: os.listxattr(old)) == [], "initial_old_xattrs_empty")
    found, _, _ = hash_fd(old, B)
    need(found == {"bytes": B, "sha256": DIGEST}, "initial_old_payload")
    STATE["old_before"] = dict(pin=found, metadata=shown(fst(old)))
    STATE["phase"] = "stage_three_independent_copies"
    for g in groups:
        mutate(journal, "mkdir_stage", [str(g["stage"])],
               lambda g=g: os.mkdir(g["stage_name"], 0o700, dir_fd=g["root_fd"]),
               [g["root_fd"]], old, expected)
        g["stage_fd"] = opened(g["stage_name"], os.O_RDONLY | os.O_DIRECTORY, parent=g["root_fd"])
        st = fst(g["stage_fd"])
        need(stat.S_IMODE(st.st_mode) == 0o700 and st.st_uid == st.st_gid == 1000, "private_stage")
        g["new_fd"] = mutate(journal, "create_payload", [str(g["stage"] / "new.payload")],
            lambda g=g: opened("new.payload", os.O_RDWR | os.O_CREAT | os.O_EXCL, parent=g["stage_fd"]),
            [g["stage_fd"]], old, expected)
        before, offset, digest = stamp(old_check(old, expected, 0)), 0, hashlib.sha256()
        while offset < B:
            data = read_at(old, offset, min(1048576, B-offset))
            need(data, "copy_short_input")
            digest.update(data)
            write_all(g["new_fd"], data)
            offset += len(data)
        need(read_at(old, B, 1) == b"" and digest.hexdigest() == DIGEST and
             stamp(fst(old)) == before, "copied_original_bytes_and_stable_old_inode")
        meta(lambda g=g: os.utime(g["new_fd"], ns=(fst(old).st_atime_ns, int(expected[7]))))
        sync(g["new_fd"])
        actual, _, identity = hash_fd(g["new_fd"], B)
        regular(fst(g["new_fd"]), 1)
        need(actual == found and meta(lambda g=g: os.listxattr(g["new_fd"])) == [], "new_copy_bytes_xattrs")
        STATE["copies"] += 1
        STATE["groups"].append(dict(label=g["label"], stage=str(g["stage"]),
                                    copy_pin=actual, staged_metadata=identity))
    inodes = {(fst(g["new_fd"]).st_dev, fst(g["new_fd"]).st_ino) for g in groups}
    need(len(inodes) == 3 and tuple(stamp(fst(old))[:2]) not in inodes, "three_independent_new_inodes")
    STATE["phase"] = "install_six_known_names"
    for g in groups:
        for role in ("primary", "alias"):
            parent, name, backup = g[role+"_parent"], g[role+"_name"], "old_"+role
            same_name(parent, name, old, 17)
            absent(g["stage_fd"], backup)
            mutate(journal, "retain_old_name", [g[role+"_path"], str(g["stage"]/backup)],
                lambda parent=parent,name=name,backup=backup,g=g:
                    os.rename(name, backup, src_dir_fd=parent, dst_dir_fd=g["stage_fd"]),
                [parent, g["stage_fd"]], old, expected)
            same_name(g["stage_fd"], backup, old, 17)
            absent(parent, name)
            mutate(journal, "link_new_name", [str(g["stage"]/"new.payload"), g[role+"_path"]],
                lambda parent=parent,name=name,g=g:
                    os.link("new.payload", name, src_dir_fd=g["stage_fd"],
                            dst_dir_fd=parent, follow_symlinks=False),
                [parent], old, expected)
        new_check(g, 3)
        mutate(journal, "remove_new_staging_link", [str(g["stage"]/"new.payload")],
               lambda g=g: os.unlink("new.payload", dir_fd=g["stage_fd"]),
               [g["stage_fd"]], old, expected)
        new_check(g, 2)
        STATE["installed_groups"] += 1
    STATE["phase"] = "remove_only_six_known_backup_names"
    for g in groups:
        new_check(g, 2)
        for role in ("primary", "alias"):
            backup = "old_" + role
            same_name(g["stage_fd"], backup, old, 17-STATE["old_removed"])
            mutate(journal, "unlink_old_backup", [str(g["stage"]/backup)],
                   lambda g=g,backup=backup: os.unlink(backup, dir_fd=g["stage_fd"]),
                   [g["stage_fd"]], old, expected, removed=1)
        mutate(journal, "rmdir_empty_stage", [str(g["stage"])],
               lambda g=g: os.rmdir(g["stage_name"], dir_fd=g["root_fd"]),
               [g["root_fd"]], old, expected)
    STATE["phase"] = "final_payload_and_namespace_verification"
    for g in groups:
        actual, _, _ = hash_fd(g["new_fd"], B)
        need(actual == found, "final_new_payload")
        for role in ("primary", "alias"):
            reopened = directory(Path(g[role+"_path"]).parent)
            try:
                need(stamp(fst(reopened))[:2] == stamp(fst(g[role+"_parent"]))[:2],
                     "final_canonical_parent")
                st = same_name(reopened, g[role+"_name"], g["new_fd"], 2)
                STATE["after"].append(dict(path=g[role+"_path"], pin=actual, metadata=shown(st)))
            finally:
                closed(reopened)
        absent(g["root_fd"], g["stage_name"])
    actual, _, _ = hash_fd(old, B)
    need(actual == found, "final_old_payload_unchanged")
    STATE["old_after"] = dict(pin=actual, metadata=shown(old_check(old, expected, 6)))
    return old
def source_after():
    after = {}
    for path, row in INPUTS.items():
        pin, _, identity = file_read(path, row["limit"], row["pin"])
        need(identity == row["metadata"], "same_run_source_metadata:" + path)
        after[path] = {"pin":pin, "metadata":identity}
    STATE["source_after"] = after
def partial_observation(groups, old):
    observed = {"old_fd":None, "known_paths":[], "stages":[]}
    if old is not None:
        try:
            observed["old_fd"] = shown(fst(old))
            if STATE["phase"] == "complete":
                need(observed["old_fd"] == STATE["old_after"]["metadata"], "post_verification_old_inode_changed")
        except BaseException as exc:
            ERRORS.append({"phase":"partial_old_fd", "type":type(exc).__name__, "message":str(exc)})
    for g in groups:
        for role in ("primary", "alias"):
            try:
                s = lst(g[role+"_parent"], g[role+"_name"])
                observed["known_paths"].append({"path":g[role+"_path"], "metadata":shown(s)})
                if STATE["phase"] == "complete":
                    prior = next(x for x in STATE["after"] if x["path"] == g[role+"_path"])
                    need(shown(s) == prior["metadata"], "post_verification_known_name_changed")
            except BaseException as exc:
                observed["known_paths"].append({"path":g[role+"_path"], "error":type(exc).__name__+":"+str(exc)})
                if STATE["phase"] == "complete":
                    ERRORS.append({"phase":"post_verification", "type":type(exc).__name__, "message":str(exc)})
        for name in ("new.payload", "old_primary", "old_alias"):
            if g["stage_fd"] is not None:
                try:
                    s = lst(g["stage_fd"], name)
                    observed["stages"].append({"path":str(g["stage"]/name), "metadata":shown(s)})
                except BaseException as exc:
                    observed["stages"].append({"path":str(g["stage"]/name), "error":type(exc).__name__+":"+str(exc)})
    return observed
def output_json(out, name, value, cap):
    raw = encode(value)
    need(len(raw) <= cap, "output_cap:" + name)
    charge("namespace_mutations", 1, 64)
    fd = opened(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, parent=out)
    try:
        write_all(fd, raw)
        sync(fd)
    finally:
        closed(fd)
    sync(out)
    expected = {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
    found, _, _ = file_read(OUTPUT/name, cap, expected)
    return found
def main():
    global CLOSING, OLD
    need(len(sys.argv) == 3 and sys.argv[1] == str(AUTH), "fixed_authority_arguments")
    groups, journal, out = [], None, None
    try:
        plan = admission(sys.argv[2])
        root = directory(ROOT)
        absent(root, OUTPUT.name)
        charge("namespace_mutations", 1, 64)
        os.mkdir(OUTPUT.name, 0o700, dir_fd=root)
        sync(root)
        out = opened(OUTPUT.name, os.O_RDONLY | os.O_DIRECTORY, parent=root)
        journal = Journal(out)
        journal.emit("admitted", {"key":plan["key"], "known_task_scope":"Root evidence only", "external_writer_exclusion":None})
        groups = prepare_groups(plan)
        isolate(plan, groups, journal)
        CLOSING = True
        source_after()
        need(STATE["first_error"] is None and not ERRORS, "final_identity_closure")
        STATE["phase"] = "complete"
        journal.emit("verified_complete", {"old_removed":STATE["old_removed"], "copies":STATE["copies"],
                                         "installed_groups":STATE["installed_groups"]})
    except BaseException as exc:
        CLOSING = True
        STATE["first_error"] = STATE["first_error"] or {"type":type(exc).__name__, "message":str(exc)}
        if journal is not None:
            try:
                journal.emit("first_error", STATE["first_error"])
            except BaseException as secondary:
                ERRORS.append({"phase":"failure_journal", "type":type(secondary).__name__, "message":str(secondary)})
    STATE["partial_observation"] = partial_observation(groups, OLD)
    if journal is not None:
        closed(journal.fd)
    for fd in list(FDS - ({out} if out is not None else set())):
        closed(fd)
    if STATE["first_error"] is None and ERRORS:
        STATE["first_error"] = dict(ERRORS[0])
    result = dict(schema="ndu.worker-cache-isolation.result.v1",
                  passed=STATE["phase"] == "complete" and STATE["first_error"] is None and not ERRORS,
                  state=STATE, source_before=INPUTS, cleanup_errors=ERRORS,
                  work_before_outputs=dict(WORK), namespace_exclusion_verified_by_script=False,
                  unknown_names_addressed=False, old_payload_write_calls=0,
                  observed_now_not_failure_time=True, old_failure_rewritten=False,
                  automatic_rollback=False, new_retained_epoch_established=False)
    code = 0 if result["passed"] else 1
    try:
        need(out is not None and journal is not None, "no_output_owner_before_admission")
        jp, _, _ = file_read(OUTPUT/"JOURNAL.jsonl", 1048576)
        result["journal"] = dict(pin=jp, complete_records_written=journal.written,
                                 complete_records_fsynced=journal.durable)
        rp = output_json(out, "RESULT.json", result, 1048576)
        output_json(out, "MANIFEST.json", {"schema":"ndu.worker-cache-isolation.files.v1",
                    "files":{"RESULT.json":rp,"JOURNAL.jsonl":jp}}, 65536)
    except BaseException as exc:
        code = 1
        ERRORS.append({"phase":"final_outputs", "type":type(exc).__name__, "message":str(exc)})
    for fd in list(FDS):
        try:
            closed(fd)
        except BaseException as exc:
            code = 1
            ERRORS.append({"phase":"close", "type":type(exc).__name__, "message":str(exc)})
    if ERRORS:
        code = 1
    print(json.dumps({"schema":"ndu.worker-cache-isolation.terminal.v1", "exit_code":code,
          "phase":STATE["phase"],"first_error":STATE["first_error"],"errors":ERRORS,
          "work_after_outputs":WORK,"elapsed_seconds":time.monotonic()-START},
          sort_keys=True, allow_nan=False), flush=True)
    return code
if __name__ == "__main__":
    raise SystemExit(main())
