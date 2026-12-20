"""Independent frozen Phase-II-v2 result checks; standard library only.
No producer/evaluator/Torch/NumPy/SciPy import, optimizer, or model call.
ROOT alone runs this program after reviewing its complete source and inputs.
"""
import hashlib, io, json, math, os, resource, signal, stat, struct, sys, time, zipfile
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
SCHEMA="hepta.phase2.exact-real.independent-check.v1"
PINNED_INPUTS={'artifact:ADMISSION.json': [3659, 'ed2145f380aa4ba3b66fe81e3215ee933f766d697c531f6949fac12d7c87e32b'], 'artifact:CANDIDATES.json': [251176, 'f22af335d42fd39a6f36a2c2a7fe5c56bd766faa9822fa006c149f9b3ef36181'], 'artifact:EXACT_COMPARISONS.json': [56918, '48253aede21d00fdb393f70f2870881186c6f831b9c0b99a335a3f6ae4ca26d4'], 'artifact:GRADIENT_CHECK.json': [1517, 'e6811752bec752f4675d642b834e30c4f8a9dc745421798df17f77492e32bfd7'], 'artifact:MANIFEST.json': [1302, '59027da077ddcfac9345df85266f547255aea8d2cba90dd8242379ce2158e30d'], 'artifact:RECEIPT.json': [1524, '68da49d11735e7664cfc2426c0e04995e41dc54ebf0680b698f97561a621aff7'], 'artifact:RESULT.json': [718, '0c9a031b4fd1ef6fdb4f5ab593efa47752a6dd1b202314dd440015c00eded417'], 'artifact:TRACE.json': [9031, 'aa35b429c8c8680a0570ac65a8793a5ec4cb66547a8f32afd8636bcf0dacd929'], 'original:bundle': [670503, '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d'], 'original:catalog_reader': [48773, '1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de'], 'original:exact_R': [15300, 'f87083eece5133520afb3303d1007e59ccd2bd54ae4973ca0412ef67393fe14a'], 'original:independent_final': [471, '11063a6149bdf9790c0db082d4e17883b394532a7bb302cc6e14a9b55dad9d8c'], 'original:independent_report': [22377, '160584df5ea1b0cc8cb3751e5775198a2aa6026c422ba422574e4005bdd31e91'], 'original:polynomials': [19748, 'fb348e1c4547d4255d6e458136ae82efad1ce431157f4d2da87aea1c7451f093'], 'original:seed': [209280, '44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0'], 'producer_input': [2461, '1c674c7f7fbdccea2e65d03cc1188b348c8a9f7839666295548d5c48b3f9da97'], 'producer_normal': [4061, '76231d2e3f8ef91d940a6a33cb3244e8fd72ca849b1f23953888a194f814987b'], 'producer_source': [34321, 'e18a59e375bac7a386f5ea7351b0f321ccb157599fbe9789d5e602f678ac717a']}
PRODUCER="hepta.two-stage-shared-ndu-phase2.exact-real.v2"
SUCCESS="COMPLETE_EXACT_REAL_FIXED_MENU_NO_DEPLOYMENT_CLAIM"
CHECKPOINT="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
MODES=("text","image","audio","video")
TRAIN=("mean","implicit_cubic_q8over9")
PROFILES=("mean","recursive_mean_variance","implicit_cubic_q8over9")
Q32=1<<32;GRID=1<<80;DELTA=F.from_float(1e-10)
OUTPUTS=("CHECKS.json","RESULT.json","RECEIPT.json","MANIFEST.json")
CAPS={"ray_rows":26,"quality_minima":1456,"path_polynomials":112,"quality_rows":128,
      "cohorts":12,"recursive_nodes":768,"inverse_calls":1536,"bisection_steps":40960}
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS,WRITTEN={},[]
OBSERVED={"catalogue":None,"rays":[],"policies":[],"comparisons":[],
          "project_source_imports":0,"optimizer_calls":0,"model_calls":0,"new_gradient_evaluations":0}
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
def load(spec):
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_AFTER_ROOT_NORMAL_V2","frozen input")
 need(spec["source"]["path"]==str(Path(__file__).resolve()),"own source")
 READS["checker_source"]=(spec["source"],read(spec["source"]))
 need(set(spec["files"])==set(PINNED_INPUTS),"exact input roles")
 for role,expected in PINNED_INPUTS.items():
  pin=spec["files"][role];need((pin["bytes"],pin["sha256"])==tuple(expected),"frozen "+role);READS[role]=(pin,read(pin))
 need(sum(len(x[1]) for x in READS.values())<=6<<20,"joint input cap")
 excluded={"checker_source","producer_source","original:bundle","original:exact_R","original:catalog_reader"}
 return {k:parse(raw) for k,(_,raw) in READS.items() if k not in excluded}

