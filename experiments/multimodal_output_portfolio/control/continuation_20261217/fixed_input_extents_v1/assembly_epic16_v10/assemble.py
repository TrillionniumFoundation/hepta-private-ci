"""Assemble all EPIC16 through the fixed shared source graph; no network or automatic continuation."""
import hashlib, json, os, re, resource, stat, sys, time
from pathlib import Path, PurePosixPath

START = time.monotonic()
DEADLINE = START + 840
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1")
HELPER = TASK / "verify_01/source.original.py"
HELPER_SHA = "07ccb597c01a489e4e72a5563d0d46d37e6b302e620231c326bdcf3ce11031df"
HELPER_GIT = "fab5d10da45bc458e50031f3ff1cdae2b91c3bee"
PLAN_SHA = "652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"
PLAN_GIT = "8e79b282d38ca272c06632b23b1fc5e020213cd4"
PREFIX_SHA = "985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"
PREFIX_GIT = "8ead1febf31be081c6c8c70e9135db23124bb455"
PHASE_SHA = "ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"
PHASE_GIT = "c34e5632a15202da95986d1bd7819b5e8caa1271"
CHUNK = 1048576
OUT, C = None, None
CREATED, META_BYTES = False, 0
META_FILES, IMMUTABLE_METADATA = {}, []
R = {"schema": "hepta.fixed-inputs.assembly.v10", "complete": False, "objects": [],
     "network_requests": 0, "automatic_next_stage": False, "old_files_modified": False,
     "full_model_verified": False, "all_epic16_verified": False, "model_loaded": False,
     "encoder_accepted": False, "science_executed": False, "input_snapshot_is_not_immutable_lease": True}

PARSER_PATH = TASK.parent/"ndu-fixed-input-source-graph-20261218-v5.py"
PARSER_PIN = {"bytes":64673,"sha256":"bc5384c5336db9467340eab0fbf42958a7f8a99046228a70f11c93e1c939ddcf","git_blob":"b52f6bf55ac10d7b5944a970f6bfd664b8da8a53"}

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def checkpoint():
    need(time.monotonic() < DEADLINE, "SHARED_840_SECOND_DEADLINE")

def failure(exc):
    code = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
    return {"type": type(exc).__name__, "code": code if re.fullmatch("[A-Z0-9_]+", code) else "OPERATION_FAILED",
            "errno": getattr(exc, "errno", None)}

def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,separators=(",",":")) + "\n").encode()

def encode_receipt():
    value = dict(R)
    for key in ("fragmented_sources","failed_attempts"):
        name = key+".json"
        if key in value and name in META_FILES:
            value[key] = {"schema":"hepta.assembly-json-reference.v1",
                          "path":name,"identity":META_FILES[name]}
    return encode(value)

def frozen_helper():
    need(HELPER.resolve() == HELPER, "HELPER_CANONICAL")
    fd = os.open(HELPER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == 14150, "HELPER_FILE")
        raw = os.read(fd, 32769)
        after = os.fstat(fd)
        fp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(len(raw) == 14150 and fp(before) == fp(after) and fp(after) == fp(os.stat(HELPER, follow_symlinks=False))
             and hashlib.sha256(raw).hexdigest() == HELPER_SHA, "HELPER_FROZEN_BYTES")
    finally:
        os.close(fd)
    namespace = {"__name__": "_frozen_prefix_contract", "__file__": str(HELPER)}
    exec(compile(raw, str(HELPER), "exec"), namespace)
    namespace.update(START=START, DEADLINE=DEADLINE, TASK=TASK, OUT=None, R={}, CREATED=False, USED=0)
    readonly = ("check_plan", "read_small", "resource_state", "fingerprint", "identity")
    return {name: namespace[name] for name in readonly}, raw

def save(name, raw):
    global META_BYTES
    need(CREATED and len(raw) <= 262144 and META_BYTES + len(raw) <= 1048576, "METADATA_BOUND")
    META_BYTES += len(raw)
    path = OUT / name
    tmp = path.with_name(path.name + ".preparing")
    with tmp.open("xb") as f:
        need(f.write(raw) == len(raw), "METADATA_SHORT_WRITE")
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, path)
    META_FILES[name] = C["identity"](raw)

def remember(path, bound, expected=None):
    raw, fp = C["read_small"](path, bound)
    observed = C["identity"](raw)
    if expected is not None:
        need(type(expected.get("bytes")) is int and 0 < expected["bytes"] <= bound
             and all(observed[k] == expected[k] for k in ("bytes", "sha256", "git_blob")),
             "ORIGINAL_METADATA_IDENTITY")
    IMMUTABLE_METADATA.append((path, raw))
    return raw, observed, fp

def hashers(size):
    return hashlib.sha256(), hashlib.md5(), hashlib.sha1(b"blob " + str(size).encode() + b"\0")

