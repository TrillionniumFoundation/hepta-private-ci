"""One fixed560-row root subset TV extension of the accepted inner-variance LP.
ROOT is the sole launcher. No original project or candidate source is imported.
The original matrix,32kappa,all three profiles and current strict lower stay fixed.
A normal numeric LP is only a proposal; the original-scale full rational dual is the proof.
"""
import hashlib, importlib.metadata, io, json, math, os, resource, signal, stat, sys, time, warnings, zipfile
from fractions import Fraction as F
from pathlib import Path
from itertools import combinations

SCHEMA="hepta.root-subset-tv-upper.v1"
FIXED={"bundle":[670503,"74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"],"matrix":[378114,"1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7"],"audit_report":[99403,"3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab"],"audit_final":[467,"3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695"],"transport_system":[520628,"73166d9b485a0954e73d538d1ca389316e21da1642d20edee484b499023ad8c6"],"upper_normal":[11707,"d96a969ae5b3dd7b0ea414d736585eea81fc463eebd106b64129dce96a7a78fb"],"upper_result":[66602,"c253c1f6f0567befa0845d8fafd3ccd7c3b111408fc31737178945b7a8e093d5"],"strict_normal":[10497,"5012bdfcc9ec413773de718760466143449d08c0599c6caaa0d7b85e92b1bd38"],"strict_result":[26878,"6ad69ebb490b26580f4371c2dfe88fd3a0c146b4a6a387e5e5070485fb237464"],"transport_normal":[7165,"44ea71ca84995193d77c63dcea0cc3b5560852f995865bb2708ae5cc6aa0f48c"],"root_floors":[3196,"cee8061b6bb0bdc9b147e75ab7953c4c4646b270f883dd5d5cb34639547c13ce"],"subset_theory":[11637,"4c36252b349c92d676fd2dc0f75940f027e5876c66d6cc0d7e762f762158a7b7"],"subset_adapter":[7142,"4b4e954c8a1a919c18ba14e4071f9dfe62f0c9ad8500b53caf51c4aea40e6c76"]}
CHECKPOINT="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
MODES=("text","image","audio","video")
PROFILES=("mean","recursive_mean_variance","implicit_cubic_q8over9")
THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS",
         "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS")
OPTIONS={"time_limit":4.0,"maxiter":10000,"presolve":True,"primal_feasibility_tolerance":1e-9,
         "dual_feasibility_tolerance":1e-9,"threads":1,"parallel":False}
OUTPUTS=("ADMISSION.json","LP_SYSTEM.json","NUMERICAL.json","LOWER.json","CERTIFICATES.json",
         "RESULT.json","RECEIPT.json","MANIFEST.json")
N=424;Q=1<<32;K=16;A=F(9,8);B=F(1,64)
CAPS={"archive_members":16,"physical_nodes":72,"physical_leaves":584,"base_rows":2344,
      "retained_E":232,"retained_F":2112,"old_LP_rows":3856,"root_state_words":128,
      "root_pairs":28,"distance_terms":448,"existing_singleton_rows":280,"new_subset_rows":560,
      "flow_rows":72,"quality_rows":32,"unit_upper_rows":424,"reused_rho_values":8,
      "solver_entered":1,"solver_returned":1,"scale_columns":424,"repair_columns":848,
      "dual_certificates":1,"profile_links":3,"gap_cases":9,"new_R_calls":0,
      "new_inverse_calls":0,"new_variance_cases":0,"model_calls":0,"project_imports":0}
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS,WRITTEN={},[]
OBSERVED={"catalogue":None,"previous":None,"numerical":None,"certificate":None,
          "system":None,"lower":None,"profile_gaps":None}
START=time.monotonic();CPU0=time.process_time()
class Rejected(Exception):pass
class Limited(Exception):pass
def need(ok,label):
 COUNTS["checks"]+=1
 if COUNTS["checks"]>1000000:raise Limited("fixed check cap")
 if not ok:raise Rejected(label)
def work(sealing=False):
 if time.process_time()-CPU0>(28 if sealing else 25) or time.monotonic()-START>(43 if sealing else 40):
  raise Limited("deadline")
def tick(name):
 need(COUNTS[name]<CAPS[name],"pre-work cap "+name);COUNTS[name]+=1
def bound(x):
 need(isinstance(x,F) and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=8192,"rational bit bound")
 return x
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
 return json.loads(raw,object_pairs_hook=unique,
                   parse_constant=lambda x:(_ for _ in ()).throw(Rejected(x)))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):
 return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()
def stamp(s):
 return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink"))
def read(pin,sealing=False):
 work(sealing);need(type(pin)is dict and set(pin)=={"path","bytes","sha256"},"pin fields");p=Path(pin["path"])
 need(p.is_absolute() and ".." not in p.parts and not any(x.is_symlink() for x in (p,*p.parents)),
      "absolute no-symlink input")
 need(type(pin["bytes"])is int and 0<pin["bytes"]<=2<<20,"bounded input size")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 with os.fdopen(fd,"rb") as stream:
  a=os.fstat(stream.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==pin["bytes"],"regular exact input")
  raw=stream.read(pin["bytes"]+1);b=os.fstat(stream.fileno())
 need(stamp(a)==stamp(b)==stamp(p.lstat()) and len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],
      "whole input bytes and unchanged seven-stat")
 return raw
