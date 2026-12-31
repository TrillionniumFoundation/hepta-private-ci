"""One frozen new-data validation. No training, calibration, solver or field selection."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import uuid

if __name__ == "__main__":
    if sys.flags.optimize:
        raise RuntimeError("The frozen consumer requires assertions enabled")
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (1006632960,1006632960))

import numpy as np

from ..task_edit_20261230_r2 import model, tasks
from . import contract as C


class MeterCell:
    def __init__(self, cell, ledger):
        self.cell, self.ledger = cell, ledger

    def __getattr__(self, name):
        return getattr(self.cell,name)

    def step(self, *args, **kwargs):
        self.ledger["core_call_attempts"] += 1
        started = time.perf_counter()
        try:
            value = self.cell.step(*args,**kwargs)
            self.ledger["core_calls_completed"] += 1
            return value
        finally:
            self.ledger["core_step_seconds"] += time.perf_counter()-started


class MeterBayes:
    def __init__(self, bank, ledger):
        self.bank, self.ledger = bank, ledger

    def __getattr__(self, name):
        return getattr(self.bank,name)

    def forecast(self):
        self.ledger["bayes_forecast_attempts"] += 1
        started = time.perf_counter()
        try:
            return self.bank.forecast()
        finally:
            self.ledger["bayes_filter_seconds"] += time.perf_counter()-started

    def observe(self, forecast, value):
        self.ledger["bayes_update_attempts"] += 1
        started = time.perf_counter()
        try:
            self.bank.observe(forecast,value)
            self.ledger["bayes_updates_completed"] += 1
            self.ledger["hypothesis_updates_completed"] += 12
        finally:
            self.ledger["bayes_filter_seconds"] += time.perf_counter()-started

    def latent_score(self):
        return self.bank.latent_score()


def ledger():
    return dict(core_call_attempts=0,core_calls_completed=0,core_step_seconds=0.,
        bayes_forecast_attempts=0,bayes_update_attempts=0,bayes_updates_completed=0,
        hypothesis_updates_completed=0,bayes_filter_seconds=0.,observe_all_components_seconds=0.,
        terminal_and_24_features_seconds=0.,joint_extract_seconds=0.,field_readout_seconds=0.,
        episode_initialization_seconds=0.)


def predict(inputs, cells, fields, meter, erase):
    started = time.perf_counter()
    bank = model.ObservationBank({name:MeterCell(cell,meter) for name,cell in cells.items()})
    bank.bayes = MeterBayes(bank.bayes,meter)
    meter["episode_initialization_seconds"] += time.perf_counter()-started
    started = time.perf_counter()
    for x in inputs:
        bank.observe(x)
    meter["observe_all_components_seconds"] += time.perf_counter()-started
    started = time.perf_counter()
    terminal = bank.terminal(ablate=erase)
    meter["terminal_and_24_features_seconds"] += time.perf_counter()-started
    assert bank.bayes.observations == len(inputs)
    assert terminal["core_calls"] == 2*(len(inputs)+1)+(2 if erase else 0)
    started = time.perf_counter()
    q = C.joint(bank.bayes)
    meter["joint_extract_seconds"] += time.perf_counter()-started
    scores = dict(terminal["baselines"])
    features = {r:terminal[r] for r in ("hcsn","ewma")}
    ablations = {}
    started = time.perf_counter()
    for r in ("hcsn","ewma"):
        h = np.r_[features[r],q]
        scores[C.PARENTS[r]] = C.score(fields[r+"_prior"],h)
        scores[C.PRIMARY[r]] = C.score(fields[r+"_posterior_probe"],h)
        if not erase:
            continue
        ablations[r] = {}
        for mode,positions in (("erase_fast",(0,1)),("erase_slow",(2,3)),("erase_both",(0,1,2,3))):
            if r == "hcsn":
                a = terminal["ablations"][mode]
            else:
                u = terminal["ewma"][:4].copy()
                u[list(positions)] = 0.
                a = model.features(u)
            ablations[r][mode] = a.tolist()
            scores[C.PRIMARY[r]+"_"+mode] = C.score(fields[r+"_posterior_probe"],np.r_[a,q])
        if not np.array_equal(ablations[r]["erase_both"],np.zeros(24)):
            raise AssertionError("Published complete state erasure did not give zero odd features")
        scores[C.PRIMARY[r]+"_reset_belief"] = C.score(fields[r+"_posterior_probe"],np.r_[features[r],np.full(24,1/24)])
        scores[C.PRIMARY[r]+"_erase_both_reset_belief"] = C.score(fields[r+"_posterior_probe"],np.r_[np.zeros(24),np.full(24,1/24)])
    meter["field_readout_seconds"] += time.perf_counter()-started
    if not all(np.isfinite(v) for v in scores.values()):
        raise ValueError("All frozen scores must be finite")
    return dict(features={r:features[r].tolist() for r in features},joint=q.tolist(),
        scores=scores,ablations=ablations,core_calls=terminal["core_calls"])


def cold(inputs_path,fields_path,output_path):
    before = C.fingerprint()
    fields = C.load_fields(fields_path)
    inputs = np.load(inputs_path,allow_pickle=False)
    meter = ledger()
    prediction = predict(inputs,model.CLOCK.load_cells(),fields,meter,False)
    prediction.pop("ablations")
    C.write_json(output_path,dict(prediction=prediction,ledger=meter,
        input_sha256=tasks.input_hash(inputs),source_sha256=before,
        source_unchanged=before==C.fingerprint(),field_archive_sha256=C.FIELDS_SHA))


def run(directory,fields_path,source_commit):
    if len(source_commit)!=40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("Full frozen validation source commit required")
    directory,fields_path = Path(directory).resolve(),Path(fields_path).resolve()
    directory.mkdir(parents=True,exist_ok=False)
    started = time.perf_counter()
    meter = ledger()
    result = dict(schema="hepta.hcsn.posterior-independent-validation.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        source_commit=source_commit,provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        versions=dict(python=platform.python_version(),numpy=np.__version__),
        field_archive_sha256=C.FIELDS_SHA,status="running",lp_calls=0,optimizer_calls=0,
        calibration_calls=0,field_selection=False,ledger=meter,completed_episodes=0,
        planned_seed_pairs=768,seed_pairs_started=0,input_generation_attempts=0,inputs_generated=0,
        cold_replay_new_seed_pairs=0,cold_stage_pending=True,scenarios=[],task_admission={},
        resource_limits=dict(cpu_affinity_count=len(os.sched_getaffinity(0)),
                             address_space_bytes=list(resource.getrlimit(resource.RLIMIT_AS))))
    C.write_json(directory/"RESULTS.json",result)
    try:
        if np.__version__!="2.3.5" or sys.byteorder!="little" or platform.machine() not in ("x86_64","AMD64"):
            raise ValueError("Frozen x86_64 little-endian NumPy 2.3.5 consumer required")
        result["source_sha256"] = C.fingerprint()
        fields = C.load_fields(fields_path)
        (directory/"FROZEN_FIELDS.npz").write_bytes(fields_path.read_bytes())
        cells = model.CLOCK.load_cells()
        result["core_binding"] = {k:dict(model_id=v.identity,core_id=v.core_id,runtime=v.runtime) for k,v in cells.items()}
        scenarios = [tasks.Scenario(*s) for s in C.SCENARIOS]
        if scenarios != list(tasks.HELDOUT_SCENARIOS):
            raise ValueError("The original six generator scenarios changed")
        summaries = {}
        all_seed_ids = []
        with gzip.open(directory/"EPISODES.jsonl.gz","xb") as stream:
            for index,scenario in enumerate(scenarios):
                records = []
                for pair in range(C.PAIRS):
                    seed = C.SEED_BASE+100000*index+pair
                    all_seed_ids.append(seed)
                    result["seed_pairs_started"] += 1
                    for mirror in (1,-1):
                        if time.perf_counter()-started>240:
                            raise TimeoutError("Frozen main wall budget exhausted")
                        result["active_row"] = dict(scenario=scenario.name,pair=pair,seed=seed,mirror=mirror)
                        result["input_generation_attempts"] += 1
                        inputs,truth = tasks.episode(scenario,seed,mirror)
                        result["inputs_generated"] += 1
                        with (directory/"EXECUTION.jsonl").open("a") as event:
                            event.write(json.dumps(dict(event="history_started",**result["active_row"],
                                input_sha256=tasks.input_hash(inputs)),separators=(",",":"))+"\n")
                        predicted = predict(inputs,cells,fields,meter,True)
                        if index==pair==0 and mirror==1:
                            with (directory/"COLD_INPUTS.npy").open("xb") as handle:
                                np.save(handle,inputs,allow_pickle=False)
                            cold_expected = {k:predicted[k] for k in ("features","joint","scores")}
                            cold_expected["scores"] = {k:v for k,v in predicted["scores"].items() if "_posterior_" not in k}
                            cold_expected["core_calls"] = 2*(len(inputs)+1)
                        predicted["scores"]["known_process_bayes"] = tasks.known_process_score(inputs[:,0],scenario)
                        record = dict(scenario=scenario.name,scenario_index=index,pair=pair,seed=seed,
                            mirror=mirror,row_id=2*seed+int(mirror==-1),label=int(truth[-1]),
                            observations="".join("+" if x>0 else "-" for x in inputs[:,0]),
                            latent_evaluation_path="".join("+" if x>0 else "-" for x in truth),
                            observation_input_f64le_sha256=tasks.input_hash(inputs),
                            distractor_f64le_sha256=tasks.input_hash(inputs[:,1:]),**predicted)
                        stream.write((json.dumps(record,separators=(",",":"),allow_nan=False)+"\n").encode())
                        records.append(record)
                        result["completed_episodes"] += 1
                        result["active_row"] = None
                    stream.flush()
                summaries[scenario.name] = C.summarize(records,index)
                result["scenarios"].append(dict(name=scenario.name,seed_start=C.SEED_BASE+100000*index,
                    pairs=C.PAIRS,length=scenario.length,reliability=scenario.reliability,
                    hazard=scenario.hazard,switches=list(scenario.switches),weight=1/6))
                result["summaries"] = summaries
                C.write_json(directory/"RESULTS.json",result)
        assert len(all_seed_ids)==len(set(all_seed_ids))==768
        assert result["seed_pairs_started"]==768 and result["input_generation_attempts"]==result["inputs_generated"]==1536
        assert meter["core_calls_completed"]==meter["core_call_attempts"]==251904
        assert meter["bayes_updates_completed"]==meter["bayes_update_attempts"]==meter["bayes_forecast_attempts"]==122880
        assert meter["hypothesis_updates_completed"]==1474560
        for r in ("hcsn","ewma"):
            key=C.PRIMARY[r]+"__vs__"+C.PARENTS[r]
            changes={name:summary["comparisons"][key]["mean_accuracy_change"] for name,summary in summaries.items()}
            gates={name:delta>=(.05 if name.startswith("static") else -.02) for name,delta in changes.items()}
            result["task_admission"][r]=dict(changes=changes,gates=gates,
                finite_panel_budget_pass=all(gates.values()),equal_family_weighted_change=sum(changes.values())/6,
                deployment_adopted=False,population_noninferiority_claimed=False)
        C.write_json(directory/"COLD_EXPECTED.json",cold_expected)
        result.update(source_unchanged=result["source_sha256"]==C.fingerprint(),
            field_unchanged=hashlib.sha256(fields_path.read_bytes()).hexdigest()==C.FIELDS_SHA)
        if not result["source_unchanged"] or not result["field_unchanged"]:
            raise AssertionError("Frozen source or field mutated during validation")
        result["status"]="completed"
    except Exception as error:
        result.update(status="failed",error=type(error).__name__+": "+str(error))
        raise
    finally:
        result["elapsed_seconds"]=time.perf_counter()-started
        result["maximum_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["artifact_file_bytes"]={p.name:p.stat().st_size for p in directory.iterdir() if p.is_file() and p.name!="RESULTS.json"}
        C.write_json(directory/"RESULTS.json",result)
        print(json.dumps(dict(execution_id=result["execution_id"],status=result["status"],
            completed_episodes=result["completed_episodes"],elapsed_seconds=result["elapsed_seconds"],
            task_admission=result["task_admission"]),separators=(",",":")),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",action="store_true")
    for name in ("source-commit","output-directory","fields","cold-inputs","cold-output"):
        parser.add_argument("--"+name)
    args=parser.parse_args()
    if args.cold_inputs:
        if args.run or not args.cold_output or not args.fields or args.output_directory or args.source_commit:
            parser.error("Cold mode requires only inputs, fields and output")
        cold(args.cold_inputs,args.fields,args.cold_output)
    else:
        if not args.run or not args.source_commit or not args.output_directory or not args.fields or args.cold_output:
            parser.error("Explicit frozen run, source, fields and new output directory required")
        run(args.output_directory,args.fields,args.source_commit)
