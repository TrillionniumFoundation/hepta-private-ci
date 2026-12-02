"""Inspect every fixed released VLM edit and its actual BF16 replacement words."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import tarfile
import time
import traceback
import urllib.request

CPU0=time.process_time()
WALL0=time.monotonic()
import numpy as np
import weight_arithmetic as wa

ROOT=Path("/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-vlm-release-audit-20261202-v1")
REV="2fc06364715b967f1860aea9cf38778875588b17"
MODEL_URL="https://huggingface.co/Qwen/Qwen3.5-0.8B/resolve/"+REV+"/model.safetensors-00001-of-00001.safetensors"
FILE_SIZE=1746942600
PINS={
 "PUBLIC_METADATA.json":"00bb92abdea1382263dcd01338a85f00b8f79b8402dcae4a23917c50b2b5403b",
 "base_header_v1/RESULT.json":"f301df1d34c034ad655ef76c7a8f5bb0e7a88bec9eb64c96bfec299ae781d0cc",
 "base_header_v1/HEADER.bin":"b30e0e919db8a7d195d077a74673d1075e43bc55aece77656e075d95b5dcdf0d",
 "bundle_inventory_continue_v1/RESULT.json":"d7fe43e2ac7ab1ee2616b19b33c89b6a71c6a2f4e2dcc3da18724549e7a0e9d7",
 "last_bundle_retrieval_v1/RESULT.json":"f6c1f7c4d12b06aa91c807fa29c35aa0617f266037305a6f1365dac1ec94e737",
}


def check_budget():
    assert time.process_time()-CPU0<180,"CPU budget exhausted"
    assert time.monotonic()-WALL0<540,"wall budget exhausted"


def save(path,value):
    raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return {"path":str(path),"bytes":len(raw),"sha256":wa.sha(raw)}


def pin(path,digest,size=None):
    path=Path(path);before=path.lstat()
    assert path.is_file() and not path.is_symlink() and before.st_nlink==1
    with path.open("rb") as stream:raw=stream.read()
    after=path.lstat()
    assert (before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
    assert wa.sha(raw)==digest and (size is None or len(raw)==size),str(path)
    return raw


def json_pin(name):
    return json.loads(pin(ROOT/name,PINS[name]))


def main():
    os.umask(0o077)
    source=Path(__file__).resolve().parent
    seal_raw=(source/"SOURCE_SEAL.json").read_bytes();seal=json.loads(seal_raw)
    for name,info in seal["files"].items():pin(source/name,info["sha256"],info["bytes"])
    out=ROOT/"effective_words_v1";out.mkdir(mode=0o700,exist_ok=False)
    requests=[];results=[];archives=[];bases={};base_records={};status="INCOMPLETE";error=None
    try:
        meta=json_pin("PUBLIC_METADATA.json")
        header_record=json_pin("base_header_v1/RESULT.json")
        header_raw=pin(ROOT/"base_header_v1/HEADER.bin",PINS["base_header_v1/HEADER.bin"])
        header_size=struct.unpack("<Q",header_raw[:8])[0]
        assert header_size==59840 and len(header_raw)==8+header_size
        header=json.loads(header_raw[8:]);data_start=len(header_raw)
        prefix=json_pin("bundle_inventory_continue_v1/RESULT.json")
        bundles=[]
        for item in prefix["chunks"]:
            raw=pin(Path(item["path"]),item["sha256"],item["bytes"])
            bundles.extend(json.loads(raw))
            PINS[str(Path(item["path"]).relative_to(ROOT))]=item["sha256"]
        final=json_pin("last_bundle_retrieval_v1/RESULT.json")
        bundles=[final if x["path"]==final["path"] else x for x in bundles]
        assert len(bundles)==17 and len({x["path"] for x in bundles})==17
        assert all(x["status"] in ("HASH_BOUND_ARCHIVE_INSPECTED","LAST_RELEASED_BUNDLE_HASH_BOUND_AND_INSPECTED") for x in bundles)
        repository=next(x for x in meta["objects"] if x["repository"]=="Misraj/wsp_bundle")
        assert repository["revision"]=="03e292f73f128baadf5f59f89378303d6a7e7f23"
        expected_archives={x["path"]:x for x in repository["tree"] if x["type"]=="file" and x["path"].endswith(".tar.gz")}
        assert set(expected_archives)=={x["path"] for x in bundles}
        all_tensors={}
        for bundle in bundles:
            assert bundle["spec"]["model"]["path"]=="Qwen/Qwen3.5-0.8B"
            assert bundle["spec"]["model"]["revision"]==REV and bundle["spec"]["model"]["dtype"]=="bfloat16"
            for name,info in bundle["submission_manifest"].items():
                assert info["model_dtype"]=="torch.bfloat16" and info["shape"]==header[name]["shape"]
                assert header[name]["dtype"]=="BF16"
                expected=all_tensors.setdefault(name,info["base_sha256"])
                assert expected==info["base_sha256"]
        assert len(all_tensors)==5
        save(out/"INTENT.json",{"source_seal_sha256":wa.sha(seal_raw),"source_commit":seal["git_commit"],
            "bundles":17,"base_tensors":5,"new_model_forwards":0,"optimizer_steps":0,"network_parameters_modified":False,
            "baseline_file_sha256_verified":False,"per_tensor_sha256_required":True,"max_cpu_seconds":180,"max_wall_seconds":540,
            "minor_cap":64,"prime":wa.PRIME,"uses_model_outputs_or_labels":False})
        for ordinal,(name,expected) in enumerate(sorted(all_tensors.items())):
            check_budget()
            info=header[name];lo,hi=info["data_offsets"]
            assert hi-lo==math.prod(info["shape"])*2==7340032
            start,end=data_start+lo,data_start+hi-1
            record={"tensor":name,"range":[start,end],"bytes_received":0,"expected_sha256":expected}
            requests.append(record)
            req=urllib.request.Request(MODEL_URL,headers={"Range":f"bytes={start}-{end}","User-Agent":"Hepta-public-research/1"})
            begin=time.monotonic()
            path=out/f"BASE_{ordinal:02}.bf16"
            try:
                with urllib.request.urlopen(req,timeout=90) as response:
                    record.update(status=response.status,content_range=response.headers.get("Content-Range"))
                    assert response.status==206 and record["content_range"]==f"bytes {start}-{end}/{FILE_SIZE}"
                    chunks=[]
                    with path.open("xb") as f:
                        while True:
                            chunk=response.read(65536)
                            if not chunk:break
                            record["bytes_received"]+=len(chunk)
                            assert record["bytes_received"]<=hi-lo
                            chunks.append(chunk);f.write(chunk)
                        f.flush();os.fsync(f.fileno())
                    raw=b"".join(chunks)
                    assert len(raw)==hi-lo and wa.sha(raw)==expected
            finally:
                record["wall_seconds"]=time.monotonic()-begin
                if path.exists():
                    record["retained_file_bytes"]=path.stat().st_size
                    record["retained_file_sha256"]=wa.sha(path.read_bytes())
            array=np.frombuffer(raw,dtype="<u2").reshape(info["shape"])
            assert wa.finite_bf16(array)
            bases[name]=array;base_records[name]={"path":str(path),"bytes":len(raw),"sha256":expected,"shape":info["shape"]}
            record["sha256"]=expected
            save(out/f"BASE_{ordinal:02}.json",record)
        save(out/"BASE_INPUTS.json",base_records)
        tensor_ordinal=0
        for bundle in bundles:
            check_budget()
            expected=expected_archives[bundle["path"]]
            raw_archive=pin(bundle["local_path"],expected["lfs"]["oid"],expected["size"])
            archives.append({"path":bundle["local_path"],"bytes":len(raw_archive),"sha256":wa.sha(raw_archive)})
            del raw_archive
            bundle_result={"bundle":bundle["path"],"sha256":expected["lfs"]["oid"],"tensors":[],
                "declared_changed_entries":sum(x["changed_entries"] for x in bundle["submission_manifest"].values()),
                "run_info":bundle["run_info"],"protocol":bundle["spec"]["protocol"],"model_revision":REV}
            with tarfile.open(bundle["local_path"],"r:gz") as archive:
                members={x.name:x for x in archive.getmembers()}
                assert len(members)==len(archive.getmembers())
                for name,declared in sorted(bundle["submission_manifest"].items()):
                    check_budget()
                    member_name="submission/tensors/"+name+".safetensors"
                    member=members[member_name];assert member.isfile() and member.size<=64*1024**2
                    raw=archive.extractfile(member).read(member.size+1);assert len(raw)==member.size
                    expected_member=next(x for x in bundle["members"] if x["name"]==member_name)
                    assert wa.sha(raw)==expected_member["sha256"]
                    n=struct.unpack("<Q",raw[:8])[0];tensor_header=json.loads(raw[8:8+n])
                    count=math.prod(declared["shape"])
                    assert tensor_header=={name:{"data_offsets":[0,count*4],"dtype":"F32","shape":declared["shape"]}}
                    assert len(raw)==8+n+count*4
                    words=np.frombuffer(raw[8+n:],dtype="<u4").reshape(declared["shape"])
                    cast=wa.round_bf16(words);assert wa.finite_bf16(cast)
                    base=bases[name]
                    assert wa.sha(cast.tobytes())==declared["sha256"]
                    changed=wa.numeric_difference(base,cast,16)
                    actual=int(np.count_nonzero(changed));assert actual==declared["changed_entries"]
                    f32base=base.astype("<u4")<<16
                    published_changed=wa.numeric_difference(f32base,words,32)
                    rank,arrays=wa.rank_certificate(base,words,cast)
                    certificate_path=out/f"MINOR_{tensor_ordinal:02}.npz"
                    with certificate_path.open("xb") as f:np.savez_compressed(f,**arrays);f.flush();os.fsync(f.fileno())
                    norm=wa.exact_distance(base,cast)
                    result={"name":name,"shape":declared["shape"],"numel":count,
                        "base_bf16_sha256":base_records[name]["sha256"],"published_file_sha256":wa.sha(raw),
                        "effective_bf16_sha256":wa.sha(cast.tobytes()),"effective_hash_matches_published_manifest":True,
                        "declared_changed_entries":declared["changed_entries"],"actual_changed_numeric_entries":actual,
                        "actual_changed_words_including_signed_zero":int(np.count_nonzero(base!=cast)),
                        "published_F32_changed_numeric_entries":int(np.count_nonzero(published_changed)),
                        "published_F32_changes_erased_by_BF16":int(np.count_nonzero(published_changed&~changed)),
                        "active_rows":int(np.count_nonzero(changed.any(axis=1))),"active_columns":int(np.count_nonzero(changed.any(axis=0))),
                        "exact_norm":norm,"declared_relative_frobenius_rounded6":declared["rel_change_fro"],
                        "exact_norm_rounded6_matches_declared":round(norm["relative_frobenius_approx"],6)==declared["rel_change_fro"],
                        "rank_certificate":rank,"rank_certificate_path":str(certificate_path),
                        "rank_certificate_sha256":wa.sha(certificate_path.read_bytes()),"new_model_forwards":0}
                    save(out/f"TENSOR_{tensor_ordinal:02}.json",result)
                    tensor_ordinal+=1;bundle_result["tensors"].append(result)
            bundle_result["actual_changed_entries"]=sum(x["actual_changed_numeric_entries"] for x in bundle_result["tensors"])
            results.append(bundle_result)
        assert len(results)==17 and tensor_ordinal==15
        for name,digest in PINS.items():pin(ROOT/name,digest)
        for item in archives:pin(item["path"],item["sha256"],item["bytes"])
        for name,info in seal["files"].items():pin(source/name,info["sha256"],info["bytes"])
        assert (source/"SOURCE_SEAL.json").read_bytes()==seal_raw
        check_budget();status="ALL_RELEASED_EFFECTIVE_WEIGHT_HASHES_COUNTS_AND_EXACT_NORMS_AUDITED"
    except BaseException as e:
        error={"type":type(e).__name__,"message":str(e)[:1200],"traceback":traceback.format_exc()}
    result={"schema":"hepta.public-vlm-effective-weight-audit.v1","status":status,"error":error,
        "source_seal_sha256":wa.sha(seal_raw),"source_commit":seal["git_commit"],"requests":requests,
        "base_tensors":base_records,"bundles_completed":len(results),"bundles_required":17,"bundles":results,
        "cpu_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0,
        "new_model_forwards":0,"optimizer_steps":0,"whole_base_file_hash_verified":False,
        "quality_gain_claimed":False,"edit_rank_lower_bound_is_not_an_approximation_error_bound":True,
        "numpy_version":np.__version__,"python_version":sys.version}
    receipt=save(out/"RESULT.json",result)
    print(json.dumps({**receipt,"status":status,"error":None if error is None else error["message"],
        "bundles_completed":len(results),"cpu_seconds":result["cpu_seconds"],"wall_seconds":result["wall_seconds"]}),flush=True)
    return 0 if error is None else 1


if __name__=="__main__":sys.exit(main())
