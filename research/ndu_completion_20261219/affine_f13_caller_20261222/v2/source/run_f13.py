"""One finite conditional full-f13 qualification, using unchanged retained leaf byte IO functions."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT/"qualification_run_v1"
LEAF = Path("/home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02")
IO_SHA = "c8bb654afcc58dbaaad5b679800031860b4a8268471beb259a19d720fa8c5792"
CALL = Path("/home/qian-qi/.cache/ndu-affine-call-capsule-source-282018167c22-v1")
F12_ROOT = Path("/home/qian-qi/.cache/ndu-affine-f12-caller-checker-source-282018167c22-v1")
F12_RUN = F12_ROOT/"qualification_run_v1"
F12_ORDER = tuple("hia_affine_f12_"+name for name in
                 ("binding","decode","reference","summary","machine","evidence","proof","receipt"))
ORDER = tuple("hia_affine_f13_"+name for name in
              ("binding","decode","reference","summary","machine","evidence","proof","receipt"))
STARTED = time.monotonic()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bootstrap_io():
    path = LEAF/"source/qualify_affine_leaves.py"
    require(path.resolve(strict=True) == path, "IO bootstrap canonical path")
    fd,primary,raw = None,None,b""
    try:
        fd = os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size == 19058, "IO bootstrap regular/extent")
        while len(raw) <= 19058:
            data = os.read(fd,19059-len(raw))
            raw += data
            if not data:
                break
        after = os.fstat(fd)
        fields = ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_nlink","st_mode")
        require(all(getattr(before,k) == getattr(after,k) for k in fields)
                and len(raw) == 19058 and hashlib.sha256(raw).hexdigest() == IO_SHA,
                "IO bootstrap exact bytes")
    except BaseException as exc:
        primary = exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as exc:
                if primary is None:
                    primary = exc
                else:
                    primary.add_note("IO bootstrap close: "+repr(exc))
    if primary is not None:
        raise primary
    spec = importlib.util.spec_from_file_location("retained_leaf_qualification_io",path)
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw,str(path),"exec"),module.__dict__)
    module.RUN,module.STARTED = RUN,STARTED
    return module


def emergency_result(result):
    raw = (json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    require(len(raw) <= 2097152, "emergency metadata cap")
    fd = os.open(RUN/"RESULT.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    primary = None
    try:
        offset = 0
        while offset < len(raw):
            count = os.write(fd,raw[offset:])
            require(count > 0, "emergency metadata progress")
            offset += count
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            if primary is None:
                primary = exc
            else:
                primary.add_note("emergency metadata close: "+repr(exc))
    if primary is not None:
        raise primary



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--selection",type=Path,required=True)
    parser.add_argument("--selection-sha256",required=True)
    args = parser.parse_args()
    RUN.mkdir(parents=False,exist_ok=False,mode=0o700)
    result = {"schema":"ndu.affine-f13-caller-qualification.v2","source_revision":2,"passed":False,
              "cases":[],"first_error":None,"cleanup_errors":[],
              "whole_affine_proved":False,"production_adopted":False,
              "new_Native_calls":0,"new_HIA_compiler_calls":0,"neural_model_calls":0,
              "prior_callee_solver_replays":0,"requires_actual_H0_and_full_EOF":True}
    io,freeze,source_before,compiler_before,payload,proof = (None,)*6
    compiler,build,source_map,inherited,selection,retained = (None,)*6
    try:
        require(not any(k.startswith("HEPTA_HIA_") for k in os.environ),"native selection forbidden")
        sys.dont_write_bytecode = True
        sys.pycache_prefix = str(RUN/"empty_bytecode_cache")
        io = bootstrap_io()
        freeze = json.loads(io.read(ROOT/"SOURCE_FREEZE.json",32768,args.freeze_sha256))
        source_map = {}
        require(type(freeze["files"]) is list and 1 <= len(freeze["files"]) <= 32,"new source count")
        for row in freeze["files"]:
            relative = Path(row["path"])
            require(not relative.is_absolute() and ".." not in relative.parts
                    and row["path"] not in source_map and 0 <= row["bytes"] <= 65536,
                    "new source inventory")
            source_map[row["path"]] = io.read(ROOT/relative,row["bytes"],row["sha256"])
        source_before = {k:hashlib.sha256(v).hexdigest() for k,v in source_map.items()}
        bindings = json.loads(source_map["SOURCE_BINDINGS.json"])
        inherited = {}
        require(len(bindings["inherited_source_files"]) == 17,"fixed inherited IO/checker count")
        for row in bindings["inherited_source_files"]:
            require(row["path"].startswith(str(LEAF)+"/source/")
                    or row["path"].startswith(str(CALL)+"/source/")
                    or row["path"].startswith(str(F12_ROOT)+"/source/"),"inherited source root")
            require(row["path"] not in inherited,"unique inherited source")
            inherited[row["path"]] = io.read(row["path"],row["bytes"],row["sha256"])
        selection = json.loads(io.read(args.selection,4096,args.selection_sha256))
        require(set(selection) == {"hepta_root","z3_site","solver_identity"},"selection shape")
        compiler = Path(selection["hepta_root"]).resolve(strict=True)
        require(compiler == Path("/home/qian-qi/.cache/ndu-hia-fixed-compiler-d3-checkout-282018167c22-v1/checkout"),
                "exact actual d3 compiler")
        site = Path(selection["z3_site"]).resolve(strict=True)
        require(site.is_dir(),"existing solver site")
        sys.path[:0] = [str(compiler),str(site)]
        payload = {key:io.read(path,131072) for key,path in io.INPUTS.items()}
        build = json.loads(payload["build"])
        require(hashlib.sha256(payload["build"]).hexdigest() ==
                "ba0524887b2276f4d7ec622f495013d52de9f17f2d3a8accbd601c20536c1f2a",
                "actual build pin")
        compiler_before = io.compiler_snapshot(compiler,build["compiler_dependency"]["files"])
        import hepta
        require(Path(hepta.__file__).resolve(strict=True) == compiler/"hepta/__init__.py","Hepta origin")
        modules = {}

        def load(name,path,raw,namespace="hepta."):
            spec = importlib.util.spec_from_file_location(namespace+name,path)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            exec(compile(raw,str(path),"exec"),mod.__dict__)
            modules[name] = mod
            return mod
        for name in io.ORDER:
            path = LEAF/"source"/(name+".py")
            load(name,path,inherited[str(path)])
        for name in ("hia_affine_call_binding","hia_affine_call_evidence"):
            path = CALL/"source"/(name+".py")
            load(name,path,inherited[str(path)])
        for name in F12_ORDER:
            path = F12_ROOT/"source"/(name+".py")
            load(name,path,inherited[str(path)])
        for name in ORDER:
            path = ROOT/"source"/(name+".py")
            load(name,path,source_map["source/"+name+".py"])
        tests = load("qualification_cases",ROOT/"source/qualification_cases.py",
                     source_map["source/qualification_cases.py"],"f13_caller_")
        binding,checker,receipts = (modules["hia_affine_f13_"+n] for n in ("binding","proof","receipt"))
        retained,f12_bundle = {},{}
        require(len(bindings["retained_f12_files"]) == 21,"fixed complete f12 evidence count")
        for row in bindings["retained_f12_files"]:
            require(row["path"] == str(F12_RUN/row["name"])
                    and not Path(row["name"]).is_absolute() and ".." not in Path(row["name"]).parts
                    and row["path"] not in retained and 0 < row["bytes"] <= 2097152,"retained f12 identity")
            raw = io.read(row["path"],row["bytes"],row["sha256"])
            retained[row["path"]] = raw
            f12_bundle[row["name"]] = raw
        require(len(f12_bundle) == 21 and sum(map(len,retained.values())) == 499834,
                "complete retained f12 original bytes")
        f12_pins = bindings["actual_f12_metadata_pins"]
        row = {"name":"F01_actual_whole_function_binding","attempted":True,"passed":False,"status":"incomplete"}
        result["cases"].append(row)
        checked,item,_pins = binding.bind_f13(payload,io.checkpoint)
        row.update(passed=True,status="passed",detail={
            "range":item["range"],"frame_bytes":item["frame_bytes"],"calls":list(binding.CALLS)})
        row = {"name":"F02_full_f13_conditional_proof","attempted":True,"passed":False,"status":"incomplete"}
        result["cases"].append(row)
        error = None
        try:
            proof = checker.validate_f13(payload,f12_bundle,f12_metadata_pins=f12_pins,
                    expected_solver=selection["solver_identity"],query_directory=RUN/"queries")
        except BaseException as exc:
            error = exc
            if isinstance(exc,checker.SafeCoreRejected):
                proof = exc.validation
        if proof is not None:
            row["returned_query_count"] = sum(r.get("returned") is True for r in proof["obligations"])
        if error is not None:
            raise error
        require(proof is not None and proof["complete"] is True
                and [(r["name"],r["expected"]) for r in proof["obligations"]] == list(checker.OBLIGATIONS)
                and all(r.get("started") is True and r.get("returned") is True
                        and r.get("result") == r["expected"] for r in proof["obligations"]),
                "complete five actual conditional proof outcomes")
        row.update(passed=True,status="passed")
        read_query = lambda name:io.read(RUN/"queries"/name,1048576)
        row = {"name":"F03_saved_query_custody","attempted":True,"passed":False,"status":"incomplete"}
        result["cases"].append(row)
        row.update(passed=True,status="passed",detail=receipts.check_f13_receipt(proof,read_query))
        result["negative_query_io"] = tests.remaining(modules,payload,f12_bundle,f12_pins,proof,
                    read_query,RUN/"counterexamples",result["cases"],io.checkpoint)
        require(len(result["cases"]) == 17 and all(r["passed"] for r in result["cases"]),"17 finite outcomes")
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type":type(exc).__name__,"message":str(exc),
                                 "notes":list(getattr(exc,"__notes__",[]))}
    finally:
        if io is not None:
            if proof is not None:
                try:
                    io.write_json("F13_PROOF.json",proof)
                except BaseException as exc:
                    result["cleanup_errors"].append({"stage":"proof_save","error":repr(exc)})
            try:
                if source_before is not None:
                    io.read(ROOT/"SOURCE_FREEZE.json",32768,args.freeze_sha256)
                    require(all(io.read(ROOT/r["path"],r["bytes"],r["sha256"]) == source_map[r["path"]]
                                for r in freeze["files"]),"new source changed")
                    result["source_before_after_equal"] = True
                if inherited is not None:
                    require(all(io.read(p,len(raw)) == raw for p,raw in inherited.items()),"inherited source changed")
                    result["inherited_before_after_equal"] = True
                if compiler_before is not None:
                    io.read(args.selection,4096,args.selection_sha256)
                    require(io.compiler_snapshot(compiler,build["compiler_dependency"]["files"]) == compiler_before,
                            "compiler source changed")
                    result["compiler_before_after_equal"] = True
                if payload is not None:
                    require(all(io.read(io.INPUTS[k],len(raw)) == raw for k,raw in payload.items()),"actual inputs changed")
                    result["input_before_after_equal"] = True
                if retained is not None:
                    require(all(io.read(p,len(raw)) == raw for p,raw in retained.items()),"retained callee evidence changed")
                    result["retained_callee_before_after_equal"] = True
            except BaseException as exc:
                result["cleanup_errors"].append({"stage":"final_identity","error":repr(exc)})
        if result["cleanup_errors"]:
            result["passed"] = False
            if result["first_error"] is None:
                result["first_error"] = {"type":"CleanupFailure","detail":result["cleanup_errors"][0]}
    query_rows = ([] if proof is None else list(proof["obligations"]))
    query_rows += [r["query"] for r in result["cases"] if "query" in r]
    result["new_solver_checks"] = {"planned_max":10,
        "started":sum(r.get("started") is True for r in query_rows),
        "returned":sum(r.get("returned") is True for r in query_rows),
        "answers":{k:sum(r.get("result") == k for r in query_rows) for k in ("sat","unsat","unknown")}}
    result["not_run_cases"] = 17-len(result["cases"])
    result["attempted_not_passed"] = sum(not r["passed"] for r in result["cases"])
    result["tracked_io_before_metadata"] = None if io is None else dict(io.COUNTS)
    result["bootstrap_read_reservation"] = 19059
    result["elapsed_before_metadata_seconds"] = time.monotonic()-STARTED
    if io is None:
        emergency_result(result)
        print(json.dumps({"passed":False,"complete_inventory":False,"phase":"IO_bootstrap"}),flush=True)
        return 1
    late = False
    try:
        io.checkpoint()
    except BaseException as exc:
        late = True
        result["passed"] = False
        result["cleanup_errors"].append({"stage":"pre_metadata_deadline","error":repr(exc)})
        if result["first_error"] is None:
            result["first_error"] = {"type":type(exc).__name__,"message":str(exc)}
    io.write_json("RESULT.json",result)
    if late:
        print(json.dumps({"passed":False,"complete_inventory":False,"reason":"pre_metadata_deadline"}),flush=True)
        return 1
    rows,total = io.inventory()
    io.write_json("OUTPUT_MANIFEST.json",{"files":rows,"bytes":total,"manifest_excludes_itself":True})
    final,amount = io.inventory()
    if result["passed"]:
        wanted = {"F13_PROOF.json","RESULT.json","OUTPUT_MANIFEST.json"}
        for r in proof["obligations"]:
            wanted.update(("queries/"+r["query_file"],"queries/"+r["query_file"]+".result.json"))
        for r in result["cases"]:
            if "query" in r:
                name = "counterexamples/"+r["query"]["query_file"]
                wanted.update((name,name+".result.json"))
        require(len(wanted) == 23 and {r["path"] for r in final} == wanted,"complete 23-file inventory")
    io.checkpoint()
    print(json.dumps({"passed":result["passed"],"cases":len(result["cases"]),
                      "files":len(final),"bytes":amount,"tracked_io_final":dict(io.COUNTS),
                      "elapsed_before_stdout_seconds":time.monotonic()-STARTED}),flush=True)
    io.checkpoint()
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
