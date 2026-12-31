"""Independent raw-byte audit of a completed reduced typed query cohort."""
import argparse,json,hashlib,struct
from fractions import Fraction
from pathlib import Path
import numpy as np
Q30,Q24,BIAS=1<<30,1<<24,8<<24
IMAGES={"projection":"8764ffadc2b94692f05388c5c643e38aba79b66137550d9c7e1ad43eb3dd595c",
"alpha":"e9901eee2776c287bfa5bce9af2850eb6bebff63a4c763bee3ce06810b33147b"}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(p):return json.loads(p.read_text())
def ident(raw):return dict(bytes=len(raw),sha256=sha(raw))

def call(root,phase,role,index):
    stem=root/"calls"/(phase+"-"+role+"-"+format(index,"04d"))
    ip=stem.with_suffix(".intent.json");intent=read(ip);done=read(stem.with_suffix(".done.json"))
    assert done["intent_sha256"]==sha(ip.read_bytes())
    assert type(intent["sequence"]) is type(done["sequence"]) is int
    assert intent["sequence"]==done["sequence"]==index
    key="reduced-typed/"+phase+"/"+role+"/"+str(index)
    for value in (intent,done):
        assert value["request_key"]==key and value["phase"]==phase and value["role"]==role
    before,readonly,after=(bytes.fromhex(intent["before_hex"]),bytes.fromhex(intent["readonly_hex"]),bytes.fromhex(done["after_hex"]))
    assert intent["before"]==ident(before) and intent["readonly"]==ident(readonly) and done["after"]==ident(after)
    raw,receipt=done["raw_call"],done["receipt"]
    assert raw["native_receipt"]==receipt and raw["request_key"]==key
    assert type(done["status"]) is type(raw["status"]) is int and done["status"]==raw["status"]==0
    assert receipt["artifact"]["sha256"]==IMAGES[role]
    assert receipt["status"]=="returned" and receipt["termination_confirmed"] is True
    assert type(receipt["values"]) is list and len(receipt["values"])==1
    assert type(receipt["values"][0]) is int and receipt["values"][0]==0
    assert raw["input" if role=="projection" else "config"]==ident(readonly)
    assert raw["before"]==ident(before) and raw["after"]==ident(after) and len(receipt["buffers"])==2
    for item,data,n,kind in zip(receipt["buffers"],(readonly,after),(0,1),("readbuf","mutbuf")):
        assert type(item["argument"]) is int and item["argument"]==n and item["kind"]==kind
        assert type(item["byte_length"]) is int and item["byte_length"]==len(data) and item["sha256"]==sha(data)
    return readonly,before,after