def publish(directory,name,value,sealing=False):
 work(sealing);need(name in OUTPUTS and not any(r["name"]==name for r in WRITTEN),"one publication per file")
 raw=canonical(value);need(len(raw)<=1048576,"single output cap")
 with (directory/name).open("xb") as stream:stream.write(raw)
 need((directory/name).read_bytes()==raw,"complete output postimage")
 WRITTEN.append({"name":name,"bytes":len(raw),"sha256":sha(raw)})
def load(spec):
 need(spec["schema"]==SCHEMA+".input" and spec["fixed_menu"]==CAPS and spec["no_retry"]is True,"frozen input menu")
 need(set(spec["files"])==set(FIXED),"exact13 input roles")
 source=spec["source"];raw=read(source)
 need(Path(source["path"]).resolve()==Path(__file__).resolve(),"self source path")
 READS["source"]=(source,raw)
 data={}
 for role,pin in spec["files"].items():
  need((pin["bytes"],pin["sha256"])==tuple(FIXED[role]),"immutable role pin "+role)
  content=read(pin);READS[role]=(pin,content)
  if role not in ("bundle","subset_theory","subset_adapter"):data[role]=parse(content)
 return data


def accepted_normal(normal,role,name):
 need(normal["state"]=="NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and
      normal["terminal"]["exit_code"]==0 and normal["all_manifest_bytes_verified"]is True and
      normal["complete_output_namespace"]is True,"actual previous complete normal")
 found=[r for r in normal["artifacts"] if r["name"]==name]
 need(len(found)==1 and (found[0]["bytes"],found[0]["sha256"])==tuple(FIXED[role]),"normal binds actual "+role)
def admit_previous(data):
 accepted_normal(data["transport_normal"],"transport_system","LP_SYSTEM.json")
 accepted_normal(data["upper_normal"],"upper_result","RESULT.json")
 accepted_normal(data["upper_normal"],"root_floors","ROOT_FLOORS.json")
 normal=data["strict_normal"];prior=data["strict_result"];upper=data["upper_result"]
 need(normal["complete"]is True and normal["normal_exit_code"]==0 and
      normal["all_source_and_input_postimages_equal"]is True and
      normal["all_three_roles_pass_original32_kappa_and24_guard"]is True and
      normal["all_three_C_minus_A_strict_positive"]is True,"actual accepted strict heads")
 entries=[r for r in normal["files"] if r["name"]=="RESULT.json"]
 need(len(entries)==1 and (entries[0]["bytes"],entries[0]["sha256"])==tuple(FIXED["strict_result"]),
      "strict normal binds actual result")
 need(prior["status"]=="COMPLETE_THREE_ROLE_EXACT_REAL_INTERVAL_ASSESSMENT" and prior["exit_code"]==0 and
      prior["eligible_roles"]==["A","B","C"] and prior["all_roles_original_quality_pass"]is True and
      prior["optimizer_convergence_or_global_optimality_proved"]is False and
      upper["complete"]is True and upper["exit_code"]==0,"original accepted scientific scope")
 need([r["profile"] for r in upper["profile_gaps"]]==list(PROFILES) and
      [r["profile"] for r in prior["profile_bounds"]]==list(PROFILES),"all original profiles in order")
 floors=data["root_floors"]["result"];rho=[]
 need(floors["uniform_lower_bound_on_whole_original_P"]is True and
      floors["total_cells"]==3600 and floors["total_root_vertex_laws"]==240 and
      floors["original_shared_nonrectangular_restrictions_not_replaced_by_claimed_box_feasibility"]is True and
      len(floors["all_eight_contexts"])==8,"accepted uniform root floor provenance")
 for c,entry in enumerate(floors["all_eight_contexts"]):
  tick("reused_rho_values");value=rat(entry["exact_root_variance_floor"])
  need(entry["context"]==c and value>=0 and
       rat(data["upper_normal"]["root_floor_summary"][c]["exact_rho"])==value,"same old context rho")
  rho.append(value)
 total=bound(sum(rho,F()));root_D=bound(F(2,75)*total)
 need(total==rat(floors["sum_root_variance_floors"]) and root_D==rat(data["upper_normal"]["root_decrement"]),
      "same exact uniform Droot, not a new risk case")
 rows=[]
 for old,current in zip(upper["profile_gaps"],prior["profile_bounds"]):
  high=rat(old["selected_global_upper"]);low=rat(current["new_strongest_rigorous_lower"])
  need(high==rat(current["previous_global_upper_unchanged"]) and 0<=low<=high and
       current["strongest_lower_label"]=="C" and current["C_minus_A_ordering"]=="strictly_positive" and
       rat(current["C_minus_A_control_interval"]["lo"])>0,"same upper, fair control and accepted lower")
  need(rat(current["certified_optimality_gap_interval"]["lo"])==0 and
       rat(current["certified_optimality_gap_interval"]["hi"])==high-low,"same accepted gap")
  choices=current["new_role_intervals"];need([r["role"] for r in choices]==["A","B","C"],"all three fixed roles")
  for choice in choices:
   lo,hi=rat(choice["value_interval"]["lo"]),rat(choice["value_interval"]["hi"])
   need(choice["eligible_exact_real_head"]is True and 0<=lo<=hi<=1,"actual eligible strict interval")
  need(max(rat(r["value_interval"]["lo"]) for r in choices)==low,"old strongest rigorous lower")
  rows.append({"profile":current["profile"],"upper":high,"lower":low,"choices":choices,
               "C_minus_A":current["C_minus_A_control_interval"],
               "all9_old_reference_comparisons":current["all9_role_vs_old_reference_comparisons"]})
 OBSERVED["previous"]={"root_D":pair(root_D),"whole_original_P_uniform":True,"profiles":list(PROFILES),
  "root_upper_normal":READS["upper_normal"][0],"strict_lower_normal":READS["strict_normal"][0],
  "transport_normal":READS["transport_normal"][0],"new_R_inverse_model_variance_calls":0}
 OBSERVED["lower"]={"actual_roles":["A","B","C"],"all_original32_kappa_and24_guard_pass":True,
  "strict_receipt":READS["strict_normal"][0],"strict_result":READS["strict_result"][0],
  "new_training_or_interval_evaluation":False,
  "profiles":[{"profile":r["profile"],"accepted_lower":pair(r["lower"]),"all3_choices":r["choices"],
               "C_minus_A_interval":r["C_minus_A"],"all9_old_reference_comparisons":r["all9_old_reference_comparisons"]}
              for r in rows]}
 return rows,root_D

