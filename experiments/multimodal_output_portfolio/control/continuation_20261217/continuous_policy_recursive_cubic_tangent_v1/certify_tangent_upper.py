"""One fixed K=16 two-level cubic-tangent LP and exact rational dual certificate.

Static preparation only; ROOT is the sole launcher. This reconstructed source
has its own byte identity. The uncommitted pre-reset c19bad... source was never
run and is not represented as a surviving frozen artifact.
"""
import hashlib, importlib.metadata, io, json, math, os, resource, signal, stat
import struct, sys, time, warnings, zipfile
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
SCHEMA="hepta.fixed-catalog-recursive-cubic-tangent-upper.v1"
FIXED={'bundle': (670503, '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d'), 'coupled_matrix': (378114, '1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7'), 'coupled_audit_report': (99403, '3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab'), 'coupled_audit_final': (467, '3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695'), 'previous_source': (47587, '0131234f6ab7f7d4fa30d632a8a8e0112f841c7a50fea038b2515fbc943c65db'), 'previous_input': (11683, 'b503145f31a20b4ba076ca73a859a3346a6e4175432e45a9e429364e5a49e438'), 'previous_normal': (3911, '0edf7bcfbef80ece3eb44f3d7d235d1c6b02a5bc6ffe22be4f49a3f525b4426c'), 'previous:ADMISSION.json': (12522, '8b00f3af5d0421209ced735986f677e77d1af7b42ed9c21f4d8a6eeca358c300'), 'previous:DUAL_CHECK.json': (24331, '46de6169ab4b26a58fcaabf876a4313d98207bc8741b86ad7a94697e02b88e69'), 'previous:LOWER_CHECK.json': (24228, 'c1c12735d170c94c469a366e6dcb339dba97fc7da7107627ab973850e5529d56'), 'previous:MANIFEST.json': (1303, '9a4754fd5787bf502102e1d22b35773898d5e7e93c36311bcb533abdb6101c7f'), 'previous:PREFIX_CHECK.json': (20904, 'ca7a917113d11f83af4d73324d4ea47d8b1136f4f0f8d173b5f5e26156281170'), 'previous:RECEIPT.json': (11198, 'ff6959f6be02ee4d564ae4e7a9ffd980a4f4c8dec9abe8a42b71a9ff3b97e78e'), 'previous:RESULT.json': (18156, '3fed8bb289aedb0bed8520cbd451150c7654aef32dedb2977e0304e69e570d5c'), 'previous:STRENGTHENED_BOUND.json': (18489, 'ddd7a763b856c4892b045fc014e7a2b8f2adbaeba83ad3e427c627a02b36fb93')}
CHECKPOINT="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
MODES=("text","image","audio","video")
PROFILES=("mean","recursive_mean_variance","implicit_cubic_q8over9")
LABELS=("index3_exact_real","mean:exact_prefix_boundary","implicit_cubic_q8over9:exact_prefix_boundary")
PREVIOUS_NAMES=("ADMISSION.json","PREFIX_CHECK.json","DUAL_CHECK.json","LOWER_CHECK.json",
                "STRENGTHENED_BOUND.json","RESULT.json","RECEIPT.json","MANIFEST.json")
OUTPUTS=("ADMISSION.json","LP_SYSTEM.json","NUMERICAL.json","LOWER.json","CERTIFICATES.json",
         "RESULT.json","RECEIPT.json","MANIFEST.json")
THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS",
         "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS")
OPTIONS={"time_limit":4.0,"maxiter":10000,"presolve":True,"primal_feasibility_tolerance":1e-9,
         "dual_feasibility_tolerance":1e-9,"threads":1,"parallel":False}
Q32=1<<32;K=16;A=F(9,8);B=F(1,64);N=424
CAPS={"solver_entered":1,"solver_returned":1,"quality_rows":32,"cut_rows":1088,"upper_rows":424,
      "scale_columns":424,"repair_columns":848,"dual_certificates":1,"new_R_calls":0,
      "new_inverse_calls":0,"model_calls":0,"project_imports":0}
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS,WRITTEN={},[]
OBSERVED={"catalogue":None,"previous":None,"numerical":None,"certificate":None,"profile_gaps":None}
UNSEALED=False
class Rejected(Exception):pass
class Limited(Exception):pass
def need(ok,label):
 COUNTS["checks"]+=1
 if not ok:raise Rejected(label)
def work(sealing=False):
 if time.process_time()>(28 if sealing else 25) or time.monotonic()-START>(43 if sealing else 40):raise Limited("deadline")
def count(name):
 need(COUNTS[name]<CAPS[name],"pre-work cap: "+name);COUNTS[name]+=1
def bound(x):
 need(isinstance(x,F) and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=8192,"rational bit bound");return x
def rat(v):
 need(type(v)is list and len(v)==2 and all(type(x)is str and len(x)<=2500 for x in v),"rational pair")
 n,d=map(int,v);need(d>0,"positive denominator");x=bound(F(n,d))
 need(v==[str(x.numerator),str(x.denominator)],"canonical rational");return x
def pair(x):
 bound(x);return [str(x.numerator),str(x.denominator)]
def parse(raw):
 def unique(rows):
  out={}
  for k,v in rows:need(k not in out,"duplicate JSON key");out[k]=v
  return out
 return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(Rejected(x)))
def ident(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def stamp(s):return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink"))
def read(pin,sealing=False):
 work(sealing);need(type(pin)is dict and set(pin)=={"path","bytes","sha256"},"pin fields");p=Path(pin["path"])
 need(p.is_absolute() and ".." not in p.parts and not any(x.is_symlink() for x in (p,*p.parents)),"absolute non-symlink")
 need(type(pin["bytes"])is int and 0<pin["bytes"]<=2<<20,"input file cap")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==pin["bytes"],"regular exact-size input")
  raw=f.read(pin["bytes"]+1);b=os.fstat(f.fileno())
 need(stamp(a)==stamp(b)==stamp(p.lstat()) and len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"whole original bytes and seven-stat")
 return raw

