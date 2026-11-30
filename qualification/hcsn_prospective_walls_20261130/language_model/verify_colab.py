"""Verify the immutable Colab payload, paired fields, counts and update evidence."""
import argparse
import hashlib
import json
import math
from pathlib import Path

SOURCE="806dd9568aa8d9e1dabae85abf5a2fb1f5ec6c15daccc9d0f8fe13f61c55f47d"
RAW="f788fceb8d017a648f0b6dcc9ccadf8fbf03a37f238507d0b0f050fb5b73b361"
CORPUS="86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"

def verify(source,receipt):
    payload=receipt.read_bytes()
    assert len(payload)==45503 and hashlib.sha256(payload).hexdigest()==RAW
    assert hashlib.sha256(source.read_bytes()).hexdigest()==SOURCE
    obj=json.loads(payload)
    assert (obj["device"],obj["compute_capability"],obj["torch"],obj["cuda"])==("Tesla T4",[7,5],"2.14.1+cu130","13.0")
    assert obj["source_sha256"]==CORPUS
    arms={"hepta":18577,"lif":18665,"transformer":18449,"direct":18577}
    assert [r["arm"] for r in obj["models"]]==list(arms)
    out={}
    for row in obj["models"]:
        arm=row["arm"];z={}
        assert row["seed"]==17 and row["parameters"]==arms[arm]
        assert row["device"]=="cuda:0" and row["hardware"]==obj["device"]
        assert row["torch"]==obj["torch"] and row["cuda_version"]==obj["cuda"]
        assert row["peak_allocated_bytes"]>0 and row["total_fit_seconds"]>=8
        assert row["source"]["sha256"]==CORPUS and row["source"]["blocks"]==[31370,1742,1742]
        assert row["gradient_parameters"]==(0 if arm=="direct" else arms[arm])
        assert row["direct_written_coefficients"]==(2145 if arm=="direct" else 0)
        for tag,m in row["budgets"].items():
            assert m["train_tokens"]==512*m["updates"] and set(row["budgets"])=={"tokens","wall"}
            if tag=="tokens":assert m["updates"]==48 and m["train_tokens"]==24576
            else:assert 0<m["fit_seconds"]<=8 and m["updates"]>48
            assert m["fit_seconds"]<=row["total_fit_seconds"]
            assert len(m["causal_suffix_max_errors"])==4 and max(m["causal_suffix_max_errors"])<1e-4
            if arm=="direct":
                assert m["sender_or_block_displacement"]==m["gradient_head_displacement"]==0
                assert m["direct_head_frobenius"]>0
            else:
                assert m["sender_or_block_displacement"]>0 and m["gradient_head_displacement"]>0
                assert m["direct_head_frobenius"] is None
            sums={}
            for split in ("validation","test"):
                a=m[split]
                assert a["n"]==4096 and len(a["chunk_nll"])==128
                nll=math.fsum(a["chunk_nll"])/128
                bpc=nll/math.log(2)
                assert abs(nll-a["nll"])<1e-12 and abs(bpc-a["bpc"])<1e-12
                assert abs(math.exp(nll)-a["ppl"])<1e-11
                assert abs(a["acc"]*4096-round(a["acc"]*4096))<1e-9
                sums[split]={"bpc":bpc,"n":a["n"],"correct":round(a["acc"]*4096)}
            z[tag]={"updates":m["updates"],"train_tokens":m["train_tokens"],"fit_seconds":m["fit_seconds"],
                    "state_move":m["sender_or_block_displacement"],"gradient_head_move":m["gradient_head_displacement"],
                    "direct_head_norm":m["direct_head_frobenius"],"max_suffix_error":max(m["causal_suffix_max_errors"]),**sums}
        out[arm]={"budgets":z,"peak_memory_bytes":row["peak_allocated_bytes"]}
    return {"result_bytes":len(payload),"result_sha256":RAW,"source_sha256":SOURCE,"corpus_sha256":CORPUS,
            "device":obj["device"],"compute_capability":obj["compute_capability"],"torch":obj["torch"],
            "cuda":obj["cuda"],"verified":out}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("result",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.write_text(json.dumps(verify(a.source,a.result),indent=2,sort_keys=True,allow_nan=False)+"\n")
