"""Preregistered ninth mechanism arm on the original eight-arm test worlds.
Uses a single pre-frozen private candidate. Generates no world and no entropy.
"""
from pathlib import Path
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):os.environ[key]="1"
import argparse,datetime,gzip,hashlib,importlib.util,json,sys,time
import numpy as np
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--eight-root",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--freeze",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    frozen=json.loads(args.freeze.read_text());root=args.eight_root.resolve();out=args.output.resolve()
    assert frozen["schema"]=="fit53-preregistered-value-safe-extension-v1"
    assert sha(Path(__file__))==frozen["extension_source_sha256"]
    assert sha(args.candidate)==frozen["candidate_gzip_sha256"]
    assert sha(root/"run_experiment.py")==frozen["eight_arm_science_source_sha256"]
    assert sha(root/"PROTOCOL_FROZEN.json")==frozen["eight_arm_protocol_sha256"]
    original_results=root/"results"
    test=json.loads((original_results/"TEST_RESULTS.json").read_text())
    worlds=json.loads((original_results/"test_worlds.json").read_text())
    assert len(worlds)==32 and [sum(x["split"]==s for x in worlds) for s in ("iid","ood")]==[16,16]
    candidate=json.loads(gzip.decompress(args.candidate.read_bytes()))
    canonical=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    assert hashlib.sha256(canonical(candidate)).hexdigest()==frozen["candidate_canonical_sha256"]
    out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(root))
    spec=importlib.util.spec_from_file_location("frozen_eight_arm_science",root/"run_experiment.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    runner=module.Runner()
    assert runner.protocol["parent_gzip_sha256"]==frozen["parent_gzip_sha256"]
    assert candidate["core"]==runner.model["core"] and candidate["coordinates"]==runner.model["coordinates"]
    # Initial context loads from the untouched original eight-arm source.
    # New evidence goes to a separate directory; original test files stay read-only.
    module.ROOT=out
    from fixed_value_core import prepare_law
    save=module.save
    started=time.process_time();wall=time.perf_counter()
    save(out/"EXTENSION_STARTED.json",dict(freeze_sha256=sha(args.freeze),
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        fixed_candidate_sha256=sha(args.candidate),
        original_test_results_sha256=sha(original_results/"TEST_RESULTS.json"),
        original_test_worlds_sha256=sha(original_results/"test_worlds.json"),
        original_candidate_freeze_sha256=sha(original_results/"CANDIDATES_FROZEN.json"),
        no_world_or_seed_generation=True,original_eight_results_mutated=False))
    results=[]
    for i,row in enumerate(worlds):
        p=original_results/"test"/f"world_{i:02d}_inputs.json.gz"
        stored=json.loads(gzip.decompress(p.read_bytes()))
        assert stored["public"]==row["public"]
        rebuilt=runner.planning["enumerate_states"](runner.ctx,row["public"],True,runner.protocol["state_cap"])
        states=sorted(rebuilt.values(),key=lambda s:s["tick"])
        assert states==stored["states"]
        masks=[runner.ctx.legal(row["public"],s) for s in states]
        assert masks==stored["masks"]
        initial=runner.ctx.initial(row["public"]);initial_index=states.index(initial)
        assert initial_index==stored["root"]
        # The exact stored binary64 graphs are the original benchmark objects.
        # This avoids silently changing the law through a second platform's
        # floating-point posterior reconstruction.
        laws={name:prepare_law(raw,states,masks,runner.count) for name,raw in stored["raw_laws"].items()}
        assert set(laws)=={"learned","independent"}
        w=dict(public=row["public"],states=states,masks=masks,laws=laws,raws=stored["raw_laws"],
            root=initial_index,split=row["split"],index=i)
        runner.counter["complete_states_enumerated"]+=len(states);runner.counter["worlds_prepared"]+=1
        score=runner.score(w,{"no_edit":runner.model,"frozen_value_safe_compensation":candidate},"extension_test","fixed_candidate")
        old_file=original_results/"test"/f"world_{i:02d}_frozen_arms_results.json"
        old=json.loads(old_file.read_text());old_archive=root/old["forward_archive"]["path"]
        assert sha(old_archive)==old["forward_archive"]["sha256"]
        new_archive=out/score["forward_archive"]["path"]
        with np.load(old_archive) as prior,np.load(new_archive) as current:
            action_equal=bool(np.array_equal(prior["no_edit_actions"],current["no_edit_actions"]))
            value_equal=all(np.array_equal(prior["no_edit_"+law+"_values"],current["no_edit_"+law+"_values"]) for law in laws)
            q_difference=float(np.max(np.abs(prior["no_edit_q"]-current["no_edit_q"])))
        score["original_parent_replay"]=dict(actions_identical=action_equal,values_identical=value_equal,
            maximum_q_numeric_difference=q_difference,original_input_sha256=sha(p),
            original_forward_sha256=sha(old_archive))
        save(out/"results"/"extension_test"/f"world_{i:02d}_original_parent_binding.json",score["original_parent_replay"])
        if not action_equal or not value_equal:raise ArithmeticError("parent policy/value differs from original test; preserve failure, no retuning or replacement baseline")
        results.append(score)
        print(json.dumps(dict(extension_world=i,states=len(states),parent_policy_identical=True)),flush=True)
    report=dict(schema="fit53-fixed-ninth-arm-extension-result-v1",freeze_sha256=sha(args.freeze),
        candidate_gzip_sha256=sha(args.candidate),candidate_canonical_sha256=frozen["candidate_canonical_sha256"],
        original_test_worlds_sha256=sha(original_results/"test_worlds.json"),
        original_test_results_sha256=sha(original_results/"TEST_RESULTS.json"),
        results=results,aggregate=runner.summary(results),cost=runner.counter,exact_value_counter=runner.count,
        total_cpu_seconds=time.process_time()-started,total_wall_seconds=time.perf_counter()-wall,
        parent_source_unchanged=sha(Path(runner.protocol["parent"]))==frozen["parent_gzip_sha256"],
        new_worlds=0,new_world_entropy_draws=0,new_model_selection=False,
        comparison="One fixed, separately preregistered mechanism arm against the original parent on exactly the same 32 original test worlds.",
        no_test_driven_repair_or_retest=True,original_eight_arm_results_unchanged=True,
        ndu_global_guarantee=False)
    save(out/"EXTENSION_RESULTS.json",report)
    print(json.dumps(dict(extension_complete=True,independent_mixed=report["aggregate"]["mixed"]["independent"])),flush=True)
if __name__=="__main__":main()
