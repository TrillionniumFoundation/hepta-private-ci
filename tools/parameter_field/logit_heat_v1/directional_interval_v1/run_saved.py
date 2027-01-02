"""Replay one saved F64 panel, verify endpoint identities, bound its NLL slope."""
import os
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k]="1"
import argparse,hashlib,importlib,json,resource,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info,threadpool_limits
import core

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path,data):
    Path(path).write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def main():
    p=argparse.ArgumentParser()
    for name in ("source-dir","run-dir","parent-head","output-dir","expected-result-sha256"):p.add_argument("--"+name,required=True)
    a=p.parse_args();source=Path(a.source_dir).resolve();run=Path(a.run_dir).resolve();out=Path(a.output_dir)
    out.mkdir(parents=True,exist_ok=False)
    protocol_path=Path(__file__).parent/"PROTOCOL.json"
    started=time.perf_counter()
    report={"schema":"hepta.pythia-fixed-direction.interval-result.v1","started_utc":datetime.now(timezone.utc).isoformat(),
            "protocol_sha256":sha(protocol_path),"fits":0,"candidate_constructions":0,"head_calls":0,"status":"running",
            "source_sha256":{f:sha(Path(__file__).parent/f) for f in ("core.py","run_saved.py","PROTOCOL.json")}}
    write(out/"STARTED.json",report)
    exit_code=1
    try:
        if sha(run/"result.json")!=a.expected_result_sha256:raise ValueError("first-result identity")
        original=json.loads((run/"result.json").read_text())
        if original["status"]!="completed_one_declared_candidate":raise ValueError("completed parent result required")
        manifest=json.loads((source/"FROZEN_MANIFEST.json").read_text())
        for item in manifest["files"]:
            f=source/item["path"]
            if f.stat().st_size!=item["bytes"] or sha(f)!=item["sha256"]:raise ValueError("frozen candidate source")
        if sha(source/"FROZEN_MANIFEST.json")!=original["frozen_manifest_sha256"]:raise ValueError("frozen manifest binding")
        sys.path.insert(0,str(source));field=importlib.import_module("constant_heat");head_io=importlib.import_module("head_io")
        if Path(field.__file__).resolve()!=source/"constant_heat.py" or Path(head_io.__file__).resolve()!=source/"head_io.py":raise ValueError("actual source import")
        input_path=source/"input/OBSERVED_INPUTS.npz"
        if sha(input_path)!="fc093b4fbbe164edde474c7959c3a604335ce5c40bcffd9e31885f0fe89ae214":raise ValueError("old panel identity")
        with np.load(input_path,allow_pickle=False) as f:
            hidden=f["hidden"];labels=f["labels"]
        if hidden.shape!=(128,128) or labels.shape!=(128,):raise ValueError("fixed diagnostic panel")
        model,model_manifest=field.load_model(run/"saved_f64",original["saved_binding"])
        model_manifest_sha=sha(run/"saved_f64/MANIFEST.json")
        if model_manifest_sha!=original["saved_f64_storage"]["manifest_sha256"] or len(model.columns)!=16:raise ValueError("first saved model identity")
        parent=np.load(a.parent_head,mmap_mode="r",allow_pickle=False)
        if parent.shape!=(50304,128) or parent.dtype!=np.dtype("<f4"):raise ValueError("parent tensor shape/dtype")
        parent_file_sha=sha(a.parent_head)
        if parent_file_sha!=original["parent_load"]["file_sha256"] or head_io.raw_sha(parent)!="c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6":raise ValueError("parent tensor identity")
        if np.__version__!=original["environment"]["numpy"]:raise ValueError("original NumPy version required")
        report["numpy"]=np.__version__;report["parent_file_sha256"]=parent_file_sha
        expected=original["replays"]["saved_f64"]["old_diagnostic"]["streamed_logit_hashes"]
        hashes={k:hashlib.sha256() for k in expected};rows=[]
        with threadpool_limits(limits=1):
            report["threadpools"]=threadpool_info()
            if any(x["num_threads"]!=1 for x in report["threadpools"]):raise ValueError("one-thread configured profile")
            matrix=np.asarray(parent,dtype=np.float64)
            for offset in range(0,128,16):
                if time.perf_counter()-started>180:raise TimeoutError("fixed diagnostic deadline")
                x=np.asarray(hidden[offset:offset+16],dtype=np.float64)
                before=x@matrix.T;report["head_calls"]+=1
                delta,_=model.evaluate(x,np.float64);after=before.copy();after[:,model.columns]+=delta
                for key,array in (("parent_logits",before),("candidate_logits",after),("raw_sparse_residual",delta)):
                    hashes[key].update(np.ascontiguousarray(array).tobytes())
                for i in range(len(x)):rows.append(core.row_direction(before[i],after[i],model.columns,int(labels[offset+i])))
        actual={k:v.hexdigest() for k,v in hashes.items()}
        report["streamed_logit_hashes"]=actual;report["expected_streamed_logit_hashes"]=expected
        report["endpoint_hashes_match"]=actual==expected
        if not report["endpoint_hashes_match"]:raise ValueError("read-only replay endpoints differ from first result")
        report["interval"]=core.summarize(rows)
        report["first_reported_binary64_direction"]=original["replays"]["saved_f64"]["old_diagnostic"]["mean_nll_directional_derivative_at_zero"]
        if sha(a.parent_head)!=parent_file_sha or sha(run/"saved_f64/MANIFEST.json")!=model_manifest_sha:raise ValueError("read-only identity changed")
        for item in manifest["files"]:
            if sha(source/item["path"])!=item["sha256"]:raise ValueError("frozen source/input changed")
        for item in model_manifest["files"]:
            if sha(run/"saved_f64"/item["file"])!=item["sha256"]:raise ValueError("saved candidate changed")
        report["scope"]="Exact binary64 endpoint vectors, real softmax and real positive scaling of their logit difference; no claim about re-rounded weight scaling, unseen data, or another editing direction."
        report["conclusion"]="Every strictly positive real logit scaling increases this panel's mean NLL" if report["interval"]["strictly_positive_proved"] else "Fixed interval did not prove strictly positive mean slope; no automatic refinement"
        report["status"]="completed_one_readonly_interval_pass";exit_code=0
    except Exception as exc:
        report["status"]="failed_preserved";report["exception"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        report["completed_utc"]=datetime.now(timezone.utc).isoformat()
        report["wall_seconds"]=time.perf_counter()-started
        report["peak_rss_linux_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["exp_cache"]=core.exp_negative_grid.cache_info()._asdict()
        write(out/"result.json",report);print(json.dumps({"status":report["status"],"result":str(out/"result.json"),"sha256":sha(out/"result.json"),"wall_seconds":report["wall_seconds"],"head_calls":report["head_calls"]}))
    return exit_code

if __name__=="__main__":sys.exit(main())
