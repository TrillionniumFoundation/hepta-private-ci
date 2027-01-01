"""One complete new-seed diagnostic. All data are generated only after guards."""
import sys
sys.dont_write_bytecode = True
import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import time
import traceback
import zipfile


def identity(path):
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for raw in iter(lambda: stream.read(1024*1024), b""):
            digest.update(raw)
            size += len(raw)
    return dict(bytes=size, sha256=digest.hexdigest())


def inventory(root):
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("source symlink")
        if path.is_file():
            result[str(path.relative_to(root))] = identity(path)
    return result


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None:
        raise ValueError("fixed module spec")
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    exec(compile(path.read_bytes(), str(path), "exec"), value.__dict__)
    return value


def main():
    started, cpu_started = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source_root = Path(__file__).resolve().parent
    raw = Path(args.protocol).read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise ValueError("frozen scientific protocol changed")
    protocol = json.loads(raw)
    before = inventory(source_root)
    if before != protocol["sources"]:
        raise ValueError("complete source/input closure changed before imports")
    for key, value in protocol["thread_environment"].items():
        if os.environ.get(key) != value:
            raise ValueError("numerical thread environment differs")
    sys.path.insert(0, str(source_root))
    import diagnostic_contract as C
    from family_trace import FamilyTraceWriter, method_order
    C.require(protocol["maximum_calls"] == C.expected_calls(), "frozen interface budgets")
    C.require(protocol["capacity"] == C.general_capacity(), "frozen general capacity")
    out = Path(args.output).resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    deadline = started+protocol["budgets"]["main_wall_seconds"]
    def alarm(*_):
        raise TimeoutError("frozen main wall deadline")
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.001, deadline-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["budgets"]["cpu_soft_seconds"],
                                           protocol["budgets"]["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (protocol["budgets"]["address_space_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (128*1024**2,)*2)
    counts = {"entered": defaultdict(int), "completed": defaultdict(int), "failed": defaultdict(int)}
    timings = defaultdict(lambda: {"wall_seconds": 0.0, "cpu_seconds": 0.0})
    branches = dict(gaussian=0, direct=0)
    trace = None
    logs = None

    def call(name, function, *values, **keywords):
        C.require(counts["entered"][name] < protocol["maximum_calls"][name],
                  "interface budget: "+name)
        counts["entered"][name] += 1
        wall, cpu = time.monotonic(), time.process_time()
        try:
            result = function(*values, **keywords)
        except BaseException:
            counts["failed"][name] += 1
            raise
        finally:
            timings[name]["wall_seconds"] += time.monotonic()-wall
            timings[name]["cpu_seconds"] += time.process_time()-cpu
        counts["completed"][name] += 1
        return result

    def guard():
        C.require(time.monotonic() < deadline, "main wall deadline")
        total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
        C.require(total <= C.WORK_CAP, "total working output cap")

    try:
        C.write_json(out/"INTENT.json", dict(schema=C.SCHEMA, protocol_sha256=C.sha(raw),
                     source_before=before, expected_calls=C.expected_calls(),
                     new_seed_generation_started=False),cap=1024**2)
        import numpy as np
        G = module(source_root/"frozen/gaussian_node_filter.py", "_newseed_frozen_gaussian")
        D = module(source_root/"frozen/direct_complement_count.py", "_newseed_frozen_direct")
        codec = module(source_root/"frozen/trace_binary_codec.py", "_newseed_frozen_frame_codec")
        C.require("tools" not in sys.modules, "baseline namespace was already imported")
        from tools.hcsn.regime_belief_20261231.model import RegimeBelief, RUNTIME_ID
        C.require(RUNTIME_ID == C.RUNTIME_ID, "original two-file baseline runtime")
        p_raw = (source_root/"rules/RULE_uniform_upper_n33.json").read_bytes()
        h_raw = (source_root/"rules/RULE_uniform_lower_n33.json").read_bytes()
        models = dict(gaussian=call("gaussian_construct", G.GaussianNodeBayes, p_raw, h_raw, horizon=64),
                      direct=call("direct_construct", D.ContinuousCountBayes, horizon=64,
                                  p_alpha=1, p_beta=1, h_alpha=1, h_beta=1))
        baselines = {}
        for method, (name, digest, model_id) in zip(C.METHODS[2:4], C.ARTIFACTS):
            content = (source_root/"weights"/name).read_bytes()
            C.require(C.sha(content) == digest, "original NPZ bytes")
            model = call("baseline_load", RegimeBelief.loads, content)
            C.require(model.identity == model_id, "original F32 field identity")
            baselines[method] = model
        a, b = (baselines[m].arrays() for m in C.METHODS[2:4])
        C.require(all(np.array_equal(a[k], b[k]) for k in a if k != "reset"),
                  "baseline pair changed outside reset word")
        C.require((float(a["reset"][0]), float(b["reset"][0])) == (1/128, 0.0),
                  "original reset pair")
        inputs,generation = call("generate_inputs", C.fresh_inputs)
        C.require(len(inputs) == 64, "complete input count")
        all_records = []
        numerical = {"summary_absolute": 0.0, "forecast_absolute": 0.0,
                     "evidence_relative": 0.0}
        model_ids = {k:v.identity for k,v in {**models, **baselines}.items()}
        for family_index, (family, denominator) in enumerate(C.FAMILIES):
            family_dir = out/family
            family_dir.mkdir(mode=0o700)
            rows = inputs[32*family_index:32*(family_index+1)]
            C.write_json(family_dir/"INPUTS.json", rows,cap=65536)
            C.write_json(family_dir/"PROTOCOL.json", protocol,cap=65536)
            logs = np.lib.format.open_memmap(family_dir/"BASELINE_LOG_JOINT.npy",
                    mode="w+", dtype="<f8", shape=(2, 32, 65, 12, 2))
            logs.fill(np.nan)
            trace = FamilyTraceWriter(family_dir/"STATES.f64b", codec)
            with (family_dir/"RECORDS.jsonl").open("xb") as records_file:
                for local_index, row in enumerate(rows):
                    flow = 32*family_index+local_index
                    states = {m:call(m+"_initial", model.initial) for m,model in models.items()}
                    old = {m:call("baseline_initial", model.initial) for m,model in baselines.items()}
                    record = {**row, "flow": flow, "steps": {m:[] for m in C.METHODS[:4]},
                              "oracle": [], "initial_summary": {},
                              "baseline_log_state_sha256": {m:[] for m in C.METHODS[2:4]}}
                    for m in method_order(flow, 0):
                        trace.append(flow, m, states[m])
                        summary = call(m+"_summary", models[m].summary, states[m])
                        record["initial_summary"][m] = [summary[k] for k in C.SUMMARY_FIELDS]
                    for j,m in enumerate(C.METHODS[2:4]):
                        logs[j,local_index,0] = old[m].log_joint
                        record["baseline_log_state_sha256"][m].append(C.sha(old[m].log_joint.tobytes()))
                    q, evidence_products = Fraction(1,2), dict(gaussian=1.0,direct=1.0)
                    for cursor, (observation, truth) in enumerate(zip(row["observations"], row["latent_truth"])):
                        forecast_oracle, q = call("fraction_oracle", C.oracle_step, q, observation,
                                                  cursor, Fraction(1,denominator))
                        record["oracle"].append([str(q.numerator),str(q.denominator),
                                                  str(forecast_oracle.numerator),str(forecast_oracle.denominator)])
                        for m in method_order(flow, cursor+1):
                            step = call(m+"_step", models[m].step, observation, states[m])
                            states[m] = step.state
                            summary = call(m+"_summary", models[m].summary, states[m])
                            half = len(states[m].masses)//2
                            minus = math.fsum(states[m].masses[:half])
                            plus = summary["posterior_plus"]
                            evidence_products[m] *= step.evidence
                            record["steps"][m].append([step.forecast_plus,plus,minus,step.evidence,
                                                        *[summary[k] for k in C.SUMMARY_FIELDS]])
                            branches[m] += (step.transition_contributions if m == "gaussian"
                                            else step.evaluated_branches)
                            trace.append(flow,m,states[m])
                        gr,dr = (record["steps"][m][-1] for m in ("gaussian","direct"))
                        error = max(abs(x-y) for x,y in zip(gr[4:],dr[4:]))
                        numerical["summary_absolute"] = max(numerical["summary_absolute"], error)
                        numerical["forecast_absolute"] = max(numerical["forecast_absolute"],abs(gr[0]-dr[0]))
                        relative = abs(evidence_products["gaussian"]-evidence_products["direct"])/evidence_products["direct"]
                        numerical["evidence_relative"] = max(numerical["evidence_relative"],relative)
                        C.require(error <= C.SUMMARY_TOLERANCE and abs(gr[0]-dr[0]) <= 2e-12
                                  and relative <= 2e-11, "fixed Gaussian/direct numerical consistency")
                        order = C.METHODS[2:4] if (flow+cursor)%2 == 0 else tuple(reversed(C.METHODS[2:4]))
                        for m in order:
                            model = baselines[m]
                            forecast = call("baseline_forecast",model.forecast_plus,old[m])
                            state,evidence = call("baseline_step",model.step,observation,old[m])
                            output = call("baseline_outputs",model.outputs,state)
                            j = C.METHODS[2:4].index(m)
                            logs[j,local_index,cursor+1] = state.log_joint
                            record["baseline_log_state_sha256"][m].append(C.sha(state.log_joint.tobytes()))
                            original_nll = -float(np.logaddexp.reduce(state.log_joint[:,0 if truth==1 else 1]))
                            record["steps"][m].append([float(forecast),float(output[0]),float(output[1]),
                                                      float(evidence),original_nll])
                            old[m] = state
                    record["metrics"] = call("score_stream",C.score_stream,record)
                    wire = C.canonical(record)+b"\n"
                    C.require(len(wire) <= 256*1024, "single complete record cap")
                    records_file.write(wire)
                    all_records.append(record)
                    logs.flush()
                    guard()
                records_file.flush()
                os.fsync(records_file.fileno())
            trace_info = trace.finish()
            trace = None
            logs.flush()
            C.require(np.isfinite(logs).all(), "complete original baseline log joints")
            logs = None
            C.write_json(family_dir/"TRACE_INFO.json",trace_info,cap=4096)
            guard()
        from verify_saved import verify_saved
        verification = verify_saved(source_root,out,inputs,all_records,model_ids,call)
        C.write_json(out/"SAVED_CHECK.json",verification,cap=1024**2)
        stats,statistics_counts = call("statistics",C.summarize,all_records)
        C.require(branches["gaussian"] == 17702784 and branches["direct"] <= 22364288,
                  "bounded primitive branch accounting")
        for name,maximum in protocol["maximum_calls"].items():
            C.require(counts["entered"][name] == counts["completed"][name] == maximum,
                      "complete interface calls: "+name)
            C.require(counts["failed"][name] == 0,"no hidden failed interface calls: "+name)
        C.require(inventory(source_root) == before, "source/input after changed")
        archives = {}
        for family,_ in C.FAMILIES:
            folder = out/family
            files = inventory(folder)
            sidecars = sum(v["bytes"] for k,v in files.items() if k != "STATES.f64b")
            C.require(sidecars <= C.FAMILY_SIDECAR_CAP, "family sidecar cap")
            C.write_json(folder/"MANIFEST.json",files,cap=65536)
            C.require(sum(p.stat().st_size for p in folder.iterdir()
                          if p.name != "STATES.f64b") <= C.FAMILY_SIDECAR_CAP,
                      "family sidecar cap including manifest")
            target = out/(family+".RAW.zip")
            with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_STORED) as archive:
                for path in sorted(folder.iterdir()):
                    archive.write(path,path.name)
            C.require(target.stat().st_size <= C.FAMILY_ARCHIVE_CAP, "family archive cap")
            with zipfile.ZipFile(target) as archive:
                C.require(archive.testzip() is None, "complete family CRC")
                for path in sorted(folder.iterdir()):
                    digest = hashlib.sha256()
                    with archive.open(path.name) as member:
                        for block in iter(lambda:member.read(1024*1024),b""):
                            digest.update(block)
                    C.require(digest.hexdigest() == identity(path)["sha256"], "family archive byte identity")
            for path in [*folder.iterdir(),target]:
                with path.open("rb") as stream:
                    os.fsync(stream.fileno())
            archives[target.name] = identity(target)
        C.require(sum(v["bytes"] for v in archives.values()) < C.TOTAL_ARTIFACT_CAP,
                  "declared total artifacts")
        result = dict(schema=C.SCHEMA, completed_diagnostic=True, production_adoption=False,
                      independent_seed_pairs=32, dependent_flows=64, delivered_observations=4096,
                      new_base_observations=2048, new_observation_laws=False,
                      primary=list(C.PRIMARY), families=stats, numerical_consistency=numerical,
                      actual_calls=counts, call_timings=dict(timings), primitive_branches=branches,
                      generation_counts=generation,statistics_counts=statistics_counts,
                      saved_verification=verification, archives=archives,
                      model_ids=model_ids, original_runtime_id=RUNTIME_ID,
                      numpy_version=np.__version__, baseline_weights_changed=False,
                      old_unknown_executions_unchanged=True,
                      wall_before_result=time.monotonic()-started,
                      process_cpu_before_result=time.process_time()-cpu_started)
        C.write_json(out/"RESULT.json",result,cap=1024**2)
        C.write_json(out/"CLOSED.json",dict(complete=True,artifacts=archives,
                     result=identity(out/"RESULT.json"),source_unchanged=True,
                     actual_calls=counts,protocol_sha256=args.protocol_sha256),cap=1024**2)
        C.require(sum(v["bytes"] for v in archives.values())+
                  sum(p.stat().st_size for p in out.iterdir() if p.is_file() and p.suffix != ".zip")
                  <= C.TOTAL_ARTIFACT_CAP, "complete artifact cap including scalar results")
        for folder in [out,*[out/f for f,_ in C.FAMILIES]]:
            fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        guard()
        C.require(inventory(source_root) == before, "source unchanged after final custody")
        signal.setitimer(signal.ITIMER_REAL,0)
        print(json.dumps(dict(completed=True,independent_seed_pairs=32,flows=64,
                              actual_calls=counts),sort_keys=True),flush=True)
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL,0)
        if trace is not None:
            trace.close_partial()
        if logs is not None:
            logs.flush()
        C.write_json(out/"FAILURE.json",dict(error=repr(exc),trace=traceback.format_exc(),
                     actual_calls=counts,primitive_branches=branches,
                     wall_seconds=time.monotonic()-started,scientific_qualification=False),cap=1024**2)
        raise


if __name__ == "__main__":
    main()
