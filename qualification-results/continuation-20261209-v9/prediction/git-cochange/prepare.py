"""Build public Git-history states without access to the confirmation targets."""
import collections
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys
import zipfile
import zlib
import numpy as np

root = Path(__file__).resolve().parent

def save_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")

def read_json(path):
    return json.loads(path.read_bytes())

class Encoder:
    def __init__(self, ids, docs, anchors, training):
        self.counts = [collections.Counter(), collections.Counter()]
        self.ns = [0, 0]
        self.by_crate = collections.defaultdict(lambda: [0, 0])
        for k in ids:
            target = training[k]
            self.counts[target].update(docs[k].keys())
            self.ns[target] += 1
            self.by_crate[anchors[k]["crate"]][target] += 1
        all_words = [w for w, n in (self.counts[0] + self.counts[1]).items() if n >= 2]
        odds = {}
        for w in all_words:
            ps = [(group[w]+1)/(n+2) for group,n in zip(self.counts,self.ns)]
            odds[w] = math.log(ps[1]/(1-ps[1])) - math.log(ps[0]/(1-ps[0]))
        narrow = sorted(all_words,key=lambda w:(odds[w],w))[:32]
        wide = [w for w in sorted(all_words,key=lambda w:(-odds[w],w)) if w not in set(narrow)][:32]
        self.words = narrow + wide
        assert len(self.words) == len(set(self.words)) == 64
        self.weights = {w:odds[w] for w in self.words}
        self.bias = sum(math.log1p(-(self.counts[1][w]+1)/(self.ns[1]+2))
                      -math.log1p(-(self.counts[0][w]+1)/(self.ns[0]+2)) for w in self.words)
        self.scale = max(1e-8, float(np.median([abs(self.raw(docs[k])) for k in ids])))
    def raw(self, words):
        return self.bias + sum(self.weights[w] for w in self.words if w in words)
    def probability(self, crate):
        zero, one = self.by_crate[crate]
        return (one+1)/(one+zero+2)
    def signal(self, doc, crate):
        a = np.clip(np.tanh(self.raw(doc)/self.scale), -.875, .875)
        b = np.clip(2*self.probability(crate)-1, -.875, .875)
        return float(a), float(b)

def run():
    package = root/'COCHANGE-PUBLIC-ENROLLMENT.zip'
    public = root/'enrollment'
    public.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as z:
        expected={'ORIGINAL-ANCHOR-TERMS.json','ANCHORS.json','TRAIN.json','VALIDATION.json','PANEL-INDEX.json','corpus.py'}
        assert set(z.namelist())==expected
        for name in expected:(public/name).write_bytes(z.read(name))
    sys.path.insert(0,str(public))
    from corpus import tokens
    raw=read_json(public/'ORIGINAL-ANCHOR-TERMS.json')
    anchors=read_json(public/'ANCHORS.json')
    train=read_json(public/'TRAIN.json')
    valid=read_json(public/'VALIDATION.json')
    ids=sorted(anchors)
    assert len(ids)==369 and set(ids[:221])==set(train) and set(ids[221:294])==set(valid)
    unknown=set(row['oid'] for row in anchors.values())-set(raw)
    db=sqlite3.connect(str(root.parent/'git-connector-content.sqlite'))
    for oid in sorted(unknown):
        body=zlib.decompress(db.execute('SELECT body FROM originals WHERE oid=?',(oid,)).fetchone()[0])
        assert hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()==oid
        raw[oid]=dict(terms=dict(collections.Counter(tokens(body))),sha256=hashlib.sha256(body).hexdigest(),bytes=len(body))
    train_crates=sorted({anchors[k]['crate'] for k in train})
    drop={w for crate in train_crates for w in crate.split('-')}
    docs={k:{w:n for w,n in raw[row['oid']]['terms'].items() if w not in drop} for k,row in anchors.items()}
    full=Encoder(ids[:221],docs,anchors,train)
    groups=np.array_split(np.arange(221),8)
    crossfits=[Encoder([ids[i] for i in range(221) if i not in set(group)],docs,anchors,train) for group in groups]
    folds={int(i):f for f,group in enumerate(groups) for i in group}
    vectors=[];curr=[];prob=[]
    for i,k in enumerate(ids):
        active=crossfits[folds[i]] if i<221 else full
        vectors.append(active.signal(docs[k],anchors[k]['crate']))
        curr.append([float(w in docs[k]) for w in full.words]+[float(anchors[k]['crate']==c) for c in train_crates])
        prob.append(active.probability(anchors[k]['crate']))
    drive=np.zeros((len(ids),8,4,5),dtype=np.float64)
    for t in range(len(ids)):
        for j in range(max(0,t-7),t+1):
            a,b=vectors[j]
            drive[t,7-t+j,:,:]=[a,1.0,b,1.0,0.0]
    assert np.isfinite(drive).all() and np.all(drive[...,4]==0)
    cold=drive.copy();cold[:,:7,:,:]=0
    rev=drive.copy();rev[:,:7,:,:]=drive[:,:7,:,:][:,::-1,:,:]
    np.savez_compressed(root/'HCSN-DRIVES.npz',full=drive,reset=cold,reversed=rev)
    # The ordinary data includes the exact same chronological observation channels.
    np.savez_compressed(root/'ORDINARY-INPUTS.npz',current=np.asarray(curr),history=drive[:,:,0,:4].reshape(len(ids),32),crate_probability=np.asarray(prob),train=np.array([train[k] for k in ids[:221]]),validation=np.array([valid[k] for k in ids[221:294]]))
    sets=[set(anchors[k]['oid'] for k in part) for part in [ids[:221],ids[221:294],ids[294:]]]
    out=dict(files=len(ids),unique_blobs=len(raw),inputs_from_GitHub=len(unknown),owner_blobs=len(raw)-len(unknown),training=221,validation=73,confirmation=75,
       overlap_train_validation=len(sets[0]&sets[1]),overlap_train_confirm=len(sets[0]&sets[2]),overlap_validation_confirm=len(sets[1]&sets[2]),crate_width=len(train_crates),
       vocabulary=full.words,scale=full.scale,drives_sha256=hashlib.sha256((root/'HCSN-DRIVES.npz').read_bytes()).hexdigest(),unseen_labels_loaded=0)
    save_json(root/'ENCODING.json',out);print(json.dumps({k:v for k,v in out.items() if k!='vocabulary'}))
if __name__=='__main__':run()

