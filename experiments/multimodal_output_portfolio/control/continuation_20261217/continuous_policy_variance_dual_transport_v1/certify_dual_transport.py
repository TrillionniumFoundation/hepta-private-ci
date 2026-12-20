"""Exact transport of an existing dual to the 952 fixed variance cuts.
No optimizer, new variance case, model, R evaluator, inverse or candidate import.
ROOT alone launches the frozen finite full-column certificate verification.
"""
import hashlib, io, json, os, resource, signal, stat, sys, time, zipfile
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
SCHEMA="hepta.variance-dual-transport.v1"
FIXED={'bundle': (670503, '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d'), 'coupled_matrix': (378114, '1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7'), 'coupled_audit_report': (99403, '3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab'), 'coupled_audit_final': (467, '3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695'), 'previous_source': (47587, '0131234f6ab7f7d4fa30d632a8a8e0112f841c7a50fea038b2515fbc943c65db'), 'previous_input': (11683, 'b503145f31a20b4ba076ca73a859a3346a6e4175432e45a9e429364e5a49e438'), 'previous_normal': (3911, '0edf7bcfbef80ece3eb44f3d7d235d1c6b02a5bc6ffe22be4f49a3f525b4426c'), 'previous:ADMISSION.json': (12522, '8b00f3af5d0421209ced735986f677e77d1af7b42ed9c21f4d8a6eeca358c300'), 'previous:DUAL_CHECK.json': (24331, '46de6169ab4b26a58fcaabf876a4313d98207bc8741b86ad7a94697e02b88e69'), 'previous:LOWER_CHECK.json': (24228, 'c1c12735d170c94c469a366e6dcb339dba97fc7da7107627ab973850e5529d56'), 'previous:MANIFEST.json': (1303, '9a4754fd5787bf502102e1d22b35773898d5e7e93c36311bcb533abdb6101c7f'), 'previous:PREFIX_CHECK.json': (20904, 'ca7a917113d11f83af4d73324d4ea47d8b1136f4f0f8d173b5f5e26156281170'), 'previous:RECEIPT.json': (11198, 'ff6959f6be02ee4d564ae4e7a9ffd980a4f4c8dec9abe8a42b71a9ff3b97e78e'), 'previous:RESULT.json': (18156, '3fed8bb289aedb0bed8520cbd451150c7654aef32dedb2977e0304e69e570d5c'), 'previous:STRENGTHENED_BOUND.json': (18489, 'ddd7a763b856c4892b045fc014e7a2b8f2adbaeba83ad3e427c627a02b36fb93'), 'producer_source': (42810, '0044dd0444474db20ad14360197f779b0a308be9b05c9bb05c9bcc2a865eb0d8'), 'producer_input': (4887, 'dfdf4bac3160cae66e56dc6b9bb6042e9758f93f6ae8a6c6460f4b89d12f669f'), 'producer_normal': (4054, '61727e660474d287eced7311b99fac0fbdc84bb84f1309e7c966f2acc01a688f'), 'producer:ADMISSION.json': (6480, '9ac038f7d43f2c5003efc4de4169b9d3de6afeff2ed5ac73c8e32ff099513fd8'), 'producer:CERTIFICATES.json': (102482, '94393b3f755ea974474d0b7b0e0d958f9dea380abbd23793a1700a5f03abff4e'), 'producer:LOWER.json': (17660, '4f58ccc052e55eeea7f00e2315562ee3b7aec4a10961688be902bbc618f7c9ae'), 'producer:LP_SYSTEM.json': (306300, '962aafe606eea9e64d9f5becf7fe3b5d4da6286e5ddb0fcbffa423cf7c2ee1ad'), 'producer:MANIFEST.json': (1302, '718e7da177f76986fcaa977374646173bdd90e5fe678cc2b705a37b0403f3703'), 'producer:NUMERICAL.json': (144839, '67014656cceb60356690ea637f6ddedd827bf0f6b252739540054fc67dcdf9f3'), 'producer:RECEIPT.json': (1642, '34a6f239656ddfd19b5b5efc150966594a5f9c5f8c14588ef453db129dea3300'), 'producer:RESULT.json': (17459, 'dc251aba34cf1c3ba091bc5e212c73db756a3a982ee3b0ed00273e7a9d006af2'), 'checker:ADMISSION.json': (9164, 'c20b906c5a93d592787ff6b16370dbbd8043f408482a03dab94cbe49339d9537'), 'checker:DUAL_CHECK.json': (101933, '2f3b4563c060eb60dec18c9a3c171061dad5d0ffdc11fbc25ae66417f48ef784'), 'checker:GAPS_CHECK.json': (16702, '694fee5248b055d8eb83cf6b1cff450bc6ee1b543a46dcbdf641a929031800dc'), 'checker:MANIFEST.json': (1299, '8919e49a1013933aa82bd4b3665f1a1a61d2046e962604a8cd5aaef74f0935b8'), 'checker:MATRIX_CHECK.json': (1031, 'ec41ef66f14d54dba767d84256fd4aea74163c2028afaf46a27140ecc7e4cd61'), 'checker:NUMERIC_CHECK.json': (408, '613e61b9d1839887d92edf7746684cfce312710e5d4b9d608185fdb4a09c1051'), 'checker:RECEIPT.json': (1309, 'aaefdca3d62b865a9a5d52bb6430397a47f668abbd0db8d7bc69ecb6325db2c1'), 'checker:RESULT.json': (775, '96a3944d978720c87fefaa70abe6b3b5e472aea4f58afdd9d4abfad7491989ad'), 'checker_input': (7981, '14ed38261544e1fea8f8cf9a4702b737751219aa9c36b8b9284f1567160ccfdf'), 'checker_normal': (4845, '6231232ae51a4df687178e0833cc744b222e7c229f3c04051a55665e486d48f6'), 'checker_source': (39997, 'add46efa3ddf9c4ad45364a6ed80650eb35c73fa94bb4092eb8a50c0c2383d2d'), 'variance:ADMISSION.json': (13011, 'e690b512a758f81c82074d3e58416835d67b61fcea42ae0092630969be30d51c'), 'variance:BOUND_LINK.json': (33570, '7fe9b1c9bf007d132b5756b38f2ba73ee5407f488b0b0f7e255647c6abafdb9c'), 'variance:INNER_CUTS.json': (429003, 'ac761c1c47ba119924ead0f8878c162f53b5ae27ee87dbd017aada4f5b168e23'), 'variance:MANIFEST.json': (1312, 'bd4faec3779f84561d066e8f1f1eab7d87bbd0757756363fb0ff6fce78ca5a8b'), 'variance:ORIGINAL_ROW_CHECK.json': (17655, '282f6eaa8b167f307f96c5bef4cf9fa02ce9cd5d01e92fd77d8e260677fde08a'), 'variance:RECEIPT.json': (1341, '12e093f5ff701d7416b27eee31d3ce0151452812b2a6910a9cb3e1500ca23fcc'), 'variance:RESULT.json': (33353, 'd0640c30fe3e4bce2e91d72c95170661d009ab76ab246b29b5b734616ad0ed4f'), 'variance:VARIANCE_FLOORS.json': (558869, '32b5574972beb111ff95cc892f58128a9e9c3bbcaf4d3e8cce9891d0e94d7a9a'), 'variance_input': (13097, '9d7c3e4b1a336388d831c1b0958493b08a976be615efcfc057fb20c50050f2d2'), 'variance_normal': (4226, '8fb890c25551bf364aea438e623a8a640ab630ac7548e61865a0dcf65559ea5f'), 'variance_source': (42282, '6dd16185b627054fe9c53473515b82b1764e56acd744df9950b98968930df016')}
CHECKPOINT="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
MODES=("text","image","audio","video")
PROFILES=("mean","recursive_mean_variance","implicit_cubic_q8over9")
LABELS=("index3_exact_real","mean:exact_prefix_boundary","implicit_cubic_q8over9:exact_prefix_boundary")
OLD_NAMES=("ADMISSION.json","PREFIX_CHECK.json","DUAL_CHECK.json","LOWER_CHECK.json","STRENGTHENED_BOUND.json","RESULT.json","RECEIPT.json","MANIFEST.json")
PRODUCER_NAMES=("ADMISSION.json","LP_SYSTEM.json","NUMERICAL.json","LOWER.json","CERTIFICATES.json","RESULT.json","RECEIPT.json","MANIFEST.json")
CHECKER_NAMES=("ADMISSION.json","MATRIX_CHECK.json","NUMERIC_CHECK.json","DUAL_CHECK.json","GAPS_CHECK.json","RESULT.json","RECEIPT.json","MANIFEST.json")
VARIANCE_NAMES=("ADMISSION.json","ORIGINAL_ROW_CHECK.json","VARIANCE_FLOORS.json","INNER_CUTS.json","BOUND_LINK.json","RESULT.json","RECEIPT.json","MANIFEST.json")
OUTPUTS=("ADMISSION.json","LP_SYSTEM.json","TRANSPORT.json","CERTIFICATES.json","LOWER.json","RESULT.json","RECEIPT.json","MANIFEST.json")
A=F(9,8);B=F(1,64);ALPHA=F(1,4);Q=1<<32;N=424
CAPS={"base_rows":2344,"flow_rows":72,"minmass_rows":360,"ratio21_rows":1440,"quality_rows":32,
      "reused_floor_rows":64,"group_floors":56,"inner_cut_replacements":952,"retained_root_cuts":136,
      "unit_upper_rows":424,"all_F_rhs_checks":3624,"old_dual_multipliers":3856,"old_dual_columns":424,
      "cut_gain_columns":424,"root_multiplier_updates":32,"new_dual_columns":424,"new_nonnegative_multipliers":3624,
      "gap_cases":9,"solver_calls":0,"new_variance_cases":0,"new_R_calls":0,"new_inverse_calls":0,"model_calls":0,"project_imports":0}
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS,WRITTEN={},[]
OBSERVED={"catalogue":None,"rows":None,"system":None,"transport":None,"certificate":None,"lower":None,"gaps":None}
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


