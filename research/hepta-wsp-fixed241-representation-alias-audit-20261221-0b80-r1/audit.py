"""Frozen exact alias audit on saved bytes. Standard library only; zero Actor/DP."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict,Counter
from itertools import permutations
import argparse,gzip,hashlib,json,math,os,resource,signal,struct,sys,time,traceback
PSHA="089873a69c7344bba6946f672d7bf3c60b0d5de5ccb67080f5a6931d200634be"
ESHA="9f2b47a56f305ca5c6dc2ba492bea8bb2f20c052c50938aebd1ae74478b08c0d"
TARGETS=("all_optimal","e6_floor","r3_floor","max_e6_r3_floor")
COUNT=Counter();ORDER_CACHE={}
ORDERS=tuple(permutations(range(6)))
def need(x,m):
 if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def jb(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def frac(x):
 v=F(x);need(abs(v.numerator).bit_length()<=16384 and v.denominator.bit_length()<=16384,"FRACTION_CAP");return v
def word(x):
 need(type(x) in (int,float) and math.isfinite(x),"FINITE_WORD")
 need(type(x) is not int or int(float(x))==x,"EXACT_INTEGER_WORD")
 return frac(float(x))
def read(p,pin=None,expected=None):
 p=Path(p);need(p.is_file() and not p.is_symlink(),"INPUT_PATH:"+str(p))
 a=p.stat();need(a.st_size<=16*1024*1024,"FILE_CAP");b=p.read_bytes();z=p.stat()
 need((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"INPUT_CHANGED")
 if pin:need(len(b)==pin["bytes"] and sha(b)==pin["sha256"],"INPUT_PIN:"+str(p))
 if expected:need(sha(b)==expected,"INPUT_SHA:"+str(p))
 COUNT["reads"]+=1;COUNT["read_bytes"]+=len(b);return b
def obj(b):return json.loads(b)
def gz(b):return obj(gzip.decompress(b))
def manifest(root,h):
 j=obj(read(root/"OUTPUT_MANIFEST.json",expected=h));need(type(j) is list,"MANIFEST_LIST")
 d={x["name"]:x for x in j};need(len(d)==len(j),"MANIFEST_UNIQUE");return d
def file(root,m,n):
 need(n in m,"MANIFEST_MEMBER:"+n);return read(root/n,m[n])
def mask(m):
 need(len(m)==6 and all(type(x)is bool for x in m) and any(m),"MASK")
 return sum(1<<i for i,x in enumerate(m) if x)
def bits(b):return [i for i in range(6) if b>>i&1]
def inter(xs):
 v=63
 for x in xs:v&=x
 return v
def orders(rs,t):
 cs=tuple(sorted({(r["mask"],r["sets"][t]) for r in rs}))
 if cs not in ORDER_CACHE:
  good=[]
  for o in ORDERS:
   if all((s>>next(a for a in o if m>>a&1))&1 for m,s in cs):good.append(o)
  ORDER_CACHE[cs]=(len(good),list(good[0]) if good else None)
  COUNT["order_problems"]+=1;COUNT["total_orders_checked"]+=720
 return ORDER_CACHE[cs]
def output(p,x):
 b=jb(x)
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {"name":p.name,"bytes":len(b),"sha256":sha(b)}
def different_fields(rs):
 ks=set().union(*(set(r["state_fields"]) for r in rs))
 return sorted(k for k in ks if len({r["state_fields"].get(k) for r in rs})>1)
def summary(rs,x,scope,equal):
 by=defaultdict(list)
 for r in rs:by[r["case"]].append(r)
 ts={}
 if equal:
  m=rs[0]["mask"];need(all(r["mask"]==m for r in rs),"CLASS_MASK")
  acts={r["e6"] for r in rs};need(len(acts)==1,"SAME_X_MASK_E6_ACTION")
  for t in TARGETS:
   b=inter(r["sets"][t] for r in rs)
   if t=="e6_floor":need(b>>next(iter(acts))&1,"E6_FLOOR_SELF_CHECK")
   ts[t]={"intersection_bitset":b,"deterministic_possible":bool(b),
    "cross_world_only_conflict":len(by)>1 and not b and all(inter(r["sets"][t] for r in rr) for rr in by.values())}
  sums={a:sum((r["gaps"][a] for r in rs),F(0)) for a in bits(m)};lo=min(sums.values())
  extra={"mask":m,"regret_lower_bound_w1":str(lo),"minimizers_bitset":sum(1<<a for a,v in sums.items() if v==lo)}
 else:
  need(len({r["mask"] for r in rs})>1,"MASKS_DIFFER")
  for t in TARGETS:
   n,o=orders(rs,t)
   if t=="e6_floor":need(n>0,"E6_SHARED_SCORE_ORDER_SELF_CHECK")
   ts[t]={"permitted_total_orders":n,"first_order":o,"deterministic_possible":n>0,
    "cross_world_only_conflict":len(by)>1 and n==0 and all(orders(rr,t)[0]>0 for rr in by.values())}
  extra={"masks":sorted({r["mask"] for r in rs})}
 return {"scope":scope,"X85_sha256":sha(x),"world_count":len(by),"case_axis_indices":sorted(by),
  "public_sha256_distinct":len({r["public_sha"] for r in rs}),"different_state_fields":different_fields(rs),
  "member_columns":["case_axis_index","state_index","legal_mask",*TARGETS],
  "members":[[r["case"],r["state"],r["mask"],*[r["sets"][t] for t in TARGETS]] for r in rs],
  "targets":ts,**extra}
def witness(s,rs,t):
 return {"summary":s,"target":t,"values":[{"case_axis_index":r["case"],"state_index":r["state"],
 "V_star":str(r["v"]),"V_e6":str(r["ve"]),"V_r3":str(r["vr"]),
 "Q_star":[None if g is None else str(r["v"]-g) for g in r["gaps"]]} for r in rs]}
def audit(a,p,out):
 ar=Path(a.actor_root);cr=Path(a.c_root);pin=p["inputs"]
 ai=obj(read(ar/"INPUT_MANIFEST.json",expected=pin["actor_input_manifest_sha256"]))
 ci=obj(read(cr/"CANDIDATE_INPUT_MANIFEST.json",expected=pin["c_input_manifest_sha256"]))
 read(ar/"NUMERIC_PROFILE.json",expected=pin["actor_numeric_profile_sha256"])
 am=manifest(ar/"output",pin["actor_output_manifest_sha256"])
 cm=manifest(cr/"candidate",pin["c_output_manifest_sha256"]);em=manifest(cr/"evaluation",ESHA)
 cases=ai["cases"];other=ci["cases"];fs=("case_id","group","ordinal","output_name","split","states")
 need(len(cases)==len(other)==241,"CASES_241")
 need([{k:c[k] for k in fs} for c in cases]==[{k:c[k] for k in fs} for c in other],"CASE_MAPPING")
 need(sum(c["states"] for c in cases)==105400,"STATES_105400")
 need(dict(Counter(c["group"] for c in cases))==pin["groups"],"COHORT_COUNTS")
 groups={}
 for ix,c in enumerate(cases):
  need(c["ordinal"]==ix,"GLOBAL_CASE_AXIS")
  n=c["states"];name=c["output_name"]
  wb=file(ar/"output",am,name+"/ORIGINAL_INPUTS.json.gz")
  need(len(wb)==c["world"]["pin"]["bytes"] and sha(wb)==c["world"]["pin"]["sha256"],"ORIGINAL_WORLD_PIN")
  w=gz(wb);need(len(w["states"])==len(w["masks"])==n,"WORLD_AXES")
  x=gzip.decompress(file(ar/"output",am,name+"/E6_X85.f64le.gz"))
  need(len(x)==680*n and all(math.isfinite(v[0]) for v in struct.iter_unpack("<d",x)),"X85_FINITE_EXTENT")
  for i,m in enumerate(w["masks"]):groups.setdefault(x[i*680:(i+1)*680],[]).append((ix,i,mask(m)))
 unique=len(groups);dups={k:v for k,v in groups.items() if len(v)>1};del groups
 keep=defaultdict(set)
 for rr in dups.values():
  for ix,i,m in rr:keep[ix].add(i)
 rec={};valid=[];nqall=0
 for ix,c in enumerate(cases):
  name=c["output_name"];n=c["states"];w=gz(file(ar/"output",am,name+"/ORIGINAL_INPUTS.json.gz"))
  aw=gz(file(cr/"candidate",cm,name+"/ALLOWED_WORLD.json.gz"))
  need(jb({k:w[k] for k in ("public","states","masks","root")})==jb(aw),"ALLOWED_WORLD_BINDING")
  raw=gzip.decompress(file(cr/"candidate",cm,name+"/C_RAW_OWN_GRAPH.json.gz"));g=obj(raw)
  need(jb(g)==jb(w["raw_laws"]["learned"]),"LEARNED_GRAPH_F64_WORDS")
  o=gz(file(cr/"candidate",cm,name+"/C_OPTIMAL.json.gz"));need(o["raw_graph_sha256"]==sha(raw),"OPTIMAL_GRAPH_PIN")
  ib=file(cr/"evaluation",em,name+"/C_GRAPH_IDENTITY.json");ident=obj(ib)
  need(ident["equal"] is True and ident["candidate_raw"]==ident["evaluation_raw"],"GRAPH_CERTIFICATE")
  need(ident["candidate_raw"]=={"bytes":len(raw),"sha256":sha(raw)},"GRAPH_CERTIFICATE_PIN")
  cb=file(cr/"evaluation",em,name+"/C_FULL_BELLMAN_WITNESS.json");cert=obj(cb)
  need(cert["passed"] is True and cert["new_maxDP"]==0 and cert["states"]==n,"PRIOR_BELLMAN_CERTIFICATE")
  need(len(o["values"])==len(o["q"])==len(o["gaps"])==len(o["optimal_actions_bitset"])==n,"C_LABEL_AXES")
  v=tuple(frac(s) for s in o["values"]);q=tuple(tuple(None if s is None else frac(s) for s in row) for row in o["q"])
  gap=tuple(tuple(None if s is None else frac(s) for s in row) for row in o["gaps"])
  ca=file(cr/"candidate",cm,name+"/joint_C_ACTIONS.u8")
  ea=file(ar/"output",am,name+"/e6_ACTIONS.u8");ra=file(ar/"output",am,name+"/r3_ACTIONS.u8")
  ev=gz(file(ar/"output",am,name+"/e6_learned_VALUES.json.gz"))["values_exact"]
  rv=gz(file(ar/"output",am,name+"/r3_learned_VALUES.json.gz"))["values_exact"]
  need(len(ca)==len(ea)==len(ra)==len(ev)==len(rv)==n,"POLICY_AXES")
  need(all(len(g[k])==n for k in ("posterior","terminal_rewards","edges")),"GRAPH_AXES")
  pub=sha(jb(w["public"]));nq=0
  for i in range(n):
   m=mask(w["masks"][i]);legal=bits(m)
   need(len(q[i])==len(gap[i])==6 and len(g["terminal_rewards"][i])==6 and len(g["edges"][i])==3,"ACTION_AXES")
   need(0<=word(g["posterior"][i])<=1,"POSTERIOR_DOMAIN")
   for ac in range(6):
    need((q[i][ac] is not None)==(ac in legal) and (gap[i][ac] is not None)==(ac in legal),"LEGAL_NULL_LAYOUT")
    if ac not in legal:
     if ac in (1,2,3):need(not g["edges"][i][ac-1],"ILLEGAL_EDGES")
     continue
    need(gap[i][ac]==v[i]-q[i][ac] and gap[i][ac]>=0,"GAP_EQUATION")
    if ac in (0,4,5):expected=word(g["terminal_rewards"][i][ac])
    else:
     rr=g["edges"][i][ac-1];need(0<len(rr)<=64,"EDGE_ROW_CAP");tt=[]
     for mass,ch,fee in rr:
      need(type(ch)is int and i<ch<n and w["states"][ch]["tick"]==w["states"][i]["tick"]+1,"STRICT_DAG_AXIS")
      mass,fee=word(mass),word(fee);need(mass>=0 and fee>=0,"EDGE_WORD_DOMAIN");tt.append((mass,ch,fee))
     total=sum((t[0] for t in tt),F(0));need(total>0,"POSITIVE_NORMALIZER")
     # Immutable SAVED V*: no backward solution, value update, or policy DP.
     expected=sum((mass*(v[ch]-fee) for mass,ch,fee in tt),F(0))/total
     COUNT["immutable_one_step_edge_terms"]+=len(tt)
    need(expected==q[i][ac],"IMMUTABLE_SAVED_Q_BELLMAN");nq+=1
   need(v[i]==max(q[i][ac] for ac in legal),"SAVED_OPTIMAL_VALUE")
   opt=sum(1<<ac for ac in legal if q[i][ac]==v[i])
   need(opt==o["optimal_actions_bitset"][i] and ca[i]==min(bits(opt)),"FULL_OPTIMAL_SET")
   ve,vr=frac(ev[i]),frac(rv[i]);need(ea[i] in legal and ra[i] in legal,"SAVED_POLICY_LEGAL")
   need(q[i][ea[i]]>=ve and q[i][ra[i]]>=vr,"OPTIMAL_CONTINUATION_DOMINATES")
   if i in keep[ix]:
    sets={"all_optimal":opt,"e6_floor":sum(1<<ac for ac in legal if q[i][ac]>=ve),
     "r3_floor":sum(1<<ac for ac in legal if q[i][ac]>=vr),
     "max_e6_r3_floor":sum(1<<ac for ac in legal if q[i][ac]>=max(ve,vr))}
    rec[ix,i]={"case":ix,"state":i,"mask":m,"sets":sets,"gaps":gap[i],"v":v[i],"ve":ve,"vr":vr,"e6":ea[i],
     "public_sha":pub,"state_fields":{k:sha(jb(val)) for k,val in w["states"][i].items()}}
  need(nq==cert["legal_Q"],"CERTIFICATE_Q_COUNT");nqall+=nq;COUNT["cases_validated"]+=1
  valid.append({"case_axis_index":ix,"case_id":c["case_id"],"states":n,"legal_q":nq,"raw_graph_sha256":sha(raw),
   "graph_certificate_sha256":sha(ib),"bellman_certificate_sha256":sha(cb)})
 need(nqall==395534,"ALL_LEGAL_Q_COUNT")
 stats=defaultdict(lambda:{"classes":0,"member_occurrences":0,"failures":{t:0 for t in TARGETS},"cross_world_only_failures":{t:0 for t in TARGETS},"positive_regret_bounds":0})
 wit=defaultdict(list);derived=0
 with (out/"DUPLICATE_CLASSES.jsonl.gz").open("xb") as base:
  with gzip.GzipFile(fileobj=base,mode="wb",mtime=0) as zipped:
   for x,rr in sorted(dups.items(),key=lambda x:x[1][0][:2]):
    rs=[rec[ix,i] for ix,i,m in rr];need(all(r["mask"]==m for r,(_,_,m) in zip(rs,rr)),"MASK_RECORD_JOIN")
    bycase=defaultdict(list);bymask=defaultdict(list)
    for r in rs:bycase[r["case"]].append(r);bymask[r["mask"]].append(r)
    todo=[]
    for ix,sameworld in sorted(bycase.items()):
     pm=defaultdict(list)
     for r in sameworld:pm[r["mask"]].append(r)
     for m,part in sorted(pm.items()):
      if len(part)>1:todo.append((part,"within_world_equal_mask",True))
     if len(pm)>1:todo.append((sameworld,"within_world_unequal_masks",False))
    for m,part in sorted(bymask.items()):
     if len({r["case"] for r in part})>1:todo.append((part,"across_world_equal_mask",True))
    if len(bycase)>1 and len(bymask)>1:todo.append((rs,"across_world_unequal_masks",False))
    for part,scope,equal in todo:
     s=summary(part,x,scope,equal);st=stats[scope];st["classes"]+=1;st["member_occurrences"]+=len(part)
     if equal and F(s["regret_lower_bound_w1"])>0:st["positive_regret_bounds"]+=1
     for t in TARGETS:
      if not s["targets"][t]["deterministic_possible"]:
       st["failures"][t]+=1;st["cross_world_only_failures"][t]+=int(s["targets"][t]["cross_world_only_conflict"])
       key=scope+"/"+t
       if len(wit[key])<3:wit[key].append(witness(s,part,t))
     zipped.write(jb(s));derived+=1;need(base.tell()<=64*1024*1024,"OUTPUT_CAP")
  base.flush();os.fsync(base.fileno())
 return {"status":"COMPLETE","cases":241,"states":105400,"unique_raw_X85":unique,
  "raw_X85_duplicate_groups":len(dups),"states_in_raw_X85_duplicates":sum(map(len,dups.values())),
  "derived_classes":derived,"immutable_saved_legal_Q_equalities":nqall,"scopes":dict(stats),"witnesses":dict(wit),
  "input_validities":valid,"case_axis":[{k:c[k] for k in fs} for c in cases],
  "limits":["FINITE_ALREADY_EXPOSED_WORLDS","LEARNED_LAW_ONLY","UNIT_ALL_STATE_WEIGHTS_NOT_ROOT_OCCUPANCY","NO_RANDOM_POLICY_LP","NO_SUFFICIENCY_PROOF_IF_NO_CONFLICTS","NO_H48_TRACE","NO_ENCODER_DEFECT_FROM_CROSS_WORLD_ALONE"]}
def selftest():
 def r(m,s):return {"mask":m,"sets":{t:s for t in TARGETS}}
 need(orders([r(3,1),r(3,2)],"all_optimal")[0]==0,"SELF_EQUAL_MASK_CONFLICT")
 need(orders([r(3,1),r(6,4)],"all_optimal")[0]>0,"SELF_DIFFERENT_MASK_FEASIBLE")
 need(orders([r(3,1),r(6,2),r(5,4)],"all_optimal")[0]==0,"SELF_SCORE_CYCLE")
 need(inter([3,6])==2 and inter([1,2])==0,"SELF_SET_INTERSECTION")
 print(json.dumps({"synthetic_arithmetic_checks":4,"passed":True,"Actor":0,"DP":0}))
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--self-test-only",action="store_true")
 ap.add_argument("--protocol");ap.add_argument("--source-sha");ap.add_argument("--actor-root");ap.add_argument("--c-root");ap.add_argument("--out")
 a=ap.parse_args()
 if a.self_test_only:selftest();return 0
 pr=read(a.protocol,expected=PSHA);p=obj(pr);source=Path(__file__).read_bytes();need(sha(source)==a.source_sha,"FROZEN_SOURCE")
 out=Path(a.out);out.mkdir(mode=0o700,exist_ok=False)
 output(out/"LAUNCH_FREEZE.json",{"event_id":p["event_id"],"protocol_sha256":sha(pr),"source_sha256":sha(source),
 "evaluation_manifest_sha256":ESHA,"python":sys.version,"argv":sys.argv,"time_utc_seconds":time.time()})
 resource.setrlimit(resource.RLIMIT_CPU,(600,601));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
 def alarm(s,f):raise TimeoutError("WALL_LIMIT_600")
 signal.signal(signal.SIGALRM,alarm);signal.alarm(600);cpu=time.process_time();wall=time.monotonic()
 result={"status":"FAILED","new_Actor":0,"new_DP":0,"new_fit":0,"new_random_worlds":0,"new_parameters":0}
 try:result.update(audit(a,p,out))
 except BaseException as e:result["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
 finally:
  signal.alarm(0);result.update(protocol_sha256=sha(pr),source_sha256=sha(source),counts=dict(COUNT),
   cpu_seconds_to_result=time.process_time()-cpu,wall_seconds_to_result=time.monotonic()-wall,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
  output(out/"RESULT.json",result);records=[]
  for f in sorted(out.iterdir()):
   if f.is_file():b=f.read_bytes();records.append({"name":f.name,"bytes":len(b),"sha256":sha(b)})
  output(out/"OUTPUT_MANIFEST.json",records)
  print(json.dumps({"status":result["status"],"output":str(out),"error":result.get("error"),"scopes":result.get("scopes")}))
 return 0 if result["status"]=="COMPLETE" else 1
if __name__=="__main__":raise SystemExit(main())