def unpack(raw):
 expected={"INPUT_CONTRACT.json","audit.json","controller.json","mapping.json","policy_original.f32le","checkpoint.layout.json",
           "neural_media_model.original.py","neural_media_tree.original.py"}|{"tree_%02d.json"%c for c in range(8)}
 with zipfile.ZipFile(io.BytesIO(raw)) as archive:
  infos=archive.infolist()
  need(len(infos)==16 and len({x.filename for x in infos})==16 and {x.filename for x in infos}==expected and sum(x.file_size for x in infos)==2903455,"complete original ZIP")
  need(all(not x.is_dir() and not x.flag_bits&1 and x.file_size<=2<<20 and stat.S_IFMT(x.external_attr>>16)==stat.S_IFREG for x in infos),"regular bounded members")
  members={x.filename:archive.read(x) for x in infos}
 contract=parse(members["INPUT_CONTRACT.json"])
 need(contract["current_checkpoint"]==CHECKPOINT and contract["floor_checkpoint"]==FLOOR and contract["training_only"] is True and contract["development_used"] is False
      and set(contract["original_files"])==expected-{"INPUT_CONTRACT.json"},"fixed catalogue scope")
 for name,pin in contract["original_files"].items():need(len(members[name])==pin["bytes"] and hashlib.sha256(members[name]).hexdigest()==pin["sha256"],"whole member "+name)
 return members

def words(text,n):
 need(type(text)is str and len(text)==8*n,"F32 words");raw=bytes.fromhex(text);values=struct.unpack("<"+"f"*n,raw)
 need(all(math.isfinite(x) for x in values),"finite F32");return raw,values