def terminal(data):
 normal=data["producer_normal"]
 need(normal["state"]=="NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and normal["launch"]["chunk_id"]=="05dd28"
      and normal["launch"]["session_id"]==50373 and normal["terminal"]["chunk_id"]=="c10094" and normal["terminal"]["exit_code"]==0,"ROOT original normal terminal")
 end=parse(normal["terminal"]["output"])
 need(end["exit_code"]==0 and end["publication_complete"] is True and end["files"]==8 and end["bytes"]==325845 and end["status"]==SUCCESS,"complete original terminal")
 names={"ADMISSION.json","GRADIENT_CHECK.json","TRACE.json","CANDIDATES.json","EXACT_COMPARISONS.json","RESULT.json","RECEIPT.json","MANIFEST.json"}
 need(len(normal["artifacts"])==8 and {r["name"] for r in normal["artifacts"]}==names,"eight original artifacts")
 for row in normal["artifacts"]:
  pin,raw=READS["artifact:"+row["name"]]
  need({k:row[k] for k in ("bytes","sha256","git_blob")}==ident(raw) and row["path"]==pin["path"],"normal artifact full bytes")
 manifest=data["artifact:MANIFEST.json"]
 need(manifest["manifest_excludes_itself"] is True and len(manifest["files"])==7 and {r["name"] for r in manifest["files"]}==names-{"MANIFEST.json"},"original manifest")
 for row in manifest["files"]:need({k:row[k] for k in ("bytes","sha256","git_blob")}==ident(READS["artifact:"+row["name"]][1]),"manifest byte identity")
 spec=data["producer_input"]
 need(spec["schema"]==PRODUCER+".input" and spec["state"]=="FROZEN_EXACT_REAL_INDEX3_NOT_TORCH" and spec["selected_index"]==3,"v2 original scope")
 need(spec["source"]==READS["producer_source"][0],"producer source only read")
 for role,pin in spec["files"].items():need(READS["original:"+role][0]==pin,"original dependency")
 adm=data["artifact:ADMISSION.json"]
 need(adm["input_pins"]=={**spec["files"],"source":spec["source"]},"admission pins")
 result=data["artifact:RESULT.json"]
 need(result["status"]==SUCCESS and result["exit_code"]==0 and result["finite_menu_complete"] is True and result["adopted"] is False
      and result["F32_deployment_blocker_closed"] is False and result["global_optimum"] is None and result["counts"]==end["primary"]["counts"],"actual result scope")
 need(result["counts"]["ray_candidates"]==26 and result["counts"]["exact_cohorts"]==12 and result["counts"]["exact_R_calls"]==768,"complete producer schedule")
 gradients=data["artifact:GRADIENT_CHECK.json"];keys=set()
 need(gradients["complete"] is True and len(gradients["records"])==8,"eight saved gradient records")
 for row in gradients["records"]:
  keys.add((row["profile"],row["direction"],row["step"]));a,fd,error=row["analytic"],row["finite_difference"],row["absolute_error"]
  need(all(type(x)in(int,float) and math.isfinite(x) for x in (a,fd,error)) and error==abs(fd-a) and error<=1e-7*max(1,abs(fd),abs(a)),"saved gradient arithmetic, no new gradient evaluation")
 need(keys=={(name,d,h) for name in TRAIN for d in (0,1) for h in (1e-4,2e-5)},"saved gradient menu")
 return adm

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
 return problems

def stage(q,enforce=True):
 need(len(q)==5 and sum(q)==1 and min(q)>F(1,16),"positive stage law")
 p=[(16*x-1)/11 for x in q];need(sum(p)==1 and min(p)>0,"latent probabilities")
 if enforce:need(max(p)<=15*min(p),"exact P15")
 return p
def two_stage(value):
 need(type(value)is list and len(value)==2,"two stages")
 return [[rat(x) for x in row] for row in value]
