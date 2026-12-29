"""Check the original bounded BANKING77 input route without using any gold labels."""
import argparse
import csv
import io
import json
from hashlib import sha1,sha256
from pathlib import Path
import re
import numpy as np
if __package__:
    from . import motion2 as m
    from .replay2 import check_freeze as model_seal,tally,PIN
else:
    import motion2 as m
    from replay2 import check_freeze as model_seal,tally,PIN


def tokens(x):
    return tuple(re.findall('[a-z0-9]+',x.lower().replace("'","").replace('’','')))


def build_features(bench,vocab):
    source = (bench/'banking_data/test.csv').read_bytes()
    m.require(sha1(('blob %d\0'%len(source)).encode()+source).hexdigest()==
              '799687a8367359432985b8b13d85a2baf73f92dd','old split')
    raw = vocab.read_bytes()
    m.require(sha256(raw).hexdigest()=='3699ca30b7abc5e946ba5e916f0223b4f17688c4c6bb5d1767a1b8f88e066c17',
              'old vocabulary')
    terms = {}
    ids = {}
    for i,row in enumerate(raw.decode().splitlines(),start=1):
        name,aliases = row.split('\t')
        ids[name] = i
        for item in aliases.split('|'):
            terms.setdefault(tokens(item),set()).add(i)
    length = max(map(len,terms))
    out = np.zeros((3080,75))
    out[:,0] = 1.
    reader = csv.reader(io.StringIO(source.decode('utf-8-sig')))
    next(reader)
    for j,row in enumerate(reader):
        seq = tokens(row[0])
        for k in range(len(seq)):
            for n in range(1,min(len(seq)-k,length)+1):
                for idx in terms.get(seq[k:k+n],()):
                    out[j,idx] = 1.
    for a,b in [('atm','withdraw'),('cheque','cash')]:
        out[:,ids[b]] = np.maximum(out[:,ids[a]],out[:,ids[b]])
    out[:,-1] = np.sqrt(75-out.sum(axis=1))
    return out


def run(bench,vocab):
    patch = bench/'patch'
    model_seal(patch)
    x = build_features(bench,vocab)
    report = dict(protocol=PIN,n=len(x),features=m.digest(x),sizes={})
    for size,d in m.DIMS.items():
        parent,child,_ = m.edit(patch,size)
        h = (np.sqrt(d/75)*x@m.basis(d,773,75).T).astype('<f4')
        h /= np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1.e-6)
        original = []
        crossover = []
        out = {}
        with np.load(bench/'runtime'/(size+'.npz'),allow_pickle=False) as data:
            for field,scale,offset in [('drive',40.,0.),('time',.5,2.5)]:
                rows = np.fromfile(patch/size/(field+'.f32'),'<f4').reshape(154,d)
                before = (h@rows.T+m.bias(field)).reshape(-1,77,2)
                m.require(np.array_equal(before,data[field]),'parent activation')
                # Only a hypothetical shared copy is overwritten, never the installed parent.
                rows[:12] = child[field]
                after = (h@rows.T+m.bias(field)).reshape(-1,77,2)
                grid = np.rint((before+offset)*scale)/scale-offset
                back = np.rint((after+offset)*scale)/scale-offset
                out[field] = dict(peak_change=float(abs(before-after).max()),
                                  changed_grid=tally(grid!=back),
                                  new_over_tolerance=tally(abs(after-back)>1.e-4))
                original.append(before)
                crossover.append(after)
        a,b = m.pair(*original),m.pair(*crossover)
        m.require(m.digest(a)==m.digest(np.load(bench/'runtime'/(size+'.scores.npy'),allow_pickle=False)),
                  'old output bytes')
        disagree = m.choose(a)!=m.choose(b)
        def accepted(s):
            order = np.sort(s,axis=1)
            return (order[:,-1]>1.e-4)&(order[:,-1]-order[:,-2]>1.e-4)
        out.update(parent_decisions=m.digest(m.choose(a)),changed=tally(disagree),
                   changed_accepted=tally(disagree&accepted(a)),changed_coverage=tally(accepted(a)!=accepted(b)))
        report['sizes'][size] = out
    model_seal(patch)
    return report


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('bench',type=Path)
    p.add_argument('vocabulary',type=Path)
    args = p.parse_args()
    print(json.dumps(run(args.bench,args.vocabulary),sort_keys=True,indent=2,allow_nan=False))
