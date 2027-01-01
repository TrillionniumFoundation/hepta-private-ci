"""Fixed exact-rational predictive-state closure; no learned model or sampling."""
import sys,time,signal,resource
START=time.monotonic()
def timeout(*_):raise TimeoutError("fixed algebra deadline")
signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout)
signal.setitimer(signal.ITIMER_REAL,20)
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_AS,(201326592,201326592))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
import os,json,hashlib,pathlib
from fractions import Fraction as F
ROOT=pathlib.Path(__file__).resolve().parent
def need(v,m):
 if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
raw=(ROOT/"SOURCE_FREEZE.json").read_bytes()
need(len(sys.argv)==2 and sha(raw)==sys.argv[1],"Root fixed freeze")
freeze=json.loads(raw)
for d in freeze["files"]:
 b=(ROOT/d["path"]).read_bytes();need(len(b)==d["bytes"] and sha(b)==d["sha256"],"frozen source")
protocol=json.loads((ROOT/"PROTOCOL.json").read_bytes())
need(protocol["cases"]==[{"id":"endpoint","expected_rank":3},{"id":"first_passage_high","expected_rank":3},{"id":"both_first_passages","expected_rank":4},{"id":"repeated_binary_bayes","expected_rank":4}],"fixed cases")
def rank(cols):
 if not cols:return 0
 a=[[F(cols[j][i]) for j in range(len(cols))] for i in range(4)]
 row=0
 for col in range(len(cols)):
  pivot=next((r for r in range(row,4) if a[r][col]),None)
  if pivot is None:continue
  a[row],a[pivot]=a[pivot],a[row]
  q=a[row][col];a[row]=[x/q for x in a[row]]
  for r in range(4):
   if r!=row:
    q=a[r][col];a[r]=[x-q*y for x,y in zip(a[r],a[row])]
  row+=1
  if row==4:break
 return row
def mv(m,v):return tuple(sum(F(a)*b for a,b in zip(row,v)) for row in m)
def left(v,m):return tuple(sum(v[i]*F(m[i][j]) for i in range(len(v))) for j in range(len(m[0])))
def combine(cols,c):return tuple(sum(cols[j][i]*c[j] for j in range(len(cols))) for i in range(4))
def coordinates(cols,v):
 k=len(cols);a=[[F(cols[j][i]) for j in range(k)]+[F(v[i])] for i in range(4)]
 pivots=[];r=0
 for j in range(k):
  hit=next((i for i in range(r,4) if a[i][j]),None);need(hit is not None,"basis full column rank")
  a[r],a[hit]=a[hit],a[r];div=a[r][j];a[r]=[x/div for x in a[r]]
  for i in range(4):
   if i!=r:
    scale=a[i][j]
    for t in range(k+1):a[i][t]-=scale*a[r][t]
  pivots.append((j,r));r+=1
 need(all(any(row[:k]) or row[k]==0 for row in a),"target in span")
 result=tuple(a[i][k] for j,i in pivots)
 need(combine(cols,result)==tuple(v),"independent exact reconstruction")
 return result
def serial(v):
 if isinstance(v,F):return str(v.numerator)+"/"+str(v.denominator)
 if isinstance(v,(tuple,list)):return [serial(x) for x in v]
 if isinstance(v,dict):return {k:serial(x) for k,x in v.items()}
 return v