def repaired(q):
 p=stage(q,False);t=F(1);u=F(1,5);uniform_slack=F(14,5)
 for i in range(5):
  for j in range(5):
   if i!=j:
    endpoint=15*p[j]-p[i]
    if endpoint<0:t=min(t,uniform_slack/(uniform_slack-endpoint))
 if t<1:t*=F((1<<40)-1,1<<40)
 pp=[bound(u+t*(x-u)) for x in p];out=[bound((1+11*x)/16) for x in pp];stage(out)
 return out,t
def law(q,problem):
 r,c=q;out=[]
 for path in problem["paths"]:
  if path==["STOP"]:out.append(r[4])
  elif path[-1]=="STOP":out.append(r[path[0]]*c[4]/2)
  else:out.append(r[path[0]]*c[path[2]]/4)
 need(len(out)==73 and min(out)>0 and sum(out)==1,"complete two-stage leaf law");return out
def path_coefficients(q0,q1,problem,gamma):
 r,c=q0;dr=[b-a for a,b in zip(r,q1[0])];dc=[b-a for a,b in zip(c,q1[1])];leaf=[]
 for path in problem["paths"]:
  if path==["STOP"]:leaf.append((F(),dr[4],r[4]))
  else:
   a=path[0];b=4 if path[-1]=="STOP" else path[2];h=F(1,2) if b==4 else F(1,4)
   leaf.append((h*dr[a]*dc[b],h*(dr[a]*c[b]+r[a]*dc[b]),h*r[a]*c[b]))
 original,guarded=[],[]
 for m in range(4):
  abc=[bound(sum(coeff[k]*quality[m] for coeff,quality in zip(leaf,problem["quality"]))) for k in range(3)]
  abc[2]=bound(abc[2]-problem["kappa"][m]);count("path_polynomials");original.append(tuple(abc))
  if m:
   s=problem["scales"][m];g=(bound(abc[0]/s),bound(abc[1]/s),bound((abc[2]-DELTA)/s-gamma))
   count("path_polynomials");guarded.append(g)
 return original,guarded
def minimum(abc,lam):
 a,b,c=abc;points=[(F(),c),(lam,bound((a*lam+b)*lam+c))];vertex=False
 if a>0:
  t=-b/(2*a)
  if 0<t<lam:points.append((t,bound((a*t+b)*t+c)));vertex=True
 point,value=min(points,key=lambda row:row[1]);count("quality_minima");return value,point,vertex
