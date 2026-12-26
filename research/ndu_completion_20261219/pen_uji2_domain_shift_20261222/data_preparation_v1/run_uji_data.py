"""One fixed data-only H: original 12 checks, full UJI conversion and collision evidence."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-pen-uji2-domain-282018167c22-v1")
SOURCE = ROOT / "data_source_v1"
OUTPUT = ROOT / "data_run_v1"
AUTH = ROOT / "AUTH_data_v1.json"
START = time.monotonic()
LIMITS = dict(H_seconds=300, work_seconds=240, final_seconds=280,
              memory_bytes=1073741824, cpu_percent=100)
BYTE_PIN = dict(bytes=9535, sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
CAPS = {"QUALIFICATION.json":65536, "INFERENCE.json":65536, "LABELS.json":8192,
        "DATA_RECEIPT.json":1048576, "PEN_INVENTORY.json":4194304,
        "COLLISIONS.json":16777216, "RUNTIME.json":2097152,
        "RESULT.json":2097152, "MANIFEST.json":65536}
BOOT = dict(reads=0, returned_bytes=0)
PROC = dict(read_calls=0, requested_bytes=0, returned_bytes=0)
LAST = {}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return dict(bytes=len(raw), sha256=sha256(raw).hexdigest())


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
            s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def boot(path, cap):
    need(time.monotonic() < START + 30 and BOOT["reads"] < 4, "small_bootstrap_limit")
    st = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(st.st_mode)
         and st.st_nlink == 1 and 0 <= st.st_size <= cap, "ordinary_small_bootstrap")
    BOOT["reads"] += 1
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(st), "bootstrap_open_identity")
        raw = stream.read(st.st_size + 1)
        BOOT["returned_bytes"] += len(raw)
        need(len(raw) == st.st_size and stamp(os.fstat(stream.fileno())) == stamp(st)
             == stamp(path.lstat()), "whole_bootstrap_identity")
    return raw


def runtime_snapshot(bio, deadline):
    """Observe loaded stdlib/Decimal files and mappings; no inherited numerical qualification."""
    bio.check_time(deadline)
    need(len(sys.modules) <= 512, "bounded_loaded_modules")
    modules, paths = {}, set()
    for name, module in list(sys.modules.items()):
        namespace = vars(module) if module is not None else {}
        spec = namespace.get("__spec__")
        origin = getattr(spec, "origin", None)
        fields = []
        for field in ("__file__", "__cached__"):
            value = namespace.get(field)
            if value is None:
                continue
            need(type(value) is str and len(value) <= 4096 and Path(value).is_absolute(),
                 "absolute_runtime_file")
            p = Path(value)
            if field == "__cached__" and not p.exists():
                continue
            resolved = p.resolve(strict=True)
            fields.append(dict(field=field, declared=value, canonical=str(resolved)))
            paths.add(resolved)
        modules[name] = dict(origin=origin, files=fields)
    need(PROC["read_calls"] + 2 <= 4, "two_runtime_map_observations")
    with os.fdopen(os.open("/proc/self/maps", os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        bio.check_time(deadline)
        PROC["read_calls"] += 1; PROC["requested_bytes"] += 262145
        raw = stream.read(262145); PROC["returned_bytes"] += len(raw)
        need(len(raw) <= 262144, "bounded_proc_maps")
        PROC["read_calls"] += 1; PROC["requested_bytes"] += 1
        need(stream.read(1) == b"", "proc_maps_complete_EOF")
    mappings = {}
    for line in raw.decode("utf-8", "strict").splitlines():
        fields = line.split(None, 5)
        need(len(fields) >= 5, "maps_syntax")
        if len(fields) < 6 or not fields[5].startswith("/"):
            continue
        name = fields[5]
        need(len(name) <= 4096 and not name.endswith(" (deleted)") and "\\" not in name,
             "ordinary_mapped_path")
        p = Path(name).resolve(strict=True)
        st = p.lstat()
        major, minor = (int(v, 16) for v in fields[3].split(":"))
        need(st.st_ino == int(fields[4]) and os.major(st.st_dev) == major
             and os.minor(st.st_dev) == minor, "mapped_inode_identity")
        mappings.setdefault(str(p), set()).add(fields[1] + ":" + fields[2])
        paths.add(p)
    need(len(paths) <= 512 and len(mappings) <= 128, "runtime_inventory_cap")
    files, total = {}, 0
    for path in sorted(paths):
        p, _, meta = bio.read_file(path, deadline, 64*1024**2-total)
        total += p["bytes"]
        files[str(path)] = dict(pin=p, metadata=meta)
    import decimal
    return dict(schema="hepta.uji2.stdlib-observation.v1", executable=sys.executable,
        version=sys.version, byteorder=sys.byteorder, implementation=sys.implementation.name,
        decimal_version=decimal.__version__, libmpdec_version=decimal.__libmpdec_version__,
        modules=modules, mappings={k:sorted(v) for k,v in sorted(mappings.items())},
        files=files, whole_file_bytes=total, prior_numeric_qualification_inherited=False)


def save(bio, name, value, deadline, book):
    bio.check_time(deadline)
    need(name in CAPS and name not in book["attempted"], "one_fixed_output_attempt")
    raw = canonical(value)
    need(len(raw) <= CAPS[name] and book["reserved_bytes"] + len(raw) <= 28*1024**2,
         "fixed_output_caps")
    record = dict(name=name, expected_pin=pin(raw), complete=False)
    book["attempted"].append(name)
    book["reserved_bytes"] += len(raw)
    book["attempts"].append(record)
    bio.write_new(OUTPUT/name, raw)
    actual, returned, metadata = bio.read_file(OUTPUT/name, deadline, len(raw), keep=True)
    need(returned == raw and actual == pin(raw) and stat.S_IMODE(metadata[2]) == 0o600,
         "durable_whole_output_readback")
    record.update(pin=actual, metadata=metadata, complete=True)
    return dict(pin=actual, metadata=metadata)


def main():
    global LAST
    need(len(sys.argv) == 5 and sys.argv[1] == "--source-freeze-sha256"
         and sys.argv[3] == "--authority-sha256"
         and all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in (sys.argv[2],sys.argv[4])),
         "fixed_arguments")
    need(sys.executable == "/usr/bin/python3.14" and __debug__
         and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
         and Path(__file__).resolve() == SOURCE/"run_uji_data.py"
         and ROOT.resolve(strict=True) == ROOT and SOURCE.resolve(strict=True) == SOURCE
         and not os.path.lexists(OUTPUT), "original_stdlib_owner_create_only_entry")
    os.umask(0o077)
    work_deadline = START + LIMITS["work_seconds"]
    final_deadline = START + LIMITS["final_seconds"]
    fr, ar = boot(SOURCE/"SOURCE_FREEZE.json",65536), boot(AUTH,65536)
    need(pin(fr)["sha256"] == sys.argv[2] and pin(ar)["sha256"] == sys.argv[4],
         "Root_source_authority_bytes")
    freeze, auth = json.loads(fr), json.loads(ar)
    need(freeze["schema"] == "hepta.uji2.data-source-freeze.v1"
         and freeze["source_root"] == str(SOURCE) and 1 <= len(freeze["files"]) <= 16
         and all(type(n) is str and "/" not in n and "\\" not in n
                 and n not in (".","..","SOURCE_FREEZE.json") for n in freeze["files"])
         and {p.name for p in SOURCE.iterdir()} == set(freeze["files"]) | {"SOURCE_FREEZE.json"},
         "whole_flat_source_inventory")
    need(set(auth) == {"schema","approved","source_root","output_root","source_freeze",
                       "source_publication","limits","inputs","acquisition"}
         and auth["schema"] == "hepta.uji2.data-authority.v1" and auth["approved"] is True
         and auth["source_root"] == str(SOURCE) and auth["output_root"] == str(OUTPUT)
         and auth["source_freeze"] == pin(fr) and auth["limits"] == LIMITS
         and type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40
         and set(auth["source_publication"]) <= set("0123456789abcdef"),
         "Root_only_fixed_data_authority")
    need(freeze["files"]["byte_inputs.py"] == BYTE_PIN
         and pin(boot(SOURCE/"byte_inputs.py",65536)) == BYTE_PIN, "unchanged_original_byte_reader")
    sys.path.insert(0,str(SOURCE))
    bio = importlib.import_module("byte_inputs")
    bio.READ_CAP=256*1024**2; bio.READ_CALL_CAP=4096; bio.WRITE_CAP=28*1024**2
    record = dict(schema="hepta.uji2.data-only-result.v1", passed=False, completed=False,
        first_error=None, cleanup_errors=[], source_freeze=pin(fr), authority=pin(ar),
        source_publication=auth["source_publication"], source_before={}, source_after={},
        input_before={}, input_after={}, qualification=None, preparation_work={},
        archive_work=dict(archives={}, read_reservations=0, read_calls=0,
                          requested_bytes=0, returned_bytes=0),
        PEN_work=dict(parsed_rows=0, role_joins=0, complete=False),
        collision_summary=None, collision_work=None,
        model_calls=0, HEADS_calls=0, risk_calls=0, fit_calls=0, exp_calls=0,
        network_calls=0, child_Owner_calls=0, automatic_retry=False, replacement_rows=0,
        scientific_evaluation_authorized=False, independent_generalization_passed=None)
    LAST = record
    book = dict(attempted=[], reserved_bytes=0, attempts=[])
    source_raw, input_raw, runtime, collisions = {}, {}, {}, {}
    made = False
    def checkpoint():
        bio.check_time(work_deadline)
    def error(stage, exc):
        item = dict(stage=stage,type=type(exc).__name__,message=str(exc)[:2000])
        if record["first_error"] is None:
            record["first_error"] = item
        else:
            record["cleanup_errors"].append(item)
    try:
        for name, expected in sorted(freeze["files"].items()):
            actual, raw, meta = bio.read_file(SOURCE/name,work_deadline,1048576,keep=True)
            need(actual == expected,"whole_source_pin:"+name)
            source_raw[name]=raw
            record["source_before"][str(SOURCE/name)]=dict(pin=actual,metadata=meta)
        for path, raw in ((SOURCE/"SOURCE_FREEZE.json",fr),(AUTH,ar)):
            actual, reread, meta = bio.read_file(path,work_deadline,len(raw),keep=True)
            need(reread==raw,"bootstrap_whole_join")
            record["source_before"][str(path)]=dict(pin=actual,metadata=meta)
        plan=json.loads(source_raw["EXECUTION_PLAN.json"])
        inputs=json.loads(source_raw["INPUTS.json"])
        need(plan["source_root"]==str(SOURCE) and plan["output_root"]==str(OUTPUT)
             and plan["limits"]==LIMITS and plan["output_caps"]==CAPS
             and set(plan["source_names"])==set(freeze["files"])
             and plan["source_core"]=={n:freeze["files"][n] for n in plan["source_core"]}
             and auth["inputs"]==inputs["files"] and auth["acquisition"]==inputs["acquisition"]
             and inputs["acquisition"]["publication"]=="811d1a3b2fd58120f0cc0d962ed4097767a26c90",
             "fixed_plan_complete_actual_inputs")
        for name,spec in sorted(inputs["files"].items()):
            actual, raw, meta=bio.read_file(Path(spec["path"]),work_deadline,spec["pin"]["bytes"],keep=True)
            need(actual==spec["pin"],"whole_actual_input:"+name)
            input_raw[name]=raw
            record["input_before"][spec["path"]]=dict(pin=actual,metadata=meta)
        import decimal
        import encodings.cp437
        import pen_pair_data
        import uji_pen_domain as uji
        import uji_data_audit as audit
        import test_uji_pen_domain as tests
        for n in ("byte_inputs","pen_pair_data","uji_pen_domain","uji_data_audit","test_uji_pen_domain"):
            need(Path(sys.modules[n].__file__).resolve()==SOURCE/(n+".py"),"frozen_module_origin:"+n)
        need(not any(n.split(".")[0] in ("numpy","torch","onnxruntime") for n in sys.modules),
             "stdlib_only_no_model_runtime")
        audit.admit_previous(json.loads(input_raw["UJI_RESULT"]),json.loads(input_raw["PEN_DATA_RESULT"]),
            json.loads(input_raw["PEN_DATA_RECEIPT"]),json.loads(input_raw["PEN_DATA_MANIFEST"]),
            inputs["files"]["UJI_ZIP"]["path"])
        record["accepted_acquisition"]=inputs["acquisition"]
        OUTPUT.mkdir(mode=0o700)
        made=True
        fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        primary=None
        try:
            os.fsync(fd)
        except BaseException as exc:
            primary=exc
            raise
        finally:
            try: os.close(fd)
            except BaseException as exc:
                bio.CLEANUP.append(dict(type=type(exc).__name__,message=str(exc)[:2000]))
                if primary is None: raise
        runtime["before"]=runtime_snapshot(bio,work_deadline)
        qualification=tests.run_cases(checkpoint)
        need(qualification["passed"] is True and len(qualification["cases"])==12,
             "all_original_twelve_data_checks")
        record["qualification"]=qualification
        save(bio,"QUALIFICATION.json",qualification,work_deadline,book)
        ujiparts=audit.expand(input_raw["UJI_ZIP"],"uji",checkpoint,record["archive_work"])
        penparts=audit.expand(input_raw["PEN_ZIP"],"pen",checkpoint,record["archive_work"])
        need(record["archive_work"]["read_calls"]==8
             and record["archive_work"]["requested_bytes"]==audit.MEMBER_BYTE_CAP,
             "exact_four_member_read_budget")
        prepared=uji.prepare(ujiparts["ujipenchars2.txt"],audit.UJI_MEMBERS["ujipenchars2.txt"],
                             checkpoint,record["preparation_work"])
        save(bio,"INFERENCE.json",prepared["inference"],work_deadline,book)
        save(bio,"LABELS.json",prepared["scoring"],work_deadline,book)
        save(bio,"DATA_RECEIPT.json",prepared["receipt"],work_deadline,book)
        PEN,inventory=audit.pen_inventory(penparts,json.loads(input_raw["PEN_DATA_RECEIPT"]),
                                         checkpoint,record["PEN_work"])
        save(bio,"PEN_INVENTORY.json",dict(schema="hepta.uji2.PEN-comparison-inventory.v1",
             rows=inventory,all_rows_historically_model_exposed=True,
             equality_key="sixteen raw coordinates; label excluded"),work_deadline,book)
        audit.collision_audit(ujiparts["ujipenchars2.txt"],prepared,PEN,checkpoint,collisions)
        a,b=record["preparation_work"],collisions["work"]
        need(a["complete"] is True and a["samples"]==b["samples"]==11640
             and a["points"]==b["points"] and a["points"]<=2000000
             and a["edge_checks"]+b["edge_checks"]<=2000000
             and a["sqrt_calls"]+b["sqrt_calls"]<=2000000
             and a["sampled_positions"]+b["sampled_positions"]<=11640*8
             and a["quantized_coordinates"]+b["quantized_coordinates"]<=11640*16,
             "whole_two_parse_one_transform_per_record_ledger")
        record["completed"]=True
    except BaseException as exc:
        error("data_stage",exc)

    if collisions:
        record["collision_summary"]=collisions.get("summary")
        record["collision_work"]=dict(collisions["work"])
        if made:
            try: save(bio,"COLLISIONS.json",collisions,final_deadline,book)
            except BaseException as exc: error("collision_prefix_save",exc)
    if "before" in runtime:
        try:
            runtime["after"]=runtime_snapshot(bio,final_deadline)
            need(runtime["after"]==runtime["before"],"complete_loaded_runtime_first_last")
            runtime["unchanged"]=True
        except BaseException as exc:
            runtime["unchanged"]=False
            runtime["after_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
            error("runtime_after",exc)
    for before_name,after_name in (("source_before","source_after"),("input_before","input_after")):
        for path,item in record[before_name].items():
            try:
                actual,_,meta=bio.read_file(Path(path),final_deadline,max(1,item["pin"]["bytes"]))
                now=dict(pin=actual,metadata=meta)
                record[after_name][path]=now
                need(now==item,"whole_input_first_last")
            except BaseException as exc:
                error(after_name+":"+path,exc)
    if bio.CLEANUP:
        record["cleanup_errors"].append(dict(stage="original_byte_reader_cleanup",errors=list(bio.CLEANUP)))
    if made and runtime:
        try:
            runtime["proc_IO"]=dict(PROC)
            save(bio,"RUNTIME.json",runtime,final_deadline,book)
        except BaseException as exc:
            error("runtime_evidence_save",exc)
    record["runtime_unchanged"]=runtime.get("unchanged",False)
    record["bootstrap_IO"]=dict(BOOT)
    record["proc_IO"]=dict(PROC)
    record["outputs"]={}
    if made:
        try:
            for path in sorted(OUTPUT.iterdir()):
                bio.check_time(final_deadline)
                need(path.name in set(CAPS)-{"RESULT.json","MANIFEST.json"},"only_fixed_data_outputs")
                actual,_,meta=bio.read_file(path,final_deadline,CAPS[path.name])
                attempts=[a for a in book["attempts"] if a["name"]==path.name]
                need(len(attempts)==1,"output_has_original_write_attempt")
                a=attempts[0]
                if a["complete"]:
                    need(actual==a["pin"] and meta==a["metadata"],"completed_output_full_manifest_join")
                record["outputs"][path.name]=dict(pin=actual,metadata=meta,complete=a["complete"])
        except BaseException as exc:
            error("output_inventory",exc)
    outputs=record["outputs"]
    record["output_work_before_RESULT"]=json.loads(canonical(book))
    record["byte_reader_cleanup_before_RESULT"]=list(bio.CLEANUP)
    record["IO_before_RESULT"]=dict(bio.IO)
    record["elapsed_seconds_before_RESULT"]=time.monotonic()-START
    record["passed"]=(record["completed"] and record["first_error"] is None
        and not record["cleanup_errors"] and not bio.CLEANUP and record["runtime_unchanged"]
        and set(outputs)==set(CAPS)-{"RESULT.json","MANIFEST.json"}
        and all(v["complete"] for v in outputs.values()))
    result_pin=None
    manifest_pin=None
    if made:
        result=save(bio,"RESULT.json",record,final_deadline,book)
        result_pin=result["pin"]
        files={name:item["pin"] for name,item in outputs.items()}
        files["RESULT.json"]=result_pin
        manifest=dict(schema="hepta.uji2.data-manifest.v1",passed=record["passed"],
            scientific_evaluation_authorized=False,files=files,
            output_completion={name:item["complete"] for name,item in outputs.items()},
            source_freeze=pin(fr),authority=pin(ar))
        manifest_pin=save(bio,"MANIFEST.json",manifest,final_deadline,book)["pin"]
    summary=dict(passed=record["passed"],RESULT=result_pin,MANIFEST=manifest_pin,
        first_error=record["first_error"],cleanup_errors=record["cleanup_errors"],
        qualification_passed=record["qualification"] is not None,
        full_records=record["preparation_work"].get("samples"),
        selected_digits=record["preparation_work"].get("selected_digits"),
        collision_summary=record["collision_summary"],IO_after_outputs=dict(bio.IO),
        output_work=book,model_calls=0,HEADS_calls=0,risk_calls=0,fit_calls=0,
        scientific_evaluation_authorized=False,automatic_retry=False,
        elapsed_before_stdout_seconds=time.monotonic()-START)
    raw=canonical(summary)
    need(len(raw)<=131072,"bounded_final_stdout")
    print(raw.decode("ascii"),end="",flush=True)
    return 0 if record["passed"] else 1


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False,late_error=dict(type=type(exc).__name__,
            message=str(exc)[:2000]),first_error=LAST.get("first_error"),
            completed=LAST.get("completed"),automatic_retry=False,
            model_calls=0,scientific_evaluation_authorized=False),sort_keys=True),flush=True)
        raise SystemExit(1)