def canonical(value):
 return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def emit(directory,name,value):
 global UNSEALED
 work(True);need(not UNSEALED and name in OUTPUTS and name not in {r["name"] for r in WRITTEN},"fresh output")
 raw=canonical(value);need(len(raw)<=1<<20 and sum(r["bytes"] for r in WRITTEN)+len(raw)<=4<<20,"output limits")
 UNSEALED=True
 with (directory/name).open("xb") as file:
  need(file.write(raw)==len(raw),"complete output write");file.flush();os.fsync(file.fileno())
 need((directory/name).read_bytes()==raw,"full output readback")
 WRITTEN.append({"name":name,**ident(raw)});UNSEALED=False

def load(spec):
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_AFTER_EXACT_VARIANCE_NORMAL","fixed request")
 need(spec["source"]["path"]==str(Path(__file__).resolve()) and set(spec["files"])==set(FIXED),"fixed input roles")
 READS["source"]=(spec["source"],read(spec["source"]))
 for role,(size,digest) in FIXED.items():
  pin=spec["files"][role];need((pin["bytes"],pin["sha256"])==(size,digest),"fixed "+role);READS[role]=(pin,read(pin))
 need(sum(len(raw) for _,raw in READS.values())<=6<<20,"joint input cap")
 return {role:parse(raw) for role,(pin,raw) in READS.items() if pin["path"].endswith(".json")}