def hash_result(h, size):
    return {"bytes": size, "sha256": h[0].hexdigest(), "md5": h[1].hexdigest(), "git_blob": h[2].hexdigest()}

def stream_input(path, expected, target_fd, aggregate, progress):
    checkpoint()
    need(path.is_absolute() and path.resolve() == path, "CANONICAL_PAYLOAD")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    count, h = 0, hashers(expected["bytes"])
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == expected["bytes"]
             and C["fingerprint"](before) == expected["stat"], "INPUT_SIZE_OR_SNAPSHOT_CHANGED")
        while count <= expected["bytes"]:
            checkpoint()
            block = os.read(fd, min(CHUNK, expected["bytes"]+1-count))
            if not block:
                break
            need(count + len(block) <= expected["bytes"], "INPUT_LONG")
            for f in h:
                f.update(block)
            count += len(block)
            view = memoryview(block)
            while view:
                checkpoint()
                n = os.write(target_fd, view)
                need(n > 0, "ASSEMBLY_SHORT_WRITE")
                for f in aggregate:
                    f.update(view[:n])
                progress["written_bytes"] += n
                view = view[n:]
        after = os.fstat(fd)
        need(count == expected["bytes"] and C["fingerprint"](before) == C["fingerprint"](after)
             and C["fingerprint"](after) == C["fingerprint"](os.stat(path, follow_symlinks=False)),
             "INPUT_CHANGED_DURING_READ")
        found = hash_result(h, count)
        need(found["sha256"] == expected["sha256"] and
             (expected.get("md5") is None or found["md5"] == expected["md5"]) and
             (expected.get("git_blob") is None or found["git_blob"] == expected["git_blob"]),
             "FULL_INPUT_HASH")
        return dict(found, stat_before=C["fingerprint"](before), stat_after=C["fingerprint"](after))
    finally:
        os.close(fd)

def final_disk_hash(path, size):
    checkpoint()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    count, h = 0, hashers(size)
    try:
        before = os.fstat(fd)
        need(path.resolve() == path and stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == size, "FINAL_REGULAR_FILE")
        while count <= size:
            checkpoint()
            block = os.read(fd, min(CHUNK, size+1-count))
            if not block:
                break
            count += len(block)
            for f in h:
                f.update(block)
        after = os.fstat(fd)
        need(count == size and C["fingerprint"](before) == C["fingerprint"](after)
             and C["fingerprint"](after) == C["fingerprint"](os.stat(path, follow_symlinks=False)), "FINAL_CHANGED")
        need(all(len(encode(C["fingerprint"](s))) <= 160 for s in (before,after)), "FINAL_STAT_METADATA_BOUND")
        return dict(hash_result(h, count), stat_before=C["fingerprint"](before), stat_after=C["fingerprint"](after))
    finally:
        os.close(fd)

