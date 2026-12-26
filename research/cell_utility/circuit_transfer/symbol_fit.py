"""Fit every supported coalition, compare to raw-event reconstruction and lock predictions."""
import base64
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import zlib

import numpy as np

import symbol_cell as s
import symbol_cpu as cpu
import symbol_relay as relay
import symbol_union as merge
import symbolic_tape as st
from symbol_relay import check,f

HERE = Path(__file__).resolve().parent


def local(tape):
    return [s.compute(relay.batches(tape,i)) for i in range(4)]


def load(path,folder=None):
    tape = st.read(path)
    if folder is None:
        d = local(tape)
    else:
        d = [json.loads((Path(folder)/("out"+str(i))).read_bytes()) for i in range(4)]
    receipts = json.loads((HERE/"symbol_receipt.json").read_bytes())
    check(st.identify(tape)==receipts["public"],"projected training set")
    for i,items in enumerate(d):
        check(len(items)==24,"sender")
        for item,pin in zip(items,receipts["records"][i*24:i*24+24],strict=True):
            key,_,_,_,_,_,blob = item
            record = s.inflate(base64.b64decode(blob,validate=True))
            check(key==pin["key"] and sha256(record).hexdigest()==pin["sha"],"changed count")
    return tape,d


def verify(rows,state):
    g,h,table,labels = state
    y = [v.event.name for v in rows]
    check(labels==s.OLD+tuple(sorted(set(y)-set(s.OLD))),"output names")
    check(table==f.repair(y+[v for r in rows for v in r.history]),"dictionary")
    x = f.select(f.design(rows,table),"CT").astype(float)
    response = np.eye(len(labels))[[labels.index(a) for a in y]]
    gram,target = x.T@x,x.T@response
    check(np.array_equal(gram,g) and np.array_equal(target,h),"statistics")
    exact = np.rint(np.linalg.solve(gram+4*np.eye(257),target)*2**24).astype(np.int64)
    q,n = merge.publish(g,h)
    check(np.array_equal(q,exact),"parameter")
    return q,n


def deletion(ledger,sender,all_names,all_labels,subset):
    _,_,names,labels = subset
    return dict(removed=len(set(all_names)-set(names)),
                moves=sum(all_names[k]!=names[k] for k in names),
                lost=len(set(all_labels)-set(labels)),
                forgotten_blocks=sum(k[0]==sender for k in ledger.rows))


def revoke(ledger,mask,bands):
    replica = merge.Ledger(ledger.fold)
    replica.rows = ledger.rows.copy()
    for i in range(4):
        if not (mask>>i)&1:
            replica.remove(i)
    check(all(mask>>k[0]&1 for k in replica.rows),"retained absent source")
    return replica.select(mask,bands)


def bind(tape,d):
    saved = json.loads((HERE/"feature_gap_lock.json").read_bytes())
    records,models = {},{}
    for fold,(topic,target,eps) in enumerate(relay.streams(tape)):
        episodes = [[st.unpack(v,i) for v in ep] for i,ep in enumerate(eps)]
        for bands in (1,4):
            store = merge.collect(fold,d,bands)
            stop = 32*bands
            _,_,all_names,all_labels = store.select(15,bands)
            for mask in range(1,16):
                key = "%d/%d/%d"%(fold,bands,mask)
                g,h,table,labels = state = revoke(store,mask,bands)
                seq = [v for i,ep in enumerate(episodes[:stop]) if mask>>relay.slot(i)&1 for v in ep]
                q,residual = verify(seq,state)
                digest = sha256(q.astype("<i8").tobytes()).hexdigest()
                if mask==15:
                    fixed = saved["/".join([topic,target,str(stop),"even"])]["hashes"]["CT"]
                    check(digest==fixed,"frozen CT")
                models[fold,bands,mask] = labels,table,q
                report = dict(receipt=cpu.seal(g,h,table,labels,q),weights=digest,
                              residual=residual,n=len(seq),symbols=len(table),outputs=len(labels),
                              parameters=q.size,active=int(np.count_nonzero(g.diagonal())))
                if mask.bit_count()==3:
                    slot = (15-mask).bit_length()-1
                    report.update(deletion(store,slot,all_names,all_labels,state))
                records[key] = report
    return records,models


def run(path,folder=None):
    records,_ = bind(*load(path,folder))
    return records


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),separators=(",",":"),sort_keys=True))
