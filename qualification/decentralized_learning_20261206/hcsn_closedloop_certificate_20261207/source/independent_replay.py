"""Independent Fraction + correctly-rounded Decimal replay of all 3840 cells.

No imports from certificate.py or intervals.py. This replay uses exact rational
source coefficients and 120 decimal digit exp enclosures (next_minus/next_plus).
The primary proof uses integer Taylor enclosures; the implementations differ.
Decimal's documented exp rounding contract is an explicit replay dependency.
"""
from fractions import Fraction as F
from decimal import Decimal as D, Context, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN
from functools import lru_cache
import decimal,hashlib,json,pathlib,struct,sys,time

ROOT=pathlib.Path(__file__).resolve().parents[1]
S=1<<256
FLOOR=Context(prec=120,rounding=ROUND_FLOOR)
CEILING=Context(prec=120,rounding=ROUND_CEILING)
NEAR=Context(prec=120,rounding=ROUND_HALF_EVEN)
COUNTS={"exp_enclosures":0,"nominal_drive_enclosures":0,"ideal_drive_enclosures":0,
        "whole_local_defects":0,"rate_perturbations":0,"state_updates":0,
        "final_outputs":0,"source_coefficients":0}

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def q(v):return F(int(v["q256"]),S)
def qi(v):return FI(F(int(v["lo_q256"]),S),F(int(v["hi_q256"]),S))
def ceil_scaled(x):return -((-x.numerator*S)//x.denominator)
def encode(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator),"approx":float(x)}

@lru_cache(maxsize=65536)
def f32(bits):
    assert type(bits) is int and 0<=bits<2**32
    sign,exponent,mantissa=bits>>31,(bits>>23)&255,bits&0x7fffff
    assert exponent!=255
    power=-149 if exponent==0 else exponent-150
    if exponent:mantissa+=1<<23
    value=F(mantissa*(1<<power),1) if power>=0 else F(mantissa,1<<(-power))
    return -value if sign else value

