"""Post-result, stdlib-only saved arithmetic review; no model or producer import."""
import csv,hashlib,json,math,os,struct,sys,traceback,zipfile
from fractions import Fraction as F
from pathlib import Path,PurePosixPath
ROOT=Path("/home/qian-qi/.local/state/hepta-output-portfolio-54bd")
ARCHIVE=ROOT/"combined_dag_paired_retained_first_v1/reassembled/paired_measurement.original.zip"
OUT=ROOT/"paired_measurement_saved_analysis_first_v1"
EXPECTED_SHA="f11cfa6855afe880c92384e331a886d21e2a5178c06b2d0e4b2fab3876747336"
CONTEXTS=tuple(range(8,16))
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def need(ok,message):
    if not ok:raise AssertionError(message)
def write(name,raw):
    path=OUT/name;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==raw,"derived artifact readback")
def dump(name,value):
    write(name,(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode())
def pairs_hook(items):
    result={}
    for k,v in items:
        need(k not in result,"duplicate JSON key");result[k]=v
    return result
def finite_float(text):
    value=float(text);need(math.isfinite(value),"nonfinite JSON float");return value
def parse(raw):
    return json.loads(raw,object_pairs_hook=pairs_hook,parse_float=finite_float,
                      parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def fp(q):return [str(q.numerator),str(q.denominator)]
def fq(p):
    need(type(p)is list and len(p)==2 and all(type(x)is str for x in p),"fraction pair schema")
    q=F(int(p[0]),int(p[1]));need(fp(q)==p,"canonical rational pair");return q
def array(value,shape=None,dtype=None):
    need(type(value)is dict and set(("dtype","shape","words_hex","sha256"))<=set(value),"array record")
    shape0=value["shape"];kind=value["dtype"]
    need(type(shape0)is list and all(type(n)is int and n>=0 for n in shape0),"array shape")
    need(kind in ("<f4","<f8"),"expected floating array types")
    raw=bytes.fromhex(value["words_hex"]);item=4 if kind=="<f4" else 8
    need(len(raw)==math.prod(shape0)*item and hashlib.sha256(raw).hexdigest()==value["sha256"],"raw array identity")
    values=tuple(x[0] for x in struct.iter_unpack("<f" if item==4 else "<d",raw))
    need(all(math.isfinite(x) for x in values),"finite retained array")
    if shape is not None:need(shape0==list(shape),"array shape binding")
    if dtype is not None:need(kind==dtype,"array dtype binding")
    return raw,values
def validate_arrays(value,where,records):
    if type(value)is dict:
        if set(("dtype","shape","words_hex","sha256"))<=set(value):
            raw,_=array(value);records.append({"record":where,"dtype":value["dtype"],"shape":value["shape"],**identity(raw)})
        else:
            for k,v in value.items():validate_arrays(v,where+"/"+str(k),records)
    elif type(value)is list:
        for i,v in enumerate(value):validate_arrays(v,where+"/"+str(i),records)
def exact_geometry(values):
    need(len(values)==128,"eight by sixteen words")
    rows=[tuple(F.from_float(v) for v in values[i*16:(i+1)*16]) for i in range(8)]
    mean=[sum(row[k] for row in rows)/8 for k in range(16)]
    aug=[row+(F(1),) for row in rows]
    gram=[[sum(row[k]*row[j] for row in aug) for j in range(17)] for k in range(17)]
    energy=sum((row[k]-mean[k])**2 for row in rows for k in range(16))/8
    pp=[]
    for i in range(8):
        for j in range(i+1,8):
            d=[rows[i][k]-rows[j][k] for k in range(16)]
            pp.append((CONTEXTS[i],CONTEXTS[j],sum(abs(x) for x in d),sum(x*x for x in d)))
    return mean,gram,energy,pp
def compare_f32(a,h,saved):
    raw,values=array(a,dtype="<f4");old,prior=array(h,dtype="<f4")
    need(len(raw)==len(old)==64,"comparison sixteen F32 words")
    aw=struct.unpack("<16I",raw);hw=struct.unpack("<16I",old)
    actual={"words_equal":raw==old,"total_words":16,
      "differing_word_indices":[i for i,(x,y) in enumerate(zip(aw,hw)) if x!=y],
      "actual_sha256":hashlib.sha256(raw).hexdigest(),"historical_sha256":hashlib.sha256(old).hexdigest(),
      "max_absolute_difference":max(abs(x-y) for x,y in zip(values,prior)),"original_words_replaced":False}
    need(actual==saved,"recomputed F32 comparison")
    return actual
def numerical_discrepancy(actual,q):
    need(type(actual) in (int,float) and math.isfinite(actual),"numeric reduction")
    return abs(F.from_float(float(actual))-q)
def load_records():
    raw=ARCHIVE.read_bytes();need(len(raw)==355122 and identity(raw)["sha256"]==EXPECTED_SHA,"fixed original ZIP")
    z=zipfile.ZipFile(ARCHIVE);infos=z.infolist()
    need(len(infos)==44 and len({i.filename for i in infos})==44,"complete original ZIP namespace")
    need(z.testzip() is None,"ZIP CRC")
    for i in infos:
        p=PurePosixPath(i.filename)
        need(not p.is_absolute() and ".." not in p.parts and not i.is_dir(),"safe regular namespace")
    summaries=[i.filename for i in infos if i.filename.endswith("records/SUMMARY.json")]
    need(len(summaries)==1,"unique declared records prefix")
    prefix=summaries[0][:-len("SUMMARY.json")]
    groups=["root_f64","root_f32"]+["legacy_a%d_sign%s_f32"%(a,s) for a in range(4) for s in ("minus","plus")]+["carry_f64","carry_f32"]
    names=["INPUT_BINDINGS.json","PAIRED_INDEX.json","SUMMARY.json"]
    names += ["%s/context_%02d.json"%(section,c) for section in ("roots","legacy","carry") for c in CONTEXTS]
    names += ["geometry/"+g+".json" for g in groups]
    need(len(names)==39 and {i.filename[len(prefix):] for i in infos if i.filename.startswith(prefix)}==set(names),"all 39 records")
    full={i.filename:identity(z.read(i)) for i in infos}
    records={name:parse(z.read(prefix+name)) for name in names}
    need(sum(i.file_size for i in infos)==1338773,"raw original size")
    dump("INPUT_ARCHIVE.json",{"identity":identity(raw),"path":str(ARCHIVE),"members":full,"records_prefix":prefix})
    write("PRODUCER_SUMMARY.original.json",z.read(prefix+"SUMMARY.json"))
    z.close()
    return records,groups,raw
def bind_states(records):
    matrices={k:bytearray() for k in ("root_f64","root_f32","carry_f64","carry_f32")}
    matrices.update({"legacy_a%d_sign%s_f32"%(a,s):bytearray() for a in range(4) for s in ("minus","plus")})
    comparisons={"roots":[],"legacy":[]}
    for c in CONTEXTS:
        root=records["roots/context_%02d.json"%c]
        old=records["legacy/context_%02d.json"%c]
        carry=records["carry/context_%02d.json"%c]
        need(root["context_index"]==old["context_index"]==carry["context_index"]==c,"context alignment")
        need(root["new_execution"] is True,"new root provenance")
        physical,pv=array(root["physical_final"],(1,2,4,2),"<f8")
        need(array(carry["physical_initial"],(2,4,2),"<f8")[0]==physical,"same complete physical root")
        for label,record,shape in (("root_f64",root["readout_f64"],(1,16)),("root_f32",root["readout_f32"],(16,)),
                                  ("carry_f64",carry["readout_f64"],(16,)),("carry_f32",carry["readout_f32"],(16,))):
            matrices[label].extend(array(record,shape,"<f4" if label.endswith("f32") else "<f8")[0])
        readout=tuple((v-(-.2))/.1 for v in pv)
        need(struct.pack("<16d",*readout)==array(root["readout_f64"])[0],"saved root readout arithmetic")
        need(struct.pack("<16f",*readout)==array(root["readout_f32"])[0],"root F64 to F32 cast")
        _,cv=array(carry["physical_final"],(2,4,2),"<f8")
        cout=tuple((v-(-.2))/.1 for v in cv)
        need(struct.pack("<16d",*cout)==array(carry["readout_f64"])[0],"saved carry readout arithmetic")
        need(struct.pack("<16f",*cout)==array(carry["readout_f32"])[0],"carry F64 to F32 cast")
        need(carry["steps"]==4 and carry["actual_scalar_trajectory_count"]==1
             and carry["logical_paired_branches"]==8,"fixed zero-drive continuation")
        need(all(v==0 for v in array(carry["held_input"])[1]),"zero held input")
        comparisons["roots"].append({"context":c,**compare_f32(root["readout_f32"],root["historical_root"],root["comparison"])})
        need(len(old["rows"])==8 and old["actual_advance_calls"]==8,"eight legacy branches")
        for j,row in enumerate(old["rows"]):
            a,sign=j//2,(-1,1)[j%2]
            need((row["action"],row["innovation"],row["remaining_after_action"])==(a,sign,1),"legacy branch order")
            need(array(row["input_hidden_f32"],(16,),"<f4")[0]==array(root["readout_f32"])[0],"common F32 root")
            label="legacy_a%d_sign%s_f32"%(a,"minus" if sign==-1 else "plus")
            matrices[label].extend(array(row["output_hidden_f32"],(16,),"<f4")[0])
            comparisons["legacy"].append({"context":c,"action":a,"innovation":sign,
                **compare_f32(row["output_hidden_f32"],row["historical_child"],row["comparison"])})
    for name,words in matrices.items():
        need(bytes(words)==array(records["geometry/"+name+".json"]["matrix"],(8,16))[0],"geometry uses saved endpoints")
    index=records["PAIRED_INDEX.json"]
    expected=[{"context_index":c,"action":a,"innovation":s,"remaining_after_action":1,
      "root_record":"roots/context_%02d.json"%c,"legacy_record":"legacy/context_%02d.json"%c,
      "legacy_row":2*a+j,"carry_record":"carry/context_%02d.json"%c,
      "carry_is_shared_zero_drive_for_all_actions_and_innovations":True}
      for c in CONTEXTS for a in range(4) for j,s in enumerate((-1,1))]
    need(index["logical_pairs"]==expected,"complete64 pair mapping")
    summary=records["SUMMARY.json"]
    need(summary["completed"] is True and summary["contexts"]==list(CONTEXTS)
         and summary["retained_json_records"]==39,"producer completion")
    for section,key in (("roots","root_comparisons"),("legacy","legacy_comparisons")):
        computed=[{k:v for k,v in x.items() if k not in ("context","action","innovation")} for x in comparisons[section]]
        need(computed==summary[key],"summary word comparisons")
    need(summary["historical_root_words_all_equal"]==all(x["words_equal"] for x in comparisons["roots"]),"root equality")
    need(summary["historical_child_words_all_equal"]==all(x["words_equal"] for x in comparisons["legacy"]),"child equality")
    dump("INDEPENDENT_WORD_COMPARISONS.json",comparisons)
    return matrices,comparisons
def audit_geometry(records,groups):
    all_exact={};summaries={};all_pairs=[];f64_errors={}
    for name in groups:
        saved=records["geometry/"+name+".json"]
        need(saved["name"]==name and saved["context_order"]==list(CONTEXTS)
             and saved["semantic_quality_claimed"] is False,"geometry scope")
        _,values=array(saved["matrix"],(8,16))
        mean,gram,energy,pp=exact_geometry(values)
        all_exact[name]=(mean,gram,energy,pp)
        need(len(saved["pairs"])==28,"all28 saved pairs")
        errors={"mean":F(0),"gram":F(0),"energy":F(0),"pair_l1":F(0),"pair_l2_squared":F(0),"margin4":F(0)}
        exact=name.endswith("f32")
        if exact:
            need([fq(q) for q in saved["mean"]]==mean,"exact F32 mean")
            need([[fq(q) for q in row] for row in saved["augmented_gram"]]==gram,"exact F32 Gram")
            need(fq(saved["centered_energy_per_context"])==energy,"exact F32 energy")
        else:
            _,m=array(saved["mean"],(16,),"<f8");_,g=array(saved["augmented_gram"],(17,17),"<f8")
            errors["mean"]=max(numerical_discrepancy(x,y) for x,y in zip(m,mean))
            errors["gram"]=max(numerical_discrepancy(g[i*17+j],gram[i][j]) for i in range(17) for j in range(17))
            errors["energy"]=numerical_discrepancy(saved["centered_energy_per_context"],energy)
        for observation,(ci,cj,l1,l2sq) in zip(saved["pairs"],pp):
            need(observation["contexts"]==[ci,cj],"pair order")
            for key,q in (("l1",l1),("l2_squared",l2sq),("box4_pair_margin_necessary_upper",4*l1)):
                if exact:need(fq(observation[key])==q,"exact F32 pair arithmetic")
                else:
                    errkey={"l1":"pair_l1","l2_squared":"pair_l2_squared","box4_pair_margin_necessary_upper":"margin4"}[key]
                    errors[errkey]=max(errors[errkey],numerical_discrepancy(observation[key],q))
            all_pairs.append({"group":name,"contexts":[ci,cj],"l1":fp(l1),"l1_numeric":float(l1),
                "l2_squared":fp(l2sq),"l2_numeric":math.sqrt(float(l2sq)),
                "box4_ideal_affine_pair_margin_upper":fp(4*l1)})
        smallest=min(pp,key=lambda x:x[2]);largest=max(pp,key=lambda x:x[2])
        summaries[name]={"raw_matrix_sha256":saved["matrix"]["sha256"],
            "exact_energy_of_saved_words":fp(energy),"centered_energy_per_context":float(energy),
            "context_rms":math.sqrt(float(energy)),"minimum_l1":float(smallest[2]),
            "minimum_l1_contexts":list(smallest[:2]),"maximum_l1":float(largest[2]),
            "maximum_l1_contexts":list(largest[:2]),"pair_count":28}
        dump("geometry/"+name+".json",{"source_semantics":"exact rational geometry of saved binary words, no forward",
            "mean":[fp(x) for x in mean],"augmented_gram_XtX":[[fp(x) for x in row] for row in gram],
            "energy":fp(energy),"pairs":[x for x in all_pairs if x["group"]==name]})
        if not exact:f64_errors[name]={k:{"absolute_error":fp(v),"absolute_error_numeric":float(v)} for k,v in errors.items()}
    for name in groups:
        saved=records["geometry/"+name+".json"]
        energy=all_exact[name][2];rootname="root_f32" if name.endswith("f32") else "root_f64"
        rootenergy=all_exact[rootname][2];ratio=None if rootenergy==0 else energy/rootenergy
        need(saved["zero_root_energy"]==(rootenergy==0),"zero root energy flag")
        if ratio is None:need(saved["ratio_to_same_new_root_centered_energy"] is None,"zero root ratio")
        elif name.endswith("f32"):need(fq(saved["ratio_to_same_new_root_centered_energy"])==ratio,"exact root energy ratio")
        else:
            er=numerical_discrepancy(saved["ratio_to_same_new_root_centered_energy"],ratio)
            f64_errors[name]["root_energy_ratio"]={"absolute_error":fp(er),"absolute_error_numeric":float(er)}
        summaries[name].update(energy_ratio_to_new_root=None if ratio is None else float(ratio),
                              rms_ratio_to_new_root=None if ratio is None else math.sqrt(float(ratio)))
    contrasts=[]
    carry=all_exact["carry_f32"]
    root=all_exact["root_f32"]
    for a in range(4):
        for sign in ("minus","plus"):
            name="legacy_a%d_sign%s_f32"%(a,sign);old=all_exact[name]
            for cp,op,rp in zip(carry[3],old[3],root[3]):
                need(cp[:2]==op[:2]==rp[:2],"paired contrast alignment")
                contrasts.append({"legacy_group":name,"contexts":list(cp[:2]),
                  "root_l1":fp(rp[2]),"legacy_l1":fp(op[2]),"carry_l1":fp(cp[2]),
                  "legacy_over_root_l1":None if rp[2]==0 else fp(op[2]/rp[2]),
                  "carry_over_root_l1":None if rp[2]==0 else fp(cp[2]/rp[2]),
                  "carry_over_legacy_l1":None if op[2]==0 else fp(cp[2]/op[2])})
            ratio=None if old[2]==0 else carry[2]/old[2]
            summaries[name]["carry_to_legacy_energy_ratio"]=None if ratio is None else float(ratio)
            summaries[name]["carry_to_legacy_rms_ratio"]=None if ratio is None else math.sqrt(float(ratio))
    dump("ALL_336_GEOMETRY_PAIRS.json",all_pairs)
    dump("ALL_224_ACTION_STRATIFIED_CONTRASTS.json",contrasts)
    dump("F64_PRODUCER_REDUCTION_DIFFERENCES.json",{"scope":"Observed differences from exact saved-word arithmetic. No new producer tolerance or qualification claim.", "groups":f64_errors})
    from io import StringIO
    out=StringIO();writer=csv.writer(out)
    writer.writerow(("group","context_i","context_j","l1_numerator","l1_denominator","l1_numeric","l2_squared_numerator","l2_squared_denominator","l2_numeric"))
    for x in all_pairs:writer.writerow((x["group"],*x["contexts"],*x["l1"],x["l1_numeric"],*x["l2_squared"],x["l2_numeric"]))
    write("ALL_336_GEOMETRY_PAIRS.csv",out.getvalue().encode())
    return summaries,f64_errors
def main():
    OUT.mkdir(mode=0o700,parents=False,exist_ok=False)
    source=Path(__file__).read_bytes();write("READER.original.py",source)
    report={"schema":"saved-paired-geometry-independent-review-v1","passed":False,
        "post_result_reader":True,"model_or_producer_imported":False,"new_forward_or_training":False}
    try:
        records,groups,original=load_records()
        packed=[]
        for name,value in records.items():validate_arrays(value,name,packed)
        dump("RAW_ARRAY_IDENTITIES.json",packed)
        matrices,comparisons=bind_states(records)
        summaries,errors=audit_geometry(records,groups)
        summary=records["SUMMARY.json"]
        for key,value in (("legacy_advance_calls",64),("carry_scalar_trajectories",8),
                          ("foundation_encoder_calls",0),("media_head_policy_reward_ndu_calls",0),
                          ("new_parameters_or_rng_or_optimizer_calls",0)):
            need(summary[key]==value,"fixed measurement operation scope")
        scope={"distinct_training_contexts":8,"logical_branch_pairs":64,"independent_64_samples_claimed":False,
          "original_flow_was_not_updated_by_old_head_only_training":True,
          "comparison_to_trained_residual_RNN":False,"semantic_or_task_quality_improvement":False,
          "actual_heads_policy_and_labels_read":False,
          "affine_margin_bound_applies_only_to_ideal_untransformed_features":True,
          "innovation_tanh_or_head_separability_tested":False,
          "feedback_drive_effect_measured":False,
          "timing_not_a_fair_cached_speed_comparison":True,
          "F32_geometry_exact_rational_saved_words":True,
          "F64_geometry_independent_exact_saved_words_not_forward_error_proof":True}
        root_rows=comparisons["roots"];child_rows=comparisons["legacy"]
        report.update(scope=scope,archive=identity(original),raw_array_records=len(packed),
          source=identity(source),groups=summaries,all_geometry_pair_rows=336,action_stratified_pair_contrasts=224,
          root_comparisons={"equal_rows":sum(x["words_equal"] for x in root_rows),"rows":8,
             "differing_words":sum(len(x["differing_word_indices"]) for x in root_rows),
             "maximum_absolute_difference":max(x["max_absolute_difference"] for x in root_rows)},
          child_comparisons={"equal_rows":sum(x["words_equal"] for x in child_rows),"rows":64,
             "differing_words":sum(len(x["differing_word_indices"]) for x in child_rows),
             "maximum_absolute_difference":max(x["max_absolute_difference"] for x in child_rows)},
          plus_minus_words_equal_by_action={str(a):bytes(matrices["legacy_a%d_signminus_f32"%a])==bytes(matrices["legacy_a%d_signplus_f32"%a]) for a in range(4)},
          original_timing_scope_not_new_measurement=summary["timing"],
          F64_observed_reduction_errors=errors)
        need(ARCHIVE.read_bytes()==original,"original archive final identity")
        need(Path(__file__).read_bytes()==source,"reader source final identity")
        report["passed"]=True
    except BaseException:
        report["passed"]=False;report["failure"]=traceback.format_exc()
        dump("REVIEW.json",report)
        raise
    dump("REVIEW.json",report)
    namespace={str(p.relative_to(OUT)):identity(p.read_bytes()) for p in sorted(OUT.rglob("*")) if p.is_file()}
    dump("DERIVED_MANIFEST.json",namespace)
    target=OUT.with_suffix(".private.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():z.write(p,str(p.relative_to(OUT)))
    with target.open("rb") as f:os.fsync(f.fileno())
    with zipfile.ZipFile(target) as z:
        need(z.testzip() is None,"derived ZIP CRC")
        for name in z.namelist():need(z.read(name)==(OUT/name).read_bytes(),"derived ZIP full readback")
    print(json.dumps({"passed":True,"output":str(OUT),"review":identity((OUT/"REVIEW.json").read_bytes()),
      "archive":identity(target.read_bytes()),"root_comparisons":report["root_comparisons"],
      "child_comparisons":report["child_comparisons"],"groups":summaries},sort_keys=True))
if __name__=="__main__":main()
