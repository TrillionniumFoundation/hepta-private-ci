"""Independent original-dual to exact-prefix-v3 gap check and one cubic tightening.

Standard library only; no project module, optimizer, or model import.
Known mathematical helpers are statically copied from the independently
reviewed v2 checker, not dynamically imported. ROOT is the only launcher.
"""
import hashlib, io, json, math, os, resource, signal, stat, struct, sys, time, zipfile
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
SCHEMA="hepta.original-upper-to-v3-gap-link.v1"
FIXED={'bundle': (670503, '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d'), 'catalog_reader': (48773, '1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de'), 'exact_R': (15300, 'f87083eece5133520afb3303d1007e59ccd2bd54ae4973ca0412ef67393fe14a'), 'seed': (209280, '44b0108d7d47f8b6e39765926ba87043f003f3cd4ca09c35e33d0e3848770bb0'), 'coupled_matrix': (378114, '1c751665ae30551104d09c1c29c5354f5a1de77b310c45a56adff5a3b7d4f8b7'), 'coupled_audit_report': (99403, '3a3fc5742c7f560c79825e328ec91fb744429e488b70753c1abf72b24e1960ab'), 'coupled_audit_final': (467, '3bed2f2ec4d0006ea7c5e8043e007d5441cab0f651aa88ec0d1f0ffd79479695'), 'lower_source': (34321, 'e18a59e375bac7a386f5ea7351b0f321ccb157599fbe9789d5e602f678ac717a'), 'lower_input': (2461, '1c674c7f7fbdccea2e65d03cc1188b348c8a9f7839666295548d5c48b3f9da97'), 'lower_normal': (4061, '76231d2e3f8ef91d940a6a33cb3244e8fd72ca849b1f23953888a194f814987b'), 'lower_admission': (3659, 'ed2145f380aa4ba3b66fe81e3215ee933f766d697c531f6949fac12d7c87e32b'), 'lower_candidates': (251176, 'f22af335d42fd39a6f36a2c2a7fe5c56bd766faa9822fa006c149f9b3ef36181'), 'lower_exact_comparisons': (56918, '48253aede21d00fdb393f70f2870881186c6f831b9c0b99a335a3f6ae4ca26d4'), 'lower_gradient_check': (1517, 'e6811752bec752f4675d642b834e30c4f8a9dc745421798df17f77492e32bfd7'), 'lower_manifest': (1302, '59027da077ddcfac9345df85266f547255aea8d2cba90dd8242379ce2158e30d'), 'lower_receipt': (1524, '68da49d11735e7664cfc2426c0e04995e41dc54ebf0680b698f97561a621aff7'), 'lower_result': (718, '0c9a031b4fd1ef6fdb4f5ab593efa47752a6dd1b202314dd440015c00eded417'), 'lower_trace': (9031, 'aa35b429c8c8680a0570ac65a8793a5ec4cb66547a8f32afd8636bcf0dacd929'), 'upper_source': (30537, '457023de4d560b01f577625bdc2cb5c64b38030a4dbc25ebbdcf644db43cb95a'), 'upper_input': (5558, '102720016c1134fc1a2f9a1c3dc79426ea022430cce67f516f2d527a0b3d2faa'), 'upper_normal': (3794, '6bd6bf0a9052f34f120f893508219bd84a2966783b2556b9c38b72768123bc82'), 'v3_source': (12550, 'ad3ffb6b1224ee50daa6a74a068e530f2b627102c79447fc4cabaab78db9a6c3'), 'v3_input': (1873, '6a3a87c59517e830cd710bc7bda55b9f25a817801c4fb7d0280b18afcb7b53f8'), 'v3_normal': (3102, 'eaf3eac31d2b94ec3e7a11fa634f04a71246ee91d673c9ce33b3d1a5fb40b7ba'), 'independent_v2_checker_source': (31583, '17fd3ac4a025f0eb3d705ae658041197e6fc88a512c5ca9fc906f01a262e3540'), 'upper:ADMISSION.json': (5986, '20dde7fdf2c9859979595fc34532039b2bf08e95e4962abc93ce5463a38676b2'), 'upper:CERTIFICATES.json': (119342, 'd688d644380a55172d4118251b8db06547aebef21aeaa2c7d16590934f005fbf'), 'upper:LOWER.json': (46995, 'f7903467e1b35b691fb412f6544875d6aa3d61da9704c64f2fa77bcd9abc4439'), 'upper:LP_SYSTEM.json': (323513, '359d526e38c2409dca94017b5bc68e859436aaf2baa0ec37c52be3855d8a4d49'), 'upper:MANIFEST.json': (1289, 'c5a7db0fe286354cdbd79c3e5322427b2206482092b82e91558e7ca9b9570810'), 'upper:NUMERICAL.json': (178816, '03482796f1a435a3bfda32db2840483abbc680f116cb91ce2879f9cddcb388de'), 'upper:RECEIPT.json': (1354, 'ba39b9f17e68e8e1e9aa1e6487a2ab739c430bc36a54639c0666199e23a9353f'), 'upper:RESULT.json': (14018, '008bfae387eff3f407ef44177a0449c124f23f984e5fc5f85499e065ea3dca11'), 'v3:ADMISSION.json': (3072, 'e4c648ba88e350efd03629c7a9e74a49e4fcbd519ecaafc65bfe7a3ac4ce8ac3'), 'v3:BOUNDARIES.json': (22830, '9282be0b09729f5a99be65d9b32e2a8c38924a87bc1a7316c178ae5e0a05e250'), 'v3:COMPARISONS.json': (15864, '9da914b47ad0e8d63f26bfd9b1fe703dd21bf5f52708261d409214424d7521c5'), 'v3:EXACT_COMPARISONS.json': (65463, 'f8eb61eebb86ad014a5a9fd56a1ea8ef894ae158878f2330f7a1c19fc21a0541'), 'v3:MANIFEST.json': (1126, '4fda94a5485266ac1c116992f021a66bea5b2843509cf6455cf427c9a2f3f84e'), 'v3:RECEIPT.json': (841, '494bd42380f453b51aeb7c15fbb856e1829d350e99382cb101ea5e88a4b7b5c8'), 'v3:RESULT.json': (392, 'a02ef90f8ee3dfe117ca0955438711fab309641b736c95324066951c4ee9069a')}
CHECKPOINT="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
FLOOR="95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
MODES=("text","image","audio","video")
TRAIN=("mean","implicit_cubic_q8over9")
PROFILES=("mean","recursive_mean_variance","implicit_cubic_q8over9")
Q32=1<<32;GRID=1<<80;DELTA=F.from_float(1e-10)
OUTPUTS=("ADMISSION.json","PREFIX_CHECK.json","DUAL_CHECK.json","LOWER_CHECK.json","STRENGTHENED_BOUND.json","RESULT.json","RECEIPT.json","MANIFEST.json")
CAPS={"quality_minima":7616,"path_polynomials":112,"quality_rows":128,"cohorts":12,
      "recursive_nodes":768,"inverse_calls":1537,"bisection_steps":41040,
      "prefix_tests":136,"prefix_bisection_steps":128,"dual_columns":1440,"dual_certificates":2,"upper_inverse_calls":1}