def assemble_object(obj, plan, prefixes, extents, tags):
    parts, cursor = [], 0
    if obj["prefix_id"] is not None:
        p = next(x for x in plan["prefixes"] if x["id"] == obj["prefix_id"])
        observed = prefixes[p["id"]]
        parts.append({"kind": "verified_existing_prefix", "id": p["id"], "first": 0, "last": p["last"],
            "path": Path(p["source_path"]), "expected": {"bytes": p["bytes"], "sha256": p["expected_sha256"],
                "md5": p["expected_md5"], "stat": observed["stat_after"]},
            "receipt": plan["source_receipts"][p["source_receipt"]],
            "record": observed["record_identity"], "record_path": observed["record_path"]})
        cursor = p["bytes"]
    specs = {x["id"]: x for x in plan["extents"]}
    for key in obj["extent_ids"]:
        spec, found = specs[key], extents[key]
        need(spec["first"] == cursor and spec["last"]+1 <= obj["bytes"], "EXACT_ORDERED_COVERAGE")
        parts.append({"kind": ("recovered_extent" if found.get("replacement") else
            "fragmented_extent" if found.get("fragmentation") else
            "superseding_extent" if found.get("supersession") else "completed_extent"), "id": key, "first": spec["first"], "last": spec["last"],
            "path": found["path"], "expected": found["disk"], "receipt": found["receipt_identity"],
            "record": found["record_identity"], "record_path": found["record_path"], "phase_index": found["phase_index"],
            "replacement": found.get("replacement"), "supersession": found.get("supersession"),
            "fragmentation": found.get("fragmentation")})
        cursor = spec["last"]+1
    need(cursor == obj["bytes"] and bool(parts), "FULL_OBJECT_COVERAGE")
    rel = PurePosixPath(obj["relative_path"])
    need(not rel.is_absolute() and str(rel) == obj["relative_path"] and
         all(x not in ("", ".", "..") for x in rel.parts), "OUTPUT_RELATIVE_PATH")
    final = OUT / ("model" if obj["collection"] == "model" else "media") / rel
    final.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(final.parent.resolve() == final.parent, "OWNED_OUTPUT_PARENT")
    partial = final.with_name(final.name+".partial")
    row = {"object_id": obj["id"], "object_index": obj["object_index"], "collection": obj["collection"],
        "original_url": obj["url"], "relative_path": obj["relative_path"], "expected_bytes": obj["bytes"],
        "expected_full_identity": obj["full_identity"], "publisher_md5": obj["publisher_md5"],
        "expected_etag": obj["etag"], "observed_extent_etag": tags.get(obj["id"]),
        "written_bytes": 0, "complete": False, "retained_path": str(partial),
        "partial_identity_verified": False, "ordered_provenance": []}
    R["active_object"] = row
    fd, aggregate = None, hashers(obj["bytes"])
    try:
        need(not os.path.lexists(final), "FINAL_ALREADY_EXISTS")
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        for part in parts:
            disk = stream_input(part["path"], part["expected"], fd, aggregate, row)
            row["ordered_provenance"].append({"kind": part["kind"], "id": part["id"],
                "first": part["first"], "last": part["last"], "source_path": str(part["path"]),
                "source_receipt_identity": part["receipt"], "source_record_identity": part["record"],
                "source_record_path": part["record_path"], "phase_index": part.get("phase_index"),
                "independent_input_disk_identity": disk, "replacement": part.get("replacement"),
                "supersession": part.get("supersession"), "fragmentation": part.get("fragmentation")})
        need(row["written_bytes"] == obj["bytes"], "FULL_WRITTEN_SIZE")
        streamed = hash_result(aggregate, row["written_bytes"])
        os.fsync(fd)
        need(os.fstat(fd).st_size == obj["bytes"], "FINAL_STREAM_SIZE")
        os.close(fd)
        fd = None
        os.rename(partial, final)
        row["retained_path"] = str(final)
        final.chmod(0o444)
        observed = final_disk_hash(final, obj["bytes"])
        need(all(observed[k] == streamed[k] for k in ("bytes", "sha256", "md5", "git_blob")), "FINAL_DISK_STREAM_IDENTITY")
        pin = obj["full_identity"]
        need((pin["kind"] == "sha256" and observed["sha256"] == pin["sha256"]) or
             (pin["kind"] == "git_blob_sha1" and observed["git_blob"] == pin["git_blob"]) or
             (pin["kind"] == "publisher_md5_then_observed_full_sha256" and observed["md5"] == pin["md5"]),
             "COMPLETE_PUBLISHER_IDENTITY")
        row.update(complete=True, full_original_identity_matched=True, independent_final_disk_hash_verified=True,
                   partial_identity_verified=True, final_disk_identity=observed)
    except BaseException as exc:
        row["error"] = failure(exc)
        raise
    finally:
        if fd is not None:
            try:
                row["file_bytes_on_close"] = os.fstat(fd).st_size
                os.fsync(fd)
            except BaseException as exc:
                row["close_error"] = failure(exc)
            finally:
                os.close(fd)
        row["streamed_identity_before_final_publication"] = hash_result(aggregate, row["written_bytes"])
        name = "objects/%02d.json" % obj["object_index"]
        raw = encode(row)
        save(name, raw)
        summary = {k: row[k] for k in ("object_id", "object_index", "collection", "original_url", "relative_path",
                                      "expected_bytes", "publisher_md5", "written_bytes", "complete", "retained_path")}
        summary.update(record_path=name, record_identity=C["identity"](raw),
                       final_disk_identity=row.get("final_disk_identity"), error=row.get("error"))
        R["objects"].append(summary)
        R.pop("active_object", None)


