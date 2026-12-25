"""Fixed manual and rejection qualification for the published rational sparse solver."""
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

CORE = Path("/home/qian-qi/.cache/ndu-sparse-nullspace-solver-source-282018167c22-v1/candidate_v1")
SOURCE = Path("/home/qian-qi/.cache/ndu-sparse-nullspace-qualification-source-282018167c22-v1")
OUT = Path("/home/qian-qi/.cache/ndu-sparse-nullspace-qualification-result-282018167c22-v1")
MANIFEST_SHA = "fdbeb089ed9c31cb6c87a1eb921ad3a50a9a4565e62a8d0270167ed6bfd458cd"
RUNTIME = {
 "/usr/bin/python3.14": (7477160, "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"),
 "/usr/lib/x86_64-linux-gnu/libpython3.14.so.1.0": (8247200, "982cb3768d1d8b00126255ee2785bccf8360c68b197fb3dec95858ab56195f87")
}
START, CPU = time.monotonic_ns(), time.process_time_ns()
READS, READ_BYTES = [], 0

def need(value, label):
    if not value:
        raise ValueError(label)

def deadline(final=False):
    need(time.monotonic_ns() - START < (28 if final else 24) * 1000000000, "whole_fixed_qualification_deadline")

def identity(path, expected=None, retain=False):
    global READ_BYTES
    deadline()
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 16 << 20, "ordinary_bounded_file")
    sig = lambda x: (x.st_dev, x.st_ino, x.st_nlink, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    digest, data = hashlib.sha256(), bytearray()
    with path.open("rb") as stream:
        need(sig(os.fstat(stream.fileno())) == sig(before), "opened_same_file")
        for offset in range(0, before.st_size, 65536):
            deadline()
            raw = stream.read(min(65536, before.st_size - offset))
            READ_BYTES += len(raw)
            need(len(raw) == min(65536, before.st_size-offset) and READ_BYTES <= 64 << 20, "complete_bounded_file_read")
            digest.update(raw)
            if retain:
                need(len(data) + len(raw) <= 65536, "small_retained_source")
                data.extend(raw)
        need(stream.read(1) == b"" and sig(os.fstat(stream.fileno())) == sig(before), "complete_file_EOF")
    need(sig(path.lstat()) == sig(before), "stable_file_path")
    pin = dict(bytes=before.st_size, sha256=digest.hexdigest())
    need(expected is None or pin == expected, "full_file_expected_identity")
    READS.append(dict(path=str(path), **pin))
    return pin, bytes(data) if retain else None

def snapshot():
    pin, raw = identity(CORE/"SOURCE_MANIFEST.json", dict(bytes=1368, sha256=MANIFEST_SHA), True)
    manifest = json.loads(raw)
    rows = {"SOURCE_MANIFEST.json":pin}
    for name, expected in manifest["files"].items():
        rows[name] = identity(CORE/name, {k:expected[k] for k in ("bytes","sha256")})[0]
    runtime = {p:identity(Path(p),dict(bytes=v[0],sha256=v[1]))[0] for p,v in RUNTIME.items()}
    own = {n:identity(SOURCE/n)[0] for n in ("qualify_once.py","PLAN.json","REQUEST.json")}
    return dict(core=rows,runtime=runtime,qualification_source=own)

def save(path, value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw) <= 4 << 20, "qualification_result_byte_cap")
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(path.read_bytes()==raw,"saved_result_full_readback")
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def expected_manual(saved, expected):
    need(saved["complete"] is True and saved["failure"] is None and saved["status"] == expected["status"], "manual_status")
    cert=saved["certificate"]
    need(all(cert[k]==expected[k] for k in ("I","J","selected_j")),"manual_basis_and_selection")
    if expected["status"]=="positive":
        column=cert["columns"][expected["selected_j"]]
        need(all(column[k]==expected[k] for k in ("c","tau","M","gamma")),"manual_selected_column")
        observed={str(i):q for i,q in enumerate(cert["z"]) if q != [0,1]}
        need(observed==expected["z_nonzero"] and cert["verification"]["norm_inf"]==[1,1],"manual_direction")
        if "tied_j" in expected:
            need(cert["columns"][expected["tied_j"]]["gamma"]==expected["gamma"],"manual_normalized_tie")
    else:
        need(cert["row_span_lambda"]==expected["row_span_lambda"] and cert["Gamma_determined"] is False,"manual_inconclusive_scope")

def rejected(result,status,message):
    need(result["complete"] is False and result["status"]==status and result["failure"]["message"]==message,"specific_failure_classification")

