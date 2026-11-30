"""Uninterrupted two-step baseline for the same normal graph and byte batches as the resumed CPU smoke."""
import argparse,gc,json
from pathlib import Path
import numpy as np
import torch
from data import corpus,Stream
from scale_model import model_for,written,update
from run import optimize,SRC
from study import fingerprint
from verify import check


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("result",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();r=json.loads(a.result.read_text());assert r["status"]=="COMPLETED" and r["configuration"]["smoke"]
    torch.set_num_threads(1);torch.set_num_interop_threads(1);device=torch.device("cpu")
    data,_,_,_=corpus(SRC,a.data,device);tables=json.loads((SRC.parent/"tables.json").read_text())
    key=next(iter(r["arms"]));state=r["arms"][key];arm=state["arm"];seed=state["seed"]
    stream=Stream(len(data["train"]),seed,(1,2),device);torch.manual_seed(seed)
    if arm=="hybrid":net,_,_=written(tables,data["train"].numpy(),stream,1);start=1
    else:net=model_for(arm,tables);start=0
    opt=optimize(net,device);net.train()
    for j in range(start,2):update(net,opt,data["train"][stream.tensor[j]].long(),device)
    expected=state["points"]["2"]["scored_state_sha256"];actual=fingerprint(net)
    if actual!=expected:raise ValueError("Process-cold Adam continuation differs from uninterrupted training")
    transcript={"arm":arm,"seed":seed,"updates_or_consumed_batches":2,"bp_steps":2-start,
        "parameters":state["parameters"],"trunk_parameters":state["trunk_parameters"],
        "uninterrupted_fp32_sha256":actual,"restored_fp32_sha256":expected,"exact_equal":True,
        "source_configuration_sha256":r["configuration"]["code_sha256"],
        "same_seed_same_input_digest":state["points"]["2"]["index_sha256"],
        "changed_by_tensor":state["points"]["2"]["changed_from_initialized_fp32_by_tensor"],
        "process_resume_events":r["events"],"fp16_disk_bytes":state["deploy"]["bytes"],
        "cold_fp16_test_bpb":state["deploy"]["cold_test_bpb"],"actual_master_test_bpb":state["points"]["2"]["test"]["bpb"],
        "clamp":state["points"]["2"]["structure"],"binary_activity":state["points"]["2"]["validation"].get("binary_activity"),
        "direct":state["training_metadata"].get("direct")}
    transcript["public_archive_verification"]=check(a.result.parent,True)
    a.out.write_text(json.dumps(transcript,indent=2,allow_nan=False)+"\n")