def normal_gate(data,group,names,status):
 normal=data[group+"_normal"];end=parse(normal["terminal"]["output"])
 need(normal["state"]=="NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and normal["all_manifest_bytes_verified"] is True,
      group+" actual full-byte normal")
 need(normal["terminal"]["exit_code"]==end["exit_code"]==end["primary"]["exit_code"]==0 and
      end["status"]==end["primary"]["status"]==status and end["publication_complete"] is True,group+" actual exit0")
 actual={name:READS[group+":"+name][1] for name in names}
 need(end["files"]==len(names)==8 and end["bytes"]==sum(map(len,actual.values())) and
      len(normal["artifacts"])==8 and {r["name"] for r in normal["artifacts"]}==set(names),group+" complete artifact set")
 for entry in normal["artifacts"]:
  need({k:entry[k] for k in ("bytes","sha256","git_blob")}==ident(actual[entry["name"]]) and
       entry["path"]==READS[group+":"+entry["name"]][0]["path"],group+" artifact identity")
 manifest=data[group+":MANIFEST.json"]
 need(manifest["manifest_excludes_itself"] is True and len(manifest["files"])==7 and
      {r["name"] for r in manifest["files"]}==set(names)-{"MANIFEST.json"},group+" manifest namespace")
 for entry in manifest["files"]:
  need({k:entry[k] for k in ("bytes","sha256","git_blob")}==ident(actual[entry["name"]]),group+" manifest member")
 result=data[group+":RESULT.json"];receipt=data[group+":RECEIPT.json"]
 need(result["status"]==receipt["status"]==status and result["exit_code"]==receipt["exit_code"]==0 and
      result["complete"] is True and receipt["all_input_postimages_verified"] is True and
      result["counts"]==receipt["counts"]==end["primary"]["counts"],group+" result agreement")
 request=data[group+"_input"];source=READS[group+"_source"][0];admission=data[group+":ADMISSION.json"]
 source_role="source" if group in ("producer","variance") else "checker_source"
 need(request["source"]==source and admission["input_pins"]=={source_role:source,**request["files"]},group+" actual source/input")
 if group in ("producer","checker","variance"):
  need(all(READS[role][0]==pin for role,pin in request["files"].items()),group+" complete prior input binding")
 else:
  for role in ("bundle","coupled_matrix","coupled_audit_report","coupled_audit_final"):
   need(request["files"][role]==READS[role][0],"previous same original "+role)
 if group=="checker":
  need(result["independent_new_upper_validated"] is True and result["no_new_optimization_R_inverse_model"] is True and
       result["source_imports"]==receipt["project_scientific_source_imports"]==receipt["solver_model_R_inverse_calls"]==0 and
       result["original_NDU_global_optimum_proved"] is False and result["Hamilton16_class_covered"] is False and
       result["F32_deployment_closed"] is False,"independent checker limited success")
 elif group=="variance":
  need(result["all1920_exact_cases_complete"] is True and result["prepared952_cuts_not_solved"] is True and
       result["new_LP_R_inverse_model_or_project_imports"]==receipt["new_solver_R_inverse_model_project_import_calls"]==0 and
       result["same_original_P_no_delta_gamma_or_P15_added"] is True and result["all_original32_quality_rows_retained"] is True and
       result["original_NDU_global_optimum_proved"] is False and result["Hamilton16_class_covered"] is False and
       result["F32_deployment_closed"] is False,"actual original1920 variance menu without new LP")
 elif group=="producer":
  need(result["new_exact_tangent_certificate_accepted"] is True and result["fallback_only_previous_proved_bounds"] is False and
       receipt["new_HiGHS_calls"]==1 and receipt["new_R_calls"]==receipt["new_inverse_calls"]==receipt["project_source_imports"]==0,
       "producer one LP without reevaluation")
  need(result["Hamilton16_execution_class_covered"] is False and result["F32_deployment_blocker_closed"] is False,"producer scope")
 else:
  need(result["new_LP_calls"]==result["new_model_calls"]==0 and result["new_upper_inverse_calls"]==1 and
       result["Hamilton16_execution_class_covered"] is False and result["F32_deployment_blocker_closed"] is False,"previous scope")
 return {"status":status,"terminal":normal["terminal"],"files":8,"bytes":sum(map(len,actual.values()))}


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
  members={r.filename:archive.read(r) for r in entries}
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
   state=finite_words(node["state_f32_hex"],16);budget=one+zero if n==0 else half+half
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
  problems.append({"context":c,"phi":phi,"quality":quality,"groups":groups,"leaves":leaf_maps,"kappa":kappa,"scales":scales})
 need(len(seen)==64,"same public alias count")
 OBSERVED["catalogue"]={"contexts":8,"leaves":584,"public_groups":56,"original_quality_rows":32,"binary64_model_calls":0}
 return problems,mapping

def sparse(r,columns=360):
 out={}
 for triple in r["terms"]:
  need(type(triple)is list and len(triple)==3,"sparse triple");j,n,d=triple
  need(type(j)is int and 0<=j<columns and j not in out,"unique sparse index")
  v=rat([n,d]);need(v!=0,"nonzero sparse value");out[j]=v
 return out,rat(r["rhs"])
def clean(coeff,rhs=F()):
 return ({j:bound(v) for j,v in coeff.items() if v},bound(rhs))
def accum(coeff,j,value):
 coeff[j]=coeff.get(j,F())+value
def saved_row(r):
 coeff,rhs=r;return {"terms":[[j,*pair(v)] for j,v in sorted(coeff.items())],"rhs":pair(rhs)}

def row_key(row):
 coeff,rhs=row;return (tuple(sorted(coeff.items())),rhs)
