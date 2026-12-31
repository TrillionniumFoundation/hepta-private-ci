"""Read saved arrays only: no repository import, trajectory, fitting, LP or suite."""
from collections import defaultdict
from fractions import Fraction as F
import gzip, hashlib, io, json, time, zipfile
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent
UP=ROOT/"upstream/tools/hcsn"
P2=UP/"task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip"
P3=UP/"task_margin_edit_20261230_r3/results/DEVELOPMENT_V1.zip"
S2="7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
S3="03080d3d096b081f8f79547ebce5b83a63d8d31b82f4b2170f96758f1cea0982"

def sha(b): return hashlib.sha256(b).hexdigest()
def sign(x): return 1 if x>0 else -1

def predictions(field,rows,rep):
    if field.shape!=(2,24) or field.dtype!=np.dtype("<f4") or not np.isfinite(field).all() or not np.array_equal(field[0],-field[1]):
        raise ValueError("Bad original F32 field")
    w=[[F.from_float(float(x)) for x in row] for row in field]
    c=[b-a for a,b in zip(*w)]
    u=F(1,2**53); gamma=51*u/(1-51*u); tiny=F(100,2**1074)
    out=[]; values=[]
    for r in rows:
        h=[F.from_float(x) for x in r["features"][rep]]
        val=sum((a*b for a,b in zip(h,c)),F(0))
        mag=sum(abs(h[j]*w[k][j]) for j in range(24) for k in (0,1))
        if abs(val)<=gamma*mag+tiny: raise ValueError("A stored sign is not certified")
        out.append(sign(val));values.append(val)
    return out,values

def stats(old,new,rows,indices):
    return dict(episodes=len(indices),
        correct=sum(new[i]==rows[i]["label"] for i in indices),
        changes=sum(old[i]!=new[i] for i in indices),
        repairs=sum(old[i]!=rows[i]["label"] and new[i]==rows[i]["label"] for i in indices),
        losses=sum(old[i]==rows[i]["label"] and new[i]!=rows[i]["label"] for i in indices))

