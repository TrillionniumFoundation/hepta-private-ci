"""Finite40 semantic message quantization/staleness budget on actual HCSN traces.

Reference: exact-real counterfactual kernels with rational-grid feature messages.
Comparator: original actual dense FP32 trajectory. No new rounded solver run.
"""
import hashlib,json,pathlib,sys,time
from fractions import Fraction
BASE=pathlib.Path("/Users/qianqi/hepta-hcsn-trace-5ff3")
WORK=pathlib.Path(__file__).resolve().parents[1]
PINNED={
"closedloop-certificate-v1/certificate.py":"a63b5373dc4c47ea013e559b3270920d2ff5d855d101ede0701aeef9a6c92b27",
"closedloop-certificate-v1/intervals.py":"3c611b542e92fc73fcfd6cb9d307bf6aa32107b76f5b56accdb2a828e4d012bf",
"inputs/TABLES.json":"536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79",
"native-attempt01/native_frames.jsonl":"ae97efda5ef180e907ea7d376d7b15331f8bdba3ebb5e12c1fce1f5e54d34b0c",
"closedloop-capture01/CAPTURE_RESULT.json":"747740bda2a0640c96d708fabb901215c79ec00091ed7eb9d6982d4a18c27fc5",
"closedloop-attempt01/CERTIFICATE_RESULT.json":"cb1f0daf7297af38ac2d239f4a427a110fee9a1b1015f1cb1e2d68c22460c0d9",
"closedloop-attempt01/NETWORK_STEPS.jsonl":"9a8fec6c71ee03575045780754164fe015b7605167812c2d2ecba0fcdd5176eb"}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
for name,digest in PINNED.items():assert sha(BASE/name)==digest,name
sys.path.insert(0,str(BASE/"closedloop-certificate-v1"))
from certificate import Physics,Model,drive,total
from intervals import I,S,binary32,ceil_div,up_product,report_q,COUNTS

PROTOCOL_SHA="58659f480e3ac2861e82084bbc93750a956f0bca3a9e10eb216d476d0b8e7b39"
MESSAGES_SHA="a1b5835a24459a5523f7573a1d679b4ff388aa5938772051b7b7e50969bd52f9"
CAPTURE_SOURCE_SHA="aa7da4e9d8fb552f549f510deba125b193be1d90c7e6c73ce70df2985d32ce14"
def q(record):return int(record["q256"])
def iv(record):return I(int(record["lo_q256"]),int(record["hi_q256"]))
def nearest(n,d):
    v,r=divmod(n,d)
    return v+int(2*r>d or (2*r==d and v%2))
def profile_id(mode,parameter,bits):return "%s-%d-b%s"%(mode,parameter,bits)

def load_data(physics):
    capture=json.loads((BASE/"closedloop-capture01/CAPTURE_RESULT.json").read_text())
    models={r["seed"]:Model(r,physics) for r in capture["records"]}
    data={}
    native=(BASE/"native-attempt01/native_frames.jsonl").open()
    with (BASE/"closedloop-attempt01/NETWORK_STEPS.jsonl").open() as tape:
        for line in tape:
            source=json.loads(line);seed,episode,tick=(source[k] for k in ("seed","episode","tick"))
            records=[json.loads(next(native)) for _ in range(8)]
            assert [(r["seed"],r["episode"],r["tick"],r["cell"]) for r in records]==[(seed,episode,tick,i) for i in range(8)]
            m=models[seed]
            before=[[binary32(v) for v in r["before"]] for r in records]
            after=[[binary32(v) for v in r["after"]] for r in records]
            assert all(v.lo==v.hi and v.lo>=0 for rows in (before,after) for row in rows for v in row)
            bm=[sum(v.lo for v in row) for row in before];am=[sum(v.lo for v in row) for row in after]
            assert all(0<=v<=2*S for v in bm+am)
            signals=[[total(m.a[i][j][k]*before[j][k] for k in range(28)) for j in range(8)] for i in range(8)]
            x=m.inputs[(episode*40+tick)*5:(episode*40+tick+1)*5]
            raw=[m.bias[i]+total(m.w_in[i*5+k]*x[k] for k in range(5))+total(signals[i]) for i in range(8)]
            exact_features=[[total(physics.features[k*3+a]*before[j][k] for k in range(28)) for a in range(3)] for j in range(8)]
            record={"tick":tick,"mass":[abs(v-S) for v in bm],"after_mass":[abs(v-S) for v in am],
                "cap":[ceil_div(v+S,2) for v in am],"signals":signals,"raw":raw,
                "nominal":[iv(c["nominal_drive"]) for c in source["cells"]],
                "eta":[q(c["chosen_whole_eta"]) for c in source["cells"]],
                "primary_radii":[q(c["tanh_radius"]) for c in source["cells"]],
                "exact_features":exact_features}
            rows=data.setdefault((seed,episode),[]);assert len(rows)==tick;rows.append(record)
    assert next(native,None) is None;native.close()
    assert len(data)==12 and all(len(rows)==40 for rows in data.values())
    return models,data,capture

