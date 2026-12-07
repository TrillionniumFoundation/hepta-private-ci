"""Independent rational replay of all frozen HCSN message-budget profiles.

Reuses the separately reviewed Fraction/120-digit Decimal scalar enclosure module,
never imports the new budget checker or its integer interval implementation.
"""
import hashlib,json,pathlib,sys,time
from fractions import Fraction as F
BASE=pathlib.Path("/Users/qianqi/hepta-hcsn-trace-5ff3")
WORK=pathlib.Path(__file__).resolve().parents[1]
S=1<<256
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
SCALAR_SHA="b5b6cfd6930de7d2ecceb823dbff233cef4dad7905ec1af6f4e2b666e98de4e6"
assert sha(BASE/"closedloop-independent-v1/independent_replay.py")==SCALAR_SHA
sys.path.insert(0,str(BASE/"closedloop-independent-v1"))
from independent_replay import f32,FI,control,geometry,build_model,COUNTS
PROTOCOL_SHA="58659f480e3ac2861e82084bbc93750a956f0bca3a9e10eb216d476d0b8e7b39"
def q(x):return F(int(x["q256"]),S)
def encode(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator),"approx":float(x)}

def load_inputs(primary):
    for name,digest in primary["source_dependencies"].items():assert sha(BASE/name)==digest
    assert sha(WORK/"PROTOCOL.json")==PROTOCOL_SHA
    assert sha(WORK/"capture-attempt01/actual_messages.jsonl")==primary["actual_message_sha256"]
    physics=geometry(json.loads((BASE/"inputs/TABLES.json").read_text()))
    anchors=json.loads((BASE/"closedloop-capture01/CAPTURE_RESULT.json").read_text())
    models={r["seed"]:build_model(r,physics) for r in anchors["records"]}
    rows={}
    with (BASE/"native-attempt01/native_frames.jsonl").open() as native,(BASE/"closedloop-attempt01/NETWORK_STEPS.jsonl").open() as oldtape:
        for line in oldtape:
            reference=json.loads(line);key=reference["seed"],reference["episode"];t=reference["tick"]
            frames=[json.loads(next(native)) for _ in range(8)]
            assert [(r["seed"],r["episode"],r["tick"],r["cell"]) for r in frames]==[(key[0],key[1],t,i) for i in range(8)]
            states=[[f32(v) for v in r["before"]] for r in frames]
            after=[[f32(v) for v in r["after"]] for r in frames]
            assert all(v>=0 for row in states+after for v in row)
            mass=[sum(row) for row in states];amass=[sum(row) for row in after]
            model=models[key[0]]
            signals=[[sum(model["a"][i][j][k]*states[j][k] for k in range(28)) for j in range(8)] for i in range(8)]
            inputs=model["inputs"][(key[1]*40+t)*5:(key[1]*40+t+1)*5]
            raw=[model["params"]["bias"][i]+sum(model["params"]["input"][i*5+k]*inputs[k] for k in range(5))+sum(signals[i]) for i in range(8)]
            seq=rows.setdefault(key,[]);assert len(seq)==t
            seq.append({"signals":signals,"raw":raw,"nominal":[control(FI(v)) for v in raw],
                "mass":[abs(v-1) for v in mass],"after_mass":[abs(v-1) for v in amass],
                "cap":[(v+1)/2 for v in amass],"eta":[q(c["chosen_whole_eta"]) for c in reference["cells"]],
                "primary_radii":[q(c["tanh_radius"]) for c in reference["cells"]]})
        assert next(native,None) is None
    assert len(rows)==12 and all(len(v)==40 for v in rows.values())
    return physics,models,rows

def quantization(model,limits,bits):
    if bits=="exact":return [F(0)]*8
    step=[(hi-lo)/(2*((1<<bits)-1)) for lo,hi in limits]
    w=model["params"]["recurrent"]
    return [sum(abs(w[i*24+j*3+a])*step[a] for j in range(8) if j!=i for a in range(3)) for i in range(8)]