Q=((-1,1,0,0),(0,-1,1,0),(0,0,-1,1),(1,0,0,-1))
KH=(Q[0],Q[1],(0,0,0,0),(0,0,0,0))
KL=((0,0,0,0),(0,0,0,0),Q[2],Q[3])
DL=((1,0,0,0),(0,1,0,0),(0,0,0,0),(0,0,0,0))
DH=((0,0,0,0),(0,0,0,0),(0,0,1,0),(0,0,0,1))
R0=((1,0,0,0),)*4
M={"Q":Q,"K_H":KH,"K_L":KL,"D_L":DL,"D_H":DH,"R_0":R0}
one=tuple(map(F,(1,1,1,1)));g=tuple(map(F,(0,0,1,1)))
cases=[("endpoint",["Q","R_0"],3),("first_passage_high",["K_H","R_0"],3),("both_first_passages",["K_H","K_L","R_0"],4),("repeated_binary_bayes",["Q","D_L","D_H","R_0"],4)]
results=[];total_equalities=0
for label,names,expected in cases:
 basis=[one,g];rounds=0
 for _ in range(5):
  old=len(basis)
  for name in names:
   for b in list(basis):
    candidate=mv(M[name],b)
    if rank(basis+[candidate])>len(basis):basis.append(candidate)
  rounds+=1
  if len(basis)==old:break
 else:raise ValueError("finite closure did not stabilize")
 need(len(basis)==expected and rank(basis)==expected,"predefined rank")
 operators={}
 for name in names:
  cols=[coordinates(basis,mv(M[name],b)) for b in basis]
  A=tuple(tuple(cols[j][i] for j in range(expected)) for i in range(expected))
  for j,b in enumerate(basis):
   lhs=mv(M[name],b);rhs=combine(basis,tuple(A[i][j] for i in range(expected)))
   need(lhs==rhs,"MB=BA");total_equalities+=4
  operators[name]=A
 p=(F(1,10),F(2,10),F(3,10),F(4,10))
 B=tuple(tuple(basis[j][i] for j in range(expected)) for i in range(4))
 z=left(p,B)
 reset=left(z,operators["R_0"])
 need(reset==B[0] and reset[0]==1 and all(v==0 for v in (F(0),)*expected),"reset coordinates")
 need((F(0),)*expected!=reset,"blank reset is not normalized")
 bayes={}
 if label=="repeated_binary_bayes":
  for name in ("D_L","D_H"):
   un=left(z,operators[name]);prob=un[0]
   truth=left(p,M[name]);truthprob=sum(truth)
   need(prob==truthprob and prob>0,"observation probability")
   posterior=tuple(x/prob for x in truth)
   compressed=tuple(x/prob for x in un)
   need(compressed==left(posterior,B) and compressed[0]==1,"Bayes quotient")
   bayes[name]={"probability":prob,"state":compressed}
 results.append({"id":label,"rank":expected,"variable_coordinates":expected-1,"closure_rounds":rounds,"basis_columns":basis,"coordinate_operators":operators,"reset_state":reset,"bayes_check":bayes})
base=[one,g]
need(rank(base)==2,"binary aggregation rank")
highder=mv(KH,g);lowg=tuple(1-x for x in g);lowder=mv(KL,lowg)
need((highder[0],highder[1])==(0,1) and (lowder[2],lowder[3])==(0,1),"different first-passage derivatives")
need(rank(base+[highder])==3 and rank(base+[highder,lowder])==4,"missing coordinate directions")
need(mv(DL,mv(Q,g))==highder,"Bayesian observation recovers missing direction")
need(mv(Q,mv(Q,g))==tuple(one[i]-2*g[i]-2*mv(Q,g)[i] for i in range(4)),"endpoint three-space formula")
need(mv(KH,highder)==tuple(one[i]-g[i]-2*highder[i] for i in range(4)),"first-passage three-space formula")
for d in freeze["files"]:
 b=(ROOT/d["path"]).read_bytes();need(len(b)==d["bytes"] and sha(b)==d["sha256"],"postcheck frozen source")
result={"schema":"hepta.predictive-state-closure.exact-result.v1","status":"completed_fixed_rational_algebra","source_freeze_sha256":sha(raw),"input_matrices":M,"cases":results,"operator_entry_equalities":total_equalities,"binary_aggregation_rank":2,"high_channel_derivative_witness":[highder[0],highder[1]],"low_channel_derivative_witness":[lowder[2],lowder[3]],"combined_missing_directions_full_rank":True,"Bayes_exact_fraction_checks":2,"blank_reset_preserves_normalization":False,"scientific_sampling":0,"learned_model_calls":0,"training_steps":0,"native_or_VM":0,"matrix_exponentials_numerically_evaluated":0,"posterior_dimension_claim_scope":"minimal invariant linear function space only","source_postcheck":True,"elapsed_before_receipt_fsync_seconds":time.monotonic()-START}
out=ROOT/"RESULT.json"
with out.open("xb") as f:f.write(wire(serial(result)));f.flush();os.fsync(f.fileno())
need(time.monotonic()-START<20,"complete deadline")
print(json.dumps({"status":result["status"],"ranks":[r["rank"] for r in results],"operator_entry_equalities":total_equalities,"result_bytes":out.stat().st_size,"result_sha256":sha(out.read_bytes()),"elapsed_seconds":time.monotonic()-START},sort_keys=True))
