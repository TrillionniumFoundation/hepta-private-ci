"""Independent saved-byte/frame/score audit. No actor imports or filter replay."""
import argparse,ast,hashlib,io,json,lzma,math,os,resource,signal,struct,time,zipfile,zlib
from fractions import Fraction
from pathlib import Path

XZ={"markov_iid":(32050680,"da79cf040d10e10d5073bb2a1379858652d3b7ee728f957df096b19676a679c8"),
    "markov_high_hazard":(31764196,"cd629ddf27ff15e78638de61a38db38d5af1cb8d58638d1413f0c24219d59202")}
METHODS=("gaussian","direct","rho_1_128","rho_0","known_law_oracle")
METRICS=("latent_nll","latent_brier","classification_utility","observation_nll",
 "observation_brier","conditional_latent_kl","conditional_latent_brier",
 "conditional_classification_regret","conditional_observation_kl","conditional_observation_brier")
FIELDS=METRICS+("normalization_shift","raw_latent_nll","action")
EXTRA=("terminal_latent_nll","terminal_classification_utility","raw_latent_nll","maximum_normalization_shift")
COMPARISONS=(("gaussian","rho_1_128"),("gaussian","rho_0"),("direct","rho_1_128"),
 ("direct","rho_0"),("gaussian","direct"),("rho_1_128","rho_0"))
ABS_TOL=1e-12
NUMERIC={"comparisons":0,"maximum_absolute_difference":0.0}
def need(c,message):
 if not c:raise ValueError(message)
def pairs(items):
 d={}
 for k,v in items:
  need(k not in d,"duplicate JSON key");d[k]=v
 return d
def bad(value):raise ValueError("nonfinite JSON constant")
def parse(raw):return json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=bad)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def file_sha(path):
 h=hashlib.sha256()
 with path.open("rb") as f:
  for raw in iter(lambda:f.read(1048576),b""):h.update(raw)
 return h.hexdigest()
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def close(a,b,label,exact=False):
 need(finite(a) and finite(b),"finite "+label)
 error=abs(a-b);NUMERIC["comparisons"]+=1
 NUMERIC["maximum_absolute_difference"]=max(NUMERIC["maximum_absolute_difference"],error)
 need(error==0 if exact else error<=ABS_TOL,"saved numerical mismatch "+label)
def fraction(n,d):
 for x in (n,d):
  need(type(x)is int or (type(x)is str and str(int(x))==x),"canonical integer")
 n,d=int(n),int(d);need(d>0,"positive denominator")
 q=Fraction(n,d);need(q.numerator==n and q.denominator==d,"reduced fraction")
 return q
def score(plus,minus,forecast,truth,observation,q,f):
 need(all(finite(x) for x in (plus,minus,forecast)),"finite saved readout")
 need(plus>0 and minus>0 and 0<forecast<1,"interior saved readout")
 norm=math.fsum((plus,minus));need(abs(norm-1)<=1e-12,"readout normalization")
 lp,lm=math.log(plus)-math.log(norm),math.log(minus)-math.log(norm)
 a=1 if plus>minus else -1
 qp=plus/norm;oq,om=float(q),float(1-q);of,ofm=float(f),float(1-f)
 lf,lfm=math.log(forecast),math.log1p(-forecast)
 return (-(lp if truth==1 else lm),(qp-int(truth==1))**2,int(a==truth),
  -(lf if observation==1 else lfm),(forecast-int(observation==1))**2,
  math.fsum((oq*(math.log(oq)-lp),om*(math.log(om)-lm))),
  (qp-oq)**2,float(abs(2*q-1))*int(a!=(1 if q>Fraction(1,2) else -1)),
  math.fsum((of*(math.log(of)-lf),ofm*(math.log(ofm)-lfm))),(forecast-of)**2,
  abs(qp-plus),-math.log(plus if truth==1 else minus),a)

