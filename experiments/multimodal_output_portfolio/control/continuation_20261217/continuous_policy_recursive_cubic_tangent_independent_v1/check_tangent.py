"""Independent rational verification of the one K16 tangent LP certificate.
No optimizer, project import, model, R evaluator or inverse. ROOT alone runs it.
The original physical groups and all coefficient rows are rebuilt independently.
"""
import hashlib, io, json, os, re, resource, signal, stat, sys, time, zipfile
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
SCHEMA="hepta.independent-cubic-tangent-certificate.v1"
FIXED={'bundle': (670503, '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d'), 'coupled_matrix': (378114, '1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7'), 'coupled_audit_report': (99403, '3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab'), 'coupled_audit_final': (467, '3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695'), 'previous_source': (47587, '0131234f6ab7f7d4fa30d632a8a8e0112f841c7a50fea038b2515fbc943c65db'), 'previous_input': (11683, 'b503145f31a20b4ba076ca73a859a3346a6e4175432e45a9e429364e5a49e438'), 'previous_normal': (3911, '0edf7bcfbef80ece3eb44f3d7d235d1c6b02a5bc6ffe22be4f49a3f525b4426c'), 'previous:ADMISSION.json': (12522, '8b00f3af5d0421209ced735986f677e77d1af7b42ed9c21f4d8a6eeca358c300'), 'previous:DUAL_CHECK.json': (24331, '46de6169ab4b26a58fcaabf876a4313d98207bc8741b86ad7a94697e02b88e69'), 'previous:LOWER_CHECK.json': (24228, 'c1c12735d170c94c469a366e6dcb339dba97fc7da7107627ab973850e5529d56'), 'previous:MANIFEST.json': (1303, '9a4754fd5787bf502102e1d22b35773898d5e7e93c36311bcb533abdb6101c7f'), 'previous:PREFIX_CHECK.json': (20904, 'ca7a917113d11f83af4d73324d4ea47d8b1136f4f0f8d173b5f5e26156281170'), 'previous:RECEIPT.json': (11198, 'ff6959f6be02ee4d564ae4e7a9ffd980a4f4c8dec9abe8a42b71a9ff3b97e78e'), 'previous:RESULT.json': (18156, '3fed8bb289aedb0bed8520cbd451150c7654aef32dedb2977e0304e69e570d5c'), 'previous:STRENGTHENED_BOUND.json': (18489, 'ddd7a763b856c4892b045fc014e7a2b8f2adbaeba83ad3e427c627a02b36fb93'), 'producer_source': (42810, '0044dd0444474db20ad14360197f779b0a308be9b05c9bb05c9bcc2a865eb0d8'), 'producer_input': (4887, 'dfdf4bac3160cae66e56dc6b9bb6042e9758f93f6ae8a6c6460f4b89d12f669f'), 'producer_normal': (4054, '61727e660474d287eced7311b99fac0fbdc84bb84f1309e7c966f2acc01a688f'), 'producer:ADMISSION.json': (6480, '9ac038f7d43f2c5003efc4de4169b9d3de6afeff2ed5ac73c8e32ff099513fd8'), 'producer:CERTIFICATES.json': (102482, '94393b3f755ea974474d0b7b0e0d958f9dea380abbd23793a1700a5f03abff4e'), 'producer:LOWER.json': (17660, '4f58ccc052e55eeea7f00e2315562ee3b7aec4a10961688be902bbc618f7c9ae'), 'producer:LP_SYSTEM.json': (306300, '962aafe606eea9e64d9f5becf7fe3b5d4da6286e5ddb0fcbffa423cf7c2ee1ad'), 'producer:MANIFEST.json': (1302, '718e7da177f76986fcaa977374646173bdd90e5fe678cc2b705a37b0403f3703'), 'producer:NUMERICAL.json': (144839, '67014656cceb60356690ea637f6ddedd827bf0f6b252739540054fc67dcdf9f3'), 'producer:RECEIPT.json': (1642, '34a6f239656ddfd19b5b5efc150966594a5f9c5f8c14588ef453db129dea3300'), 'producer:RESULT.json': (17459, 'dc251aba34cf1c3ba091bc5e212c73db756a3a982ee3b0ed00273e7a9d006af2')}
CHECKPOINT="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
MODES=("text","image","audio","video")
PROFILES=("mean","recursive_mean_variance","implicit_cubic_q8over9")
LABELS=("index3_exact_real","mean:exact_prefix_boundary","implicit_cubic_q8over9:exact_prefix_boundary")
OLD_NAMES=("ADMISSION.json","PREFIX_CHECK.json","DUAL_CHECK.json","LOWER_CHECK.json","STRENGTHENED_BOUND.json","RESULT.json","RECEIPT.json","MANIFEST.json")
NEW_NAMES=("ADMISSION.json","LP_SYSTEM.json","NUMERICAL.json","LOWER.json","CERTIFICATES.json","RESULT.json","RECEIPT.json","MANIFEST.json")
OUTPUTS=("ADMISSION.json","MATRIX_CHECK.json","NUMERIC_CHECK.json","DUAL_CHECK.json","GAPS_CHECK.json","RESULT.json","RECEIPT.json","MANIFEST.json")
A=F(9,8);B=F(1,64);N=424;Q=1<<32
CAPS={"base_rows":2344,"cuts":1088,"unit_rows":424,"quality_rows":32,"scaled_columns":424,
      "dual_columns":848,"dyadic_marginals":3856,"gap_cases":9,"rounding_requests":50000,
      "solver_calls":0,"new_R_calls":0,"new_inverse_calls":0,"model_calls":0,"project_imports":0}
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS,WRITTEN={},[]
ROUND_CACHE={}
OBSERVED={"catalogue":None,"matrix":None,"numeric":None,"dual":None,"gaps":None}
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
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_AFTER_TANGENT_NORMAL","fixed request")
 need(spec["source"]["path"]==str(Path(__file__).resolve()) and set(spec["files"])==set(FIXED),"fixed input roles")
 READS["checker_source"]=(spec["source"],read(spec["source"]))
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
 name="checker_source" if group=="previous" else "source"
 need(request["source"]==source and admission["input_pins"]=={name:source,**request["files"]},group+" executed source/input")
 if group=="producer":
  need(all(READS[role][0]==pin for role,pin in request["files"].items()),"producer complete15 input binding")
  need(result["new_exact_tangent_certificate_accepted"] is True and result["fallback_only_previous_proved_bounds"] is False and
       receipt["new_HiGHS_calls"]==1 and receipt["new_R_calls"]==receipt["new_inverse_calls"]==receipt["project_source_imports"]==0,
       "producer one LP and no reevaluation")
 else:
  for role in ("bundle","coupled_matrix","coupled_audit_report","coupled_audit_final"):
   need(request["files"][role]==READS[role][0],"previous same original "+role)
  need(result["new_LP_calls"]==result["new_model_calls"]==0 and result["new_upper_inverse_calls"]==1,"previous exact-check scope")
 need(result["Hamilton16_execution_class_covered"] is False and result["F32_deployment_blocker_closed"] is False,
      group+" original scope retained")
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
def nearest_even(n,d):
 q,r=divmod(n,d)
 return q+(2*r>d or (2*r==d and q%2==1))