def inspect_messages(physics,models,data,base_capture,bits_list):
    path=WORK/"capture-attempt01/actual_messages.jsonl"
    assert sha(path)==MESSAGES_SHA
    captured=json.loads((WORK/"capture-attempt01/CAPTURE_RESULT.json").read_text())
    assert captured["protocol_sha256"]==PROTOCOL_SHA
    assert captured["capture_source_sha256"]==CAPTURE_SOURCE_SHA
    assert captured["frames_sha256"]=="34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230"
    assert captured["actual_message_rows"]==480 and captured["model_forward_calls"]==6
    assert captured["base_anchors_bit_equal"] and captured["target_arrays_accessed"] is False
    old={r["seed"]:r["anchors"] for r in base_capture["records"]}
    assert all(r["anchors"]==old[r["seed"]] for r in captured["records"])
    limits=[(min(physics.features[k*3+a].lo for k in range(28)),
             max(physics.features[k*3+a].hi for k in range(28))) for a in range(3)]
    assert all(hi>lo for lo,hi in limits)
    maxima=[0]*3;raw_defect=0;quant={str(b):{"components":0,"maximum_errors":[0]*3} for b in bits_list if b!="exact"}
    seen=set()
    for line in path.open():
        r=json.loads(line);key=r["seed"],r["episode"];t=r["tick"];ident=key+(t,)
        assert ident not in seen;seen.add(ident)
        assert r["source_line"]==94 and len(r["actual_y_bits"])==24 and len(r["actual_raw_bits"])==8
        row=data[key][t]
        values=[binary32(v).lo for v in r["actual_y_bits"]];row["actual_features"]=[values[j*3:j*3+3] for j in range(8)]
        for j in range(8):
            for a in range(3):
                value=values[j*3+a];lo,hi=limits[a]
                assert lo<=value<=hi,("actual message domain",ident,j,a)
                maxima[a]=max(maxima[a],(I(value)-row["exact_features"][j][a]).absolute_upper())
                for b in bits_list:
                    if b=="exact":continue
                    levels=(1<<b)-1
                    index=nearest((value-lo)*levels,hi-lo)
                    assert 0<=index<=levels
                    err=abs(value*levels-(lo*levels+index*(hi-lo)))
                    assert 2*err<=hi-lo
                    item=quant[str(b)];item["components"]+=1
                    item["maximum_errors"][a]=max(item["maximum_errors"][a],ceil_div(err,levels))
        for i,v in enumerate(r["actual_raw_bits"]):raw_defect=max(raw_defect,(binary32(v)-row["raw"][i]).absolute_upper())
    assert len(seen)==480 and all(x["components"]==11520 for x in quant.values())
    variations={}
    for lag in (1,2,4,8):
        component=[0]*3;weighted=0;exact_weighted=0;observations=0
        for (seed,episode),rows in data.items():
            m=models[seed];w=[binary32(v).lo for v in m.anchor["parameters"]["recurrent"]["bits"]]
            for t in range(lag,40):
                current,past=rows[t],rows[t-lag]
                for j in range(8):
                    diffs=[past["actual_features"][j][a]-current["actual_features"][j][a] for a in range(3)]
                    for a in range(3):component[a]=max(component[a],abs(diffs[a]))
                    for i in range(8):
                        if i==j:continue
                        actual=total(I(w[i*24+j*3+a])*I(diffs[a]) for a in range(3))
                        weighted=max(weighted,actual.absolute_upper())
                        exact_weighted=max(exact_weighted,(past["signals"][i][j]-current["signals"][i][j]).absolute_upper())
                        observations+=1
        variations[str(lag)]={"edge_observations":observations,"component_change_max":[report_q(v) for v in component],
            "actual_features_weighted_change_max":report_q(weighted),"exact_combined_observable_change_max":report_q(exact_weighted)}
    report={"schema":"hepta.research.hcsn-actual-message-diagnostics.v1","message_sha256":MESSAGES_SHA,
        "network_rows":480,"sender_vectors":3840,"component_values":11520,"observed_source_line":94,
        "actual_feature_arithmetic_defect_max":[report_q(v) for v in maxima],"actual_raw_arithmetic_defect_max":report_q(raw_defect),
        "feature_ranges_q256":[[str(lo),str(hi)] for lo,hi in limits],
        "quantization_checks":{b:{"components":r["components"],"maximum_error":[report_q(v) for v in r["maximum_errors"]],
                "guaranteed_half_step":[report_q(ceil_div(hi-lo,2*((1<<int(b))-1))) for lo,hi in limits]} for b,r in quant.items()},
        "stale_changes":variations,"observed_quant_errors_used_to_tighten_proof":False,
        "scope":"Actual original forward y/raw locals. Weighted edge values are exact semantic combinations of its 3-component y cut, not invented physical packet telemetry."}
    return limits,report