def verify_rays(data,problems,admission):
 seed=data["original:seed"]["records"][3];q0=[[rat(x) for x in seed[k+"_q"]] for k in ("root","child")]
 for q in q0:stage(q)
 tau=rat(seed["tau"]);gamma=tau/16;need(tau>0 and rat(admission["tau"])==tau and rat(admission["gamma"])==gamma,"original implementation buffer")
 records=data["artifact:CANDIDATES.json"]["records"];need(len(records)==2 and [x["profile"] for x in records]==list(TRAIN),"two frozen menus")
 selected=[]
 for record in records:
  work();raw=two_stage(record["raw_endpoint_q"]);fixed,factors=zip(*(repaired(q) for q in raw))
  need([rat(x) for x in record["P15_repair_factors"]]==list(factors),"independent latent P15 repair")
  orig,guard=[],[]
  for problem in problems:
   a,b=path_coefficients(q0,fixed,problem,gamma);orig.extend(a);guard.extend(b)
  need([[rat(x) for x in row] for row in record["original_path_polynomials_ABC"]]==[list(x) for x in orig]
       and [[rat(x) for x in row] for row in record["guarded_path_polynomials_ABC"]]==[list(x) for x in guard],"all direct physical path coefficients")
  need(len(orig)==32 and len(guard)==24 and all(x[2]>=0 for x in orig) and all(x[2]>0 for x in guard),"strict original seed")
  need(len(record["rays"])==13,"thirteen frozen rays");summary=[];eligible=[]
  for k,row in enumerate(record["rays"]):
   work();count("ray_rows");lam=F(1,1<<k);need(row["index"]==k and rat(row["lambda"])==lam,"fixed ray index/lambda")
   q=[[bound(a+lam*(b-a)) for a,b in zip(s,t)] for s,t in zip(q0,fixed)]
   for s in q:stage(s)
   need([[rat(x) for x in row[key]] for key in ("root_q","child_q")]==q,"entire repaired ray endpoint")
   om=[minimum(abc,lam) for abc in orig];gm=[minimum(abc,lam) for abc in guard]
   need([rat(x) for x in row["all_32_original_prefix_minima"]]==[x[0] for x in om]
        and [rat(x) for x in row["all_24_guarded_prefix_minima"]]==[x[0] for x in gm],"all56 exact prefix minima")
   need(row["original_internal_vertices_checked"]==[i for i,x in enumerate(om) if x[2]] and
        row["guarded_internal_vertices_checked"]==[i for i,x in enumerate(gm) if x[2]],"all internal vertices")
   feasible=all(x[0]>=0 for x in om+gm);need(row["entire_prefix_feasible"] is feasible,"exact prefix feasibility")
   score=row["numeric_objective"]
   need((type(score)is float and math.isfinite(score)) if feasible else score is None,"saved numeric proposal score presence")
   if feasible:eligible.append((k,score,q))
   summary.append({"index":k,"lambda":pair(lam),"feasible":feasible,
    "negative_original_rows":[i for i,x in enumerate(om) if x[0]<0],
    "negative_guard_rows":[{"row":i,"minimum":pair(x[0]),"at":pair(x[1])} for i,x in enumerate(gm) if x[0]<0],
    "internal_vertices":sum(x[2] for x in om+gm)})
  chosen=record["selected_index"];reported=[[rat(x) for x in record[key]] for key in ("selected_root_q","selected_child_q")]
  if chosen is None:
   need(reported==q0 and record["selected_label"]==record["profile"]+":retained_index3","retained original seed")
   need(all(score<=record["selected_numeric_objective"] for _,score,_ in eligible),"saved numeric retention rule")
  else:
   need(type(chosen)is int and 0<=chosen<13,"selected ray index")
   found=[x for x in eligible if x[0]==chosen];need(len(found)==1 and found[0][2]==reported,"selected exact feasible law")
   best=max(eligible,key=lambda x:x[1]);need(chosen==best[0] and record["selected_numeric_objective"]==best[1],"saved feasible-ray numeric ordering, not numeric re-evaluation")
   need(record["selected_label"]==record["profile"]+":selected_ray","selected label")
  selected.append((record["selected_label"],reported));OBSERVED["rays"].append({"profile":record["profile"],"selected_index":chosen,"rows":summary})
 return q0,selected

def inverse(rhs,a,b):
 count("inverse_calls");need(0<=rhs<=1 and a>=1 and b>=0,"inverse domain")
 if b==0:
  value=bound(rhs/a);return value,value
 low,high=0,GRID
 for k in range(80):
  if k%16==0:work()
  count("bisection_steps");middle=(low+high)//2;x=F(middle,GRID)
  if a*x+b*x*x*x<rhs:low=middle
  else:high=middle
 lo,hi=F(low,GRID),F(high,GRID)
 need(high-low==1 and a*lo+b*lo**3<=rhs<=a*hi+b*hi**3,"independent integer-grid inverse enclosure")
 return lo,hi
def node(rows,name):
 count("recursive_nodes");need(rows and sum(w for w,_,_ in rows)==1 and all(w>0 and 0<=lo<=hi<=1 for w,lo,hi in rows),"exact node domain")
 alpha=F() if name=="mean" else F(1,4)
 a,b=(F(9,8),F(1,64)) if name=="implicit_cubic_q8over9" else (F(1),F())
 intervals=[]
 for side in (1,2):
  m=bound(sum(row[0]*row[side] for row in rows))
  variance=bound(sum(row[0]*(row[side]-m)**2 for row in rows))
  need(0<=variance<=m*(1-m),"independent centered variance")
  intervals.append(inverse(bound(m-alpha*variance),a,b))
 result=intervals[0][0],intervals[1][1]
 need(0<=result[0]<=result[1]<=1 and result[1]-result[0]<=F(1,1<<77),"recursive interval width")
 return result