def finite_words(text,length):
 need(type(text)is str and len(text)==8*length,"F32 byte-word length");raw=bytes.fromhex(text)
 need(all((int.from_bytes(raw[4*i:4*i+4],"little")>>23)&255!=255 for i in range(length)),"finite F32 bit patterns")
 return raw

def catalogue(raw):
 expected={"INPUT_CONTRACT.json","audit.json","controller.json","mapping.json","policy_original.f32le","checkpoint.layout.json",
           "neural_media_model.original.py","neural_media_tree.original.py"}|{"tree_%02d.json"%c for c in range(8)}
 with zipfile.ZipFile(io.BytesIO(raw)) as archive:
  entries=archive.infolist()
  need(len(entries)==16 and {r.filename for r in entries}==expected and sum(r.file_size for r in entries)==2903455,
       "complete original archive")
  need(all(not r.is_dir() and not r.flag_bits&1 and r.file_size<=2<<20 and stat.S_IFMT(r.external_attr>>16)==stat.S_IFREG
           for r in entries),"bounded original members")
  members={}
  for entry in entries:tick("archive_members");members[entry.filename]=archive.read(entry)
 need(b"torch.softmax(1.5 * torch.tanh" in members["neural_media_model.original.py"],"original latent logit multiplier is 1.5")
 contract=parse(members["INPUT_CONTRACT.json"])
 need(contract["current_checkpoint"]==CHECKPOINT and contract["floor_checkpoint"]==FLOOR and contract["training_only"] is True and
      contract["development_used"] is False and set(contract["original_files"])==expected-{"INPUT_CONTRACT.json"},"original contract")
 for name,pin in contract["original_files"].items():
  need(len(members[name])==pin["bytes"] and hashlib.sha256(members[name]).hexdigest()==pin["sha256"],"whole member "+name)
 mapping=parse(members["mapping.json"]);control=parse(members["controller.json"])
 need(mapping["Q"]==Q and rat(mapping["global_context_probability"])==F(1,8) and len(mapping["leaves"])==584,
      "fixed Q32 and context prior")
 need(control["generator_checkpoint_sha256"]==CHECKPOINT and control["original_floor_checkpoint_sha256"]==FLOOR,"original checkpoints")
 floors={};seen={};problems=[];one=bytes.fromhex("0000803f");zero=bytes(4);half=bytes.fromhex("0000003f")
 for r in mapping["greater_equal_inequalities"]:
  if r["kind"]=="quality":
   key=(r["context"],r["modality"]);need(key not in floors,"unique original floor");floors[key]=rat(r["rhs"])
 need(set(floors)=={(c,m) for c in range(8) for m in range(4)},"all original32 floors")
 for c in range(8):
  work();tree=parse(members["tree_%02d.json"%c]);nodes=tree["policy_nodes"]
  need(len(nodes)==9 and len(tree["leaves"])==73 and len(tree["payloads"])==76 and len(tree["first_branches"])==8 and
       tree["all_canonical_paths_constructed"] is True and tree["integer_total"]==1024 and tree["failure_probability_count"]==0,"whole physical tree")
  root=finite_words(nodes[0]["state_f32_hex"],16);key=(len(root).to_bytes(8,"big")+root+(16).to_bytes(8,"big")+one*4).hex()
  public=control["domains"]["public_history"][key]["observations"];feature=control["domains"]["actor_feature"][key]["observations"]
  need(len(public)==len(feature)==9 and public[0]==key,"fixed public observation list")
  for n,node in enumerate(nodes):
   tick("physical_nodes");state=finite_words(node["state_f32_hex"],16);budget=one+zero if n==0 else half+half
   packed=state+budget+one*4
   need(node["remaining_refines"]==(2 if n==0 else 1) and node["legal_actions"]==list(range(5)) and
        node["completed_modalities"]==[True]*4 and feature[n]==packed.hex(),"exact node features without float math")
   need(hashlib.sha256(bytes.fromhex(public[n])).hexdigest()==node["public_history_sha256"],"public hash")
   signature=(state.hex(),2 if n==0 else 1,feature[n]);need(seen.setdefault(public[n],signature)==signature,"public alias binding")
  grouped={}
  for n,branch in enumerate(tree["first_branches"],1):
   need(branch["first_action"]==(n-1)//2 and branch["stop_leaf"]==1+9*(n-1) and
        branch["refine_leaves"]==[[2+9*(n-1)+2*a,3+9*(n-1)+2*a] for a in range(4)] and
        branch["public_key"]==nodes[n]["public_history_sha256"],"original branch partition")
   grouped.setdefault(public[n],[]).extend(range(1+9*(n-1),1+9*n))
  groups=list(grouped.values());need(len(groups)==7 and sorted(i for g in groups for i in g)==list(range(1,73)),"original seven public groups")
  phi=[];quality=[];leaf_maps=[];integer_total=0
  for i,leaf in enumerate(tree["leaves"]):
   tick("physical_leaves")
   if i==0:path,depth,column,chance=["STOP"],0,45*c+4,F(1)
   else:
    n,j=1+(i-1)//9,(i-1)%9;a=(n-1)//2;sgn=-1 if (n-1)%2==0 else 1
    action=4 if j==0 else (j-1)//2
    path=[a,sgn,"STOP"] if j==0 else [a,sgn,action,(-1 if (j-1)%2==0 else 1)]
    depth=1 if j==0 else 2;column=45*c+5*n+action;chance=F(1) if j==0 else F(1,2)
   need(leaf["path"]==path and leaf["depth"]==depth and leaf["structural_complete"] is True and
        leaf["terminal_status"]=="complete" and type(leaf["count"])is int and leaf["count"]>0,"physical leaf")
   integer_total+=leaf["count"];ids=leaf["payload_ids"]
   need(len(ids)==4 and all(type(j)is int and 0<=j<76 for j in ids),"four physical payloads")
   payloads=[tree["payloads"][j] for j in ids];values=[rat(p["quality"]) for p in payloads]
   need([p["mode"] for p in payloads]==list(MODES) and all(p["structural_complete"] is True for p in payloads) and
        all(0<=q<=1 for q in values),"physical quality support")
   record=mapping["leaves"][73*c+i];payoff=leaf["reward_q32_raw"];reward=sum(values)/8+min(values)/2-F((10,15,19)[depth],64)
   need(type(payoff)is int and 0<=payoff<=Q and rat(leaf["reward"])==reward and abs(F(payoff,Q)-reward)<=F(1,2*Q),"original Q32 payoff")
   need(record["context"]==c and record["leaf"]==i and record["path"]==path and record["variable"]==column and
        rat(record["chance"])==chance and [rat(x) for x in record["quality"]]==values and record["reward_q32_raw"]==payoff,"original mapped leaf")
   phi.append(F(payoff,Q));quality.append(values);leaf_maps.append((column,chance))
  need(integer_total==1024,"complete saved law count")
  scales=[max(q[m] for q in quality)-min(q[m] for q in quality) for m in range(4)]
  kappa=[floors[c,m] for m in range(4)]
  need(scales[0]==0 and all(s>0 for s in scales[1:]) and quality[0][0]==kappa[0],"text constant and active supports")
  problems.append({"context":c,"phi":phi,"quality":quality,"groups":groups,"leaves":leaf_maps,"kappa":kappa,"scales":scales,
                   "root_state_hex":root.hex(),"root_feature_hex":feature[0]})
 need(len(seen)==64,"same public alias count")
 OBSERVED["catalogue"]={"contexts":8,"leaves":584,"public_groups":56,"original_quality_rows":32,"binary64_model_calls":0}
 return problems,mapping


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



