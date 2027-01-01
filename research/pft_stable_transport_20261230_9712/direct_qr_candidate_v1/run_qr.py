"""One fixed numerical construction of the existing 76-column head edit."""
from __future__ import annotations
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time

PIN_INPUT = (86463, "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316")
PIN_CAPSULE = (42008, "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8")
PIN_REFERENCE = (1536, "3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7")
SEGMENTS = (
    ("teacher",0,6144,(12,128),"5c4183279a4df4f13f449d1e202399f5cbff43d64f18139329504d93ebacb4b0"),
    ("protect",6144,16384,(32,128),"669d88a76032fd23471b7ea5ed0054ca3cb741ec128b9808a25c91acb9916f5b"),
    ("parent",22528,1536,(3,128),"c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab"),
    ("new32",25624,16384,(32,128),"24f1ffcdce6daf99d3c94b57573291faffe6754e0b139f2f74e17e0838ed85a9"),
)
THREAD_ENV = ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def read_pin(path, pin):
    with open(path,"rb") as f:
        before = os.fstat(f.fileno())
        b = f.read(pin[0]+1)
        after = os.fstat(f.fileno())
    identity = lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if identity(before)!=identity(after) or len(b)!=pin[0] or sha(b)!=pin[1]:
        raise ValueError("fixed input identity mismatch: "+path.name)
    return b

def write_new(path, b):
    with open(path,"xb") as f:
        f.write(b); f.flush(); os.fsync(f.fileno())