def main():
    start=time.monotonic(); raw2=P2.read_bytes();raw3=P3.read_bytes()
    if sha(raw2)!=S2 or sha(raw3)!=S3: raise ValueError("Original ZIP identity")
    with zipfile.ZipFile(io.BytesIO(raw2)) as z2,zipfile.ZipFile(io.BytesIO(raw3)) as z3:
        r2=json.loads(z2.read("results/RESULTS.json"));r3=json.loads(z3.read("RESULTS.json"))
        selection=json.loads(z2.read("results/SELECTION.json"))
        wrapper=json.loads(z2.read("CLOUD_WRAPPER_RECEIPT.json"))
        records={s:[json.loads(l) for l in gzip.decompress(z2.read("results/"+s.upper()+"_EPISODES.jsonl.gz")).splitlines()] for s in ("train","calibration","heldout")}
        assert [len(v) for v in records.values()]==[384,384,1536]
        ids=[{r["row_id"] for r in v} for v in records.values()]
        assert [len(x) for x in ids]==[384,384,1536]
        assert all(not(ids[i]&ids[j]) for i in range(3) for j in range(i))
        paircounts={}
        for s,rows in records.items():
            grouped=defaultdict(list)
            for row in rows: grouped[(row["scenario"],row["seed"])].append(row)
            assert all(sorted(r["mirror"] for r in group)==[-1,1] for group in grouped.values())
            paircounts[s]=len(grouped)
        assert r3==json.loads((UP/"task_margin_edit_20261230_r3/results/DEVELOPMENT_V1.json").read_text())
        assert sha(z2.read("results/TRAIN_EPISODES.jsonl.gz"))==r3["training_record_sha256"]
        source3={}
        for n in ("development.py","guard.py","lp.py","test_margin.py"):
            b=z3.read("source/"+n)
            assert b==(UP/"task_margin_edit_20261230_r3"/n).read_bytes()
            source3[n]=sha(b)
        assert r2["source_sha256"]==wrapper["source_sha256"] and len(r2["source_sha256"])==25
        source25={}
        for n,want in r2["source_sha256"].items():
            p=ROOT/"upstream"/n
            if not p.is_file():p=Path("/home/agent/hepta-task-edit-zero-fit-16bc-b949/repo")/n
            assert sha(p.read_bytes())==want,n
            source25[n]={"sha256":want,"read_from":str(p)}
        b2=z2.read("results/FIELDS.npz");b3=z3.read("FIELDS.npz")
        assert sha(b2)==selection["field_archive_sha256"] and sha(b3)==r3["field_archive_sha256"]
        calout={};margin={}
        with np.load(io.BytesIO(b2),allow_pickle=False) as f2,np.load(io.BytesIO(b3),allow_pickle=False) as f3:
            assert len(f2.files)==11 and len(f3.files)==10
            assert json.loads(f2["metadata"].tobytes())["binding"]==selection["binding"]
            for rep in ("hcsn","ewma"):
                cal=records["calibration"];base=[sign(r["scores"][rep+"_fast"]) for r in cal];calout[rep]={}
                for name in ("p0","p1","p16","p256"):
                    pred,_=predictions(f2[rep+"_"+name],cal,rep);changes={}
                    for kind in ("static","markov","forced"):
                        ii=[i for i,r in enumerate(cal) if r["kind"]==kind]
                        changes[kind]=F(sum(pred[i]==cal[i]["label"] for i in ii)-sum(base[i]==cal[i]["label"] for i in ii),len(ii))
                    assert {k:float(v) for k,v in changes.items()}==selection[rep]["candidates"][name]["accuracy_changes"]
                    calout[rep][name]={k:str(v) for k,v in changes.items()}
                train=records["train"];fit=r3["fitted"][rep]
                assert f3[rep+"_prior"].tobytes()==f2[rep+"_prior"].tobytes()
                old,oldvalues=predictions(f3[rep+"_prior"],train,rep)
                h=np.asarray([r["features"][rep] for r in train],dtype="<f8")
                y=np.asarray([r["label"] for r in train],dtype="i1")
                assert sha(h.tobytes())==fit["training_feature_f64le_sha256"]
                assert sha(y.tobytes())==fit["training_labels_i8_sha256"]
                groups={k:[i for i,r in enumerate(train) if (r["kind"]=="static")==(k=="static")] for k in ("static","protected")}
                wrong=sorted({r["seed"] for i,r in enumerate(train) if r["kind"]=="static" and old[i]!=r["label"]})
                margin[rep]={"prior":{k:stats(old,old,train,ii) for k,ii in groups.items()},"first_four_wrong_static_pairs":wrong[:4],"wrong_static_pairs":len(wrong),"candidates":{}}
                for name in ("p0","p5","p25","p100"):
                    field=f3[rep+"_"+name];info=fit["candidates"][name]
                    assert sha(field.tobytes())==info["stored_field_sha256"]
                    pred,values=predictions(field,train,rep)
                    result={k:stats(old,pred,train,ii) for k,ii in groups.items()}
                    assert result["static"]["correct"]/128==info["training_static_accuracy"]
                    assert result["protected"]["correct"]/256==info["training_protected_label_accuracy"]
                    assert result["protected"]["changes"]==info["training_protected_prediction_changes"]
                    rms=[F.from_float(v) for v in fit["rms"]]
                    def coeff(w): return [F.from_float(float(w[1,j]))-F.from_float(float(w[0,j])) for j in range(24)]
                    c,c0=coeff(field),coeff(f3[rep+"_prior"])
                    metric=sum(abs(s*(a-b)) for s,a,b in zip(rms,c,c0))
                    ii=groups["static"]
                    hinge=sum((max(F(0),1-train[i]["label"]*values[i]) for i in ii),F(0))/len(ii)
                    result.update(exact_rms_l1=str(metric),rms_l1_rounded=float(metric),metric_within_four=metric<=4,
                        exact_stored_hinge_rounded=float(hinge),original_static_hinge=info["training_static_hinge"],
                        hinge_absolute_difference=abs(float(hinge)-info["training_static_hinge"]))
                    margin[rep]["candidates"][name]=result
        heldout={}
        for scenario,methods in r2["heldout"].items():
            rows=[r for r in records["heldout"] if r["scenario"]==scenario];heldout[scenario]={}
            for name,pub in methods.items():
                old=[sign(r["scores"][pub["comparison_baseline"]]) for r in rows];pred=[sign(r["scores"][name]) for r in rows]
                result=stats(old,pred,rows,range(len(rows)))
                assert all(result[k]==pub[k] for k in ("correct","repairs","losses"))
                heldout[scenario][name]=result
        core={k:sum(r["core_calls"] for r in records[s]) for s,k in (("train","training"),("calibration","calibration"),("heldout","heldout_and_erasures"))}
        core["cold_process"]=r2["core_calls"]["cold_process"];core["total"]=sum(core.values())
        assert core==r2["core_calls"]
    assert sha(P2.read_bytes())==S2 and sha(P3.read_bytes())==S3
    result=dict(schema="hepta.main-cfd-task-readonly-reconciliation.v1",
        source_commit="cfd765bee95f5beff7a4985ab5b9d11f890d0e39",archive_sha256={"r2":S2,"r3":S3},
        input_archives_unchanged=True,original_r2_protocol=r2["protocol_commit"],original_r2_execution=r2["execution_id"],
        original_r3_execution=r3["execution_id"],original25_source_pins=source25,r3_four_archived_sources_equal_main=source3,
        r3_compact_original_object_equal=True,split_rows={k:len(v) for k,v in records.items()},independent_pairs=paircounts,
        original_r2_core_calls=core,original_r3_development_lp_calls=r3["actual_lp_calls"],original_r3_mechanical_lp_calls=5,
        calibration_from_exact_saved_fields=calout,heldout_from_original_saved_scores=heldout,
        margin_training_from_exact_saved_fields=margin,all_examined_stored_signs_certified=True,
        reconciliation_seconds=time.monotonic()-start,review_numpy=np.__version__,
        new_core_calls=0,new_lp_calls=0,new_fitting_calls=0,heldout_reselection=False,
        scope="Stored data arithmetic only; no repository import, model trajectory, fit, solver, random sampling or suite.")
    p=ROOT/"READONLY_RECONCILIATION.json"
    with p.open("x") as f: json.dump(result,f,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps({"path":str(p),"sha256":sha(p.read_bytes()),"seconds":result["reconciliation_seconds"],"new_core_calls":0,"new_lp_calls":0}))
if __name__=="__main__":main()