def exact_f32_word(raw):
 tick("root_state_words");bits=int.from_bytes(raw,"little");e=(bits>>23)&255;m=bits&((1<<23)-1)
 need(len(raw)==4 and e!=255,"one finite root feature word");sgn=-1 if bits>>31 else 1
 if e==0:return bound(F(sgn*m,1<<149))
 power=e-150;value=sgn*((1<<23)+m)
 return bound(F(value*(1<<power)) if power>=0 else F(value,1<<(-power)))

def build(data,problems,mapping):
 work();matrix=data["matrix"];system=data["transport_system"]["result"]
 need(data["audit_report"]["coupled_matrix_sha256"]==FIXED["matrix"][1] and
      data["audit_report"]["original_matrix_fully_retained"]is True and
      data["audit_final"]["passed"]is True and data["audit_final"]["exit_code"]==0,"original complete matrix audit")
 need((len(matrix["variables"]),len(matrix["E"]),len(matrix["F"]))==(360,232,2112) and
      matrix["variables"]==mapping["variables"] and matrix["E"][:112]==mapping["equalities"] and
      matrix["F"][:392]==mapping["greater_equal_inequalities"],"all physical original rows and columns")
 for index,variable in enumerate(matrix["variables"]):
  need(variable=={"index":index,"context":index//45,"node":(index%45)//5,"action":index%5},"physical column map")
 need({k:sum(r["kind"]==k for r in matrix["E"]) for k in ("flow","alias","feature_alias")}==
      {"flow":72,"alias":40,"feature_alias":120} and
      {k:sum(r["kind"]==k for r in matrix["F"]) for k in ("minmass","quality","ratio21","shared_root_lipschitz")}==
      {"minmass":360,"quality":32,"ratio21":1440,"shared_root_lipschitz":280},"original only necessary row kinds")
 baseE=[];baseF=[]
 for target,rows in ((baseE,matrix["E"]),(baseF,matrix["F"])):
  for raw in rows:tick("base_rows");target.append(sparse(raw))
 need(system["variables"]==N and system["E_rows"]==232 and system["F_rows"]==3624 and
      system["nonnegative_variables"]is True and system["same_whole_original_P"]is True and
      system["no_delta_gamma_P15_added"]is True and system["all952_replacements_equal"]is True and
      system["all424_unit_upper_rows_retained"]is True,"same accepted inner-variance outer relaxation")
 E=[];oldF=[]
 for target,rows in ((E,system["all_exact_E"]),(oldF,system["all_exact_new_F"])):
  for raw in rows:tick("old_LP_rows");target.append(sparse(raw,N))
 need(len(E)==232 and len(oldF)==3624,"whole old lifted row arrays")
 for index,expected in enumerate(baseE):
  tick("retained_E");need(E[index]==expected,"all232 original E retained")
 for index,expected in enumerate(baseF):
  tick("retained_F");need(oldF[index]==expected,"all2112 original F retained")
 need(system["objective_terms"]==[[j,"1","8"] for j in range(416,424)],"same original implicit upper objective")
 flows=[];masses=[]
 for c,p in enumerate(problems):
  indices=[];H={}
  for n in range(9):
   coeff={45*c+5*n+a:F(1) for a in range(5)}
   if n:coeff[45*c+(n-1)//2]=F(-1,2)
   wanted=row(coeff,F() if n else F(1))
   matches=[i for i,r in enumerate(baseE) if matrix["E"][i]["kind"]=="flow" and r==wanted]
   tick("flow_rows");need(len(matches)==1,"original exact physical flow");indices.append(matches[0])
  for index in indices:add_scaled(H,E[index]["coeff"],F(1))
  H=row(H)["coeff"];terminal={}
  for col,chance in p["leaves"]:add_scaled(terminal,{col:chance},F(1))
  need(H==row(terminal)["coeff"] and sum(E[i]["rhs"] for i in indices)==1,"nine flows equal complete terminal mass")
  flows.append(indices);masses.append(H)
 numeric=list(oldF);transforms=[];quality_keys=set()
 for index,(metadata,r) in enumerate(zip(matrix["F"],baseF)):
  if metadata["kind"]!="quality":continue
  tick("quality_rows");c,m=metadata["context"],metadata["modality"]
  need((c,m) not in quality_keys and 0<=c<8 and 0<=m<4,"unique physical quality")
  quality_keys.add((c,m));p=problems[c];expected={}
  for (col,chance),values in zip(p["leaves"],p["quality"]):add_scaled(expected,{col:chance},values[m])
  kappa=p["kappa"][m];span=p["scales"][m];scale=span if span else F(1)
  need(r==row(expected,kappa) and span>=0,"original32 quality reconstruction")
  coeff=dict(r["coeff"]);add_scaled(coeff,masses[c],-kappa)
  transformed=row({j:v/scale for j,v in coeff.items()})
  need(r["rhs"]-kappa*sum(E[j]["rhs"] for j in flows[c])==0,"same exact centered quality RHS")
  numeric[index]=transformed
  transforms.append({"index":index,"context":c,"modality":m,"scale":scale,"kappa":kappa,"flow":flows[c]})
 need(quality_keys=={(c,m) for c in range(8) for m in range(4)},"all32 original quality rows, no guards added")
 states=[];one=bytes.fromhex("0000803f")
 for p in problems:
  raw=finite_words(p["root_state_hex"],16)
  need(p["root_feature_hex"]==(raw+one+bytes(4)+one*4).hex(),"same root budget and masks")
  states.append([exact_f32_word(raw[4*i:4*i+4]) for i in range(16)])
 coupling=matrix["root_coupling"];audited=data["audit_report"]["rebuilt_root_pairs"]
 need(rat(coupling["coefficient"])==F(33,16) and coupling["new_rows"]==280 and
      len(coupling["pairs"])==len(audited)==28,"existing exact root coefficient")
 cuts=[];witnesses=[];pair_records=[]
 for k,(c,d) in enumerate(combinations(range(8),2)):
  work();tick("root_pairs");distance=F()
  for a,b in zip(states[c],states[d]):tick("distance_terms");distance+=abs(a-b)
  distance=bound(distance);limit=bound(F(33,16)*distance)
  record={"contexts":[c,d],"h16_l1":pair(distance),"q_coordinate_bound":pair(limit)}
  need(coupling["pairs"][k]==record and audited[k]==record,"all original exact root distances and L")
  pair_records.append(record)
  for a in range(5):
   for sign_index,sign in enumerate((1,-1)):
    tick("existing_singleton_rows");index=1832+10*k+2*a+sign_index;metadata=matrix["F"][index]
    need(metadata["kind"]=="shared_root_lipschitz" and metadata["contexts"]==[c,d] and
         metadata["action"]==a and metadata["sign"]==sign and
         baseF[index]==row({45*c+a:F(sign),45*d+a:F(-sign)},-limit),"all280 existing root singleton rows")
  for a,b in combinations(range(5),2):
   for sign in (1,-1):
    tick("new_subset_rows");made=row({45*c+a:F(sign),45*c+b:F(sign),45*d+a:F(-sign),45*d+b:F(-sign)},-limit)
    cuts.append(made)
    witnesses.append({"F_index":3624+len(cuts)-1,"contexts":[c,d],"action_subset":[a,b],"sign":sign,
                      "same_RHS_as_original_singletons":True,"pair_record_index":k,**exact_row(made)})
 G=oldF+cuts;numeric+=cuts
 need(len(cuts)==560 and len(G)==len(numeric)==4184 and G[:3624]==oldF,"exact append-only560 extension")
 for j in range(N):
  tick("unit_upper_rows");need(G[3200+j]==row({j:F(-1)},F(-1)),"all original424 unit upper repair rows")
 objective=[F()]*416+[F(1,8)]*8
 report={"variables":N,"E_rows":232,"F_rows":4184,"base_original_E":232,"base_original_F":2112,
   "old_inner_variance_F":3624,"new_subset_rows":560,"new_columns":0,"new_equalities":0,
   "old_system_pin":READS["transport_system"][0],"original_matrix_pin":READS["matrix"][0],
   "all_exact_E":[exact_row(r) for r in E],"all_exact_F":[exact_row(r) for r in G],
   "all560_subset_witnesses":witnesses,"all28_original_root_pairs":pair_records,
   "all_original_32kappa_and_old_E_F_retained":True,"A_tau_delta_gamma_or_P15_rows_added":0,
   "quality_transforms":[{**v,"scale":pair(v["scale"]),"kappa":pair(v["kappa"])} for v in transforms],
   "objective_terms":[[j,"1","8"] for j in range(416,424)],"only_objective":"implicit_cubic_q8over9",
   "unit_upper_first":3200,"unit_upper_count":424,"nonnegative_variables":True,
   "existing160_alias_and280_singleton_rows_not_counted_as_new":True,
   "original_952_inner_variance_and136_root_tangent_cuts_retained":True,"K":16,
   "exact_E_sha256":sha(canonical([exact_row(r) for r in E])),
   "exact_F_sha256":sha(canonical([exact_row(r) for r in G])),
   "numeric_E_binary64_sha256":sha(canonical([float_row(r) for r in E])),
   "numeric_F_preconditioned_binary64_sha256":sha(canonical([float_row(r) for r in numeric])),
   "current_catalog_strict_nonimplication_proved":False,"new_bound_not_yet_claimed":True,
   "variance_free_grid_error_not_original_gap":pair(F(17,221184)),"grid_error_added_to_bound":False}
 OBSERVED["system"]=report
 return {"E":E,"F":G,"numeric_F":numeric,"transforms":transforms,"objective":objective}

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
   "inequality_marginals_hex":finite_hex_vector(getattr(ineq,"marginals",None),4184),
   "equality_residuals_hex":finite_hex_vector(getattr(eq,"residual",None),232),
   "inequality_residuals_hex":finite_hex_vector(getattr(ineq,"residual",None),4184)}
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
   "solver_success_required_but_not_used_as_exact_bound":True,"variables":N,"original_E_rows":232,"original_F_plus_cuts_bounds":4184,
   "negative_numeric_z_clipped":sum(v<0 for v in unprojected),"y_original":[pair(v) for v in y],
   "z_original_repaired":[pair(v) for v in z],"columns_before_repair":[pair(v) for v in before],
   "epsilon_per_variable":[pair(v) for v in epsilon],"columns_after_repair":[pair(v) for v in after],
   "bound_before_repair":pair(before_bound),"repair_increment":pair(increment),"certified_tangent_upper":pair(upper),
   "quality_scale_all424_columns_equal":True,"quality_scale_objective_equal":True,"all424_upper_rows_verified":True,
   "all424_final_columns_nonnegative":True,"all_multipliers_nonnegative":True,
   "variance_free_grid_error_bound":pair(F(17,221184)),"grid_error_does_not_bound_solver_dual_suboptimality":True,
   "covers_sup_Vnu_on_P_TV":True,"root_D_not_yet_subtracted":True,"inner_D_not_subtracted_again":True,
   "exact_LP_optimum_proved":False,"original_shared_NDU_global_optimum_proved":False}
 OBSERVED["certificate"]=result;return upper


def link_bounds(previous,root_D,raw_upper):
 need(raw_upper is None or isinstance(raw_upper,F),"exact dual bound or explicit old-only fallback")
 rows=[]
 for old in previous:
  tick("profile_links");is_implicit=old["profile"]=="implicit_cubic_q8over9"
  adjusted=bound(raw_upper-root_D) if is_implicit and raw_upper is not None else None
  selected=old["upper"] if adjusted is None else min(old["upper"],adjusted)
  choices=[]
  for entry in old["choices"]:
   tick("gap_cases");lo=rat(entry["value_interval"]["lo"]);hi=rat(entry["value_interval"]["hi"])
   need(selected>=lo,"selected certified upper dominates each actual rigorous lower")
   choices.append({"role":entry["role"],"eligible_exact_real_head":True,"value_interval":entry["value_interval"],
    "certified_optimality_gap_interval":{"lo":["0","1"],"hi":pair(bound(selected-lo))},
    "upper_minus_candidate_value_interval":{"lo":pair(bound(selected-hi)),"hi":pair(bound(selected-lo))},
    "difference_interval_is_not_a_positive_global_gap_lower_bound":True})
  need(max(rat(c["value_interval"]["lo"]) for c in choices)==old["lower"],"no changed lower or hidden role")
  rows.append({"profile":old["profile"],"previous_accepted_upper":pair(old["upper"]),
   "new_raw_dual_upper_covering_Vnu":pair(raw_upper) if is_implicit and raw_upper is not None else None,
   "uniform_Droot_applied_once":pair(root_D) if adjusted is not None else None,
   "new_NDU_upper_after_root_variance":pair(adjusted) if adjusted is not None else None,
   "selected_global_upper":pair(selected),"strict_upper_improvement":selected<old["upper"],
   "upper_reduction":pair(bound(old["upper"]-selected)),"accepted_strict_lower_unchanged":pair(old["lower"]),
   "strongest_lower_label":"C","all_three_roles":choices,"C_minus_A_interval":old["C_minus_A"],
   "certified_optimality_gap_interval":{"lo":["0","1"],"hi":pair(bound(selected-old["lower"]))},
   "mean_and_MV_prior_upper_reused":not is_implicit,"inner_D_subtracted_again":False,
   "old_bound_fallback_without_new_solver_success":raw_upper is None,
   "all_original32_kappa_and24_lower_guard_retained":True,
   "Hamilton16_or_actual_Torch_law_covered":False,"global_optimality_proved":False})
 OBSERVED["profile_gaps"]=rows
 return rows

def limits():
 need(sys.platform=="linux" and sys.version_info[:3]==(3,12,16) and sys.flags.isolated and
      sys.dont_write_bytecode,"fixed Linux isolated Python")
 observed={}
 for name,soft,hard in (("CPU",30,31),("AS",536870912,536870912),("FSIZE",1048576,1048576),
                        ("NOFILE",64,64),("CORE",0,0)):
  kind=getattr(resource,"RLIMIT_"+name);a,b=resource.getrlimit(kind)
  hard=hard if b==resource.RLIM_INFINITY else min(hard,b)
  soft=min(soft,hard) if a==resource.RLIM_INFINITY else min(soft,hard,a)
  resource.setrlimit(kind,(soft,hard));observed[name]=list(resource.getrlimit(kind))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});nice=os.getpriority(os.PRIO_PROCESS,0)
 if nice<15:os.nice(15-nice)
 before={k:os.environ.get(k) for k in THREADS}
 for k in THREADS:os.environ[k]="1"
 signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(45)
 need(importlib.metadata.version("numpy")=="2.3.5" and importlib.metadata.version("scipy")=="1.17.0",
      "same frozen solver packages")
 return {"python":sys.version,"executable":sys.executable,"numpy":"2.3.5","scipy":"1.17.0","limits":observed,
  "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
  "thread_env_before":before,"thread_env_after":{k:os.environ[k] for k in THREADS},
  "work_CPU_seconds":25,"work_wall_seconds":40,"sealing_CPU_seconds":28,"sealing_wall_seconds":43,
  "alarm_seconds":45,"cgroup":False,"external_watchdog":False,
  "timing_origin":"after standard-library imports; CPU0 and wall START explicitly recorded in source"}