def rounded_hex(value):
 count("rounding_requests")
 if value in ROUND_CACHE:return ROUND_CACHE[value]
 if value==0:out="0x0.0p+0"
 else:
  negative=value<0;n=abs(value.numerator);d=value.denominator;e=n.bit_length()-d.bit_length()
  if (n<d*(1<<e) if e>=0 else n*(1<<(-e))<d):e-=1
  need(e<=1023,"finite binary64 coefficient")
  if e>=-1022:
   shift=52-e;nn=n*(1<<shift) if shift>=0 else n;dd=d if shift>=0 else d*(1<<(-shift))
   mantissa=nearest_even(nn,dd)
   if mantissa==1<<53:mantissa=1<<52;e+=1
   need(-1022<=e<=1023 and 1<<52<=mantissa<1<<53,"normal binary64 rounding")
   out="0x1."+format(mantissa-(1<<52),"013x")+"p"+format(e,"+d")
  else:
   mantissa=nearest_even(n*(1<<1074),d)
   need(0<=mantissa<=1<<52,"subnormal rounding")
   if mantissa==0:out="0x0.0p+0"
   elif mantissa==1<<52:out="0x1.0000000000000p-1022"
   else:out="0x0."+format(mantissa,"013x")+"p-1022"
  if negative:out="-"+out
 ROUND_CACHE[value]=out;return out
