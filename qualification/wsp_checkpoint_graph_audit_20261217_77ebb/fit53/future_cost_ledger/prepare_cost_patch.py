"""Build a metadata-only future-source patch without changing frozen inputs."""
from pathlib import Path
import argparse,difflib,hashlib,json
BASE_SHA="216eb7c6b3db086ac328823103dc96f594900d2919d7ddebf17168e80cb29964"
def sha(b): return hashlib.sha256(b).hexdigest()
def replace_once(text,old,new):
    if text.count(old)!=1: raise ValueError("expected one pinned source anchor")
    return text.replace(old,new,1)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    raw=args.source.read_bytes()
    if sha(raw)!=BASE_SHA: raise ValueError("frozen base source SHA mismatch")
    text=raw.decode()
    anchor='        self.ctx,self.Actor,self.planning,self.law_graph,self.generator_raw=load_context(np,ROOT/"original_sources",self.pins,self.cost)\n'
    text=replace_once(text,anchor,anchor+
        '        self.source_context_timing=dict(cpu_seconds=time.process_time()-self.cpu,wall_seconds=time.perf_counter()-self.wall)\n')
    anchor='        self.counter=dict(full_actor_predict_calls=0,representation_feature_calls=0,complete_states_enumerated=0,worlds_prepared=0)\n'
    addition='''        self.initialization_timing=dict(cpu_seconds=time.process_time()-self.cpu,wall_seconds=time.perf_counter()-self.wall)
        self.preparation_ledger=[]

    def cost_ledger(self):
        """Snapshot completed shared work; timings are nested, not additive."""
        return dict(schema="hepta-fit53-cost-ledger-v1",
            source_context_counters=dict(self.cost),
            source_context_timing=dict(self.source_context_timing),
            initialization_timing=dict(self.initialization_timing),
            world_preparation=[dict(row) for row in self.preparation_ledger],
            scope=dict(
                process_totals="Existing total_cpu_seconds/total_wall_seconds start after protocol, parent and source-pin reads and before load_context. They exclude imports, wrapper startup and outer archive creation.",
                source_context="One original load_context call. Its timing and counters are included in initialization and process totals.",
                initialization="From the process timer origin through context/Actor/law/catalogue setup; included in process totals.",
                world_preparation="Enumeration, both law graphs, optional training features/targets, and input serialization. The timer ends before preparation-ledger serialization itself; all are included in process totals.",
                scoring="Per-world score timers include all supplied models and both law recurrences; score timers exclude world preparation.",
                shared_work="Context, graphs, features and probes are shared across candidate families and must not be charged once per family.",
                fitting="candidate_fitting.json reports fit-section timers. Quadratic setup is outside those timers; exact-section eigendecompositions also supply gradient step sizes.",
                budget="Eight validation candidates per family is not equal total wall/CPU/FLOP, LLM or full-model-training budget.",
                additive="Nested timing fields must not be summed. Completed world preparation entries omit preparations that failed before their ledger write."))
'''
    text=replace_once(text,anchor,anchor+addition)
    old='''        world["preparation"]=dict(cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,states=len(states))
        return world
'''
    new='''        world["preparation"]=dict(cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
            states=len(states),features_requested=bool(need_features))
        preparation=dict(phase=phase,index=index,world_id=public["id"],split=row["split"],**world["preparation"])
        self.preparation_ledger.append(preparation)
        save(ROOT/"results"/phase/f"world_{index:02d}_preparation.json",preparation)
        return world
'''
    text=replace_once(text,old,new)
    old='''        out=dict(world_id=w["public"]["id"],split=w["split"],full_states=len(w["states"]),laws=reports,
            cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
'''
    new='''        out=dict(world_id=w["public"]["id"],split=w["split"],full_states=len(w["states"]),laws=reports,
            preparation=dict(w["preparation"]),
            cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
'''
    text=replace_once(text,old,new)
    text=replace_once(text,'            validation_gate=gate,test_entropy_exists=False,cost=self.counter,exact_evaluator_cost=self.count,\n',
        '            validation_gate=gate,test_entropy_exists=False,cost=self.counter,exact_evaluator_cost=self.count,cost_ledger=self.cost_ledger(),\n')
    text=replace_once(text,'            paired_se=float(ds.std(ddof=1)/np.sqrt(len(ds))),per_world=ds.tolist()),cost=self.counter,exact_evaluator_cost=self.count,\n',
        '            paired_se=float(ds.std(ddof=1)/np.sqrt(len(ds))),per_world=ds.tolist()),cost=self.counter,exact_evaluator_cost=self.count,cost_ledger=self.cost_ledger(),\n')
    compile(text,"run_experiment_cost_ledger.py","exec")
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    targets={
        "run_experiment_cost_ledger.py":text.encode(),
        "run_experiment_cost_ledger.patch":"".join(difflib.unified_diff(raw.decode().splitlines(True),text.splitlines(True),fromfile="a/run_experiment.py",tofile="b/run_experiment.py")).encode()
    }
    for name,data in targets.items():
        with (out/name).open("xb") as stream: stream.write(data)
    manifest=dict(schema="fit53-future-cost-ledger-patch-v1",base_source_sha256=BASE_SHA,
        future_source_sha256=sha(targets["run_experiment_cost_ledger.py"]),
        patch_sha256=sha(targets["run_experiment_cost_ledger.patch"]),
        frozen_original_modified=False,old_results_backfilled=False,
        intended_use="Newly frozen future experiments only; never apply to a completed run or reuse an old input manifest.")
    with (out/"PATCH_MANIFEST.json").open("x") as stream: json.dump(manifest,stream,indent=2,sort_keys=True);stream.write("\n")
    if sha(args.source.read_bytes())!=BASE_SHA: raise RuntimeError("frozen source changed unexpectedly")
    print(json.dumps(manifest,sort_keys=True))
if __name__=="__main__":main()