def quant_raw_bounds(model,limits,bits):
    if bits=="exact":return [0]*8
    eps=[ceil_div(hi-lo,2*((1<<bits)-1)) for lo,hi in limits]
    w=[abs(binary32(v).lo) for v in model.anchor["parameters"]["recurrent"]["bits"]]
    return [sum(up_product(w[i*24+j*3+a],eps[a]) for j in range(8) if j!=i for a in range(3)) for i in range(8)]

def solve_profile(mode,parameter,bits,models,data,physics,limits,primary,binary):
    started=time.perf_counter_ns();offset=binary.tell();checksum=hashlib.sha256()
    maximum_radius=maximum_output=maximum_raw_delta=0;outputs=[];identity_checks=0;state_count=0
    per_seed_q={seed:quant_raw_bounds(m,limits,bits) for seed,m in models.items()}
    for key in sorted(data):
        seed,episode=key;model=models[seed];rows=data[key];history=[[0]*8]
        for t,row in enumerate(rows):
            current=history[t];next_state=[]
            for i in range(8):
                uncertainty=per_seed_q[seed][i]
                for j in range(8):
                    if j==i:ages=(0,)
                    elif mode=="periodic":ages=(t%parameter,)
                    else:ages=range(min(parameter,t)+1)
                    candidates=[]
                    for age in ages:
                        past=rows[t-age]
                        change=(past["signals"][i][j]-row["signals"][i][j]).absolute_upper()
                        candidate=change+up_product(model.L[i][j],history[t-age][j])+up_product(model.M[i][j],past["mass"][j])
                        candidates.append(candidate)
                    uncertainty+=max(candidates)
                ideal=drive(I(row["raw"][i].lo-uncertainty,row["raw"][i].hi+uncertainty))
                endpoint=max(ideal.hi-row["nominal"][i].lo,row["nominal"][i].hi-ideal.lo,0)
                control=min(60*S,uncertainty,endpoint)
                radius=min(row["cap"][i],current[i]+row["eta"][i]+up_product(physics.hbeta,control))
                assert 0<=radius<=row["cap"][i] and radius<1<<264
                if bits=="exact" and ((mode=="periodic" and parameter==1) or (mode=="bounded_age" and parameter==0)):
                    assert radius==row["primary_radii"][i],("zero-disturbance mismatch",key,t,i)
                    identity_checks+=1
                next_state.append(radius);maximum_radius=max(maximum_radius,radius)
                maximum_raw_delta=max(maximum_raw_delta,uncertainty)
                encoded=radius.to_bytes(33,"little");binary.write(encoded);checksum.update(encoded);state_count+=1
            history.append(next_state)
        end=next(x for x in primary["outputs"] if (x["seed"],x["episode"])==key)
        bound=q(end["final_arithmetic_defect"])+model.output_uncertainty(history[-1],rows[-1]["after_mass"])
        maximum_output=max(maximum_output,bound)
        if bits=="exact" and ((mode=="periodic" and parameter==1) or (mode=="bounded_age" and parameter==0)):
            assert bound==q(end["tanh_total_error"])
        outputs.append({"seed":seed,"episode":episode,"readout_error":report_q(bound),"final_state_max":report_q(max(history[-1])),
                        "readout_gate":bound*100<=S})
    logical_messages=None;payload_bits=None;padded_payload_bytes=None
    if mode=="periodic":
        logical_messages=12*56*((40+parameter-1)//parameter)
        if bits!="exact":
            payload_bits=logical_messages*3*bits
            padded_payload_bytes=logical_messages*((3*bits+7)//8)
    assert state_count==3840 and binary.tell()-offset==3840*33
    return {"id":profile_id(mode,parameter,bits),"mode":mode,"parameter":parameter,"bits_per_component":bits,
        "sequences":12,"state_updates":state_count,"state_bounds_offset":offset,"state_bounds_bytes":3840*33,
        "state_bounds_sha256":checksum.hexdigest(),"maximum_state_half_l1":report_q(maximum_radius),
        "maximum_readout_error":report_q(maximum_output),"maximum_raw_uncertainty":report_q(maximum_raw_delta),
        "all_state_gates":maximum_radius*1000<=S,"all_readout_gates":maximum_output*100<=S,
        "both_descriptive_gates":maximum_radius*1000<=S and maximum_output*100<=S,
        "zero_disturbance_identity_components":identity_checks,"outputs":outputs,
        "quantized_raw_input_budget_by_seed":{str(seed):[report_q(v) for v in values] for seed,values in per_seed_q.items()},
        "logical_external_edge_messages":logical_messages,"semantic_payload_bits":payload_bits,
        "byte_padded_payload_bytes":padded_payload_bytes,
        "cost_scope":"Logical directed deliveries and semantic payload only; exact mode has no finite coding cost assigned; bounded-age contracts do not determine a send count.",
        "elapsed_ns":time.perf_counter_ns()-started}

def main():
    assert len(sys.argv)==2
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False);start=time.perf_counter_ns()
    assert sha(WORK/"PROTOCOL.json")==PROTOCOL_SHA
    protocol=json.loads((WORK/"PROTOCOL.json").read_text())
    assert protocol["quantizer"]["bits_per_component"]==[8,12,16,20,24,32,"exact"]
    assert protocol["schedules"]["periodic_intervals"]==[1,2,4,8]
    assert protocol["schedules"]["bounded_age_max"]==[0,1,2,4,8]
    bits_list=protocol["quantizer"]["bits_per_component"]
    physics=Physics(json.loads((BASE/"inputs/TABLES.json").read_text()))
    models,data,capture=load_data(physics)
    limits,diagnostics=inspect_messages(physics,models,data,capture,bits_list)
    (out/"MESSAGE_DIAGNOSTICS.json").write_text(json.dumps(diagnostics,indent=2)+"\n")
    primary=json.loads((BASE/"closedloop-attempt01/CERTIFICATE_RESULT.json").read_text())
    prep_ns=time.perf_counter_ns()-start;profiles=[]
    bounds_path=out/"state_bounds.q256le33"
    with bounds_path.open("xb") as binary,(out/"PROFILE_RESULTS.jsonl").open("x") as stream:
        for mode,parameters in (("periodic",[1,2,4,8]),("bounded_age",[0,1,2,4,8])):
            for parameter in parameters:
                for bits in bits_list:
                    result=solve_profile(mode,parameter,bits,models,data,physics,limits,primary,binary)
                    profiles.append(result);stream.write(json.dumps(result,separators=(",",":"))+"\n");stream.flush()
                    print(json.dumps({"profile":result["id"],"profiles_done":len(profiles),
                        "state_max":result["maximum_state_half_l1"]["approx"],"readout_max":result["maximum_readout_error"]["approx"],
                        "gates":result["both_descriptive_gates"],"elapsed_ns":result["elapsed_ns"]}),flush=True)
    assert len(profiles)==63 and bounds_path.stat().st_size==63*3840*33
    for bits in bits_list:
        a=next(p for p in profiles if p["id"]==profile_id("periodic",1,bits))
        b=next(p for p in profiles if p["id"]==profile_id("bounded_age",0,bits))
        assert a["state_bounds_sha256"]==b["state_bounds_sha256"] and a["outputs"]==b["outputs"]
    good=[p["id"] for p in profiles if p["both_descriptive_gates"]]
    report={"schema":"hepta.research.hcsn-message-budget-result.v1","status":"complete",
       "profile":protocol["profile"],"protocol_sha256":PROTOCOL_SHA,"source_sha256":sha(pathlib.Path(__file__)),
       "source_dependencies":PINNED,"actual_message_sha256":MESSAGES_SHA,"profiles":63,"state_updates":63*3840,
       "covered_sequences_per_profile":12,"successful_both_gate_profiles":good,
       "all_results":[{k:p[k] for k in ("id","mode","parameter","bits_per_component","maximum_state_half_l1",
           "maximum_readout_error","all_state_gates","all_readout_gates","both_descriptive_gates",
           "logical_external_edge_messages","semantic_payload_bits","byte_padded_payload_bytes","elapsed_ns")} for p in profiles],
       "zero_disturbance_components_verified":sum(p["zero_disturbance_identity_components"] for p in profiles),
       "periodic1_equals_bounded_age0_profiles":7,
       "state_bounds_encoding":{"file":bounds_path.name,"bytes_per_bound":33,"integer":"unsigned little-endian",
         "scale":str(S),"order":"PROFILE_RESULTS order, sorted(seed,episode), tick0..39, cell0..7",
         "bytes":bounds_path.stat().st_size,"sha256":sha(bounds_path)},
       "profile_results_sha256":sha(out/"PROFILE_RESULTS.jsonl"),"message_diagnostics_sha256":sha(out/"MESSAGE_DIAGNOSTICS.json"),
       "original_fp32_dense_comparison_payload":{"logical_edge_messages":12*56*40,"payload_bytes_per_message":12,
         "total_semantic_payload_bytes":12*56*40*12,"scope":"Observed message type dimensions only; no physical transport"},
       "preparation_ns":prep_ns,"elapsed_ns":time.perf_counter_ns()-start,"integer_enclosure_counters":COUNTS,
       "new_forward_calls_in_this_checker":0,"model_fits":0,"target_arrays_accessed":False,
       "observed_quantization_error_used_as_uniform_bound":False,
       "new_rounded_communication_trajectory_executed":False,
       "reference":"Exact-real nonlinear probability-state trajectory with guaranteed semantic quantization/age disturbances versus retained actual original dense FP32 trajectory.",
       "not_a_task_quality_or_network_performance_gate":True}
    (out/"BUDGET_RESULT.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({"status":report["status"],"profiles":63,"successful_both_gate_profiles":good,
        "elapsed_ns":report["elapsed_ns"],"state_bounds_sha256":report["state_bounds_encoding"]["sha256"]}),flush=True)

if __name__=="__main__":main()
