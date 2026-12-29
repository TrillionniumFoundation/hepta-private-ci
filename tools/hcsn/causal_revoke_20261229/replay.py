"""Pinned one-event counterfactual replay, no persistent host or effect authority."""
from dataclasses import dataclass, field
import io
import json
from time import perf_counter_ns
import numpy as np

from inputs import (HERE, BASE, MEM, Q, Kernel, Native, Readout, canonical, check,
                    digest, identity, recipe, sha, verified_model)

FROZEN='562a90902686c5b9ae981aead571ea89d4b8362537e38e9f717e4f4bf33201ad'
PAIR=('MEM','PRED')


def check_source():
    text=(HERE/'FREEZE.sha256').read_bytes()
    check(sha(text)==FROZEN,'frozen dependencies')
    for line in text.decode().splitlines():
        h,p=line.split('  ',1)
        check(sha((HERE/p).read_bytes())==h,'source '+p)


def accept_patch(patch,parent,profile,event,previous,key,available=True):
    check(available, 'missing deterministic recipe')
    check(patch['profile']==profile, 'edit profile')
    check(patch['source']==identity(event), 'edit source')
    check(patch['parent']==digest(parent), 'edit parent')
    check(patch['dependency']==previous and patch['key']==digest(key),'edit dependency')


def validate(data,blocked):
    check(len(data)==12 and list(range(1,13))==[x['seq'] for x in data], 'event order')
    check(len({x['record'] for x in data})==len(data)
          and all(r['stream']==data[0]['stream'] for r in data), 'mixed or duplicate')
    check(blocked<={row['source'] for row in data}, 'unknown source')


@dataclass
class Snapshot:
    head: np.ndarray
    state: np.ndarray | None = None
    cursor: int = 0
    history: list = field(default_factory=list)
    slots: dict = field(default_factory=lambda:{k:None for k in PAIR})
    edits: list = field(default_factory=list)
    version: str = 'base'

    def summary(self):
        return dict(head=digest(self.head), state=None if self.state is None else digest(self.state),
                    cursor=self.cursor, history=self.history, slots=self.slots, edits=self.edits,
                    version=self.version)

    def slot(self,key,values,record,version,kernel):
        item=self.slots[key]
        prev=None if item is None else (tuple(item['first']),tuple(item['last']))
        bits=kernel.step(prev,'WRITE',tuple(values))
        old=values if item is None else item['first']
        check(bits==(tuple(old),tuple(values)),'slot identity')
        ref=[record['seq'],record['record'],version]
        self.slots[key]=dict(first=list(bits[0]),last=list(bits[1]),
                             first_ref=ref if item is None else item['first_ref'],last_ref=ref)

    def view_filter(self,blocked,kernel):
        # Historical outputs are merely filtered. Recurrence, weight edits
        # and retained outputs are deliberately NOT recomputed in this control.
        out=Snapshot(self.head.copy(),self.state.copy(),self.cursor,
                     edits=list(self.edits),version=self.version)
        for item in self.history:
            if item['source'] in blocked:
                continue
            out.history.append(item)
            for name in PAIR:
                out.slot(name,item['outputs'][name],item,item['version'],kernel)
        return out


