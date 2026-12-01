#!/usr/bin/env python3
"""Zero-tolerance join of sealed exact world112 reference and original Rust I/O.
No new probability solve, neural forward, optimizer, or policy selection.
"""
import os,sys,json,hashlib,struct,math,gzip,io,zipfile,ast,time,resource,traceback
from pathlib import Path
from fractions import Fraction as Q
ROOT=Path(__file__).parent
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(55,60))
resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
def sha(b):return hashlib.sha256(b).hexdigest()
def js(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def write(n,b):
 with (ROOT/n).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"bytes":len(b),"sha256":sha(b)}
def rat(v):return Q(int(v["n"],0),int(v["d"],0))
def ratio(v):return {"n":hex(v.numerator),"d":hex(v.denominator)}
def fword(x):return struct.pack("<d",float(x))
def eqword(a,b):
 assert math.isfinite(float(a)) and math.isfinite(float(b))
 return fword(a)==fword(b)
def enclosed(x,band):
 assert len(band)==2 and all(math.isfinite(float(v)) for v in band) and band[0]<=band[1]
 return Q.from_float(float(band[0]))<=x<=Q.from_float(float(band[1]))
def sameband(a,b):return len(a)==len(b)==2 and all(eqword(x,y) for x,y in zip(a,b))
class Reader:
 def __init__(self,b):self.b=b;self.i=0
 def take(self,n):
  assert isinstance(n,int) and n>=0 and self.i+n<=len(self.b),"truncated or invalid length"
  x=self.b[self.i:self.i+n];self.i+=n;return x
 def skip(self,n):self.take(n)
 def u32(self):return int.from_bytes(self.take(4),"little",signed=False)
 def u8(self):return self.take(1)[0]
 def f64(self):
  x=struct.unpack("<d",self.take(8))[0];assert math.isfinite(x);return x
 def band(self):
  a,b=self.f64(),self.f64();assert a<=b;return [a,b]
 def end(self):assert self.i==len(self.b),"trailing bytes"
def npy(blob,dtype,shape):
 assert blob[:6]==b"\x93NUMPY" and blob[6:8] in (b"\x01\x00",b"\x02\x00",b"\x03\x00")
 size=2 if blob[6]==1 else 4;hsize=int.from_bytes(blob[8:8+size],"little")
 assert hsize<=65536
 hd=ast.literal_eval(blob[8+size:8+size+hsize].decode("utf-8").strip())
 assert hd["descr"]==dtype and hd["shape"]==shape and hd["fortran_order"] is False
 raw=blob[8+size+hsize:];assert len(raw)==math.prod(shape)*8
 letter={"<f8":"d","<i8":"q"}[dtype]
 if len(shape)==1:return list(struct.unpack("<"+str(shape[0])+letter,raw))
 return [list(x) for x in struct.iter_unpack("<"+str(shape[1])+letter,raw)]
def choose(row,mask):
 legal=[i for i in range(6) if mask[i]]
 assert legal and legal[0]==0 and all(math.isfinite(float(v)) for v in row)
 best=0
 for a in legal[1:]:
  if row[a]>row[best]:best=a
 return best
def check_controls():
 assert enclosed(Q.from_float(.1),[.1,.1])
 assert not enclosed(Q(1,10),[.1,.1])
 assert enclosed(Q(1,10),[math.nextafter(.1,-math.inf),.1])
 assert not enclosed(Q(1,2),[0.,math.nextafter(.5,-math.inf)])
 for b in ([float("nan"),1.],[1.,0.]):
  try:enclosed(Q(0),b)
  except AssertionError:pass
  else:raise AssertionError("nonfinite/inverted band was accepted")
 return {"closed_exact_endpoints":"PASS","decimal_vs_binary64_distinction":"PASS","one_ulp_outside_rejected":"PASS","nonfinite_and_inverted_rejected":"PASS"}

