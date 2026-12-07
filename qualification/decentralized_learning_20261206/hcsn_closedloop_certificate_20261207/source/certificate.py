"""Source-bound a posteriori certificate for the true nonlinear closed loop.

The exact-real reference uses stored FP32 anchors and real exp/tanh. Actual
states, rates, drives and outputs come from the unchanged original forward.
All proof-bearing comparisons and bounds are integer interval operations.
"""
import hashlib,json,pathlib,struct,sys,time
from intervals import I,S,BITS,ZERO,ONE,COUNTS,binary32,integer,fraction
from intervals import tanh_interval,bernoulli_interval,ceil_div,up_product,report_q,report_i

ROOT=pathlib.Path(__file__).resolve().parents[1]
NATIVE_SHA="ae97efda5ef180e907ea7d376d7b15331f8bdba3ebb5e12c1fce1f5e54d34b0c"
SOURCE_SHA="34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230"
TABLE_SHA="536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79"
BOUNDS_SHA="821484357cb3b85882fea8a0d5d5d410f555d7ee443c17c4519082de8fc3c0c4"

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def total(values):
    result=ZERO
    for value in values:result=result+value
    return result
def flat(item):
    data=bytes.fromhex(item["hex"])
    assert item["dtype"]=="ieee754-binary32-le" and len(data)%4==0
    return [binary32(x) for x in struct.unpack("<"+"I"*(len(data)//4),data)]
def point_mass(values):
    assert all(x.lo==x.hi and x.lo>=0 for x in values)
    return sum(x.lo for x in values)
def native_id(r):return (r["seed"],r["episode"],r["cell"],r["tick"])

class Physics:
    def __init__(self,tables):
        p=tables["physical"]
        self.dt=flat(p["dt"])[0]
        self.d=flat(p["diffusion"])[0]
        self.dx=flat(p["dx"])[0]
        self.top=flat(p["top"])[0]
        self.reference=flat(p["reference"])[0]
        assert self.dt.lo==binary32(0x3ccccccd).lo
        assert self.d.lo>0 and self.dx.lo>0 and self.top.lo>0
        self.force=flat(tables["force32"])
        self.reset=flat(tables["reset32"])
        self.features=flat(tables["features32"])
        assert len(self.force)==26 and len(self.reset)==26 and len(self.features)==84
        assert point_mass(self.reset)==S
        assert [i for i,x in enumerate(self.reset) if x.lo] == [2,7,12]
        self.scale=self.d.divide(self.dx*self.dx)
        self.slope=self.dx.divide(self.top)
        self.base=[(self.reference-x)*self.dx.divide(self.d) for x in self.force]
        self.beta=self.d.divide(self.top*self.dx)
        self.hbeta=(self.dt*self.beta).hi

    def rates(self,drive):
        assert -30*S<=drive.lo<=drive.hi<=30*S
        up,down=[],[]
        width=0
        for i in range(26):
            pe=self.base[i]-self.slope*drive
            b=bernoulli_interval(pe)
            d=(self.scale*b).nonnegative()
            u=(self.scale*(b+pe)).nonnegative() if i<25 else ZERO
            up.append(u);down.append(d)
            width=max(width,u.hi-u.lo,d.hi-d.lo)
        assert width <= S>>96, "nominal rate enclosure too wide"
        return up,down,width

class Model:
    def __init__(self,record,physics):
        self.seed=record["seed"];self.anchor=record["anchors"];self.p=physics
        param=self.anchor["parameters"]
        expected={"input":[8,5],"bias":[8],"recurrent":[8,24]}
        for key,shape in expected.items():assert param[key]["shape"]==shape
        self.w_in=[binary32(v) for v in param["input"]["bits"]]
        self.bias=[binary32(v) for v in param["bias"]["bits"]]
        w=[binary32(v) for v in param["recurrent"]["bits"]]
        r=[binary32(v) for v in param["readout"]["bits"]]
        self.offset=binary32(param["offset"]["bits"][0])
        assert len(r)==24 and len(self.anchor["final_prediction_bits"])==4
        self.inputs=[binary32(v) for v in self.anchor["input_bits"]]
        assert self.anchor["input_shape"]==[4,40,5] and len(self.inputs)==800
        f=physics.features
        self.a=[[[total(w[i*24+j*3+a]*f[k*3+a] for a in range(3))
                  for k in range(28)] for j in range(8)] for i in range(8)]
        self.readout=[[total(r[j*3+a]*f[k*3+a] for a in range(3))
                       for k in range(28)] for j in range(8)]
        def bounds(c):
            min_lo,min_hi=min(x.lo for x in c),min(x.hi for x in c)
            max_lo,max_hi=max(x.lo for x in c),max(x.hi for x in c)
            midpoint=(I(min_lo,min_hi)+I(max_lo,max_hi)).divide_int(2)
            return max_hi-min_lo,midpoint.absolute_upper()
        self.L,self.M=[[0]*8 for _ in range(8)],[[0]*8 for _ in range(8)]
        for i in range(8):
            for j in range(8):self.L[i][j],self.M[i][j]=bounds(self.a[i][j])
        self.Lout,self.Mout=zip(*(bounds(c) for c in self.readout))

    def raw(self,states,episode,tick):
        x=self.inputs[(episode*40+tick)*5:(episode*40+tick+1)*5]
        result=[]
        for i in range(8):
            v=self.bias[i]+total(self.w_in[i*5+k]*x[k] for k in range(5))
            v=v+total(self.a[i][j][k]*states[j][k] for j in range(8) for k in range(28))
            result.append(v)
        return result

    def raw_uncertainty(self,radii,mass_errors,i):
        return sum(up_product(self.L[i][j],radii[j])+up_product(self.M[i][j],mass_errors[j])
                   for j in range(8))

    def output(self,states):
        return self.offset+total(self.readout[j][k]*states[j][k] for j in range(8) for k in range(28))

    def output_uncertainty(self,radii,mass_errors):
        return sum(up_product(self.Lout[j],radii[j])+up_product(self.Mout[j],mass_errors[j])
                   for j in range(8))

def residual_bound(record,up,down,physics):
    before=[binary32(v) for v in record["before"]]
    after=[binary32(v) for v in record["after"]]
    v=[binary32(x) for x in record["solved"]]
    rho,qp=[],[]
    for i in range(26):
        flow=(up[i]+down[i])*v[i]
        if i:flow=flow-up[i-1]*v[i-1]
        if i<25:flow=flow-down[i+1]*v[i+1]
        rho.append(before[i]-v[i]-physics.dt*flow)
        qp.append(after[i]-v[i]-physics.reset[i]*before[26])
    q0=after[26]-before[27]
    q1=after[27]-physics.dt*down[0]*v[0]
    numerator=sum(x.absolute_upper() for x in rho+qp)+q0.absolute_upper()+q1.absolute_upper()
    eta=ceil_div(numerator,2)
    signed_mass=point_mass(after)-point_mass(before)
    mass_identity=-total(rho)+total(qp)+q0+q1
    assert mass_identity.contains_q(signed_mass),"mass residual identity enclosure"
    return eta

def rate_defect(record,up,down,physics):
    actual_up=[binary32(x) for x in record["up"]]
    actual_down=[binary32(x) for x in record["down"]]
    assert actual_up[-1].lo==0
    assert all(0<=x.lo<=4096*S for x in actual_up+actual_down)
    g=0
    for i in range(26):
        du,dd=actual_up[i]-up[i],actual_down[i]-down[i]
        column=ceil_div(du.absolute_upper()+dd.absolute_upper()+(du+dd).absolute_upper(),2)
        g=max(g,column)
    active_mass=sum(binary32(x).lo for x in record["before"][:26])
    nu=up_product(up_product(physics.dt.hi,g),active_mass)
    return nu,g

def drive(raw):
    return tanh_interval(raw.divide_int(30)).times_int(30)

def load_native_etas(path):
    assert sha(path)==BOUNDS_SHA
    result={}
    for line in path.open():
        r=json.loads(line);value=r["bounds"]["eta"]
        ident=tuple(r["id"])
        assert ident not in result
        n,d=int(value["numerator"]),int(value["denominator"])
        result[ident]=ceil_div(n*S,d)
    assert len(result)==3840
    return result

def main():
    assert len(sys.argv)==2,"new output directory"
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False)
    started=time.perf_counter_ns()
    tables_path=ROOT/"inputs/TABLES.json"
    native_path=ROOT/"native-attempt01/native_frames.jsonl"
    capture_path=ROOT/"closedloop-capture01/CAPTURE_RESULT.json"
    assert sha(tables_path)==TABLE_SHA and sha(native_path)==NATIVE_SHA
    capture=json.loads(capture_path.read_text())
    assert capture["frames_sha256"]==SOURCE_SHA and capture["observer_bit_invariance"] is True
    assert capture["model_forward_calls"]==6 and capture["target_arrays_accessed"] is False
    assert sha(ROOT/"closedloop-capture01/python_frames.jsonl")==SOURCE_SHA
    physics=Physics(json.loads(tables_path.read_text()))
    models={r["seed"]:Model(r,physics) for r in capture["records"]}
    assert set(models)=={65201,65203,65209}
    etas=load_native_etas(ROOT/"oracle-attempt01/step_bounds.jsonl")
    state={};pending=[];groups=steps=0;outputs=[]
    maxima={name:0 for name in ("whole_local_eta","rate_nu","drive_arithmetic_defect",
           "nominal_rate_width","global_state_radius","tanh_state_radius",
           "global_readout_error","tanh_readout_error","final_readout_arithmetic_defect")}
    with native_path.open() as source,(out/"NETWORK_STEPS.jsonl").open("x") as evidence:
        for line in source:
            r=json.loads(line)
            assert r["profile"]=="hepta.hcsn.population-step26-age2.native-f32.v1"
            assert r["original_source_bits_equal"] is True and r["authority_granted"] is False
            pending.append(r)
            if len(pending)<8:continue
            records,pending=pending,[]
            seed,episode,tick=records[0]["seed"],records[0]["episode"],records[0]["tick"]
            assert all((r["seed"],r["episode"],r["tick"],r["cell"])==(seed,episode,tick,i)
                       for i,r in enumerate(records))
            key=(seed,episode);model=models[seed]
            if key not in state:
                assert tick==0
                assert all([binary32(v).lo for v in r["before"]]==
                           [x.lo for x in physics.reset]+[0,0] for r in records)
                state[key]={"tick":-1,"global":[0]*8,"tanh":[0]*8,"after":None}
            previous=state[key]
            assert previous["tick"]+1==tick
            if previous["after"] is not None:assert [r["before"] for r in records]==previous["after"]
            before=[[binary32(v) for v in r["before"]] for r in records]
            after=[[binary32(v) for v in r["after"]] for r in records]
            before_mass=[point_mass(x) for x in before];after_mass=[point_mass(x) for x in after]
            assert all(0<=m<=2*S for m in before_mass+after_mass)
            mass_error=[abs(m-S) for m in before_mass]
            raw=model.raw(before,episode,tick)
            nominal_drives=[drive(v) for v in raw]
            new_global,new_tanh,cell_reports=[],[],[]
            for i,r in enumerate(records):
                up,down,width=physics.rates(nominal_drives[i])
                direct=residual_bound(r,up,down,physics)
                nu,g=rate_defect(r,up,down,physics)
                native=etas[native_id(r)]
                eta=min(direct,native+nu)
                d_global=model.raw_uncertainty(previous["global"],mass_error,i)
                d_local=model.raw_uncertainty(previous["tanh"],mass_error,i)
                global_control=min(60*S,d_global)
                ideal_drive=drive(I(raw[i].lo-d_local,raw[i].hi+d_local))
                endpoint_control=max(ideal_drive.hi-nominal_drives[i].lo,
                                     nominal_drives[i].hi-ideal_drive.lo,0)
                local_control=min(60*S,d_local,endpoint_control)
                cap=ceil_div(after_mass[i]+S,2)
                global_radius=min(cap,previous["global"][i]+eta+up_product(physics.hbeta,global_control))
                local_radius=min(cap,previous["tanh"][i]+eta+up_product(physics.hbeta,local_control))
                assert 0<=local_radius<=global_radius<=cap
                new_global.append(global_radius);new_tanh.append(local_radius)
                drive_error=(binary32(r["drive"])-nominal_drives[i]).absolute_upper()
                for name,value in [("whole_local_eta",eta),("rate_nu",nu),
                    ("drive_arithmetic_defect",drive_error),("nominal_rate_width",width),
                    ("global_state_radius",global_radius),("tanh_state_radius",local_radius)]:
                    maxima[name]=max(maxima[name],value)
                cell_reports.append({"cell":i,"nominal_drive":report_i(nominal_drives[i]),
                    "actual_drive_bits":r["drive"],"native_eta":report_q(native),
                    "whole_direct_eta":report_q(direct),"generic_rate_generator_half_norm":report_q(g),
                    "rate_nu":report_q(nu),"chosen_whole_eta":report_q(eta),
                    "before_signed_mass_q256":str(before_mass[i]-S),"after_signed_mass_q256":str(after_mass[i]-S),
                    "raw_feedback_delta_global":report_q(d_global),"raw_feedback_delta_local":report_q(d_local),
                    "closedloop_ideal_drive":report_i(ideal_drive),
                    "control_delta_local":report_q(local_control),
                    "global_radius":report_q(global_radius),"tanh_radius":report_q(local_radius)})
                steps+=1
            state[key]={"tick":tick,"global":new_global,"tanh":new_tanh,"after":[r["after"] for r in records]}
            evidence.write(json.dumps({"seed":seed,"episode":episode,"tick":tick,"cells":cell_reports},
                                      separators=(",",":"))+"\n")
            groups+=1
            if tick==39:
                anchor=model.anchor
                begin=episode*8*28
                assert [v for r in records for v in r["after"]]==anchor["final_state_bits"][begin:begin+8*28]
                nominal_output=model.output(after)
                output_bits=anchor["final_prediction_bits"][episode]
                arithmetic_error=(binary32(output_bits)-nominal_output).absolute_upper()
                end_mass_error=[abs(m-S) for m in after_mass]
                error_global=arithmetic_error+model.output_uncertainty(new_global,end_mass_error)
                error_tanh=arithmetic_error+model.output_uncertainty(new_tanh,end_mass_error)
                maxima["global_readout_error"]=max(maxima["global_readout_error"],error_global)
                maxima["tanh_readout_error"]=max(maxima["tanh_readout_error"],error_tanh)
                maxima["final_readout_arithmetic_defect"]=max(maxima["final_readout_arithmetic_defect"],arithmetic_error)
                outputs.append({"seed":seed,"episode":episode,"actual_prediction_bits":output_bits,
                   "nominal_at_actual_state_output":report_i(nominal_output),
                   "final_arithmetic_defect":report_q(arithmetic_error),
                   "global_total_error":report_q(error_global),"tanh_total_error":report_q(error_tanh),
                   "state_numeric_tube_at_most_1e_3":max(new_tanh)*1000<=S,
                   "readout_numeric_error_at_most_1e_2":error_tanh*100<=S})
            if groups%80==0:
                print(json.dumps({"network_steps":groups,"cell_steps":steps,
                    "elapsed_ns":time.perf_counter_ns()-started,
                    "max_tanh_state_bound_so_far":maxima["tanh_state_radius"]/S}),flush=True)
    assert pending==[] and groups==480 and steps==3840 and len(state)==12 and len(outputs)==12
    assert all(v["tick"]==39 for v in state.values())
    result={"schema":"hepta.research.hcsn-closedloop-finite40-certificate.v1","status":"complete",
        "profile":"hepta.hcsn.closedloop-real-f32anchors.finite40.v1",
        "network_steps":groups,"cell_steps":steps,"sequences":len(outputs),"fraction_bits":BITS,
        "exact_scale":str(S),"native_frames_sha256":NATIVE_SHA,"original_frames_sha256":SOURCE_SHA,
        "capture_anchors_sha256":sha(capture_path),"tables_sha256":TABLE_SHA,
        "prior_exact_native_bounds_sha256":BOUNDS_SHA,
        "protocol_sha256":sha(ROOT/"CLOSEDLOOP_PROTOCOL.json"),
        "source_sha256":{p.name:sha(p) for p in sorted(pathlib.Path(__file__).parent.glob("*.py"))},
        "beta_interval":report_i(physics.beta),"h_beta_upper":report_q(physics.hbeta),
        "maxima":{k:report_q(v) for k,v in maxima.items()},"outputs":outputs,
        "all_state_numeric_tubes_at_most_1e_3":maxima["tanh_state_radius"]*1000<=S,
        "all_readout_numeric_errors_at_most_1e_2":maxima["tanh_readout_error"]*100<=S,
        "integer_analytic_enclosure_counters":COUNTS,
        "elapsed_ns":time.perf_counter_ns()-started,
        "network_steps_sha256":sha(out/"NETWORK_STEPS.jsonl"),
        "network_steps_bytes":(out/"NETWORK_STEPS.jsonl").stat().st_size,
        "feedback_fixed_to_recorded_drive":False,
        "reference_uses_real_tanh_and_bernoulli":True,
        "new_fresh_episodes":0,"fits":0,"targets_accessed":False,
        "infinite_horizon_stability_proven":False,
        "continuous_pde_discretization_error_proven":False,"pouw":False}
    (out/"CERTIFICATE_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ["status","network_steps","cell_steps","elapsed_ns",
          "all_state_numeric_tubes_at_most_1e_3","all_readout_numeric_errors_at_most_1e_2","maxima"]}),flush=True)

if __name__=="__main__":main()
