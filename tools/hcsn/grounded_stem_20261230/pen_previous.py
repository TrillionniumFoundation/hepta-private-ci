"""Historical trained classifier, independently replayed. No model selection."""
import argparse
from pathlib import Path
import json
from tempfile import TemporaryDirectory

import numpy as np
from pen_eval import packet,verify_lock,metrics,sha,HERE,PRIMARY
from pen_cell import packet_array,rows_and_controls,decide
from pen_motion_reader import Reader


def run(root,path):
    frozen=json.loads((HERE/"pen_results.json").read_bytes())
    if verify_lock()!=frozen["freeze_sha256"] or sha(path.read_bytes())!=frozen["pendigits_tes_sha256"]:
        raise ValueError("frozen source or corpus changed")
    lines=path.read_bytes().splitlines()
    raw=packet(lines)
    xy=packet_array(raw)
    with TemporaryDirectory(prefix="hcsn-trained-") as folder:
        model=Reader(root,Path(folder))
        historical=model.read([row.tobytes() for row in xy])
        predictions=np.array([x[0] for x in historical])
        spikes=np.array([x[1] for x in historical])
        proof=model.proof
    competitors={}
    for start in range(0,len(xy),64):
        _,scores=rows_and_controls(xy[start:start+64])
        for method in (PRIMARY,"dtw"):
            competitors.setdefault(method,[]).extend(decide(scores[method]).tolist())
    for key,v in competitors.items():
        if sha(np.array(v,dtype="i1").tobytes())!=frozen["predictions_int8_sha256"][key]:
            raise ValueError("manual program prediction mismatch")
    y=np.array([int(line.rsplit(b",",1)[1]) for line in lines])
    a=metrics(y,predictions,np.array(competitors[PRIMARY]))
    return dict(historical_trained_parameters=True,used_for_manual_construction=False,
                reused_official_test=True,rows=len(lines),fixture=proof,packet_sha256=sha(raw),
                historical_outputs_sha256=sha(predictions.astype("i1").tobytes()),
                historical_vs_hand=a,historical_vs_dtw=metrics(y,predictions,np.array(competitors["dtw"])),
                spikes=dict(min=int(spikes.min()),max=int(spikes.max()),total=int(spikes.sum())))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("path",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.source,a.path),indent=2,allow_nan=False))