def assess(label,laws,problems,saved):
 need(saved["label"]==label and len(laws)==8 and len(saved["quality"])==8 and set(saved["profiles"])==set(PROFILES),"saved policy namespace")
 for c,(mu,problem,row) in enumerate(zip(laws,problems,saved["quality"])):
  need(len(mu)==73 and sum(mu)==1 and min(mu)>0 and row["context"]==c,"complete assessed leaf law")
  margins=[]
  for m in range(4):
   count("quality_rows");margins.append(bound(sum(mu[i]*problem["quality"][i][m] for i in range(73))-problem["kappa"][m]))
  need([rat(x) for x in row["margins"]]==margins and row["pass"]==[x>=0 for x in margins] and all(x>=0 for x in margins),"all original quality margins")
 need(saved["all_32_quality_pass"] is True,"all32 saved quality flag")
 profiles={}
 for name in PROFILES:
  count("cohorts");target=saved["profiles"][name];roots=[]
  need(len(target["roots"])==8 and target["no_extra_data_mixing_utility"] is True,"eight roots without extra aggregator")
  for c,(mu,problem,reported) in enumerate(zip(laws,problems,target["roots"])):
   work();phi=problem["phi"];outer=[(mu[0],phi[0],phi[0])]
   for group in problem["groups"]:
    reach=sum(mu[i] for i in group);inner=node([(mu[i]/reach,phi[i],phi[i]) for i in group],name)
    outer.append((reach,inner[0],inner[1]))
   value=node(outer,name);need(reported["context"]==c and tuple(rat(x) for x in reported["value"])==value,"full independent root interval")
   roots.append(value)
  mean=tuple(bound(sum(row[side] for row in roots)/8) for side in (0,1))
  need(tuple(rat(x) for x in target["global_interval"])==mean,"full independent global interval")
  profiles[name]=mean
 OBSERVED["policies"].append({"label":label,"all32_quality_pass":True,"all24_root_intervals_equal":True,
   "profiles":{name:[pair(x) for x in v] for name,v in profiles.items()},
   "two_stage_real_shared_class_verified":label!="original_Hamilton16_incumbent"})
 return profiles
def difference(candidate,reference):
 lo,hi=bound(candidate[0]-reference[1]),bound(candidate[1]-reference[0])
 return {"delta_interval":[pair(lo),pair(hi)],"strictly_positive":lo>0,"strictly_negative":hi<0}
def comparisons(data,problems,q0,selected):
 report=data["artifact:EXACT_COMPARISONS.json"]["result"]
 need(report["original_R_bits"]==80 and report["R_START_set_once_to_this_START"] is True and report["original_R_100second_guard_unchanged"] is True,"producer R precision and guard scope")
 policies=[("index3_exact_real",[law(q0,p) for p in problems]),("original_Hamilton16_incumbent",[p["baseline"] for p in problems])]
 policies.extend((label,[law(q,p) for p in problems]) for label,q in selected)
 need(len(policies)==len(report["policies"])==4 and len(report["comparisons"])==2,"four policy comparison")
 values=[assess(label,laws,problems,saved) for (label,laws),saved in zip(policies,report["policies"])]
 for k,saved in enumerate(report["comparisons"]):
  label=policies[k+2][0];expected={}
  for j in (0,1):expected[policies[j][0]]={name:difference(values[k+2][name],values[j][name]) for name in PROFILES}
  need(saved["training_profile"]==TRAIN[k] and saved["label"]==label and saved["deltas"]==expected,"all exact comparison intervals and signs")
  need(saved["strict_improvement_over_index3"] is expected["index3_exact_real"][TRAIN[k]]["strictly_positive"] and
       saved["strict_improvement_over_original_Hamilton16"] is expected["original_Hamilton16_incumbent"][TRAIN[k]]["strictly_positive"]
       and saved["adopted"] is False and saved["new_F32_Torch_or_fine64_realization"] is False,"comparison scope flags")
  OBSERVED["comparisons"].append({"training_profile":TRAIN[k],"label":label,"deltas":expected})
 cross={name:difference(values[2][name],values[3][name]) for name in PROFILES}
 OBSERVED["mean_trained_minus_NDU_trained"]=cross
 OBSERVED["mean_trained_is_stronger_on_primary_NDU"]=cross["implicit_cubic_q8over9"]["strictly_positive"]
 OBSERVED["binary64_objective_values_not_reexecuted"]=True
 OBSERVED["independent_exact_values_do_not_certify_SLSQP_global_optimality"]=True