def hex_fraction(text):
 need(type(text)is str and len(text)<=40,"finite hex size")
 match=re.fullmatch(r"(-?)0x([01])\.([0-9a-f]+)p([+-][0-9]+)",text)
 need(match is not None,"finite binary64 hex grammar")
 sign,whole,digits,power=match.groups();e=int(power);mantissa=int(whole+digits,16)
 if mantissa==0:
  need(text in ("0x0.0p+0","-0x0.0p+0"),"canonical zero hex");return F()
 need(len(digits)==13 and -1022<=e<=1023 and (whole=="1" or e==-1022),"canonical normal/subnormal exponent")
 exponent=e-4*len(digits);n=-mantissa if sign else mantissa
 return bound(F(n*(1<<exponent),1) if exponent>=0 else F(n,1<<(-exponent)))
def float_row(r):
 coeff,rhs=r
 return {"terms":[[j,rounded_hex(v)] for j,v in sorted(coeff.items())],"rhs":rounded_hex(rhs)}
def rebuild(data,problems,mapping):
 matrix=data["coupled_matrix"];audit=data["coupled_audit_report"];final=data["coupled_audit_final"];saved=data["producer:LP_SYSTEM.json"]
 need(audit["coupled_matrix_sha256"]==READS["coupled_matrix"][0]["sha256"] and audit["original_matrix_fully_retained"] is True and
      final["passed"] is True and final["exit_code"]==0,"original independent matrix gate")
 need(matrix["variables"]==mapping["variables"] and len(matrix["variables"])==360 and
      len(matrix["E"])==232 and len(matrix["F"])==2112,"original system dimensions")
 need(matrix["E"][:112]==mapping["equalities"] and matrix["F"][:392]==mapping["greater_equal_inequalities"],
      "all original physical rows retained")
 need({r["kind"] for r in matrix["E"]}=={"flow","alias","feature_alias"} and
      {r["kind"] for r in matrix["F"]}=={"minmass","quality","ratio21","shared_root_lipschitz"} and
      all(r["kind"]=="shared_root_lipschitz" for r in matrix["F"][1832:]),"necessary original class only")
 E=[];base=[]
 for raw,target in ((matrix["E"],E),(matrix["F"],base)):
  for r in raw:count("base_rows");target.append(sparse(r))
 flow=[];H=[]
 for c,p in enumerate(problems):
  leaf_mass={}
  for col,chance in p["leaves"]:accum(leaf_mass,col,chance)
  leaf_mass=clean(leaf_mass)[0];indices=[];from_flow={}
  for n in range(9):
   expected={45*c+5*n+a:F(1) for a in range(5)}
   if n:expected[45*c+(n-1)//2]=F(-1,2)
   target=clean(expected,F() if n else F(1))
   matches=[i for i,r in enumerate(E) if r==target and matrix["E"][i]["kind"]=="flow"]
   need(len(matches)==1,"unique original node flow");index=matches[0];indices.append(index)
   for col,value in E[index][0].items():accum(from_flow,col,value)
  need(clean(from_flow)[0]==leaf_mass and sum(E[i][1] for i in indices)==1,"leaf/flow mass identity")
  flow.append(indices);H.append(leaf_mass)
 need(sum(r["kind"]=="flow" for r in matrix["E"])==72,"all original flow rows")
 numeric=[];transforms=[];quality_keys=set()
 for i,(raw,original) in enumerate(zip(matrix["F"],base)):
  if raw["kind"]!="quality":numeric.append(original);continue
  count("quality_rows");c,m=raw["context"],raw["modality"];need((c,m) not in quality_keys,"unique quality");quality_keys.add((c,m))
  p=problems[c];coeff={}
  for leaf,(col,chance) in enumerate(p["leaves"]):accum(coeff,col,chance*p["quality"][leaf][m])
  kappa=p["kappa"][m];scale=p["scales"][m] or F(1)
  need(original==clean(coeff,kappa),"independent physical quality row")
  normalized={col:(coeff.get(col,F())-kappa*H[c].get(col,F()))/scale for col in set(coeff)|set(H[c])}
  numeric.append(clean(normalized))
  transforms.append({"index":i,"context":c,"modality":m,"scale":pair(scale),"kappa":pair(kappa),"flow":flow[c]})
 need(quality_keys=={(c,m) for c in range(8) for m in range(4)},"all32 original quality rows")
 need(saved["quality_transforms"]==transforms,"all original quality scaling records")
 cuts=[];cut_records=[]
 for c,p in enumerate(problems):
  work()
  for g,leaves in enumerate(p["groups"]):
   for j in range(17):
    t=F(j,16);constant=2*B*t**3;slope=A+3*B*t*t;coeff={}
    for leaf in leaves:
     col,chance=p["leaves"][leaf];accum(coeff,col,chance*(p["phi"][leaf]+constant))
    accum(coeff,360+7*c+g,-slope);r=clean(coeff);cuts.append(r);count("cuts")
    cut_records.append({"kind":"inner","context":c,"group":g,"grid_index":j,**saved_row(r)})
  for j in range(17):
   t=F(j,16);col,chance=p["leaves"][0]
   coeff={col:chance*p["phi"][0],416+c:-(A+3*B*t*t)}
   for g in range(7):accum(coeff,360+7*c+g,F(1))
   r=clean(coeff,-2*B*t**3);cuts.append(r);count("cuts")
   cut_records.append({"kind":"root","context":c,"grid_index":j,**saved_row(r)})
 need(saved["all_exact_cuts"]==cut_records,"all1088 cuts independently reconstructed in contract order")
 bounds=[]
 for j in range(N):count("unit_rows");bounds.append(clean({j:F(-1)},F(-1)))
 G=base+cuts+bounds;Fp=numeric+cuts+bounds
 scalar={"variables":424,"original_occupancies":360,"group_z":56,"root_U":8,"equalities":232,"original_F_rows":2112,
         "cut_rows":1088,"unit_upper_rows":424,"total_F_rows":3624,"base_columns_padded_with_zero":64,"A_tau_delta_gamma_rows_added":0}
 need(all(saved[k]==v for k,v in scalar.items()),"all dimensions and original-class rows")
 need(saved["original_coupled_matrix"]==READS["coupled_matrix"][0] and saved["grid"]==[pair(F(j,16)) for j in range(17)] and
      rat(saved["a"])==A and rat(saved["b"])==B,"fixed grid and coefficients")
 need(saved["variable_order"]=={"u":[0,360],"z":[360,416],"U":[416,424],"z_index":"360+7*context+public_group"} and
      saved["unit_upper_rule"]=={"first_F_row":3200,"rows":424,"column_j_row":"-x_j >= -1"} and
      saved["objective_terms"]==[[j,"1","8"] for j in range(416,424)],"variable, row and objective order")
 need(saved["public_groups"]==[{"context":c,"groups":p["groups"]} for c,p in enumerate(problems)] and
      saved["nonnegative_variables"] is True and saved["linprog_uses_Aub_minus_F_and_bub_minus_f"] is True and
      saved["no_altered_quality_support_or_profiles"] is True,"all public groups and nonnegative variables")
 need(saved["only_objective"]=="implicit_cubic_q8over9" and rat(saved["variance_free_grid_error_bound"])==F(17,221184) and
      saved["grid_error_is_not_original_gap_or_dual_error"] is True,"grid error scope")
 hashes={"exact_E_sha256":hashlib.sha256(canonical([saved_row(r) for r in E])).hexdigest(),
         "exact_F_sha256":hashlib.sha256(canonical([saved_row(r) for r in G])).hexdigest(),
         "numeric_E_binary64_sha256":hashlib.sha256(canonical([float_row(r) for r in E])).hexdigest(),
         "numeric_F_preconditioned_binary64_sha256":hashlib.sha256(canonical([float_row(r) for r in Fp])).hexdigest()}
 need(all(saved[k]==v for k,v in hashes.items()),"complete exact and independently rounded matrix digests")
 OBSERVED["matrix"]={**scalar,**hashes,"all1088_sparse_rows_equal":True,"all32_original_quality_rebuilt":True,
  "all72_flow_leaf_mass_identities":True,"all424_unit_upper_rows_valid":True,"original_catalogue":OBSERVED["catalogue"],
  "no_project_source_import":True,"all_matrices_rebuilt_from_original_inputs":True}
 return E,G,Fp,transforms

def transpose(rows,weights):
 need(len(rows)==len(weights),"dual vector length");out=[F() for _ in range(N)]
 for (coeff,_),weight in zip(rows,weights):
  if weight:
   for col,value in coeff.items():out[col]+=value*weight
 return [bound(x) for x in out]
def dual_value(E,G,y,z):
 return bound(sum((r[1]*v for r,v in zip(E,y)),F())-sum((r[1]*v for r,v in zip(G,z)),F()))
def check_dual(data,E,G,Fp,transforms):
 raw=data["producer:NUMERICAL.json"]["record"];certificate=data["producer:CERTIFICATES.json"]
 need(raw["objective"]=="implicit_cubic_q8over9" and raw["method"]=="highs-ds" and raw["K"]==16 and raw["exception"] is None,
      "one actual implicit numerical proposal")
 expected={"time_limit":4.0,"maxiter":10000,"presolve":True,"primal_feasibility_tolerance":1e-9,
           "dual_feasibility_tolerance":1e-9,"threads":1,"parallel":False}
 need(raw["options"]==expected,"original fixed solver options")
 numeric=raw["result"]
 need(numeric["success"] is True and numeric["status"]==0 and len(numeric["equality_marginals_hex"])==232 and
      len(numeric["inequality_marginals_hex"])==3624,"normal finite marginal shapes")
 y0=[];unprojected=[]
 for text in numeric["equality_marginals_hex"]:count("dyadic_marginals");y0.append(-hex_fraction(text))
 for text in numeric["inequality_marginals_hex"]:count("dyadic_marginals");unprojected.append(-hex_fraction(text))
 z0=[max(F(),v) for v in unprojected];y=list(y0);z=list(z0)
 for transform in transforms:
  i=transform["index"];z[i]=bound(z[i]/rat(transform["scale"]));increment=rat(transform["kappa"])*z[i]
  for eq in transform["flow"]:y[eq]+=increment
 y=list(map(bound,y));z=list(map(bound,z))
 numerical_columns=[bound(e-f) for e,f in zip(transpose(E,y0),transpose(Fp,z0))]
 original_columns=[bound(e-f) for e,f in zip(transpose(E,y),transpose(G,z))]
 for original,numerical in zip(original_columns,numerical_columns):
  count("scaled_columns");need(original==numerical,"independent exact quality rescaling")
 before_value=dual_value(E,G,y,z);need(before_value==dual_value(E,Fp,y0,z0),"rescaled objective equality")
 objective=[F()]*416+[F(1,8)]*8;before=[];eps=[]
 for j,(value,cost) in enumerate(zip(original_columns,objective)):
  count("dual_columns");slack=bound(value-cost);before.append(slack);eps.append(max(F(),-slack))
  need(G[3200+j]==({j:F(-1)},F(-1)),"exact unit-upper identity");z[3200+j]=bound(z[3200+j]+eps[-1])
 after=[bound(e-f-c) for e,f,c in zip(transpose(E,y),transpose(G,z),objective)]
 for j,value in enumerate(after):
  count("dual_columns");need(value==before[j]+eps[j] and value>=0,"independent repaired column")
 upper=dual_value(E,G,y,z);delta=bound(sum(eps,F()))
 need(upper-before_value==delta and all(v>=0 for v in z),"independent weak-dual bound")
 need(certificate["new_certificate_accepted_for_current_run"] is True and certificate["fallback_only_previous_bound"] is False,
      "producer accepted new certificate")
 target=certificate["record"]
 for name,values in {"y_original":y,"z_original_repaired":z,"columns_before_repair":before,
                     "epsilon_per_variable":eps,"columns_after_repair":after}.items():
  need([rat(v) for v in target[name]]==values,"full certificate vector: "+name)
 need(rat(target["certified_tangent_upper"])==upper and rat(target["bound_before_repair"])==before_value and
      rat(target["repair_increment"])==delta and target["negative_numeric_z_clipped"]==sum(v<0 for v in unprojected),
      "exact certificate values")
 need(target["valid"] is True and target["K"]==16 and target["variables"]==424 and target["original_E_rows"]==232 and
      target["original_F_plus_cuts_bounds"]==3624 and rat(target["a"])==A and rat(target["b"])==B,"certificate domains")
 need(all(target[k] is True for k in ("quality_scale_all424_columns_equal","quality_scale_objective_equal",
      "all424_upper_rows_verified","all424_final_columns_nonnegative","all_multipliers_nonnegative",
      "grid_error_does_not_bound_solver_dual_suboptimality")) and target["exact_LP_optimum_proved"] is False and
      target["original_shared_NDU_global_optimum_proved"] is False,"certificate limited claims")
 need(rat(target["variance_free_grid_error_bound"])==F(17,221184),"grid error unchanged")
 OBSERVED["numeric"]={"binary64_coefficients_rounded_with_integers_only":True,"rounding":"nearest ties to even",
  "marginals_decoded_exactly_without_float_fromhex":3856,"all_scaled_matrix_digests_equal":True,
  "solver_reexecutions":0,"primal_not_used_as_shared_head_candidate":True,
  "coefficient_rounding_requests":COUNTS["rounding_requests"],"distinct_rational_roundings":len(ROUND_CACHE)}
 OBSERVED["dual"]={"all424_original_scale_equalities":True,"all424_final_columns_nonnegative":True,
  "original_scale_y":[pair(v) for v in y],"repaired_original_scale_z":[pair(v) for v in z],
  "columns_before":[pair(v) for v in before],"epsilon_per_variable":[pair(v) for v in eps],
  "columns_after":[pair(v) for v in after],"bound_before":pair(before_value),"repair_increment":pair(delta),
  "certified_global_upper":pair(upper),"all_saved_vectors_equal":True,
  "exact_LP_optimum_proved":False,"original_NDU_global_optimum_proved":False}
 return upper

def check_gaps(data,upper):
 old=data["previous:RESULT.json"]["profile_gaps"];new=data["producer:RESULT.json"];prior_lower=data["previous:LOWER_CHECK.json"]
 lower=data["producer:LOWER.json"]
 need(lower["previous_normal_accepted"] is True and lower["same_three_profile_lower_intervals"]==old and
      lower["lower_values_reused_not_recomputed"] is True and lower["new_R_or_inverse_calls"]==0 and
      lower["Hamilton_reference_excluded"] is True,"same complete previously proved lower table")
 policies={p["label"]:p for p in prior_lower["policies"]}
 need(prior_lower["Hamilton16_reference_is_not_global_class_lower"] is True and
      set(policies)==set(LABELS)|{"original_Hamilton16_incumbent"},"four previous policies retained")
 for label in LABELS:
  p=policies[label]
  need(p["all32_quality_pass"] is True and p["all24_root_intervals_equal"] is True and
       p["two_stage_real_shared_class_verified"] is True and set(p["profiles"])==set(PROFILES),"three valid real shared lower policies")
 need(len(old)==3 and [r["profile"] for r in old]==list(PROFILES),"all three profiles separately")
 rebuilt=[]
 for prior in old:
  name=prior["profile"];old_upper=rat(prior["strengthened_global_upper"])
  selected=min(old_upper,upper) if name=="implicit_cubic_q8over9" else old_upper;choices=[]
  need([p["label"] for p in prior["all_three_real_lower_choices"]]==list(LABELS),"same three lower choices")
  for entry in prior["all_three_real_lower_choices"]:
   count("gap_cases");lo,hi=map(rat,entry["value_interval"])
   need(0<=lo<=hi<=1 and selected>=lo and entry["value_interval"]==policies[entry["label"]]["profiles"][name],
        "old exact interval and certified domination")
   choices.append({"label":entry["label"],"value_interval":entry["value_interval"],
    "certified_optimality_gap_interval":[pair(F()),pair(bound(selected-lo))],
    "upper_minus_candidate_value_interval":[pair(bound(selected-hi)),pair(bound(selected-lo))],
    "difference_interval_is_not_a_positive_optimality_gap_lower_bound":True})
  best=max(rat(p["value_interval"][0]) for p in choices);label=next(p["label"] for p in choices if rat(p["value_interval"][0])==best)
  rebuilt.append({"profile":name,"original_linear_upper":prior["original_global_upper"],
   "previous_Jensen_or_original_upper":prior["strengthened_global_upper"],
   "new_tangent_certificate_upper":pair(upper) if name=="implicit_cubic_q8over9" else None,
   "selected_global_upper":pair(selected),"strict_upper_improvement":selected<old_upper,
   "upper_reduction":pair(bound(old_upper-selected)),"largest_proven_lower":pair(best),
   "largest_proven_lower_label":label,"certified_optimality_gap_interval":[pair(F()),pair(bound(selected-best))],
   "all_three_real_lower_choices":choices,"Hamilton16_reference_used_as_class_lower":False,
   "mean_and_MV_prior_certificate_reused":name!="implicit_cubic_q8over9",
   "original_shared_NDU_global_optimum_proved":False})
 need(new["profile_gaps"]==rebuilt,"full independent three-profile exact gap table")
 need(new["new_exact_tangent_certificate_accepted"] is True and new["fallback_only_previous_proved_bounds"] is False and
      new["original_shared_NDU_global_optimum_proved"] is False and new["grid_error_is_not_original_gap_or_dual_error"] is True,
      "new result keeps correct scope")
 OBSERVED["gaps"]={"profile_gaps":rebuilt,"all_nine_candidate_gaps_equal":True,"old_lower_intervals_not_recomputed":True,
                  "all_three_profiles_retained":True,"Hamilton_reference_excluded":True,"original_NDU_optimum_not_closed":True}
 return rebuilt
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
              "producer":normal_gate(data,"producer",NEW_NAMES,"COMPLETE_ONE_TANGENT_LP_AND_EXACT_GLOBAL_GAPS")}
  problems,mapping=catalogue(READS["bundle"][1])
  emit(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{r:p for r,(p,_) in READS.items()},
   "runtime":runtime,"original_normals":provenance,"scope":"fixed original catalog/public groups; box4 exact-real continuous class",
   "no_project_scientific_imports":True,"no_new_solver_R_model_inverse":True})
  E,G,Fp,transforms=rebuild(data,problems,mapping)
  upper=check_dual(data,E,G,Fp,transforms);check_gaps(data,upper)
  expected={"base_rows":2344,"cuts":1088,"unit_rows":424,"quality_rows":32,"scaled_columns":424,"dual_columns":848,
            "dyadic_marginals":3856,"gap_cases":9,"solver_calls":0,"new_R_calls":0,"new_inverse_calls":0,"model_calls":0,"project_imports":0}
  need(all(COUNTS[k]==v for k,v in expected.items()),"all fixed verification work complete")
  for pin,raw in READS.values():need(read(pin)==raw,"all inputs unchanged after verification")
  postimages=True;status,exit_code="COMPLETE_INDEPENDENT_RATIONAL_TANGENT_CERTIFICATE",0
 except Rejected as error:status,reason="REJECTED_INPUT_OR_CERTIFICATE",str(error)
 except (Limited,MemoryError,TimeoutError) as error:status,reason="UNKNOWN_RESOURCE_PREFIX",type(error).__name__+":"+str(error)
 except OSError as error:status,reason="UNKNOWN_IO",type(error).__name__+":"+str(error)
 except Exception as error:status,reason="UNKNOWN_IMPLEMENTATION",type(error).__name__+":"+str(error)
 primary={"status":status,"reason":reason,"exit_code":exit_code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned or UNSEALED:raise Limited("not sealable")
  emit(directory,"MATRIX_CHECK.json",{"schema":SCHEMA+".matrix","result":OBSERVED["matrix"]})
  emit(directory,"NUMERIC_CHECK.json",{"schema":SCHEMA+".numeric","result":OBSERVED["numeric"]})
  emit(directory,"DUAL_CHECK.json",{"schema":SCHEMA+".dual","result":OBSERVED["dual"]})
  emit(directory,"GAPS_CHECK.json",{"schema":SCHEMA+".gaps","result":OBSERVED["gaps"]})
  emit(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"complete":exit_code==0,
   "independent_new_upper_validated":exit_code==0,"no_new_optimization_R_inverse_model":True,
   "source_imports":0,"certificate_is_not_proof_of_exact_LP_optimum":True,"original_NDU_global_optimum_proved":False,
   "Hamilton16_class_covered":False,"F32_deployment_closed":False,"adopted":False,"normal_exit0_eight_outputs_required":True})
  emit(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,"CPU_seconds":time.process_time(),
   "wall_seconds":time.monotonic()-START,"maxrss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
   "all_input_postimages_verified":postimages,"project_scientific_source_imports":0,"solver_model_R_inverse_calls":0,
   "proof_arithmetic":"Fraction and integer IEEE754 rounding; no float/fromhex arithmetic in certificate math",
   "count_scope":"explicit guarded work and checks only; not all Fraction/native operations"})
  emit(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}=={r["name"] for r in WRITTEN},"exact output namespace")
  need(exit_code!=0 or len(WRITTEN)==8,"complete eight outputs");complete=True
 except Exception as error:status,reason,exit_code="UNKNOWN_PUBLICATION_PREFIX",type(error).__name__+":"+str(error),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":exit_code,"primary":primary,"publication_complete":complete,
                  "files":len(WRITTEN),"bytes":sum(r["bytes"] for r in WRITTEN)},sort_keys=True),flush=True)
 return exit_code

if __name__=="__main__":raise SystemExit(main())