def catalogue(raw):
 members=unpack(raw);mapping,control=parse(members["mapping.json"]),parse(members["controller.json"])
 need(mapping["Q"]==Q32 and rat(mapping["global_context_probability"])==F(1,8) and len(mapping["leaves"])==584,"original mapping")
 need(control["generator_checkpoint_sha256"]==CHECKPOINT and control["original_floor_checkpoint_sha256"]==FLOOR,"original generator/floor")
 rows=[r for r in mapping["greater_equal_inequalities"] if r["kind"]=="quality"]
 need(len(rows)==32 and {(r["context"],r["modality"]) for r in rows}=={(c,m) for c in range(8) for m in range(4)},"original32 floors")
 floors={(r["context"],r["modality"]):rat(r["rhs"]) for r in rows};problems=[];seen={}
 for c in range(8):
  work();tree=parse(members["tree_%02d.json"%c]);nodes=tree["policy_nodes"]
  need(len(nodes)==9 and len(tree["leaves"])==73 and len(tree["payloads"])==76 and len(tree["first_branches"])==8
       and tree["all_canonical_paths_constructed"] is True and tree["integer_total"]==1024 and tree["failure_probability_count"]==0,"complete physical catalogue")
  raw_root,_=words(nodes[0]["state_f32_hex"],16)
  key=(len(raw_root).to_bytes(8,"big")+raw_root+(16).to_bytes(8,"big")+struct.pack("<4f",1.,1.,1.,1.)).hex()
  public=control["domains"]["public_history"][key]["observations"];features=control["domains"]["actor_feature"][key]["observations"]
  need(len(public)==len(features)==9 and public[0]==key,"original public observations");node_laws=[]
  for n,node in enumerate(nodes):
   raw_h,h=words(node["state_f32_hex"],16);remaining=2 if n==0 else 1
   need(node["remaining_refines"]==remaining and node["legal_actions"]==list(range(5)) and node["completed_modalities"]==[True]*4,"original node features")
   packed=struct.pack("<22f",*(h+(remaining/2,(2-remaining)/2)+(1.,)*4))
   need(features[n]==packed.hex() and hashlib.sha256(bytes.fromhex(public[n])).hexdigest()==node["public_history_sha256"],"public and actor binding")
   signature=(raw_h.hex(),remaining,features[n]);need(seen.setdefault(public[n],signature)==signature,"public alias state")
   _,w=words(node["policy_f32_hex"],5);need(min(w)>0,"positive original policy")
   pp=[F.from_float(x) for x in w];pp=[x/sum(pp) for x in pp];quota=[11*x for x in pp];alloc=[x.numerator//x.denominator for x in quota]
   for a in sorted(range(5),key=lambda a:(-(quota[a]-alloc[a]),a))[:11-sum(alloc)]:alloc[a]+=1
   integers=[x+1 for x in alloc]
   need(integers==node["integer_counts"] and [pair(x) for x in pp]==node["normalized_represented_probabilities"],"independent Hamilton allocation")
   node_laws.append([F(x,16) for x in integers])
  groups={}
  for n,branch in enumerate(tree["first_branches"],1):
   need(branch["first_action"]==(n-1)//2 and branch["stop_leaf"]==1+9*(n-1) and branch["refine_leaves"]==[[2+9*(n-1)+2*j,3+9*(n-1)+2*j] for j in range(4)]
        and branch["public_key"]==nodes[n]["public_history_sha256"],"original branch layout")
   groups.setdefault(public[n],[]).extend(range(1+9*(n-1),1+9*n))
  need(len(groups)==7 and sorted(i for g in groups.values() for i in g)==list(range(1,73)),"seven original public groups")
  quality,phi,paths,baseline=[],[],[],[]
  for i,leaf in enumerate(tree["leaves"]):
   if i==0:path,depth,var,chance,mu=["STOP"],0,45*c+4,F(1),node_laws[0][4]
   else:
    n,j=1+(i-1)//9,(i-1)%9;a,sgn=(n-1)//2,(-1 if (n-1)%2==0 else 1);b=4 if j==0 else (j-1)//2
    path=[a,sgn,"STOP"] if j==0 else [a,sgn,b,(-1 if (j-1)%2==0 else 1)]
    depth,chance,var=(1 if j==0 else 2),(F(1) if j==0 else F(1,2)),45*c+5*n+b
    mu=node_laws[0][a]*node_laws[n][b]*chance/2
   need(leaf["path"]==path and leaf["depth"]==depth and leaf["structural_complete"] is True and leaf["terminal_status"]=="complete"
        and F(leaf["count"],1024)==mu,"complete original leaf path/law")
   ids=leaf["payload_ids"];need(len(ids)==4 and all(type(j)is int and 0<=j<76 for j in ids),"payload binding")
   payload=[tree["payloads"][j] for j in ids];q=[rat(x["quality"]) for x in payload]
   need([x["mode"] for x in payload]==list(MODES) and all(x["structural_complete"] is True for x in payload) and all(0<=x<=1 for x in q),"same physical quality")
   mapped=mapping["leaves"][73*c+i]
   need(mapped["context"]==c and mapped["leaf"]==i and mapped["path"]==path and mapped["variable"]==var and rat(mapped["chance"])==chance
        and [rat(x) for x in mapped["quality"]]==q and mapped["reward_q32_raw"]==leaf["reward_q32_raw"],"original mapped leaf")
   reward=sum(q)/8+min(q)/2-F((10,15,19)[depth],64);value=leaf["reward_q32_raw"]
   need(type(value)is int and 0<=value<=Q32 and rat(leaf["reward"])==reward and abs(F(value,Q32)-reward)<=F(1,2*Q32),"original net Q32 payoff")
   quality.append(q);phi.append(F(value,Q32));paths.append(path);baseline.append(mu)
  need(sum(baseline)==1 and min(baseline)>0,"complete original Hamilton law")
  kappa=[floors[c,m] for m in range(4)];scales=[max(q[m] for q in quality)-min(q[m] for q in quality) for m in range(4)]
  need(scales[0]==0 and all(x>0 for x in scales[1:]) and quality[0][0]==kappa[0],"constant text and active rows")
  problems.append({"context":c,"paths":paths,"quality":quality,"phi":phi,"groups":list(groups.values()),"kappa":kappa,"scales":scales,"baseline":baseline})
 need(len(seen)==64,"original public alias count")
 OBSERVED["catalogue"]={"contexts":8,"leaves":584,"public_groups_per_context":7,"original_quality_rows":32,"Hamilton_reference_is_not_class_membership":True}
 return problems,mapping


def tick(name):
 need(COUNTS[name]<CAPS[name],"pre-work cap: "+name);COUNTS[name]+=1
def canonical(value):
 return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def publish(directory,name,value):
 global UNSEALED
 work(True);need(not UNSEALED and name in OUTPUTS and name not in {r["name"] for r in WRITTEN},"fresh named output")
 raw=canonical(value)
 need(len(raw)<=1<<20 and sum(r["bytes"] for r in WRITTEN)+len(raw)<=4<<20,"output byte caps")
 UNSEALED=True
 with (directory/name).open("xb") as file:
  need(file.write(raw)==len(raw),"complete output write");file.flush();os.fsync(file.fileno())
 need((directory/name).read_bytes()==raw,"whole output readback")
 WRITTEN.append({"name":name,**ident(raw)});UNSEALED=False
def load(spec):
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_AFTER_GAP_LINK_NORMAL_K16_ONE_LP","fixed request")
 need(spec["source"]["path"]==str(Path(__file__).resolve()) and set(spec["files"])==set(FIXED),"fixed roles and own source")
 need(spec["grid"]=={"K":16,"include_zero":True,"include_one":True,"adaptation":False},"fixed tangent grid")
 READS["source"]=(spec["source"],read(spec["source"]))
 for role,expected in FIXED.items():
  pin=spec["files"][role];need((pin["bytes"],pin["sha256"])==expected,"fixed identity: "+role)
  READS[role]=(pin,read(pin))
 need(sum(len(raw) for _,raw in READS.values())<=6<<20,"joint input bound")
 return {role:parse(raw) for role,(pin,raw) in READS.items() if Path(pin["path"]).suffix==".json"}
def admit_previous(data):
 normal=data["previous_normal"];end=parse(normal["terminal"]["output"])
 actual={name:READS["previous:"+name][1] for name in PREVIOUS_NAMES}
 status="COMPLETE_INDEPENDENT_V3_LINK_AND_ONE_UPPER_TIGHTENING"
 need(normal["state"]=="NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and
      normal["terminal"]["exit_code"]==end["exit_code"]==end["primary"]["exit_code"]==0 and
      end["status"]==end["primary"]["status"]==status and end["publication_complete"] is True and
      end["files"]==8 and end["bytes"]==sum(map(len,actual.values())),"actual gap-link normal exit0")
 need(normal["all_manifest_bytes_verified"] is True and normal["original_results_preserved"] is True and
      len(normal["artifacts"])==8 and {r["name"] for r in normal["artifacts"]}==set(PREVIOUS_NAMES),"all previous artifacts")
 for entry in normal["artifacts"]:
  need({k:entry[k] for k in ("bytes","sha256","git_blob")}==ident(actual[entry["name"]]) and
       entry["path"]==READS["previous:"+entry["name"]][0]["path"],"previous normal full member identity")
 manifest=data["previous:MANIFEST.json"]
 need(manifest["manifest_excludes_itself"] is True and len(manifest["files"])==7 and
      {r["name"] for r in manifest["files"]}==set(PREVIOUS_NAMES)-{"MANIFEST.json"},"previous manifest namespace")
 for entry in manifest["files"]:
  need({k:entry[k] for k in ("bytes","sha256","git_blob")}==ident(actual[entry["name"]]),"previous manifest member")
 request=data["previous_input"];source=READS["previous_source"][0];admission=data["previous:ADMISSION.json"]
 need(request["source"]==source and admission["input_pins"]=={"checker_source":source,**request["files"]},
      "previous executed source and input binding")
 for role in ("bundle","coupled_matrix","coupled_audit_report","coupled_audit_final"):
  need(request["files"][role]==READS[role][0],"same original data: "+role)
 result=data["previous:RESULT.json"];receipt=data["previous:RECEIPT.json"]
 need(result["exit_code"]==receipt["exit_code"]==0 and result["status"]==receipt["status"]==status and
      result["complete"] is True and receipt["all_input_postimages_verified"] is True and
      result["counts"]==receipt["counts"]==end["primary"]["counts"],"previous complete agreement")
 need(result["new_LP_calls"]==result["new_model_calls"]==0 and result["new_upper_inverse_calls"]==1 and
      result["Hamilton16_execution_class_covered"] is False and result["F32_deployment_blocker_closed"] is False,
      "previous scope unchanged")
 lower=data["previous:LOWER_CHECK.json"]
 need(lower["Hamilton16_reference_is_not_global_class_lower"] is True and len(lower["policies"])==4,"all previous policies")
 policies={r["label"]:r for r in lower["policies"]}
 need(set(policies)==set(LABELS)|{"original_Hamilton16_incumbent"},"same four policy labels")
 for label in LABELS:
  entry=policies[label]
  need(entry["all32_quality_pass"] is True and entry["all24_root_intervals_equal"] is True and
       entry["two_stage_real_shared_class_verified"] is True and set(entry["profiles"])==set(PROFILES),"real lower proven membership")
 need(policies["original_Hamilton16_incumbent"]["two_stage_real_shared_class_verified"] is False,"Hamilton reference excluded")
 prefix=data["previous:PREFIX_CHECK.json"]["records"]
 need(len(prefix)==2 and [r["profile"] for r in prefix]==["mean","implicit_cubic_q8over9"],"both trained prefixes retained")
 for entry in prefix:
  need(entry["whole_prefix_verified"] is True and len(entry["original32_minima"])==32 and len(entry["guarded24_minima"])==24 and
       all(rat(x)>=0 for x in entry["original32_minima"]+entry["guarded24_minima"]),"previous original and guarded prefix evidence")
 old=result["profile_gaps"];strength=data["previous:STRENGTHENED_BOUND.json"]["result"]
 need(len(old)==3 and [r["profile"] for r in old]==list(PROFILES) and strength["profile_gaps"]==old,"same three previous profile gaps")
 need(rat(strength["a"])==A and rat(strength["b"])==B and strength["mean_and_MV_upper_unchanged_no_extra_inverse"] is True,
      "same implicit parameters")
 for entry in old:
  name=entry["profile"];upper=rat(entry["strengthened_global_upper"]);linear=rat(entry["original_global_upper"])
  need(0<=upper<=linear<=1 and entry["Hamilton16_reference_used_as_class_lower"] is False and
       entry["exact_global_optimum_closed"] is False,"previous upper domain and scope")
  choices=entry["all_three_real_lower_choices"]
  need(len(choices)==3 and [x["label"] for x in choices]==list(LABELS),"same three real lower choices")
  lows=[]
  for choice in choices:
   lo,hi=map(rat,choice["value_interval"])
   need(0<=lo<=hi<=1 and choice["value_interval"]==policies[choice["label"]]["profiles"][name],"same exact lower interval")
   need(rat(choice["gap_upper_strengthened_B"])==upper-lo and upper>=lo,"previous exact gap identity");lows.append(lo)
  best=max(lows);label=choices[lows.index(best)]["label"]
  need(rat(entry["largest_proven_lower"])==best and entry["largest_proven_lower_label"]==label and
       list(map(rat,entry["certified_optimality_gap_interval"]))==[F(),upper-best],"previous best certified lower")
 need(rat(strength["selected_strengthened_upper"])==rat(old[2]["strengthened_global_upper"]),"Jensen bound binding")
 info={"status":status,"terminal":normal["terminal"],"artifacts":8,"bytes":sum(map(len,actual.values())),"profile_gaps":old,
       "all_original32_and24_guarded_prefixes_kept":True,"all_three_profiles_kept":True,
       "lower_intervals_reused_from_normal_independent_checker":True,"no_new_R_evaluation":True}
 OBSERVED["previous"]=info;return info
def sparse(raw,columns=360):
 out={}
 for term in raw["terms"]:
  need(type(term)is list and len(term)==3,"sparse term");j,n,d=term
  need(type(j)is int and 0<=j<columns and j not in out,"unique bounded sparse column")
  value=rat([n,d]);need(value!=0,"nonzero sparse term");out[j]=value
 return {"coeff":out,"rhs":rat(raw["rhs"])}
def row(coeff,rhs=F()):
 return {"coeff":{j:bound(v) for j,v in coeff.items() if v},"rhs":bound(rhs)}
def add_scaled(target,source,scale):
 for j,value in source.items():target[j]=target.get(j,F())+scale*value
def exact_row(r):
 return {"terms":[[j,*pair(v)] for j,v in sorted(r["coeff"].items())],"rhs":pair(r["rhs"])}
def float_row(r):
 return {"terms":[[j,float(v).hex()] for j,v in sorted(r["coeff"].items())],"rhs":float(r["rhs"]).hex()}
def transpose(rows,multipliers):
 need(len(rows)==len(multipliers),"transpose dimensions");out=[F() for _ in range(N)]
 for r,m in zip(rows,multipliers):
  if m:
   for j,value in r["coeff"].items():out[j]+=value*m
 return [bound(x) for x in out]
def exact_objective(E,G,y,z):
 return bound(sum((r["rhs"]*v for r,v in zip(E,y)),F())-sum((r["rhs"]*v for r,v in zip(G,z)),F()))

def build(data,problems,mapping):
 work();matrix=data["coupled_matrix"];audit=data["coupled_audit_report"];final=data["coupled_audit_final"]
 need(audit["coupled_matrix_sha256"]==READS["coupled_matrix"][0]["sha256"] and
      audit["original_matrix_fully_retained"] is True and final["passed"] is True and final["exit_code"]==0,
      "original coupled matrix audit")
 need((len(matrix["variables"]),len(matrix["E"]),len(matrix["F"]))==(360,232,2112),"fixed original shape")
 need(matrix["variables"]==mapping["variables"] and matrix["E"][:112]==mapping["equalities"] and
      matrix["F"][:392]==mapping["greater_equal_inequalities"],"complete original rows retained")
 need({r["kind"] for r in matrix["E"]}=={"flow","alias","feature_alias"} and
      {r["kind"] for r in matrix["F"]}=={"minmass","quality","ratio21","shared_root_lipschitz"} and
      all(r["kind"]=="shared_root_lipschitz" for r in matrix["F"][1832:]),"original necessary row kinds only")
 E=[sparse(r) for r in matrix["E"]];original=[sparse(r) for r in matrix["F"]]
 flows=[];mass=[];group_data=[];root_payoffs=[]
 for c,problem in enumerate(problems):
  work();indices=[]
  for n in range(9):
   want={45*c+5*n+j:F(1) for j in range(5)}
   if n:want[45*c+(n-1)//2]=F(-1,2)
   matches=[i for i,r in enumerate(E) if matrix["E"][i]["kind"]=="flow" and
            r["coeff"]==want and r["rhs"]==(F() if n else F(1))]
   need(len(matches)==1,"unique original flow row");indices.append(matches[0])
  flows.append(indices);H={}
  for index in indices:add_scaled(H,E[index]["coeff"],F(1))
  H=row(H)["coeff"];leaf_rows=[];leaf_total={}
  for i,leaf in enumerate(mapping["leaves"][73*c:73*(c+1)]):
   j=leaf["variable"];chance=rat(leaf["chance"])
   need(leaf["context"]==c and leaf["leaf"]==i and F(leaf["reward_q32_raw"],Q32)==problem["phi"][i],"same exact terminal mapping")
   leaf_rows.append({j:chance});add_scaled(leaf_total,{j:chance},F(1))
  need(H==row(leaf_total)["coeff"] and sum(E[i]["rhs"] for i in indices)==1,"nine flow sum equals total leaf probability")
  mass.append(H);root_payoffs.append(row({j:v*problem["phi"][0] for j,v in leaf_rows[0].items()})["coeff"])
  groups=[]
  for g,leaves in enumerate(problem["groups"]):
   W={};S={}
   for i in leaves:add_scaled(W,leaf_rows[i],F(1));add_scaled(S,leaf_rows[i],problem["phi"][i])
   W=row(W)["coeff"];S=row(S)["coeff"]
   need(all(0<=S.get(j,F())<=v for j,v in W.items()) and set(S)<=set(W),"group first moment between zero and mass")
   groups.append({"context":c,"group":g,"leaves":leaves,"z_index":360+7*c+g,"W":W,"S":S})
  need(len(groups)==7,"all seven public groups");group_data.append(groups)
 need(sum(r["kind"]=="flow" for r in matrix["E"])==72,"all72 flow rows")
 numeric=[];transforms=[];quality_keys=set()
 for index,(metadata,r) in enumerate(zip(matrix["F"],original)):
  if metadata["kind"]!="quality":numeric.append(r);continue
  tick("quality_rows");c,m=metadata["context"],metadata["modality"]
  need((c,m) not in quality_keys and 0<=c<8 and 0<=m<4,"unique original quality row");quality_keys.add((c,m))
  q=problems[c];kappa=q["kappa"][m];span=q["scales"][m];scale=span if span else F(1);expected={}
  for i,leaf in enumerate(mapping["leaves"][73*c:73*(c+1)]):
   add_scaled(expected,{leaf["variable"]:rat(leaf["chance"])},q["quality"][i][m])
  need(r==row(expected,kappa) and span>=0,"direct original physical32 quality reconstruction")
  coefficients=dict(r["coeff"]);add_scaled(coefficients,mass[c],-kappa)
  transformed=row({j:v/scale for j,v in coefficients.items()})
  need(r["rhs"]-kappa*sum(E[j]["rhs"] for j in flows[c])==0,"centered quality rhs zero")
  numeric.append(transformed)
  transforms.append({"index":index,"context":c,"modality":m,"scale":scale,"kappa":kappa,"flow":flows[c]})
 need(quality_keys=={(c,m) for c in range(8) for m in range(4)} and len(transforms)==32,"all32 quality rows and no extra guard")
 cuts=[];cut_records=[]
 for c,groups in enumerate(group_data):
  work()
  for g,entry in enumerate(groups):
   for j in range(K+1):
    t=F(j,K);D=bound(A+3*B*t*t);C=bound(2*B*t*t*t)
    coefficients=dict(entry["S"]);add_scaled(coefficients,entry["W"],C);coefficients[entry["z_index"]]=-D
    made=row(coefficients);tick("cut_rows");cuts.append(made)
    cut_records.append({"kind":"inner","context":c,"group":g,"grid_index":j,**exact_row(made)})
  for j in range(K+1):
   t=F(j,K);D=bound(A+3*B*t*t);C=bound(2*B*t*t*t);coefficients=dict(root_payoffs[c])
   for entry in groups:coefficients[entry["z_index"]]=F(1)
   coefficients[416+c]=-D;made=row(coefficients,-C);tick("cut_rows");cuts.append(made)
   cut_records.append({"kind":"root","context":c,"grid_index":j,**exact_row(made)})
 upper=[]
 for j in range(N):tick("upper_rows");upper.append(row({j:F(-1)},F(-1)))
 G=original+cuts+upper;numeric+=cuts+upper
 need(len(E)==232 and len(G)==len(numeric)==3624 and len(cuts)==1088 and len(upper)==424,"complete fixed lifted matrix")
 need(all(G[3200+j]==row({j:F(-1)},F(-1)) for j in range(N)),"all424 original-scale unit upper rows")
 objective=[F()]*416+[F(1,8)]*8
 grid_error=bound((1+1/A)*3*B/(4*A*K*K));need(grid_error==F(17,221184),"exact variance-free grid error")
 for j in range(K+1):
  t=F(j,K);need(0<=t<=1 and A+3*B*t*t>=A,"fixed tangent domain")
 report={"variables":N,"original_occupancies":360,"group_z":56,"root_U":8,"equalities":232,
   "original_F_rows":2112,"cut_rows":1088,"unit_upper_rows":424,"total_F_rows":3624,
   "original_coupled_matrix":READS["coupled_matrix"][0],"base_columns_padded_with_zero":64,
   "variable_order":{"u":[0,360],"z":[360,416],"U":[416,424],"z_index":"360+7*context+public_group"},
   "grid":[pair(F(j,K)) for j in range(K+1)],"a":pair(A),"b":pair(B),"all_exact_cuts":cut_records,
   "unit_upper_rule":{"first_F_row":3200,"rows":424,"column_j_row":"-x_j >= -1"},
   "objective_terms":[[j,"1","8"] for j in range(416,424)],"nonnegative_variables":True,
   "public_groups":[{"context":c,"groups":p["groups"]} for c,p in enumerate(problems)],
   "quality_transforms":[{**t,"scale":pair(t["scale"]),"kappa":pair(t["kappa"])} for t in transforms],
   "A_tau_delta_gamma_rows_added":0,"no_altered_quality_support_or_profiles":True,
   "exact_E_sha256":hashlib.sha256(canonical([exact_row(r) for r in E])).hexdigest(),
   "exact_F_sha256":hashlib.sha256(canonical([exact_row(r) for r in G])).hexdigest(),
   "numeric_E_binary64_sha256":hashlib.sha256(canonical([float_row(r) for r in E])).hexdigest(),
   "numeric_F_preconditioned_binary64_sha256":hashlib.sha256(canonical([float_row(r) for r in numeric])).hexdigest(),
   "linprog_uses_Aub_minus_F_and_bub_minus_f":True,"only_objective":"implicit_cubic_q8over9",
   "variance_free_grid_error_bound":pair(grid_error),"grid_error_is_not_original_gap_or_dual_error":True}
 return {"E":E,"F":G,"numeric_F":numeric,"transforms":transforms,"objective":objective,"report":report}
def matrix_to_scipy(rows,sign,np,coo_matrix):
 ii=[];jj=[];values=[]
 for i,r in enumerate(rows):
  for j,v in sorted(r["coeff"].items()):
   x=sign*float(v);need(math.isfinite(x),"finite numeric coefficient");ii.append(i);jj.append(j);values.append(x)
 rhs=[sign*float(r["rhs"]) for r in rows];need(all(math.isfinite(x) for x in rhs),"finite numeric rhs")
 return coo_matrix((np.array(values,dtype=np.float64),(ii,jj)),shape=(len(rows),N)).tocsr(),np.array(rhs,dtype=np.float64)
def finite_hex_vector(value,length):
 if value is None:return None
 try:values=[float(x) for x in value]
 except (TypeError,ValueError,OverflowError):return None
 if len(values)!=length or not all(math.isfinite(x) for x in values):return None
 return [x.hex() for x in values]
def propose(problem,np,coo_matrix,linprog):
 work();Aeq,beq=matrix_to_scipy(problem["E"],1,np,coo_matrix)
 Aub,bub=matrix_to_scipy(problem["numeric_F"],-1,np,coo_matrix)
 objective=np.array([-float(x) for x in problem["objective"]],dtype=np.float64)
 began_wall,began_cpu=time.monotonic(),time.process_time();result=None;exception=None
 with warnings.catch_warnings(record=True) as seen:
  warnings.simplefilter("always")
  try:
   tick("solver_entered")
   result=linprog(objective,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=beq,bounds=[(0,None)]*N,
                  method="highs-ds",options=dict(OPTIONS))
   tick("solver_returned")
  except Exception as error:exception={"type":type(error).__name__,"message":str(error)[:2048]}
  warn=[{"category":type(w.message).__name__,"message":str(w.message)} for w in seen]
 record={"objective":"implicit_cubic_q8over9","method":"highs-ds","options":dict(OPTIONS),"K":16,
   "warnings":warn,"exception":exception,"CPU_seconds":time.process_time()-began_cpu,
   "wall_seconds":time.monotonic()-began_wall,"solver_fun_is_not_exact_bound":True,"result":None}
 if result is not None:
  eq=getattr(result,"eqlin",None);ineq=getattr(result,"ineqlin",None);fun=getattr(result,"fun",None)
  record["result"]={"status":int(result.status),"success":bool(result.success),"message":str(result.message)[:2048],
   "nit":int(result.nit),"min_fun_hex":None if fun is None or not math.isfinite(float(fun)) else float(fun).hex(),
   "x_hex":finite_hex_vector(getattr(result,"x",None),N),
   "equality_marginals_hex":finite_hex_vector(getattr(eq,"marginals",None),232),
   "inequality_marginals_hex":finite_hex_vector(getattr(ineq,"marginals",None),3624),
   "equality_residuals_hex":finite_hex_vector(getattr(eq,"residual",None),232),
   "inequality_residuals_hex":finite_hex_vector(getattr(ineq,"residual",None),3624)}
 OBSERVED["numerical"]=record
 for warning in warn:
  text=warning["message"]
  need(text.startswith("Unrecognized options detected:") and "'threads': 1" in text and "'parallel': False" in text and
       text.endswith("These will be passed to HiGHS verbatim."),"only known explicit single-thread option warning")
 if exception is not None:raise Limited("solver_exception:"+exception["type"])
 work();out=record["result"]
 if out is None or out["status"]!=0 or not out["success"]:raise Limited("solver_not_success_no_new_certificate")
 if out["equality_marginals_hex"] is None or out["inequality_marginals_hex"] is None:
  raise Limited("missing_finite_marginals_no_new_certificate")
 return out

def certify(problem,numeric):
 work();E,G,Fp=problem["E"],problem["F"],problem["numeric_F"];objective=problem["objective"]
 yp=[-F.from_float(float.fromhex(x)) for x in numeric["equality_marginals_hex"]]
 unprojected=[-F.from_float(float.fromhex(x)) for x in numeric["inequality_marginals_hex"]]
 zp=[max(F(),v) for v in unprojected];y=list(yp);z=list(zp)
 for transform in problem["transforms"]:
  index=transform["index"];z[index]=bound(z[index]/transform["scale"])
  for j in transform["flow"]:y[j]+=transform["kappa"]*z[index]
 y=list(map(bound,y));z=list(map(bound,z));need(all(v>=0 for v in z),"all original-scale nonnegative multipliers")
 numeric_left=[bound(e-f) for e,f in zip(transpose(E,yp),transpose(Fp,zp))]
 original_left=[bound(e-f) for e,f in zip(transpose(E,y),transpose(G,z))]
 for actual,expected in zip(original_left,numeric_left):
  tick("scale_columns");need(actual==expected,"exact per-column quality-scale dual identity")
 before=[bound(v-c) for v,c in zip(original_left,objective)]
 prior_objective=exact_objective(E,Fp,yp,zp);before_bound=exact_objective(E,G,y,z)
 need(before_bound==prior_objective,"exact quality-scale dual objective identity")
 epsilon=[]
 for j,value in enumerate(before):
  tick("repair_columns");need(G[3200+j]==row({j:F(-1)},F(-1)),"corresponding unit-upper repair row")
  eps=bound(max(F(),-value));epsilon.append(eps);z[3200+j]=bound(z[3200+j]+eps)
 after=[bound(e-f-c) for e,f,c in zip(transpose(E,y),transpose(G,z),objective)]
 for j,value in enumerate(after):
  tick("repair_columns");need(value==before[j]+epsilon[j] and value>=0,"every repaired original column")
 upper=exact_objective(E,G,y,z);increment=bound(sum(epsilon,F()))
 need(upper-before_bound==increment and all(v>=0 for v in z),"unit-upper exact objective repair")
 tick("dual_certificates")
 result={"valid":True,"objective":"implicit_cubic_q8over9","a":pair(A),"b":pair(B),"K":16,
   "solver_success_required_but_not_used_as_exact_bound":True,"variables":N,"original_E_rows":232,"original_F_plus_cuts_bounds":3624,
   "negative_numeric_z_clipped":sum(v<0 for v in unprojected),"y_original":[pair(v) for v in y],
   "z_original_repaired":[pair(v) for v in z],"columns_before_repair":[pair(v) for v in before],
   "epsilon_per_variable":[pair(v) for v in epsilon],"columns_after_repair":[pair(v) for v in after],
   "bound_before_repair":pair(before_bound),"repair_increment":pair(increment),"certified_tangent_upper":pair(upper),
   "quality_scale_all424_columns_equal":True,"quality_scale_objective_equal":True,"all424_upper_rows_verified":True,
   "all424_final_columns_nonnegative":True,"all_multipliers_nonnegative":True,
   "variance_free_grid_error_bound":pair(F(17,221184)),"grid_error_does_not_bound_solver_dual_suboptimality":True,
   "exact_LP_optimum_proved":False,"original_shared_NDU_global_optimum_proved":False}
 OBSERVED["certificate"]=result;return upper
def gap_table(previous,new_upper=None):
 rows=[]
 for old in previous["profile_gaps"]:
  name=old["profile"];previous_upper=rat(old["strengthened_global_upper"])
  selected=previous_upper if name!="implicit_cubic_q8over9" or new_upper is None else min(previous_upper,new_upper)
  choices=[]
  for entry in old["all_three_real_lower_choices"]:
   lo,hi=map(rat,entry["value_interval"]);need(selected>=lo,"certified upper dominates proved feasible lower")
   choices.append({"label":entry["label"],"value_interval":entry["value_interval"],
    "certified_optimality_gap_interval":[pair(F()),pair(bound(selected-lo))],
    "upper_minus_candidate_value_interval":[pair(bound(selected-hi)),pair(bound(selected-lo))],
    "difference_interval_is_not_a_positive_optimality_gap_lower_bound":True})
  largest=max(rat(c["value_interval"][0]) for c in choices)
  label=next(c["label"] for c in choices if rat(c["value_interval"][0])==largest)
  rows.append({"profile":name,"original_linear_upper":old["original_global_upper"],
   "previous_Jensen_or_original_upper":old["strengthened_global_upper"],
   "new_tangent_certificate_upper":pair(new_upper) if name=="implicit_cubic_q8over9" and new_upper is not None else None,
   "selected_global_upper":pair(selected),"strict_upper_improvement":selected<previous_upper,
   "upper_reduction":pair(bound(previous_upper-selected)),"largest_proven_lower":pair(largest),
   "largest_proven_lower_label":label,"certified_optimality_gap_interval":[pair(F()),pair(bound(selected-largest))],
   "all_three_real_lower_choices":choices,"Hamilton16_reference_used_as_class_lower":False,
   "mean_and_MV_prior_certificate_reused":name!="implicit_cubic_q8over9",
   "original_shared_NDU_global_optimum_proved":False})
 return rows
def limits():
 need(sys.platform=="linux" and sys.version_info[:3]==(3,12,16) and sys.flags.isolated and sys.dont_write_bytecode,"frozen Python")
 observed={}
 for name,soft,hard in (("CPU",30,31),("AS",536870912,536870912),("FSIZE",1048576,1048576),("NOFILE",64,64),("CORE",0,0)):
  kind=getattr(resource,"RLIMIT_"+name);a,b=resource.getrlimit(kind);hard=hard if b==resource.RLIM_INFINITY else min(hard,b)
  soft=min(soft,hard) if a==resource.RLIM_INFINITY else min(soft,hard,a);resource.setrlimit(kind,(soft,hard));observed[name]=list(resource.getrlimit(kind))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});nice=os.getpriority(os.PRIO_PROCESS,0)
 if nice<15:os.nice(15-nice)
 before={k:os.environ.get(k) for k in THREADS}
 for k in THREADS:os.environ[k]="1"
 signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(45)
 need(importlib.metadata.version("numpy")=="2.3.5" and importlib.metadata.version("scipy")=="1.17.0","frozen solver packages")
 return {"python":sys.version,"executable":sys.executable,"numpy":"2.3.5","scipy":"1.17.0","limits":observed,
   "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),"thread_env_before":before,
   "thread_env_after":{k:os.environ[k] for k in THREADS},"alarm_seconds":45,"work_CPU_seconds":25,"work_wall_seconds":40,
   "sealing_CPU_seconds":28,"sealing_wall_seconds":43,"wall_START_after_stdlib_imports":True,"cgroup":False,"external_watchdog":False}
