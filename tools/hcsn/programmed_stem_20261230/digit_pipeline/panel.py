"""Offline evaluation only. The label-aware pairing code never enters Pipeline."""
import json
from pathlib import Path
import numpy as np

from .pipeline import ENGINE, MODES, Record, check, opt, tag
from delayed import evaluate as v5
from pen_cell import read_rows


CONTROLS = ('aligned','shift_pen','shift_optical','shift_voice','three_distinct','shuffle')


def ranked_bins(labels, modality):
    bins = []
    for d in range(10):
        idx = [int(i) for i in np.flatnonzero(labels==d)]
        key = lambda i:tag(f'digit-pipeline-v1:{modality}:{i}'.encode())
        bins.append(sorted(idx,key=key)[:50])
    check(all(len(b)==50 for b in bins))
    return bins


def panel(root):
    root = Path(root)
    check(tag((ENGINE/'delayed/LOCK.json').read_bytes())==
          '33e83ce7737faf0675e2e78dcbe55bcd626951ee924caa998245dcb2f86ab398')
    check(v5.pinned()==json.loads((ENGINE/'delayed/LOCK.json').read_text()))
    pen, yp = read_rows(root,'test')
    pen = np.rint((pen+1)*50).astype(np.int16)
    ref = json.loads((ENGINE/'optical/RESULTS.json').read_text())
    source = (root/'optdigits.tes').read_bytes()
    check(tag(source)==ref['data_sha256'][1])
    image, yi = opt.sensor(source,1797),opt.labels(source,1797)
    bp, bi = ranked_bins(yp,'pen'),ranked_bins(yi,'optical')
    output, metadata = [], []
    for group,(pcm,lengths,digits) in v5.samples(root).items():
        check(list(map(int,digits))==[int(n[0]) for n in v5.groups()[group]])
        for raw,n,d in zip(pcm,lengths,digits,strict=True):
            d = int(d)
            ip, ii = bp[d].pop(0), bi[d].pop(0)
            wave = np.rint(raw[:n]*32768).astype('<i2')
            output.append(Record(pen[ip],image[ii],wave))
            metadata.append((d,group,ip,ii))
    check(len(output)==500 and all(len(set(x[j] for x in metadata))==500 for j in (2,3)))
    return output,metadata


def placement(metadata, control):
    check(control in CONTROLS)
    n = len(metadata)
    result = {k:list(range(n)) for k in MODES}
    if control=='shuffle':
        for key in MODES[1:]:
            result[key].sort(key=lambda i:tag(f'digit-pipeline-shuffle:{key}:{i}'.encode()))
    else:
        # Shift within speaker, preserving each digit's within-group ordinal.
        bins = {}
        for i,(d,s,_,_) in enumerate(metadata):
            bins.setdefault((s,d),[]).append(i)
        for mode in MODES:
            shift = ((0,1,2)[MODES.index(mode)] if control=='three_distinct'
                     else int(control=='shift_'+mode))
            for (speaker,d), ids in bins.items():
                target = bins[(speaker,(d+shift)%10)]
                for i,j in zip(ids,target,strict=True):
                    result[mode][i] = j
    check(all(sorted(indices)==list(range(n)) for indices in result.values()))
    return result


def record_at(records, assignment, i):
    return Record(**{k:getattr(records[assignment[k][i]],k) for k in MODES})
