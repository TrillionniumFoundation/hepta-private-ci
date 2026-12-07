"""Exact rational sufficient bit budget for fresh external HCSN messages.

Prove recorded G(t) is an uncapped positive linear supersolution, then propagate
z(t+1)=(I+h*beta*L)z(t)+h*beta*c. For N=2**b-1:
E_b(t)<=G(t)+z(t)/N and output_error<=C0+C1/N.
This derives a sufficient integer bit threshold, not an actual minimal safe code.
"""
import hashlib,json,pathlib,sys,time
from fractions import Fraction as F
BASE=pathlib.Path("/Users/qianqi/hepta-hcsn-trace-5ff3")
WORK=pathlib.Path(__file__).resolve().parents[1]
S=1<<256
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(BASE/"closedloop-independent-v1/independent_replay.py")=="b5b6cfd6930de7d2ecceb823dbff233cef4dad7905ec1af6f4e2b666e98de4e6"
sys.path.insert(0,str(BASE/"closedloop-independent-v1"))
from independent_replay import f32,geometry,build_model
PINS={"inputs/TABLES.json":"536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79",
"native-attempt01/native_frames.jsonl":"ae97efda5ef180e907ea7d376d7b15331f8bdba3ebb5e12c1fce1f5e54d34b0c",
"closedloop-capture01/CAPTURE_RESULT.json":"747740bda2a0640c96d708fabb901215c79ec00091ed7eb9d6982d4a18c27fc5",
"closedloop-attempt01/CERTIFICATE_RESULT.json":"cb1f0daf7297af38ac2d239f4a427a110fee9a1b1015f1cb1e2d68c22460c0d9",
"closedloop-attempt01/NETWORK_STEPS.jsonl":"9a8fec6c71ee03575045780754164fe015b7605167812c2d2ecba0fcdd5176eb"}
def q(x):return F(int(x["q256"]),S)
def enc(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator),"approx":float(x)}
def ceil_fraction(x):return -((-x.numerator)//x.denominator)
def sufficient_bits(n):
    assert n>=0
    b=max(1,n.bit_length())
    assert (1<<b)-1>=n
    if b>1:assert (1<<(b-1))-1<n
    return b

def main():
    assert len(sys.argv)==2
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False);start=time.perf_counter_ns()
    for path,h in PINS.items():assert sha(BASE/path)==h,path
    protocol=json.loads((WORK/"ANALYTIC_PROTOCOL.json").read_text())
    assert protocol["forward_calls"]==0 and protocol["quantization_age"]==0 and protocol["ticks"]==40
    p=geometry(json.loads((BASE/"inputs/TABLES.json").read_text()))
    capture=json.loads((BASE/"closedloop-capture01/CAPTURE_RESULT.json").read_text())
    models={r["seed"]:build_model(r,p) for r in capture["records"]}
    baseline=json.loads((BASE/"closedloop-attempt01/CERTIFICATE_RESULT.json").read_text())
    history={};endpoints={};checks=0;output_checks=0
    hbeta=p["dt"]*p["beta"]
    with (BASE/"native-attempt01/native_frames.jsonl").open() as native,(BASE/"closedloop-attempt01/NETWORK_STEPS.jsonl").open() as tape:
        for line in tape:
            row=json.loads(line);key=row["seed"],row["episode"];t=row["tick"];m=models[key[0]]
            frames=[json.loads(next(native)) for _ in range(8)]
            assert [(f["seed"],f["episode"],f["tick"],f["cell"]) for f in frames]==[(key[0],key[1],t,i) for i in range(8)]
            masses=[abs(sum(f32(v) for v in f["before"])-1) for f in frames]
            old=history.setdefault(key,{"tick":-1,"G":[F(0)]*8})
            assert old["tick"]+1==t
            new=[q(c["global_radius"]) for c in row["cells"]]
            for i in range(8):
                needed=old["G"][i]+q(row["cells"][i]["chosen_whole_eta"])+hbeta*sum(
                    L*old["G"][j]+M*masses[j] for j,(L,M) in enumerate(m["LM"][i]))
                assert new[i]>=needed,("linear supersolution premise",key,t,i)
                assert new[i]>=old["G"][i]
                checks+=1
            history[key]={"tick":t,"G":new}
            if t==39:
                final_mass=[abs(sum(f32(v) for v in f["after"])-1) for f in frames]
                result=next(r for r in baseline["outputs"] if (r["seed"],r["episode"])==key)
                c0=q(result["global_total_error"])
                needed=q(result["final_arithmetic_defect"])+sum(L*new[j]+M*final_mass[j]
                    for j,(L,M) in enumerate(m["outLM"]))
                assert c0>=needed
                endpoints[key]={"G":new,"C0":c0};output_checks+=1
        assert next(native,None) is None
    assert checks==3840 and output_checks==12
    ranges=[max(p["features"][k*3+a] for k in range(28))-min(p["features"][k*3+a] for k in range(28)) for a in range(3)]
    coefficients={}
    for seed,m in models.items():
        w=m["params"]["recurrent"]
        c=[sum(abs(w[i*24+j*3+a])*ranges[a]/2 for j in range(8) if j!=i for a in range(3)) for i in range(8)]
        z=[F(0)]*8
        for t in range(40):
            nxt=[z[i]+hbeta*(sum(m["LM"][i][j][0]*z[j] for j in range(8))+c[i]) for i in range(8)]
            assert all(a>=b>=0 for a,b in zip(nxt,z));z=nxt
        c1=sum(m["outLM"][j][0]*z[j] for j in range(8))
        coefficients[seed]={"c":c,"z":z,"C1":c1,"row_gain":max(sum(L for L,M in row) for row in m["LM"])}
    certificates=[];global_required=0
    for key,end in sorted(endpoints.items()):
        seed,episode=key;c=coefficients[seed]
        assert end["C0"]<F(1,100) and all(e<F(1,1000) for e in end["G"])
        output_needed=ceil_fraction(c["C1"]/(F(1,100)-end["C0"]))
        state_needed=max(ceil_fraction(c["z"][i]/(F(1,1000)-end["G"][i])) for i in range(8))
        n=max(output_needed,state_needed);b=sufficient_bits(n);global_required=max(global_required,n)
        certificates.append({"seed":seed,"episode":episode,"C0":enc(end["C0"]),"C1":enc(c["C1"]),
            "required_levels_minus_one_for_output":output_needed,"required_levels_minus_one_for_state":state_needed,
            "required_levels_minus_one":n,"least_sufficient_b_for_this_global_bound":b,
            "state_G40":[enc(v) for v in end["G"]],
            "readout_bound_at_b":enc(end["C0"]+c["C1"]/((1<<b)-1)),
            "state_bound_at_b":enc(max(end["G"][i]+c["z"][i]/((1<<b)-1) for i in range(8)))})
    b_all=sufficient_bits(global_required)
    previous_fails=[]
    if b_all>1:
        n=(1<<(b_all-1))-1
        for key,end in sorted(endpoints.items()):
            c=coefficients[key[0]]
            if end["C0"]+c["C1"]/n>F(1,100) or any(end["G"][i]+c["z"][i]/n>F(1,1000) for i in range(8)):
                previous_fails.append({"seed":key[0],"episode":key[1]})
        assert previous_fails
    evaluated=[]
    for b in sorted(set([8,12,16,20,24,32,b_all,max(1,b_all-1)])):
        n=(1<<b)-1
        out_max=max(end["C0"]+coefficients[key[0]]["C1"]/n for key,end in endpoints.items())
        state_max=max(end["G"][i]+coefficients[key[0]]["z"][i]/n for key,end in endpoints.items() for i in range(8))
        evaluated.append({"b":b,"readout_bound":enc(out_max),"state_bound":enc(state_max),
            "both_gates":out_max<=F(1,100) and state_max<=F(1,1000),
            "payload_bits_per_message":3*b,"padded_payload_bytes_per_message":(3*b+7)//8})
    result={"schema":"hepta.research.hcsn-exact-affine-bit-sufficiency.v1","status":"proved_with_exact_rational_checks",
       "source_sha256":sha(pathlib.Path(__file__)),"protocol_sha256":sha(WORK/"ANALYTIC_PROTOCOL.json"),
       "input_hashes":PINS,"global_supersolution_inequalities":checks,"global_readout_premise_inequalities":output_checks,
       "required_levels_minus_one_all_sequences":global_required,"least_sufficient_b_for_this_bound_all_sequences":b_all,
       "previous_b_fails_this_bound_on":previous_fails,"certificates":certificates,
       "parent_coefficients":{str(seed):{"c":[enc(v) for v in c["c"]],"z40":[enc(v) for v in c["z"]],
           "C1":enc(c["C1"]),"maximum_centered_coupling_row_sum":enc(c["row_gain"])} for seed,c in coefficients.items()},
       "evaluated_bit_inequalities":evaluated,"all_larger_integer_b_are_sufficient_for_same_contract":True,
       "quantized_messages_are_fresh":True,"age":0,"no_assertion_of_minimal_actual_safe_code":True,
       "new_model_forward_calls":0,"training_or_target_access":False,
       "registered_63_profile_sources_or_results_changed":False,
       "elapsed_ns":time.perf_counter_ns()-start}
    (out/"ANALYTIC_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"status":result["status"],"supersolution_checks":checks,
       "least_sufficient_b_all_sequences":b_all,"required_levels_minus_one":global_required,
       "previous_b_failing_sequences":len(previous_fails),
       "evaluated_bits":[{"b":x["b"],"state":x["state_bound"]["approx"],"readout":x["readout_bound"]["approx"],"gates":x["both_gates"]} for x in evaluated],
       "elapsed_ns":result["elapsed_ns"]}),flush=True)

if __name__=="__main__":main()
