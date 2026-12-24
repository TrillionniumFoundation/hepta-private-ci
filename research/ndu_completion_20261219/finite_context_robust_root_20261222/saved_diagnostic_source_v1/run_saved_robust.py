"""Saved 512-context root robustness; no exp/log, model, arrays, solver or subprocess."""
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
from fractions import Fraction

ROOT = Path("/home/qian-qi/.cache/ndu-robust-root-saved-diagnostic-282018167c22-v1")
SOURCE, OUT = ROOT / "source_v1", ROOT / "run_v1"
HELPER = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/qualification_owner_review_v2/e96_qual_owner_io.py")
HELPER_PIN = dict(bytes=5778, sha256="656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3")
N, D, METRICS = 512, 1 << 160, ("quality", "reward", "correct", "pixel_error", "macs")
ROLES = ("baseline", "candidate")
CAPS = dict(seconds=300, file_bytes=768 << 20, file_calls=800,
            gzip_data_bytes=6 << 30, gzip_sentinel_bytes=96, stream_calls=96,
            fraction_returns=200000, arithmetic_calls=500000, fraction_bits=4096,
            output_bytes=8 << 20, output_files=16)
START, CPU = time.perf_counter_ns(), time.process_time_ns()


def need(ok, label):
    if not ok:
        raise ValueError(label)


def check():
    need(time.perf_counter_ns() - START < CAPS["seconds"] * 1000000000,
         "saved_diagnostic_cooperative_deadline")


def problem(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def bootstrap():
    need(sys.version_info[:3] == (3, 14, 4) and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode and __debug__, "fixed_isolated_python")
    need(HELPER.resolve(strict=True) == HELPER, "canonical_fixed_byte_helper")
    fd = os.open(HELPER, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    raw, primary = b"", None
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == HELPER_PIN["bytes"], "fixed_helper_regular_extent")
        while len(raw) < before.st_size:
            check()
            part = os.read(fd, before.st_size - len(raw))
            need(part, "complete_helper_bytes")
            raw += part
        after = os.fstat(fd)
        need(all(getattr(before,k) == getattr(after,k) for k in
             ("st_dev","st_ino","st_size","st_mode","st_nlink","st_mtime_ns","st_ctime_ns")),
             "helper_unchanged_while_open")
        need(hashlib.sha256(raw).hexdigest() == HELPER_PIN["sha256"], "fixed_helper_SHA")
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException:
            if primary is None:
                raise
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("saved_byte_io", loader=None))
    exec(compile(raw, str(HELPER), "exec"), module.__dict__)
    return module, dict(path=str(HELPER), returned_bytes=len(raw), complete=True)


class Arithmetic:
    def __init__(self):
        self.calls = self.returned = self.maximum_bits = 0
        self.first_error = None

    def value(self, kind, function):
        need(self.first_error is None, "arithmetic_stopped_after_failure")
        check()
        need(self.calls < CAPS["arithmetic_calls"] and self.returned < CAPS["fraction_returns"],
             "saved_arithmetic_count_cap")
        self.calls += 1
        try:
            value = function()
            need(type(value) is Fraction, "exact_fraction_result")
            self.returned += 1
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            self.maximum_bits = max(self.maximum_bits, bits)
            need(bits <= CAPS["fraction_bits"], "saved_fraction_bit_cap")
            check()
            return value
        except BaseException as error:
            self.first_error = dict(kind=kind, type=type(error).__name__, message=str(error))
            raise

    def q(self, n, d=1):
        return self.value("construct", lambda: Fraction(n,d))

    def op(self, kind, a, b):
        return self.value(kind, lambda: a+b if kind=="add" else a-b if kind=="sub"
                          else a*b if kind=="mul" else a/b)

    def parse(self, value):
        need(type(value) is dict and set(value)=={"numerator_hex","denominator_hex"},
             "exact_saved_fraction_fields")
        a,b = value["numerator_hex"],value["denominator_hex"]
        need(type(a) is type(b) is str and len(a)<=1030 and len(b)<=1030, "bounded_hex")
        n,d = int(a,16),int(b,16)
        need(hex(n)==a and hex(d)==b and d>0 and not d&(d-1)
             and max(abs(n).bit_length(),d.bit_length())<=4096, "canonical_dyadic_input")
        result = self.q(n,d)
        need(result.numerator==n and result.denominator==d, "reduced_saved_fraction")
        return result

    def report(self):
        return dict(calls=self.calls, returned=self.returned, maximum_bits=self.maximum_bits,
                    first_error=self.first_error, scope="Listed Fraction returns; comparisons/GCD/JSON are not counted as primitives.")


