"""Create a fit-only sparse full-vocabulary cache from the pinned parent."""
import os
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
import argparse,hashlib,importlib,json,math,resource,sys,time,traceback
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
from threadpoolctl import threadpool_limits,threadpool_info
FIRST_RESULT="efc7283fabdb0ab121cf1328c1a4c0c0f7a1f6a7ec790244d3f165b88406cd82"
PARENT_RAW="c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6"
FIT_HASH="6736c076f4118d962f46e909a4f07de3e4d257af6c2dbbec095d7cb662c0b7d7"
ANCHOR_HASH="955a68cb1daf01d943cd6a62e0d59b7a86a2e4f1188d23fc2bf2bda6301547bb"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):Path(p).write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
def lse(v):
    maximum=float(np.max(v))
    return maximum+math.log(math.fsum(map(float,np.exp(v-maximum))))
def main():
    p=argparse.ArgumentParser()
    for key in ("source-dir","first-run-dir","parent-head","output-dir"):p.add_argument("--"+key,required=True)
    a=p.parse_args();source=Path(a.source_dir).resolve();first=Path(a.first_run_dir).resolve();out=Path(a.output_dir)
    out.mkdir(parents=True,exist_ok=False);started=time.perf_counter();cpu=time.process_time()
    result={"schema":"hepta.fit-risk-cache.execution.v1","status":"running","started_utc":datetime.now(timezone.utc).isoformat(),
            "fits":0,"candidate_constructions":0,"head_calls":0,"source_sha256":sha(__file__),
            "protocol_sha256":sha(Path(__file__).parent/"PROTOCOL.json")}
    write(out/"STARTED.json",result);exit_code=1
    try:
        if sha(first/"result.json")!=FIRST_RESULT:raise ValueError("original result identity")
        original=json.loads((first/"result.json").read_text())
        if original["status"]!="completed_one_declared_candidate":raise ValueError("original status")
        if sha(source/"FROZEN_MANIFEST.json")!=original["frozen_manifest_sha256"]:raise ValueError("original manifest binding")
        frozen=json.loads((source/"FROZEN_MANIFEST.json").read_text())
        required={"constant_heat.py","head_io.py","vendor_root_heat_cell.py","PROTOCOL.json","input/FIT_OBSERVATIONS.npz","input/NULLSPACE.npz"}
        verified_source={}
        for item in frozen["files"]:
            if item["path"] not in required:continue
            f=source/item["path"]
            if f.stat().st_size!=item["bytes"] or sha(f)!=item["sha256"]:raise ValueError("source package identity")
            verified_source[item["path"]]=item["sha256"]
        if set(verified_source)!=required:raise ValueError("required source coverage")
        sys.path.insert(0,str(source));field=importlib.import_module("constant_heat");head_io=importlib.import_module("head_io")
        if Path(field.__file__).resolve()!=source/"constant_heat.py" or Path(head_io.__file__).resolve()!=source/"head_io.py":raise ValueError("import source path")
        if sha(source/"input/FIT_OBSERVATIONS.npz")!=FIT_HASH or sha(source/"input/NULLSPACE.npz")!=ANCHOR_HASH:raise ValueError("input bindings")
        with np.load(source/"input/FIT_OBSERVATIONS.npz",allow_pickle=False) as z:
            fit={k:z[k].copy() for k in ("hidden","labels","article_index","source_article_index","solution")}
        with np.load(source/"input/NULLSPACE.npz",allow_pickle=False) as z:
            protection=z["protection_hidden"].copy();edit=z["target_hidden"].copy()
        if fit["hidden"].shape!=(256,128) or protection.shape!=(32,128) or edit.shape!=(8,128):raise ValueError("fixed shapes")
        ids,counts=np.unique(fit["article_index"],return_counts=True)
        if not np.array_equal(ids,np.arange(128)) or not np.all(counts==2) or fit["source_article_index"].shape!=(128,):raise ValueError("article mapping")
        model,manifest=field.load_model(first/"saved_f64",original["saved_binding"])
        if sha(first/"saved_f64/MANIFEST.json")!=original["saved_f64_storage"]["manifest_sha256"] or len(model.columns)!=16:raise ValueError("original saved field")
        rhs_file=first/"RHS_000000.npy"
        if sha(rhs_file)!=original["rhs_blocks"][0]["sha256"]:raise ValueError("original RHS")
        rhs=np.load(rhs_file,allow_pickle=False)
        if rhs.shape!=(40,16) or np.count_nonzero(rhs[:32]):raise ValueError("protected original RHS")
        if sha(first/"ARTIFACTS.json")!="48a476953e337a7383520150162070ca6219946432543c7df676206d55f63fe8":raise ValueError("original artifact index")
        gram_file=first/"Gram.npy";artifacts=json.loads((first/"ARTIFACTS.json").read_text())
        gram_identity=next(q for q in artifacts["files"] if q["file"]=="Gram.npy")
        if sha(gram_file)!=gram_identity["sha256"]:raise ValueError("original Gram identity")
        gram=np.load(gram_file,allow_pickle=False)
        if gram.shape!=(40,40) or gram.dtype!=np.dtype("<f8"):raise ValueError("original Gram shape/dtype")
        parent=np.load(a.parent_head,mmap_mode="r",allow_pickle=False);parent_file_sha=sha(a.parent_head)
        if parent.shape!=(50304,128) or parent.dtype!=np.dtype("<f4") or parent_file_sha!=original["parent_load"]["file_sha256"] or head_io.raw_sha(parent)!=PARENT_RAW:raise ValueError("parent head identity")
        if np.__version__!=original["environment"]["numpy"]:raise ValueError("original NumPy version")
        columns=model.columns.copy();outside=np.ones(50304,bool);outside[columns]=False
        arrays={"active_columns":columns,"protected_hidden":protection,"edit_hidden":edit,"fit_hidden":fit["hidden"].astype("<f8"),
                "fit_labels":fit["labels"],"fit_article_index":fit["article_index"],"fit_source_article_index":fit["source_article_index"],
                "edit_target_ids":fit["solution"],"initial_D":rhs[32:].copy(),"variance":np.array([model.variance],dtype="<f8"),"anchor_gram":gram.copy()}
        fit_active=[];fit_out=[];fit_all=[];fit_label=[];edit_active=[];edit_target=[];rival_value=[];rival_id=[]
        streams={}
        with threadpool_limits(limits=1):
            result["threadpools"]=threadpool_info()
            if any(q["num_threads"]!=1 for q in result["threadpools"]):raise ValueError("single-thread configured profile")
            matrix=np.asarray(parent,dtype=np.float64)
            for panel,hidden,labels in (("old_fit",fit["hidden"],fit["labels"]),("target",edit,fit["solution"])):
                stream=hashlib.sha256()
                for offset in range(0,len(hidden),16):
                    if time.perf_counter()-started>180:raise TimeoutError("fit cache deadline")
                    x=np.asarray(hidden[offset:offset+16],dtype=np.float64);logits=x@matrix.T;result["head_calls"]+=1
                    stream.update(np.ascontiguousarray(logits).tobytes())
                    for j,row in enumerate(logits):
                        label=int(labels[offset+j])
                        if panel=="old_fit":
                            fit_active.append(row[columns].copy());fit_out.append(lse(row[outside]));fit_all.append(lse(row));fit_label.append(float(row[label]))
                        else:
                            edit_active.append(row[columns].copy());edit_target.append(float(row[label]))
                            mask=outside.copy();mask[label]=False;indices=np.flatnonzero(mask)
                            if not len(indices):raise ValueError("current profile requires inactive rivals")
                            best=int(indices[np.argmax(row[indices])]);rival_id.append(best);rival_value.append(float(row[best]))
                streams[panel]=stream.hexdigest()
                if streams[panel]!=original["replays"]["saved_f64"][panel]["streamed_logit_hashes"]["parent_logits"]:raise ValueError("parent endpoint stream differs")
        arrays.update(fit_parent_active_logits=np.asarray(fit_active),fit_parent_logsumexp_outside=np.asarray(fit_out),
                      fit_parent_logsumexp_all=np.asarray(fit_all),fit_parent_label_logits=np.asarray(fit_label),
                      edit_parent_active_logits=np.asarray(edit_active),edit_parent_target_logits=np.asarray(edit_target),
                      edit_outside_rival_max=np.asarray(rival_value),edit_outside_rival_id=np.asarray(rival_id,dtype="<i8"))
        if any(not np.isfinite(v).all() for v in arrays.values()):raise ValueError("finite cache")
        np.savez(out/"CACHE_ARRAYS.npz",**arrays)
        with np.load(out/"CACHE_ARRAYS.npz",allow_pickle=False) as z:
            if set(z.files)!=set(arrays) or any(not np.array_equal(z[k],v) or z[k].dtype!=v.dtype for k,v in arrays.items()):raise ValueError("saved cache readback")
        expected_streams={k:original["replays"]["saved_f64"][k]["streamed_logit_hashes"]["parent_logits"] for k in ("old_fit","target")}
        metadata={"schema":"hepta.fit-risk-cache.v1","parent_model_revision":"cf967c0a9a04383db6f7b1108d86b2962634b4ac",
                  "parent_f32_raw_sha256":PARENT_RAW,"parent_file_sha256":parent_file_sha,
                  "original_result_sha256":FIRST_RESULT,"original_protocol_sha256":original["protocol_sha256"],
                  "original_candidate_manifest_sha256":sha(first/"saved_f64/MANIFEST.json"),
                  "original_fit_npz_sha256":FIT_HASH,"original_anchor_npz_sha256":ANCHOR_HASH,
                  "original_gram_file_sha256":sha(gram_file),"original_rhs_file_sha256":sha(rhs_file),
                  "source_files_sha256":dict(verified_source,extract_cache=sha(__file__),cache_protocol=sha(Path(__file__).parent/"PROTOCOL.json")),
                  "numpy_version":np.__version__,"endpoint_dtype":"<f8","single_thread_profile":{"environment":1,"threadpools":result["threadpools"],"observed_blas_threads_known":bool(result["threadpools"])},
                  "fit_parent_full_stream_sha256":streams["old_fit"],"edit_parent_full_stream_sha256":streams["target"],
                  "expected_first_run_parent_stream_hashes":expected_streams,
                  "array_records":{k:{"shape":list(v.shape),"dtype":v.dtype.str,"raw_sha256":hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest()} for k,v in arrays.items()},
                  "cache_npz_sha256":sha(out/"CACHE_ARRAYS.npz"),"cache_input_bytes":(out/"CACHE_ARRAYS.npz").stat().st_size,
                  "cache_input_bytes_scope":"CACHE_ARRAYS.npz only; metadata, solver source and complete job envelope accounted separately",
                  "cache_extraction_wall_seconds":time.perf_counter()-started,"cache_extraction_cpu_seconds":time.process_time()-cpu,
                  "no_diagnostic_access":True,"no_diagnostic_access_scope":"No diagnostic hidden, labels or per-row files decoded or run; original immutable result is read for pinned identity, source and fit/target expected hashes only",
                  "fits":0,"head_calls":result["head_calls"],
                  "fit_parent_mean_nll":math.fsum(float(z-y) for z,y in zip(fit_all,fit_label))/256,
                  "fit_role":"previous old_fit becomes training/selection data; not held out",
                  "source_article_mapping":"fit_source_article_index has128 original IDs; row source ID is fit_source_article_index[fit_article_index]",
                  "scope":"Full 50304-column parent normalization, active raw logits and inactive logsumexp; no local renormalization"}
        write(out/"CACHE_METADATA.json",metadata)
        if sha(a.parent_head)!=parent_file_sha:raise ValueError("parent file changed")
        for item in manifest["files"]:
            if sha(first/"saved_f64"/item["file"])!=item["sha256"]:raise ValueError("first candidate changed")
        for f,expected in ((source/"input/FIT_OBSERVATIONS.npz",FIT_HASH),(source/"input/NULLSPACE.npz",ANCHOR_HASH)):
            if sha(f)!=expected:raise ValueError("inputs changed")
        result.update(status="completed_one_fit_only_cache",cache_sha256=sha(out/"CACHE_ARRAYS.npz"),metadata_sha256=sha(out/"CACHE_METADATA.json"),
                      cache_bytes=(out/"CACHE_ARRAYS.npz").stat().st_size,diagnostic128_forward_calls=0,parent_streamed_hashes=streams)
        exit_code=0
    except Exception as exc:
        result.update(status="failed_preserved",exception={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    finally:
        result.update(completed_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu,peak_rss_linux_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(out/"result.json",result);print(json.dumps(result))
    return exit_code
if __name__=="__main__":sys.exit(main())
