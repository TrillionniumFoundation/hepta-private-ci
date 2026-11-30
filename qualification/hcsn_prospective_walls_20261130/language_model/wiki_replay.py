"""Evaluate any real larger-trunk checkpoint on immutable held bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import torch
from lm import table_tensor
from wiki_model import Big
from wiki_train import corpus,mask_check,panel,score


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("table",type=Path)
    p.add_argument("checkpoint",type=Path);p.add_argument("out",type=Path);p.add_argument("--full",action="store_true");a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    ck=torch.load(a.checkpoint,map_location="cpu",weights_only=True)
    model=Big(ck["arm"],table_tensor(json.loads(a.table.read_text())));model.load_state_dict(ck["state"]);model.eval()
    (_,val,test),src=corpus(a.data)
    result={"checkpoint_sha256":hashlib.sha256(a.checkpoint.read_bytes()).hexdigest(),"seed":ck["seed"],"arm":ck["arm"],"updates":ck["updates"],
        "causal_errors":mask_check(model,panel(val)),"validation":score(model,panel(val)),"test":score(model,panel(test))}
    if a.full:result.update(full_validation=score(model,val),full_test=score(model,test))
    a.out.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