def limits():
 need(sys.platform=="linux" and sys.version_info[:3]==(3,12,16) and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,"fixed standalone interpreter")
 observed={}
 for name,soft,hard in (("CPU",30,31),("AS",536870912,536870912),("FSIZE",1048576,1048576),("NOFILE",64,64),("CORE",0,0)):
  kind=getattr(resource,"RLIMIT_"+name);a,b=resource.getrlimit(kind);hard=hard if b==resource.RLIM_INFINITY else min(hard,b)
  soft=min(soft,hard) if a==resource.RLIM_INFINITY else min(soft,hard,a);resource.setrlimit(kind,(soft,hard));observed[name]=list(resource.getrlimit(kind))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});nice=os.getpriority(os.PRIO_PROCESS,0)
 if nice<15:os.nice(15-nice)
 signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(45)
 return {"python":sys.version,"executable":sys.executable,"rlimits":observed,"nice":os.getpriority(os.PRIO_PROCESS,0),
         "affinity":sorted(os.sched_getaffinity(0)),"work_cpu_seconds":25,"work_wall_seconds":40,
         "sealing_cpu_seconds":28,"sealing_wall_seconds":43,"alarm_seconds":45,"wall_start_after_stdlib_imports":True,
         "cgroup":False,"external_watchdog":False,"scientific_module_imports":0}
def save(directory,name,value):
 work(True);raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 need(name in OUTPUTS and name not in {x["name"] for x in WRITTEN} and len(raw)<=1<<20 and sum(x["bytes"] for x in WRITTEN)+len(raw)<=2<<20,"bounded fresh output")
 fd=os.open(directory/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as stream:need(stream.write(raw)==len(raw),"complete output write");stream.flush();os.fsync(stream.fileno())
 need((directory/name).read_bytes()==raw,"full output readback");WRITTEN.append({"name":name,**ident(raw)})
def main():
 directory=None;owned=False;runtime=None;status,reason,code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();raw=sys.stdin.buffer.read(32769);need(len(raw)<=32768,"stdin cap");spec=parse(raw)
  directory=Path(spec["output"])
  need(directory.is_absolute() and ".." not in directory.parts and not directory.exists() and
       not any(p.is_symlink() for p in (directory,*directory.parents)),"fresh own output directory")
  directory.mkdir(mode=0o700);owned=True
  data=load(spec);adm=terminal(data);problems=catalogue(READS["original:bundle"][1]);q0,selected=verify_rays(data,problems,adm)
  comparisons(data,problems,q0,selected)
  need(all(COUNTS[k]==v for k,v in CAPS.items()),"complete fixed independent check schedule")
  for pin,body in READS.values():need(read(pin)==body,"full input postimage")
  status,code="COMPLETE_INDEPENDENT_PHASE2_V2_CHECK_NO_ADOPTION",0
 except Rejected as exc:status,reason="REJECTED_SAVED_RESULT",str(exc)
 except (Limited,MemoryError,TimeoutError) as exc:status,reason="UNKNOWN_RESOURCE_LIMIT",type(exc).__name__+":"+str(exc)
 except OSError as exc:status,reason="UNKNOWN_IO",type(exc).__name__+":"+str(exc)
 except Exception as exc:status,reason="UNKNOWN_IMPLEMENTATION",type(exc).__name__+":"+str(exc)
 primary={"status":status,"reason":reason,"exit_code":code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned:raise Limited("output not owned")
  save(directory,"CHECKS.json",{"schema":SCHEMA+".checks","complete":code==0,**OBSERVED})
  save(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"all_original_results_unchanged":code==0,
       "source_modules_imported":0,"optimizer_calls":0,"model_calls":0,"adopted":False,
       "normal_exit0_and_four_complete_original_outputs_required":True})
  save(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,"CPU_seconds":time.process_time(),
       "wall_seconds":time.monotonic()-START,"rss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
       "input_pins":{k:v[0] for k,v in READS.items()},"scientific_results_only_if_original_terminal_is_normal_exit0":True})
  save(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}==set(OUTPUTS)=={x["name"] for x in WRITTEN},"four-file namespace");complete=True
 except Exception as exc:status,reason,code="UNKNOWN_PUBLICATION_PREFIX",type(exc).__name__+":"+str(exc),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":code,"primary":primary,"publication_complete":complete,
                   "files":len(WRITTEN),"bytes":sum(x["bytes"] for x in WRITTEN)},sort_keys=True),flush=True)
 return code
if __name__=="__main__":raise SystemExit(main())
