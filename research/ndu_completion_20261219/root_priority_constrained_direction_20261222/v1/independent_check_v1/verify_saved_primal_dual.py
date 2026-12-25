import hashlib,json,math,os,stat,struct,sys,time
from fractions import Fraction as F
from pathlib import Path
cfg=json.load(sys.stdin);out=Path(cfg["output"]);out.mkdir(mode=0o700,exist_ok=False)
def save(name,obj):
 raw=(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
 with (out/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
save("PLAN.json",cfg)
started=time.monotonic_ns();cpu=time.process_time_ns();read_ids={}
def read(path,pin):
 p=Path(path);a=p.lstat();assert p.resolve(strict=True)==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1
 raw=p.read_bytes();b=p.lstat()
 assert all(getattr(a,k)==getattr(b,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))
 actual={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
 assert len(raw)<=4194304 and actual==pin
 read_ids[str(p)]=actual
 return json.loads(raw)
def frac(x):
 if isinstance(x,dict):return F(int(x["numerator_hex"],16),int(x["denominator_hex"],16))
 return F(x)
def rec(x):return {"numerator_hex":hex(x.numerator),"denominator_hex":hex(x.denominator)}
def dot(a,b):return sum((x*y for x,y in zip(a,b,strict=True)),F(0))
def vec(x):return [frac(v) for v in x]
result=read(cfg["result"]["path"],{k:cfg["result"][k] for k in ("bytes","sha256")})
plan=read(cfg["plan"]["path"],{k:cfg["plan"][k] for k in ("bytes","sha256")})
assert result["schema"]=="hepta.root-priority-direction.exact-algebra.v1" and len(result["seeds"])==3 and len(result["fixtures"])==5
rows=[];stored_checks=[];attempts=0
def algebra(row,g,m,r,label):
 global attempts
 n=len(g[0]);d=vec(row["primal_direction"]);lam=vec(row["dual_lambda"])
 assert len(g)==3 and all(len(v)==n for v in g) and len(d)==n and len(lam)==2 and all(v>=0 for v in lam)
 assert max(map(abs,d))<=r and vec(row["margins"])==m and frac(row["radius"])==r
 products=[dot(v,d) for v in g];assert products[1]>=m[0] and products[2]>=m[1]
 c=[g[0][j]+lam[0]*g[1][j]+lam[1]*g[2][j] for j in range(n)]
 dual=r*sum(map(abs,c))-dot(lam,m)
 assert products==vec(row["linear_products"]) and dual==products[0]==frac(row["dual_objective"]) and row["primal_dual_equal"] is True
 assert all(lam[i]*(products[i+1]-m[i])==0 for i in range(2))
 assert all(not c[j] or d[j]==(r if c[j]>0 else -r) for j in range(n))
 rows.append({"label":label,"dimension":n,"objective":rec(dual),"products":[rec(v) for v in products],"exact_primal_dual_equality":True})
 return d
def stored(q,reported,d,g,m,r,label):
 old=[float.fromhex(x) for x in q["original_bias_hex"]]
 actual=[];nextafter=0
 for j,value in enumerate(old):
  x=float(F.from_float(value)+d[j]);step=F.from_float(x)-F.from_float(value)
  if abs(step)>r:x=math.nextafter(x,value);nextafter+=1;step=F.from_float(x)-F.from_float(value)
  assert struct.pack(">d",x)==struct.pack(">d",float.fromhex(reported["bias_hex"][j]))
  assert abs(step)<=r
  actual.append(step)
 assert actual==vec(reported["actual_steps"]) and nextafter==reported["nextafter_calls"]
 prod=[dot(v,actual) for v in g];assert prod==vec(reported["actual_directional_products"])
 feasible=prod[1]>=m[0] and prod[2]>=m[1]
 assert reported["stored_declared_margin_feasible"] is feasible
 assert reported["quality_nondecrease"] is (prod[1]>=0) and reported["pixel_error_nonincrease"] is (prod[2]>=0)
 assert reported["all_strictly_positive"] is all(v>0 for v in prod)
 assert reported["changed_coordinates"]==sum(v!=0 for v in actual)
 assert frac(reported["max_stored_step"])==max(map(abs,actual))
 assert frac(reported["max_rounding_error"])==max(abs(actual[j]-d[j]) for j in range(len(d)))
 stored_checks.append({"label":label,"actual_products":[rec(v) for v in prod],"margin_slacks":[rec(prod[i+1]-m[i]) for i in range(2)],"stored_margin_feasible":feasible,"original_weak_constraints_feasible":prod[1]>=0 and prod[2]>=0,"nextafter_calls":nextafter})
for seed in plan["seeds"]:
 pin=next(p for p in plan["source_proposals"] if p["id"]=="P"+str(seed));q=read(pin["path"],{k:pin[k] for k in ("bytes","sha256")})
 s=next(s for s in result["seeds"] if s["seed"]==seed);g=[vec(q["gradients"][k]) for k in plan["gradient_order"]];assert all(len(v)==64 for v in g)
 r=frac(plan["radius"]);w=vec(q["geometry"]["weights"]);h=[sum((w[i]*g[i][j] for i in range(3)),F(0)) for j in range(64)]
 assert dot(h,h)==frac(q["geometry"]["squared_norm"])
 ref=[r*v/max(map(abs,h)) for v in h];ref_prod=[dot(v,ref) for v in g]
 assert ref==vec(s["diagnostics"]["reference"]["direction"]) and ref_prod==vec(s["diagnostics"]["reference"]["products"]) and all(v>0 for v in ref_prod)
 assert len(s["attempts"])==2145 and [a["index"] for a in s["attempts"]]==list(range(2145));attempts+=2145
 assert {v["name"] for v in s["results"]}=={"weak_constraints","half_reference_guard"}
 for row in s["results"]:
  m=[F(0),F(0)] if row["name"]=="weak_constraints" else [v/2 for v in ref_prod[1:]]
  assert row["feasible"] is True
  label=str(seed)+"/"+row["name"];d=algebra(row,g,m,r,label);stored(q,row["stored"],d,g,m,r,label)
fixtures=[]
for spec in plan["fixtures"]:
 s=next(s for s in result["fixtures"] if s["name"]==spec["name"]);row=s["results"][0];g=[vec(v) for v in spec["g"]];m=vec(spec["m"]);r=frac(spec["radius"])
 assert len(s["attempts"])==6 and [a["index"] for a in s["attempts"]]==list(range(6));attempts+=6
 if spec["expected"]=="infeasible":
  sep=row["feasibility"]["separator"];lam=[frac(sep[k]) for k in ("lambda1","lambda2")];assert min(lam)>=0 and sum(lam)==1
  gap=r*sum(abs(lam[0]*g[1][j]+lam[1]*g[2][j]) for j in range(2))-dot(lam,m)
  assert gap<0 and row["feasible"] is False
  assert gap==frac(sep["strict_negative_slack"])*r/int(s["gradient_common_denominator"],16)
  fixtures.append({"name":spec["name"],"feasible":False,"strict_separating_gap":rec(gap)})
 else:
  d=algebra(row,g,m,r,spec["name"]);assert dot(g[0],d)==frac(spec["expected_value"])
  fixtures.append({"name":spec["name"],"feasible":True,"expected_value_verified":True})
assert attempts==6465 and len(rows)==10 and len(stored_checks)==6
assert [v["label"] for v in stored_checks if not v["stored_margin_feasible"]]==["9301/half_reference_guard"]
for path,pin in read_ids.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==pin["sha256"]
report={"schema":"hepta.root-priority.independent-primal-dual-check.v1","passed":True,"source_identity":read_ids,"exact_optimal_pairs":rows,"stored_F64_checks":stored_checks,"fixtures":fixtures,"all_attempt_index_sets_complete":attempts,"LP_optimizations_rerun":0,"new_model_forwards":0,"new_reverse_calls":0,"NPZ_or_USPS_reads":0,"stored_guard_failure_preserved":True,"scope":"Independent exact rational weak-duality/complementarity and Python F64 word checks from retained source data; not a nonlinear endpoint experiment.","wall_before_report_ns":time.monotonic_ns()-started,"cpu_before_report_ns":time.process_time_ns()-cpu}
identity=save("RESULT.json",report)
print(json.dumps({"passed":True,"exact_optimal_pairs":len(rows),"stored_checks":len(stored_checks),"known_guard_failures":1,"result":identity,"wall_before_report_ns":report["wall_before_report_ns"],"cpu_before_report_ns":report["cpu_before_report_ns"]},sort_keys=True))
