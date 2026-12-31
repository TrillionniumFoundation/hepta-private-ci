"""Read-only reconstruction of the two already-produced certificate files.
No optimization/model package is imported, and no candidate is selected.
"""
from pathlib import Path
from fractions import Fraction as Q
import argparse, ast, gzip, hashlib, io, json, math, struct, sys, zipfile

MARGIN=Q(1,10000)
BUDGET=Q(4)
TARGETS=(12010000,12010004,12010007,12010010)
ARCHIVE_PINS={
 "r2":"7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9",
 "r3":"03080d3d096b081f8f79547ebce5b83a63d8d31b82f4b2170f96758f1cea0982"}
def sha(b): return hashlib.sha256(b).hexdigest()
def require(value,message):
    if not value: raise ValueError(message)
def parse_npy(raw):
    require(raw[:6]==b"\x93NUMPY","NPY magic")
    version=raw[6:8]
    if version==b"\x01\x00":
        size=struct.unpack("<H",raw[8:10])[0];start=10
    elif version==b"\x02\x00":
        size=struct.unpack("<I",raw[8:12])[0];start=12
    else: raise ValueError("Unsupported original NPY version")
    header=ast.literal_eval(raw[start:start+size].decode("latin1"))
    require(set(header)=={"descr","fortran_order","shape"} and header["fortran_order"] is False,"NPY header")
    dtype=header["descr"];shape=header["shape"]
    require(isinstance(shape,tuple) and all(type(x) is int and x>=0 for x in shape),"NPY shape")
    formats={"<f8":"d","<f4":"f","<i8":"q","|i1":"b","|u1":"B"}
    require(dtype in formats,"Named original numeric dtype")
    count=math.prod(shape);body=raw[start+size:]
    fmt="<"+str(count)+formats[dtype]
    require(len(body)==struct.calcsize(fmt),"Exact NPY byte count")
    values=struct.unpack(fmt,body)
    require(all(math.isfinite(x) for x in values),"Finite saved numeric values")
    return {"shape":shape,"dtype":dtype,"values":values,"body":body}
