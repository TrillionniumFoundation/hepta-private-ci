"""Freeze inputs and retain selected OLD bytes only; no filter/reference imports."""
import hashlib,json,math,shutil
from pathlib import Path
P=Path("/tmp/a053-markov-box-qualification-v1")
B=Path("/tmp/a053-markov-parameter-box-source-v1")
V=Path("/workspace/scratch/a05362eb1284/markov_interval_review_v1")
OLD=Path("/tmp/a053-markov-interval-first-v1/child/TRANSITIONS.original.jsonl")
Q=65536;M=1073741824;D=(Q-1)*Q*M
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def write(n,v):
 raw=(json.dumps(v,ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode()
 with (P/n).open("xb")as f:f.write(raw)
 return pin(raw)
def bytes_write(n,b):
 with (P/n).open("xb")as f:f.write(b)
 return pin(b)
def truth(p,h):return {"p":p,"h":h}
tracks=[]
def track(i,box,obs,truths,history=None,restore=None,legacy=None,decisions=None):
 t={"id":i,"box":box,"observations":obs,"true_parameters":truths,
    "history":[]if history is None else history,"initialization":"uniform"if restore is None else restore,
    "legacy_track_id":legacy,"expected_decisions":decisions}
 tracks.append(t)
track("P01",[49152,49152,4096,4096],[1,-1,1,1,-1,-1,1,-1],[truth([3,4],[1,16])],legacy=26)
track("P02",[8192,8192,61440,61440],[-1,-1,1,-1,1,1,-1,1],[truth([1,8],[15,16])],legacy=10)
track("P03",[32768,32768,32768,32768],[1,-1,1,-1],[truth([1,2],[1,2])],legacy=21)
track("B01",[43000,45000,6000,8000],[1,1,-1,1,-1,-1,1,-1],[truth([2,3],[1,10]),truth([17,25],[2,17])])
track("B02",[49000,50000,30000,36000],[1,1,-1,-1,1,-1,1,1],[truth([151,200],[1,2]),truth([19,25],[17,33]),truth([3,4],[31,64])])
track("B03",[45000,55000,0,2048],[1,1,1,1,-1,-1,-1,-1],[truth([4,5],[0,1]),truth([5,7],[1,37])])
track("B04",[10000,20000,61000,65536],[-1,1,-1,1,1,-1,-1,1],[truth([1,5],[1,1]),truth([2,7],[29,31])])
track("B05",[20000,45000,2000,40000],[1,-1,1,1,-1,-1,1,-1],[truth([1,3],[1,7]),truth([2,3],[1,7]),truth([1,2],[1,2])],decisions=[0]*8)
track("B06",[32768,49152,32768,32768],[1,-1]*3,[truth([1,2],[1,2]),truth([2,3],[1,2])],decisions=[0,-1]*3)
track("B07",[16384,32768,32768,32768],[1,-1]*3,[truth([1,3],[1,2]),truth([1,2],[1,2])],decisions=[-1,0]*3)
track("B08",[32768,32768,0,65536],[1,1,-1,1,-1,-1,1,-1],[truth([1,2],[1,3]),truth([1,2],[0,1]),truth([1,2],[1,1])],decisions=[-1]*8)
track("B09",[1,3,1,3],[1,1,-1,-1,1,-1,-1,1],[truth([2,65537],[2,65539]),truth([1,32769],[1,32771])])
track("B10",[65533,65535,65533,65535],[1,-1]*4,[truth([65535,65537],[65537,65539])])
track("B11",[40000,60000,0,65536],[1,-1,1,1,-1,-1,1,-1],[truth([2,3],[1,3]),truth([4,5],[2,3])])
track("R01",[43000,45000,30000,36000],[-1,1,-1,-1,1,1],[truth([2,3],[17,33]),truth([17,25],[31,64])],history=[1],restore="analytic_first_plus")
track("R02",[30000,40000,10000,50000],[-1,1,1,-1,-1,1],[truth([1,2],[1,3]),truth([3,5],[2,3])],history=[1,-1,1],restore="full_support",decisions=[0]*6)
for t in tracks:
 pl,pu,hl,hu=t["box"];assert 1<=pl<=pu<Q and 0<=hl<=hu<=Q
 for x in t["true_parameters"]:
  pn,pd=x["p"];hn,hd=x["h"]
  assert 0<pn<pd and 0<=hn<=hd and pd>0 and hd>0
  assert math.gcd(pn,pd)==math.gcd(hn,hd)==1
  assert pl*pd<=pn*Q<=pu*pd and hl*hd<=hn*Q<=hu*hd
  x["p_is_non_q16_grid"]=(pn*Q)%pd!=0;x["h_is_non_q16_grid"]=(hn*Q)%hd!=0
  assert max(pn,pd,hn,hd).bit_length()<=17
 t["initial_cursor"]=len(t["history"])
 if t["initialization"]=="uniform":t["initial_interval"]=[M//2,M//2]
 elif t["initialization"]=="analytic_first_plus":
  assert t["history"]==[1];t["initial_interval"]=[pl*(M//Q),pu*(M//Q)]
 else:assert t["initialization"]=="full_support";t["initial_interval"]=[0,M]
 t["strict_cross_midpoint"]=pl<Q//2<pu
 if t["expected_decisions"]is not None:assert len(t["expected_decisions"])==len(t["observations"])
assert len(tracks)==16 and sum(len(t["observations"])for t in tracks)==116
assert sum(len(t["observations"])*len(t["true_parameters"])for t in tracks)==228
oldraw=OLD.read_bytes()
assert pin(oldraw)=={"bytes":2952693,"sha256":"ed6010f3460d3e763f77f2284f3bbe1c5ca8ece844f7e3a9c30d97ad6c377766"}
wanted={}
for t in tracks[:3]:
 prefix=0
 for n,o in enumerate(t["observations"],1):
  prefix=2*prefix+int(o==1);wanted[(t["legacy_track_id"],n,prefix)]=(t["id"],n)
found={};offset=0
for line in oldraw.splitlines(keepends=True):
 row=json.loads(line);key=(row[0],row[2],row[1])
 if key in wanted:
  assert key not in found;found[key]=(line,offset,row)
 offset+=len(line)
assert len(found)==20 and offset==len(oldraw)
selected=[];index=[]
for key,(tid,step)in wanted.items():
 line,offset,row=found[key];selected.append(line)
 index.append({"new_track_id":tid,"step":step,"original_track_id":key[0],"original_cursor":key[1],
  "original_prefix":key[2],"original_offset":offset,**pin(line)})
selectedraw=b"".join(selected)
selectedpin=bytes_write("V1_SELECTED_TRANSITIONS.original.jsonl",selectedraw)
write("V1_SELECTED_ROWS_INDEX_V1.json",{"schema":"a053.markov-box-retained-point-comparison.v1",
 "original_stream_pin":pin(oldraw),"selected_pin":selectedpin,"selected_lines":index,
 "original_V1_algorithm_calls":0,"selection":"three fixed paths, twenty retained whole lines; no V1 replay",
 "original_library_id":"libfile_fde3_f-e1219f7697d0819182383ee6bfc4cf6a_8da960a3c0b48191a74898256d846263"})
base=[43000,45000,30000,36000,1,M//2,M//2];rej=[]
def bad(i,op,args,message,kind="ValueError",**extra):
 rej.append({"id":i,"operation":op,"arguments":args,"expected":{"type":kind,"message":message},**extra})
ratio_message="bounded nonnegative ratio required";state_message="invalid parameter-box interval state"
for i,args in enumerate([[-1,1],[2,1],[0,0],[0,-1],[0,D+1],[True,2],[1,True],[1.0,2]],1):bad(f"ER{i:02}","ratio",args,ratio_message)
initials=[[0,45000,30000,36000],[43000,Q,30000,36000],[45000,43000,30000,36000],
 [True,45000,30000,36000],[43000,45000.0,30000,36000],[43000,45000,-1,36000],
 [43000,45000,30000,Q+1],[43000,45000,36000,30000],[43000,45000,False,36000],
 [43000,45000,30000,36000.0],["43000",45000,30000,36000],[43000,45000,30000,None]]
for i,args in enumerate(initials,1):bad(f"EI{i:02}","initial",args,state_message)
states=[]
for field,value in [(4,-1),(4,1<<32),(4,True),(5,-1),(6,M+1),(5,M),(5,float(M//2))]:
 s=base.copy();s[field]=value;states.append((s,state_message))
s=base.copy();s[4]=0;s[5]=0;s[6]=M;states.append((s,"cursor zero requires uniform prior"))
for i,(s,msg)in enumerate(states,1):bad(f"ES{i:02}","state",s,msg)
for i,value in enumerate([0,2,True,1.0,"1"],1):bad(f"ET{i:02}","step",[value],"binary observation required",state=base)
s=base.copy();s[4]=(1<<32)-1;bad("ET06","step",[1],"cursor exhausted","OverflowError",state=s)
for i,value in enumerate([0,2,False,-1.0],1):bad(f"EB{i:02}","baseline",[value],"binary baseline required",state=base)
def wire(values,magic=b"MIB1"):return magic+b"".join(x.to_bytes(4,"little")for x in values)
valid=wire(base);codec=[]
codec.append(("SHORT",valid[:-1],"bytes","exact 32-byte MIB1 state required"))
codec.append(("LONG",valid+b"x","bytes","exact 32-byte MIB1 state required"))
codec.append(("MAGIC",wire(base,b"MIB0"),"bytes","unknown state version"))
codec.append(("OLD24",b"MIQ1"+b"".join(x.to_bytes(4,"little")for x in [49152,4096,1,M//2,M//2]),"bytes","exact 32-byte MIB1 state required"))
for name,changes,msg in [
 ("PZERO",{0:0},state_message),("PREVERSED",{0:45000,1:43000},state_message),
 ("HOVER",{2:Q+1,3:Q+1},state_message),("HREVERSED",{2:36000,3:30000},state_message),
 ("QREVERSED",{5:M,6:0},state_message),("CURSOR0",{4:0,5:0,6:M},"cursor zero requires uniform prior"),
 ("QOVER",{6:M+1},state_message)]:
 s=base.copy()
 for k,v in changes.items():s[k]=v
 codec.append((name,wire(s),"bytes",msg))
for typ in ["bytearray","memoryview","str"]:codec.append((typ.upper(),valid,typ,"exact 32-byte MIB1 state required"))
assert len(codec)==14
for name,b,typ,msg in codec:bad("EC_"+name,"loads",[],msg,hex=b.hex(),raw_type=typ)
assert len(rej)==52
witness={"id":"FORMAT_ONLY_NOT_HISTORY","box":[43000,45000,30000,36000],"history":[1],
 "state":[43000,45000,30000,36000,1,0,0],"raw_hex":wire([43000,45000,30000,36000,1,0,0]).hex(),
 "true_parameters":truth([2,3],[17,33]),"expected":"loads accepts representation; exact history posterior lies outside; no step from this state"}
ratios=[{"id":f"R{i+1:02}","numerator":a,"denominator":d}for i,(a,d)in enumerate([(0,D),(D,D),(1,D),(D-1,D),(1,3),(2,3)])]
counts={"tracks":16,"uniform_initializations":14,"restored_initializations":2,
 "transitions":116,"interval_oracle_updates":116,"truth_posterior_checks":228,"risk_comparisons":456,
 "reference_history_updates":8,"legacy_row_checks":20,"normal_codec_roundtrips":116,
 "ratio_boundaries":6,"expected_rejections":52,"format_only_witnesses":1,
 "semantic_witness_reference_updates":1,"strict_cross_steps":14,"midpoint_decision_checks":20}
spec={"schema":"a053.markov-box.fixed-inputs.v1","status":"FROZEN_BEFORE_BOX_OR_REFERENCE_IMPORT",
 "tracks":tracks,"ratio_boundaries":ratios,"rejections":rej,"format_only_witness":witness,"counts":counts,
 "reference_truth":"unnormalized two-state forward weights with exact rational parameters",
 "reference_interval":"sign-split centered-product interval, odds-form Bayes, exact rational direct floor/ceil",
 "V1_replay":False,"random_or_heldout":False,"parameter_coverage_calibrated":False,
 "same_information_baselines":[-1,1],"maximum_history_plus_updates":9,
 "scope":"finite implementation qualification; continuous-box containment remains the independent proof obligation"}
write("BOX_INPUTS_V1.json",spec)
expanded=[]
for t in tracks:
 for step,o in enumerate(t["observations"],1):
  expanded.append({"track":t["id"],"step":step,"cursor":t["initial_cursor"]+step,"observation":o,"box":t["box"]})
eraw=b"".join((json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()for x in expanded)
bytes_write("EXPANDED_BOX_INPUTS_V1.jsonl",eraw)
for n,expected in [
 ("markov_parameter_box_q30_v1.py",{"bytes":4387,"sha256":"20418e7606520fb0dfba994288b8578051c4669c6e20a67baaf26609df7551a5"}),
 ("PARAMETER_BOX_PROOF_AND_SCOPE_V1_ZH.md",{"bytes":11813,"sha256":"5b871c7cf9c9374e762d893e43831d964e1fcc716f977efa05e5423fd853a398"})]:
 b=(B/n).read_bytes();assert pin(b)==expected;bytes_write(n,b)
owned=(V/"owned_children_v3.py").read_bytes();assert pin(owned)=={"bytes":5498,"sha256":"caf326ebfb4934435a572a2e190b1e1c1117d5744ecd7fd59e8a14578839835c"}
bytes_write("owned_children_v3.py",owned)
write("INPUT_FREEZE_RECEIPT_V1.json",{"schema":"a053.markov-box.input-freeze.v1","counts":counts,
 "selected_original_pin":selectedpin,"expanded_input_pin":pin(eraw),
 "nongrid_true_parameter_records":sum(x["p_is_non_q16_grid"]or x["h_is_non_q16_grid"]for t in tracks for x in t["true_parameters"]),
 "box_candidate_imports":0,"reference_imports":0,"candidate_steps":0,"V1_replays":0})
print(json.dumps({"counts":counts,"members_written":len(list(P.iterdir())),"candidate_calls":0},sort_keys=True))

