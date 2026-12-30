"""Enumerate a fixed finite cabinet of physical parameters using static V2 alone."""
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from speech_edit.edit import HERE, ENGINE, TARGETS, check, digest, parameters, render
from voice_output import check as original
from audio_v2 import transfer


def sources():
    check(digest(ENGINE/'voice_output/check.py')==
          '809b7a7abb0bdc40c6dade7b0bc591c893ec35defee94884d473bfc6549b1c92')
    original.verify_sources()
    files = ('CANDIDATES.json','PROTOCOL_ZH.md','edit.py','select_v2.py')
    return {**original.PINS,**{'speech_edit/'+f:digest(HERE/f) for f in files},
            'voice_output/check.py':digest(ENGINE/'voice_output/check.py')}


def pack(rows):
    n = len(rows)
    x = np.zeros((n,4096),np.float32)
    lengths = np.array(list(map(len,rows)),np.int32)
    for i,w in enumerate(rows):
        check(w.ndim==1 and w.dtype==np.dtype('<i2') and 200<=len(w)<=4096)
        check(w[0]==w[-1]==0 and int(np.abs(w.astype(int)).max())==27000)
        x[i,:len(w)] = w.astype(np.float32)/32768.
    return x,lengths


def margin(row,digit):
    return round(float(row[digit]-max(np.delete(row,digit))),10)


def best(rows):
    return max(range(len(rows)),key=lambda j:(min(rows[j]),sum(rows[j]),-j))-1


def select():
    pins = sources()
    dev = parameters()['development']
    scores = {}
    chosen = []
    for digit in TARGETS:
        rows = [render(digit,(i,i,i),tuple(c)) for i in range(-1,36) for c in dev]
        logits = transfer.logits(*pack(rows))
        check(logits.shape==(37*len(dev),10) and np.isfinite(logits).all())
        margins = [margin(r,digit) for r in logits]
        scores[str(digit)] = [margins[j:j+len(dev)] for j in range(0,len(rows),len(dev))]
        chosen.append(best(scores[str(digit)]))
    check(sources()==pins)
    return dict(schema='hepta.digit.local-edit.selection.v1',sources=pins,
                numpy=np.__version__,selected=chosen,targets=TARGETS,development=dev,
                index_of_first_row=-1,margins=scores,reader='static V2',v1_scores_used=0)


if __name__=='__main__':
    print(json.dumps(select(),sort_keys=True,indent=2,allow_nan=False))