def main():
 directory=None;owned=False;runtime=None;previous=None;root_D=None;raw_upper=None;all_postimages=False
 status,reason,exit_code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();incoming=sys.stdin.buffer.read(32769);need(len(incoming)<=32768,"bounded stdin")
  spec=parse(incoming);data=load(spec)
  input_pin={"path":spec["input_path"],"bytes":len(incoming),"sha256":sha(incoming)}
  need(read(input_pin)==incoming,"stdin equals fixed INPUT file");READS["input_contract"]=(input_pin,incoming)
  destination=Path(spec["output"])
  need(destination.is_absolute() and ".." not in destination.parts and not destination.exists() and
       not any(p.is_symlink() for p in (destination,*destination.parents)),"fresh isolated output")
  destination.mkdir(mode=0o700);directory=destination;owned=True
  previous,root_D=admit_previous(data)
  problems,mapping=catalogue(READS["bundle"][1])
  publish(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","runtime":runtime,
   "pins":{role:pin for role,(pin,raw) in READS.items()},"previous":OBSERVED["previous"],"catalogue":OBSERVED["catalogue"],
   "scope":"original fixed catalog box4 shared115/90 exact-real law",
   "new_subset_rows":560,"original32_kappa_unchanged":True,"new_guard_rows":0,
   "all_three_profiles_and_all_three_actual_strict_roles_preserved":True,
   "original_project_source_imports":0,"new_R_inverse_variance_model_calls":0,
   "root_D_only_after_new_certificate_covering_Vnu":True,"current_catalog_strict_nonimplication_claimed":False})
  publish(directory,"LOWER.json",{"schema":SCHEMA+".lower","result":OBSERVED["lower"]})
  problem=build(data,problems,mapping)
  publish(directory,"LP_SYSTEM.json",{"schema":SCHEMA+".system","result":OBSERVED["system"]})
  import numpy as np
  from scipy.sparse import coo_matrix
  from scipy.optimize import linprog
  numeric=propose(problem,np,coo_matrix,linprog)
  publish(directory,"NUMERICAL.json",{"schema":SCHEMA+".numeric","result":OBSERVED["numerical"]})
  raw_upper=certify(problem,numeric)
  publish(directory,"CERTIFICATES.json",{"schema":SCHEMA+".certificate","result":OBSERVED["certificate"]})
  link_bounds(previous,root_D,raw_upper)
  need(all(COUNTS[k]==v for k,v in CAPS.items()),"entire fixed menu completed")
  for role,(pin,raw) in READS.items():need(read(pin)==raw,"exact input/source postimage "+role)
  all_postimages=True;work()
  status,exit_code="COMPLETE_ROOT_SUBSET_TV_SINGLE_LP_AND_EXACT_DUAL",0
 except Exception as error:
  reason=type(error).__name__+": "+str(error)[:2048]
  status="UNKNOWN_RESOURCE_OR_SOLVER" if isinstance(error,Limited) else "UNKNOWN_VALIDATION"
 try:
  if not owned:raise Rejected("no output namespace owned")
  if OBSERVED["profile_gaps"] is None and previous is not None and COUNTS["profile_links"]==0:
   link_bounds(previous,root_D,None)
  for name,key in (("ADMISSION.json",None),("LP_SYSTEM.json","system"),("NUMERICAL.json","numerical"),
                   ("LOWER.json","lower"),("CERTIFICATES.json","certificate")):
   if not any(r["name"]==name for r in WRITTEN):
    publish(directory,name,{"schema":SCHEMA+"."+name[:-5].lower(),"state":"PARTIAL_NOT_SCIENTIFIC_SUCCESS",
                            "result":None if key is None else OBSERVED[key]},True)
  result={"schema":SCHEMA+".result","status":status,"exit_code":exit_code,"reason":reason,
   "complete_fixed_menu":exit_code==0,"new_dual_bound_adoptable_only_on_complete_normal":True,
   "all_source_and_input_postimages_equal":all_postimages,"profile_gaps":OBSERVED["profile_gaps"],
   "previous_bounds_remain_valid_if_this_process_fails":True,
   "no_new_bound_on_partial_or_publication_failure":True,
   "original32_kappa_and_old_E_F_retained":OBSERVED["system"] is not None,
   "scope":"fixed original catalog box4 exact-real shared head","all_three_profiles_received":previous is not None,
   "F32_Torch_or_Hamilton16_deployment_closed":False,"global_optimality_proved":False,
   "counts":dict(COUNTS)}
  publish(directory,"RESULT.json",result,True)
  receipt={"schema":SCHEMA+".receipt","status":status,"exit_code":exit_code,"reason":reason,"runtime":runtime,
   "CPU_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-START,
   "maxrss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,"counts":dict(COUNTS),
   "full_original_process_terminal_and_all8_files_required":True,"ROOT_independent_reception_required":True,
   "counts_checks_snapshot_precedes_final_publication_checks":True,"all_postimages":all_postimages}
  publish(directory,"RECEIPT.json",receipt,True)
  need({r["name"] for r in WRITTEN}==set(OUTPUTS)-{"MANIFEST.json"},"all seven data output names")
  publish(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN)},True)
  work(True)
  print(json.dumps({"status":status,"exit_code":exit_code,"reason":reason,"publication_complete":True,
                    "files":len(WRITTEN),"bytes":sum(r["bytes"] for r in WRITTEN),
                    "counts":COUNTS},sort_keys=True),flush=True)
 except Exception as error:
  print(json.dumps({"status":"UNKNOWN_PUBLICATION_PREFIX","exit_code":1,"publication_complete":False,
   "primary_status":status,"primary_reason":reason,"prefix":WRITTEN,
   "publication_reason":type(error).__name__+": "+str(error)[:2048]},sort_keys=True),flush=True)
  return 1
 return exit_code
if __name__=="__main__":sys.exit(main())