class Replay:
    def __init__(self,tmp):
        check_source()
        self.m=verified_model('0.1B')
        self.initial=self.m.head.copy()
        self.ci=verified_model('0.1B','ci').head.copy()
        self.core=Native(tmp)
        self.read=Readout(tmp)
        self.slot=Kernel(tmp)
        self.profile=identity(dict(freeze=FROZEN,numpy=np.__version__,layout='B1-T1-sequential-v1',
                  code=sha((HERE/'replay.py').read_bytes()),
                  initial=digest(self.initial),ci=digest(self.ci),gain=float(self.m.gain),
                  kernels=[x['artifact_sha256'] for x in
                           (self.core.report,self.read.report,self.slot.info)]))
        self.operations=0

    def meters(self):
        return dict(events=self.operations,body_calls=self.core.report['calls'],
                    body_pairs=self.core.report['pairs'],read_calls=self.read.report['calls'],
                    checked_outputs=self.read.report['checked_scores'],slot_calls=self.slot.calls)

    def timed(self,fn):
        meters=self.meters()
        start=perf_counter_ns()
        result=fn()
        elapsed=perf_counter_ns()-start
        diff={k:v-meters[k] for k,v in self.meters().items()}
        return result,dict(ns=elapsed,**diff)

    def consume(self,root,event):
        key,state=self.m.run(np.asarray(event['x'],np.float32).reshape(1,1,32),
                             state=root.state,native=self.core)
        self.operations+=1
        q=self.read(key[0],root.head)[0]
        return key[0],state,q

    def apply(self,s,event,available=True):
        seq=event['seq']
        if seq==3:
            check(s.version=='base' and digest(s.head)==digest(self.initial),'static transition')
            s.head=self.ci.copy()
            s.version='ci_prior'
        key,state,q=self.consume(s,event)
        outputs={'MEM':q[1].tolist(),'PRED':q[2].tolist()}
        record=dict(seq=seq,source=event['source'],record=event['record'],version=s.version,
                    head=digest(s.head),state=digest(state),key=digest(key),all_scores=digest(q),
                    input=identity(event),outputs=outputs)
        for name in PAIR:
            s.slot(name,outputs[name],event,s.version,self.slot)
        s.state=state
        s.history.append(record)
        if seq in (4,5,9):
            check(available,'missing deterministic recipe')
            new,details=recipe(s.head,key,outputs,seq)
            patch=dict(source=identity(event),seq=seq,parent=digest(s.head),profile=self.profile,
                       key=digest(key),dependency=identity(s.history),child=digest(new),**details)
            accept_patch(patch,s.head,self.profile,event,identity(s.history),key,available)
            s.head=new
            s.edits.append(patch)
            s.version='derived-'+str(seq)+'-'+patch['child']

    def envelope(self,s,data):
        # The experiment checkpoints only the original, fully observed prefix.
        check(s.state is not None and len(s.history)==s.cursor and
              [x['input'] for x in s.history]==[identity(r) for r in data[:s.cursor]],'checkpoint prefix')
        meta=dict(snapshot=s.summary(),prefix=identity(data[:s.cursor]),profile=self.profile)
        buf=io.BytesIO()
        np.savez(buf,head=s.head,state=s.state,metadata=np.frombuffer(canonical(meta),dtype='u1'))
        return buf.getvalue()

    def restore(self,raw,pin,data,blocked):
        validate(data,blocked)
        check(sha(raw)==pin,'checkpoint pin')
        with np.load(io.BytesIO(raw),allow_pickle=False) as f:
            check(set(f.files)=={'head','state','metadata'},'envelope')
            meta=json.loads(f['metadata'].tobytes())
            state,head=f['state'],f['head']
        check(meta['profile']==self.profile,'numeric or model profile')
        rec=meta['snapshot']
        p=rec['cursor']
        check(type(p) is int and 0<p<=len(data) and meta['prefix']==identity(data[:p]),'wrong prefix')
        check(not any(r['source'] in blocked for r in data[:p]),'tainted prefix')
        check(state.shape==(24,2,1,1024) and state.dtype==np.int64 and
              state.min()>=0 and state.max()<=Q and digest(state)==rec['state'],'state')
        check(head.shape==self.initial.shape and head.dtype==np.float32 and
              np.isfinite(head).all() and digest(head)==rec['head'],'head')
        check([x['input'] for x in rec['history']]==[identity(r) for r in data[:p]],'stale inputs')
        expected='base' if p<3 else 'ci_prior'
        parent=digest(self.ci if p>=3 else self.initial)
        check([edit['seq'] for edit in rec['edits']]==[i for i in (4,5,9) if i<=p],
              'edit schedule')
        for patch in rec['edits']:
            i=patch['seq']
            check(patch['parent']==parent and patch['profile']==self.profile
                  and patch['dependency']==identity(rec['history'][:i])
                  and patch['source']==identity(data[i-1])
                  and patch['key']==rec['history'][i-1]['key'],'patch lineage')
            parent=patch['child']
            expected='derived-'+str(i)+'-'+parent
        check(rec['version']==expected and digest(head)==parent,'stale version')
        for k in PAIR:
            row=rec['slots'][k]
            for field,item in [('first',rec['history'][0]),('last',rec['history'][-1])]:
                check(row[field]==item['outputs'][k] and
                      row[field+'_ref']==[item['seq'],item['record'],item['version']],'stale slot')
        return Snapshot(head,state,p,rec['history'],rec['slots'],rec['edits'],rec['version'])

    def reconstruct(self,data,blocked,*,checkpoint=None,capture=None,stop=12,available=True):
        validate(data,blocked)
        if checkpoint is None:
            root=Snapshot(self.initial.copy())
        else:
            root=self.restore(*checkpoint,data,blocked)
        check(root.cursor<=stop<=len(data),'cursor scope')
        for event in data[root.cursor:stop]:
            if event['source'] not in blocked:
                self.apply(root,event,available)
            root.cursor=event['seq']
            if capture is not None and root.cursor in (4,8):
                payload=self.envelope(root,data)
                capture[root.cursor]=(payload,sha(payload))
        return root
