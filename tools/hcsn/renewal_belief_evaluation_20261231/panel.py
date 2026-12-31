"""Frozen finite confirmation; actors receive observations only."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time
import zipfile

import numpy as np

from ..numeric_belief_20261231.model import Belief, RUNTIME_ID as BASE_RUNTIME
from ..renewal_belief_20261231.model import RenewalBelief, RUNTIME_ID as RENEWAL_RUNTIME, BASE_NPZ_SHA
from .protocol import (ACTORS, ALPHA, BASE_ID, BOUNDS_PER_LOOK, DELTA,
    RENEWAL_ARTIFACT_SHA, RENEWAL_FREEZE_SHA, RENEWAL_ID, INPUT_KEYS, LOOKS,
    SCENARIOS, SEED_BASE, canonical, histories, input_rows, input_sha,
    sha, source_hashes, validate_baseline, write_json,declared_segments,input_filename,expected_calls)
from .reaggregate import aggregate

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
STOP_RULE="stop at any complete-look finite failure; stop if all bounds pass; escalate only if all finite gates pass and bounds fail; final unresolved look is inconclusive"


def environment():
    return dict(python=platform.python_version(),numpy=np.__version__,machine=platform.machine(),byteorder=sys.byteorder)


def support(models):
    minimum=dict(base=float(np.min(models["base"].emission)),
        renewal=min(float(np.min(models["renewal"].base.emission)),float(np.min(models["renewal"].emission))))
    nll_upper={name:-math.log(value) for name,value in minimum.items()}
    nll_upper["hcsn_fast"]=-math.log(.01)
    return minimum,nll_upper


def family_thresholds():
    return {name:dict(comparator="hcsn_fast" if i<6 else "base",
        threshold=.05 if i<6 and name.startswith("static") else -.02,strict=False)
        for i,(name,_,_) in enumerate(SCENARIOS)}


def additional_thresholds():
    return dict(overall_accuracy=dict(comparator="base",threshold=0.,strict=True),
        new_four_accuracy=dict(comparator="base",threshold=0.,strict=False),
        new_four_nll=dict(comparator="base",threshold=0.,strict=True))


def preflight_check(raw,baseline_manifest):
    checked=json.loads(raw)
    if (checked.get("schema") != "hepta.direct-fast-adapter-preflight.v1" or not checked.get("passed")
            or not checked.get("source_unchanged") or checked.get("records") != 40
            or checked.get("new_dense_candidate_calls") != 0
            or checked["worker_source_sha256"] != sha((HERE/"fast_worker.py").read_bytes())
            or checked["baseline_manifest"] != baseline_manifest):
        raise ValueError("unchanged exact direct-fast preflight required")
    if checked["worker"]["python"] != platform.python_version() or checked["worker"]["numpy"] != np.__version__:
        raise ValueError("preflight execution environment changed")
    return checked


def reuse_input_files(output,previous,previous_sha):
    previous=Path(previous).resolve(strict=True)
    raw=(previous/"PROTOCOL.json").read_bytes()
    if sha(raw)!=previous_sha:raise ValueError("previous input-freeze protocol bytes changed")
    prior=json.loads(raw)
    if (prior["seed_base"]!=SEED_BASE or prior["looks"]!=list(LOOKS)
            or prior["scenarios"]!=json.loads(json.dumps(SCENARIOS))
            or set(prior["inputs"])!={name for name,_,_ in SCENARIOS}):
        raise ValueError("reused input generator declaration changed")
    for group,(name,_,_) in enumerate(SCENARIOS):
        for left,right in declared_segments():
            rows=input_rows(previous,prior,group,left,right)
            if rows!=list(histories(group,left,right)):
                raise ValueError("reused inputs differ from the fixed generator")
            filename=input_filename(name,left,right)
            (Path(output)/filename).write_bytes((previous/filename).read_bytes())
    return prior["inputs"]


def freeze(output,baseline,candidate,base_npz,preflight,qualification,reuse_inputs=None,reuse_protocol_sha=None):
    baseline=Path(baseline).resolve(strict=True)
    candidate=Path(candidate).resolve(strict=True)
    baseline_manifest=validate_baseline(baseline)
    before=source_hashes(ROOT)
    qualification_raw=Path(qualification).read_bytes()
    mechanical=json.loads(qualification_raw)
    if (mechanical.get("schema")!="hepta.renewal-evaluator-mechanical.v1"
            or not mechanical.get("all_tests_passed") or not mechanical.get("source_unchanged")
            or mechanical.get("tests_run")!=10 or mechanical.get("errors")!=0
            or mechanical.get("failures")!=0 or mechanical.get("skipped")!=0
            or mechanical.get("source_hashes")!=before or mechanical.get("scientific_actor_calls")!=0):
        raise ValueError("passing unchanged pre-score evaluator checks required")
    preflight_raw=Path(preflight).read_bytes()
    checked=preflight_check(preflight_raw,baseline_manifest)
    candidate_freeze_raw=(candidate/"FROZEN.json").read_bytes()
    if sha(candidate_freeze_raw)!=RENEWAL_FREEZE_SHA:raise ValueError("wrong fixed candidate freeze")
    candidate_manifest=json.loads(candidate_freeze_raw)
    authored=candidate_manifest["source_hashes"]
    for name,expected in authored.items():
        if sha((ROOT/name).read_bytes())!=expected:raise ValueError("candidate source changed")
    raw_models=dict(base=Path(base_npz).read_bytes(),renewal=(candidate/"renewal.npz").read_bytes())
    models=dict(base=Belief.loads(raw_models["base"]),renewal=RenewalBelief.loads(raw_models["renewal"]))
    if (models["base"].identity!=BASE_ID or models["renewal"].identity!=RENEWAL_ID
            or models["renewal"].parent!=BASE_ID or sha(raw_models["renewal"])!=RENEWAL_ARTIFACT_SHA
            or sha(raw_models["base"])!=BASE_NPZ_SHA or models["renewal"].base_raw!=raw_models["base"]):
        raise ValueError("wrong primary models or preserved base file")
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    for name,raw in raw_models.items():(output/(name+".npz")).write_bytes(raw)
    (output/"CANDIDATE_FREEZE.json").write_bytes(candidate_freeze_raw)
    (output/"FAST_PREFLIGHT.json").write_bytes(preflight_raw)
    (output/"EVALUATOR_QUALIFICATION.json").write_bytes(qualification_raw)
    if bool(reuse_inputs)!=bool(reuse_protocol_sha):raise ValueError("reused inputs require their external protocol pin")
    if reuse_inputs:
        inputs=reuse_input_files(output,reuse_inputs,reuse_protocol_sha)
    else:
        inputs={}
        for group,(name,_,_) in enumerate(SCENARIOS):
            segments=[]
            for left,right in declared_segments():
                filename=input_filename(name,left,right)
                with gzip.open(output/filename,"xt",encoding="utf-8",compresslevel=6) as stream:
                    for row in histories(group,left,right):stream.write(canonical(row).decode()+"\n")
                segments.append(dict(start=left,stop=right,file=filename,sha256=sha((output/filename).read_bytes()),records=2*(right-left)))
            inputs[name]=dict(segments=segments,records=2*LOOKS[-1])
    if source_hashes(ROOT)!=before or validate_baseline(baseline)!=baseline_manifest:
        raise ValueError("source changed while freezing inputs")
    minimum,nll_upper=support(models)
    protocol=dict(schema="hepta.renewal-confirmatory-protocol.v1",frozen_utc=datetime.now(timezone.utc).isoformat(),
        seed_base=SEED_BASE,looks=list(LOOKS),scenarios=SCENARIOS,actors=list(ACTORS),inputs=inputs,
        maximum_records=2*LOOKS[-1]*len(SCENARIOS),maximum_independent_pairs=LOOKS[-1]*len(SCENARIOS),
        alpha_total=ALPHA,bounds_per_look=BOUNDS_PER_LOOK,delta_per_bound=DELTA,
        empirical_bernstein_source="https://www.learningtheory.org/colt2009/papers/012.pdf",
        theorem="Maurer-Pontil 2009 theorem 11; independent not necessarily identical variables; affine-scaled lower bound",
        statistical_unit="one seed and both dependent sign mirrors, averaged before variance",
        one_sided_comparisons="ten family thresholds; overall renewal-base accuracy; new-four accuracy; new-four NLL",
        family_thresholds=family_thresholds(),additional_thresholds=additional_thresholds(),stop_rule=STOP_RULE,
        source_hashes=before,candidate_authored_sources=authored,environment=environment(),
        candidate_freeze_sha256=sha(candidate_freeze_raw),fast_preflight_sha256=sha(preflight_raw),
        evaluator_qualification_sha256=sha(qualification_raw),baseline_manifest=baseline_manifest,
        model_ids={**{n:m.identity for n,m in models.items()},"hcsn_fast":checked["worker"]["model_id"]},
        runtime_ids=dict(base=BASE_RUNTIME,renewal=RENEWAL_RUNTIME,hcsn_fast=checked["worker"]["adapter_runtime"]),
        artifacts={name:dict(file=name+".npz",sha256=sha(raw),model_id=models[name].identity) for name,raw in raw_models.items()},
        min_stored_emission=minimum,per_observation_nll_upper=nll_upper,
        nll_difference_support=[-nll_upper["renewal"],nll_upper["base"]],
        nll_difference_range=nll_upper["renewal"]+nll_upper["base"],
        actor_inputs="observations only; no family,seed,label,true p/h,phase,horizon",
        first_observation_transition=False,terminal_numeric_query_advances_clock=False,
        joint_state="complete F64 log state;152 states;preserved B port and common branch evidence mass",
        direct_fast_semantics="unchanged previously qualified original Stem.step adapter; T observed calls plus one zero-input query",
        full_clock_organ_calls=0,gradient_steps=0,optimizer_steps=0,production_adoption=False,
        inputs_frozen_in_advance=True,segments_read_only_in_declared_order=True,
        reused_input_protocol_sha256=reuse_protocol_sha,input_bytes_preserved=bool(reuse_inputs),
        architectural_response_to_previous_failure=True,previous_panel_used_for_parameter_fitting=False,
        new_native_execution_claim=False,previous_hia_qualification_inherited=False)
    write_json(output/"PROTOCOL.json",protocol)
    return dict(output=str(output),protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        maximum_records=protocol["maximum_records"],model_ids=protocol["model_ids"],source_hashes=before)


def validate(panel,baseline,expected_protocol_sha):
    panel=Path(panel).resolve(strict=True);raw=(panel/"PROTOCOL.json").read_bytes()
    if sha(raw)!=expected_protocol_sha:raise ValueError("externally pinned protocol bytes changed")
    protocol=json.loads(raw)
    if (protocol["schema"]!="hepta.renewal-confirmatory-protocol.v1"
            or protocol["looks"]!=list(LOOKS) or protocol["seed_base"]!=SEED_BASE
            or protocol["alpha_total"]!=ALPHA or protocol["bounds_per_look"]!=BOUNDS_PER_LOOK
            or protocol["delta_per_bound"]!=DELTA or protocol["actors"]!=list(ACTORS)
            or protocol["scenarios"]!=json.loads(json.dumps(SCENARIOS))
            or protocol["family_thresholds"]!=family_thresholds()
            or protocol["additional_thresholds"]!=additional_thresholds() or protocol["stop_rule"]!=STOP_RULE):
        raise ValueError("fixed protocol declaration changed")
    if source_hashes(ROOT)!=protocol["source_hashes"] or environment()!=protocol["environment"]:
        raise ValueError("evaluation source or environment changed after freeze")
    baseline_manifest=validate_baseline(baseline)
    if baseline_manifest!=protocol["baseline_manifest"]:raise ValueError("historical baseline changed")
    for name,expected in protocol["candidate_authored_sources"].items():
        if sha((ROOT/name).read_bytes())!=expected:raise ValueError("candidate authored dependency changed")
    for name,key in (("CANDIDATE_FREEZE.json","candidate_freeze_sha256"),("FAST_PREFLIGHT.json","fast_preflight_sha256"),
            ("EVALUATOR_QUALIFICATION.json","evaluator_qualification_sha256")):
        if sha((panel/name).read_bytes())!=protocol[key]:raise ValueError("frozen evidence changed")
    if protocol["candidate_freeze_sha256"]!=RENEWAL_FREEZE_SHA:raise ValueError("wrong candidate freeze")
    checked=preflight_check((panel/"FAST_PREFLIGHT.json").read_bytes(),baseline_manifest)
    if protocol["runtime_ids"]!=dict(base=BASE_RUNTIME,renewal=RENEWAL_RUNTIME,hcsn_fast=checked["worker"]["adapter_runtime"]):
        raise ValueError("wrong actor runtimes")
    if set(protocol["artifacts"])!={"base","renewal"}:raise ValueError("wrong primary artifact set")
    models={}
    for name,loader,expected_sha,expected_id in (("base",Belief,BASE_NPZ_SHA,BASE_ID),
            ("renewal",RenewalBelief,RENEWAL_ARTIFACT_SHA,RENEWAL_ID)):
        item=protocol["artifacts"][name]
        if item["file"]!=name+".npz":raise ValueError("wrong artifact filename")
        payload=(panel/item["file"]).read_bytes();model=loader.loads(payload)
        if (sha(payload)!=expected_sha or sha(payload)!=item["sha256"] or model.identity!=expected_id
                or model.identity!=item["model_id"] or model.identity!=protocol["model_ids"][name]):
            raise ValueError("model artifact binding changed")
        models[name]=model
    if models["renewal"].base_raw!=(panel/"base.npz").read_bytes():raise ValueError("preserved base payload differs")
    minimum,nll_upper=support(models)
    if (minimum!=protocol["min_stored_emission"] or nll_upper!=protocol["per_observation_nll_upper"]
            or protocol["nll_difference_support"]!=[-nll_upper["renewal"],nll_upper["base"]]
            or protocol["nll_difference_range"]!=nll_upper["renewal"]+nll_upper["base"]):
        raise ValueError("probability-support binding changed")
    if protocol["model_ids"]["hcsn_fast"]!=checked["worker"]["model_id"]:raise ValueError("wrong fast identity")
    return protocol,sha(raw),models


def consume(model,observations):
    if not observations or set(observations)-{"+","-"}:raise ValueError("binary observations required")
    state,loss=model.initial(),0.
    forwards,forecasts=0,0
    for sign in observations:
        p=model.forecast_plus(state);forecasts+=1
        if not np.isfinite(p) or not 0<p<1:raise ValueError("invalid pre-observation probability")
        observation=1 if sign=="+" else -1
        loss-=float(np.log(p) if observation==1 else np.log1p(-p))
        state,_=model.step(observation,state);forwards+=1
    values=model.outputs(state)
    return dict(score=float(values[0]-values[1]),loss=loss,forward=forwards,forecast=forecasts,state=state)


def expected_map(panel, protocol, look):
    result={}
    for group in range(len(SCENARIOS)):
        for row in input_rows(panel,protocol,group,0,look):result[(row["family"],row["pair"],row["mirror"])]=row
    return result


def require_stage(panel, work, protocol, protocol_sha, look):
    if type(look) is not int or look not in LOOKS:raise ValueError("undeclared look")
    index=LOOKS.index(look)
    for previous in LOOKS[:index]:
        folder=Path(work)/("look_%04d"%previous)
        saved=json.loads((folder/"RESULT.json").read_text())
        if saved["protocol_sha256"] != protocol_sha or sha((folder/"RECORDS.jsonl.gz").read_bytes()) != saved["records_sha256"]:
            raise ValueError("prior complete-look binding changed")
        with gzip.open(folder/"RECORDS.jsonl.gz","rt") as stream:records=[json.loads(line) for line in stream]
        calculated=aggregate(records,protocol,previous,expected_map(panel,protocol,previous))
        if any(saved.get(k) != v for k,v in calculated.items()) or calculated["next_action"] != "escalate":
            raise ValueError("previous complete look does not authorize escalation")
    return LOOKS[index-1] if index else 0


def archive(folder, name):
    folder=Path(folder)
    path=folder.parent/(name+".zip")
    members={p.name:sha(p.read_bytes()) for p in sorted(folder.iterdir()) if p.is_file()}
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as stream:
        for member in members:stream.write(folder/member,member)
        stream.writestr("ARCHIVE_MANIFEST.json",json.dumps(dict(schema="hepta.confirmation-checkpoint.v1",files=members),sort_keys=True,indent=2)+"\n")
    return dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path.read_bytes()))


def run_batch(panel, baseline, work, look, group, start, stop, expected_protocol_sha):
    panel,work=Path(panel),Path(work)
    protocol,protocol_sha,models=validate(panel,baseline,expected_protocol_sha)
    first=require_stage(panel,work,protocol,protocol_sha,look)
    if (type(group) is not int or not 0 <= group < len(SCENARIOS)
            or any(type(x) is not int for x in (start,stop))
            or not first <= start < stop <= look or stop-start > 128):
        raise ValueError("one bounded new-stage batch of at most128 independent pairs required")
    rows=input_rows(panel,protocol,group,start,stop)
    folder=work/("batch_f%02d_p%04d_%04d"%(group,start,stop))
    folder.mkdir(parents=True,exist_ok=False)
    with (folder/"INPUTS.jsonl").open("x") as stream:
        for row in rows:stream.write(canonical(row).decode()+"\n")
    started=datetime.now(timezone.utc).isoformat()
    begin=time.monotonic()
    write_json(folder/"START.json",dict(started_utc=started,protocol_sha256=protocol_sha,
        look=look,group=group,start_pair=start,stop_pair=stop,environment=environment()))
    command=[sys.executable,"-B",str(HERE/"fast_worker.py"),"--source",str(Path(baseline).resolve()),
        "--inputs",str((folder/"INPUTS.jsonl").resolve()),"--output",str((folder/"FAST.jsonl.gz").resolve()),
        "--receipt",str((folder/"FAST_RECEIPT.json").resolve())]
    with (folder/"fast.stdout").open("x") as stdout,(folder/"fast.stderr").open("x") as stderr:
        completed=subprocess.run(command,stdout=stdout,stderr=stderr)
    if completed.returncode:
        write_json(folder/"FAILURE.json",dict(stage="direct_fast",exit_code=completed.returncode,elapsed_seconds=time.monotonic()-begin))
        raise RuntimeError("direct fast batch failed; original files retained")
    with gzip.open(folder/"FAST.jsonl.gz","rt") as stream:fast=[json.loads(line) for line in stream]
    if len(fast) != len(rows):raise ValueError("incomplete direct fast batch")
    with gzip.open(folder/"RECORDS.jsonl.gz","xt",encoding="utf-8") as stream:
        for row,old in zip(rows,fast):
            if (old["input_sha256"] != input_sha(row) or old["observation_sha256"] != sha(row["observations"].encode())
                    or old["model_id"] != protocol["model_ids"]["hcsn_fast"]
                    or old["adapter_runtime"] != protocol["runtime_ids"]["hcsn_fast"]
                    or old["fast_core_calls"] != len(row["observations"])+1):
                raise ValueError("direct fast result binding mismatch")
            numeric={name:consume(model,row["observations"]) for name,model in models.items()}
            base_checkpoint=models["base"].checkpoint(numeric["base"]["state"])
            embedded_checkpoint=models["renewal"].base.checkpoint(numeric["renewal"]["state"].base)
            if base_checkpoint!=embedded_checkpoint:raise ValueError("original base port diverged")
            n=len(row["observations"])
            if any(v["forward"]!=n or v["forecast"]!=n for v in numeric.values()):
                raise ValueError("actual numeric event/forecast count mismatch")
            record=dict(row,input_sha256=input_sha(row),observation_sha256=sha(row["observations"].encode()),
                scores={**{k:r["score"] for k,r in numeric.items()},"hcsn_fast":old["score"]},
                prequential_log_loss={**{k:r["loss"] for k,r in numeric.items()},"hcsn_fast":old["prequential_log_loss"]},
                model_ids=protocol["model_ids"],runtime_ids=protocol["runtime_ids"],
                calls=expected_calls(n),base_port_state_matches=True,
                terminal_checkpoint_sha256={k:sha(models[k].checkpoint(r["state"])) for k,r in numeric.items()})
            stream.write(canonical(record).decode()+"\n")
            stream.flush()
    _,after_sha,_=validate(panel,baseline,expected_protocol_sha)
    if after_sha != protocol_sha:raise ValueError("protocol changed during batch")
    receipt=dict(schema="hepta.renewal-confirmation-batch.v1",status="completed",look=look,
        group=group,start_pair=start,stop_pair=stop,records=len(rows),independent_pairs=stop-start,
        started_utc=started,elapsed_seconds=time.monotonic()-begin,protocol_sha256=protocol_sha,
        records_sha256=sha((folder/"RECORDS.jsonl.gz").read_bytes()),input_sha256=sha((folder/"INPUTS.jsonl").read_bytes()),
        model_ids=protocol["model_ids"],runtime_ids=protocol["runtime_ids"],retry_added_independent_samples=0,
        gradient_steps=0,optimizer_steps=0,production_adoption=False)
    write_json(folder/"RECEIPT.json",receipt)
    return dict(receipt=receipt,archive=archive(folder,"HCSN_Renewal_f%02d_p%04d_%04d_20261231"%(group,start,stop)))


def finish_look(panel, baseline, work, look, expected_protocol_sha):
    panel,work=Path(panel),Path(work)
    protocol,protocol_sha,_=validate(panel,baseline,expected_protocol_sha)
    require_stage(panel,work,protocol,protocol_sha,look)
    records=[]
    used=[]
    for folder in sorted(work.glob("batch_f*_p*")):
        if not folder.is_dir():continue
        start_record=json.loads((folder/"START.json").read_text())
        if start_record["stop_pair"] > look:continue
        receipt=json.loads((folder/"RECEIPT.json").read_text())
        if (receipt["status"] != "completed" or receipt["protocol_sha256"] != protocol_sha
                or receipt["model_ids"] != protocol["model_ids"] or receipt["runtime_ids"] != protocol["runtime_ids"]
                or sha((folder/"RECORDS.jsonl.gz").read_bytes()) != receipt["records_sha256"]):
            raise ValueError("batch completion binding mismatch")
        with gzip.open(folder/"RECORDS.jsonl.gz","rt") as stream:batch=[json.loads(line) for line in stream]
        if len(batch) != receipt["records"]:raise ValueError("incomplete batch rows")
        records.extend(batch)
        used.append(dict(batch=folder.name,receipt_sha256=sha((folder/"RECEIPT.json").read_bytes()),
            records_sha256=receipt["records_sha256"]))
    records.sort(key=lambda r:([x[0] for x in SCENARIOS].index(r["family"]),r["pair"],-r["mirror"]))
    result=aggregate(records,protocol,look,expected_map(panel,protocol,look))
    folder=work/("look_%04d"%look)
    folder.mkdir(exist_ok=False)
    with gzip.open(folder/"RECORDS.jsonl.gz","xt",encoding="utf-8") as stream:
        for row in records:stream.write(canonical(row).decode()+"\n")
    result.update(protocol_sha256=protocol_sha,records_sha256=sha((folder/"RECORDS.jsonl.gz").read_bytes()),
        batches=used,model_ids=protocol["model_ids"],runtime_ids=protocol["runtime_ids"],
        completed_utc=datetime.now(timezone.utc).isoformat(),source_hashes=protocol["source_hashes"])
    write_json(folder/"RESULT.json",result)
    (folder/"PROTOCOL.json").write_bytes((panel/"PROTOCOL.json").read_bytes())
    return dict(result=result,archive=archive(folder,"HCSN_Renewal_Look_%04d_20261231"%look))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("freeze","batch","finish"))
    for name in ("output","baseline","candidate","base-npz","preflight","qualification","panel","work","protocol-sha256","reuse-inputs","reuse-protocol-sha"):
        parser.add_argument("--"+name)
    for name in ("look","group","start","stop"):parser.add_argument("--"+name,type=int)
    args=parser.parse_args()
    if args.mode=="freeze":result=freeze(args.output,args.baseline,args.candidate,args.base_npz,args.preflight,args.qualification,args.reuse_inputs,args.reuse_protocol_sha)
    elif args.mode=="batch":result=run_batch(args.panel,args.baseline,args.work,args.look,args.group,args.start,args.stop,args.protocol_sha256)
    else:result=finish_look(args.panel,args.baseline,args.work,args.look,args.protocol_sha256)
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
