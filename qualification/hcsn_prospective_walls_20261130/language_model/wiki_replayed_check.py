"""Compare a deployed checkpoint's complete replay with training-time held scores."""
import argparse
import hashlib
import json
from pathlib import Path


def verify(receipt,replay,manifest,sample):
    point=receipt["marks"]["8M"]
    assert replay["checkpoint_sha256"]==manifest["original_sha256"]
    assert (receipt["arm"],receipt["seed"],point["updates"])==(replay["arm"],replay["seed"],replay["updates"])
    assert point["causal_errors"]==replay["causal_errors"]
    partitions={}
    for part in ("validation","test","full_validation","full_test"):
        a,b=point[part],replay[part]
        assert a==b
        partitions[part]={"targets":b["n"],"bpb":b["bpc"],"chunk_count":len(b["chunk_nll"]),"max_chunk_nll_discrepancy":0}
    assert sample.startswith(b"The first ") and len(sample)==74
    return {"git_checkpoint_sha256":replay["checkpoint_sha256"],"arm":receipt["arm"],"seed":receipt["seed"],
            "updates":point["updates"],"train_targets":point["train_bytes"],"partitions":partitions,
            "causal_errors":replay["causal_errors"],"generated_bytes_hex":sample.hex(),
            "prompt_utf8":"The first ","temperature":.8,"sampling_seed":97,"new_total_bytes":64,
            "sample_sha256":hashlib.sha256(sample).hexdigest()}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("receipt","replay","manifest","sample","out"):p.add_argument(name,type=Path)
    a=p.parse_args()
    read=lambda path:json.loads(path.read_text())
    out=verify(read(a.receipt),read(a.replay),read(a.manifest),a.sample.read_bytes())
    a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
