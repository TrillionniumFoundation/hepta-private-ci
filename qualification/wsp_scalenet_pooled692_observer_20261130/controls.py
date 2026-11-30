"""Manufactured CPU qualification; no real checkpoint/data and no CUDA calls."""
import hashlib
import json
import sys
import torch
import numpy as np
import feature_cache as cache
from pooled_observer import PooledReturnObserver, identity

COUNTS=dict(manufactured_source_calls=0,manufactured_source_rows=0,
            manufactured_forward_attempts=0,manufactured_forward_rows_attempted=0)
def inc(name,n=1):COUNTS[name]+=n
class Toy(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("proj",(torch.arange(692*64,dtype=torch.float32).reshape(692,64)%17-8)/128)
        self.register_buffer("center",torch.arange(3*64,dtype=torch.float32).reshape(3,64)/2048)
        self.head=torch.nn.ModuleList(torch.nn.Linear(64,16,bias=False) for _ in range(3))
        with torch.no_grad():
            for j,h in enumerate(self.head):
                h.weight.copy_((torch.arange(1024,dtype=torch.float32).reshape(16,64)%23-11+j)/256)
        self.eval()
    def feat(self,j,idx):
        inc("manufactured_source_calls");inc("manufactured_source_rows",len(idx))
        ids=torch.from_numpy(idx.copy()).to(torch.float32)
        w=(ids[:,None]*3+torch.arange(692,dtype=torch.float32)[None,:]+j)/4096
        return w@self.proj
    def forward(self,j,idx):
        inc("manufactured_forward_attempts");inc("manufactured_forward_rows_attempted",len(idx))
        return torch.nn.functional.normalize(self.head[j](self.feat(j,idx)-self.center[j]),dim=1,eps=1e-7)
def collect(net,sets,use_head):
    return [torch.cat([(net(j,k[a:a+32]) if use_head else net.feat(j,k[a:a+32]))
                      for a in range(0,len(k),32)]) for j,k in enumerate(sets)]
def state(net):
    return {k:hashlib.sha256(v.detach().contiguous().numpy().tobytes()).hexdigest()
            for k,v in net.state_dict().items()}
def same(a,b):
    return a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes()
def refuse(fn,phrase):
    try:fn()
    except ValueError as e:
        assert phrase in str(e),(phrase,str(e))
        return str(e)
    raise AssertionError("missing required refusal")
def run():
    torch.set_num_threads(1)
    sets=[np.arange(33,dtype="<i8"),np.arange(40,74,dtype="<i8"),np.arange(90,125,dtype="<i8")]
    net=Toy()
    before=state(net);rng=torch.get_rng_state().clone()
    with torch.no_grad():
        plain=collect(net,sets,True)
        work={};cache_work={};prefix=[];sink=[]
        with PooledReturnObserver(net,Toy.feat,sets,work=work,
                emit=lambda row,w:sink.append((row,dict(w)))) as observer:
            result=cache.cache_and_replay(net,sets,collect,work=cache_work,prefix=prefix,
                                         emit=lambda row,w:None,budget=lambda:None)
        assert work["complete"] and work["profile_restored"] and work["profile_was_expected_at_exit"]
        assert work["source_calls_attempted"]==work["source_return_events"]==6
        assert work["pooled_records_completed"]==work["sink_calls_completed"]==6
        assert work["pooled_rows_completed"]==102 and work["source_calls_unresolved"]==0
        assert cache_work["feature_calls_completed"]==6 and cache_work["replay_head_calls_completed"]==6
        for row in observer.records:
            j,start,end=row["view"],row["row_start"],row["row_end"]
            ids=torch.from_numpy(sets[j][start:end].copy()).to(torch.float32)
            wanted=((ids[:,None]*3+torch.arange(692,dtype=torch.float32)[None,:]+j)/4096).numpy()
            assert same(row["pooled"],wanted)
            assert same(row["original_feat_return"],result["features"][j][start:end])
            assert not row["pooled"].flags.writeable and not row["original_feat_return"].flags.writeable
            assert identity(row["indices"])==row["index_pin"]
            assert identity(row["pooled"])==row["pooled_pin"]
        for j in range(3):assert same(plain[j].numpy(),result["embeddings"][j])
        assert sys.getprofile() is None and "feat" not in vars(net)
        assert state(net)==before and torch.equal(rng,torch.get_rng_state())
        normal=dict(observer=work,cache=cache_work,records=6,arrays_and_plain_embeddings_equal=True)
        # A sink can fail after a complete original return: retain prefix/counts, restore both hooks.
        fail_work={};fail_cache={};fail_prefix=[];attempts=[]
        def fail_sink(row,w):
            attempts.append(row)
            if len(attempts)==2:raise RuntimeError("manufactured sink failure")
        try:
            with PooledReturnObserver(net,Toy.feat,sets,work=fail_work,emit=fail_sink) as failed:
                cache.cache_and_replay(net,sets,collect,work=fail_cache,prefix=fail_prefix,
                                       emit=lambda row,w:None,budget=lambda:None)
        except RuntimeError as e:assert str(e)=="manufactured sink failure"
        else:raise AssertionError("missing sink failure")
        assert fail_work["source_calls_attempted"]==fail_work["source_return_events"]==2
        assert fail_work["pooled_records_completed"]==2 and fail_work["sink_calls_completed"]==1
        assert fail_work["sink_calls_unresolved"]==1 and not fail_work["complete"]
        assert fail_work["profile_restored"] and sys.getprofile() is None and "feat" not in vars(net)
        assert len(failed.records)==2 and same(failed.records[0]["pooled"],observer.records[0]["pooled"])
        assert state(net)==before and torch.equal(rng,torch.get_rng_state())
        failure=dict(observer=fail_work,cache=fail_cache,retained_records=2,full_restoration=True)
        # Exact ordered index binding is checked at call entry, before executing the body.
        bad_work={};baseline_calls=COUNTS["manufactured_source_calls"]
        try:
            with PooledReturnObserver(net,Toy.feat,sets,work=bad_work,emit=lambda row,w:None):
                net.feat(0,np.arange(1,33,dtype="<i8"))
        except ValueError as e:assert "index identity" in str(e)
        else:raise AssertionError("wrong indices accepted")
        assert COUNTS["manufactured_source_calls"]==baseline_calls and sys.getprofile() is None
        foreign=lambda frame,event,arg:None
        sys.setprofile(foreign)
        try:
            err=refuse(lambda:PooledReturnObserver(net,Toy.feat,sets,work={},emit=lambda r,w:None).__enter__(),
                       "existing profiler")
            assert sys.getprofile() is foreign
        finally:sys.setprofile(None)
        def foreign_feat(self,j,idx):return None
        mismatch=refuse(lambda:PooledReturnObserver(net,foreign_feat,sets,work={},emit=lambda r,w:None),
                        "method identity")
        assert state(net)==before and torch.equal(rng,torch.get_rng_state())
        refusal=dict(wrong_index_before_body=True,foreign_profile_unchanged=True,
                     foreign_function_rejected=True,errors=[err,mismatch],wrong_index_work=bad_work)
    return dict(schema="hepta.scalenet.pooled692.observer.manufactured.v1",status="PASS",
        runtime=dict(python=sys.version,torch=str(torch.__version__),numpy=np.__version__,threads=torch.get_num_threads(),device="cpu"),
        groups={"source_return_and_cached_replay":normal,"partial_sink_failure":failure,
                "identity_and_profiler_refusals":refusal},work=COUNTS,
        actual_checkpoint_inputs=0,actual_dataset_rows=0,actual_encoder_calls=0,CUDA_device_work=0,
        optimizer_updates=0,gradient_calls=0,manufactured_CPU_only=True,
        caveat="Toy source and synchronous in-memory sinks; no actual source/profile/GPU or durability qualification.")
if __name__=="__main__":
    result=run()
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False))