COUNTS={"checks":0,**dict.fromkeys(CAPS,0)}
READS,WRITTEN={},[]
OBSERVED={"catalogue":None,"prefixes":[],"policies":[],"comparisons":[],"duals":[],"strengthened":None,
          "project_source_imports":0,"optimizer_calls":0,"model_calls":0}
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


def load(spec):
 need(spec["schema"]==SCHEMA+".input" and spec["state"]=="FROZEN_AFTER_UPPER_AND_V3_NORMAL","bound_request")
 need(spec["source"]["path"]==str(Path(__file__).resolve()) and set(spec["files"])==set(FIXED),"exact_input_roles")
 READS["checker_source"]=(spec["source"],read(spec["source"]))
 for role,expected in FIXED.items():
  pin=spec["files"][role];need((pin["bytes"],pin["sha256"])==expected,"fixed_"+role)
  READS[role]=(pin,read(pin))
 need(sum(len(raw) for _,raw in READS.values())<=6<<20,"joint_input_cap")
 return {role:parse(raw) for role,(pin,raw) in READS.items() if Path(pin["path"]).suffix==".json"}

def artifact_role(group,name):
 return "lower_"+Path(name).stem.lower() if group=="v2" else group+":"+name

def original_normal(data,group,names,status):
 prefix="lower" if group=="v2" else group
 normal=data[prefix+"_normal"];end=parse(normal["terminal"]["output"])
 actual={name:READS[artifact_role(group,name)][1] for name in names}
 need(normal["state"]=="NORMAL_TERMINAL_EXIT0_AND_FULL_ARTIFACT_BYTES_VERIFIED" and
      normal["terminal"]["exit_code"]==end["exit_code"]==0 and end["status"]==status and
      end["files"]==len(names) and end["bytes"]==sum(map(len,actual.values())),group+"_actual_normal")
 if group!="v3":need(end["publication_complete"] is True and end["primary"]["exit_code"]==0,group+"_complete_publication")
 need(len(normal["artifacts"])==len(names) and {r["name"] for r in normal["artifacts"]}==set(names),group+"_all_artifacts")
 for row in normal["artifacts"]:
  pin=READS[artifact_role(group,row["name"])][0]
  need({k:row[k] for k in ("bytes","sha256","git_blob")}==ident(actual[row["name"]]) and row["path"]==pin["path"],group+"_normal_member")
 manifest=data[artifact_role(group,"MANIFEST.json")]
 need(manifest["manifest_excludes_itself"] is True and len(manifest["files"])==len(names)-1 and
      {r["name"] for r in manifest["files"]}==set(names)-{"MANIFEST.json"},group+"_manifest")
 for row in manifest["files"]:
  need({k:row[k] for k in ("bytes","sha256","git_blob")}==ident(actual[row["name"]]),group+"_manifest_member")
 result=data[artifact_role(group,"RESULT.json")];receipt=data[artifact_role(group,"RECEIPT.json")]
 need(result["exit_code"]==receipt["exit_code"]==0 and result["status"]==receipt["status"]==status,group+"_result_agreement")
 need(result["finite_menu_complete" if group=="v2" else "complete"] is True and result["adopted"] is False,group+"_complete_no_adoption")
 spec=data[prefix+"_input"];source=READS[prefix+"_source"][0]
 need(spec["source"]==source,group+"_source_pin")
 admission=data[artifact_role(group,"ADMISSION.json")]
 expected=spec if group=="v3" else {**spec["files"],"source":source}
 need(admission["input_pins"]==expected,group+"_actual_input_binding")
 if group=="upper":
  need(receipt["new_HiGHS_calls"]==2 and receipt["SLSQP_calls"]==0 and result["Hamilton16_execution_class_covered"] is False,
       "existing_upper_scope_and_calls")
  for role,pin in spec["files"].items():need(READS[role][0]==pin,"upper_same_fixed_dependency")
 elif group=="v3":
  aliases={"phase2_source":"lower_source","phase2_input":"lower_input","phase2_candidates":"lower_candidates",
           "phase2_exact":"lower_exact_comparisons","phase2_normal":"lower_normal"}
  for role,other in aliases.items():need(spec["files"][role]==READS[other][0],"v3_same_v2_endpoint_identity")
  need(admission["kappa_delta_gamma_unchanged"] is True and result["new_optimizer_model_F32_Torch_sampling_calls"]==0,
       "unchanged_thresholds_and_no_optimizer")
 return {"status":status,"terminal":normal["terminal"],"artifacts":len(names),"bytes":sum(map(len,actual.values()))}