def main():
    global C, OUT, CREATED
    code, parser = 1, None
    try:
        need(len(sys.argv) == 3 and all(re.fullmatch("[0-9a-f]{64}", x) for x in sys.argv[1:]), "BOUND_ARGUMENTS")
        need(sys.platform == "linux" and sys.version_info[:3] == (3,12,3)
             and sys.executable == "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python",
             "FROZEN_PYTHON")
        need(TASK.resolve() == TASK and Path(__file__).absolute() ==
             TASK.parent/"ndu-fixed-input-assembly-epic-v10-20261218.py", "CANONICAL_SOURCE")
        C, helper_raw = frozen_helper()
        source_raw, source_id, _ = remember(Path(__file__).absolute(),65536)
        need(source_id["sha256"] == sys.argv[1], "SOURCE_SHA")
        parser_raw, parser_id, _ = remember(PARSER_PATH,65536,PARSER_PIN)
        bind_raw = sys.stdin.buffer.read(65537)
        need(len(bind_raw) <= 65536 and hashlib.sha256(bind_raw).hexdigest() == sys.argv[2], "BINDING_SHA")
        binding = json.loads(bind_raw)
        parser = {"__name__":"_fixed_epic_source_graph","__file__":str(PARSER_PATH)}
        exec(compile(parser_raw,str(PARSER_PATH),"exec"),parser)
        definitions = parser["configure"](C["read_small"],C["identity"],checkpoint,save,START,DEADLINE,final_disk_hash)
        prefix_status = parser["terminal"](binding["prefix_status_original"],"1a28a8c49fc-774e-6225",True)
        plan_raw, plan_id, _ = remember(TASK/"verify_01/plan.original.json",262144,
            {"bytes":210097,"sha256":PLAN_SHA,"git_blob":PLAN_GIT})
        plan = json.loads(plan_raw)
        C["check_plan"](plan)
        prefix_raw, prefix_id, prefixes = parser["load_prefix"](plan)
        R.update(collection="epic16",source=source_id,source_graph=parser_id,metadata_definitions=definitions,
                 helper=C["identity"](helper_raw),plan=plan_id,prefix_receipt=prefix_id,prefix_terminal=prefix_status,
                 binding=C["identity"](bind_raw),resources=C["resource_state"](plan),
                 normal_H_status_authentication="ROOT must independently authenticate every complete original terminal envelope")
        need(len(encode(R["resources"])) <= 8192, "RESOURCE_METADATA_BOUND")
        os.umask(0o077)
        OUT = TASK/"assembly_epic16_10"
        OUT.mkdir(mode=0o700)
        CREATED = True
        (OUT/"objects").mkdir()
        for name,raw in (("source.original.py",source_raw),("source_graph.original.py",parser_raw),
            ("helper.original.py",helper_raw),("plan.reference.json",encode(dict(plan_id,path=str(TASK/"verify_01/plan.original.json")))),
            ("metadata_definitions.reference.json",encode(definitions)),("prefix_receipt.original.json",prefix_raw),
            ("binding.original.json",bind_raw),("prefix.status.original.json",binding["prefix_status_original"].encode())):
            save(name,raw)
        extents,tags,provenance = parser["collect"](plan,binding,prefix_raw)
        R.update(provenance)
        R["all_selected_part_record_bodies_and_payloads_independently_verified"] = True
        objects = [o for o in plan["objects"] if o["collection"] == "epic16"]
        need(len(objects) == 16 and sum(o["bytes"] for o in objects) == 1956384776, "FULL_COLLECTION")
        for obj in objects:
            checkpoint()
            assemble_object(obj,plan,prefixes,extents,tags)
        for path,before in IMMUTABLE_METADATA+[(Path(p),b) for p,b in parser["IMMUTABLE_METADATA"].items()]:
            after,_ = C["read_small"](path,262144)
            need(after == before, "SOURCE_METADATA_CHANGED")
        after,_ = C["read_small"](HELPER,32768)
        need(after == helper_raw, "HELPER_CHANGED")
        R["source_metadata_unchanged"] = True
        R["resources_after"] = C["resource_state"](plan)
        need(len(encode(R["resources_after"])) <= 8192, "RESOURCE_METADATA_BOUND")
        need(R["resources_after"]["cgroup_membership"] == R["resources"]["cgroup_membership"], "CGROUP_CHANGED")
        need(len(R["objects"]) == 16 and all(x["complete"] for x in R["objects"]), "ALL_OBJECTS")
        checkpoint()
        R.update(complete=True,full_model_verified=False,all_epic16_verified=True,complete_object_bytes=1956384776)
        code = 0
    except BaseException as exc:
        R.update(complete=False,full_model_verified=False,all_epic16_verified=False,error=failure(exc))
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code,elapsed_seconds=time.monotonic()-START,cpu_seconds=usage.ru_utime+usage.ru_stime,
                 maxrss_bytes=usage.ru_maxrss*1024,metadata_reserved_bytes_before_receipt=META_BYTES,
                 shared_checkpoint_seconds=840,outer_seconds_requested=900,
                 evidence=[dict(path=k,**v) for k,v in sorted(META_FILES.items())])
        if parser and "IMMUTABLE_METADATA" in parser:
            R["source_graph_actual_metadata_files_read"] = len(parser["IMMUTABLE_METADATA"])
            R["source_graph_actual_metadata_unique_bytes"] = sum(map(len,parser["IMMUTABLE_METADATA"].values()))
        raw = encode_receipt()
        need(len(raw) <= 262144, "FINAL_RECEIPT_BOUND")
        if CREATED:
            try:
                save("receipt.json",raw)
            except BaseException as exc:
                R.update(complete=False,full_model_verified=False,all_epic16_verified=False,exit_code=1,publication_error=failure(exc))
                raw,code = encode_receipt(),1
                need(len(raw) <= 262144, "FAILED_RECEIPT_BOUND")
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
