"""Inspect only known pinned capture receipts for historical encoded references."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def sha(raw):return hashlib.sha256(raw).hexdigest()


def run(args):
    cap=args.learning_root/"wsp-feature-capture-20261205-30796-v1/capture-v1"
    job=json.loads((cap/"ORIGINAL_JOB.json").read_text())
    sources={"job":cap/"ORIGINAL_JOB.json","capture":cap/"RESULT.json","worker":cap/"worker/WORKER_RESULT.json",
             "features":cap/"worker/FEATURES.json","child":Path(job["output_directory"])/"candidate.json"}
    expected={"job":"22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7",
              "capture":"d49688a622139b299a63b96c0eb60554199836cf8fa4a58d00e52665012c1a0c",
              "worker":"801e5f910b9994c9c74635dd50df2184cfcf5c769b5d66f1adb0b5216c28446a",
              "features":"a05a2d95e7f34f256c503294752fb96dfd943d5974cdb6d84b6452730dc50a1e",
              "child":"4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9"}
    objects={}
    for key,path in sources.items():
        raw=path.read_bytes()
        if len(raw)>2**20 or sha(raw)!=expected[key]:raise ValueError("BOUND_OR_PIN_"+key)
        objects[key]=json.loads(raw)
    names={"input_ids","marker_pos","position_ids","option_ids","token_ids","input_tensor_sha256","batch_sha256",
           "tokenized_sha256","encoded_input_sha256","sequence_sha256","marker_positions","option_order","choice_order"}
    hits=[]
    def walk(value,path):
        if isinstance(value,dict):
            for key,item in value.items():
                if key in names:hits.append({"field_path":path+"."+key,"type":type(item).__name__,"length":len(item) if isinstance(item,(dict,list)) else None})
                walk(item,path+"."+key)
        elif isinstance(value,list):
            for i,item in enumerate(value):
                if isinstance(item,(dict,list)):walk(item,path+"["+str(i)+"]")
    for key,obj in objects.items():walk(obj,key)
    unique={}
    for key in ("capture","worker"):
        for item in objects[key]["unchanged_inputs"]:
            unique[(item["path"],item["sha256"])]=item
    tensors=[];py_sources=[];tokenizer_refs=[]
    for (pathname,digest),item in unique.items():
        path=Path(pathname);name=path.name.lower()
        small={"filename":path.name,"sha256":digest,"bytes":item["bytes"]}
        if any(token in name for token in ("input_ids","marker_pos","token_ids","encoded","tokenized","batch")):
            tensors.append(small)
        if path.suffix==".py" and any(token in name for token in ("capture","feature","worker")):
            raw=path.read_bytes()
            small["current_bytes_match_pin"]=sha(raw)==digest and len(raw)==item["bytes"]
            small["source_mentions"]=[token for token in ("encode_rows","input_ids","marker_pos","marker_mask","build_sequence") if token.encode() in raw]
            py_sources.append(small)
        if "tokenizer" in name or "tokenizers" in name:tokenizer_refs.append(small)
    parent_inventory=[]
    for path in sorted(cap.parent.iterdir()):
        if path.is_file() and path.suffix in (".py",".json"):
            parent_inventory.append({"filename":path.name,"bytes":path.stat().st_size,"kind":"file"})
        elif path.is_dir():parent_inventory.append({"filename":path.name,"kind":"directory"})
    result={"schema":"hepta.historical-encoded-reference-inventory.v1","status":"READ_ONLY_REFERENCE_SEARCH_COMPLETE",
            "searched_known_json_sha256":expected,"exact_encoded_or_order_fields":hits,
            "distinct_unchanged_input_references":len(unique),"historical_encoded_filename_candidates":tensors,
            "pinned_capture_python_sources":py_sources,"tokenizer_file_references":tokenizer_refs,
            "known_capture_parent_shallow_inventory":parent_inventory,"executed_source_sha256":sha(Path(__file__).read_bytes()),
            "raw_private_text_or_tensor_contents_emitted":False,"tokenizer_executed":False,"encoder_loaded":False,"network_calls":0}
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
    with args.output.open("xb") as handle:handle.write(raw)
    sys.stdout.buffer.write(raw)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--learning-root",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    run(p.parse_args())
