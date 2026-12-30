"""Independent, hash-pinned WeightCode replay and fixed component diagnostics."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import sys
import time

for thread_key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[thread_key] = "4"
PHASES = []


def clock():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns(), time.perf_counter_ns(), usage.ru_utime + usage.ru_stime


def measured(name, function):
    def wrapped(*args, **kwargs):
        before, ok = clock(), False
        try:
            value = function(*args, **kwargs)
            ok = True
            return value
        finally:
            after = clock()
            PHASES.append(dict(name=name, complete=ok, parent_cpu_ns=after[0]-before[0],
                               wall_ns=after[1]-before[1], child_cpu_seconds=after[2]-before[2]))
            print(json.dumps({"phase": name, "complete": ok}), flush=True)
    return wrapped


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(args):
    began = clock()
    args.output.mkdir(parents=True, exist_ok=False)
    artifacts = args.output / "artifacts"
    artifacts.mkdir()
    if args.prepared_downloads is not None:
        copied_began = clock()
        shutil.copytree(args.prepared_downloads, args.output/"upstream/downloads")
        copied_after = clock()
        write_json(artifacts/"prepared_cache_copy.json", dict(
            source=str(args.prepared_downloads), verified_by_upstream_on_use=True,
            parent_cpu_ns=copied_after[0]-copied_began[0],
            wall_ns=copied_after[1]-copied_began[1], model_executed=False))
    sys.path.insert(0, str(args.source.resolve()))
    import numpy as np
    from weightcode.examples import scan as example
    from weightcode.examples.replay import session_limits
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.evalkit.patch_check import predict
    from weightcode.harness.program import DERIVED_PATCH
    from weightcode.patch import apply_patch
    from weightcode.sandbox.program import UnisolatedRunner

    if sys.version_info < (3, 12) or tuple(int(x) for x in np.__version__.split(".")[:2]) < (2, 3):
        raise RuntimeError("Pinned upstream requires Python >=3.12 and NumPy >=2.3")
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise RuntimeError("Frozen reproduction requires upstream Linux x86-64 profile")
    write_json(artifacts/"environment.json", dict(schema="r18-weightcode-replay-v1",
        python=sys.version, numpy=np.__version__, platform=platform.platform(),
        upstream_commit="297c24db4b63c09a78d3552ac5f90865eaf95c9a",
        protocol_sha256="137da8a20dba63e499d954925a366b6cc543a776a84cab2483c9671f04fc75b1",
        performance_comparison=False, new_blind_test=False, language_model_calls=0,
        threads={key:os.environ[key] for key in
            ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS")}))
    for name in ("hf_files", "checked_files", "test_rows", "replay_session"):
        setattr(example, name, measured("upstream."+name, getattr(example, name)))
    example.K.scan_readout_arrays = measured("upstream.paper_readout", example.K.scan_readout_arrays)
    runner = UnisolatedRunner(python=Path(sys.executable), memory_bytes=8*2**30, threads=4)
    summary = example.run(args.output/"upstream", runner)
    write_json(artifacts/"upstream_result.json", summary)
    write_json(artifacts/"upstream_phases.json", PHASES)
    hf = args.output/"upstream/downloads/hf"
    instance = load_instance(hf/"weights/instances"/example.INSTANCE_ID)
    runs = list((args.output/"upstream/runs").iterdir())
    if len(runs) != 1:
        raise RuntimeError("Expected one original program execution")
    replay_root, patch_dir = runs[0]/"replay", runs[0]/"replay/patch"
    patch = json.loads((patch_dir/DERIVED_PATCH).read_text())
    limits = session_limits(hf/"records/sessions"/example.SESSION_ID)
    child = apply_patch(instance.params, patch, patch_dir, limits, instance.params_sha256).child
    if params_sha256(child) != summary["replay"]["child_sha256"]:
        raise RuntimeError("Actual saved deltas differ from original execution")
    new, old = example.test_rows(args.output/"upstream/downloads/scan", instance.private)
    layout = json.loads((instance.instance_dir/"model_spec.json").read_text())
    tokens = {item["name"]:item["id"] for item in layout["input"]["tokens"]}
    classes = list(layout["classes"])
    embedding = [item["weight"] for item in layout["layers"] if item["op"]=="embedding"][0]
    head = [item for item in layout["layers"] if item["op"]=="linear"][-1]
    weight, bias = head["weight"], head["bias"]
    jump_token, jump_class = tokens["jump"], classes.index("I_JUMP")
    changed = {}
    for name, original in instance.params.items():
        mask = original != child[name]
        if mask.any():
            indices = np.argwhere(mask)
            changed[name] = dict(count=int(mask.sum()), shape=list(original.shape),
                dtype=str(original.dtype), first_axis_indices=sorted(set(indices[:,0].tolist())))
    if set(changed)!={embedding,weight,bias}:
        raise RuntimeError("Unexpected changed tensor set")
    if changed[embedding]["first_axis_indices"] != [jump_token]:
        raise RuntimeError("Only the jump input row may change for this diagnostic")
    if any(changed[name]["first_axis_indices"] != [jump_class] for name in (weight,bias)):
        raise RuntimeError("Only jump output row/bias may change for this diagnostic")
    if np.any(np.asarray(old["x"]) == jump_token):
        raise RuntimeError("Fixed old test includes a jump input")
    write_json(artifacts/"changed_parameters.json",
        dict(tensors=changed, total=sum(x["count"] for x in changed.values()),
             base_sha256=instance.params_sha256, actual_child_sha256=params_sha256(child),
             child_matches_published=params_sha256(child)==example.CHILD_SHA256))
    for path in sorted(patch_dir.iterdir()):
        if path.is_file():
            dest=artifacts/"actual_patch"/path.name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(path,dest)
    for path in sorted(replay_root.rglob("*")):
        if path.is_file() and path.suffix in (".json",".txt"):
            dest=artifacts/"original_replay_records"/path.relative_to(replay_root)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,dest)
    arms=[("base",()),("full",(embedding,weight,bias)),("embedding_only",(embedding,)),
          ("head_only",(weight,bias)),("embedding_weight_original_bias",(embedding,weight))]
    predictions,reports,parameter_hashes={},{},{}
    for name,applied in arms:
        params=dict(instance.params)
        for tensor in applied:
            params[tensor]=child[tensor]
        parameter_hashes[name]=params_sha256(params)
        before=clock()
        predictions[name],reports[name]={},{}
        for part,arrays in (("new",new),("old",old)):
            pred=predict(instance.forward,params,arrays["x"],example.K.EVALUATION_BATCH)
            target=np.asarray(arrays["y"])
            if pred.shape!=target.shape:
                raise RuntimeError("Prediction shape differs")
            pred=pred.astype(np.int64,copy=True)
            pred[target==example.K.IGNORE]=example.K.IGNORE
            predictions[name][part]=pred
            right=np.all((target==example.K.IGNORE)|(pred==target),axis=1)
            reports[name][part]=dict(rows=len(target),correct=int(right.sum()),incorrect=int((~right).sum()))
        after=clock()
        reports[name]["cost"]=dict(parent_cpu_ns=after[0]-before[0],wall_ns=after[1]-before[1],
            child_cpu_seconds=after[2]-before[2],timing_comparison=False)
        with (artifacts/(name+"_predictions.npz")).open("xb") as stream:
            np.savez_compressed(stream,**predictions[name])
        write_json(artifacts/(name+"_readout.json"),reports[name])
        print(json.dumps({"diagnostic":name,"readout":reports[name]}),flush=True)
    inputs={part+"_"+key:np.asarray(arrays[key]) for part,arrays in (("new",new),("old",old))
            for key in ("x","y","idx")}
    with (artifacts/"diagnostic_inputs.npz").open("xb") as stream:
        np.savez_compressed(stream,**inputs)
    reports["identities"]=parameter_hashes
    for part in ("new","old"):
        expected=summary[part]
        denominator=reports["base"][part]["rows"]
        for arm,column in (("base","em_base"),("full","em_child")):
            if abs(reports[arm][part]["correct"]/denominator-expected[column])>1e-12:
                raise RuntimeError("Independent predictions disagree with upstream summary")
    write_json(artifacts/"component_diagnostics.json",reports)
    before=clock()
    other=np.asarray([j for j in range(len(classes)) if j!=jump_class],dtype=np.int64)
    certificate=dict(rows=len(old["x"]),labeled_positions=0,unaffected_logit_differences=0,
        predicted_child_mismatches=0,base_prediction_changes=0,new_head_ties=0,jump_class=jump_class,
        scope="Recorded old test rows only; not all reachable commands")
    fields={name:[] for name in ("old_winner","new_jump_logit","best_other_logit","best_other_class",
                                 "actual_child_winner","labeled_mask")}
    for start in range(0,len(old["x"]),128):
        x=np.asarray(old["x"])[start:start+128]
        y=np.asarray(old["y"])[start:start+128]
        a=np.asarray(instance.forward(instance.params,x))
        b=np.asarray(instance.forward(child,x))
        if a.shape!=b.shape or a.shape[:-1]!=y.shape:
            raise RuntimeError("Unexpected full forward shape")
        mask=y!=example.K.IGNORE
        certificate["labeled_positions"]+=int(mask.sum())
        certificate["unaffected_logit_differences"]+=int(np.count_nonzero((a[...,other]!=b[...,other])[mask]))
        local=a[...,other].argmax(axis=-1)
        best=other[local]
        maximum=np.take_along_axis(a[...,other],local[...,None],axis=-1)[...,0]
        jump=b[...,jump_class]
        take=(jump>maximum)|((jump==maximum)&(jump_class<best))
        predicted=np.where(take,jump_class,best)
        actual=b.argmax(axis=-1)
        old_winner=a.argmax(axis=-1)
        certificate["predicted_child_mismatches"]+=int(np.count_nonzero((predicted!=actual)&mask))
        certificate["base_prediction_changes"]+=int(np.count_nonzero((old_winner!=actual)&mask))
        certificate["new_head_ties"]+=int(np.count_nonzero((jump==maximum)&mask))
        for key,value in (("old_winner",old_winner),("new_jump_logit",jump),("best_other_logit",maximum),
                          ("best_other_class",best),("actual_child_winner",actual),("labeled_mask",mask)):
            fields[key].append(value)
    after=clock()
    certificate["parent_cpu_ns"],certificate["wall_ns"]=after[0]-before[0],after[1]-before[1]
    with (artifacts/"retention_margins.npz").open("xb") as stream:
        np.savez_compressed(stream,**{key:np.concatenate(value) for key,value in fields.items()})
    write_json(artifacts/"retention_condition.json",certificate)
    if certificate["unaffected_logit_differences"] or certificate["predicted_child_mismatches"]:
        raise RuntimeError("Finite-row output condition was not exact in this environment")
    inventory={str(path.relative_to(args.output)):dict(bytes=path.stat().st_size,sha256=digest(path))
               for path in sorted((args.output/"upstream/downloads").rglob("*")) if path.is_file()}
    write_json(artifacts/"public_input_inventory.json",inventory)
    after=clock()
    write_json(artifacts/"complete.json",dict(complete=True,paper_match=summary["matches_paper"],
        actual_program_executions=1,diagnostic_arms=len(arms),phases=PHASES,
        parent_cpu_ns_before_final_write=after[0]-began[0],wall_ns_before_final_write=after[1]-began[1],
        child_cpu_seconds=after[2]-began[2],performance_comparison=False,
        note="Repeated public test reads are not additional independent samples."))
    if not summary["matches_paper"]:
        raise RuntimeError("Published result did not reproduce; mismatch retained")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--prepared-downloads",type=Path,default=None)
    main(parser.parse_args())
