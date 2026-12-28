"""Test controller. The original approved report is the local caller's only source of session expectations."""
from pathlib import Path
import ast, io, json, math, os, subprocess, sys, time, zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from checks import (CODE,HOME,COMMIT,MANIFEST,sha,enc,require,read,environment,
                    base_observation,source_pins,safe_failure)

ORIGIN=CODE/"results_0p1b_v2"
REPORT="84d85a7f49a8a14224fceff6ddc46f8a886a849d193acc214a82e1558825fbd6"
TRACE="b9e39ec1c756cf35a447b5eaa840303c055d073986ef9bb31b2778b93d6a8aea"
TARGET="abfecc914ac4968180aecebe9bc2fe7fc22b51f4a508a4e4b446dc2d5e731b15"
IDENTITY="3a1aac2c08beaa18d290f328cf2e54ab6ca952a1104bea0130216e9423600b32"
phase="preflight"

def raw_f32(member,shape):
    require(member[:8]==b"\x93NUMPY\x01\x00","numpy_version")
    n=int.from_bytes(member[8:10],"little")
    require(0<n<=512 and len(member)==10+n+4*math.prod(shape),"array_size")
    require(ast.literal_eval(member[10:10+n].decode("ascii").strip())==
            {"descr":"<f4","shape":shape,"fortran_order":False},"array_spec")
    return member[10+n:]

def trusted():
    # Inputs are pinned to the original observed adoption. Neither the inbox
    # nor any data supplied by the receiving process can establish these fields.
    adopted=json.loads(read(ORIGIN/"adopt"/"REPORT.json",digest=REPORT))
    require(adopted["status"]=="passed" and adopted["runtime_version"]==2 and adopted["stage"]=="adopt" and
            adopted["cursor_at_adoption"]==3 and adopted["binding"]["generation"]==8 and
            adopted["binding"]["base_manifest_sha256"]==MANIFEST,"pinned_session")
    winners=[row["receipt"] for case in adopted["checks"] if case["name"]=="exactly_one_concurrent_adoption"
             and case["passed"] for row in case["outcomes"] if "receipt" in row]
    require(len(winners)==1 and winners[0]["adopted"] and winners[0]["marker_sha256"]==adopted["marker_sha256"]
            and winners[0]["generation"]==8 and winners[0]["cursor"]==3,"pinned_adoption")
    expectation=dict(expected_marker_sha256=adopted["marker_sha256"],expected_binding=adopted["binding"],
                     expected_next_event_index=adopted["cursor_at_adoption"])
    blob=read(ORIGIN/"baseline"/"BASELINE.npz",digest=TRACE)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        raw=raw_f32(z.read("inputs.npy"),(1,7,32))
        prefix=[sha(raw_f32(z.read("prefix_"+k+".npy"),(24,1,1024))) for k in ("b","ready")]
    return enc(expectation)+b"\n",raw[3*32*4:],prefix

def same_arrays(observed,expected):
    shapes={"hidden":(1,4,1024),"b":(24,1,1024),"ready":(24,1,1024)}
    shapes.update({"head."+x:(1,4,4) for x in ("PERC","MEM","PRED","CTRL","VERIFY","ACT","LEARN")})
    with zipfile.ZipFile(io.BytesIO(observed)) as got, zipfile.ZipFile(io.BytesIO(expected)) as ref:
        require(sorted(got.namelist())==sorted(ref.namelist())==sorted(x+".npy" for x in shapes),"output_members")
        equal={}
        for name,spec in shapes.items():
            key=name+".npy"
            left,right=raw_f32(got.read(key),spec),raw_f32(ref.read(key),spec)
            require(left==right,"array_bytes")
            equal[name]=sha(left)
        return equal

def launch():
    global phase
    start=time.perf_counter()
    environment()
    tree=source_pins()
    base=base_observation()
    phase="caller_input"
    control,events,prefix=trusted()
    require(len(events)==512 and len(control)<65537,"caller_frame")
    phase="independent_child"
    task=subprocess.Popen([sys.executable,"-IB",str(HOME/"receive.py")],cwd=HOME,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    require(task.pid!=os.getpid(),"new_pid")
    try:
        stdout,stderr=task.communicate(input=control+events,timeout=1200)
    except subprocess.TimeoutExpired:
        task.kill()
        task.communicate()
        raise
    if task.returncode!=0:
        if stdout.startswith(b'{"condition":') and len(stdout)<600:
            block=json.loads(stdout)
            if block.get("status")=="failed":
                block.update(child_exit=task.returncode,child_stderr_sha256=sha(stderr),child_stderr_bytes=len(stderr))
                return block
        return dict(status="failed",stage="child_process",child_exit=task.returncode,
                    child_stderr_sha256=sha(stderr),child_stderr_bytes=len(stderr))
    phase="result_comparison"
    header,sep,returned=stdout.partition(b"\n")
    require(sep and 0<len(header)<16384 and 0<len(returned)<1_000_000,"child_frame")
    result=json.loads(header)
    require(result["status"]=="resumed" and result["control_sha256"]==sha(control) and
            result["event_sha256"]==sha(events) and result["event_bytes"]==len(events) and
            result["returned_bytes"]==len(returned) and result["returned_sha256"]==sha(returned) and
            result["source_pinset_sha256"]==tree and result["base_observation_sha256"]==base and
            result["session_identity_sha256"]==IDENTITY and result["live_state_sha256"]==prefix and
            result["cursor"]==[3,7] and result["generation"]==8,"bound_receiver")
    # Open reference outputs only after the receiving process has exited.
    target=read(ORIGIN/"adopt"/"SUFFIX.npz",digest=TARGET)
    require(target==read(ORIGIN/"resume"/"SUFFIX.npz",digest=TARGET),"same_indexed_references")
    matched=same_arrays(returned,target)
    require(base==base_observation() and tree==source_pins() and trusted()==(control,events,prefix),"unchanged_inputs")
    return dict(status="passed",commit=COMMIT,manifest_sha256=MANIFEST,source_files=20,
        owner_local_report_sha256=REPORT,trace_sha256=TRACE,reference_npz_sha256=TARGET,
        worker=result,child_exit=task.returncode,child_stderr_bytes=len(stderr),child_stderr_sha256=sha(stderr),
        separate_caller_and_receiver=True,matched_array_sha256=matched,matched_arrays=len(matched),
        returned_npz_exact=(returned==target),verified_start_state=True,answer_opened_after_child_exit=True,
        all_expected_fields_from_original_report=True,owner_credentials_created=False,
        qualifier_rerun=False,new_adoption=False,external_recipient=False,production_activation=False,
        new_evaluation_tasks=0,wall_seconds=time.perf_counter()-start)

if __name__=="__main__":
    try:
        report=launch()
        print(enc(report).decode(),flush=True)
        if report["status"]!="passed":
            raise SystemExit(1)
    except Exception as e:
        safe_failure(e,phase)
        raise SystemExit(1)
