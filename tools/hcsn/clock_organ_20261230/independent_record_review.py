"""Audit existing records and reconstruct existing inputs; no model import/forward."""
import argparse
from collections import Counter, defaultdict
import hashlib, itertools, json, platform, sys
from pathlib import Path
import numpy as np
PIN="8085f98a61193c461fbe61a5786c77d794d374f8"
ARTIFACT_PIN="7df9370e0c632f2ddf4288cd02ab5cccf7231c2b"
METHODS=set("hcsn_fast hcsn_slow hcsn_mix hcsn_equal ewma_fast ewma_slow ewma_mix ewma_equal uniform unknown_bayes last majority".split())
TRANSITIONS={"fast_to_slow":("hcsn_fast","hcsn_slow"),"fast_to_mix":("hcsn_fast","hcsn_mix"),"equal_to_mix":("hcsn_equal","hcsn_mix"),"ewma_mix_to_hcsn_mix":("ewma_mix","hcsn_mix")}
NPZ={"fast":"2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187","slow":"7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316"}
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return sha(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def array_hash(v):
 a=np.ascontiguousarray(v,dtype="<f8")
 return sha(json.dumps(dict(shape=list(a.shape),dtype="<f8"),sort_keys=True).encode()+a.tobytes())
def digest(meta,arrays):
 h=hashlib.sha256(json.dumps(meta,sort_keys=True,allow_nan=False).encode())
 for name in sorted(arrays):
  a=np.ascontiguousarray(arrays[name]);h.update(name.encode()+str((a.shape,a.dtype.str)).encode()+a.tobytes())
 return h.hexdigest()
def sign(v):return 1 if v>0 else -1
def close(a,b,tol=2e-14):assert np.allclose(a,b,rtol=0,atol=tol),(a,b)
def softmax(v):
 a=np.exp(v);return a/a.sum()
def scenarios():
 s=[dict(kind="stationary",p=p,hazard=h,n=n) for p,h,n in itertools.product((.65,.8,.95),(0.,.03125,.125),(32,96))]
 for kind in ("forced_switch","hazard_shift","reliability_shift"):
  for n in (32,96):s.append(dict(kind=kind,n=n,p=.95 if kind=="reliability_shift" else .8,hazard=.03125 if kind=="reliability_shift" else 0.))
 return [dict(v,index=i,name=f"s{i:02d}") for i,v in enumerate(s)]
def reconstruct(s,pair):
 n=s["n"];seed=881000+1000*s["index"]+pair;rng=np.random.Generator(np.random.PCG64(seed))
 flips=rng.random(n);correctness=rng.random(n);noise=rng.uniform(-1,1,(n,31));truth=np.ones(n,dtype=np.int8)
 for t in range(1,n):
  h=.25 if s["kind"]=="hazard_shift" and t>=n//2 else s["hazard"]
  flip=(t==3*n//4) if s["kind"]=="forced_switch" else flips[t]<h
  truth[t]=-truth[t-1] if flip else truth[t-1]
 p=np.full(n,s["p"])
 if s["kind"]=="reliability_shift":p[n//2:]=.6
 obs=truth*np.where(correctness<p,1,-1);out=[]
 for mirror in (1,-1):
  x=np.zeros((n+1,32),dtype="<f8");x[:-1,0]=obs*mirror;x[:-1,1:]=noise;out.append((mirror,truth*mirror,x))
 return seed,array_hash(noise),out

def execution(prefix,complete):
 raw=Path(str(prefix)+".execution.jsonl").read_bytes();lines=raw.splitlines();start=json.loads(lines[0])
 assert start["event"]=="started" and start["protocol_commit"]==PIN
 r=dict(sha256=sha(raw),bytes=len(raw),starts=start,ends_with_newline=raw.endswith(b"\n"))
 try:end=json.loads(lines[-1])
 except json.JSONDecodeError as e:
  assert not complete;r.update(complete_finished_receipt=False,parse_error=str(e),last_line_bytes=len(lines[-1]))
 else:
  assert complete and end["event"]=="finished" and end["exit_code"]==0
  assert end["source_and_artifact_sha256_after"]==start["source_and_artifact_sha256_before"]
  r.update(complete_finished_receipt=True,ends=end)
 r["logs"]={}
 for name in ("stdout","stderr"):
  b=Path(str(prefix)+"."+name+".log").read_bytes();r["logs"][name]=dict(bytes=len(b),sha256=sha(b),text=b.decode())
 if complete:assert not r["logs"]["stderr"]["text"]
 else:assert "OSError: [Errno 28] No space left on device" in r["logs"]["stderr"]["text"]
 return r

def audit(module,directory,failed,exec_prefix,fail_prefix):
 repo=module.parents[2];raw=(directory/"QUALIFICATION.json").read_bytes();q=json.loads(raw)
 assert q["protocol_commit"]==PIN and q["artifact_commit"]==ARTIFACT_PIN and q["artifact_sha256"]==NPZ
 done=execution(exec_prefix,True);failure=execution(fail_prefix,False)
 manifest=done["starts"]["source_and_artifact_sha256_before"]
 assert len(manifest)==17 and manifest==failure["starts"]["source_and_artifact_sha256_before"]
 for name,value in manifest.items():assert sha((repo/name).read_bytes())==value,name
 for name,value in q["source_sha256"].items():assert manifest[name]==value
 paths=[repo/"tools/hcsn"/p for p in ("leased_stem_20261230/model.py","theta_memory_20261229/memory.py","direct_stem_20261227/upstream/config.py","leased_stem_20261230/hia_kernel.py","leased_stem_20261230/affine_step.hepta")]
 assert q["runtime"]["numpy"]==np.__version__ and q["runtime"]["machine"]==platform.machine()
 runtime=digest(dict(numpy=np.__version__,arithmetic="float64",machine=platform.machine(),byteorder=sys.byteorder),{str(i):np.frombuffer(p.read_bytes(),dtype="u1") for i,p in enumerate(paths)})
 models={};payloads={}
 for name,value in NPZ.items():
  path=module.parent/"evidence_cell_20261230/results"/("evidence_"+name+".npz");assert sha(path.read_bytes())==value
  with np.load(path,allow_pickle=False) as z:
   meta=json.loads(z["metadata"].tobytes());arrays={k:z[k] for k in z.files if k!="metadata"}
  assert meta["runtime"]==runtime and not meta["exact_receipt"] and meta["backend"]=="numpy"
  core=digest({k:meta[k] for k in ("schema","config","runtime","encoder","backend","exact_receipt")},{k:v for k,v in arrays.items() if k!="readout"})
  identity=digest(dict(core=core,contract=meta["contract"]),{"readout":arrays["readout"]})
  assert core==meta["core_id"] and identity==meta["identity"]
  models[name]=dict(model_id=identity,core_id=core,runtime_id=runtime);payloads[name]=(meta,arrays)
 assert models==q["models"] and models["fast"]["core_id"]!=models["slow"]["core_id"]
 assert q["scenarios"]==scenarios()
 fm={v["path"]:v for v in q["episode_files"]};pm={(v["scenario"],v["pair"]):v for v in q["paired_results"]}
 assert len(fm)==24 and len(pm)==384
 tables=defaultdict(lambda:defaultdict(Counter));changes=defaultdict(lambda:defaultdict(Counter));paired=defaultdict(lambda:defaultdict(Counter))
 asymmetry={name:0. for name in METHODS};dhash=hashlib.sha256();files=[];episodes=events=calls=0;targets=Counter();first=None
 for s in scenarios():
  path=directory/("EPISODES_"+s["name"]+".jsonl");b=path.read_bytes();lines=b.splitlines()
  assert b.endswith(b"\n") and len(lines)==32==fm[path.name]["lines"] and len(b)==fm[path.name]["bytes"] and sha(b)==fm[path.name]["sha256"]
  files.append(dict(path=path.name,sha256=sha(b),bytes=len(b),lines=32))
  for pair in range(16):
   seed,noise,inputs=reconstruct(s,pair);pairrows=[]
   for offset,(mirror,truth,x) in enumerate(inputs):
    row=json.loads(lines[2*pair+offset]);r=row["result"];n=s["n"]
    assert row["scenario"]==s and row["seed"]==seed and row["pair"]==pair and row["mirror"]==mirror
    assert row["observations"]==x[:-1,0].astype(int).tolist() and row["truth_for_evaluation"]==truth.tolist()
    assert row["target_for_evaluation"]==int(truth[-1]) and row["nuisance_hash"]==noise
    assert r["input_hash"]==array_hash(x) and r["models"]==models and r["observations"]==n and len(r["transcript"])==n
    dhash.update(f'{s["name"]}:{pair}:{mirror}:'.encode());dhash.update(x.tobytes())
    for t,item in enumerate(r["transcript"]):
     f,o=item["forecast"],item["observed"]
     assert f["index"]==t and set(f["probabilities"])==METHODS and o["observation"]==int(x[t,0])
     assert f["core_cursors_before"]==dict(fast=t,slow=t) and o["core_cursors_after"]==dict(fast=t+1,slow=t+1)
     assert f["core_ids_before"]=={k:v["core_id"] for k,v in models.items()}
     for pref in ("hcsn","ewma"):
      before=[1/3]*3 if t==0 else r["transcript"][t-1]["observed"][pref+"_weights_after"]
      close(f[pref+"_weights_before"],before,0)
    term=r["terminal"];scores=term["scores"];online=term["online_state"]
    assert set(scores)==METHODS and all(np.isfinite(v) for v in scores.values()) and term["actual_forward_calls"]==2*(n+1)
    assert term["gate_weights_unchanged_by_query"] and online["closed"] is True and online["pending"] is False
    assert online["observations"]==n==online["bayes_observations"] and scores["uniform"]==0
    assert scores["last"]==online["last"]==x[-2,0] and scores["majority"]==online["observation_sum"]==float(x[:-1,0].sum())
    for pref,key in (("hcsn","hcsn_margins"),("ewma","ewma_scalars")):
     v=np.array(online[key]);w=np.array(term[pref+"_weights"]);close(w,softmax(online[pref+"_log_weights"]))
     close(w,r["transcript"][-1]["observed"][pref+"_weights_after"],0)
     close([scores[pref+"_fast"],scores[pref+"_slow"]],v,0);close(scores[pref+"_mix"],w[:2]@v);close(scores[pref+"_equal"],v.sum()/3)
    close(term["bayes_weights"],softmax(online["bayes_log_weights"]));close(term["bayes_log_odds"],online["bayes_log_odds"],0)
    close(scores["unknown_bayes"],np.array(term["bayes_weights"])@np.tanh(np.array(online["bayes_log_odds"])/2))
    for name,st in term["complete_core_states"].items():
     meta,arrays=payloads[name];cfg=json.loads(meta["config"])
     assert st["core_id"]==models[name]["core_id"]==term["core_ids"][name]
     assert st["cursor"]==n+1==term["core_cursors"][name] and st["physical_time"]==n+1==term["physical_times"][name]
     assert st["receipt"]==0 and st["receipt_cursor"]==-1
     for key in ("boundary","ready","memory"):
      a=np.asarray(st[key]);shape=(4,len(arrays["rates"])) if key=="memory" else (cfg["layers"],cfg["width"])
      assert a.shape==shape and np.isfinite(a).all() and (a>=-1e-12).all() and (a<=1+1e-12).all()
    target=row["target_for_evaluation"];correct={k:int(sign(v)==target) for k,v in scores.items()}
    for group in ("all",s["name"],s["kind"],"N_"+str(n)):
     for name in METHODS:tables[group][name].update(episodes=1,observed_events=n,terminal_correct=correct[name],terminal_zero_scores=int(scores[name]==0))
    for label,(old,new) in TRANSITIONS.items():
     a,c=correct[old],correct[new];cat="both_correct" if a and c else "loss" if a else "repair" if c else "both_wrong"
     assert row["terminal_transitions"][label]==cat
     for group in ("all",s["name"]):changes[group][label][cat]+=1
    if first is None:first=(x.copy(),r)
    pairrows.append((row,correct));episodes+=1;events+=n;calls+=term["actual_forward_calls"];targets[target]+=1
   accuracy={name:sum(v[1][name] for v in pairrows)/2 for name in METHODS}
   assert pm[(s["name"],pair)]["mirrors_valid"] and pm[(s["name"],pair)]["terminal_accuracy"]==accuracy
   for name in METHODS:asymmetry[name]=max(asymmetry[name],abs(sum(v[0]["result"]["terminal"]["scores"][name] for v in pairrows)))
   for label,(old,new) in TRANSITIONS.items():
    d=accuracy[new]-accuracy[old];cat="improved" if d>0 else "worsened" if d<0 else "tied"
    for group in ("all",s["name"],s["kind"],"N_"+str(s["n"])):paired[group][label][cat]+=1
 assert episodes==768==q["episodes"] and events==49152==q["observed_events"] and calls==99840==q["main_model_forward_calls"]
 assert dhash.hexdigest()==q["dataset_input_sha256"]
 for group,methods in tables.items():
  for name,counts in methods.items():
   for key,v in counts.items():assert q["tables"][group][name][key]==v,(group,name,key)
   close(q["tables"][group][name]["terminal_accuracy"],counts["terminal_correct"]/counts["episodes"],0)
 assert json.loads(json.dumps(changes))==q["terminal_loss_repair"]
 cp=directory/q["cold_consumer"]["receipt_file"];cb=cp.read_bytes();cold=json.loads(cb);ip=directory/q["cold_consumer"]["input_file"]
 assert sha(cb)==q["cold_consumer"]["receipt_sha256"] and sha(ip.read_bytes())==q["cold_consumer"]["input_sha256"]
 assert np.array_equal(np.load(ip,allow_pickle=False),first[0]) and cold["source_sha256"]==q["source_sha256"] and cold["result"]==first[1]
 assert canonical(first[1])==cold["result_sha256"]==q["cold_consumer"]["expected_result_sha256"]==q["cold_consumer"]["actual_result_sha256"]
 assert q["cold_consumer"]["exit_code"]==0 and not q["cold_consumer"]["stderr"] and cold["result"]["terminal"]["actual_forward_calls"]==66==q["cold_model_forward_calls"]
 assert q["all_model_forward_calls"]==99906
 prefixes=[];failed_rows=logged_calls=0;fragment=None
 for path in sorted(failed.glob("EPISODES_s*.jsonl")):
  b=path.read_bytes();replacement=(directory/path.name).read_bytes();assert replacement.startswith(b),path.name
  count=0
  for line in b.splitlines():
   try:row=json.loads(line)
   except json.JSONDecodeError:
    assert fragment is None;fragment=dict(path=path.name,row_index=count,bytes=len(line))
    token=b'"terminal":';i=line.find(token)
    if i>=0:
     try:terminal,used=json.JSONDecoder().raw_decode(line[i+len(token):].decode())
     except json.JSONDecodeError:pass
     else:fragment["complete_terminal_fragment"]=terminal
   else:
    assert fragment is None;count+=1;failed_rows+=1;logged_calls+=row["result"]["terminal"]["actual_forward_calls"]
  prefixes.append(dict(path=path.name,bytes=len(b),sha256=sha(b),valid_rows=count,full_file_identical=b==replacement,byte_prefix_identical=True))
 assert fragment is not None and not (failed/"QUALIFICATION.json").exists()
 partial_calls=fragment.get("complete_terminal_fragment",{}).get("actual_forward_calls",0)
 return dict(schema="hepta.clock-organ.independent-record-review.v1",protocol_commit=PIN,script_sha256=sha(Path(__file__).read_bytes()),qualification_sha256=sha(raw),
  scope="Existing records and reconstruction of prior 384 seeds only; no model imports, forwards, optimization or new samples.",
  actual_new_model_forward_calls=0,new_evaluation_episodes=0,optimizer_steps=0,reconstructed_existing_seed_pairs=384,episode_records_read=episodes,
  dataset_input_sha256=dhash.hexdigest(),runtime_id=runtime,models=models,manifest=manifest,completed_execution=done,failed_execution=failure,
  episode_files=files,terminal_tables=tables,terminal_loss_repair=changes,paired_terminal_changes=paired,maximum_mirror_score_sum=asymmetry,terminal_target_counts=dict(targets),
  completed_main_model_forward_calls=calls,completed_cold_model_forward_calls=66,completed_panel_model_forward_calls=99906,
  cold=dict(all_result_fields_exactly_equal=True,complete_core_states_exactly_equal=True,complete_online_state_exactly_equal=True,from_initial_state_only=True,
   input_sha256=sha(ip.read_bytes()),receipt_sha256=sha(cb),canonical_result_sha256=canonical(first[1])),
  failed_prefixes=prefixes,failed_complete_episode_rows=failed_rows,failed_complete_row_forward_calls=logged_calls,failed_partial_row=fragment,
  failed_partial_row_receipted_forward_calls=partial_calls,failed_receipted_forward_lower_bound=logged_calls+partial_calls,
  failure_count_limit="No complete final counter. A further buffered but unsaved episode is possible; do not claim an exact total from prefixes.",
  limitations=["Probability losses/Brier/calibration/regret are independently reviewed by the mathematics reviewer.","Cold replay is from initial state, not midstream restore; no HIA gate or persistent parameter edit.","The failed finished JSON line is truncated, not a valid complete exit receipt."])

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__)
 for name in ("directory","failed-directory","execution-prefix","failure-prefix","output"):p.add_argument("--"+name,type=Path,required=True)
 a=p.parse_args();r=audit(Path(__file__).resolve().parent,a.directory,a.failed_directory,a.execution_prefix,a.failure_prefix)
 with a.output.open("x") as f:json.dump(r,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
 print(json.dumps(dict(output=str(a.output),sha256=sha(a.output.read_bytes()),episodes=r["episode_records_read"],new_forward_calls=0)))
