"""Bounded read-only inventory for the original tokenizer/input binding.
Standard library only. Emits schemas and digests, never private input text.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def shape(value, depth=2):
    if isinstance(value, dict):
        return {key: shape(item, depth-1) for key, item in value.items()} if depth else {"type": "dict", "keys": list(value)}
    if isinstance(value, list):
        return {"type": "list", "length": len(value), "first": shape(value[0], depth-1) if value and depth else None}
    return type(value).__name__


def run(args):
    hashes, sizes = {}, {}

    def read(path, role, expected=None, limit=2**20):
        path = Path(path)
        before = path.stat()
        if before.st_size > limit:
            raise ValueError("BOUNDED_READ_"+role)
        raw = path.read_bytes()
        after = path.stat()
        if (before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns):
            raise ValueError("STABLE_READ_"+role)
        if expected and sha(raw)!=expected:
            raise ValueError("PINNED_SHA_"+role)
        hashes[role],sizes[role]=sha(raw),len(raw)
        return raw

    cap=args.learning_root/"wsp-feature-capture-20261205-30796-v1/capture-v1"
    job=json.loads(read(cap/"ORIGINAL_JOB.json","original_job","22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7"))
    feature=json.loads(read(cap/"worker/FEATURES.json","features","a05a2d95e7f34f256c503294752fb96dfd943d5974cdb6d84b6452730dc50a1e"))
    worker=json.loads(read(cap/"worker/WORKER_RESULT.json","worker_result","801e5f910b9994c9c74635dd50df2184cfcf5c769b5d66f1adb0b5216c28446a"))
    capture=json.loads(read(cap/"RESULT.json","capture_result","d49688a622139b299a63b96c0eb60554199836cf8fa4a58d00e52665012c1a0c"))
    child=json.loads(read(Path(job["output_directory"])/"candidate.json","child_manifest","4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9"))
    data=json.loads(read(Path(job["dataset"]),"original_dataset",job["dataset_sha256"],64*2**20))
    base=Path(job["base_directory"])
    manifest=json.loads(read(base/"base-manifest.json","base_manifest","3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701"))
    tokenizer_files=[]
    for name,item in sorted(manifest["files"].items()):
        if name.startswith("tokenizer/"):
            path=base/name
            raw=read(path,"base_"+name,item["sha256"],64*2**20)
            tokenizer_files.append({"relative_name":name,"bytes":len(raw),"sha256":sha(raw),"size_matches_manifest":len(raw)==item["size"]})
    tokenizer_config=json.loads(read(base/"tokenizer/tokenizer_config.json","tokenizer_config",limit=2**20))
    runtime=Path(job["runtime_directory"])
    sources={}
    for name in ("learn/laya_cell/tokenizer.py","learn/laya_cell/dataset.py","learn/laya_cell/resident_price_input.py","learn/laya_cell/resident.py","learn/laya_cell/forward.py"):
        if (runtime/name).is_file():
            raw=read(runtime/name,"source_"+name,job["runtime_sha256"].get(name))
            sources[name]={"sha256":sha(raw),"in_original_job_runtime_pin":name in job["runtime_sha256"],"bytes":len(raw)}
    def files(directory):
        entries=list(directory.iterdir())
        if len(entries)>1024:
            return {"count":len(entries),"listing_omitted":True}
        return [{"name":p.name,"bytes":p.stat().st_size} for p in sorted(entries) if p.is_file() and p.suffix in (".json",".py",".jsonl")]
    receipt_fields={k:shape(v,2) for k,v in child.items() if any(s in k for s in ("forward","input","row","token","profile"))}
    result={"schema":"hepta.original-tokenizer-input-inventory.v1","status":"READ_ONLY_INVENTORY_COMPLETE",
            "hashes":hashes,"bytes":sizes,"executed_source_sha256":sha(Path(__file__).read_bytes()),
            "original_job_keys":list(job),"original_job_runtime_pin_keys":list(job["runtime_sha256"]),
            "price_input_profiles":{k:v for k,v in job.items() if "profile" in k},
            "child_relevant_schemas":receipt_fields,"dataset_schema":shape(data,1),
            "first_dataset_sample_schema":shape(data["samples"][0],2),
            "feature_top_keys":list(feature),"feature_row_schema":shape(feature["rows"][0],2),
            "worker_result_schema":shape(worker,2),"capture_result_schema":shape(capture,2),
            "tokenizer_files":tokenizer_files,"tokenizer_config_keys":list(tokenizer_config),
            "tokenizer_class":tokenizer_config.get("tokenizer_class"),
            "tokenizer_selector_keys_present":[k for k in ("auto_map","fast_tokenizer_files","tokenizer_file","tokenizer_object","vocab_file","merges_file","gguf_file","vocab","merges") if k in tokenizer_config],
            "runtime_sources":sources,"capture_metadata_files":files(cap),"worker_metadata_files":files(cap/"worker"),
            "raw_private_inputs_emitted":False,"tokenizer_executed":False,"encoder_loaded":False,"network_calls":0,
            "process_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
    with args.output.open("xb") as handle:handle.write(raw)
    sys.stdout.buffer.write(raw)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--learning-root",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    run(p.parse_args())