def original_rows(data,problems,mapping):
 matrix=data["coupled_matrix"];audit=data["coupled_audit_report"];final=data["coupled_audit_final"]
 need(audit["coupled_matrix_sha256"]==READS["coupled_matrix"][0]["sha256"] and audit["original_matrix_fully_retained"] is True and
      final["passed"] is True and final["exit_code"]==0,"original independent matrix gate")
 need(matrix["variables"]==mapping["variables"] and len(matrix["variables"])==360 and
      len(matrix["E"])==232 and len(matrix["F"])==2112,"original system dimensions")
 need(matrix["E"][:112]==mapping["equalities"] and matrix["F"][:392]==mapping["greater_equal_inequalities"],
      "all original physical rows retained")
 need({r["kind"] for r in matrix["E"]}=={"flow","alias","feature_alias"} and
      {r["kind"] for r in matrix["F"]}=={"minmass","quality","ratio21","shared_root_lipschitz"} and
      all(r["kind"]=="shared_root_lipschitz" for r in matrix["F"][1832:]),"same whole P without delta gamma P15")
 parsed={};indices={}
 for tag in ("E","F"):
  parsed[tag]=[]
  for i,r in enumerate(matrix[tag]):
   count("base_rows");row=sparse(r);parsed[tag].append(row)
   indices.setdefault((tag,r["kind"],row_key(row)),[]).append(i)
 def unique(tag,kind,row):
  match=indices.get((tag,kind,row_key(row)),[])
  need(len(match)==1,"unique original "+kind);return match[0]
 nodes=[]
 for c,p in enumerate(problems):
  work();context=[]
  for n in range(9):
   columns=[45*c+5*n+a for a in range(5)];parent=45*c+(n-1)//2 if n else None
   coeff={j:F(1) for j in columns}
   if n:coeff[parent]=F(-1,2)
   flow=unique("E","flow",clean(coeff,F() if n else F(1)));count("flow_rows")
   masses=[];ratios=[]
   for a,col in enumerate(columns):
    coeff={col:F(1)}
    if n:coeff[parent]=F(-1,32)
    index=unique("F","minmass",clean(coeff,F() if n else F(1,16)));count("minmass_rows");masses.append(index)
   for i in range(5):
    for j in range(5):
     if i==j:continue
     coeff={columns[i]:F(-16),columns[j]:F(336)}
     if n:coeff[parent]=F(-10)
     index=unique("F","ratio21",clean(coeff,F() if n else F(20)));count("ratio21_rows")
     raw=matrix["F"][index]
     need(raw["context"]==c and raw["node"]==n and raw["low"]==i and raw["high"]==j,"original ratio21 physical labels")
     ratios.append(index)
   context.append({"context":c,"node":n,"columns":columns,"parent_column":parent,
                   "flow_index":flow,"minmass_indices":masses,"ratio21_indices":ratios})
  nodes.append(context)
  for m in range(4):
   coeff={}
   for leaf,(col,chance) in enumerate(p["leaves"]):accum(coeff,col,chance*p["quality"][leaf][m])
   matches=[i for i,r in enumerate(matrix["F"]) if r["kind"]=="quality" and r["context"]==c and r["modality"]==m]
   need(len(matches)==1,"unique original quality physical label");index=matches[0];count("quality_rows")
   need(parsed["F"][index]==clean(coeff,p["kappa"][m]),"exact original quality physical row")
 need(sum(r["kind"]=="flow" for r in matrix["E"])==72 and
      sum(r["kind"]=="minmass" for r in matrix["F"])==360 and sum(r["kind"]=="ratio21" for r in matrix["F"])==1440 and
      sum(r["kind"]=="quality" for r in matrix["F"])==32,"complete original counts")
 observed=data["checker:MATRIX_CHECK.json"]["result"]
 need(observed["equalities"]==232 and observed["original_F_rows"]==2112,"same independently verified P")
 OBSERVED["rows"]={"variables":360,"E_rows":232,"F_rows":2112,"same_whole_original_P":True,
  "added_delta_gamma_or_P15_rows":0,"flow_rows":72,"minmass_rows":360,"ratio21_rows":1440,"quality_rows":32,
  "physical_nodes":nodes,"root_minmass":pair(F(1,16)),"physical_child_reach_floor":pair(F(1,32)),
  "latent_ratio_bound":21,"ratio_applies_to_latent_p_not_q":True}
 return nodes,parsed["E"],parsed["F"]


def reused_floors(data,problems,nodes):
 saved=data["variance:VARIANCE_FLOORS.json"]["result"];records=saved["physical_nodes"]
 need(saved["vertex_count"]==30 and saved["physical_node_count"]==64 and saved["exact_cases"]==1920 and
      saved["all_argmin_ties_saved"] is True and saved["all_cases_use_exact_rationals"] is True and
      saved["shared_policy_feasibility_not_claimed_for_each_vertex"] is True,"actual complete1920 floor evidence")
 need([(r["context"],r["physical_node"]) for r in records]==[(c,n) for c in range(8) for n in range(1,9)],
      "all64 floor records in physical order")
 floors={}
 for r in records:
  count("reused_floor_rows");c,n=r["context"],r["physical_node"];nu=rat(r["exact_variance_floor"])
  leaves=list(range(1+9*(n-1),1+9*n));phi=[problems[c]["phi"][i] for i in leaves]
  need(nu>=0 and r["leaf_indices"]==leaves and list(map(rat,r["phi"]))==phi and
       r["reach"]=={"column":nodes[c][n]["parent_column"],"coefficient":pair(F(1,2))} and
       r["positive_floor"]==(nu>0) and r["nonconstant_payoff"]==(len(set(phi))>1) and
       r["centered_second_moment_equal_for_all30"] is True,"same actual physical floor and reach")
  need([entry["mask"] for entry in r["cases"]]==list(range(1,31)) and r["all_argmin_masks"],"saved whole original vertex menu")
  floors[c,n]=nu
 total=bound(sum(floors.values(),F()))
 need(total==rat(saved["sum_exact_variance_floors"]) and saved["positive_floor_count"]==sum(v>0 for v in floors.values()),
      "actual saved sum without recomputing variance cases")
 return floors,total

