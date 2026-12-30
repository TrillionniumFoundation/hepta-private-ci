"""Aggregate-only supplementary attribution after the locked evaluation."""
from pathlib import Path
import json
import sys
import numpy as np
import speech_gate_eval as ev

WORDS = ("yes no up down left right on off stop go zero one two three four five six seven eight nine "
         "bed bird cat dog happy house marvin sheila tree wow backward forward follow learn visual _silence_").split()


def audit(path,private):
    payload=json.loads(private.read_bytes())
    ref=json.loads((ev.HERE/"speech_gate_test_results.json").read_bytes())
    if ev.seal(payload)!=ref["seal"] or ev.lock()!=ref["meta"]["freeze"]:
        raise ValueError("frozen replay mismatch")
    pred=ev.cell.decisions(np.asarray(payload["rows"],int))
    label=np.asarray(ev.data(True,path).read(columns=["label"]).column("label").to_pylist())
    other=(label<10)|(label>19)
    out={}
    for k,v in pred.items():
        z=np.zeros((36,11),int)
        np.add.at(z,(label,v),1)
        if z[10:20].tolist()!=ref["arms"][k]["per_digit_confusion"]:
            raise ValueError("digits")
        if int(((v>=0)&other).sum())!=ref["arms"][k]["other_issued"]:
            raise ValueError("OOD")
        hits={word:int(z[i,:10].sum()) for i,word in enumerate(WORDS) if not 10<=i<=19}
        out[k]=dict(other_by_word=hits, core=sum(hits[w] for w in WORDS[:10]),
                    auxiliary=sum(hits[w] for w in WORDS[20:35]),noise=hits[WORDS[35]])
    return dict(prediction_seal=ref["seal"],n_by_word=dict(zip(WORDS,ref["histogram"],strict=True)),
                heads=out)


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