def run():
 protocol_bytes=globals()["_PROTOCOL_CAPTURED"];p=json.loads(protocol_bytes)
 controls=check_controls();captured={}
 for name,pin in p["files"].items():
  b=Path(pin["path"]).read_bytes()
  assert sha(b)==pin["sha256"],"input SHA mismatch: "+name
  if "bytes" in pin:assert len(b)==pin["bytes"]
  captured[name]=b
 model=json.loads(gzip.decompress(captured["exact_model"]))
 graphraw=gzip.decompress(captured["exact_graph"]);assert sha(graphraw)==p["graph_json_sha256"]
 assert sha(gzip.decompress(captured["exact_model"]))==p["model_json_sha256"]
 graph=json.loads(graphraw);n=len(graph["states"]);assert n==415 and graph["initial"]==0
 line=json.loads(captured["lineage"]);prep=json.loads(captured["preparation"]);native=json.loads(captured["native_receipt"])
 assert line["archive_sha256"]==p["original_archive_sha256"] and line["model_sha256"]==p["model_json_sha256"]
 assert line["input_sha256"]==prep["input_sha256"]==sha(captured["native_input"])
 assert prep["binary_sha256"]==p["native_binary_sha256"]
 assert native["returncode"]==0 and native["output_sha256"]==sha(captured["native_output"])
 arms=line["arms"];assert arms==p["arms"] and len(line["worlds"])==128
 wi=line["worlds"][112]
 assert wi["world"]==112 and wi["states"]==n and wi["graph_sha256"]==sha(graphraw) and wi["arrays_sha256"]==sha(captured["exact_arrays"]) and wi["state_order_sha256"]==graph["state_order_sha256"]
 with zipfile.ZipFile(io.BytesIO(captured["exact_arrays"])) as z:
  scores={a:npy(z.read(a+"_scores.npy"),"<f8",(n,6)) for a in arms[:6]}
  actual={a:npy(z.read(a+"_actions.npy"),"<i8",(n,)) for a in ("KEEP","GD128_FULL")}
 cleaned={a:[[v if mask[j] else 0. for j,v in enumerate(row)] for row,mask in zip(scores[a],graph["masks"])] for a in arms[:6]}
 for a in ("KEEP","GD128_FULL"):
  assert [choose(row,mask) for row,mask in zip(scores[a],graph["masks"])]==actual[a]
  assert [choose(row,mask) for row,mask in zip(cleaned[a],graph["masks"])]==actual[a]
 sign=[];teacher=[]
 for i,b in enumerate(actual["KEEP"]):
  act=b
  if b in (4,5) and graph["posterior"][i]!=.5:act=5 if graph["posterior"][i]>.5 else 4
  sign.append([float(j==act) for j in range(6)])
  a=choose(graph["qstar"][i],graph["masks"][i]);teacher.append([float(j==a) for j in range(6)])
 cleaned[arms[6]]=sign;cleaned[arms[7]]=teacher
 # Independently parse INPUT framing, then bind world112 to the original graph/words.
 ri=Reader(captured["native_input"]);assert ri.take(8)==b"HNDPv001"
 nt=ri.u32();assert nt==len(model["core"]["tables"])==12
 row_sums=[]
 for tab in model["core"]["tables"]:
  for row in tab["matrix"]:
   words=[ri.f64() for _ in range(33)]
   assert all(eqword(a,b) for a,b in zip(words,row))
   row_sums.append(sum((Q.from_float(x) for x in words),Q(0)))
 cwords=[ri.f64() for _ in range(4)]
 assert all(eqword(a,b) for a,b in zip(cwords,[x for row in model["confusion"] for x in row]))
 c_sums=[Q.from_float(cwords[0])+Q.from_float(cwords[1]),Q.from_float(cwords[2])+Q.from_float(cwords[3])]
 nw,na=ri.u32(),ri.u32();assert (nw,na)==(128,8)
 input_global_end=ri.i;worldmeta=[];input_slice=None;bound_edges=0;cleaned_zero_slots=0
 for world in range(nw):
  begin=ri.i;nn,root,fail=ri.u32(),ri.u32(),ri.f64()
  assert 1<=nn<=100000 and root<nn and 0<=fail<=1 and nn==line["worlds"][world]["states"]
  counts=[]
  if world==112:assert (nn,root)==(n,graph["initial"]) and eqword(fail,graph["public"]["failure_probability"])
  for i in range(nn):
   tick,mask,m,ell=ri.u32(),ri.u32(),ri.u32(),ri.u32()
   assert tick<=6 and mask<64 and m<=3 and ell<=tick
   bs=[ri.f64() for _ in range(6)];rawp=ri.f64()
   if world==112:
    st=graph["states"][i];hist=st["history"]
    expected=(st["tick"],sum(1<<j for j,v in enumerate(graph["masks"][i]) if v),len(hist),hist[-1]["observation_tick"] if hist else 0)
    assert (tick,mask,m,ell)==expected and eqword(rawp,graph["posterior"][i])
    assert all(eqword(a,b) for a,b in zip(bs,cleaned["KEEP"][i]))
   er=[]
   for a in range(3):
    count=ri.u32();assert count<=3;er.append(count)
    if world==112:assert count==len(graph["edges"][i][a])
    for ei in range(count):
     kind,rawmass,target,fee=ri.u32(),ri.f64(),ri.u32(),ri.f64()
     assert kind<=3 and target<nn and rawmass>0
     if world==112:
      expected_mass,expected_target,expected_fee=graph["edges"][i][a][ei]
      nxt=graph["states"][target]
      if count==1:expected_kind=0;assert nxt["history"]==st["history"] and expected_mass==1.
      elif len(nxt["history"])==len(st["history"])+1:
       assert nxt["history"][:-1]==st["history"] and nxt["history"][-1]["observation_tick"]==tick+1
       expected_kind=2+nxt["history"][-1]["observation"]
      else:
       assert nxt["history"]==st["history"];expected_kind=1
      assert kind==expected_kind and target==expected_target and eqword(rawmass,expected_mass) and eqword(fee,expected_fee)
      bound_edges+=1
   counts.append(er)
  for arm in arms:
   if world==112:
    for i in range(nn):
     row=[ri.f64() for _ in range(6)]
     assert all(eqword(a,b) for a,b in zip(row,cleaned[arm][i]))
     if arm in arms[:6]:cleaned_zero_slots+=sum(not ok for ok in graph["masks"][i])
   else:ri.skip(na*0+nn*6*8)
  end=ri.i
  worldmeta.append({"states":nn,"root":root,"edge_counts":counts,"input_offset":begin,"input_end":end})
  if world==112:input_slice=captured["native_input"][begin:end]
 ri.end();assert bound_edges==466
 # Parse original OUTPUT independently; other worlds are framed, not semantically certified.
 ro=Reader(captured["native_output"]);assert ro.take(8)==b"HNDOv001"
 assert (ro.u32(),ro.u32())==(128,8)
 extrema=[ro.f64() for _ in range(4)]
 assert 0<extrema[0]<=extrema[1] and 0<extrema[2]<=extrema[3]
 assert all(Q.from_float(extrema[0])<=s<=Q.from_float(extrema[1]) for s in row_sums)
 assert all(Q.from_float(extrema[2])<=s<=Q.from_float(extrema[3]) for s in c_sums)
 out112=None;output_slice=None
 for world,meta in enumerate(worldmeta):
  begin=ro.i;nn,root=ro.u32(),ro.u32();assert (nn,root)==(meta["states"],meta["root"])
  ps=[];ed=[]
  for i in range(nn):
   if world==112:ps.append(ro.band())
   else:ro.skip(16)
   e=[]
   for count in meta["edge_counts"][i]:
    assert ro.u32()==count
    if world==112:e.append([ro.band() for _ in range(count)])
    else:ro.skip(16*count)
   if world==112:ed.append(e)
  baseline=[ro.band() for _ in range(nn)] if world==112 else None
  if world!=112:ro.skip(16*nn)
  armvals={};outacts={}
  for arm in arms:
   if world==112:
    aa=[];vv=[]
    for i in range(nn):
     action=ro.u8();assert action==choose(cleaned[arm][i],graph["masks"][i])
     aa.append(action);vv.append([ro.band() for _ in range(5)])
    outacts[arm]=aa;armvals[arm]=vv
   else:ro.skip(81*nn)
  end=ro.i
  if world==112:
   out112={"posterior":ps,"edges":ed,"baseline":baseline,"arms":armvals,"actions":outacts,"output_offset":begin,"output_end":end}
   output_slice=captured["native_output"][begin:end]
 ro.end()
 fixture=json.loads(captured["native_fixture"]);assert len(fixture)==2
 fm={x["arm"]:x for x in fixture};assert set(fm)=={"KEEP","GD128_FULL"}
 json_word_checks=0
 for arm,item in fm.items():
  assert item["world"]==112 and item["graph_sha256"]==sha(graphraw)
  assert len(item["posterior"])==len(item["baseline"])==len(item["state_bands"])==len(item["edge_probability_bands"])==n
  for i in range(n):
   for a,b in ((item["posterior"][i],out112["posterior"][i]),(item["baseline"][i],out112["baseline"][i])):
    assert sameband(a,b);json_word_checks+=2
   assert len(item["state_bands"][i])==5 and len(item["edge_probability_bands"][i])==3
   for k in range(5):
    assert sameband(item["state_bands"][i][k],out112["arms"][arm][i][k]);json_word_checks+=2
   for a in range(3):
    assert len(item["edge_probability_bands"][i][a])==len(out112["edges"][i][a])
    for x,y in zip(item["edge_probability_bands"][i][a],out112["edges"][i][a]):
     assert sameband(x,y);json_word_checks+=2
 result_json=json.loads(captured["native_result"])
 assert result_json["worlds"]==128 and result_json["arms"]==arms and result_json["states"]==sum(m["states"] for m in worldmeta)
 assert all(eqword(v,extrema[k]) for k,v in enumerate(result_json["law_row_extrema"][n] for n in ("T_min_lower","T_max_upper","C_min_lower","C_max_upper")))
 exact_b={v["state"]:v for v in map(json.loads,captured["exact_beliefs"].splitlines())}
 exact_v={v["state"]:v for v in map(json.loads,captured["exact_values"].splitlines())}
 exact_e={}
 for e in map(json.loads,captured["exact_edges"].splitlines()):
  key=(e["state"],e["action"],e["edge_index"]);assert key not in exact_e;exact_e[key]=e
 assert set(exact_b)==set(exact_v)==set(range(n)) and len(exact_e)==466
 P=[rat(exact_b[i]["P_endpoint_positive"]) for i in range(n)]
 VB=[rat(exact_v[i]["KEEP_V"]) for i in range(n)]
 VC=[rat(exact_v[i]["GD128_FULL_V"]) for i in range(n)]
 Delta=[rat(exact_v[i]["Delta"]) for i in range(n)]
 assert all(VC[i]-VB[i]==Delta[i] and exact_v[i]["KEEP_action"]==actual["KEEP"][i] and exact_v[i]["GD128_FULL_action"]==actual["GD128_FULL"][i] for i in range(n))
 exact_edges=[[[] for _ in range(3)] for i in range(n)]
 for i in range(n):
  for a in range(3):
   for ei,(rawmass,target,fee) in enumerate(graph["edges"][i][a]):
    e=exact_e[(i,a+1,ei)]
    assert e["target"]==target and rat(e["original_fee"])==Q.from_float(fee) and rat(e["original_stored_mass"])==Q.from_float(rawmass)
    exact_edges[i][a].append((rat(e["normalized_mass"]),target,Q.from_float(fee)))
   if exact_edges[i][a]:assert sum(x[0] for x in exact_edges[i][a])==1
 def advantage(i,act):
  if act==0:qc=Q(0)
  elif act==4:qc=1-2*P[i]
  elif act==5:qc=2*P[i]-1
  else:qc=sum((prob*(VB[j]-fee) for prob,j,fee in exact_edges[i][act-1]),Q(0))
  return qc-VB[i]
 # Every check records both native F64 endpoints and exact rational target; no epsilon.
 counts={};failures=[];max_width={};min_slack={};records=[]
 def check(category,index,value,band,arm=None):
  ok=enclosed(value,band);width=Q.from_float(band[1])-Q.from_float(band[0])
  slack=min(value-Q.from_float(band[0]),Q.from_float(band[1])-value)
  counts[category]=counts.get(category,0)+1
  max_width[category]=max(max_width.get(category,Q(0)),width)
  min_slack[category]=min(min_slack.get(category,slack),slack)
  item={"category":category,"index":index,"arm":arm,"exact":ratio(value),"lo_f64_hex":float(band[0]).hex(),"hi_f64_hex":float(band[1]).hex(),"contains":ok}
  records.append(item)
  if not ok:failures.append(item)
 for i in range(n):
  check("posterior",i,P[i],out112["posterior"][i])
  check("baseline_V",i,VB[i],out112["baseline"][i])
  for a in range(3):
   for ei,(prob,_,_) in enumerate(exact_edges[i][a]):check("edge_mass",[i,a+1,ei],prob,out112["edges"][i][a][ei])
 for arm in ("KEEP","GD128_FULL"):
  for i in range(n):
   av=advantage(i,actual[arm][i])
   if arm=="KEEP":assert av==0
   values=[VB[i],Q(0),Q(0),Q(0),Q(0)] if arm=="KEEP" else [VC[i],av,Delta[i],Delta[i],Delta[i]]
   for k,category in enumerate(("candidate_V","A_KEEP","independent_Delta","coupled_Delta","joint_Delta")):check(category,i,values[k],out112["arms"][arm][i][k],arm)
 assert counts=={"posterior":415,"baseline_V":415,"edge_mass":466,"candidate_V":830,"A_KEEP":830,"independent_Delta":830,"coupled_Delta":830,"joint_Delta":830}
 assert len(records)==5446 and json_word_checks==13484
 bindings={"whole_input_sha256":sha(captured["native_input"]),"whole_output_sha256":sha(captured["native_output"]),"input_world112_offset":worldmeta[112]["input_offset"],"input_world112_end":worldmeta[112]["input_end"],"output_world112_offset":out112["output_offset"],"output_world112_end":out112["output_end"],"native_input_worlds":128,"native_input_arms":8,"other_127_worlds":"framing/cardinality only; not exact semantic enclosure checked","graph_sha256":sha(graphraw),"arrays_sha256":sha(captured["exact_arrays"]),"source_arms":arms,"masked_score_contract":"Illegal slots explicitly zeroed per frozen replay; all legal original F64 words unchanged; earliest legal argmax preserved","masked_slots_in_six_network_arms":cleaned_zero_slots,"all_world112_input_arms_bitwise_bound":True,"original_scores_to_actions_checked":["KEEP","GD128_FULL"],"all_eight_native_output_actions_match_input":True,"native_receipt_binary_sha256":p["native_binary_sha256"],"native_binary_execution_repeated":False}
 write("WORLD112_INPUT_GLOBAL_HEADER.bin",captured["native_input"][:input_global_end])
 write("WORLD112_INPUT_SLICE.bin",input_slice)
 write("WORLD112_OUTPUT_GLOBAL_HEADER.bin",captured["native_output"][:48])
 write("WORLD112_OUTPUT_SLICE.bin",output_slice)
 write("BINDINGS.json",js(bindings))
 with (ROOT/"ENCLOSURE_CHECKS.jsonl").open("xb") as f:
  for item in records:f.write(js(item))
  f.flush();os.fsync(f.fileno())
 summary={"schema":"hepta.exact-normalized415-rust-join.v1","status":"PASS" if not failures else "FAIL","checks":len(records),"failed_checks":len(failures),"failure_examples":failures[:20],"category_counts":counts,"exact_transition_row_extrema_checks":len(row_sums),"exact_decoder_row_extrema_checks":len(c_sums),"world112_binary_to_json_f64_word_checks":json_word_checks,"world112_actions":n*8,"source_bindings":"PASS","zero_tolerance":True,"controls":controls,"max_band_width_display":{k:float(v) for k,v in max_width.items()},"min_exact_slack_display":{k:float(v) for k,v in min_slack.items()},"root_GD_delta_exact":ratio(Delta[0]),"root_GD_joint_band":out112["arms"]["GD128_FULL"][0][4],"new_worlds":0,"new_neural_forwards":0,"new_probability_solves":0,"new_policy_DPs":0,"new_training_steps":0,"new_policy_choices":0,"existing_frozen_values_used_for_A":True,"source_sha256":p["source_sha256"],"protocol_sha256":sha(protocol_bytes),"root_kernel_commit":p["root_kernel_commit"],"root_kernel_result_sha256":sha(captured["native_result"]),"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time(),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"scope":"Exactly this fixed archived world112 under explicitly normalized law. Input/output provenance is archived scores plus pinned replay, not a fresh native neural forward or proof of all128 exact outcomes."}
 write("RESULT.json",js(summary))
 write("FAILURES.json",js(failures))
 outputs={}
 for n in ("WORLD112_INPUT_GLOBAL_HEADER.bin","WORLD112_INPUT_SLICE.bin","WORLD112_OUTPUT_GLOBAL_HEADER.bin","WORLD112_OUTPUT_SLICE.bin","BINDINGS.json","ENCLOSURE_CHECKS.jsonl","RESULT.json","FAILURES.json","join_exact_rust.py","PROTOCOL.json","SOURCE_SEAL.json","RUN_INTENT.json","run_once.py","root_replay.py","root_REPLAY_PROTOCOL.json"):
  b=(ROOT/n).read_bytes();outputs[n]={"bytes":len(b),"sha256":sha(b)}
 write("OUTPUT_MANIFEST.json",js({"outputs":outputs,"input_pins":p["files"],"status":summary["status"]}))
 print(json.dumps({k:v for k,v in summary.items() if k not in ("root_GD_delta_exact","failure_examples")},sort_keys=True),flush=True)
 if failures:raise SystemExit(2)

if __name__=="__main__":
 try:run()
 except BaseException as e:
  if not (ROOT/"RESULT.json").exists():
   try:write("STRUCTURAL_FAILURE.json",js({"status":"FAIL","error_type":type(e).__name__,"error":str(e),"new_science_runs":0,"automatic_rerun":False}))
   except BaseException:pass
  traceback.print_exc()
  raise