def rebuild_system(data,problems,nodes,E,base,floors):
 saved=data["producer:LP_SYSTEM.json"];oldcuts=saved["all_exact_cuts"];prepared=data["variance:INNER_CUTS.json"]["result"]
 need(len(oldcuts)==1088 and saved["grid"]==[pair(F(j,16)) for j in range(17)] and
      rat(saved["a"])==A and rat(saved["b"])==B and saved["original_coupled_matrix"]==READS["coupled_matrix"][0],
      "same actual old K16 tangent system")
 need(saved["variables"]==424 and saved["equalities"]==232 and saved["original_F_rows"]==2112 and
      saved["cut_rows"]==1088 and saved["unit_upper_rows"]==424 and saved["total_F_rows"]==3624 and
      saved["A_tau_delta_gamma_rows_added"]==0 and saved["nonnegative_variables"] is True,"same original outer class")
 need(prepared["prepared_not_solved"] is True and prepared["new_LP_calls"]==0 and prepared["K"]==16 and
      prepared["original_LP_system"]==READS["producer:LP_SYSTEM.json"][0] and prepared["same_original_P"] is True and
      prepared["variables"]==424 and prepared["E_rows"]==232 and prepared["original_F_rows"]==2112 and
      prepared["total_F_after_same952_replacements"]==3624 and prepared["new_auxiliary_variables"]==0,
      "actual952 preparation with original class")
 need(saved["public_groups"]==[{"context":c,"groups":p["groups"]} for c,p in enumerate(problems)] and
      saved["unit_upper_rule"]=={"first_F_row":3200,"rows":424,"column_j_row":"-x_j >= -1"} and
      saved["objective_terms"]==[[j,"1","8"] for j in range(416,424)],"same grouping upper rows and objective")
 oldG=list(base);newG=list(base);cuts=[];groups=[];retained=[];penalties={};members=set()
 for c,p in enumerate(problems):
  for g,leaves in enumerate(p["groups"]):
   work();count("group_floors");physical=sorted({1+(i-1)//9 for i in leaves})
   need(sorted(leaves)==sorted(i for n in physical for i in range(1+9*(n-1),1+9*n)),"whole public physical blocks")
   mass={};floor_coeff={};S={};W={}
   for n in physical:
    need((c,n) not in members,"unique physical membership");members.add((c,n))
    parent=nodes[c][n]["parent_column"];accum(mass,parent,F(1,2));accum(floor_coeff,parent,floors[c,n]/2)
   for leaf in leaves:
    col,chance=p["leaves"][leaf];accum(S,col,chance*p["phi"][leaf]);accum(W,col,chance)
   floor_coeff=clean(floor_coeff)[0]
   groups.append({"context":c,"public_group":g,"physical_nodes":physical,"leaf_indices":leaves,
    "reach_terms":saved_row(clean(mass))["terms"],"variance_mass_floor_terms":saved_row(clean(floor_coeff))["terms"],
    "payoff_mass_terms":saved_row(clean(S))["terms"],"leaf_mass_terms":saved_row(clean(W))["terms"],
    "bound":"W_G Var_G(phi) >= sum physical reach_n * nu_n","between_node_variance_not_used":True})
   for j in range(17):
    count("inner_cut_replacements");t=F(j,16);C=2*B*t**3;D=A+3*B*t*t;coeff={}
    for leaf in leaves:
     col,chance=p["leaves"][leaf];accum(coeff,col,chance*(p["phi"][leaf]+C))
    accum(coeff,360+7*c+g,-D);old=clean(coeff);index=c*136+g*17+j
    need(oldcuts[index]=={"kind":"inner","context":c,"group":g,"grid_index":j,**saved_row(old)},"full old inner cut")
    coeff=dict(old[0])
    for col,value in floor_coeff.items():accum(coeff,col,-ALPHA*value)
    new=clean(coeff);oldG.append(old);newG.append(new);penalties[2112+index]=clean({col:ALPHA*v for col,v in floor_coeff.items()})[0]
    cuts.append({"kind":"inner_variance_floor","context":c,"group":g,"grid_index":j,
                 "replaces_cut_index":index,"replaces_original_F_index":2112+index,**saved_row(new)})

  for j in range(17):
   count("retained_root_cuts");t=F(j,16);col,chance=p["leaves"][0]
   coeff={col:chance*p["phi"][0],416+c:-(A+3*B*t*t)}
   for g in range(7):accum(coeff,360+7*c+g,F(1))
   row=clean(coeff,-2*B*t**3);index=c*136+119+j
   need(oldcuts[index]=={"kind":"root","context":c,"grid_index":j,**saved_row(row)},"all original root cuts retained")
   oldG.append(row);newG.append(row);retained.append(index)
 need(members==set(floors) and prepared["group_variance_mass_floors"]==groups and
      prepared["all952_replacement_inner_cuts"]==cuts and prepared["all136_retained_root_cut_indices"]==retained,
      "whole actual952 prepared cuts and56 physical floor rows")
 need(prepared["all424_unit_upper_rows_unchanged"] is True and prepared["no_delta_gamma_P15_quality_changes"] is True and
      prepared["only_inner_variance_floor_added"] is True,"only the actual original952 inner rows changed")
 for j in range(N):
  count("unit_upper_rows");row=clean({j:F(-1)},F(-1));oldG.append(row);newG.append(row)
 need(len(oldG)==len(newG)==3624 and len(E)==232 and len(penalties)==952,"full exact old and new systems")
 for index,(old,new) in enumerate(zip(oldG,newG)):
  count("all_F_rhs_checks");need(old[1]==new[1],"all3624 RHS unchanged")
  difference=clean({j:old[0].get(j,F())-new[0].get(j,F()) for j in set(old[0])|set(new[0])})[0]
  need(difference==penalties.get(index,{}) and all(v>=0 for v in difference.values()),"all full row differences equal alpha L")
 OBSERVED["system"]={"variables":424,"original_occupancies":360,"group_z":56,"root_U":8,"E_rows":232,"F_rows":3624,
  "all_exact_E":[saved_row(r) for r in E],"all_exact_new_F":[saved_row(r) for r in newG],
  "objective_terms":[[j,"1","8"] for j in range(416,424)],"nonnegative_variables":True,
  "original_base_matrix":READS["coupled_matrix"][0],"original_tangent_system":READS["producer:LP_SYSTEM.json"][0],
  "fixed1920_variance_cuts":READS["variance:INNER_CUTS.json"][0],"all952_replacements_equal":True,
  "all_original32_quality_rows_and232E_retained":True,"all3624_RHS_unchanged":True,
  "variance_floor_recomputed":False,"new_LP_calls":0,"all424_unit_upper_rows_retained":True,
  "same_whole_original_P":True,"no_delta_gamma_P15_added":True}
 return oldG,newG,penalties

def transpose(rows,weights):
 need(len(rows)==len(weights),"complete dual vector size");out=[F() for _ in range(N)]
 for (coeff,_),weight in zip(rows,weights):
  if weight:
   for col,value in coeff.items():out[col]+=value*weight
 return [bound(x) for x in out]
def dual_value(E,G,y,z):
 return bound(sum((row[1]*v for row,v in zip(E,y)),F())-sum((row[1]*v for row,v in zip(G,z)),F()))
def transport(data,nodes,E,oldG,newG,penalties):
 checked=data["checker:DUAL_CHECK.json"]["result"];oldcert=data["producer:CERTIFICATES.json"]["record"]
 need(checked["all_saved_vectors_equal"] is True and checked["all424_final_columns_nonnegative"] is True and
      oldcert["valid"] is True,"old exact certificate accepted by actual independent checker")
 y=[];z=[]
 for entry in checked["original_scale_y"]:count("old_dual_multipliers");y.append(rat(entry))
 for entry in checked["repaired_original_scale_z"]:count("old_dual_multipliers");z.append(rat(entry))
 need(len(y)==232 and len(z)==3624 and len(checked["columns_after"])==len(oldcert["columns_after_repair"])==424 and
      all(v>=0 for v in z),"complete old original-scale dual")
 need(y==list(map(rat,oldcert["y_original"])) and z==list(map(rat,oldcert["z_original_repaired"])),
      "old checker and producer full multiplier vectors equal")
 objective=[F()]*416+[F(1,8)]*8;Ety=transpose(E,y)
 old_columns=[bound(e-f-c) for e,f,c in zip(Ety,transpose(oldG,z),objective)]
 for j,value in enumerate(old_columns):
  count("old_dual_columns")
  need(value>=0 and value==rat(checked["columns_after"][j])==rat(oldcert["columns_after_repair"][j]),"full old column identity")
 base=dual_value(E,oldG,y,z)
 need(base==rat(checked["certified_global_upper"])==rat(oldcert["certified_tangent_upper"]),"recomputed full old dual objective")
 delta=[F() for _ in range(N)]
 for index,coeff in penalties.items():
  for col,value in coeff.items():delta[col]+=z[index]*value
 delta=list(map(bound,delta))
 unadjusted=[bound(e-f-c) for e,f,c in zip(Ety,transpose(newG,z),objective)]
 roots={45*c+a for c in range(8) for a in range(4)}
 for j,value in enumerate(unadjusted):
  count("cut_gain_columns")
  need(value==old_columns[j]+delta[j] and delta[j]>=0 and (j in roots or delta[j]==0),
       "all424 cut-only slack gains match physical alpha L")
 znew=list(z);updates=[]
 for c in range(8):
  for a in range(4):
   count("root_multiplier_updates");col=45*c+a;index=nodes[c][0]["minmass_indices"][a]
   need(oldG[index]==newG[index]==({col:F(1)},F(1,16)),"exact existing root minmass absorption row")
   znew[index]=bound(znew[index]+delta[col])
   updates.append({"context":c,"root_action":a,"column":col,"original_F_index":index,"before":pair(z[index]),
                   "increment":pair(delta[col]),"after":pair(znew[index]),"bound_reduction":pair(delta[col]/16)})
 final=[bound(e-f-c) for e,f,c in zip(Ety,transpose(newG,znew),objective)]
 for j,value in enumerate(final):
  count("new_dual_columns");need(value==old_columns[j] and value>=0,"all424 final columns exactly restored to old nonnegative slack")
 for value in znew:count("new_nonnegative_multipliers");need(value>=0,"all3624 new multipliers nonnegative")
 deduction=bound(sum(delta,F())/16);upper=dual_value(E,newG,y,znew)
 need(upper==base-deduction and 0<=upper<=base and deduction>=0,"complete new weak dual value and analytic reduction")
 OBSERVED["transport"]={"old_global_upper_B0":pair(base),"old_all424_column_slacks":[pair(v) for v in old_columns],
  "all424_cut_gain_delta":[pair(v) for v in delta],"all424_slacks_after_cut_change":[pair(v) for v in unadjusted],
  "all32_existing_root_minmass_multiplier_updates":updates,"all424_final_slacks":[pair(v) for v in final],
  "dual_reduction_sum_delta_over16":pair(deduction),"certified_new_upper":pair(upper),
  "delta_nonzero_only_on32_refine_root_columns":True,"all_final_slacks_equal_old_slacks":True,
  "new_residual_clipping_or_epsilon_repair":False,"old_repaired_dual_was_used_in_full":True,"new_LP_calls":0}
 OBSERVED["certificate"]={"valid":True,"y_original":[pair(v) for v in y],"z_for_exact_new_F":[pair(v) for v in znew],
  "all424_nonnegative_column_slacks":[pair(v) for v in final],"certified_variance_floor_tangent_upper":pair(upper),
  "base_old_B0":pair(base),"exact_deduction":pair(deduction),"variables":424,"E_rows":232,"F_rows":3624,
  "all232_y_and3624_z_used":True,"all3624_z_nonnegative":True,"all424_dual_columns_verified":True,
  "covers_variance_floor_ideal_sup_P_Vnu":True,"no_second_subtraction_of_inner_D_allowed":True,
  "not_new_LP_success":True,"exact_LP_optimum_proved":False,"original_shared_NDU_global_optimum_proved":False,
  "old_certificate":READS["checker:DUAL_CHECK.json"][0],"new_matrix_file":"LP_SYSTEM.json"}
 return base,upper


def link_gaps(data,base,transport_upper,total):
 floor=data["variance:BOUND_LINK.json"]["result"];old=data["variance:RESULT.json"]["profile_gaps"]
 need(floor["profile_gaps"]==old and floor["same_whole_original_P_for_both_suprema"] is True and
      floor["base_bounds_variance_free_supremum"] is True and floor["no_grid_error_added"] is True and
      floor["new_bound_is_analytic_not_LP_success"] is True,"actual previously proved analytic link")
 need(rat(floor["base_variance_free_tangent_upper"])==base and rat(floor["sum_exact_variance_floors"])==total and
      rat(floor["uniform_deduction_factor"])==F(4,5625) and
      rat(floor["uniform_pointwise_decrement_D"])==F(4,5625)*total and
      rat(floor["analytic_implicit_upper_B0_minus_D"])==base-F(4,5625)*total,"same exact prior B0-D")
 prior=data["previous:LOWER_CHECK.json"];policies={p["label"]:p for p in prior["policies"]}
 need(prior["Hamilton16_reference_is_not_global_class_lower"] is True and
      set(policies)==set(LABELS)|{"original_Hamilton16_incumbent"},"original lower policies and excluded Hamilton")
 for label in LABELS:
  p=policies[label]
  need(p["all32_quality_pass"] is True and p["all24_root_intervals_equal"] is True and
       p["two_stage_real_shared_class_verified"] is True and set(p["profiles"])==set(PROFILES),"unchanged genuine shared lower")
 need([r["profile"] for r in old]==list(PROFILES),"all original three profiles")
 rows=[]
 for previous in old:
  name=previous["profile"];prior_upper=rat(previous["selected_global_upper"])
  if name=="implicit_cubic_q8over9":need(prior_upper==rat(floor["analytic_implicit_upper_B0_minus_D"]),"prior implicit selected analytic bound")
  selected=min(prior_upper,transport_upper) if name=="implicit_cubic_q8over9" else prior_upper
  need([r["label"] for r in previous["all_three_real_lower_choices"]]==list(LABELS),"same three lower choices")
  choices=[]
  for entry in previous["all_three_real_lower_choices"]:
   count("gap_cases");lo,hi=map(rat,entry["value_interval"])
   need(0<=lo<=hi<=1 and selected>=lo and entry["value_interval"]==policies[entry["label"]]["profiles"][name],
        "same actual interval and certified upper domination")
   choices.append({"label":entry["label"],"value_interval":entry["value_interval"],
    "certified_optimality_gap_interval":[pair(F()),pair(bound(selected-lo))],
    "upper_minus_candidate_value_interval":[pair(bound(selected-hi)),pair(bound(selected-lo))],
    "difference_interval_is_not_a_positive_optimality_gap_lower_bound":True})
  best=max(rat(r["value_interval"][0]) for r in choices);label=next(r["label"] for r in choices if rat(r["value_interval"][0])==best)
  rows.append({"profile":name,"all_previous_bounds_preserved":previous,
   "new_exact_transported_upper":pair(transport_upper) if name=="implicit_cubic_q8over9" else None,
   "selected_global_upper":pair(selected),"strict_upper_improvement":selected<prior_upper,
   "upper_reduction":pair(bound(prior_upper-selected)),"largest_proven_lower":pair(best),"largest_proven_lower_label":label,
   "certified_optimality_gap_interval":[pair(F()),pair(bound(selected-best))],"all_three_real_lower_choices":choices,
   "old_mean_or_MV_upper_reused":name!="implicit_cubic_q8over9","Hamilton16_reference_used_as_class_lower":False,
   "inner_D_not_subtracted_again_from_transported_bound":True,"original_shared_NDU_global_optimum_proved":False})
 OBSERVED["lower"]={"previous_variance_bound":READS["variance:BOUND_LINK.json"][0],
  "same_three_profile_and_three_policy_lower_intervals":old,"lower_values_reused_not_recomputed":True,
  "new_R_or_inverse_calls":0,"Hamilton_reference_excluded":True,"all_prior_bounds_retained":True}
 OBSERVED["gaps"]=rows
 return rows


def limits():
 need(sys.platform=="linux" and sys.version_info[:3]==(3,12,16) and sys.flags.isolated and sys.flags.no_site and
      sys.dont_write_bytecode,"isolated no-site frozen Python")
 observed={}
 for name,soft,hard in (("CPU",30,31),("AS",536870912,536870912),("FSIZE",1048576,1048576),("NOFILE",64,64),("CORE",0,0)):
  kind=getattr(resource,"RLIMIT_"+name);a,b=resource.getrlimit(kind);hard=hard if b==resource.RLIM_INFINITY else min(hard,b)
  soft=min(soft,hard) if a==resource.RLIM_INFINITY else min(soft,hard,a);resource.setrlimit(kind,(soft,hard));observed[name]=list(resource.getrlimit(kind))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});nice=os.getpriority(os.PRIO_PROCESS,0)
 if nice<15:os.nice(15-nice)
 signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(45)
 return {"python":sys.version,"executable":sys.executable,"rlimits":observed,"affinity":sorted(os.sched_getaffinity(0)),
  "nice":os.getpriority(os.PRIO_PROCESS,0),"alarm_seconds":45,"work_CPU_seconds":25,"work_wall_seconds":40,
  "sealing_CPU_seconds":28,"sealing_wall_seconds":43,"no_site":True,"cgroup":False,"external_watchdog":False}