def main():
    OUT.mkdir()
    result=dict(schema="hepta.sparse-nullspace.fixed-qualification.v1",passed=False,cases=[],
        fixed_case_count=15,model_calls=0,LP_solves=0,real_E96_inputs=0,
        mathematical_construction_calls=0,saved_checker_calls=0,failure=None,
        scope="Seven manual examples, four input rejections, one returned-bit overflow, three saved-result tamper rejections.")
    original_path=list(sys.path)
    saved_cases={}
    try:
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,"fixed_isolated_process")
        need(len(sys.argv)==3,"source_and_plan_pins")
        before=snapshot()
        need(before["qualification_source"]["qualify_once.py"]["sha256"]==sys.argv[1]
            and before["qualification_source"]["PLAN.json"]["sha256"]==sys.argv[2],"published_qualification_source")
        _,raw=identity(CORE/"MANUAL_EXAMPLES.json",before["core"]["MANUAL_EXAMPLES.json"],True)
        manual=json.loads(raw)["examples"]
        need(len(manual)==7,"fixed_seven_examples")
        sys.path.insert(0,str(CORE))
        import sparse_nullspace
        import check_saved
        import rational_budget
        need(Path(sparse_nullspace.__file__)==CORE/"sparse_nullspace.py"
             and Path(check_saved.__file__)==CORE/"check_saved.py"
             and Path(rational_budget.__file__)==CORE/"rational_budget.py","bound_import_locations")
        for example in manual:
            deadline()
            result["mathematical_construction_calls"]+=1
            solved=sparse_nullspace.solve(example["input"])
            expected_manual(solved,example["expected"])
            result["saved_checker_calls"]+=1
            checked=check_saved.check(example["input"],solved)
            need(checked["complete"] is True and checked["passed"] is True
                 and checked["status"]==example["expected"]["status"],"manual_independent_saved_equations")
            saved_cases[example["name"]]=(example["input"],solved)
            result["cases"].append(dict(name=example["name"],passed=True,constructor=solved,checker=checked))
        for name,pair,message in (
            ("N01_zero_denominator",[0,0],"bounded_positive_denominator"),
            ("N02_noncanonical",[2,2],"canonical_rational_pair"),
            ("N03_bool_integer",[True,1],"integer_pair_not_bool"),
            ("N04_input_4097_bits",[1<<4096,1],"bounded_positive_denominator")):
            document=copy.deepcopy(manual[0]["input"])
            document["B"][0][0]=pair
            result["mathematical_construction_calls"]+=1
            solved=sparse_nullspace.solve(document)
            rejected(solved,"rejected",message)
            result["cases"].append(dict(name=name,passed=True,constructor=solved,expected_status="rejected",expected_failure=message))
        document=copy.deepcopy(manual[0]["input"])
        document["B"][0][0]=[1,1<<4095]
        document["B"][0][1]=[1<<4095,1]
        result["mathematical_construction_calls"]+=1
        solved=sparse_nullspace.solve(document)
        rejected(solved,"incomplete","returned_fraction_bit_cap")
        need(solved["cost"]["max_returned_bits"]==8191,"observed_returned_overflow_bits")
        result["cases"].append(dict(name="N05_legal_inputs_return_8191_bits",passed=True,
            constructor=solved,expected_status="incomplete",expected_failure="returned_fraction_bit_cap"))
        document,original=saved_cases["M4_rank3_normalized_tie"]
        for name,kind,message in (
            ("T01_tie_order","selected","max_gamma_smallest_j"),
            ("T02_direction","z","saved_selected_sparse_direction"),
            ("T03_inverse","inverse","saved_inverse_identity")):
            changed=copy.deepcopy(original)
            if kind=="selected":
                changed["certificate"]["selected_j"]=4
            elif kind=="z":
                changed["certificate"]["z"][0]=[1,1]
            else:
                changed["certificate"]["inverse"][0][0]=[0,1]
            result["saved_checker_calls"]+=1
            checked=check_saved.check(document,changed)
            rejected(checked,"rejected",message)
            need(checked["passed"] is False,"tampered_checker_rejected")
            result["cases"].append(dict(name=name,passed=True,checker=checked,expected_failure=message))
        after=snapshot()
        need(before==after,"all_source_and_declared_runtime_before_after")
        need(len(result["cases"])==15 and all(c["passed"] for c in result["cases"])
             and result["mathematical_construction_calls"]==12 and result["saved_checker_calls"]==10,"fixed_complete_work")
        result.update(passed=True,source_runtime_before=before,source_runtime_after=after,
                      declared_import_scope="Pinned interpreter/libpython and three source modules; not all stdlib dependency bytes.")
    except BaseException:
        result["failure"]=traceback.format_exc()
    finally:
        sys.path[:]=original_path
    result["sys_path_restored"]=sys.path==original_path
    result["passed"]=result["passed"] and result["sys_path_restored"]
    result.update(explicit_file_reads=READS,explicit_file_read_bytes=READ_BYTES,
                  wall_before_result_ns=time.monotonic_ns()-START,cpu_before_result_ns=time.process_time_ns()-CPU)
    pin=save(OUT/"RESULT.json",result)
    mf=save(OUT/"MANIFEST.json",dict(schema="hepta.sparse-nullspace.fixed-qualification-manifest.v1",files={"RESULT.json":pin}))
    deadline(True)
    print(json.dumps(dict(passed=result["passed"],cases_completed=len(result["cases"]),result=pin,
        manifest=mf,failure=result["failure"],requires_actual_H0_and_complete_EOF=True),sort_keys=True,separators=(",",":")),flush=True)
    deadline(True)
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
