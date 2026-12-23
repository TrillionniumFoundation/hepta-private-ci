"""One isolated standard-library execution; actual OS termination is owned by H."""
import time
START=time.monotonic()
CPU_START=time.process_time()
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import traceback


def check_total():
    if time.monotonic()-START>=180: raise TimeoutError("absolute_180_seconds")


def check_work():
    if time.monotonic()-START>=170: raise TimeoutError("work_170_seconds_including_preparation")


def alarm(_signum,_frame):
    raise TimeoutError("absolute_alarm_180_seconds")


def bootstrap(args):
    here=Path(__file__).absolute().parent
    if here.resolve()!=here or Path(__file__).is_symlink(): raise ValueError("ordinary_entry")
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and sys.flags.optimize==0 and __debug__): raise ValueError("I_S_B_no_O")
    data=(here/"SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(data).hexdigest()!=args.freeze_sha256: raise ValueError("entry_freeze")
    frozen=json.loads(data)
    for group,root in (("sources",here),("references",here.parent/"references")):
        expected=set(frozen[group])|({"SOURCE_FREEZE.json"} if group=="sources" else set())
        if set(p.name for p in root.iterdir())!=expected: raise ValueError("entry_closed_tree")
        for name,row in frozen[group].items():
            path=root/name
            if path.is_symlink() or not path.is_file(): raise ValueError("entry_ordinary_file")
            raw=path.read_bytes()
            if len(raw)!=row["bytes"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
                raise ValueError("entry_source_bytes")
    return here


class Journal:
    def __init__(self,path,exact):
        self.raw=path.open("xb")
        self.stream=gzip.GzipFile(fileobj=self.raw,mode="wb",mtime=0,compresslevel=6)
        self.exact=exact; self.rows=0; self.errors=[]; self.wall=0.0; self.cpu=0.0

    def emit(self,value):
        start=time.monotonic(); cpu=time.process_time()
        try:
            data=(json.dumps(value,default=self.exact,allow_nan=False,sort_keys=True,
                             separators=(",",":"))+"\n").encode("utf-8")
            self.stream.write(data);self.stream.flush();self.raw.flush();os.fsync(self.raw.fileno())
            self.rows+=1
        except BaseException as error:
            self.errors.append(dict(type=type(error).__name__,message=str(error)))
            raise
        finally:
            self.wall+=time.monotonic()-start; self.cpu+=time.process_time()-cpu

    def close(self):
        for operation in (self.stream.close,self.raw.flush,lambda:os.fsync(self.raw.fileno()),self.raw.close):
            try: operation()
            except BaseException as error:
                self.errors.append(dict(type=type(error).__name__,message=str(error)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--publication",required=True)
    parser.add_argument("--publication-sha256",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(0.000001,180-(time.monotonic()-START)))
    here=bootstrap(args)
    # Source bytes and closed namespace were checked before importing the gate.
    sys.path.insert(0,str(here))
    import gate
    sys.path.pop(0)
    before,frozen,parsed=gate.snapshot(args,loaded=False)
    check_work()
    output=Path(args.output)
    gate.need(output.is_absolute() and output.parent.resolve()==output.parent
              and not output.exists() and not output.is_symlink(),"fresh_owned_output")
    output.mkdir()
    gate.save(output/"IDENTITIES_BEFORE.json",before)
    sys.path[:0]=[str(here),str(here.parent/"references")]
    import uniform_run as science
    import uniform_algebra as ua
    import interval_math as im
    plan=parsed[("sources","WORK_PLAN.json")]
    gate.need(plan["schema"]=="hepta.uniform-input.work-plan.v1"
        and plan["saved_steps"]==3 and plan["feature_cells"]==32 and plan["step_path_cells"]==4
        and plan["root_endpoint_rounds"]==ua.ROOT_ROUNDS==48
        and plan["interval_bits"]==im.BITS==160
        and plan["scientific_total_seconds"]==180 and plan["work_deadline_seconds"]==170,
        "frozen_fixed_work_and_deadline")
    batch=parsed[("inputs","BATCH_RESULT.json")]
    journals=[]; result=None; errors=[]; final_equal=False
    try:
        q=Journal(output/"QUALIFICATION.jsonl.gz",science.exact_record);journals.append(q)
        cells=Journal(output/"CELLS.jsonl.gz",science.exact_record);journals.append(cells)
        result=science.run(batch,plan,q.emit,cells.emit,check_work)
        gate.need(q.rows==30 and cells.rows==384,"complete_stream_record_counts")
        gate.save(output/"DIRECTION_RESULT.json",result)
    except BaseException as error:
        errors.append(dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    finally:
        for journal in journals: journal.close()
    io_errors=[error for journal in journals for error in journal.errors]
    try:
        after,_,_=gate.snapshot(args,loaded=True)
        final_equal=after==before
        gate.save(output/"IDENTITIES_AFTER.json",after)
        gate.need(final_equal,"source_input_runtime_unchanged")
        check_total()
    except BaseException as error:
        errors.append(dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
    completed=result is not None and result["protocol_complete"] and not errors and not io_errors and final_equal
    report=dict(schema="hepta.uniform-input.actual-result.v1",protocol_complete=completed,
        result_complete=result is not None,all_cells_resolved=result["all_cells_resolved"] if result else None,
        continuous_uniform_improvement=result["continuous_uniform_improvement"] if result else None,
        machine_uniform_bound=None,machine_scope="not_established",errors=errors,io_errors=io_errors,
        source_input_runtime_before_after_equal=final_equal,source_freeze_sha256=args.freeze_sha256,
        publication_sha256=args.publication_sha256,qualification_rows=journals[0].rows if journals else 0,
        cell_rows=journals[1].rows if len(journals)>1 else 0,wall_before_result=time.monotonic()-START,
        cpu_before_result=time.process_time()-CPU_START,serialization_and_fsync_wall=sum(j.wall for j in journals),
        serialization_and_fsync_cpu=sum(j.cpu for j in journals),cost_windows_overlap=True,
        execution_kind="one_process_external_H_OS_exit_required",child_processes=0,
        new_model_calls=0,new_float_solves=0,new_reverse_calls=0,new_RNG_calls=0,new_FD_calls=0)
    gate.save(output/"RESULT.json",report)
    gate.save(output/"MANIFEST.json",dict(schema="hepta.uniform-input.output-manifest.v1",
              files=gate.inventory(output)))
    check_total()
    print(json.dumps(dict(protocol_complete=completed,all_cells_resolved=report["all_cells_resolved"],
              continuous_uniform_improvement=report["continuous_uniform_improvement"]),sort_keys=True),flush=True)
    check_total()
    signal.setitimer(signal.ITIMER_REAL,0)
    return 0 if completed else 1


if __name__=="__main__":
    raise SystemExit(main())