def provenance(data):
 names=("ADMISSION.json","GRADIENT_CHECK.json","TRACE.json","CANDIDATES.json","EXACT_COMPARISONS.json","RESULT.json","RECEIPT.json","MANIFEST.json")
 first=original_normal(data,"v2",names,"COMPLETE_EXACT_REAL_FIXED_MENU_NO_DEPLOYMENT_CLAIM")
 names=("ADMISSION.json","BOUNDARIES.json","EXACT_COMPARISONS.json","COMPARISONS.json","RESULT.json","RECEIPT.json","MANIFEST.json")
 second=original_normal(data,"v3",names,"COMPLETE_EXACT_PREFIX_REPAIR_NO_DEPLOYMENT")
 names=("ADMISSION.json","LP_SYSTEM.json","NUMERICAL.json","LOWER.json","CERTIFICATES.json","RESULT.json","RECEIPT.json","MANIFEST.json")
 third=original_normal(data,"upper",names,"COMPLETE_TWO_LP_PROPOSALS_AND_EXACT_GLOBAL_GAPS")
 return {"v2":first,"v3":second,"upper":third}

def verify_prefixes(data,problems):
 seed=data["seed"]["records"][3];q0=[[rat(x) for x in seed[k+"_q"]] for k in ("root","child")]
 for q in q0:stage(q)
 gamma=rat(seed["tau"])/16
 need(gamma>0 and rat(data["v3:ADMISSION.json"]["gamma"])==gamma and rat(data["lower_admission"]["gamma"])==gamma,
      "same_original_gamma")
 old=data["lower_candidates"]["records"];new=data["v3:BOUNDARIES.json"]["records"]
 need(len(old)==len(new)==2 and [r["profile"] for r in old]==list(TRAIN) and [r["profile"] for r in new]==list(TRAIN),"two_fixed_endpoints")
 selected=[]
 for endpoint,saved in zip(old,new):
  work();raw=two_stage(endpoint["raw_endpoint_q"]);fixed,factors=zip(*(repaired(q) for q in raw))
  need([pair(x) for x in factors]==endpoint["P15_repair_factors"],"same_original_P15_repair")
  orig,guard=[],[]
  for problem in problems:
   a,b=path_coefficients(q0,fixed,problem,gamma);orig.extend(a);guard.extend(b)
  need([[pair(x) for x in row] for row in orig]==endpoint["original_path_polynomials_ABC"] and
       [[pair(x) for x in row] for row in guard]==endpoint["guarded_path_polynomials_ABC"],"independent_physical_polynomials")
  need(len(orig)==32 and len(guard)==24 and all(x[2]>=0 for x in orig) and all(x[2]>0 for x in guard),"strict_seed_domain")
  def predicate(lam):
   work();count("prefix_tests");mins=[minimum(abc,lam) for abc in orig+guard]
   return all(x[0]>=0 for x in mins),mins
  need(predicate(F())[0],"feasible_empty_prefix")
  full,_=predicate(F(1));need(saved["full_endpoint_feasible"] is full,"saved_full_endpoint_feasibility")
  lo=hi=F(1);verified_trace=[]
  if full:need(saved["iterations"]==[],"no_bisection_for_full_endpoint")
  else:
   lo,hi=F(),F(1);need(len(saved["iterations"])==64,"exact64_saved_steps")
   for k,row in enumerate(saved["iterations"]):
    mid=(lo+hi)/2;ok,mins=predicate(mid);count("prefix_bisection_steps")
    expected={"step":k,"lambda":pair(mid),"feasible_prefix":ok,"negative_rows":[i for i,x in enumerate(mins) if x[0]<0]}
    need(row==expected,"each_saved_exact_bisection_decision");verified_trace.append(expected)
    if ok:lo=mid
    else:hi=mid
   need(hi-lo==F(1,1<<64),"bracket_width_2pow_minus64")
  feasible,mins=predicate(lo);need(feasible,"entire_final_prefix")
  if not full:need(not predicate(hi)[0],"infeasible_retained_upper")
  need(rat(saved["lambda_feasible_lower"])==lo and rat(saved["lambda_upper"])==hi and
       rat(saved["lambda_bracket_width"])==hi-lo,"saved_final_bracket")
  need([pair(x[0]) for x in mins[:32]]==saved["final_original_32_minima"] and
       [pair(x[0]) for x in mins[32:]]==saved["final_guarded_24_minima"],"all56_final_minima")
  q=[[bound(a+lo*(b-a)) for a,b in zip(s,t)] for s,t in zip(q0,fixed)]
  for row in q:stage(row)
  need([[pair(x) for x in row] for row in q]==[saved["root_q"],saved["child_q"]] and
       saved["maximal_feasible_prefix_is_not_ray_NDU_optimality"] is True,"new_exact_shared_law")
  selected.append((saved["profile"]+":exact_prefix_boundary",q))
  OBSERVED["prefixes"].append({"profile":saved["profile"],"lambda_lower":pair(lo),"lambda_upper":pair(hi),
   "width":pair(hi-lo),"trace":verified_trace,"original32_minima":[pair(x[0]) for x in mins[:32]],
   "guarded24_minima":[pair(x[0]) for x in mins[32:]],"whole_prefix_verified":True})
 counts=data["v3:RESULT.json"]["counts"]
 need(COUNTS["prefix_tests"]==counts["prefix_tests"] and COUNTS["prefix_bisection_steps"]==counts["bisection_steps"] and
      COUNTS["quality_minima"]==counts["quadratic_rows"],"all_saved_prefix_work_reproduced")
 return q0,selected