def array(z,name): return parse_npy(z.read(name+".npy"))
def rational(x): return Q(x)
def dot(a,b): return sum((x*y for x,y in zip(a,b)),Q(0))
def quantize(value): return float(value)
def sign(x): return 1 if x>0 else -1
def read_json(path): return json.loads(path.read_text())
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--input-directory",type=Path,required=True)
    p.add_argument("--parent-directory",type=Path,required=True)
    a=p.parse_args();root=a.root
    originals=root/"run1"
    inputs=a.input_directory
    raw2=(inputs/"TASK_EDIT_RESULTS.zip").read_bytes()
    raw3=(inputs/"DEVELOPMENT_V1.zip").read_bytes()
    require(sha(raw2)==ARCHIVE_PINS["r2"] and sha(raw3)==ARCHIVE_PINS["r3"],"Frozen input archives")
    with zipfile.ZipFile(io.BytesIO(raw2)) as z:
        train_raw=z.read("results/TRAIN_EPISODES.jsonl.gz")
        fields_raw=z.read("results/FIELDS.npz")
    require(sha(train_raw)=="4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea","Training member")
    require(sha(fields_raw)=="4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06","Prior member")
    records=[json.loads(x) for x in gzip.decompress(train_raw).splitlines()]
    require(len(records)==384 and all(r["split"]=="train" for r in records),"Only frozen train rows")
    with zipfile.ZipFile(io.BytesIO(raw3)) as z: old_result=json.loads(z.read("RESULTS.json"))
    archive=(root/"RUN1_ORIGINALS.zip").read_bytes()
    require(sha(archive)=="a3959b4e1307b0da732b92a0b0557aebf504a16186f56c57edbeb5d6d5f7c51c","Original result archive")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        require(len(z.namelist())==22 and len(set(z.namelist()))==22,"All distinct original archive members")
        for name in z.namelist(): require(z.read(name)==(originals/name).read_bytes(),"Exact original member "+name)
    before={str(f.relative_to(originals)):sha(f.read_bytes()) for f in sorted(originals.rglob("*")) if f.is_file()}
    output={"schema":"hepta.training-reachability-readonly-reconstruction.v1",
        "scope":"Saved training data and original two LP outputs only",
        "additional_lp_calls":0,"additional_model_calls":0,
        "calibration_or_heldout_members_decoded":0,"representations":[]}
    for rep in ("hcsn","ewma"):
        files={n:originals/"diagnostic"/(rep+n) for n in (
            "_INPUTS.npz","_CONTRACT.json","_EXACT_DUAL.json",
            "_CANDIDATE.npy","_RESULT.json","_STORED_F32_CHECK.json")}
        with zipfile.ZipFile(io.BytesIO(fields_raw)) as z:
            prior=array(z,rep+"_prior")
        require(prior["shape"]==(2,24) and prior["dtype"]=="<f4","Prior shape/dtype")
        w0=[Q(y)-Q(x) for x,y in zip(prior["values"][:24],prior["values"][24:])]
        require(all(x==-y for x,y in zip(prior["values"][:24],prior["values"][24:])),"Prior centered")
        h=[[Q(x) for x in r["features"][rep]] for r in records]
        scale=[Q(x) for x in old_result["fitted"][rep]["rms"]]
        require(all(len(row)==24 for row in h) and len(scale)==24 and min(scale)>0,"Exact dimensions/scales")
        old=[sign(dot(row,w0)) for row in h]
        require(old==[sign(r["scores"][rep+"_fast"]) for r in records],"Original predicted symbols")
        indices=[];signs=[];roles=[]
        for i,r in enumerate(records):
            if r["kind"]!="static":
                if old[i]==r["label"]:
                    indices.append(i);signs.append(old[i]);roles.append("dynamic_original_correct")
            elif old[i]==r["label"]:
                indices.append(i);signs.append(r["label"]);roles.append("static_original_correct")
            elif r["seed"] in TARGETS:
                indices.append(i);signs.append(r["label"]);roles.append("static_selected_repair")
        require(len(indices)==332 and [roles.count(t) for t in ("static_original_correct","dynamic_original_correct","static_selected_repair")]==[90,234,8],"Complete fixed protection set")
        c=[[s*x/v for x,v in zip(h[i],scale)] for i,s in zip(indices,signs)]
        t=[MARGIN-s*dot(h[i],w0) for i,s in zip(indices,signs)]
        contract=read_json(files["_CONTRACT.json"])
        require(contract["row_ids"]==[records[i]["row_id"] for i in indices] and contract["signs"]==signs and contract["roles"]==roles,"Original contract record")
        with zipfile.ZipFile(files["_INPUTS.npz"]) as z:
            hh=array(z,"H");pp=array(z,"prior");ss=array(z,"RMS")
            ii=array(z,"selected_indices");sg=array(z,"signs");ids=array(z,"row_ids")
            aa=array(z,"A_ub");bb=array(z,"b_ub");oo=array(z,"objective");yy=array(z,"labels")
        require(hh["shape"]==(384,24) and list(map(Q,hh["values"]))==[x for row in h for x in row],"Original H saved exactly")
        require(pp["body"]==prior["body"] and list(map(Q,ss["values"]))==scale,"Original prior and RMS saved exactly")
        require(list(ii["values"])==indices and list(sg["values"])==signs and list(ids["values"])==contract["row_ids"],"Saved named row arrays")
        require(list(yy["values"])==[r["label"] for r in records],"Saved original labels")
        with zipfile.ZipFile(a.parent_directory/"run1"/"diagnostic"/(rep+"_INPUTS.npz")) as z:
            parent_h=array(z,"H");parent_p=array(z,"prior");parent_s=array(z,"RMS");parent_i=array(z,"selected_indices")
        require(hh["body"]==parent_h["body"] and pp["body"]==parent_p["body"] and ss["body"]==parent_s["body"],"Identical original representation/prior/RMS across contrast")
        removed=[i for i in parent_i["values"] if i not in indices]
        require(len(parent_i["values"])==354 and len(removed)==22 and all(records[i]["kind"]!="static" and old[i]!=records[i]["label"] for i in removed),"Only 22 originally wrong dynamic constraints removed")
        require([i for i in parent_i["values"] if i not in removed]==indices,"Original retained constraint order")
        expected_a=[]
        for row in c: expected_a.extend([-float(x) for x in row]+[0.]*24)
        for direction in (1.,-1.):
            for j in range(24):
                expected_a.extend([direction if k==j else 0. for k in range(24)]+[-1. if k==j else 0. for k in range(24)])
        require(aa["shape"]==(380,48) and list(aa["values"])==expected_a,"Original floating LP proposal matrix")
        require(list(bb["values"])==[-float(x) for x in t]+[0.]*48 and list(oo["values"])==[0.]*24+[1.]*24,"Original LP RHS/objective")
        proof=read_json(files["_EXACT_DUAL.json"])
        weights=[Q(x) for x in proof["weights"]]
        require(len(weights)==332 and min(weights)>=0,"Nonnegative actual certificate proposal")
        solver=read_json(originals/"diagnostic"/(rep+"_SOLVER_ORIGINAL.json"))
        marginal=solver["ineqlin"]["marginals"]
        require(marginal["dtype"]=="<f8" and marginal["shape"]==[380],"Original complete dual shape")
        require(weights==[-Q(float.fromhex(x["float_hex"])) for x in marginal["values"][:332]],"Exact unmodified original solver dual proposal")
        col=[sum((lam*row[j] for lam,row in zip(weights,c)),Q(0)) for j in range(24)]
        rhs=dot(weights,t);support=max(map(abs,col));gap=rhs-BUDGET*support
        require(list(map(str,col))==proof["column_sums"] and str(rhs)==proof["weighted_rhs"] and str(support)==proof["support_infinity"] and str(gap)==proof["contradiction_gap"],"Independent exact certificate reconstruction")
        require(support>0 and str(rhs/support)==proof["lower_bound_l1"] and (gap>0)==proof["proved_budget_infeasible"],"Exact budget certificate status, including no contradiction")
        candidate=parse_npy(files["_CANDIDATE.npy"].read_bytes())
        require(candidate["shape"]==(2,24) and candidate["dtype"]=="<f4","Actual stored field")
        field=[list(map(Q,candidate["values"][k*24:(k+1)*24])) for k in (0,1)]
        require(all(x==-y for x,y in zip(*field)),"Actual stored centering")
        w=[y-x for x,y in zip(*field)]
        norm=sum((abs(s*(x-y)) for s,x,y in zip(scale,w,w0)),Q(0))
        saved_check=read_json(files["_STORED_F32_CHECK.json"])
        require(str(norm)==saved_check["stored_metric"] and (norm<=BUDGET)==saved_check["metric_pass"],"Actual stored budget status")
        eps=Q(1,2**53);gamma=51*eps/(1-51*eps);tiny=Q(100,2**1074)
        all_scores=[dot(row,w) for row in h]
        envelopes=[gamma*sum((abs(row[j]*field[k][j]) for j in range(24) for k in (0,1)),Q(0))+tiny for row in h]
        require(all(abs(x)>e for x,e in zip(all_scores,envelopes)),"All 384 stored field signs rigorously separated from zero")
        bad=[];exact_bad=[]
        require(len(saved_check["rows"])==332,"All original row checks retained")
        for j,(i,s) in enumerate(zip(indices,signs)):
            rec=saved_check["rows"][j];score=all_scores[i];error=envelopes[i];lower=s*score-error
            require(rec["row_id"]==records[i]["row_id"] and rec["sign"]==s and rec["exact_score"]==str(score) and rec["evaluation_error_bound"]==str(error) and rec["certified_signed_lower"]==str(lower),"Exact stored row check "+str(j))
            require(rec["margin_pass"]==(lower>=MARGIN),"Original row rejection flag")
            if lower<MARGIN: bad.append(j)
            if s*score<MARGIN: exact_bad.append(j)
        prediction=[sign(v) for v in all_scores];counts={}
        for name,mask in (("static",[r["kind"]=="static" for r in records]),("dynamic",[r["kind"]!="static" for r in records])):
            rows=[i for i,x in enumerate(mask) if x]
            counts[name]={"rows":len(rows),"correct_before":sum(old[i]==records[i]["label"] for i in rows),
                "correct_after":sum(prediction[i]==records[i]["label"] for i in rows),
                "repairs":sum(old[i]!=records[i]["label"] and prediction[i]==records[i]["label"] for i in rows),
                "losses":sum(old[i]==records[i]["label"] and prediction[i]!=records[i]["label"] for i in rows),
                "prediction_changes":sum(old[i]!=prediction[i] for i in rows)}
        counts["target_rows_correct"]=sum(prediction[i]==records[i]["label"] for i,role in zip(indices,roles) if role=="static_selected_repair")
        require(counts==read_json(files["_RESULT.json"])["training_classification"],"Training classifications from exact saved F32 field")
        sparse=[{"constraint_index":j,"row_id":records[i]["row_id"],"role":role,"old_correct":old[i]==records[i]["label"],"weight":str(lam)} for j,(i,role,lam) in enumerate(zip(indices,roles,weights)) if lam>0]
        output["representations"].append({"representation":rep,"constraints":332,"exact_checked_columns":24,
            "removed_old_wrong_dynamic_row_ids":[records[i]["row_id"] for i in removed],
            "exact_budget_infeasibility_proved":gap>0,"exact_lower_bound_l1":str(rhs/support),"approx_lower_bound_l1":float(rhs/support),
            "strict_gap":str(gap),"approx_strict_gap":float(gap),"nonzero_certificate_rows":sparse,
            "actual_stored_metric":str(norm),"approx_stored_metric":float(norm),
            "stored_margin_rejections":len(bad),"stored_exact_margin_rejections":len(exact_bad),
            "all_384_signs_separated_from_zero":True,"training_classification":counts,
            "certificate_only_excludes_this_frozen_budget_contract":True})
    after={str(f.relative_to(originals)):sha(f.read_bytes()) for f in sorted(originals.rglob("*")) if f.is_file()}
    require(len(before)==22 and before==after,"All 22 original files unchanged")
    output["original_file_pins"]=before;output["originals_unchanged"]=True
    output["status"]="all_readonly_reconstructions_match"
    with a.output.open("x") as f: json.dump(output,f,indent=2);f.write("\n")
    print(json.dumps({"status":output["status"],"additional_lp_calls":0,"additional_model_calls":0,"original_files":22}))
if __name__=="__main__": main()
