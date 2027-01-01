"""Pinned original-input tokenizer/options replay, without model execution.
Historical token/marker bytes were not saved; no retrospective byte-match claim.
"""
import argparse
import ast
from collections import Counter
from contextvars import ContextVar
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import socket
import struct
import sys
import threading
import time
from typing import Dict, List, Optional, Union


def need(value, code):
    if not value:raise ValueError(code)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def memory():
    result={}
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            p=Path("/sys/fs/cgroup")/line[3:].lstrip("/")
            for key in ("memory.max","memory.peak","memory.events"):result[key]=(p/key).read_text().strip()
    return result


def run(args):
    start,cpu_start=time.perf_counter(),time.process_time()
    args.output.mkdir(parents=True,exist_ok=False)
    declared=args.protocol.read_bytes()
    need(sha(declared)==args.protocol_sha256,"DECLARED_PROTOCOL_SHA")
    protocol=json.loads(declared)
    need(sha(Path(__file__).read_bytes())==protocol["source_sha256"],"EXECUTED_SOURCE_SHA")
    need(memory().get("memory.max")==str(protocol["memory_limit_bytes"]),"DECLARED_MEMORY_CGROUP")
    for key,value in protocol["required_environment"].items():need(os.environ.get(key)==value,"REQUIRED_ENV_"+key)
    network_attempts=[]
    weight_open_attempts=[]
    def deny_model_weight_open(event, arguments):
        if event=="open" and arguments and isinstance(arguments[0],(str,bytes)):
            name=Path(os.fsdecode(arguments[0])).name
            if Path(name).suffix in (".safetensors",".pt",".pth") or name in ("pytorch_model.bin","tf_model.h5","flax_model.msgpack"):
                weight_open_attempts.append("BLOCKED_MODEL_WEIGHT_OPEN")
                raise RuntimeError("MODEL_WEIGHT_OPEN_FORBIDDEN_IN_TOKENIZER_REPLAY")
    sys.addaudithook(deny_model_weight_open)
    def deny_network(*_args,**_kwargs):
        network_attempts.append("BLOCKED_CONNECT_OR_DNS_ATTEMPT")
        raise RuntimeError("NETWORK_FORBIDDEN_IN_TOKENIZER_REPLAY")
    socket.socket.connect=deny_network
    socket.socket.connect_ex=deny_network
    socket.create_connection=deny_network
    socket.getaddrinfo=deny_network
    hashes={"protocol":sha(declared),"executed_source":sha(Path(__file__).read_bytes())}
    files={}
    def read(path,role,expected,maximum=2**20):
        path=Path(path);before=path.stat()
        need(before.st_size<=maximum,"BOUNDED_READ_"+role)
        raw=path.read_bytes();after=path.stat()
        need((before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns),"STABLE_READ_"+role)
        need(sha(raw)==expected,"PINNED_SHA_"+role)
        hashes[role]=sha(raw);files[path]=sha(raw)
        return raw
    pins=protocol["pins"]
    root=args.learning_root;cap=root/"wsp-feature-capture-20261205-30796-v1/capture-v1";worker=cap/"worker"
    job=json.loads(read(cap/"ORIGINAL_JOB.json","original_job",pins["original_job"]))
    feature=json.loads(read(worker/"FEATURES.json","features",pins["features"]))
    cpu_inputs=json.loads(read(root/"wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json","cpu_inputs",pins["cpu_inputs"]))
    candidate=json.loads(read(Path(job["output_directory"])/"candidate.json","child_manifest",pins["child_manifest"]))
    dataset=json.loads(read(Path(job["dataset"]),"original_dataset",pins["original_dataset"],64*2**20))
    base=Path(job["base_directory"])
    manifest=json.loads(read(base/"base-manifest.json","base_manifest",pins["base_manifest"]))
    expected_tokenizer_names={Path(name).name for name in manifest["files"] if name.startswith("tokenizer/")}
    need({p.name for p in (base/"tokenizer").iterdir() if p.is_file()}==expected_tokenizer_names,"NO_UNPINNED_TOKENIZER_FILES")
    for name,item in manifest["files"].items():
        if name.startswith("tokenizer/"):
            raw=read(base/name,"base_"+name,item["sha256"],64*2**20)
            need(len(raw)==item["size"],"TOKENIZER_MANIFEST_SIZE")
            del raw
    runtime=Path(job["runtime_directory"])
    need(job["profile"]["max_len"]==candidate["profile"]["max_len"]==1024,"ORIGINAL_MAX_LENGTH_PROFILE")
    for name in protocol["runtime_modules_before_import"]:
        need(name in job["runtime_sha256"],"ORIGINAL_RUNTIME_MODULE_PIN_REQUIRED")
        read(runtime/name,"runtime_"+name,job["runtime_sha256"][name])
    instrumentation=cap.parent/"program-v1/feature_instrumentation.py"
    inst=read(instrumentation,"original_capture_instrumentation",pins["original_capture_instrumentation"])
    need(b'price_input_profile="LEGACY_RAW_CAUSAL_QUOTES_V1"' in inst,"ORIGINAL_CAPTURE_RAW_PROFILE")
    sys.path.insert(0,str(runtime/"learn"))
    ds=importlib.import_module("laya_cell.dataset")
    pi=importlib.import_module("laya_cell.resident_price_input")
    ra=importlib.import_module("laya_cell.resident_row_accounting")
    loader=importlib.import_module("laya_cell.tokenizer")
    need("torch" not in sys.modules,"NO_TORCH_BEFORE_TOKENIZER")
    versions={name:importlib.metadata.version(name) for name in ("transformers","tokenizers")}
    need(versions==protocol["expected_library_versions"],"EXISTING_TOKENIZER_LIBRARY_VERSIONS")
    common_paths=list(Path(sys.prefix).glob("lib/python*/site-packages/laya/common.py"))
    need(len(common_paths)==1,"ONE_INSTALLED_COMMON_SOURCE")
    common_raw=read(common_paths[0],"installed_common",pins["installed_common"])
    blob=hashlib.sha1(b"blob "+str(len(common_raw)).encode()+b"\0"+common_raw).hexdigest()
    need(blob==protocol["installed_common_git_blob"],"ORIGINAL_LAYA_CODE_BLOB")
    function_names=set(protocol["pure_common_functions"])
    assignment_names={"_DEFAULT_NOUL_LABELS","_TOKENIZE_LOCK","_QUESTION_TOKEN_CACHE"}
    nodes=[];found_functions=set();found_assignments=set()
    for node in ast.parse(common_raw.decode()).body:
        if isinstance(node,ast.FunctionDef) and node.name in function_names:
            nodes.append(node);found_functions.add(node.name)
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in assignment_names:
            nodes.append(node);found_assignments.add(node.targets[0].id)
    need(found_functions==function_names and found_assignments==assignment_names,"EXACT_PURE_SEQUENCE_AST_SUBSET")
    namespace={"json":json,"threading":threading,"ContextVar":ContextVar,"Dict":Dict,"List":List,"Optional":Optional,"Union":Union}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),"<pinned-pure-sequence-functions>","exec"),namespace)
    hashes["executed_common_subset_AST"]=sha(ast.dump(ast.Module(body=nodes,type_ignores=[]),include_attributes=False).encode())
    tokenizer=loader.load_local_tokenizer(base/"tokenizer")
    torch_dependency=sys.modules.get("torch")
    need(torch_dependency is None or not torch_dependency.cuda.is_initialized(),"GPU_INITIALIZATION_FORBIDDEN")
    need(tokenizer.is_fast and type(tokenizer).__name__=="TokenizersBackend","ORIGINAL_FAST_TOKENIZER_CLASS")
    need(all(isinstance(getattr(tokenizer,key),int) for key in ("mask_token_id","cls_token_id","sep_token_id","pad_token_id")),"ORIGINAL_SPECIAL_TOKEN_IDS")
    source_rows,exclusions=ds.rows_for_training(dataset,job["window"])
    by_id={ra.row_id(row):row for row in source_rows}
    need(len(by_id)==len(source_rows),"UNIQUE_REGENERATED_TRAINING_ROW_IDS")
    measured=candidate["row_accounting"]["measurement_row_ids"]
    need(len(measured)==32 and measured==[r["training_row_id"] for r in feature["rows"]],"ORIGINAL_CAPTURE_ROW_ORDER")
    profile=pi.for_candidate(candidate)
    need(profile==candidate["parent_price_input_profile"]=="LEGACY_RAW_CAUSAL_QUOTES_V1","ORIGINAL_PARENT_CHILD_RAW_PROFILE")
    receipts=candidate["final_price_raw_forward_receipts"]
    need(len(receipts)==len(cpu_inputs["targets"])==32,"ORIGINAL_LABEL_RECEIPT_COUNT")
    records=[];labels=Counter();predictions=Counter();options_public=None
    for i,(row_id,receipt,cache,target) in enumerate(zip(measured,receipts,feature["rows"],cpu_inputs["targets"])):
        need(row_id in by_id,"ORIGINAL_ROW_AVAILABLE")
        row=by_id[row_id]
        need(row["horizon_sec"]==300 and row_id==receipt["training_row_id"]==target["training_row_id"],"SAME_ORIGINAL_300S_ROW")
        need(row["target_class"]==receipt["target_class"]==target["target_class"],"SAME_ORIGINAL_TARGET_CLASS")
        state=pi.model_state(row["state"],profile)
        need(sha(canonical(state))==receipt["price_input_id"]==cache["price_input_id"]==target["price_input_id"],"ORIGINAL_PRICE_INPUT_IDENTITY")
        q=row["question"]
        need(list(q["crit"])==[str(k) for k in range(7)] and tuple(q["crit"].values())==ds.BIN_TEXT,"CLASS_INDEX_TO_RETURN_BIN")
        options=namespace["render_options"](q)
        need(options==[str(k)+": "+ds.BIN_TEXT[k] for k in range(7)],"EXACT_RENDERED_OPTION_ORDER")
        if options_public is None:options_public=options
        ids,markers,stats,truncation=namespace["build_sequence"](tokenizer,state,q,max_len=1024,head_max_len=256,return_stats=True,return_truncation_stats=True)
        head,head_markers,head_stats=namespace["build_head"](tokenizer,q,head_max_len=256)
        full_options=[namespace["encode_text"](tokenizer," "+opt.replace(tokenizer.mask_token," "),add_special_tokens=False)["input_ids"] for opt in options]
        spans=[head[pos+1:(head_markers[k+1] if k+1<len(head_markers) else len(head)-1)] for k,pos in enumerate(head_markers)]
        full_instruction=namespace["encode_text"](tokenizer,q["t"]+" question: "+str(q["ins"]).replace(tokenizer.mask_token," "),add_special_tokens=False)["input_ids"]
        option_spans_match=len(spans)==7 and spans==full_options
        instruction_untruncated=bool(head_markers) and head[1:head_markers[0]-1]==full_instruction
        marker_ok=len(markers)==7 and markers==sorted(set(markers)) and all(0<=pos<len(ids) and ids[pos]==tokenizer.mask_token_id for pos in markers)
        mask_entry=cache["marker_mask"]
        mask=read(worker/Path(mask_entry["path"]).name,"capture_mask_%02d"%i,mask_entry["sha256"],64)
        captured_mask_matches=mask_entry["shape"]==[1,7] and mask_entry["dtype"]=="torch.bool" and mask==bytes([1])*7 and len(markers)==7
        gates={"seven_ordered_mask_positions":marker_ok,"all_option_text_tokens_untruncated_and_in_original_order":option_spans_match,
               "instruction_untruncated":instruction_untruncated,"state_untruncated":not truncation["truncated"] and truncation["state_tokens_dropped"]==0,
               "seven_distinct_options":stats["options"]==stats["options_distinct"]==7,
               "full_head_equals_sequence_prefix":ids[:len(head)]==head and markers==head_markers and stats==head_stats,
               "original_captured_marker_mask_matches":captured_mask_matches,"max_length":len(ids)<=1024}
        logits_entry=cache["child_logits"]
        raw_logits=read(worker/Path(logits_entry["path"]).name,"capture_logits_%02d"%i,logits_entry["sha256"],64)
        need(logits_entry["shape"]==[1,7] and len(raw_logits)==28,"CAPTURED_SEVEN_LOGITS")
        values=struct.unpack("<7f",raw_logits);need(all(math.isfinite(v) for v in values),"FINITE_CAPTURED_LOGITS")
        predictions[max(range(7),key=lambda k:values[k])]+=1;labels[row["target_class"]]+=1
        records.append({"row_index":i,"status":"PASS_CURRENT_PINNED_INPUT_REPLAY" if all(gates.values()) else "FAIL_RETAINED_NO_RETRY",
                        "gates":gates,"failed_gates":[k for k,v in gates.items() if not v],"sequence_length":len(ids),"head_length":len(head),
                        "marker_positions":markers,"full_option_token_lengths":[len(v) for v in full_options],"actual_option_token_lengths":[len(v) for v in spans],
                        "truncation":truncation,"options_stats":stats,"original_training_row_and_price_input_identity":True,"original_target_class_identity":True,
                        "replayed_input_ids_sha256":sha(canonical(ids)),"replayed_marker_positions_sha256":sha(canonical(markers)),
                        "historical_encoded_token_or_marker_byte_comparison_available":False})
    no_mutations=all(sha(path.read_bytes())==digest for path,digest in files.items())
    need(no_mutations,"PINNED_INPUT_OR_SOURCE_MUTATION")
    torch_dependency=sys.modules.get("torch")
    need(torch_dependency is None or not torch_dependency.cuda.is_initialized(),"GPU_INITIALIZATION_FORBIDDEN_AFTER_REPLAY")
    mem=memory();events=dict(line.split() for line in mem["memory.events"].splitlines())
    memory_pass=int(mem["memory.peak"])<=protocol["memory_limit_bytes"] and int(events["oom"])==int(events["oom_kill"])==0
    passed=sum(v["status"]=="PASS_CURRENT_PINNED_INPUT_REPLAY" for v in records)
    result={"schema":"hepta.pinned-original-input-tokenizer-replay.v1",
            "status":"PASS_CURRENT_PINNED_REPLAY_HISTORICAL_TOKEN_BYTES_UNAVAILABLE" if passed==32 and not network_attempts and not weight_open_attempts and memory_pass else "FAIL_RETAINED_NO_RETRY",
            "rows_passed":passed,"rows_failed":32-passed,"row_records":records,"original_ordered_option_texts":options_public,
            "original_target_class_counts":[labels[k] for k in range(7)],"original_captured_child_prediction_counts":[predictions[k] for k in range(7)],
            "input_sha256":hashes,"tokenizer_class":type(tokenizer).__module__+"."+type(tokenizer).__name__,"versions":versions,
            "special_token_ids":{key:getattr(tokenizer,key) for key in ("mask_token_id","cls_token_id","sep_token_id","pad_token_id")},
            "common_function_scope":sorted(function_names),"full_original_tokenizer_constructor_configuration_path_executed":True,
            "original_dataset_encode_rows_function_executed":False,"scope_note":"Exact original pure build_sequence/build_head functions; tokenizer may import Torch; no Torch tensor collation or model forward",
            "historical_input_ids_or_marker_pos_bytes_persisted":False,"historical_GPU_encoded_tensor_identity_proved":False,
            "historical_missing_fields":["input_ids","attention_mask","marker_pos","qtype"],
            "class0_bias_unique_cause_proved":False,"all_rows_previously_TRAIN_and_selection_exposed":True,
            "network_attempts":len(network_attempts),"network_connects_permitted":0,"model_weight_open_attempts":len(weight_open_attempts),
            "torch_imported":torch_dependency is not None,"torch_dependency_version":str(torch_dependency.__version__) if torch_dependency is not None else None,
            "cuda_initialized":False,"encoder_loaded":False,
            "model_forwards":0,"new_fitting_steps":0,"GPU_calls":0,"production_writes":0,"new_observations":0,
            "pinned_files_unchanged":no_mutations,"cgroup":mem,"memory_gate_passed":memory_pass,
            "process_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            "total_wall_seconds":time.perf_counter()-start,"total_cpu_seconds":time.process_time()-cpu_start}
    raw=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with (args.output/"RESULT.public.json").open("xb") as handle:handle.write(raw)
    sys.stdout.buffer.write(raw)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("learning-root","protocol","output"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--protocol-sha256",required=True)
    run(p.parse_args())