def row(raw):
 coeff={}
 for j,n,d in raw["terms"]:
  need(type(j)is int and 0<=j<360 and j not in coeff,"unique_matrix_column")
  coeff[j]=rat([n,d]);need(coeff[j]!=0,"nonzero_sparse_term")
 return coeff,rat(raw["rhs"])

def dot(coeff,vector):return bound(sum((x*vector[j] for j,x in coeff.items()),F()))

def transpose(rows,weights):
 need(len(rows)==len(weights),"transpose_shape");out=[F() for _ in range(360)]
 for (coeff,_),weight in zip(rows,weights):
  if weight:
   for j,value in coeff.items():out[j]+=value*weight
 return [bound(x) for x in out]

def vector(raw,length):
 need(type(raw)is list and len(raw)==length,"vector_length");return [rat(x) for x in raw]

def check_matrix(data,mapping):
 matrix=data["coupled_matrix"];report=data["coupled_audit_report"];final=data["coupled_audit_final"]
 need(report["coupled_matrix_sha256"]==READS["coupled_matrix"][0]["sha256"] and report["original_matrix_fully_retained"] is True and
      final["passed"] is True and final["exit_code"]==0,"pinned_independent_original_matrix_audit")
 need((len(matrix["variables"]),len(matrix["E"]),len(matrix["F"]))==(360,232,2112) and
      matrix["variables"]==mapping["variables"] and matrix["E"][:112]==mapping["equalities"] and
      matrix["F"][:392]==mapping["greater_equal_inequalities"],"complete_original_constraint_prefixes")
 need(sum(r["kind"]=="quality" for r in matrix["F"])==32 and
      all(r["kind"]=="shared_root_lipschitz" for r in matrix["F"][1832:]),"original32_and_root_necessary_rows")
 E,G=[list(map(row,matrix[name])) for name in ("E","F")];flows=[]
 for c in range(8):
  group=[]
  for n in range(9):
   want={45*c+5*n+a:F(1) for a in range(5)}
   if n:want[45*c+(n-1)//2]=F(-1,2)
   found=[i for i,r in enumerate(E) if matrix["E"][i]["kind"]=="flow" and r==(want,F() if n else F(1))]
   need(len(found)==1,"exact_flow_equation");group.append(found[0])
  flows.append(group)
 need(sum(r["kind"]=="flow" for r in matrix["E"])==72,"all72_flows")
 return matrix,E,G,flows

def matrix_float_row(coeff,rhs):
 return {"terms":[[j,float(v).hex()] for j,v in sorted(coeff.items())],"rhs":float(rhs).hex()}

def finite_dyadic(text):
 need(type(text)is str and len(text)<=128,"binary64_hex")
 x=float.fromhex(text);need(math.isfinite(x),"finite_saved_binary64");return bound(F.from_float(x))

def verify_duals(data,problems,mapping):
 matrix,E,G,flows=check_matrix(data,mapping);system=data["upper:LP_SYSTEM.json"]
 need((system["variables"],system["equalities"],system["greater_equal_rows"],system["original_quality_rows"])==(360,232,2112,32) and
      system["tau_or_A_or_delta_or_gamma_rows_used"] is False and system["nonnegative_occupancy"] is True,
      "upper_original_class_no_strengthened_search_rows")
 H=[]
 for indices in flows:
  coeff={}
  for i in indices:
   for j,value in E[i][0].items():coeff[j]=coeff.get(j,F())+value
  H.append({j:v for j,v in coeff.items() if v})
 numeric_F=[];transforms=[]
 for i,(meta,(coeff,rhs)) in enumerate(zip(matrix["F"],G)):
  if meta["kind"]!="quality":numeric_F.append((coeff,rhs));continue
  c,m=meta["context"],meta["modality"];kappa=problems[c]["kappa"][m];span=problems[c]["scales"][m]
  need(rhs==kappa and span>=0,"same_original_kappa");scale=span if span else F(1)
  centered={j:bound((coeff.get(j,F())-kappa*H[c].get(j,F()))/scale) for j in set(coeff)|set(H[c])}
  numeric_F.append(({j:v for j,v in centered.items() if v},F()))
  transforms.append({"index":i,"context":c,"modality":m,"scale":pair(scale),"kappa":pair(kappa),"flow":flows[c]})
 need(system["E_binary64"]==[matrix_float_row(*r) for r in E] and
      system["F_preconditioned_binary64"]==[matrix_float_row(*r) for r in numeric_F] and
      system["quality_transforms"]==transforms and system["linprog_uses_Aub_minus_F_and_bub_minus_f"] is True,
      "entire_saved_numeric_preconditioning")
 certs=data["upper:CERTIFICATES.json"]["records"];nums=data["upper:NUMERICAL.json"]["records"]
 labels=["mean_and_MV","implicit_cubic_q8over9"]
 need(len(certs)==len(nums)==len(system["objectives"])==2 and [r["label"] for r in certs]==labels and
      [r["objective"] for r in nums]==labels,"two_original_upper_certificates")
 uppers={}
 for k,(label,a) in enumerate(zip(labels,(F(1),F(9,8)))):
  work();count("dual_certificates");coefficient=[F() for _ in range(360)];caps=[]
  for c,problem in enumerate(problems):
   values=[]
   for i,leaf in enumerate(mapping["leaves"][73*c:73*(c+1)]):
    value=problem["phi"][i]/(a if i==0 else a*a)
    coefficient[leaf["variable"]]+=rat(leaf["chance"])*value/8;values.append(value)
   caps.append(max(values))
  trivial=bound(sum(caps)/8);saved=system["objectives"][k]
  need(saved=={"label":label,"a":pair(a),"max_objective_exact":[pair(x) for x in coefficient],
                "linprog_min_objective_binary64":[(-float(x)).hex() for x in coefficient],
                "context_trivial_caps":[pair(x) for x in caps],"trivial_upper":pair(trivial)},"exact_upper_objective_from_physical_paths")
  certificate=certs[k];numerical=nums[k]["result"]
  available=numerical is not None and numerical["equality_marginals_hex"] is not None and numerical["inequality_marginals_hex"] is not None
  if available:
   need(len(numerical["equality_marginals_hex"])==232 and len(numerical["inequality_marginals_hex"])==2112,"saved_dual_shapes")
   y0=[-finite_dyadic(x) for x in numerical["equality_marginals_hex"]]
   unprojected=[-finite_dyadic(x) for x in numerical["inequality_marginals_hex"]];z0=[max(F(),x) for x in unprojected]
  else:y0=[F()]*232;z0=[F()]*2112;unprojected=list(z0)
  for trans in transforms:
   i=trans["index"];z0[i]=bound(z0[i]/rat(trans["scale"]))
   for j in trans["flow"]:y0[j]+=rat(trans["kappa"])*z0[i]
  def columns(y,z):
   values=[bound(x-w-c) for x,w,c in zip(transpose(E,y),transpose(G,z),coefficient)]
   for _ in values:count("dual_columns")
   return values
  def objective(y,z):return bound(sum(rhs*v for (_,rhs),v in zip(E,y))-sum(rhs*v for (_,rhs),v in zip(G,z)))
  before=columns(y0,z0);base=objective(y0,z0)
  eps=[max(F(),-min(before[45*c:45*(c+1)])) for c in range(8)]
  y=list(y0)
  for c,indices in enumerate(flows):
   y[indices[0]]+=2*eps[c]
   for j in indices[1:]:y[j]+=eps[c]
  after=columns(y,z0);B=objective(y,z0)
  need(all(x>=0 for x in after+z0) and vector(certificate["y"],232)==y and vector(certificate["z"],2112)==z0,
       "exact_original_feasible_dual")
  need(vector(certificate["columns_before_repair"],360)==before and vector(certificate["original_column_slacks"],360)==after and
       vector(certificate["epsilon_per_context"],8)==eps and rat(certificate["upper_before_repair"])==base and
       rat(certificate["original_dual_upper"])==B,"full_recomputed_dual_values")
  need(after==[x+(2 if j%45==4 else 1)*eps[j//45] for j,x in enumerate(before)] and
       B-base==2*sum(eps)==rat(certificate["repair_increment"]),"all360_repair_columns_and2sum_epsilon")
  selected=min(B,trivial)
  need(rat(certificate["trivial_context_bound"])==trivial and rat(certificate["selected_upper"])==selected and
       certificate["selected_bound_kind"]==("original_exact_dual" if B<=trivial else "leafwise_context_maximum") and
       certificate["derived_from_numeric_marginals"] is available and
       certificate["numeric_marginals_unavailable_uses_zero_dual"] is (not available) and
       certificate["negative_z_clipped"]==sum(v<0 for v in unprojected),"same_exact_upper_selection")
  need(certificate["all_original32_kappa_included"] is True and certificate["delta_gamma_tau_A_constraints_included"] is False and
       certificate["Hamilton16_class_covered"] is False and 0<=selected<=trivial<=1/a,"original_class_and_inverse_rhs_domain")
  uppers[label]=selected
  OBSERVED["duals"].append({"label":label,"a":pair(a),"all232_y_and2112_z_reconstructed":True,
    "all360_original_columns_nonnegative":True,"column_slacks":[pair(x) for x in after],
    "repair_increment":pair(B-base),"original_dual_upper":pair(B),"trivial_upper":pair(trivial),"selected_original_upper":pair(selected),
    "A_tau_delta_gamma_constraints_used":False,"inverse_rhs_in_unit_interval":True})
 for r in data["upper:RESULT.json"]["profile_gaps"]:
  label="implicit_cubic_q8over9" if r["profile"]=="implicit_cubic_q8over9" else "mean_and_MV"
  need(rat(r["global_upper"])==uppers[label],"original_result_upper_identity")
 return uppers,E,G


def verify_new_lowers(data,problems,mapping,q0,selected,E,G):
 report=data["v3:EXACT_COMPARISONS.json"]["result"]
 need(report["original_R_bits"]==80 and report["R_START_set_once_to_this_START"] is True and
      report["original_R_100second_guard_unchanged"] is True,"recorded_v3_original_R_precision")
 policies=[("index3_exact_real",[law(q0,p) for p in problems]),
           ("original_Hamilton16_incumbent",[p["baseline"] for p in problems])]
 policies.extend((label,[law(q,p) for p in problems]) for label,q in selected)
 need(len(policies)==len(report["policies"])==4 and len(report["comparisons"])==2,"four_v3_reference_policies")
 for label,q in [("index3_exact_real",q0)]+selected:
  r,c=q;one=list(r)
  for n in range(1,9):one.extend(bound(r[(n-1)//2]*x/2) for x in c)
  u=one*8;need(len(u)==360 and min(u)>0,"real_two_stage_occupancy")
  need(all(dot(coeff,u)==rhs for coeff,rhs in E) and all(dot(coeff,u)>=rhs for coeff,rhs in G),
       "new_real_lower_all_original_E_F")
  for context,problem in enumerate(problems):
   mu=law(q,problem)
   need(all(rat(leaf["chance"])*u[leaf["variable"]]==mu[i]
            for i,leaf in enumerate(mapping["leaves"][73*context:73*(context+1)])),"new_lower_same_physical_mapping")
 values=[assess(label,laws,problems,saved) for (label,laws),saved in zip(policies,report["policies"])]
 for k,saved in enumerate(report["comparisons"]):
  expected={policies[j][0]:{name:difference(values[k+2][name],values[j][name]) for name in PROFILES} for j in (0,1)}
  need(saved["label"]==policies[k+2][0] and saved["training_profile"]==TRAIN[k] and saved["deltas"]==expected,
       "v3_internal_comparison_intervals")
  need(saved["strict_improvement_over_index3"] is expected["index3_exact_real"][TRAIN[k]]["strictly_positive"] and
       saved["strict_improvement_over_original_Hamilton16"] is expected["original_Hamilton16_incumbent"][TRAIN[k]]["strictly_positive"] and
       saved["adopted"] is False and saved["new_F32_Torch_or_fine64_realization"] is False,"v3_internal_signs_and_scope")
 old=data["lower_exact_comparisons"]["result"]["policies"]
 need(len(old)==4 and old[0]["label"]=="index3_exact_real" and old[1]["label"]=="original_Hamilton16_incumbent","old_reference_namespace")
 expected=[]
 for k in (2,3):
  for reference in old:
   profiles={name:difference(values[k][name],tuple(rat(x) for x in reference["profiles"][name]["global_interval"])) for name in PROFILES}
   expected.append({"candidate":policies[k][0],"v2_reference":reference["label"],"profiles":profiles})
 need(data["v3:COMPARISONS.json"]["records"]==expected,"all_v3_to_v2_saved_delta_arithmetic")
 OBSERVED["comparisons"]=expected
 OBSERVED["old_v2_intervals_pinned_not_recomputed_in_this_checker"]=True
 cross={name:difference(values[3][name],tuple(rat(x) for x in old[2]["profiles"][name]["global_interval"])) for name in PROFILES}
 OBSERVED["v3_NDU_minus_v2_mean_trained"]=cross
 OBSERVED["v3_NDU_strictly_better_on_primary_than_v2_mean"]=cross["implicit_cubic_q8over9"]["strictly_positive"]
 OBSERVED["global_class_lowers_exclude_Hamilton16_reference"]=True
 return [(policies[i][0],values[i]) for i in (0,2,3)]

def strengthen_and_link(uppers,lower_values):
 B=uppers["implicit_cubic_q8over9"];a,b=F(9,8),F(1,64);rhs=bound(a*B)
 need(0<=rhs<=1 and 0<=B<=1/a,"original_inverse_unit_rhs_domain")
 count("upper_inverse_calls");lo,hi=inverse(rhs,a,b)
 need(a*lo+b*lo**3<=rhs<=a*hi+b*hi**3 and hi-lo==F(1,1<<80),"one_independent80bit_upper_inverse")
 tight=min(B,hi);need(0<=tight<=B,"certified_upper_not_weakened")
 rows=[]
 for name in PROFILES:
  original=B if name=="implicit_cubic_q8over9" else uppers["mean_and_MV"]
  improved=tight if name=="implicit_cubic_q8over9" else original;choices=[]
  for label,profiles in lower_values:
   x,y=profiles[name];need(0<=x<=y<=1 and x<=improved,"independent_lower_below_new_upper")
   choices.append({"label":label,"value_interval":[pair(x),pair(y)],"gap_upper_original_B":pair(original-x),
                   "gap_upper_strengthened_B":pair(improved-x),
                   "upper_bound_minus_value_interval":[pair(max(F(),improved-y)),pair(improved-x)]})
  best=max(choices,key=lambda r:rat(r["value_interval"][0]));L=rat(best["value_interval"][0])
  rows.append({"profile":name,"original_global_upper":pair(original),"strengthened_global_upper":pair(improved),
               "all_three_real_lower_choices":choices,"largest_proven_lower_label":best["label"],"largest_proven_lower":pair(L),
               "certified_optimality_gap_interval":[pair(F()),pair(improved-L)],"gap_upper":pair(improved-L),
               "exact_global_optimum_closed":improved==L,"Hamilton16_reference_used_as_class_lower":False})
 OBSERVED["strengthened"]={"original_implicit_B":pair(B),"a":pair(a),"b":pair(b),"a_times_B":pair(rhs),
  "inverse_root_interval":[pair(lo),pair(hi)],"inverse_root_grid_bits":80,"new_upper_inverse_calls":1,
  "new_upper_inverse_bisection_steps":80,"selected_strengthened_upper":pair(tight),"exact_reduction":pair(B-tight),
  "strict_upper_reduction":tight<B,"inequality_chain":"h(J)<=average h(U_context)<=a*average L_context<=a*B",
  "mean_and_MV_upper_unchanged_no_extra_inverse":True,"profile_gaps":rows,
  "inverse_interval_is_not_a_value_or_optimum_lower_bound":True,"new_LP_calls":0,"new_model_calls":0,
  "scope":"fixed original catalog and public filtration; box4 exact-real continuous shared head class"}
 return rows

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
 need(name in OUTPUTS and name not in {x["name"] for x in WRITTEN} and len(raw)<=1<<20 and sum(x["bytes"] for x in WRITTEN)+len(raw)<=4<<20,"bounded fresh output")
 fd=os.open(directory/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,"wb") as stream:need(stream.write(raw)==len(raw),"complete output write");stream.flush();os.fsync(stream.fileno())
 need((directory/name).read_bytes()==raw,"full output readback");WRITTEN.append({"name":name,**ident(raw)})

def main():
 directory=None;owned=False;runtime=None;history=None;gap_rows=None;status,reason,code="UNKNOWN_PREFIX",None,1
 try:
  runtime=limits();raw=sys.stdin.buffer.read(32769);need(len(raw)<=32768,"stdin_cap");spec=parse(raw)
  directory=Path(spec["output"])
  need(directory.is_absolute() and ".." not in directory.parts and not directory.exists() and
       not any(p.is_symlink() for p in (directory,*directory.parents)),"fresh_output_directory")
  directory.mkdir(mode=0o700);owned=True;data=load(spec);history=provenance(data)
  save(directory,"ADMISSION.json",{"schema":SCHEMA+".admission","input_pins":{k:v[0] for k,v in READS.items()},
       "original_normals":history,"runtime":runtime,"project_source_imports":0,
       "scope":"fixed-catalog box4 exact-real continuous class; no Hamilton16-class or deployment claim"})
  problems,mapping=catalogue(READS["bundle"][1]);q0,selected=verify_prefixes(data,problems)
  uppers,E,G=verify_duals(data,problems,mapping)
  lower_values=verify_new_lowers(data,problems,mapping,q0,selected,E,G)
  gap_rows=strengthen_and_link(uppers,lower_values)
  exact_counts={"path_polynomials":112,"quality_rows":128,"cohorts":12,"recursive_nodes":768,
                "inverse_calls":1537,"bisection_steps":41040,"dual_columns":1440,"dual_certificates":2,"upper_inverse_calls":1}
  need(all(COUNTS[k]==v for k,v in exact_counts.items()),"complete_independent_proof_work")
  for pin,body in READS.values():need(read(pin)==body,"all_original_input_postimages")
  status,code="COMPLETE_INDEPENDENT_V3_LINK_AND_ONE_UPPER_TIGHTENING",0
 except Rejected as e:status,reason="REJECTED_SAVED_RESULT_OR_BOUND",str(e)
 except (Limited,MemoryError,TimeoutError) as e:status,reason="UNKNOWN_RESOURCE_LIMIT",type(e).__name__+":"+str(e)
 except OSError as e:status,reason="UNKNOWN_IO",type(e).__name__+":"+str(e)
 except Exception as e:status,reason="UNKNOWN_IMPLEMENTATION",type(e).__name__+":"+str(e)
 primary={"status":status,"reason":reason,"exit_code":code,"counts":dict(COUNTS)};complete=False
 try:
  if not owned:raise Limited("output_not_owned")
  save(directory,"PREFIX_CHECK.json",{"schema":SCHEMA+".prefix","records":OBSERVED["prefixes"]})
  save(directory,"DUAL_CHECK.json",{"schema":SCHEMA+".dual","records":OBSERVED["duals"]})
  save(directory,"LOWER_CHECK.json",{"schema":SCHEMA+".lower","catalogue":OBSERVED["catalogue"],"policies":OBSERVED["policies"],
    "comparisons":OBSERVED["comparisons"],"v3_NDU_minus_v2_mean_trained":OBSERVED.get("v3_NDU_minus_v2_mean_trained"),
    "old_v2_intervals_pinned_not_recomputed_in_this_checker":True,"Hamilton16_reference_is_not_global_class_lower":True})
  save(directory,"STRENGTHENED_BOUND.json",{"schema":SCHEMA+".bound","result":OBSERVED["strengthened"]})
  save(directory,"RESULT.json",{"schema":SCHEMA+".result",**primary,"complete":code==0,"profile_gaps":gap_rows,
    "original_B_v2_v3_preserved":True,"new_LP_calls":0,"new_model_calls":0,"new_upper_inverse_calls":COUNTS["upper_inverse_calls"],
    "project_source_imports":0,"F32_deployment_blocker_closed":False,"Hamilton16_execution_class_covered":False,"adopted":False,
    "normal_exit0_eight_complete_outputs_required":True})
  save(directory,"RECEIPT.json",{"schema":SCHEMA+".receipt",**primary,"runtime":runtime,"CPU_seconds":time.process_time(),
    "wall_seconds":time.monotonic()-START,"rss_bytes_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
    "input_pins":{k:v[0] for k,v in READS.items()},"all_input_postimages_verified":code==0,
    "count_scope":"explicit verification calls; not all Fraction or native operations"})
  save(directory,"MANIFEST.json",{"schema":SCHEMA+".manifest","files":list(WRITTEN),"manifest_excludes_itself":True})
  need({p.name for p in directory.iterdir()}=={x["name"] for x in WRITTEN},"exact_output_namespace")
  need(code!=0 or len(WRITTEN)==8,"all_eight_complete_outputs");complete=True
 except Exception as e:status,reason,code="UNKNOWN_PUBLICATION_PREFIX",type(e).__name__+":"+str(e),1
 signal.alarm(0)
 print(json.dumps({"status":status,"reason":reason,"exit_code":code,"primary":primary,"publication_complete":complete,
                   "files":len(WRITTEN),"bytes":sum(x["bytes"] for x in WRITTEN)},sort_keys=True),flush=True)
 return code
if __name__=="__main__":raise SystemExit(main())
