"""One synthetic qplus-failure sequencing test; math callbacks are mocked."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

BATCHES=939

def need(ok,name):
    if not bool(ok):raise ValueError(name)

def pin(path):
    raw=path.read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def main():
    start=time.perf_counter_ns()
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("source","output","cache"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--freeze-sha256",required=True);p.add_argument("--self-sha256",required=True)
    a=p.parse_args();own=pin(Path(__file__).resolve())
    need(own["sha256"]==a.self_sha256,"self_pin")
    need(sys.flags.isolated==sys.flags.dont_write_bytecode==1 and sys.flags.optimize==0
         and sys.flags.no_site==0 and __debug__,"flags")
    need(sys._xoptions.get("pycache_prefix")==str(a.cache),"cache_argument")
    for q in (a.output,a.cache):
        need(q.is_absolute() and q.resolve(strict=False)==q and not q.exists()
             and q!=a.source and q not in a.source.parents and a.source not in q.parents,"fresh_separate_paths")
    need(a.output!=a.cache and a.output not in a.cache.parents and a.cache not in a.output.parents
         and a.source.resolve(strict=True)==a.source,"source_and_outputs")
    fpin=pin(a.source/"SOURCE_FREEZE.json");need(fpin["sha256"]==a.freeze_sha256,"science_freeze")
    freeze=json.loads((a.source/"SOURCE_FREEZE.json").read_bytes())
    def sources():return {str(q.relative_to(a.source)):pin(q) for q in a.source.rglob("*") if q.is_file()}
    before=sources()
    need(not any(q.is_symlink() for q in a.source.rglob("*"))
         and before==freeze["files"]|{"SOURCE_FREEZE.json":fpin},"closed_source")
    bindings=json.loads((a.source/"INPUT_BINDINGS.json").read_bytes())
    need(list(sys.version_info[:3])==[3,14,4]
         and pin(Path(sys.executable).resolve())==bindings["runtime"]["identities"]["python"],"python")
    sys.path[:0]=[str(a.source),str(a.source/"references")]
    import numpy as np
    import fractions
    import path_score as score
    from local_io import Ledger
    from eval_evidence import save_arrays,save,inventory
    def runtime():return dict(python=pin(Path(sys.executable).resolve()),
        numpy_entry=pin(Path(np.__file__).resolve()),fractions=pin(Path(fractions.__file__).resolve()))
    runtime_before=runtime()
    need(np.__version__=="2.3.5" and runtime_before==bindings["runtime"]["identities"],"runtime")
    a.output.mkdir();a.cache.mkdir();folder=a.output/"synthetic_batches";folder.mkdir()
    book=Ledger((start,time.process_time_ns()),(0,0));book.failures=[];book.qplus_failure=None;book.q_active_node=None
    names=("terminal_quality","pstar_input","pstar_reconstruct","compile_input","metrics")
    original={n:getattr(score,n) for n in names};calls=dict(qplus=0,metrics=0,persisted_Pstar=0,persisted_batch=0)
    current=dict(ordinal=None,persisted=False);records=[]
    def checkpoint():
        if time.perf_counter_ns()-start>60*1000000000:raise TimeoutError("regression_deadline")
    def quality(data,target,label):
        z=np.zeros((len(label),320),dtype=np.float64);return z,z.copy(),z.copy()
    def pstar(*unused):
        m=np.zeros(320,dtype=np.float64);m[0]=1
        return m,m>0,dict(mocked_math=True)
    def metrics(mass,*unused):
        calls["metrics"]+=1;return np.tile(np.arange(1,7,dtype=np.float64),(len(mass),1))
    def fault(*unused):
        calls["qplus"]+=1
        need(current["persisted"] and (folder/("PSTAR_"+str(current["ordinal"]).zfill(5)+".npz")).is_file(),
             "actual_Pstar_durable_before_fault")
        book.q_active_node=dict(synthetic_injection=True)
        raise ValueError("injected_single_qplus_failure")
    def writer(path,arrays):
        result=save_arrays(path,arrays)
        if path.name.startswith("PSTAR_"):
            calls["persisted_Pstar"]+=1;current["persisted"]=True
        else:calls["persisted_batch"]+=1
        return result
    try:
        score.terminal_quality=quality;score.pstar_input=lambda *unused:None
        score.pstar_reconstruct=pstar;score.compile_input=fault;score.metrics=metrics
        for i in range(BATCHES):
            checkpoint();current.update(ordinal=i,persisted=False)
            score.batch({"id":np.asarray([-i-1],dtype=np.int64)},np.zeros((1,64)),np.zeros(1,dtype=np.int64),
                7103,i,[{"q_valid":True},{"q_valid":False}],folder,records.append,writer,book,checkpoint)
    finally:
        for n,v in original.items():setattr(score,n,v)
    checks=dict(one_injected_call=calls["qplus"]==1,
        first_fault_retained=book.qplus_failure["message"]=="injected_single_qplus_failure",
        one_failure_event=book.counts["qplus_failure_events"]==1,
        all_Pstar_files=calls["persisted_Pstar"]==BATCHES,
        all_batch_files=calls["persisted_batch"]==BATCHES,all_Pstar_metric_calls=calls["metrics"]==2*BATCHES,
        all_audit_rows=len(records)==2*BATCHES,
        no_qplus_metrics=all(r["metric_values"]["qplus"] is None for r in records),
        Pstar_audits_retained=all(r["metric_values"]["Pstar"] is not None and r["Pstar_persisted_before_qplus"] for r in records))
    persisted=masks=attempts=sentinels=True;reads=0
    for i in range(BATCHES):
        checkpoint()
        with np.load(folder/("PSTAR_"+str(i).zfill(5)+".npz"),allow_pickle=False) as d:
            reads+=1;persisted &= bool(d["valid"].all()) and np.array_equal(d["values"],np.tile(np.arange(1,7),(2,1,1)))
            masks &= d["old_q_available"].tolist()==[[True],[False]]
        with np.load(folder/("BATCH_"+str(i).zfill(5)+".npz"),allow_pickle=False) as d:
            reads+=1;persisted &= bool(d["new_valid"][:,0].all()) and not bool(d["new_valid"][:,1].any())
            attempts &= d["qplus_attempted_input"].tolist()==[i==0]
            sentinels &= all(bool((d[n+"_new_counts"]==-1).all()) for n in score.NAMES)
    checks.update(actual_Pstar_files_valid=persisted,old_masks_unchanged=masks,
                  only_first_attempt=attempts,uncompiled_sentinels=sentinels)
    values=np.ones((3,2,2,10000,6));valid=np.ones((3,2,2,10000),dtype=np.bool_)
    tables=score.build(values,valid,np.zeros(10000,dtype=np.int64),qplus_profile_complete=False)
    checks["no_failed_profile_group_means"]=all(not r["complete"] and r["means"] is None for r in tables["groups"] if r["law"]=="qplus")
    checks["no_failed_profile_pair_means"]=all(not r["complete"] and r["edited_minus_baseline"] is None for r in tables["pairs"] if r["law"]=="qplus")
    need(all(checks.values()),"failure_contract")
    with gzip.open(a.output/"SYNTHETIC_AUDIT.jsonl.gz","wt",encoding="utf-8") as stream:
        for r in records:stream.write(json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
    after=sources();runtime_after=runtime()
    need(after==before and runtime_after==runtime_before and pin(Path(__file__).resolve())==own
         and not any(a.cache.iterdir()),"final_identity");checkpoint()
    save(a.output/"RESULT.json",dict(schema="hepta.mnist.positive-full-path.failure-test.v1",passed=True,
        cases=1,checks=checks,calls=calls,synthetic_batches=BATCHES,synthetic_npz_reads=reads,
        first_injected_failure=book.qplus_failure,source_before=before,source_after=after,
        runtime_before=runtime_before,runtime_after=runtime_after,original_MNIST_arrays_read=0,
        original_component_calls=0,real_normalization_path_scoring_calls=0,model_calls=0,rng_calls=0,
        scope="Actual batch latch, durable files and masks; math mocked. Not an MNIST/scientific result."))
    save(a.output/"MANIFEST.json",dict(complete=True,excludes=["MANIFEST.json"],members=inventory(a.output)))
    checkpoint();print(json.dumps(dict(passed=True,cases=1,checks=len(checks),synthetic_batches=BATCHES)))
    return 0

if __name__=="__main__":raise SystemExit(main())