def record(value):
    return dict(numerator_hex=hex(value.numerator),denominator_hex=hex(value.denominator))


def moment(value):
    need(type(value) is dict and set(value)=={"lo","hi","denominator_power"}
         and type(value["denominator_power"]) is int and value["denominator_power"]==160,
         "saved_moment_interval")
    result=[]
    for key in ("lo","hi"):
        text=value[key]
        need(type(text) is str and len(text)<=80, "bounded_moment_integer")
        n=int(text)
        need(str(n)==text and 0<n and n.bit_length()<=256, "positive_canonical_moment")
        result.append(n)
    need(result[0]<=result[1], "ordered_moment_interval")
    return tuple(result)


def close_preserving(stream, failures, stage):
    if stream is None:
        return None
    try:
        stream.close()
    except BaseException as error:
        failures.append(dict(stage=stage, type=type(error).__name__, message=str(error)))
        return error
    return None


def trace_line(stream, evidence, line_limit=1 << 24, volume_limit=1 << 27):
    allowance = min(line_limit, volume_limit - evidence["data_bytes"])
    need(type(line_limit) is type(volume_limit) is int
         and 0 < line_limit <= 1 << 24 and 0 < volume_limit <= 1 << 27
         and allowance >= 0 and evidence["sentinel_bytes"] == 0, "remaining_original_trace_extent")
    evidence["line_read_calls"] += 1
    raw = stream.readline(allowance + 1)
    evidence["bytes_read"] += len(raw)
    evidence["data_bytes"] += min(len(raw), allowance)
    evidence["sentinel_bytes"] += max(0, len(raw) - allowance)
    need(raw.endswith(b"\n") and len(raw) <= allowance and evidence["bytes_read"] <= volume_limit,
         "bounded_complete_original_baseline_trace_row")
    evidence["lines"] += 1
    return raw


def trace_eof(stream, evidence, volume_limit=1 << 27):
    need(type(volume_limit) is int and 0 < volume_limit <= 1 << 27 and evidence["sentinel_bytes"] == 0
         and evidence["data_bytes"] <= volume_limit, "one_reserved_trace_EOF_sentinel")
    evidence["eof_read_calls"] += 1
    tail = stream.read(1)
    evidence["bytes_read"] += len(tail)
    evidence["sentinel_bytes"] += len(tail)
    need(tail == b"", "whole_original_trace_EOF")
    evidence["eof_checked"] = True



def stream_open(book, path, pin, state):
    need(len(state["streams"]) < CAPS["stream_calls"], "fixed_stream_count")
    event=dict(path=str(path), lines=0,line_read_calls=0,eof_read_calls=0,bytes_read=0,
               data_bytes=0,sentinel_bytes=0,eof_checked=False,closed=False,complete=False)
    state["streams"].append(event)
    raw,_=book.read(path,pin,8 << 20,True)
    stream=gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb")
    return stream,event,time.perf_counter_ns(),time.process_time_ns()


def stream_read(item, state, strict, eof=False):
    stream,event,_,_=item
    check()
    before=(event["data_bytes"],event["sentinel_bytes"]); primary=None
    try:
        if eof:
            trace_eof(stream,event)
            return None
        remaining=CAPS["gzip_data_bytes"]-state["gzip_data_bytes"]
        need(remaining>0,"total_gzip_data_cap")
        raw=trace_line(stream,event,min(1 << 24,remaining))
        return strict(raw)
    except BaseException as error:
        primary=error
        raise
    finally:
        state["gzip_data_bytes"]+=event["data_bytes"]-before[0]
        state["gzip_sentinel_bytes"]+=event["sentinel_bytes"]-before[1]
        if state["gzip_data_bytes"]>CAPS["gzip_data_bytes"] or state["gzip_sentinel_bytes"]>CAPS["gzip_sentinel_bytes"]:
            state["gzip_budget_failure"]=True
            if primary is None:
                raise ValueError("actual_gzip_caps")


