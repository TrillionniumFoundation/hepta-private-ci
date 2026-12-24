"""Fixed gamma=2 discrete expectation reference; no BSDE, PDE, model or subprocess."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
from fractions import Fraction

ROOT = Path("/home/qian-qi/.cache/ndu-crra-physical-budget-reference-282018167c22-v1")
PARENT = Path("/home/qian-qi/.cache/ndu-entropic-physical-budget-reference-282018167c22-v1")
OUT = ROOT/"run_v1"
PYTHON = ("/usr/bin/python3.14",7477160,"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
ORDER = [("ndu_moment_exact","exact_budget.py"),("ndu_moment_tree","tree_oracle.py"),
         ("ndu_crra_cases","crra_cases.py")]
READ_CAP, WRITE_CAP = 32*1024*1024, 4*1024*1024


def require(ok, text):
    if not ok:
        raise ValueError(text)


def encode(value):
    if type(value) is Fraction:
        return {"numerator":str(value.numerator),"denominator":str(value.denominator)}
    raise TypeError("unsupported result value: "+type(value).__name__)


def main():
    started = time.monotonic()
    fees = {"read_attempts":0,"read_returned_bytes":0,"write_returned_bytes":0,
            "source_compiles":0,"source_modules_executed":0,
            "exp_calls":0,"log_calls":0,"LP_library_calls":0,"subprocesses":0}
    rows = [{"case":"N%02d"%i,"status":"not_run"} for i in range(1,17)]
    before,after,cleanup,primary = {},{},[],None
    work, prior_reference = None, None
    OUT.mkdir(mode=0o700)
    def deadline():
        if time.monotonic()-started >= 27.0:
            raise TimeoutError("final reference deadline")
    def read(path, size, digest):
        fees["read_attempts"] += 1
        require(fees["read_returned_bytes"]+size+1 <= READ_CAP,"read reservation")
        fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        chunks = []
        try:
            first = os.fstat(fd)
            require(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and first.st_size == size,
                    "regular single-link fixed-size input")
            remaining = size+1
            while remaining:
                block = os.read(fd,min(65536,remaining))
                fees["read_returned_bytes"] += len(block)
                if not block: break
                chunks.append(block); remaining -= len(block); deadline()
            last = os.fstat(fd)
            require((first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns,first.st_ctime_ns) ==
                    (last.st_dev,last.st_ino,last.st_size,last.st_mtime_ns,last.st_ctime_ns),"input changed while read")
        except BaseException:
            try: os.close(fd)
            except BaseException as close_error: cleanup.append({"phase":"input_close","error":repr(close_error)})
            raise
        else:
            os.close(fd)
        raw = b"".join(chunks)
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,"complete fixed bytes/SHA")
        return raw
    def put(name, value):
        raw = (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,default=encode)+"\n").encode()
        require(fees["write_returned_bytes"]+len(raw) <= WRITE_CAP,"complete output byte cap")
        fd = os.open(OUT/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd,view)
                require(n > 0,"output write progress")
                fees["write_returned_bytes"] += n; view = view[n:]
            os.fsync(fd)
        except BaseException:
            try: os.close(fd)
            except BaseException as close_error: cleanup.append({"phase":"output_close","error":repr(close_error)})
            raise
        else:
            os.close(fd)
        return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    try:
        require(len(sys.argv) == 3 and sys.argv[1] == "--freeze-sha256","fixed CLI")
        freeze_path = ROOT/"SOURCE_FREEZE.json"
        size = freeze_path.stat(follow_symlinks=False).st_size
        require(size <= 65536,"source freeze bound")
        freeze = json.loads(read(freeze_path,size,sys.argv[2]))
        before["SOURCE_FREEZE.json"] = {"path":str(freeze_path),"bytes":size,"sha256":sys.argv[2]}
        require(freeze["schema"] == "finite-crra-one-physical-budget.source.v1","freeze schema")
        require(freeze["root"] == str(ROOT),"owned source root")
        require(set(freeze["files"]) == {"crra_cases.py","run_reference.py","INPUT_BINDINGS.json",
                "EXPERIMENT_PLAN.json","PROTOCOL_ZH.md"},"exact five local source inputs")
        require(os.path.realpath(sys.executable) == PYTHON[0],"fixed Python executable")
        read(*PYTHON)
        before["runtime_python"] = {"path":PYTHON[0],"bytes":PYTHON[1],"sha256":PYTHON[2]}
        source = {}
        for name,identity in freeze["files"].items():
            require("/" not in name and 0 < identity["bytes"] <= 65536,"source local bound")
            source[name] = read(ROOT/name,identity["bytes"],identity["sha256"])
            before[name] = {"path":str(ROOT/name),**identity}
        require(json.loads(source["EXPERIMENT_PLAN.json"])["case_ids"] == [r["case"] for r in rows],
                "fixed sixteen cases")
        require(Path(__file__).absolute() == ROOT/"run_reference.py","exact entry")
        bindings = json.loads(source["INPUT_BINDINGS.json"])
        parent_names = {"exact_budget.py","tree_oracle.py","experiment_cases.py","run_reference.py",
                        "EXPERIMENT_PLAN.json","PROTOCOL_ZH.md","SOURCE_FREEZE.json",
                        "run_v1/RESULT.json","run_v1/OUTPUT_MANIFEST.json"}
        require(bindings["schema"] == "finite-crra-one-physical-budget.inputs.v1"
                and bindings["parent_root"] == str(PARENT)
                and set(bindings["parent_files"]) == parent_names,"exact retained parent inputs")
        retained = {}
        for name,identity in bindings["parent_files"].items():
            require(0 < identity["bytes"] <= 65536,"parent bounded original")
            retained[name] = read(PARENT/name,identity["bytes"],identity["sha256"])
            before["parent:"+name] = {"path":str(PARENT/name),**identity}
        old_freeze = json.loads(retained["SOURCE_FREEZE.json"])
        old_result = json.loads(retained["run_v1/RESULT.json"])
        old_manifest = json.loads(retained["run_v1/OUTPUT_MANIFEST.json"])
        require(old_manifest == {"RESULT.json":bindings["parent_files"]["run_v1/RESULT.json"]},
                "retained full result manifest identity")
        require(old_freeze["schema"] == "finite-entropic-one-physical-budget.source.v1"
                and old_freeze["root"] == str(PARENT)
                and set(old_freeze["files"]) == parent_names -
                    {"SOURCE_FREEZE.json","run_v1/RESULT.json","run_v1/OUTPUT_MANIFEST.json"},
                "retained six-source closure")
        require(old_result["passed"] is True and old_result["first_error"] is None
                and old_result["cleanup_errors"] == []
                and old_result["source_before"] == old_result["source_after"]
                and [r["case"] for r in old_result["cases"]] == ["C%02d"%i for i in range(1,15)]
                and all(r["status"] == "passed" for r in old_result["cases"]),"retained result scope")
        for name,identity in old_freeze["files"].items():
            require(identity == bindings["parent_files"][name] ==
                    old_result["source_before"][name],"retained source/result join")
        require(old_result["source_before"]["SOURCE_FREEZE.json"] ==
                bindings["parent_files"]["SOURCE_FREEZE.json"]
                and old_result["source_before"]["runtime_python"] ==
                    {"bytes":PYTHON[1],"sha256":PYTHON[2]},"retained freeze/Python join")
        prior_reference = {"files":bindings["parent_files"],"historical_case_count":14,
                           "not_current_case_evidence":True,
                           "current_actual_H_and_EOF_still_external":True}
        module_paths = {"exact_budget.py":str(PARENT/"exact_budget.py"),
                        "tree_oracle.py":str(PARENT/"tree_oracle.py"),
                        "crra_cases.py":str(ROOT/"crra_cases.py")}
        for name in ("exact_budget.py","tree_oracle.py"):
            source[name] = retained[name]
        for module_name,name in ORDER:
            module = importlib.util.module_from_spec(importlib.util.spec_from_loader(module_name,loader=None))
            module.__file__ = module_paths[name]; sys.modules[module_name] = module
            fees["source_compiles"] += 1
            code = compile(source[name],module_paths[name],"exec")
            fees["source_modules_executed"] += 1
            exec(code,module.__dict__)
        exact,cases = sys.modules["ndu_moment_exact"],sys.modules["ndu_crra_cases"]
        work = exact.Work(started+20.0)
        cases.initialize_work(work)
        for i,(case,fn) in enumerate(cases.case_functions(work)):
            require(case == rows[i]["case"],"fixed case order")
            rows[i]["status"] = "started"; prior = dict(work.counts)
            try:
                work.check(); answer = fn(); work.check()
                rows[i].update(status="passed",output=answer)
            except BaseException as error:
                rows[i].update(status="failed",first_error={"type":type(error).__name__,"message":str(error)})
                raise
            finally:
                rows[i]["actual_counts"] = {k:work.counts[k]-prior[k] for k in work.counts
                                            if k != "maximum_fraction_bits"}
                rows[i]["cumulative_maximum_fraction_bits"] = work.counts["maximum_fraction_bits"]
        require(len(rows) == 16 and all(r["status"] == "passed" for r in rows),"all fixed cases")
        expected_counts = {"LP_calls":14,"single_tests":43,"pair_tests":74,"dual_pair_tests":74,
                           "pure_tree_policies":64,"tree_edges":128,"tree_action_values":96,
                           "manual_tree_row_checks":64,"crra_direct_action_values":16,
                           "crra_domain_refusals":4,"diagnostic_wrong_budget_LP_calls":2}
        require(all(work.counts[k] == v for k,v in expected_counts.items()),"complete fixed work count")
        require(work.counts["dual_point_tests"] <= 88
                and work.counts["dual_column_evaluations"] <= 536,"finite dual enumeration caps")
    except BaseException as error:
        primary = {"type":type(error).__name__,"message":str(error)}
    finally:
        for name,identity in before.items():
            try:
                read(identity["path"],identity["bytes"],identity["sha256"])
                after[name] = identity
            except BaseException as error:
                cleanup.append({"phase":"final_input_identity","name":name,"error":repr(error)})
        try: deadline()
        except BaseException as error: cleanup.append({"phase":"pre_result_deadline","error":repr(error)})
    passed = primary is None and not cleanup and before == after and all(r["status"] == "passed" for r in rows)
    result = {"schema":"finite-crra-one-physical-budget.result.v1","passed":passed,
              "scope":"gamma=2 positive rational discrete expectation representation and fixed complete columns only",
              "prior_reference":prior_reference,"root_information":"trivial before the declared chance nodes",
              "cases":rows,"first_error":primary,"cleanup_errors":cleanup,
              "source_before":before,"source_after":after,"arithmetic":None if work is None else work.counts,
              "IO_before_result":dict(fees),"elapsed_before_result":time.monotonic()-started,
              "runtime":{"python":sys.version,"executable":sys.executable},
              "numeric_log_or_exp_evaluated":False,"general_NDU_proved":False,
              "BSDE_or_PDE_numerically_solved":False,"new_neural_network_gain_demonstrated":False,
              "actual_H_exit_and_EOF_are_external":True}
    identity = put("RESULT.json",result)
    put("OUTPUT_MANIFEST.json",{"RESULT.json":identity})
    names = sorted(p.name for p in OUT.iterdir())
    total = sum((OUT/name).stat(follow_symlinks=False).st_size for name in names)
    require(names == ["OUTPUT_MANIFEST.json","RESULT.json"] and total <= WRITE_CAP,"final complete inventory")
    deadline()
    print(json.dumps({"passed":passed,"cases_passed":sum(r["status"] == "passed" for r in rows),
                      "files":len(names),"bytes":total,"elapsed_seconds":time.monotonic()-started}),flush=True)
    deadline()
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
