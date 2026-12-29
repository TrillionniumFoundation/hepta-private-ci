"""Independent offline label comparator and local append-order digests. No row-level exports."""
import csv
from hashlib import sha1, sha256
import io
import json
from math import exp, fsum, log
from workers import NAMES,COSTS

PINS = {'categories.json':'cdd2a5c77a4079a455f8fb7e751d1ecee0e2a5a4',
        'test.csv':'799687a8367359432985b8b13d85a2baf73f92dd'}


def canonical(obj):
    return json.dumps(obj,separators=(',',':'),sort_keys=True,allow_nan=False).encode()


def data(path, tokenise):
    def read(name):
        raw = (path/name).read_bytes()
        assert sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==PINS[name]
        return raw.decode('utf-8-sig')
    catalog = tuple(json.loads(read('categories.json')))
    rows = csv.reader(io.StringIO(read('test.csv')))
    header = next(rows)
    assert len(header)==2 and header[0].lower()=='text'
    streams,labels = [],[]
    for text,target in rows:
        streams.append(tokenise(text))
        labels.append(target)
    assert len(set(catalog))==len(catalog)==77 and len(streams)==3080
    assert all(labels.count(y)==40 for y in catalog)
    return catalog,tuple(streams),Judge(catalog,tuple(labels))


class Judge:
    def __init__(self, catalog, labels):
        self._labels = labels
        self._catalog = catalog

    def check(self, ids, prediction, receipt):
        # Label values are only compared after the full current batch is sealed.
        assert sha256(canonical([ids,prediction])).digest()==receipt
        return [int(self._labels[i]==self._catalog[k]) for i,k in zip(ids,prediction,strict=True)]


def cohorts(workers,streams):
    codes = [x.tobytes() for x in workers.field.encode(streams).astype('uint8')]
    assert all(len(x)==73 for x in codes)
    history,follow = [],[]
    for i,x in enumerate(codes):
        (history if sha256(x).digest()[0]<64 else follow).append(i)
    def unique(block,source):
        return {source[i] for i in block}
    assert not unique(history,streams)&unique(follow,streams)
    assert not unique(history,codes)&unique(follow,codes)
    assert history and follow and len(history)+len(follow)==3080
    return history,follow,dict(history=len(history),evaluation=len(follow),
                history_masks=len(unique(history,codes)),evaluation_masks=len(unique(follow,codes)),
                normalized_text_overlap=0,mask_overlap=0,
                assignment_sha256=sha256(canonical([history,follow])).hexdigest())


def summary(complete,paid):
    n = len(complete)
    net = [y-c/16 for y,c in zip(complete,paid,strict=True)]
    return dict(tasks=n,completed=sum(complete),completion_rate=round(sum(complete)/n,10),
                ticks=sum(paid),mean_ticks=round(sum(paid)/n,10),max_ticks=max(paid),
                mean_net=round(fsum(net)/n,10),
                certainty_equivalent=round(-log(fsum(exp(-x) for x in net)/n),10))


class Ledger:
    def __init__(self, policy,budget,items,scope):
        self.policy,self.budget,self.items = policy,budget,items
        self.rejected = {i:() for i in items}
        self.paid = dict.fromkeys(items,0)
        self.done = dict.fromkeys(items,0)
        self.events = {}
        self.steps = []
        self.chain = sha256(canonical([policy,budget,scope])).digest()
        self.entered = {k:set() for k in range(4)}

    def seal(self, body):
        self.chain = sha256(self.chain+canonical(body)).digest()

    def record(self, stage,ids,predictions,judge):
        assert len(set(ids))==len(ids)==len(predictions)
        assert all(i in self.rejected and (not self.done[i]) and
                   self.paid[i]+COSTS[stage]+1<=self.budget and
                   p not in self.rejected[i] and 0<=p<77
                   for i,p in zip(ids,predictions,strict=True))
        receipt = sha256(canonical([ids,predictions])).digest()
        self.seal(['submit',stage,receipt.hex()])
        outcomes = judge.check(ids,predictions,receipt) if ids else []
        for i,p,y in zip(ids,predictions,outcomes,strict=True):
            assert (i,stage) not in self.events
            self.events[i,stage]=(p,y)
            self.entered[stage].add(i)
            self.paid[i] += COSTS[stage]
            self.done[i] = y
            if not y:
                self.rejected[i] += (p,)
        self.seal(['judged',stage,outcomes,[self.paid[i] for i in ids]])
        n,s = len(ids),sum(outcomes)
        self.steps.append(dict(stage=NAMES[stage],entered=n,success=s,failed=n-s,
                               rate=round(s/n,10) if n else None))
        return [i for i,y in zip(ids,outcomes) if not y]

    def output(self):
        totals = summary(list(self.done.values()),list(self.paid.values()))
        assert totals['completed']==sum(x['success'] for x in self.steps)
        assert totals['ticks']==sum(COSTS[k]*len(v) for k,v in self.entered.items())
        assert totals['max_ticks']+1<=self.budget
        return dict(policy=self.policy,budget=self.budget,steps=self.steps,**totals,
                    calls=len(self.events),violations=0,receipt_chain=self.chain.hex())


def contrast(x,y):
    assert x.items==y.items
    shared = x.events.keys()&y.events.keys()
    if (x.policy=='B_once')!=(y.policy=='B_once'):
        shared = set()
    assert all(x.events[j]==y.events[j] for j in shared)
    better = sum(x.done[i]>y.done[i] for i in x.items)
    worse = sum(x.done[i]<y.done[i] for i in x.items)
    return dict(left_only=better,right_only=worse,completed_delta=better-worse,
                ticks_delta=sum(x.paid.values())-sum(y.paid.values()),
                matched_submissions=len(shared))