def read_seed(seed, plan, outer, book, helper, arithmetic, state):
    k=plan["k"]; prefix=f"science/{seed}/k{k}/"
    root=Path(state["parent_root"])
    trial,_=book.json(root/(prefix+"TRIAL_RESULT.json"),plan["files"][prefix+"TRIAL_RESULT.json"])
    expected=outer["science"]["trial_checks"][f"{seed}/k{k}"]
    need(trial["complete"] is trial["evidence_closed"] is trial["restored"] is True
         and trial["observer_restored"] is trial["gradients_clean"] is True
         and trial["failure"] is None and not trial["cleanup_errors"]
         and trial["seed"]==seed and trial["k"]==k and trial["decision"]==expected["decision"],
         "complete_original_accepted_trial")
    summary=trial["summary"]; ids=summary["input_ids"]
    need(summary["seed"]==seed and summary["rows"]==summary["CE_rows_completed"]==512
         and summary["CE_evaluation_status"]=="evaluated"
         and len(ids)==512 and all(type(i) is int for i in ids) and len(set(ids))==512
         and expected["CE_evaluated"] is True and expected["CE_rows_checked"]==512
         and expected["candidate"]==plan["candidate"]
         and expected["decision"]["accepted"] is True
         and all(v is True for v in expected["decision"]["checks"].values())
         and summary["integer_MAC_identity_verified"] is True
         and summary["real_holdout_qualified"] is summary["production_adopted"] is False,
         "fixed_old_acceptance_context_and_candidate")
    zero=arithmetic.q(0); totals={r:{m:zero for m in METRICS} for r in ROLES}
    changes={m:[] for m in METRICS}; moments={r:[] for r in ROLES}
    state["active"]=dict(seed=seed,k=k,rows_completed=0)
    for start in range(0,N,32):
        opened=[]; primary=None
        try:
            for stem in ("TRACE_","CE_TRACE_"):
                relative=prefix+stem+str(start).zfill(3)+".jsonl.gz"
                opened.append(stream_open(book,root/relative,plan["files"][relative],state))
            for index in range(start,start+32):
                cheap,ce=(stream_read(item,state,helper.strict) for item in opened)
                need(all(v["complete"] is True and type(v["seed"]) is type(v["input_index"]) is int
                         and v["seed"]==seed and v["input_index"]==index
                         and type(v["identifier"]) is int and v["identifier"]==ids[index]
                         and set(v["endpoints"])==set(ROLES) for v in (cheap,ce)),
                     "same_complete_ordered_context")
                need(cheap["CE_evaluation_status"]=="not_evaluated"
                     and cheap["root_mixture_row_moments"] is None
                     and ce["CE_evaluation_status"]=="evaluated", "staged_CE_roles")
                values={}
                for role in ROLES:
                    endpoint=cheap["endpoints"][role]; metrics=endpoint["metrics"]
                    need(endpoint["complete"] is endpoint["baseline_restored"] is True
                         and endpoint["spec"]==dict(seed=seed,weight_role=role,input_index=index,identifier=ids[index])
                         and metrics["readiness"]=="cheap_ready" and metrics["qplus_CE"] is None
                         and metrics["qplus_denominator_power"]==208
                         and set(metrics["expected"])==set(METRICS)
                         and cheap["staged_CE_payload"][role]==ce["endpoints"][role]["payload"],
                         "same_cheap_endpoint_and_CE_payload")
                    values[role]={m:arithmetic.parse(metrics["expected"][m]) for m in METRICS}
                    for m in METRICS:
                        totals[role][m]=arithmetic.op("add",totals[role][m],values[role][m])
                    moments[role].append(moment(ce["endpoints"][role]["root_mixture_row_moment"]))
                for m in METRICS:
                    delta=arithmetic.op("sub",values["candidate"][m],values["baseline"][m])
                    need(delta==arithmetic.parse(cheap["paired"]["expected_deltas"][m]),"same_saved_cheap_delta")
                    changes[m].append(delta)
                state["active"]["rows_completed"]+=1
            for item in opened:
                stream_read(item,state,helper.strict,True)
                item[1]["complete"]=True
        except BaseException as error:
            primary=error
            raise
        finally:
            failed=[]
            for stream,event,wall,cpu in reversed(opened):
                error=close_preserving(stream,failed,event["path"])
                event.update(closed=error is None,wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
            state["close_failures"].extend(failed)
            if primary is None and failed:
                raise RuntimeError("saved_gzip_close_failure")
    means={}
    for role,oldkey in (("baseline","mean_before"),("candidate","mean_after")):
        means[role]={m:arithmetic.op("div",totals[role][m],N) for m in METRICS}
        need(all(v==arithmetic.parse(summary[oldkey][m]) for m,v in means[role].items()),"same_original_exact_means")
        lo=sum(v[0] for v in moments[role]); hi=sum(v[1] for v in moments[role])
        need(moment(summary["root_moment"][role])==(lo//N,-((-hi)//N)),
             "same_original_outward_root_moment")
    need(all(arithmetic.op("sub",means["candidate"][m],means["baseline"][m])
             ==arithmetic.parse(summary["mean_delta"][m]) for m in METRICS), "same_original_mean_deltas")
    need(arithmetic.parse(summary["mean_integer_MAC_delta"])==arithmetic.parse(summary["mean_delta"]["macs"]),
         "original_integer_MAC_mean")
    return diagnose(seed,k,ids,moments,changes,summary,expected,arithmetic)


def diagnose(seed,k,ids,moments,changes,summary,expected,a):
    ratios=[]; sums={r:(sum(x[0] for x in v),sum(x[1] for x in v)) for r,v in moments.items()}
    for j in range(N):
        bounds={r:(a.q((N-1)*sums[r][0]+N*moments[r][j][0],N*N*D),
                   a.q((N-1)*sums[r][1]+N*moments[r][j][1],N*N*D)) for r in ROLES}
        lower=a.op("div",bounds["candidate"][0],bounds["baseline"][1])
        upper=a.op("div",bounds["candidate"][1],bounds["baseline"][0])
        ratios.append((lower,upper))
    rlo=max(v[0] for v in ratios); rhi=max(v[1] for v in ratios)
    lower=a.op("div",a.op("sub",a.q(1),rhi),5)
    upper=a.op("div",a.op("sub",a.op("div",a.q(1),rlo),a.q(1)),5)
    witnesses=lambda indices:[dict(input_index=j,identifier=ids[j]) for j in indices]
    root_gate=True if rhi<1 else False if rlo>=1 else None
    gates=dict(root_gain_strictly_positive=root_gate); supports={}
    for name,metric,sign in (("quality_nondecrease","quality",-1),
                            ("pixel_error_nonincrease","pixel_error",1),("MAC_nonincrease","macs",1)):
        values=[a.op("mul",v,sign) for v in changes[metric]]
        total=a.q(0)
        for v in values:
            total=a.op("add",total,v)
        mean=a.op("div",total,N); largest=max(values)
        support=a.op("div",a.op("add",a.op("mul",mean,N-1),largest),N)
        gates[name]=support<=0
        supports[name]=dict(mean_adverse_difference=record(mean),maximum_adverse_difference=record(largest),
            robust_support=record(support),worst_contexts=witnesses(j for j,v in enumerate(values) if v==largest))
    return dict(schema="hepta.saved-context-robustness.seed.v1",complete=True,seed=seed,k=k,contexts=N,
        context_set="(511/512)*uniform_512 + (1/512)*simplex_512",epsilon=record(a.q(1,N)),
        root_objective="-(1/5)*log(sum_context(mu*saved_joint_moment)); no logarithm evaluated here",
        gates=gates,all_four_certified=all(v is True for v in gates.values()),
        strict_root_status="certified" if root_gate is True else "not_strictly_improved" if root_gate is False else "interval_unresolved",
        exact_root_gain_enclosure=dict(lower=record(lower),upper=record(upper),
            proof="log(x)<=x-1 and log(x)>=1-1/x; outward moment ratios at the 512 simplex vertices"),
        maximum_ratio_enclosure=dict(lower=record(rlo),upper=record(rhi)),
        upper_envelope_witnesses=witnesses(j for j,v in enumerate(ratios) if v[1]==rhi),
        lower_witnesses=witnesses(j for j,v in enumerate(ratios) if v[0]==rlo),
        possible_exact_worst_contexts=witnesses(j for j,v in enumerate(ratios) if v[1]>=rlo),
        vertices=[dict(input_index=j,identifier=ids[j],ratio_lower=record(v[0]),ratio_upper=record(v[1]))
                  for j,v in enumerate(ratios)],adverse_supports=supports,
        original_uniform_summary=summary,original_acceptance=expected["decision"],
        candidate_identity=expected["candidate"],old_acceptance_modified=False,
        new_model_calls=0,new_exp_calls=0,new_log_calls=0,new_LP_calls=0,
        applicability="Only the original fixed 512 context support; not a USPS or unseen-input guarantee.")


def main():
    helper=book=None; outputs={}; written=0; primary=None; after_equal=False
    state=dict(streams=[],gzip_data_bytes=0,gzip_sentinel_bytes=0,close_failures=[],active=None)
    a=Arithmetic(); report=dict(schema="hepta.saved-context-robustness.run.v1",complete=False,
        seeds={str(s):dict(complete=False,status="not_evaluated",gates={name:None for name in
            ("root_gain_strictly_positive","quality_nondecrease","pixel_error_nonincrease","MAC_nonincrease")})
               for s in (7103,8207,9301)},old_results_modified=False,automatic_retry=False)
    need(not OUT.exists() and not OUT.is_symlink(), "fresh_diagnostic_output")
    OUT.mkdir(mode=0o700)
    try:
        helper,boot=bootstrap()
        book=helper.Book(check); book.byte_cap=CAPS["file_bytes"]; book.call_cap=CAPS["file_calls"]
        book.bytes=boot["returned_bytes"];book.events.append(boot)
        need(len(sys.argv)==3 and Path(sys.argv[1])==SOURCE/"SOURCE_FREEZE.json"
             and Path(__file__).resolve(strict=True)==SOURCE/"run_saved_robust.py", "exact_entry_and_freeze")
        freeze,freeze_pin=book.json(sys.argv[1],limit=1 << 20)
        need(freeze_pin["sha256"]==sys.argv[2],"published_source_freeze_SHA")
        source_pins=freeze["files"]
        for path,pin in source_pins.items():
            book.read(path,pin,8 << 20)
        plan,_=book.json(SOURCE/"INPUT_PLAN.json",source_pins[str(SOURCE/"INPUT_PLAN.json")])
        need(plan["schema"]=="hepta.saved-context-robustness.inputs.v1"
             and plan["epsilon"]==dict(numerator=1,denominator=512), "fixed_diagnostic_plan")
        runtime,_=book.json(plan["runtime"]["path"],plan["runtime"],1 << 20)
        need(runtime["python_version"]==[3,14,4] and runtime["interpreter"]==str(Path(sys.executable).resolve(strict=True)),
             "same_fixed_stdlib_runtime")
        runtime_links={p:Path(p).stat().st_nlink for p in runtime["files"]}
        for path,pin in runtime["files"].items():
            book.read(path,pin,16 << 20,nlink=runtime_links[path])
        manifest,_=book.json(plan["manifest"]["path"],plan["manifest"],1 << 20)
        outer,_=book.json(plan["outer"]["path"],plan["outer"],1 << 20)
        need(outer["passed"] is True and outer["actual_child_exit"]==0
             and outer["output_complete"] is True and outer["timed_out"] is False
             and outer["first_error"] is None and not outer["errors"] and not outer["io_errors"]
             and outer["identity_before"]==outer["identity_after"]
             and outer["descendant_cleanup"]["complete"] is True
             and outer["descendant_cleanup"]["final_waitid"]=="ECHILD"
             and outer["descendant_cleanup"]["observed"]==[], "original_completed_parent")
        files={name:pin for seed in plan["seeds"].values() for name,pin in seed["files"].items()}
        need(len(files)==99 and all(manifest[n]==pin for n,pin in files.items())
             and manifest["RESULT.json"]=={k:plan["outer"][k] for k in ("bytes","sha256")}, "all_fixed_original_manifest_members")
        old=outer["science"]["trial_checks"]
        accepted={f"{s}/k{v['k']}" for s,v in plan["seeds"].items()}
        rejected={key:v for key,v in old.items() if key not in accepted}
        need(len(old)==16 and len(rejected)==13 and all(v["CE_evaluated"] is False
             and v["decision"]["accepted"] is False and v["decision"]["actual_root_gain"] is None
             for v in rejected.values()), "preserve_thirteen_original_unevaluated_CE_trials")
        report["original_cheap_rejections_not_recomputed"]=rejected
        state["parent_root"]=plan["parent_root"]
        for seed in (7103,8207,9301):
            result=read_seed(seed,plan["seeds"][str(seed)],outer,book,helper,a,state)
            raw=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
            need(written+len(raw)<=CAPS["output_bytes"]-(1 << 20),"reserve_final_output_bytes")
            outputs[f"SEED_{seed}.json"]=helper.save(OUT/f"SEED_{seed}.json",result)
            written+=outputs[f"SEED_{seed}.json"]["bytes"]
            report["seeds"][str(seed)]={k:result[k] for k in ("complete","gates","all_four_certified","exact_root_gain_enclosure")}
        need(len(state["streams"])==96 and all(v["complete"] and v["closed"] and v["eof_checked"]
             and v["lines"]==32 for v in state["streams"]) and not state["close_failures"],"all_3072_rows_and_streams")
        for name,pin in files.items():
            book.read(Path(plan["parent_root"])/name,pin,8 << 20)
        for role in ("manifest","outer","runtime"):
            item=plan[role];book.read(item["path"],item,1 << 20)
        for path,pin in runtime["files"].items():
            book.read(path,pin,16 << 20,nlink=runtime_links[path])
        for path,pin in source_pins.items():
            book.read(path,pin,8 << 20)
        book.read(sys.argv[1],freeze_pin,1 << 20)
        after_equal=True
        report["complete"]=True
        check()
    except BaseException as error:
        primary=error
        report["complete"]=False
        report["first_error"]=problem(error)
    finally:
        report.update(source_runtime_input_before_after_equal=after_equal,streams=state,
            arithmetic=a.report(),file_IO=None if book is None else book.report(),caps=CAPS,
            new_model_calls=0,new_exp_log_calls=0,new_LP_calls=0,original_H="1a2a70903b1-d253-199f6",
            scope="Saved-value diagnostic only; H terminal/EOF are observed by Root, not fabricated here.",
            wall_before_result_ns=time.perf_counter_ns()-START,cpu_before_result_ns=time.process_time_ns()-CPU)
        if helper is not None:
            try:
                raw=(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
                need(written+len(raw)<=CAPS["output_bytes"]-65536,"reserved_result_and_manifest_bytes")
                outputs["RESULT.json"]=helper.save(OUT/"RESULT.json",report)
                helper.save(OUT/"MANIFEST.json",outputs)
                final=helper.inventory(OUT,check,CAPS["output_bytes"],CAPS["output_files"])
                need(final["file_count"]==len(outputs)+1,"complete_final_saved_inventory")
                print(json.dumps(dict(complete=report["complete"],final_files=final["file_count"],
                    final_bytes=final["bytes"],wall_ns=time.perf_counter_ns()-START,
                    cpu_ns=time.process_time_ns()-CPU)),flush=True)
                check()
            except BaseException as error:
                if primary is None:
                    primary=error
                print(json.dumps(dict(finalization_failure=problem(error),original_first_error=report.get("first_error"))),flush=True)
        else:
            print(json.dumps(report,sort_keys=True),flush=True)
    return 0 if report["complete"] and primary is None else 1


if __name__=="__main__":
    raise SystemExit(main())