def main():
 directory=None;owned=False;runtime=None;previous=None;problem=None;all_postimages=False
 status,reason,exit_code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();body=sys.stdin.buffer.read(32769);need(len(body)<=32768,"stdin byte bound");spec=parse(body)
  data=load(spec);directory=Path(spec["output"])
  need(directory.is_absolute() and ".." not in directory.parts and not directory.exists() and
       not any(x.is_symlink() for x in (directory,*directory.parents)),"fresh absolute no-symlink output")
  directory.mkdir(mode=0o700);owned=True;previous=admit_previous(data)
  problems,mapping=catalogue(READS["bundle"][1])
  publish(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{role:pin for role,(pin,_) in READS.items()},
   "runtime":runtime,"previous_normal":{k:v for k,v in previous.items() if k!="profile_gaps"},"catalogue":OBSERVED["catalogue"],
   "scope":"fixed original catalog/public filtration; box4 exact-real continuous shared-head class",
   "Hamilton16_execution_class_covered":False,"F32_deployment_closed":False,"original32_kappa_unchanged":True,
   "delta_gamma_and_P15_lower_evidence_unchanged":True,"original_three_profiles_retained":True,
   "project_source_imports":0,"new_model_R_inverse_calls":0,"K":16,"maximum_HiGHS_calls":1})
  problem=build(data,problems,mapping)
  publish(directory,"LP_SYSTEM.json",{"schema":SCHEMA+".system",**problem["report"]})
  import numpy as np
  import scipy
  from scipy.sparse import coo_matrix
  from scipy.optimize import linprog
  need(np.__version__=="2.3.5" and scipy.__version__=="1.17.0","actual imported versions")
  numerical=propose(problem,np,coo_matrix,linprog);upper=certify(problem,numerical)
  OBSERVED["profile_gaps"]=gap_table(previous,upper)
  need(COUNTS["solver_entered"]==COUNTS["solver_returned"]==COUNTS["dual_certificates"]==1 and
       COUNTS["quality_rows"]==32 and COUNTS["cut_rows"]==1088 and COUNTS["upper_rows"]==424 and
       COUNTS["scale_columns"]==424 and COUNTS["repair_columns"]==848,"complete finite work menu")
  for pin,raw in READS.values():need(read(pin)==raw,"all original input postimages")
  all_postimages=True;status,exit_code="COMPLETE_ONE_TANGENT_LP_AND_EXACT_GLOBAL_GAPS",0
 except Rejected as error:status,reason="REJECTED_INPUT_OR_INVARIANT",str(error)
 except (Limited,MemoryError,TimeoutError) as error:status,reason="UNKNOWN_RESOURCE_OR_SOLVER_PREFIX",type(error).__name__+":"+str(error)
 except OSError as error:status,reason="UNKNOWN_IO",type(error).__name__+":"+str(error)
 except Exception as error:status,reason="UNKNOWN_IMPLEMENTATION",type(error).__name__+":"+str(error)
 if exit_code!=0 and previous is not None:
  try:OBSERVED["profile_gaps"]=gap_table(previous)
  except Exception:OBSERVED["profile_gaps"]=None
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("not sealable")
  publish(directory,"NUMERICAL.json",{"schema":SCHEMA+".numerical","record":OBSERVED["numerical"]})
  publish(directory,"LOWER.json",{"schema":SCHEMA+".lower","previous_normal_accepted":previous is not None,
   "same_three_profile_lower_intervals":None if previous is None else previous["profile_gaps"],
   "lower_values_reused_not_recomputed":True,"new_R_or_inverse_calls":0,"Hamilton_reference_excluded":True})
  publish(directory,"CERTIFICATES.json",{"schema":SCHEMA+".certificate","record":OBSERVED["certificate"],
   "new_certificate_accepted_for_current_run":exit_code==0,"fallback_only_previous_bound":exit_code!=0 and previous is not None})
  publish(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"complete":exit_code==0,
   "new_exact_tangent_certificate_accepted":exit_code==0,"profile_gaps":OBSERVED["profile_gaps"],
   "fallback_only_previous_proved_bounds":exit_code!=0 and previous is not None,
   "original_results_and_three_profiles_preserved":True,"original32_kappa_and_lower_delta_gamma_unchanged":True,
   "variance_free_grid_error_bound":pair(F(17,221184)),"grid_error_is_not_original_gap_or_dual_error":True,
   "scope":"fixed-catalog box4 exact-real continuous shared-head class","Hamilton16_execution_class_covered":False,
   "F32_deployment_blocker_closed":False,"original_shared_NDU_global_optimum_proved":False,"adopted":False,
   "normal_exit0_eight_outputs_required":True,"no_retry_or_adaptive_grid":True})
  publish(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,
   "CPU_seconds":time.process_time(),"wall_seconds":time.monotonic()-START,
   "maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
   "all_input_postimages_verified":all_postimages,"new_HiGHS_calls":COUNTS["solver_entered"],"SLSQP_calls":0,
   "model_encoder_generator_BP_sampling_calls":0,"project_source_imports":0,"new_R_calls":0,"new_inverse_calls":0,
   "count_scope":"explicit checks and calls; not all native or Fraction operations"})
  publish(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}=={r["name"] for r in WRITTEN},"exact output namespace")
  need(exit_code!=0 or len(WRITTEN)==8,"normal completion requires all eight outputs");complete=True
 except Exception as error:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(error).__name__+":"+str(error),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,"publication_complete":complete,
                   "files":len(WRITTEN),"bytes":sum(r["bytes"] for r in WRITTEN)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":raise SystemExit(main())