def audit_records(data,inputs,family,group):
 lines=data.splitlines();need(data.endswith(b"\n") and len(lines)==32,"complete records")
 rows=[parse(x) for x in lines];need(type(inputs)is list and len(inputs)==32,"complete inputs")
 for local,(r,inp) in enumerate(zip(rows,inputs)):
  need(type(r)is dict and type(inp)is dict,"record and input objects")
  need(all(r.get(k)==v for k,v in inp.items()),"original input-record equality")
  need(r["flow"]==group*32+local and r["family"]==family and r["family_index"]==group,"flow identity")
  need(r["pair"]==local//2 and r["mirror"]==(1 if local%2==0 else -1),"ordered mirror identity")
  need(r["seed"]==202701010900000+10000*group+local//2,"frozen seed identity")
  need(r["hazard_denominator"]==(8 if group==0 else 4),"family law identity")
  for name in ("observations","latent_truth"):
   need(type(r[name])is list and len(r[name])==64 and all(type(x)is int and x in (-1,1) for x in r[name]),"exact sign timeline")
  if local%2:
   prev=rows[local-1]
   need(all(r[k]==[-v for v in prev[k]] for k in ("observations","latent_truth")),"mirror observations and truth")
  need(set(r["steps"])==set(METHODS[:4]) and set(r["per_step_scores"])==set(METHODS),"all saved methods")
  need(set(r["metrics"])==set(METHODS) and len(r["oracle"])==64,"score and oracle completeness")
  for method in METHODS[:4]:
   need(len(r["steps"][method])==64,"complete method steps")
   n=10 if method in METHODS[:2] else 5
   need(all(len(v)==n and all(finite(x) for x in v) for v in r["steps"][method]),"finite complete saved step")
  for method in METHODS:
   stored=r["per_step_scores"][method];need(len(stored)==64,"complete per-step scores")
   calculated=[]
   for t,(truth,obs,o) in enumerate(zip(r["latent_truth"],r["observations"],r["oracle"])):
    need(len(o)==4,"oracle fraction tuple");q,f=fraction(o[0],o[1]),fraction(o[2],o[3])
    need(0<q<1 and 0<f<1,"interior saved oracle")
    if method=="known_law_oracle":forecast,plus,minus=float(f),float(q),float(1-q)
    else:forecast,plus,minus=r["steps"][method][t][:3]
    values=score(plus,minus,forecast,truth,obs,q,f);need(len(stored[t])==len(FIELDS),"score row shape")
    for k,a,b in zip(FIELDS,values,stored[t]):close(a,b,k,k in ("action","classification_utility"))
    calculated.append(values)
   metrics={k:math.fsum(v[i] for v in calculated)/64 for i,k in enumerate(METRICS)}
   metrics.update(terminal_latent_nll=calculated[-1][0],terminal_classification_utility=calculated[-1][2],
    raw_latent_nll=math.fsum(v[11] for v in calculated)/64,maximum_normalization_shift=max(v[10] for v in calculated))
   need(set(r["metrics"][method])==set(METRICS+EXTRA),"metric fields")
   for k,a in metrics.items():close(a,r["metrics"][method][k],k,"classification_utility" in k)
 return rows

def audit_baselines(raw,rows):
 need(raw[:8]==b"\x93NUMPY\x01\x00","NPY v1")
 n=struct.unpack_from("<H",raw,8)[0];head=ast.literal_eval(raw[10:10+n].decode("ascii").strip())
 need(head=={"descr":"<f8","fortran_order":False,"shape":(2,32,65,12,2)},"NPY exact schema")
 data=raw[10+n:];need(len(data)==2*32*65*24*8,"NPY complete bytes")
 max_norm=0.0;checks=0
 for j,method in enumerate(METHODS[2:4]):
  for local,r in enumerate(rows):
   hashes=r["baseline_log_state_sha256"][method];need(len(hashes)==65,"baseline hash timeline")
   for t in range(65):
    offset=((j*32+local)*65+t)*192;b=data[offset:offset+192]
    need(sha(b)==hashes[t],"baseline state original bit hash")
    values=struct.unpack("<24d",b);need(all(math.isfinite(x) for x in values),"finite baseline log masses")
    masses=[math.exp(x) for x in values];err=abs(math.fsum(masses)-1)
    need(err<=1e-12,"baseline state normalization");max_norm=max(max_norm,err);checks+=1
    if t:
     close(math.fsum(masses[::2]),r["steps"][method][t-1][1],"baseline plus")
     close(math.fsum(masses[1::2]),r["steps"][method][t-1][2],"baseline minus")
 return {"original_frame_sha_checks":checks,"f64_slots":2*32*65*24,"maximum_normalization_error":max_norm}

def read_n(stream,n):
 b=stream.read(n);need(len(b)==n,"truncated saved frame");return b
def audit_frames(stream,rows,group,info,model_ids):
 head=read_n(stream,24);need(struct.unpack("<8sIIQ",head)==(b"HPTNSD01",1,4160,10387584),"family declaration")
 digest=hashlib.sha256(head);logical=hashlib.sha256(b"hepta.new-seed.raw-state-bits.v1")
 slots=frame_bytes=negative_zero=0;norm_error=0.0;method_counts={k:0 for k in METHODS[:2]}
 for ordinal in range(4160):
  prefix=read_n(stream,24)
  magic,version,sparse,reserved,n,kept,meta_n,mask_n=struct.unpack("<4sBBHIIII",prefix)
  need((magic,version,reserved)==(b"HGF1",1,0),"frame version")
  need(sparse in (0,1) and 1<=n<=8320 and 0<=kept<=n and meta_n<=2016,"frame preallocation limits")
  need(mask_n==((n+7)//8 if sparse else 0) and (sparse or kept==n),"mask shape")
  payload=read_n(stream,meta_n+mask_n+8*kept);checksum=read_n(stream,32)
  need(hashlib.sha256(prefix+payload).digest()==checksum,"frame checksum")
  digest.update(prefix+payload+checksum)
  meta_raw=payload[:meta_n];meta=parse(meta_raw)
  need(set(meta)=={"flow","method","cursor","model_id"},"metadata fields")
  local=ordinal//130;cursor=(ordinal%130)//2;flow=group*32+local
  order=METHODS[:2] if cursor==0 or (flow+cursor)%2==0 else tuple(reversed(METHODS[:2]))
  method=order[ordinal%2]
  need(type(meta["flow"])is int and type(meta["cursor"])is int,"integer metadata")
  need(meta=={"flow":flow,"cursor":cursor,"method":method,"model_id":model_ids[method]},"complete frame order and model binding")
  need(meta_raw==json.dumps(meta,sort_keys=True,separators=(",",":"),allow_nan=False).encode(),"canonical metadata")
  need(sparse==int(method=="direct"),"method encoding")
  need(n==(2178 if method=="gaussian" else (2 if cursor==0 else 2*cursor*(cursor+1))),"cursor state shape")
  mask=payload[meta_n:meta_n+mask_n]
  stored=struct.unpack_from("<"+str(kept)+"Q",payload,meta_n+mask_n)
  if sparse:
   need(sum(x.bit_count() for x in mask)==kept,"mask population")
   need(n%8==0 or mask[-1]>>(n%8)==0,"mask trailing bits")
   need(all(x!=0 for x in stored),"positive zero sparse canonical form")
   words=[];at=0
   for i in range(n):
    present=bool(mask[i//8]&(1<<(i%8)));words.append(stored[at] if present else 0);at+=present
   need(at==kept,"stored words consumed")
  else:words=stored
  bits=struct.pack("<"+str(n)+"Q",*words);masses=struct.unpack("<"+str(n)+"d",bits)
  need(all(math.isfinite(x) and x>=0 for x in masses),"finite nonnegative state")
  err=abs(math.fsum(masses)-1);need(err<=1e-12,"state normalization");norm_error=max(norm_error,err)
  negative_zero+=sum(w==(1<<63) for w in words)
  logical.update(struct.pack("<II",meta_n,n));logical.update(meta_raw);logical.update(bits)
  plus,minus=math.fsum(masses[n//2:]),math.fsum(masses[:n//2])
  if cursor==0:close(plus,rows[local]["initial_summary"][method][0],"initial plus")
  else:
   close(plus,rows[local]["steps"][method][cursor-1][1],"state plus")
   close(minus,rows[local]["steps"][method][cursor-1][2],"state minus")
  slots+=n;frame_bytes+=24+len(payload)+32;method_counts[method]+=1
 footer=struct.unpack("<8sIQ32s",read_n(stream,52))
 need(footer==(b"HNSDDONE",4160,frame_bytes,digest.digest()),"complete original footer")
 need(stream.read(1)==b"" and slots==10387584,"no trailing or omitted state")
 need(info=={"frames":4160,"slots":slots,"bytes":24+frame_bytes+52,"original_state_bits_sha256":logical.hexdigest()},"original logical bit identity")
 return {"frames":4160,"all_f64_slots":slots,"methods":method_counts,"negative_zero_words_preserved":negative_zero,
  "maximum_normalization_error":norm_error,"original_state_bits_sha256":logical.hexdigest()}

def audit_aggregates(rows,saved):
 need(saved["independent_pairs"]==16 and saved["dependent_flows"]==32,"statistical unit")
 pairs_out=[]
 for pair in range(16):
  twins=rows[2*pair:2*pair+2]
  values={m:{k:math.fsum(r["metrics"][m][k] for r in twins)/2 for k in METRICS+EXTRA} for m in METHODS}
  old=saved["pairs"][pair];need(old["pair"]==pair,"pair order")
  for m in METHODS:
   for k,a in values[m].items():close(a,old["values"][m][k],"saved pair "+k,"classification_utility" in k)
  pairs_out.append(values)
 means={m:{k:math.fsum(p[m][k] for p in pairs_out)/16 for k in METRICS+EXTRA} for m in METHODS}
 for m in METHODS:
  for k,a in means[m].items():close(a,saved["means"][m][k],"family mean "+k,"classification_utility" in k)
 comparison={}
 need(set(saved["comparisons"])=={a+"_minus_"+b for a,b in COMPARISONS},"all fixed comparisons")
 for a,b in COMPARISONS:
  label=a+"_minus_"+b;comparison[label]={}
  for k in METRICS+EXTRA:
   differences=[p[a][k]-p[b][k] for p in pairs_out]
   mean=math.fsum(differences)/16;sd=math.sqrt(math.fsum((d-mean)**2 for d in differences)/15)
   old=saved["comparisons"][label][k]
   need(len(old["pair_differences"])==16,"complete paired differences")
   for x,y in zip(differences,old["pair_differences"]):close(x,y,"pair difference "+k,"classification_utility" in k)
   close(mean,old["delta"],"mean difference "+k,"classification_utility" in k);close(sd,old["sample_sd"],"paired sd")
   interval=old["descriptive_bootstrap_interval"]
   need(len(interval)==2 and all(finite(x) for x in interval) and interval[0]<=interval[1],"saved bootstrap interval structure")
   comparison[label][k]={"delta":mean,"pair_differences":differences,"sample_sd":sd,
    "original_descriptive_bootstrap_interval":interval,"resampling_not_reexecuted":True}
 return {"independent_pairs":16,"dependent_flows":32,"means":means,"comparisons":comparison}

def main():
 parser=argparse.ArgumentParser()
 for name in ("family","xz","custody","protocol","metadata","output"):parser.add_argument("--"+name,required=True)
 args=parser.parse_args();need(args.family in XZ,"family")
 resource.setrlimit(resource.RLIMIT_CPU,(120,125));resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
 signal.alarm(150);started=time.monotonic()
 paths={k:Path(getattr(args,k)) for k in ("xz","custody","protocol","metadata")}
 need(all(p.is_file() and not p.is_symlink() for p in paths.values()),"regular original inputs")
 original_hashes={k:file_sha(p) for k,p in paths.items()}
 need(original_hashes["custody"]=="f68a29bdeec590281d79dd8f88fb4503b4c57ab20358f820e908533583c2e143","original custody record")
 need(original_hashes["protocol"]=="c09ad228b649ee8c9844457f60ba35287c4c5c554c9952d7d868f26c1789b85a","raw frozen protocol")
 need(original_hashes["metadata"]=="1dcd24e8322df84520c9afdb1211dba99b60bf814eb09d5b267d07f388d8ee0e","original metadata Library packet")
 expected=parse(paths["custody"].read_bytes())["families"][args.family]
 need((paths["xz"].stat().st_size,original_hashes["xz"])==XZ[args.family],"original transport XZ")
 with zipfile.ZipFile(paths["metadata"]) as zz:
  need(zz.testzip() is None,"metadata packet CRC");meta_raw=zz.read("CLOSED_METADATA.zip")
 need(sha(meta_raw)=="d54d4408c03302ad5b3608340fdc6214f12eec32711a2b80fbd8f34b39ea85b4","original metadata ZIP")
 with zipfile.ZipFile(io.BytesIO(meta_raw)) as zz:
  need(zz.testzip() is None,"original metadata CRC")
  result_raw=zz.read("scientific/RESULT.json");need(sha(result_raw)=="0aee30ff2a42e7fcb3a536969bc292fbb8203bfff3e3725738b403fbbe9c04aa","original scalar result")
  result=parse(result_raw);child=parse(zz.read("CHILD_EXIT.json"));failure=parse(zz.read("WRAPPER_FAILURE.json"))
  need(child["return_code"]==0 and child["scientific_child_attempts"]==1,"original child outcome")
  need(failure["accepted"] is False and failure["automatic_retry"] is False and failure["child_exit"]==0,"original wrapper failure retained")
  need(sha(zz.read("SCIENTIFIC_INPUTS_R1.zip"))=="05e614feddb0c08d7204cc9610fd0f220fca9307e61992cc8f13fd7c70e78e5b","original complete source package")
 raw_buffer=io.BytesIO();raw_hash=hashlib.sha256();n=0
 with lzma.open(paths["xz"],"rb") as f:
  for b in iter(lambda:f.read(1048576),b""):
   n+=len(b);need(n<=expected["original_archive"]["bytes"],"bounded original ZIP")
   raw_hash.update(b);raw_buffer.write(b)
 need(n==expected["original_archive"]["bytes"] and raw_hash.hexdigest()==expected["original_archive"]["sha256"],"original ZIP identity")
 raw_buffer.seek(0);members={};small={}
 with zipfile.ZipFile(raw_buffer) as z:
  entries=z.infolist();need(len(entries)==8 and len({i.filename for i in entries})==8,"complete unique members")
  need({i.filename for i in entries}==set(expected["members"]),"exact member set")
  for i in entries:
   exp=expected["members"][i.filename];need(i.file_size==exp["bytes"] and not i.is_dir(),"member size")
   h=hashlib.sha256();crc=total=0;keep=[]
   with z.open(i) as f:
    for b in iter(lambda:f.read(1048576),b""):
     total+=len(b);need(total<=exp["bytes"],"bounded member");h.update(b);crc=zlib.crc32(b,crc)
     if i.filename!="STATES.f64b":keep.append(b)
   need(total==exp["bytes"] and h.hexdigest()==exp["sha256"] and crc&0xffffffff==i.CRC,"member original SHA/CRC")
   members[i.filename]={"bytes":total,"sha256":h.hexdigest(),"crc32":crc&0xffffffff}
   if keep:small[i.filename]=b"".join(keep)
  manifest=parse(small["MANIFEST.json"]);need(set(manifest)==set(members)-{"MANIFEST.json","FAILED_CUSTODY_MANIFEST.json"},"scientific manifest")
  for name,row in manifest.items():need(row=={k:members[name][k] for k in ("bytes","sha256")},"scientific member binding")
  fm=parse(small["FAILED_CUSTODY_MANIFEST.json"]);need(fm["scientific_qualification"] is False and fm["missing_completion_not_reconstructed"] is True,"failed custody scope")
  need(len(fm["members"])==7 and {x["path"] for x in fm["members"]}==set(members)-{"FAILED_CUSTODY_MANIFEST.json"},"seven original payloads")
  for row in fm["members"]:need(all(row[k]==members[row["path"]][k] for k in ("bytes","sha256")),"failed custody member binding")
  need(fm["omitted_derived_original_archive"]==expected["omitted_original_archive"],"original scientific ZIP identity")
  original_protocol=paths["protocol"].read_bytes()
  canonical=json.dumps(parse(original_protocol),sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
  need(small["PROTOCOL.json"]==canonical and canonical!=original_protocol,"exact original canonical copy and retained raw mismatch")
  group=0 if args.family=="markov_iid" else 1
  rows=audit_records(small["RECORDS.jsonl"],parse(small["INPUTS.json"]),args.family,group)
  baselines=audit_baselines(small["BASELINE_LOG_JOINT.npy"],rows)
  with z.open("STATES.f64b") as f:frames=audit_frames(f,rows,group,parse(small["TRACE_INFO.json"]),result["model_ids"])
  aggregate=audit_aggregates(rows,result["families"][args.family])
 need(all(file_sha(paths[k])==v for k,v in original_hashes.items()),"all original input bytes unchanged")
 output={"schema":"hepta.pred-new-seed.saved-family-independent-audit.r0","family":args.family,
  "saved_file_audit_passed":True,"original_child_exit":0,"original_wrapper_failure_retained":True,
  "original_scientific_acceptance_changed":False,"xz":{"bytes":XZ[args.family][0],"sha256":XZ[args.family][1]},
  "original_failed_custody_zip":{"bytes":n,"sha256":raw_hash.hexdigest()},"members":members,
  "original_payloads":7,"scientific_manifest_entries":6,"complete_record_rows":len(rows),
  "saved_score_rows_reaggregated":32*5*64,"numeric_comparisons":NUMERIC,"audit_absolute_tolerance":ABS_TOL,
  "canonical_protocol_saved_bytes":len(canonical),"canonical_protocol_saved_sha256":sha(canonical),
  "original_raw_protocol_equal":False,"frames":frames,"baseline_log_states":baselines,"aggregates":aggregate,
  "no_new_filter_replay":True,"actor_imports":0,"scientific_model_calls":0,"new_samples":0,"rng_draws":0,
  "oracle_evolution_not_recomputed":True,"descriptive_bootstrap_not_reexecuted":True,
  "state_transition_correctness_not_reproved":True,"owner_and_statistical_independence_not_authenticated":True,
  "source_sha256":file_sha(Path(__file__)),"wall_seconds_before_result":time.monotonic()-started}
 target=Path(args.output);need(not target.exists(),"create-only audit output")
 text=(json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+"\n").encode();need(len(text)<=8*1024**2,"bounded audit output")
 with target.open("xb") as f:f.write(text);f.flush();os.fsync(f.fileno())
 fd=os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 need(time.monotonic()-started<150,"final custody deadline");signal.alarm(0)
 print(json.dumps({"family":args.family,"saved_file_audit_passed":True,"frames":frames["frames"],
  "slots":frames["all_f64_slots"],"score_rows":32*5*64,"scientific_model_calls":0,
  "original_wrapper_failure_retained":True,"result_bytes":len(text),"result_sha256":sha(text)}))
if __name__=="__main__":main()
