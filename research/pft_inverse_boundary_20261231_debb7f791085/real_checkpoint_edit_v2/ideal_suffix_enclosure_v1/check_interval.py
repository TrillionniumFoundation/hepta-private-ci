"""Independent exact Taylor-enclosure checks for the bounded interval kernel."""
import os, resource, signal, time
START, CPU = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_CPU, (10,10))
resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,512*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,1024**2))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))}); os.umask(0o077); signal.alarm(20)
import hashlib, json, math, struct, sys
from fractions import Fraction
from pathlib import Path
import real_interval as ref

checks=[]
def check(name, ok):
    if not ok: raise AssertionError(name)
    checks.append({"name":name,"passed":True})

def independent_integral(x, terms=200):
    # Direct rational powers/factorials, distinct from the directed recurrence.
    s=sum(((-1)**k*x**(2*k+1)/((2*k+1)*2**k*math.factorial(k))
           for k in range(terms)),Fraction(0))
    remainder=x**(2*terms+1)/((2*terms+1)*2**terms*math.factorial(terms))
    check("reference_tail_decreases_"+str(x),x*x<=2*(terms+1))
    return s,s+remainder

count=ref.Counts()
check("pi_interval_nonempty",3<ref.PI_BOUNDS[0]<ref.PI_BOUNDS[1]<4)
c0,c1=(Fraction(v,ref.SCALE) for v in ref.COEFFICIENT)
check("coefficient_root_lower",2*ref.PI_BOUNDS[1]*c0*c0<=1)
check("coefficient_root_upper",2*ref.PI_BOUNDS[0]*c1*c1>=1)
for x in [Fraction(1,16),Fraction(1,3),Fraction(1,2),Fraction(1),Fraction(2),Fraction(7,2),Fraction(31,4)]:
    il,iu=independent_integral(x)
    exact_lo=x*(Fraction(1,2)+c0*il)
    exact_hi=x*(Fraction(1,2)+c1*iu)
    gl,gu=ref.gelu_enclosure(x,count)
    check("contains_independent_direct_series_"+str(x),gl<=exact_lo<=exact_hi<=gu)
    nl,nu=ref.gelu_enclosure(-x,count)
    check("negative_identity_contains_reference_"+str(x),nl<=exact_lo-x<=exact_hi-x<=nu)
check("exact_zero",ref.gelu_enclosure(Fraction(0),count)==(0,0))
tiny=Fraction(1,1<<250)
tl,tu=ref.gelu_enclosure(tiny,count)
check("tiny_positive_domain",0<=tl<=tiny/2<=tu<=tiny+Fraction(1,ref.SCALE))
for x in [Fraction(8),Fraction(9),Fraction(1<<100)]:
    check("tail_positive_"+str(x),ref.gelu_enclosure(x,count)==(x-ref.TAIL_ERROR,x))
    check("tail_negative_"+str(x),ref.gelu_enclosure(-x,count)==(-ref.TAIL_ERROR,0))
for bits in [0,0x80000000,1,0x80000001,0x00800000,0x3f800000,0xbf800000,0x7f7fffff]:
    raw=struct.pack("<I",bits)
    got=ref.f32_units(raw)[0]
    check("binary32_exact_"+str(bits),Fraction(got,ref.F32_UNIT)==Fraction.from_float(struct.unpack("<f",raw)[0]))
for bits in [0x7f800000,0xff800000,0x7fc00000]:
    try:ref.f32_units(struct.pack("<I",bits))
    except ValueError:check("reject_nonfinite_"+str(bits),True)
    else:check("reject_nonfinite_"+str(bits),False)
check("signed_interval",ref.scale_interval(Fraction(-3),(Fraction(-2),Fraction(5)))==(Fraction(-15),Fraction(6)))
# A sparse, exactly evaluable full-dimension dot fixture tests orientation and 4-row insertion.
W=[0]*(768*768); b=[0]*768; A=[0]*1536; B=[0]*8; u=[0]*768
W[1]=ref.F32_UNIT; b[2]=-ref.F32_UNIT; A[3]=2*ref.F32_UNIT
B[0]=3*ref.F32_UNIT; u[1]=4*ref.F32_UNIT;u[3]=5*ref.F32_UNIT
a=ref.exact_preactivation(W,b,A,B,u,count)
check("full_exact_dot_orientation",a[0]==34 and a[2]==-1 and sum(v!=0 for v in a)==2)
result={"schema":"pft.ideal-gelu-reference-exact-qualification.v1","passed":True,
        "checks":checks,"check_count":len(checks),"counts":count.values,
        "source_sha256":hashlib.sha256(Path(ref.__file__).read_bytes()).hexdigest(),
        "checker_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_loads":0,"model_forwards":0,"native_hia_calls":0,
        "actual_checkpoint_points":0,
        "cost":{"cpu_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START,
                "rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}}
out=Path(sys.argv[1])
with out.open("x") as f:json.dump(result,f,indent=2,sort_keys=True);f.write("\n")
print(json.dumps({"passed":True,"check_count":len(checks),"cost":result["cost"]}))
