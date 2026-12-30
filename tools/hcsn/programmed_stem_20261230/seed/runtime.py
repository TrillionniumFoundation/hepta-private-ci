"""One process, explicit episodes, no external action adapter and no model downloads."""
from pathlib import Path
from dataclasses import dataclass,replace
from datetime import datetime
from hashlib import sha256
import json,sys,tempfile,threading
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
_paths=sys.path[:]
tmp=tempfile.tempdir
sys.path.insert(0,str(ROOT))
from seed.bundle import inputs
LOCK=inputs()[0]
from seed.sense import coded,observe,integers,Digit,need
from seed.field import Reader,identity,N,proposal
from context_edit import gate
from bilingual.lex import LABELS
from bilingual_slots.strict import strict_parse
from cue_organ.emit import render
try:
    from composition.model import Program
    from fact_cell.journal import replay
    sys.path.insert(0,str(ROOT/'table_where'))
    from where import Reader as Conditions,Visible
    from finite import Values
finally:
    tempfile.tempdir=tmp
    sys.path[:]=_paths


def pack(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


@dataclass(frozen=True)
class Profile:
    table:bytes
    augmented:bool=False
    revision:int=0

    def matrix(self):
        return np.frombuffer(self.table,dtype='i1').reshape(N,6)


def sound_time(body):
    # Only a four-digit clock cue. The date and local timezone must travel separately.
    date=body.get('date')
    clock=body.get('time')
    if not date or not clock or len(clock)!=5 or clock[2]!=':':return ()
    check=datetime.fromisoformat(date+'T'+clock)
    need(body['timezone']=='UTC' and check.isoformat()+'Z'==body['start_utc'])
    ds=tuple(int(i) for i in clock.replace(':',''))
    key=sha256(pack(body)).digest()[:16]
    tracks=render(key,ds,with_speech=True)
    return tuple(t._replace(body=t.body.replace(b'2027-02-01',date.encode('ascii')))
                 if t.which in ('zh','en') else t for t in tracks)


class Stem:
    def __init__(self):
        self.lock=threading.RLock()
        self.profile=Profile(bytes(6*N))
        self.epoch=0
        self.experimental=False
        self.digit=Digit()
        self.table=Reader()
        self.where=Conditions()
        self.facts=replay(ROOT/'fact_cell',0)
        self.memo={}
        self.program=Program()
        self.context=gate.verify()
        self.rollbacks=[]
        self.receipts={}
        self.basis=self._basis()

    def _basis(self):
        digest,_=inputs()
        need(digest==LOCK)
        return sha256(pack([self.context,digest])).hexdigest()

    def state(self):
        with self.lock:
            w=self.profile
            readout=self.digit.child_hash if w.augmented else self.digit.parent_hash
            facts=sha256(self.facts.canonical().astype('<i8').tobytes()).hexdigest()
            h=sha256(pack([self.basis,identity(w.matrix()),readout,facts])).hexdigest()
            return dict(epoch=self.epoch,model=h,table=identity(w.matrix()),sensors=readout,
                        facts=facts,revision=w.revision,experimental=self.experimental)

    def daughter(self,*,experimental=False):
        # A daughter inherits an immutable weight snapshot, not the parent's in-flight requests.
        with self.lock:
            need(type(experimental)==bool)
            child=Stem()
            need(child.basis==self.basis)
            child.profile=self.profile
            child.facts=self.facts
            child.experimental=experimental or self.experimental
            return child

    def advance(self,which,expected):
        with self.lock:
            need(type(expected)==dict and pack(expected)==pack(self.state()))
            need(self._basis()==self.basis)
            old=self.profile
            if which=='table':
                need(self.experimental)
                raw=(ROOT/'table_writer/HOLDOUT.json').read_bytes()
                need(sha256(raw).hexdigest()=='77c22a72ce06d232529f1a8c9f26c47c108790a03be084efa1dc6be1b081818c')
                report=json.loads(raw)['results']['zero_any_loss']
                next_field=proposal()
                need(report['primary'] and report['weights']==identity(next_field))
                new=replace(old,table=next_field.tobytes())
            elif which=='sensor_lab':
                # Visible only in a caller-selected experimental fork, not an execution policy.
                need(self.experimental)
                before=self.digit.classify(coded(1),False)
                after=self.digit.classify(coded(1),True)
                need((before>=0).sum()==9 and after.tolist()==list(range(10)))
                new=replace(old,augmented=True)
            elif which=='fact_step':
                new=replace(old,revision=old.revision+1)
            elif which=='rollback':
                need(len(self.rollbacks)>0)
                new=self.rollbacks[-1]
            else: raise ValueError('unknown change')
            need(new!=old)
            facts=self.facts if new.revision==old.revision else replay(ROOT/'fact_cell',new.revision)
            if which=='rollback':self.rollbacks.pop()
            else:self.rollbacks.append(old)
            self.profile=new
            self.facts=facts
            self.epoch+=1
            self.receipts.clear()
            return self.state()

    def _sheet(self,o):
        q,h,t=o['text'],o['columns'],o['types']
        if len(self.table.base.cache)>=4096:self.table.base.cache.clear()
        need(type(h)==type(t)==list and len(h)==len(t) and 1<=len(h)<=128)
        need(all(type(x)==str and 0<len(x)<=128 for x in h) and all(x in ('text','real') for x in t))
        item=self.table.code(q,h,t)
        op,j=self.table.run(item,self.profile.matrix())
        rows=o.get('rows')
        if 'rows' in o:
            need(type(rows)==list and 1<=len(rows)<=1024 and len(rows)*len(t)<=16384)
            need(all(type(r)==list and len(r)==len(t) and all(
                type(v) in (int,str) and 1<=len(str(v))<=256 for v in r) for r in rows))
        visible=Visible(h,t,rows) if rows is not None else None
        structure=self.where.extract(q,h,t,op,j,visible)
        op,col,filters=structure
        if op<0 or col<0:return dict(kind='table',status='review')
        value=None
        reason='headers_only'
        if visible is not None:
            result,reason=Values(t,rows).attempt(structure)
            if reason is None:
                if result[0]=='bag':
                    value=dict(kind='bag',type=result[1],items=[str(s) for s in result[2]])
                else:value=dict(kind='scalar',fraction=str(result[1]))
        return dict(kind='table',status='candidate' if value else 'review',operator=self.table.base.w['classes'][op],
                    column=col,filters=[list(z) for z in filters],role=item[2],prior_column=j,value=value,reason=reason)

    def _infer(self,o):
        need(type(o)==dict)
        if 'pen' in o:
            need(set(o)=={'pen','grid','pcm'})
            x=observe(o['pen'],o['grid'],o['pcm'])
        elif 'q24' in o:
            need(set(o)=={'q24'})
            x=integers(o['q24'],(3,384),-(1<<24),1<<24).astype('<i4')[:,None,:]
        else:
            need(type(o.get('text'))==str and 1<=len(o['text'])<=1800 and o['text'].strip())
            if set(o) in ({'text','columns','types'},{'text','columns','types','rows'}):return self._sheet(o)
            need(set(o)<={'text','now','timezone'} and all(type(v)==str and len(v)<=1800 for v in o.values()))
            if len(self.program.cache)>=4096:self.program.cache.clear()
            actions=self.program.predict([o['text']])[0]
            if actions is not None:return dict(kind='sequence',status='symbolic',actions=list(actions))
            f=self.facts.ask(o['text'],self.memo)
            if f['status']!='unparsed':return dict(kind='fixture_fact',**f)
            idx=gate.classify(o['text'])['index']
            if idx<0:return dict(kind='unresolved',status='review')
            task=LABELS[idx]
            if idx==6:return dict(kind='intent',label=task,status='partial')
            parsed=strict_parse(task,o['text'],now=o.get('now'),timezone=o.get('timezone'))
            return dict(kind='intent',label=task,status=parsed['status'],draft=parsed['draft'])
        d=int(self.digit.classify(x,self.profile.augmented)[0])
        return dict(kind='sensors',status='candidate' if d>=0 else 'conflict',digit=d if d>=0 else None,
                    association='caller_supplied')

    def run(self,o):
        with self.lock:
            answer=self._infer(o)
            stamp=self.state()
            return dict(**stamp,prediction=answer,authority='DENY_ALL',external_actions=0)

    def cue(self,o):
        with self.lock:
            x=self._infer(o)
            need(x.get('label')=='alarm_set' and x['status']=='draft' and x['draft']['timezone']=='UTC')
            tracks=sound_time(x['draft'])
            need(len(tracks)==7)
            for t in tracks:
                if t.which in ('zh','en'):
                    repeat=self._infer(dict(text=t.body.decode(),timezone='UTC'))
                    need(repeat.get('draft')==x['draft'])
            return tracks

    def issue(self,key,o):
        with self.lock:
            need(type(key)==str and 1<=len(key)<=96 and key not in self.receipts and len(self.receipts)<256)
            out=self.run(o)
            # A local opaque object binds one issuance to one instance and one epoch.
            token=object()
            self.receipts[key]=(token,pack(out))
            return token,out

    def consume(self,key,token,record):
        with self.lock:
            saved=self.receipts.get(key)
            need(saved is not None and saved[0] is token and saved[1]==pack(record))
            del self.receipts[key]
            return json.loads(saved[1])['prediction']
