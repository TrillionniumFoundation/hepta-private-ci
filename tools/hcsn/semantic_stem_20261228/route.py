"""Apply the frozen 60-edit phrase field with its measured HCSN readout."""
import argparse
import json
from pathlib import Path

import numpy as np

from .fields import compile_field, decide, digest, match, project, signals
from ..renewal_evidence_20261228.runtime import Reader


def pack(folder, dest):
    if dest.exists():
        raise FileExistsError(dest)
    dest.mkdir(parents=True)
    sizes = ['0.1B','0.5B','1B']
    with np.load(folder/'lexicon.npz',allow_pickle=False) as z:
        np.savez_compressed(dest/'lexicon.npz',vocab=z['vocab'],edits=z['edits'])
    for size in sizes:
        meta = json.loads((folder/(size+'.json')).read_bytes())
        with np.load(folder/(size+'.npz'),allow_pickle=False) as z:
            w = z['readout']
            if digest(w)!=meta['readout'] or not np.array_equal(w,project(size)):
                raise ValueError("changed projection")
            np.savez_compressed(dest/(size+'.npz'),weight=w,manifest=meta['parent'])


class RoutingField:
    def __init__(self,folder,reader):
        with np.load(folder/'lexicon.npz',allow_pickle=False) as z:
            vocab,self.edits = z['vocab'].tolist(),z['edits']
        expected,changes = compile_field()
        if (expected!=vocab or self.edits.dtype!=np.float32 or
                not np.array_equal(self.edits,changes)):
            raise ValueError("unrecognized phrase table")
        with np.load(folder/(reader.size+'.npz'),allow_pickle=False) as z:
            self.w = z['weight']
            if (self.w.dtype!=np.float32 or str(z['manifest'].item())!=reader.identity or
                    not np.array_equal(project(reader.size),self.w)):
                raise ValueError("unexpected model or readout")
        self.reader = reader
        self.table = self.edits[0].copy()
        self.generation = self.prefix = 0
        self.index = {v:i for i,v in enumerate(vocab)}
        self.length = max(len(v.split()) for v in vocab)

    def seek(self, prefix, expected_generation):
        if expected_generation != self.generation:
            raise ValueError("obsolete generation")
        if type(prefix) is not int or not 0 <= prefix < len(self.edits):
            raise ValueError("edit out of range")
        if prefix==self.prefix:
            return
        a,b = sorted([prefix,self.prefix])
        candidate = self.table+np.sign(prefix-self.prefix).astype(np.float32)*self.edits[a+1:b+1].sum(0)
        if not np.array_equal(candidate,self.edits[:prefix+1].sum(0)):
            raise ValueError("prefix replay failed")
        self.table,self.prefix,self.generation = candidate,prefix,self.generation+1

    def run(self,texts,expected_generation):
        if self.generation!=expected_generation:
            raise ValueError("obsolete generation")
        if (not isinstance(texts,list) or not 0<len(texts)<=768
                or not all(isinstance(s,str) for s in texts)):
            raise ValueError("expected 1..768 text strings")
        v = np.zeros((len(texts),4,4),dtype=np.float32)
        for j,text in enumerate(texts):
            for row,b in sorted(set(match(text,self.index,self.length))):
                v[j,b] += self.table[row]
        h,_,_ = self.reader.forward(signals(v))
        score = h[:,-1]@self.w.T
        return dict(prefix=self.prefix,generation=self.generation,table=digest(self.table),
                    decisions=decide(score).tolist(),scores=score.tolist())


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('weights',type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--pack',type=Path,metavar='SAVED_PREDICTIONS')
    g.add_argument('--model',type=Path,metavar='PARENT_DIRECTORY')
    p.add_argument('--text',action='append')
    p.add_argument('--prefix',nargs='+',type=int,default=[60])
    a = p.parse_args()
    if a.pack:
        pack(a.pack,a.weights)
    else:
        with Reader(a.model) as reader:
            field = RoutingField(a.weights,reader)
            for prefix in a.prefix:
                field.seek(prefix,field.generation)
                print(json.dumps(field.run(a.text,field.generation),allow_nan=False))
