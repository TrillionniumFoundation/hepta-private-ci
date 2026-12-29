"""Separate protected address drift from unknown-identity text reconstruction."""
import argparse
from collections import defaultdict, Counter
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from .experiment import edit, token_key, Physical, Reader, DRIVE, SIZES, compile_field
from .routing import panel, ALPHABET, intake, decide
from .sparse import sparse_update
from ..semantic_stem_20261228.fields import tokens


def swaps(s):
    for i, (a, b) in enumerate(zip(s, s[1:])):
        if a != b and a.isalpha() and b.isalpha():
            yield s[:i] + b + a + s[i+2:]


def drift(s):
    return next(swaps(s), s)


class Decoder:
    def __init__(self, vocab):
        self.original = {term:i for i, term in enumerate(vocab)}
        if len(self.original)!=len(vocab):
            raise ValueError("duplicate entry")
        self.known = set(' '.join(vocab).split())
        self.length = max(len(v.split()) for v in vocab)
        self.inverted = defaultdict(set)
        for i, term in enumerate(vocab):
            for variant in swaps(term):
                self.inverted[variant].add(i)

    def recover(self, s, policy):
        if policy not in ('literal', 'reverse', 'careful'):
            raise ValueError(policy)
        if s in self.original:
            return self.original[s]
        if policy=='literal':
            return None
        if policy=='careful' and (' ' in s or len(s)<5 or s in self.known):
            return None
        hits = self.inverted.get(s, ())
        return next(iter(hits)) if len(hits)==1 else None

    def score(self, s, table, policy):
        words = s.split()
        found = set()
        for i in range(len(words)):
            for j in range(i+1, min(i+self.length, len(words))+1):
                match = self.recover(' '.join(words[i:j]), policy)
                if match is not None:
                    found.add((match, i*3//len(words)))
        return sum((table[k] for k, _ in found), np.zeros(4))


def metrics(actions, y, ref):
    out = y==0
    hit = actions==y
    recalls = [float(hit[y==i].mean()) for i in range(5)]
    return dict(correct=int(hit.sum()), macro_recall=sum(recalls)/len(recalls),
                recalls=recalls, false_accept=int((out & (actions!=0)).sum()),
                false_reject=int((~out & (actions==0)).sum()),
                added_false_accept=int((out & (actions!=0) & (ref==0)).sum()),
                added_false_reject=int((~out & (actions==0) & (ref!=0)).sum()),
                different=int((ref!=actions).sum()), regressions=int(((ref==y) & ~hit).sum()),
                recoveries=int(((ref!=y) & hit).sum()),
                digest=sha256(actions.astype('i1').tobytes()).hexdigest())


def text_panel(root, vocab, table, gold, clean):
    meta = json.loads((root/'manifest.json').read_bytes())
    txt = intake(root, 'requests.json', meta)
    canonical = [' '.join(tokens(s)) for s in txt]
    modified = [drift(s) for s in canonical]
    decoder = Decoder(vocab)
    diagnosis = Counter()
    for i, word in enumerate(vocab):
        key = drift(word)
        if key==word:
            diagnosis['unchanged'] += 1
        elif key in decoder.original:
            diagnosis['collision'] += 1
        elif decoder.recover(key,'reverse')==i:
            diagnosis['unique'] += 1
        else:
            diagnosis['ambiguous'] += 1
    result = dict(n=len(txt), disturbed=sum(a!=b for a,b in zip(canonical,modified)),
                  identity=diagnosis)
    for name, texts in [('clean',canonical), ('damaged',modified)]:
        results = {}
        for policy in ('literal','reverse','careful'):
            a = decide(np.stack([decoder.score(s,table,policy) for s in texts]),1.,.5)
            if name=='clean' and policy=='literal':
                np.testing.assert_array_equal(a,clean)
            results[policy] = metrics(a,gold,clean)
        result[name] = results
    return result


def local_test(path, models, vocab, xref, size):
    with np.load(path/(size+'.npz'),allow_pickle=False) as z:
        x, dual = z['x'].astype(float), z['dual_directions'].astype(float)
        hot, cold = z['order'][:64], z['order'][64:]
        src, rev = z['source'].astype(float), z['revised'].astype(float)
        first = z['first'].copy()
    n = len(x)
    np.testing.assert_array_equal(x[:,:n],.5*np.eye(n))
    x2 = x.copy()
    x2[:,n:] = np.stack([np.sqrt(.75)*token_key(drift(v),x.shape[1]-n)
                          for v in vocab]).astype('f4')
    trials = {}
    with Reader(models/size) as model:
        engine = Physical(model,np.vstack((x,x2)))
        for method in ('minimum','sparse','isolated'):
            u = first.copy()
            if method=='isolated':
                u.fill(0)
                u[:,:n] = 2*src.T
            records = []
            for name, target in [('initial',src),('change',rev),('restore',src)]:
                cost = 0.
                if name!='initial':
                    for j in hot:
                        if method=='minimum':
                            cost += edit(u,x[j],dual[j],target[j])
                        else:
                            cost += sparse_update(u,x[j],j,target[j])
                expected = np.searchsorted(DRIVE,target)
                np.testing.assert_array_equal(DRIVE[expected],target)
                reference = decide(xref@ALPHABET[expected],1.,.5)
                pred, peak = engine.evaluate(u)
                rec = dict(phase=name,proposal_energy=float(cost),peak_drive=peak,
                           field_energy=float(np.sum(u.astype(float)**2)))
                for label, codes in zip(('clean','damaged'),np.split(pred,2)):
                    wrong = (codes!=expected).any(axis=1)
                    decisions = decide(xref@ALPHABET[codes],1.,.5)
                    rec[label] = dict(errors=int(wrong.sum()),hot=int(wrong[hot].sum()),
                                    cold=int(wrong[cold].sum()),
                                    choices_changed=int((decisions!=reference).sum()))
                records.append(rec)
            trials[method] = records
        return dict(size=size,source=model.identity,methods=trials)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prepared','repaired','models','dest'):
        p.add_argument(key,type=Path)
    a = p.parse_args()
    a.dest.mkdir(exist_ok=False)
    vocab, writes = compile_field()
    values = writes.sum(axis=0)
    xref, y = panel(a.prepared,vocab)
    truth = decide(xref@values,1.,.5)
    report = text_panel(a.prepared,vocab,values,y,truth)
    def dump(n, r):
        (a.dest/(n+'.json')).write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    dump('text',report)
    for size in SIZES:
        dump(size,local_test(a.repaired,a.models,vocab,xref,size))


if __name__=='__main__':
    main()