def json_bytes(x):
    return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def main():
    t0,c0=time.perf_counter(),time.process_time()
    root=Path(__file__).resolve().parent
    out=Path(sys.argv[1]).resolve()
    if not out.is_dir() or any(out.iterdir()):
        raise ValueError("output must be the fresh empty child directory")
    report={"schema":"pft.joint76.direct-qr-observation.v1",
            "status":"started","scope":"One pivoted float64 QR and triangular solve; fixed cached features.",
            "model_calls":0,"old_solver_calls":0,"checkpoint_reads":0,
            "candidate_installed":False,"input_commit":"5bc7574808480b593d7b2584a34b828c21eee427",
            "errors":[],"counts":{key:0 for key in (
                "qr_attempted","qr_returned","qr_validated",
                "triangular_attempted","triangular_returned","triangular_validated",
                "delta_matmul_attempted","delta_matmul_returned","delta_matmul_validated",
                "residual_matmul_attempted","residual_matmul_returned","residual_matmul_validated",
                "f32_cast_attempted_words","f32_cast_returned_words","f32_cast_validated_words")}}
    counts=report["counts"]
    write_new(out/"INTENT.json",json_bytes(report))
    try:
        if sys.version_info[:3]!=(3,13,5):
            raise ValueError("fixed interpreter version mismatch")
        if any(os.environ.get(k)!="1" for k in THREAD_ENV):
            raise ValueError("single-thread numerical environment mismatch")
        raw=read_pin(root/"data/AFFINE_INPUT_V1.json",PIN_INPUT)
        obj=json.loads(raw)
        capsule=base64.b64decode(obj["capsule"]["data_base64"],validate=True)
        if (len(capsule),sha(capsule))!=PIN_CAPSULE:
            raise ValueError("capsule identity mismatch")
        if obj["head_row_ids"]!=[0,2502,4797]:
            raise ValueError("head order mismatch")
        reference=read_pin(root/"data/EXACT_JOINT_ROWS_F32_LE.private.bin",PIN_REFERENCE)
        segments={}
        for name,offset,size,shape,digest in SEGMENTS:
            b=capsule[offset:offset+size]
            if len(b)!=size or sha(b)!=digest:
                raise ValueError("segment identity mismatch: "+name)
            segments[name]=(b,shape)
        desired_hex=obj["wanted_delta_f64"]
        if type(desired_hex) is not list or len(desired_hex)!=12 or any(
                type(row) is not list or len(row)!=3 or any(type(x) is not str or len(x)>32
                for x in row) for row in desired_hex):
            raise ValueError("desired increment hex schema")
        desired=[[float.fromhex(x) for x in row] for row in desired_hex]
        if any(not math.isfinite(value) or value.hex()!=token
               for row,tokens in zip(desired,desired_hex) for value,token in zip(row,tokens)):
            raise ValueError("desired increment is not canonical finite F64 hex")
        report["inputs"]={"input":{"bytes":len(raw),"sha256":sha(raw)},
                          "capsule":{"bytes":len(capsule),"sha256":sha(capsule)},
                          "reference":{"bytes":len(reference),"sha256":sha(reference)}}
        ti,ci=time.perf_counter(),time.process_time()
        import numpy as np
        import scipy
        from scipy.linalg import qr, solve_triangular
        if np.__version__!="2.2.4" or scipy.__version__!="1.15.3":
            raise ValueError("fixed numerical library versions differ")
        report["import_cost"]={"wall_seconds":time.perf_counter()-ti,"cpu_seconds":time.process_time()-ci}
        arrays={name:np.frombuffer(b,dtype="<f4").reshape(shape).astype(np.float64)
                for name,(b,shape) in segments.items()}
        if any(not np.isfinite(a).all() for a in arrays.values()):
            raise ValueError("nonfinite input features")
        x=np.concatenate((arrays["protect"],arrays["teacher"],arrays["new32"]),axis=0).T.copy()
        b=np.zeros((3,76),dtype=np.float64)
        b[:,32:44]=np.asarray(desired,dtype=np.float64).T
        tc,cc=time.perf_counter(),time.process_time()
        counts["qr_attempted"]+=1
        q,r,piv=qr(x,mode="economic",pivoting=True,check_finite=True)
        counts["qr_returned"]+=1
        if q.shape!=(128,76) or r.shape!=(76,76) or sorted(piv.tolist())!=list(range(76)):
            raise ValueError("QR dimensions or permutation")
        if not np.isfinite(r).all() or np.any(np.diag(r)==0):
            raise ValueError("numeric triangular diagonal not invertible")
        counts["qr_validated"]+=1
        counts["triangular_attempted"]+=1
        u=solve_triangular(r.T,b[:,piv].T,lower=True,check_finite=True)
        counts["triangular_returned"]+=1
        if u.shape!=(76,3) or not np.isfinite(u).all():
            raise ValueError("invalid triangular solution")
        counts["triangular_validated"]+=1
        counts["delta_matmul_attempted"]+=1
        delta=(q@u).T
        counts["delta_matmul_returned"]+=1
        absolute=arrays["parent"]+delta
        if not np.isfinite(absolute).all():
            raise ValueError("nonfinite numerical candidate")
        counts["delta_matmul_validated"]+=1
        counts["f32_cast_attempted_words"]+=384
        candidate=absolute.astype("<f4").tobytes(order="C")
        counts["f32_cast_returned_words"]+=384
        if len(candidate)!=1536 or not np.isfinite(np.frombuffer(candidate,dtype="<f4")).all():
            raise ValueError("nonfinite or wrong candidate bytes")
        counts["f32_cast_validated_words"]+=384
        report["construction_cost"]={"wall_seconds":time.perf_counter()-tc,"cpu_seconds":time.process_time()-cc}
        write_new(out/"QR_ROWS_F64_LE.private.bin",absolute.astype("<f8").tobytes(order="C"))
        write_new(out/"QR_ROWS_F32_LE.private.bin",candidate)
        tr,cr=time.perf_counter(),time.process_time()
        differences=[i for i in range(384) if candidate[4*i:4*i+4]!=reference[4*i:4*i+4]]
        counts["residual_matmul_attempted"]+=1
        residual=delta@x-b
        counts["residual_matmul_returned"]+=1
        if residual.shape!=(3,76) or not np.isfinite(residual).all():
            raise ValueError("invalid floating residual")
        counts["residual_matmul_validated"]+=1
        raw_diagonal=np.abs(np.diag(r))
        equal=not differences
        report["observations"]={
            "q_shape":list(q.shape),"r_shape":list(r.shape),"pivot_order":piv.tolist(),
            "absolute_diagonal_min":float(raw_diagonal.min()),
            "absolute_diagonal_max":float(raw_diagonal.max()),
            "diagonal_ratio_is_not_condition_number":float(raw_diagonal.max()/raw_diagonal.min()),
            "floating_residual_max_abs":float(np.abs(residual).max()),
            "floating_half_energy":float(np.sum(delta*delta)/2),
            "f32_word_count":384,"different_f32_words_from_exact_rne_reference":len(differences),
            "different_word_indices":differences,"identical_to_exact_rne_reference":equal,
            "stored_contract_reuse_by_byte_identity":equal,
            "stored_contract_reference":"joint_schur_actual_v1/stored_f32_actual_v1r1/actual_local_v1/child/STORAGE_DIAGNOSTICS.private.json",
            "native_feasibility_verified":False,
            "full_parameter_rank_claim":False,
            "no_pivot_diagonal_rank_tolerance_used":True}
        report["comparison_cost"]={"wall_seconds":time.perf_counter()-tr,"cpu_seconds":time.process_time()-cr}
        report["counts"].update({"pivoted_economic_qr_calls":1,"triangular_solve_calls":1,
                          "delta_matmul_calls":1,"diagnostic_residual_matmul_calls":1,
                          "f32_cast_words":384,"cached_feature_f32_words":9728,
                          "parent_f32_words":384,"desired_f64_words":36,
                          "reference_f32_words_compared":384,
                          "separate_scalar_lapack_work_count":None})
        report["runtime"]={"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,
                           "thread_env":{k:os.environ[k] for k in THREAD_ENV},
                           "affinity":sorted(os.sched_getaffinity(0)),
                           "process_threads":[v.strip() for v in Path("/proc/self/status").read_text().splitlines() if v.startswith("Threads:")]}
        report["status"]="completed_equal_reference" if equal else "completed_different_reference"
    except BaseException as exc:
        report["status"]="failed"
        report["errors"].append({"type":type(exc).__name__,"message":str(exc)})
    report["entry_cutoff_cost"]={"wall_seconds":time.perf_counter()-t0,"cpu_seconds":time.process_time()-c0,
                                 "scope":"main entry to final serialization cutoff; outer receipt measures full child"}
    report["outputs"]=[]
    for name in ("QR_ROWS_F64_LE.private.bin","QR_ROWS_F32_LE.private.bin"):
        p=out/name
        if p.exists():
            data=p.read_bytes(); report["outputs"].append({"path":name,"bytes":len(data),"sha256":sha(data)})
    write_new(out/"RESULTS.json",json_bytes(report))
    print(json.dumps({"status":report["status"],"observations":report.get("observations"),"errors":report["errors"]},sort_keys=True,allow_nan=False))
    return 1 if report["status"]=="failed" else 0

if __name__=="__main__":
    raise SystemExit(main())