def main():
 directory=None;owned=False;runtime=None;provenance=None;postimages=False
 status,reason,exit_code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();body=sys.stdin.buffer.read(32769);need(len(body)<=32768,"request size");spec=parse(body);data=load(spec)
  directory=Path(spec["output"])
  need(directory.is_absolute() and ".." not in directory.parts and not directory.exists() and
       not any(p.is_symlink() for p in (directory,*directory.parents)),"fresh output directory")
  directory.mkdir(mode=0o700);owned=True
  provenance={"previous":normal_gate(data,"previous",OLD_NAMES,"COMPLETE_INDEPENDENT_V3_LINK_AND_ONE_UPPER_TIGHTENING"),
   "producer":normal_gate(data,"producer",PRODUCER_NAMES,"COMPLETE_ONE_TANGENT_LP_AND_EXACT_GLOBAL_GAPS"),
   "checker":normal_gate(data,"checker",CHECKER_NAMES,"COMPLETE_INDEPENDENT_RATIONAL_TANGENT_CERTIFICATE"),
   "variance":normal_gate(data,"variance",VARIANCE_NAMES,"COMPLETE_1920_EXACT_VARIANCE_FLOORS_AND_ANALYTIC_BOUND")}
  problems,mapping=catalogue(READS["bundle"][1])
  emit(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{r:p for r,(p,_) in READS.items()},
   "runtime":runtime,"original_normals":provenance,"scope":"original P and fixed1920 floor cuts; exact-real box4 continuous class",
   "new_menu":"full424-column exact dual transport; reuse actual1920 values; no optimizer",
   "new_variance_cases_LP_R_inverse_model_project_imports":0})
  nodes,E,base_F=original_rows(data,problems,mapping);floors,total=reused_floors(data,problems,nodes)
  oldG,newG,penalties=rebuild_system(data,problems,nodes,E,base_F,floors)
  base_upper,new_upper=transport(data,nodes,E,oldG,newG,penalties);link_gaps(data,base_upper,new_upper,total)
  need(all(COUNTS[k]==v for k,v in CAPS.items()),"complete fixed full-column transport menu")
  for pin,raw in READS.values():need(read(pin)==raw,"all input postimages unchanged")
  postimages=True;status,exit_code="COMPLETE_EXACT_DUAL_TRANSPORT_AND_GLOBAL_GAPS",0
 except Rejected as error:status,reason="REJECTED_INPUT_OR_CERTIFICATE",str(error)
 except (Limited,MemoryError,TimeoutError) as error:status,reason="UNKNOWN_RESOURCE_PREFIX",type(error).__name__+":"+str(error)
 except OSError as error:status,reason="UNKNOWN_IO",type(error).__name__+":"+str(error)
 except Exception as error:status,reason="UNKNOWN_IMPLEMENTATION",type(error).__name__+":"+str(error)
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("not sealable")
  emit(directory,"LP_SYSTEM.json",{"schema":SCHEMA+".exact-system","result":OBSERVED["system"]})
  emit(directory,"TRANSPORT.json",{"schema":SCHEMA+".transport","result":OBSERVED["transport"]})
  emit(directory,"CERTIFICATES.json",{"schema":SCHEMA+".certificate","result":OBSERVED["certificate"],"requires_normal_exit0":True})
  emit(directory,"LOWER.json",{"schema":SCHEMA+".lower","result":OBSERVED["lower"]})
  emit(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"complete":exit_code==0,
   "complete_new_exact_dual_validated":exit_code==0,"new_bound_is_transported_dual_not_new_solver_success":True,
   "profile_gaps":OBSERVED["gaps"] if exit_code==0 else None,"all_original32_quality_rows_retained":True,
   "same_original_P_no_delta_gamma_or_P15_added":True,"new_variance_cases_LP_R_inverse_model_project_imports":0,
   "inner_D_not_subtracted_again":True,"original_NDU_global_optimum_proved":False,
   "Hamilton16_class_covered":False,"F32_deployment_closed":False,"adopted":False,"normal_exit0_eight_outputs_required":True})
  emit(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,"CPU_seconds":time.process_time(),
   "wall_seconds":time.monotonic()-START,"maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
   "all_input_postimages_verified":postimages,"new_variance_LP_R_inverse_model_project_import_calls":0,
   "proof_arithmetic":"exact Fraction only; whole original and transported duals",
   "count_scope":"explicit guarded work and checks only; not all Fraction/native operations"})
  emit(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}=={r["name"] for r in WRITTEN},"exact output namespace")
  need(exit_code!=0 or len(WRITTEN)==8,"all eight outputs complete");complete=True
 except Exception as error:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(error).__name__+":"+str(error),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,"publication_complete":complete,
                  "files":len(WRITTEN),"bytes":sum(r["bytes"] for r in WRITTEN)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":raise SystemExit(main())