def review(root,out):
    result=read(root/"RESULT.json");protocol=read(root/"PROTOCOL.json")
    assert result["status"]=="passed" and result["actual_total_native_calls"]==60
    assert sha((root/"PROTOCOL.json").read_bytes())==result["protocol_sha256"]
    frozen=read(root/"FROZEN.json")
    for relative,pin in frozen.items():assert ident((root/relative).read_bytes())==pin,relative
    for relative,pin in protocol["sources"].items():assert sha((root/"source"/relative).read_bytes())==pin
    for relative,pin in protocol["retained_inputs"].items():assert sha((root/"inputs"/relative).read_bytes())==pin
    old_protocol=read(root/"inputs"/"PROTOCOL.json")
    entries=[("main",i+1,e) for i,e in enumerate(read(root/"inputs"/"DECISIONS.json"))]
    entries.append(("cold",1,dict(name="cold-retained-query",state="dense64/32",
        decision=read(root/"inputs"/"COLD_RESULT.json")["decision"])))
    assert len(entries)==18
    heads={sha(p.read_bytes()):p for p in (root/"inputs").glob("*.head.npz")}
    fields=("head_id","head_archive","model_id","bank_archive","bank_config","bank_budget",
        "bank_runtime","state_payload_sha256","projection_output_sha256","cursor","table",
        "remaining_horizon","selected_row","action","kind","child_rows",
        "value_at_projected_belief_fraction","projected_mass_units","projected_mass_deficit",
        "projection_l1_error_fraction","projection_l1_bound_fraction",
        "optimal_value_interval_at_exact_belief","selected_policy_regret_bound_fraction",
        "action_stable_at_exact_belief")
    counts=dict(projection_integer_checks=0,compact_integer_dot_products=0,
        coefficient_mappings=0,owned_receipts=0,build_admission_calls=0,new_native_calls=0)
    records=[]
    for phase,index,entry in entries:
        current=read(root/"decisions"/(phase+"-"+entry["name"]+".json"))["decision"]
        old=entry["decision"]
        for field in fields:assert current[field]==old[field],(entry["name"],field)
        payload,_,projected=call(root,phase,"projection",index)
        assert payload.hex()==old_protocol["fixed_states"][entry["state"]]["payload_hex"]
        assert payload[:4]==b"EIS1"
        k,limbs,cursor=struct.unpack_from("<III",payload,4)
        assert len(payload)==16+8*k*limbs
        masses=[int.from_bytes(payload[16+4*limbs*j:16+4*limbs*(j+1)],"little") for j in range(2*k)]
        assert min(masses)>0
        assert projected[:4]==b"EIP1" and struct.unpack_from("<III",projected,4)==(k,limbs,cursor)
        assert len(projected)==16+8*k+8*(limbs+1) and not any(projected[16+8*k:])
        words=struct.unpack_from("<"+"I"*(2*k),projected,16)
        assert list(words)==[Q30*m//sum(masses) for m in masses]
        assert sha(projected)==current["projection_output_sha256"]
        counts["projection_integer_checks"]+=1
        config,before,after=call(root,phase,"alpha",index)
        assert config[:4]==b"NAC1" and before[:4]==after[:4]==b"NAS1"
        dimension,n,table_phase=struct.unpack_from("<III",config,4)
        assert dimension==2*k and table_phase==int(cursor>0)
        assert struct.unpack_from("<III",before,4)==(dimension,n,cursor)
        prefix=16+4*dimension
        assert struct.unpack_from("<"+"I"*dimension,before,16)==words
        assert len(config)==16+4*dimension*n and len(before)==len(after)==prefix+8*n+4
        assert after[:prefix]==before[:prefix]
        coefficients=struct.unpack_from("<"+"I"*(dimension*n),config,16)
        expected=[sum(a*b for a,b in zip(coefficients[r*dimension:(r+1)*dimension],words)) for r in range(n)]
        scores=struct.unpack_from("<"+"Q"*n,after,prefix)
        assert list(scores)==expected
        selected=struct.unpack_from("<I",after,len(after)-4)[0]
        assert selected==max(range(n),key=lambda i:scores[i])==current["compact_selected_row"]
        keep=current["scored_original_rows"];assert keep==sorted(set(keep)) and len(keep)==n
        assert keep[selected]==current["selected_row"] and sha(config)==current["alpha_config_sha256"]
        assert sha(after)==current["alpha_output_sha256"]
        with np.load(heads[old["head_archive"]],allow_pickle=False) as archive:
            matrix=archive[current["table"]];policies=archive[current["table"]+"_policy"]
            for compact,original in enumerate(keep):
                for column in range(dimension):
                    value=Fraction.from_float(float(matrix[original,column]))*Q24
                    assert value.denominator==1 and coefficients[compact*dimension+column]==value.numerator+BIAS
                    counts["coefficient_mappings"]+=1
            assert int(policies[keep[selected],0])==current["action"]
            assert policies[keep[selected],1:].tolist()==current["child_rows"]
        value=Fraction(scores[selected]-BIAS*sum(words),Q24*sum(words))
        assert str(value)==current["value_at_projected_belief_fraction"]
        assert current["row_error_radius_fractions"]==[old["row_error_radius_fractions"][i] for i in keep]
        assert current["original_alpha_config_sha256"]==old["alpha_config_sha256"]
        counts["compact_integer_dot_products"]+=n;counts["owned_receipts"]+=2
        records.append(dict(name=entry["name"],phase=phase,rows=n,original_rows=current["original_score_rows"],
            selected_original=current["selected_row"],selected_compact=selected,value=str(value)))

    for phase in ("main","cold"):
        for role in ("projection","alpha"):
            work=root/"services"/(phase+"_"+role)
            closure=read(work/"closed.json")
            assert closure["closed"] and not closure["active"] and not closure["blocked"]
            image=work/("exact_project_q30.so" if role=="projection" else "ndu_alpha_q30.so")
            assert sha(image.read_bytes())==IMAGES[role]
            build=read(work/"build_receipt.json")
            assert build["native_image"]==ident(image.read_bytes())
            measurement=read(work/"measurements.json")
            for which in ("baseline","candidate"):
                run=measurement["native_runs"][which]["normal"];report=run["report"]
                assert run["returncode"]==0 and run["termination_confirmed"] is True
                assert report["complete"] is True and report["measured_calls"]==report["completed_cases"]==3
                assert report["planned_cases"]==3 and report["warmup"]==0 and report["repetitions"]==1
                assert report["artifact_sha256"]==IMAGES[role] and len(report["observations"])==3
                counts["build_admission_calls"]+=report["measured_calls"]
    assert counts["owned_receipts"]==36 and counts["build_admission_calls"]==24
    assert len(list((root/"calls").glob("*.intent.json")))==len(list((root/"calls").glob("*.done.json")))==36
    assert read(root/"RUNTIME_main.json")==read(root/"RUNTIME_cold.json")
    runtime=read(root/"RUNTIME_main.json")
    assert sha(json.dumps(runtime["record"],sort_keys=True,separators=(",",":"),allow_nan=False).encode())==runtime["id"]==result["runtime_id"]
    report=dict(schema="hepta.reduced-query.independent-byte-review.v1",status="passed",
        source_sha256=sha(Path(__file__).read_bytes()),native_protocol_sha256=result["protocol_sha256"],
        frozen_files_checked=len(frozen),queries_checked=len(records),counts=counts,records=records,
        retained_fields_compared=list(fields),native_runtime_id=runtime["id"],
        qualification_scope="retained byte/identity audit and exact compact arithmetic; no new native execution",
        receipt_scope="trusted service evidence checked for content and image identity; not independent historical execution attestation")
    (out/"RESULT.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True);args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"PRE_RUN.json").write_text(json.dumps(dict(source_sha256=sha(Path(__file__).read_bytes()),
        native_manifest_sha256=sha((args.root/"FROZEN.json").read_bytes()),native_calls=0,
        planned_projection_integer_checks=18,planned_owned_receipts=36),indent=2)+"\n")
    try:review(args.root,args.out)
    except BaseException as error:
        (args.out/"FAILURE.json").write_text(json.dumps(dict(type=type(error).__name__,error=str(error)),indent=2)+"\n")
        raise