def flat(item):
    assert item["dtype"]=="ieee754-binary32-le"
    raw=bytes.fromhex(item["hex"])
    return [f32(v) for v in struct.unpack("<"+"I"*(len(raw)//4),raw)]

class FI:
    __slots__=("lo","hi")
    def __init__(self,lo,hi=None):
        self.lo,self.hi=F(lo),F(lo if hi is None else hi)
        assert self.lo<=self.hi
    def __add__(self,o):return FI(self.lo+o.lo,self.hi+o.hi)
    def __neg__(self):return FI(-self.hi,-self.lo)
    def __sub__(self,o):return self+(-o)
    def __mul__(self,o):
        values=[a*b for a in (self.lo,self.hi) for b in (o.lo,o.hi)]
        return FI(min(values),max(values))
    def div(self,o):
        assert not o.lo<=0<=o.hi
        values=[a/b for a in (self.lo,self.hi) for b in (o.lo,o.hi)]
        return FI(min(values),max(values))
    def absolute(self):return max(abs(self.lo),abs(self.hi))

def contains(outer,inner,label):
    assert outer.lo<=inner.lo<=inner.hi<=outer.hi,(label,encode(outer.lo-inner.lo),encode(outer.hi-inner.hi))

@lru_cache(maxsize=65536)
def exp_point(x):
    COUNTS["exp_enclosures"]+=1
    assert abs(x)<=256
    if not x:return FI(1)
    a=FLOOR.divide(D(x.numerator),D(x.denominator))
    b=CEILING.divide(D(x.numerator),D(x.denominator))
    lo=NEAR.next_minus(NEAR.exp(a))
    hi=NEAR.next_plus(NEAR.exp(b))
    assert lo.is_finite() and hi.is_finite() and lo>0
    return FI(F(lo),F(hi))

def tanh_point(x):
    e=exp_point(2*x)
    return FI((e.lo-1)/(e.lo+1),(e.hi-1)/(e.hi+1))
def tanh_interval(x):return FI(tanh_point(x.lo).lo,tanh_point(x.hi).hi)
def control(x):return tanh_interval(x.div(FI(30)))*FI(30)

def bernoulli_point(x):
    if x==0:return FI(1)
    if x<0:return bernoulli_point(-x)+FI(-x)
    e=exp_point(x)
    assert e.lo>1
    return FI(x/(e.hi-1),x/(e.lo-1))
def bernoulli_interval(x):return FI(bernoulli_point(x.hi).lo,bernoulli_point(x.lo).hi)

def geometry(tables):
    p=tables["physical"]
    physical={k:flat(p[k])[0] for k in ("dt","diffusion","dx","top","reference")}
    assert physical["dt"]==f32(0x3ccccccd)
    physical["force"]=flat(tables["force32"])
    physical["reset"]=flat(tables["reset32"])
    physical["features"]=flat(tables["features32"])
    assert len(physical["force"])==26 and len(physical["features"])==84
    assert sum(physical["reset"])==1
    physical["beta"]=physical["diffusion"]/(physical["top"]*physical["dx"])
    physical["scale"]=physical["diffusion"]/physical["dx"]**2
    return physical

def rates(drive,p):
    up,down=[],[]
    for i in range(26):
        pe=FI((p["reference"]-p["force"][i])*p["dx"]/p["diffusion"])-FI(p["dx"]/p["top"])*drive
        b=bernoulli_interval(pe)
        down.append(FI(p["scale"])*b)
        up.append(FI(p["scale"])*(b+pe) if i<25 else FI(0))
    return up,down

def build_model(record,p):
    a=record["anchors"];params={k:[f32(v) for v in x["bits"]] for k,x in a["parameters"].items()}
    f=p["features"];w=params["recurrent"];r=params["readout"]
    coefficients=[[[sum(w[i*24+j*3+c]*f[k*3+c] for c in range(3))
                   for k in range(28)] for j in range(8)] for i in range(8)]
    readout=[[sum(r[j*3+c]*f[k*3+c] for c in range(3)) for k in range(28)] for j in range(8)]
    COUNTS["source_coefficients"]+=8*8*28+8*28
    def bounds(c):return max(c)-min(c),abs((max(c)+min(c))/2)
    return {"anchors":a,"params":params,"a":coefficients,"out":readout,
            "LM":[[bounds(c) for c in row] for row in coefficients],"outLM":[bounds(c) for c in readout],
            "inputs":[f32(x) for x in a["input_bits"]]}

def raw_value(m,states,episode,tick,i):
    x=m["inputs"][(episode*40+tick)*5:(episode*40+tick+1)*5]
    return m["params"]["bias"][i]+sum(m["params"]["input"][i*5+k]*x[k] for k in range(5))+sum(
        m["a"][i][j][k]*states[j][k] for j in range(8) for k in range(28))

def whole_defect(r,up,down,p):
    before=[f32(v) for v in r["before"]];after=[f32(v) for v in r["after"]];v=[f32(v) for v in r["solved"]]
    terms=[]
    for i in range(26):
        flux=(up[i]+down[i])*FI(v[i])
        if i:flux=flux-up[i-1]*FI(v[i-1])
        if i<25:flux=flux-down[i+1]*FI(v[i+1])
        rho=FI(before[i]-v[i])-FI(p["dt"])*flux
        qp=after[i]-v[i]-p["reset"][i]*before[26]
        terms.extend([rho.absolute(),abs(qp)])
    q0=after[26]-before[27]
    q1=FI(after[27])-FI(p["dt"]*v[0])*down[0]
    return (sum(terms)+abs(q0)+q1.absolute())/2

def rate_difference(r,up,down,p):
    columns=[]
    for i in range(26):
        du=FI(f32(r["up"][i]))-up[i]
        dd=FI(f32(r["down"][i]))-down[i]
        columns.append((du.absolute()+dd.absolute()+(du+dd).absolute())/2)
    g=max(columns)
    return g,p["dt"]*g*sum(f32(v) for v in r["before"][:26])

def main():
    assert len(sys.argv)==2
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False)
    started=time.perf_counter_ns()
    result_path=ROOT/"closedloop-attempt01/CERTIFICATE_RESULT.json"
    primary=json.loads(result_path.read_text())
    assert primary["status"]=="complete" and primary["cell_steps"]==3840
    table_path=ROOT/"inputs/TABLES.json";native_path=ROOT/"native-attempt01/native_frames.jsonl"
    capture_path=ROOT/"closedloop-capture01/CAPTURE_RESULT.json"
    network_path=ROOT/"closedloop-attempt01/NETWORK_STEPS.jsonl"
    for path,field in [(table_path,"tables_sha256"),(native_path,"native_frames_sha256"),
                       (capture_path,"capture_anchors_sha256"),(network_path,"network_steps_sha256")]:
        assert sha(path)==primary[field]
    p=geometry(json.loads(table_path.read_text()))
    cap=json.loads(capture_path.read_text());models={r["seed"]:build_model(r,p) for r in cap["records"]}
    native_etas={}
    prior_path=ROOT/"oracle-attempt01/step_bounds.jsonl"
    assert sha(prior_path)==primary["prior_exact_native_bounds_sha256"]
    for line in prior_path.open():
        row=json.loads(line);v=row["bounds"]["eta"]
        native_etas[tuple(row["id"])]=F(int(v["numerator"]),int(v["denominator"]))
    states={};groups=cells=0
    maximum_raw=F(0)
    with native_path.open() as native,network_path.open() as tape:
        for line in tape:
            network=json.loads(line);seed,episode,tick=(network[k] for k in ("seed","episode","tick"))
            records=[json.loads(next(native)) for _ in range(8)]
            assert [(r["seed"],r["episode"],r["tick"],r["cell"]) for r in records]==[
                (seed,episode,tick,i) for i in range(8)]
            m=models[seed];key=seed,episode
            old=states.setdefault(key,{"tick":-1,"global":[F(0)]*8,"local":[F(0)]*8,"after":None})
            assert tick==old["tick"]+1
            if old["after"] is not None:assert [r["before"] for r in records]==old["after"]
            before=[[f32(v) for v in r["before"]] for r in records]
            after=[[f32(v) for v in r["after"]] for r in records]
            assert all(v>=0 for row in before+after for v in row)
            bm=[sum(row) for row in before];am=[sum(row) for row in after]
            assert all(0<=v<=2 for v in bm+am)
            mass=[abs(v-1) for v in bm]
            newg=[];newl=[]
            for i,(r,c) in enumerate(zip(records,network["cells"])):
                assert c["cell"]==i and c["actual_drive_bits"]==r["drive"]
                assert F(int(c["before_signed_mass_q256"]),S)==bm[i]-1
                assert F(int(c["after_signed_mass_q256"]),S)==am[i]-1
                raw=raw_value(m,before,episode,tick,i);maximum_raw=max(maximum_raw,abs(raw))
                nominal=control(FI(raw))
                contains(qi(c["nominal_drive"]),nominal,"nominal drive")
                COUNTS["nominal_drive_enclosures"]+=1
                up,down=rates(nominal,p)
                direct=whole_defect(r,up,down,p)
                assert q(c["whole_direct_eta"])>=direct,("whole defect",seed,episode,tick,i)
                COUNTS["whole_local_defects"]+=1
                g,nu=rate_difference(r,up,down,p)
                assert q(c["generic_rate_generator_half_norm"])>=g
                assert q(c["rate_nu"])>=nu
                COUNTS["rate_perturbations"]+=1
                native_eta=native_etas[(seed,episode,i,tick)]
                assert int(c["native_eta"]["q256"])==ceil_scaled(native_eta)
                eta=min(q(c["whole_direct_eta"]),q(c["native_eta"])+q(c["rate_nu"]))
                assert q(c["chosen_whole_eta"])==eta
                deltas=[]
                for name,oldr in [("raw_feedback_delta_global",old["global"]),("raw_feedback_delta_local",old["local"])]:
                    exact=sum(L*oldr[j]+M*mass[j] for j,(L,M) in enumerate(m["LM"][i]))
                    rounded=sum(ceil_scaled(L*oldr[j])+ceil_scaled(M*mass[j]) for j,(L,M) in enumerate(m["LM"][i]))
                    assert q(c[name])>=exact
                    assert int(c[name]["q256"])==rounded
                    deltas.append(q(c[name]))
                dg,dl=deltas
                ideal=control(FI(raw-dl,raw+dl))
                contains(qi(c["closedloop_ideal_drive"]),ideal,"closed-loop drive")
                COUNTS["ideal_drive_enclosures"]+=1
                independent_endpoint=max(ideal.hi-nominal.lo,nominal.hi-ideal.lo,F(0))
                safe_local=min(F(60),dl,independent_endpoint)
                local_control=q(c["control_delta_local"])
                assert local_control>=safe_local
                recorded_nom=qi(c["nominal_drive"]);recorded_ideal=qi(c["closedloop_ideal_drive"])
                assert local_control==min(F(60),dl,max(recorded_ideal.hi-recorded_nom.lo,
                                                     recorded_nom.hi-recorded_ideal.lo,F(0)))
                mass_cap=(am[i]+1)/2
                for field,oldr,dc,target in [("global_radius",old["global"][i],min(F(60),dg),newg),
                                           ("tanh_radius",old["local"][i],local_control,newl)]:
                    exact_new=min(mass_cap,oldr+eta+p["dt"]*p["beta"]*dc)
                    actual=q(c[field])
                    assert exact_new<=actual<=F(ceil_scaled(mass_cap),S)
                    target.append(actual)
                    COUNTS["state_updates"]+=1
                assert newl[-1]<=newg[-1]
                cells+=1
            states[key]={"tick":tick,"global":newg,"local":newl,"after":[r["after"] for r in records]}
            if tick==39:
                result=next(x for x in primary["outputs"] if (x["seed"],x["episode"])==key)
                actual=f32(result["actual_prediction_bits"])
                reference_at_actual=m["params"]["offset"][0]+sum(m["out"][j][k]*after[j][k] for j in range(8) for k in range(28))
                contains(qi(result["nominal_at_actual_state_output"]),FI(reference_at_actual),"readout")
                arithmetic=abs(actual-reference_at_actual)
                assert q(result["final_arithmetic_defect"])>=arithmetic
                endmass=[abs(v-1) for v in am]
                for field,radii in [("global_total_error",newg),("tanh_total_error",newl)]:
                    bound=q(result["final_arithmetic_defect"])+sum(L*radii[j]+M*endmass[j]
                        for j,(L,M) in enumerate(m["outLM"]))
                    assert q(result[field])>=bound
                COUNTS["final_outputs"]+=1
            groups+=1
            if groups%80==0:print(json.dumps({"network_steps":groups,"cell_steps":cells,"elapsed_ns":time.perf_counter_ns()-started}),flush=True)
        assert next(native,None) is None
    assert groups==480 and cells==3840 and len(states)==12 and COUNTS["final_outputs"]==12
    report={"schema":"hepta.research.hcsn-closedloop-independent-replay.v1","status":"passed",
        "network_steps":groups,"cell_steps":cells,"sequences":len(states),"counters":COUNTS,
        "maximum_absolute_exact_raw":encode(maximum_raw),"decimal_digits":120,
        "decimal_module_version":decimal.__version__,"libmpdec_version":decimal.__libmpdec_version__,
        "python":sys.version,"source_sha256":sha(pathlib.Path(__file__)),
        "primary_result_sha256":sha(result_path),"network_steps_sha256":sha(network_path),
        "elapsed_ns":time.perf_counter_ns()-started,
        "imports_primary_certificate_or_intervals":False,
        "exp_rounding_contract":"https://docs.python.org/3.9/library/decimal.html#decimal.Decimal.exp",
        "scope":"All finite recorded states: independent rational coefficients, centered mass terms, 120-digit Decimal outward real exp/tanh/Bernoulli, whole local residual/rate perturbations, both closed-loop propagations and final readouts. No fresh data or fitting.",
        "not_a_compiler_hardware_or_infinite_horizon_proof":True}
    (out/"INDEPENDENT_REPLAY_RESULT.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report),flush=True)

if __name__=="__main__":main()
