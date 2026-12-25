"""Qualify metadata wiring on one already exposed 368-state world; no fresh draw."""
from pathlib import Path
import argparse,ast,hashlib,importlib.util,json,math,shutil,sys,time
BASE_SHA="216eb7c6b3db086ac328823103dc96f594900d2919d7ddebf17168e80cb29964"
FIXTURE_SHA="e2243d27c842370365b8ed3519989650542f5580da126aff48e3de71f3120f88"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source-root",type=Path,required=True)
    p.add_argument("--patch-dir",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    args=p.parse_args();root=args.source_root.resolve();patch=args.patch_dir.resolve()
    observed=[root/"run_experiment.py",root/"PROTOCOL_FROZEN.json",
              root/"results/CANDIDATES_FROZEN.json",root/"results/TEST_RESULTS.json"]
    original={str(x):sha(x) for x in observed}
    if original[str(root/"run_experiment.py")]!=BASE_SHA:raise ValueError("base SHA mismatch")
    manifest=json.loads((patch/"PATCH_MANIFEST.json").read_text())
    if sha(patch/"run_experiment_cost_ledger.py")!=manifest["future_source_sha256"]:raise ValueError("future source SHA mismatch")
    if sha(patch/"run_experiment_cost_ledger.patch")!=manifest["patch_sha256"]:raise ValueError("patch SHA mismatch")
    work=args.work.resolve();work.mkdir(parents=True,exist_ok=False)
    for name in ["PROTOCOL_FROZEN.json","PROTOCOL_FREEZE_RECEIPT.json","SIGNATURES.jsonl"]:
        shutil.copyfile(root/name,work/name)
    for name in ["vendor","original_sources"]:
        shutil.copytree(root/name,work/name,ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(patch/"run_experiment_cost_ledger.py",work/"run_experiment.py")
    (work/"results").mkdir()
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location("fit53_cost_ledger_qualification",work/"run_experiment.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    forbidden_calls=[]
    def forbidden(*args,**kwargs):
        forbidden_calls.append(True)
        raise RuntimeError("Fresh entropy, world generation or fitting forbidden in metadata qualification")
    module.secrets.randbits=forbidden
    for name in ("entropy","generate","probes","make_candidates","prepare","test"):
        setattr(module.Runner,name,forbidden)
    with (root/"SIGNATURES.jsonl").open() as stream:first=json.loads(stream.readline())
    signature=first["signature"]
    if hashlib.sha256(signature.encode()).hexdigest()!=FIXTURE_SHA:raise ValueError("historical fixture identity mismatch")
    public=json.loads(signature)
    public.update(id="exposed-cost-ledger-qualification/e2243d27",
                  packets=[f"not_read_{i}.json" for i in range(6)],packet_sha256=["0"*64]*6)
    row=dict(split="iid",public=public)
    begin=time.perf_counter()
    runner=module.Runner()
    world=runner.prepare_world(row,"metadata_fixture",0,need_features=True)
    if len(world["states"])!=368:raise ValueError("not the already exposed 368-state fixture")
    result=runner.score(world,{"no_edit":runner.model},"metadata_fixture","metadata_no_edit")
    ledger=runner.cost_ledger()
    prepared=json.loads((work/"results/metadata_fixture/world_00_preparation.json").read_text())
    saved_result=json.loads((work/"results/metadata_fixture/world_00_metadata_no_edit_results.json").read_text())
    assert prepared==ledger["world_preparation"][0]
    assert saved_result["preparation"]==world["preparation"]
    assert prepared["states"]==368 and prepared["features_requested"] is True
    assert prepared["world_id"]==public["id"] and prepared["phase"]=="metadata_fixture"
    expected_counts={"execution_source_and_truth_byte_reads":len(runner.pins),
                     "original_context_loads":1,"truth_NPZ_container_loads":1,
                     "original_definition_file_reads_by_loader":7,"original_Actor_AST_loads":1}
    assert ledger["source_context_counters"]==expected_counts
    for timing in [ledger["source_context_timing"],ledger["initialization_timing"],prepared]:
        for key in ("cpu_seconds","wall_seconds"):
            assert math.isfinite(timing[key]) and timing[key]>=0
    for key in ("cpu_seconds","wall_seconds"):
        assert ledger["source_context_timing"][key]<=ledger["initialization_timing"][key]
    assert runner.counter==dict(full_actor_predict_calls=736,representation_feature_calls=368,
        complete_states_enumerated=368,worlds_prepared=1)
    assert all(v["root_delta"]==0 and v["all_state_negative_count"]==0
               for v in result["laws"]["no_edit"].values())
    assert not forbidden_calls
    assert all(sha(Path(path))==identity for path,identity in original.items())
    tree=ast.parse((work/"run_experiment.py").read_text())
    wiring={}
    for name in ("prepare","test"):
        method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name)
        wiring[name]=sum(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
                         and n.func.attr=="cost_ledger" for n in ast.walk(method))
        assert wiring[name]==1
    report=dict(schema="fit53-cost-ledger-exposed-fixture-qualification-v1",
        base_source_sha256=BASE_SHA,future_source_sha256=manifest["future_source_sha256"],
        patch_sha256=manifest["patch_sha256"],fixture_signature_sha256=FIXTURE_SHA,
        fixture_states=368,new_worlds=0,new_entropy_draws=0,
        fresh_generation_or_fitting_calls=0,full_actor_predict_calls=736,
        scientific_comparison_performed=False,old_frozen_files_unchanged=True,
        original_identities=original,source_context_counters_match=True,
        world_preparation_file_matches_ledger=True,score_result_contains_preparation=True,
        future_prepare_and_test_receipt_wiring=wiring,
        metadata_json_roundtrip_matches=json.loads(json.dumps(ledger,allow_nan=False))==ledger,
        cost_ledger=ledger,qualification_wall_seconds=time.perf_counter()-begin,
        scope="One previously exposed physical schedule, original complete Actor, no-edit only. No fresh holdout, new candidate or quality comparison.")
    with args.receipt.open("x") as stream:json.dump(report,stream,indent=2,sort_keys=True,allow_nan=False);stream.write("\n")
    print(json.dumps({k:report[k] for k in ("future_source_sha256","fixture_states","new_worlds","new_entropy_draws",
        "full_actor_predict_calls","old_frozen_files_unchanged","qualification_wall_seconds")},sort_keys=True))
if __name__=="__main__":main()