def verify_profile(profile,ledger,models,rows,p,limits,baseline):
    mode,parameter,bits=(profile[k] for k in ("mode","parameter","bits_per_component"))
    start=time.perf_counter_ns()
    data=ledger.read(profile["state_bounds_bytes"])
    assert len(data)==3840*33 and hashlib.sha256(data).hexdigest()==profile["state_bounds_sha256"]
    integers=[int.from_bytes(data[k:k+33],"little") for k in range(0,len(data),33)]
    cursor=0;state_checks=out_checks=identity=0;maximum_state=F(0);maximum_out=F(0)
    qbounds={seed:quantization(model,limits,bits) for seed,model in models.items()}
    for seed,values in qbounds.items():
        main=profile["quantized_raw_input_budget_by_seed"][str(seed)]
        assert len(main)==8
        assert all(q(m)>=v for m,v in zip(main,values))
    for key in sorted(rows):
        seed,episode=key;model=models[seed];seq=rows[key];history=[[F(0)]*8]
        for t,row in enumerate(seq):
            current=history[t];nxt=[]
            for i in range(8):
                uncertainty=qbounds[seed][i]
                for j in range(8):
                    if j==i:ages=[0]
                    elif mode=="periodic":ages=[t%parameter]
                    else:ages=list(range(min(parameter,t)+1))
                    L,M=model["LM"][i][j]
                    uncertainty+=max(abs(seq[t-age]["signals"][i][j]-row["signals"][i][j])
                        +L*history[t-age][j]+M*seq[t-age]["mass"][j] for age in ages)
                ideal=control(FI(row["raw"][i]-uncertainty,row["raw"][i]+uncertainty))
                nominal=row["nominal"][i]
                delta=min(F(60),uncertainty,max(ideal.hi-nominal.lo,nominal.hi-ideal.lo,F(0)))
                needed=min(row["cap"][i],current[i]+row["eta"][i]+p["dt"]*p["beta"]*delta)
                actual=F(integers[cursor],S);cursor+=1
                assert needed<=actual,("communication propagation bound",profile["id"],key,t,i,encode(actual-needed))
                cap_q=F(-((-row["cap"][i].numerator*S)//row["cap"][i].denominator),S)
                assert 0<=actual<=cap_q
                if bits=="exact" and ((mode=="periodic" and parameter==1) or (mode=="bounded_age" and parameter==0)):
                    assert actual==row["primary_radii"][i];identity+=1
                nxt.append(actual);maximum_state=max(maximum_state,actual);state_checks+=1
            history.append(nxt)
        base=next(x for x in baseline["outputs"] if (x["seed"],x["episode"])==key)
        final=next(x for x in profile["outputs"] if (x["seed"],x["episode"])==key)
        needed=q(base["final_arithmetic_defect"])+sum(L*history[-1][j]+M*seq[-1]["after_mass"][j]
                 for j,(L,M) in enumerate(model["outLM"]))
        actual=q(final["readout_error"])
        assert needed<=actual,("communication readout",profile["id"],key)
        assert q(final["final_state_max"])==max(history[-1])
        assert final["readout_gate"]==(actual<=F(1,100))
        maximum_out=max(maximum_out,actual);out_checks+=1
    assert cursor==3840 and state_checks==3840 and out_checks==12
    assert q(profile["maximum_state_half_l1"])==maximum_state and q(profile["maximum_readout_error"])==maximum_out
    assert profile["all_state_gates"]==(maximum_state<=F(1,1000))
    assert profile["all_readout_gates"]==(maximum_out<=F(1,100))
    assert profile["both_descriptive_gates"]==(maximum_state<=F(1,1000) and maximum_out<=F(1,100))
    if mode=="periodic":
        count=12*56*((40+parameter-1)//parameter)
        assert profile["logical_external_edge_messages"]==count
        if bits!="exact":
            assert profile["semantic_payload_bits"]==count*3*bits
            assert profile["byte_padded_payload_bytes"]==count*((3*bits+7)//8)
        else:assert profile["semantic_payload_bits"] is None and profile["byte_padded_payload_bytes"] is None
    else:
        assert profile["logical_external_edge_messages"] is None and profile["semantic_payload_bits"] is None and profile["byte_padded_payload_bytes"] is None
    return {"id":profile["id"],"state_updates":state_checks,"readouts":out_checks,"zero_disturbance_equalities":identity,
            "both_descriptive_gates":profile["both_descriptive_gates"],"elapsed_ns":time.perf_counter_ns()-start}

def main():
    assert len(sys.argv)==2
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False);start=time.perf_counter_ns()
    input_root=WORK/"budget-attempt01"
    primary=json.loads((input_root/"BUDGET_RESULT.json").read_text())
    assert primary["status"]=="complete" and primary["profiles"]==63 and primary["protocol_sha256"]==PROTOCOL_SHA
    assert sha(input_root/"PROFILE_RESULTS.jsonl")==primary["profile_results_sha256"]
    assert sha(input_root/"state_bounds.q256le33")==primary["state_bounds_encoding"]["sha256"]
    assert primary["state_bounds_encoding"]["scale"]==str(S) and primary["state_bounds_encoding"]["bytes_per_bound"]==33
    profiles=[json.loads(line) for line in (input_root/"PROFILE_RESULTS.jsonl").open()]
    expected=[(mode,p,b) for mode,parameters in [("periodic",[1,2,4,8]),("bounded_age",[0,1,2,4,8])]
              for p in parameters for b in [8,12,16,20,24,32,"exact"]]
    assert [(r["mode"],r["parameter"],r["bits_per_component"]) for r in profiles]==expected
    p,models,rows=load_inputs(primary)
    limits=[(min(p["features"][k*3+a] for k in range(28)),max(p["features"][k*3+a] for k in range(28))) for a in range(3)]
    baseline=json.loads((BASE/"closedloop-attempt01/CERTIFICATE_RESULT.json").read_text())
    checked=[]
    with (input_root/"state_bounds.q256le33").open("rb") as binary,(out/"PROFILE_REPLAY.jsonl").open("x") as stream:
        for profile in profiles:
            assert binary.tell()==profile["state_bounds_offset"]
            result=verify_profile(profile,binary,models,rows,p,limits,baseline)
            checked.append(result);stream.write(json.dumps(result)+"\n");stream.flush()
            print(json.dumps({"profiles":len(checked),**result}),flush=True)
        assert binary.read()==b""
    for b in [8,12,16,20,24,32,"exact"]:
        a=next(r for r in profiles if r["mode"]=="periodic" and r["parameter"]==1 and r["bits_per_component"]==b)
        c=next(r for r in profiles if r["mode"]=="bounded_age" and r["parameter"]==0 and r["bits_per_component"]==b)
        assert a["state_bounds_sha256"]==c["state_bounds_sha256"] and a["outputs"]==c["outputs"]
    good=[r["id"] for r in checked if r["both_descriptive_gates"]]
    assert good==primary["successful_both_gate_profiles"]
    result={"schema":"hepta.research.hcsn-message-budget-independent-replay.v1","status":"passed",
       "profiles":len(checked),"state_update_inequalities":sum(r["state_updates"] for r in checked),
       "final_readout_inequalities":sum(r["readouts"] for r in checked),
       "zero_disturbance_equalities":sum(r["zero_disturbance_equalities"] for r in checked),
       "verified_useful_size_profiles":good,"source_sha256":sha(pathlib.Path(__file__)),
       "independent_scalar_module_sha256":SCALAR_SHA,"primary_result_sha256":sha(input_root/"BUDGET_RESULT.json"),
       "state_bounds_sha256":sha(input_root/"state_bounds.q256le33"),
       "primary_profile_results_sha256":sha(input_root/"PROFILE_RESULTS.jsonl"),
       "elapsed_ns":time.perf_counter_ns()-start,"scalar_counters":COUNTS,
       "imports_message_budget_or_primary_integer_interval_code":False,
       "fresh_data_or_model_execution":False,
       "retained_baseline_local_eta_is_a_verified_premise_not_uniform_perturbed_roundoff":True,
       "semantic_transport_contract_is_not_a_measured_network":True,
       "exp_contract":"https://docs.python.org/3.9/library/decimal.html#decimal.Decimal.exp"}
    (out/"INDEPENDENT_REPLAY_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result),flush=True)

if __name__=="__main__":main()
