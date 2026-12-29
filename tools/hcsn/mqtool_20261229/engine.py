"""CPU four-hop HCSN. Sparse snapshots keep the actual value columns from stage one."""
from hashlib import sha256
import math
from pathlib import Path
import numpy as np

from ..multihop_20261229.facts import D,HOPS,PAGES,CAPACITY,START,check,number,codes
from ..multihop_20261229.physical import Resident,block,destination,GAIN
from ..mqtext_20261228.frontend import Parser

ROOT=Path(__file__).resolve().parents[3]
PARENT='d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66'
POS,NEG=1090987246,3238470894   # object.hepta binary32 payload words
ENTRY=np.dtype([('index','<u2'),('subject','<u4'),('relation','<u2'),('words','<u4',(32,))])


def sha(raw):
    return sha256(raw).hexdigest()


class PortableWriter:
    """Unsigned binary32 implementation of object_row, checked by Resident.overwrite."""
    def emit(self,targets):
        x=np.asarray(targets,dtype='<u8')[:,None]
        bit=(x>>np.arange(32,dtype='<u8'))&1
        return np.where(x==0,0,np.where(bit,POS,NEG)).astype('<u4').view('<f4')


def identifiers(rows):
    check(type(rows) is list and len(rows)<=CAPACITY,'expected a list of at most 6144 triples')
    objects={}
    for t in rows:
        check(type(t) is list and len(t)==3,'expected [subject, relation, object]')
        key=number(t[0],'Q'),number(t[1],'P')
        check(key not in objects,'duplicate subject and relation')
        objects[key]=number(t[2],'Q')
    return {i:(*key,objects[key]) for i,key in enumerate(sorted(objects))}


def patch(slots,ops):
    """Plan an atomic batch. Resolve removals before reserving new slots."""
    check(type(ops) is list and 0<len(ops)<=2*CAPACITY,'nonempty list of edits required')
    active={(s,r):i for i,(s,r,v) in slots.items()}
    result=slots.copy()
    seen=set()
    pending={}
    for item in ops:
        check(type(item) is list and len(item) in (3,4),'edit fields')
        op=item[0]
        check(op in ('add','replace','delete') and len(item)==(3 if op=='delete' else 4),
              'expected add, replace, or delete with Q/P IDs')
        key=number(item[1],'Q'),number(item[2],'P')
        check(key not in seen,'one operation per key in each batch')
        seen.add(key)
        if op=='delete':
            check(key in active,'cannot delete an absent key')
            del result[active[key]]
        else:
            v=number(item[3],'Q')
            if op=='add':
                check(key not in active,'key already exists')
                pending[key]=v
            else:
                check(key in active,'cannot replace an absent key')
                i=active[key]
                check(slots[i][2]!=v,'unchanged value')
                result[i]=(*key,v)
    check(len(result)+len(pending)<=CAPACITY,'capacity exceeded')
    free=iter(sorted(set(range(CAPACITY))-result.keys()))
    for key in sorted(pending):
        result[next(free)]=(*key,pending[key])
    return result


def lexicon(spec):
    check(type(spec) is dict and set(spec)=={'entities','relations'},'lexicon schema')
    for field,tag in (('entities','Q'),('relations','P')):
        values=spec[field]
        check(type(values) is list and 0<len(values)<=100000,'lexicon list')
        for row in values:
            check(type(row) is list and len(row)==2 and type(row[0]) is str and
                  0<len(row[0].strip())<=256,'name and identifier required')
            number(row[1],tag)
    return Parser(spec['entities'],spec['relations'])


def unpack(raw):
    check(type(raw) is bytes and len(raw)<=CAPACITY*ENTRY.itemsize and
          len(raw)%ENTRY.itemsize==0,'snapshot size')
    frame=np.frombuffer(raw,dtype=ENTRY)
    slots={}
    last=-1
    seen=set()
    for entry in frame:
        idx,s,r=map(int,(entry['index'],entry['subject'],entry['relation']))
        check(last<idx<CAPACITY and s>0 and r>0 and (s,r) not in seen,'slot order or key')
        bits=entry['words']
        check(np.all((bits==POS)|(bits==NEG)),'invalid output weight word')
        obj=sum(1<<k for k,x in enumerate(bits) if int(x)==POS)
        check(obj!=0,'reserved null')
        slots[idx]=(s,r,obj)
        seen.add((s,r))
        last=idx
    return slots


class Physical:
    def __init__(self,kit=ROOT):
        self.model=Resident(kit)
        check(self.model.parent==PARENT,'wrong base model')
        self.writer=PortableWriter()
        self.reset()

    def reset(self):
        layout=self.model.configure([(1,1)])
        self.model.output_columns=CAPACITY
        self._keys([0],{})
        self.slots={}
        self.layout=layout

    def _keys(self,changed,new):
        if not changed:
            return 0
        # Change only the 32 entity coefficients, 16 relation coefficients and
        # the bias for one row at the same page in each of the four stages.
        at=np.array(changed,dtype=int)
        tags=[new.get(i,(0,0,0))[:2] for i in changed]
        subjects=codes([s for s,r in tags],32)
        relations=codes([r for s,r in tags],16)
        enabled=np.array([s!=0 for s,r in tags])
        subjects[~enabled]=0
        relations[~enabled]=0
        for g in range(HOPS):
            src=START+32*g
            rel=1+16*g
            norm=np.float32(GAIN*math.sqrt((512+64+32*(g+1))/D+1e-6))
            for page in range(PAGES):
                idx=(at//D==page)
                if not np.any(idx):
                    continue
                rows=at[idx]%D
                i=g*PAGES+page
                w=self.model.tensors[block(i,'drive.weight')]
                b=self.model.tensors[block(i,'drive.bias')]
                w[rows,src:src+32]=norm*subjects[idx]
                w[rows,rel:rel+16]=norm*relations[idx]
                b[rows]=np.where(enabled[idx],-47*GAIN,-GAIN)
        return len(changed)*HOPS*49

    def install(self,new):
        changed=sorted(i for i in self.slots.keys()|new.keys() if self.slots.get(i)!=new.get(i))
        changed_keys=[i for i in changed if i not in new or i not in self.slots or
                      self.slots[i][:2]!=new[i][:2]]
        key_count=self._keys(changed_keys,new)
        values=[new.get(i,(0,0,0))[2] for i in changed]
        _,stats=self.model.overwrite(changed,values,self.writer)
        self.slots=new.copy()
        return dict(slots=len(changed),key_fields_written=key_count,
                    output_fields_written=stats['field_writes'],output_changed=stats['changed'])

    def frame(self):
        data=np.zeros(len(self.slots),dtype=ENTRY)
        indices=sorted(self.slots)
        data['index']=indices
        data['subject']=[self.slots[i][0] for i in indices]
        data['relation']=[self.slots[i][1] for i in indices]
        for page in range(PAGES):
            subset=data['index']//D==page
            if not np.any(subset):
                continue
            cols=data['index'][subset]%D
            for g in range(HOPS):
                w=self.model.tensors[block(g*PAGES+page,'out.weight')][destination(g)]
                words=w[:,cols].T.view('<u4')
                if g:
                    check(np.array_equal(words,data['words'][subset]),'stage disagreement')
                else:
                    data['words'][subset]=words
        raw=data.tobytes()
        check(unpack(raw)==self.slots,'snapshot readback')
        return raw

    def query_many(self,queries):
        check(isinstance(queries,(tuple,list)) and len(queries)>0,'queries')
        paths=[]
        for start,rels in queries:
            check(isinstance(rels,(tuple,list)) and 1<=len(rels)<=HOPS,'one to four relations')
            paths.append((number(start,'Q'),tuple(number(r,'P') for r in rels)))
        # The only answer-producing operation. No data-dependent Python lookups.
        values,digests=self.model.evaluate(paths)
        check(len(self.model.used)==208,'incomplete resident forward')
        result=[]
        for (start,rels),ids in zip(paths,values,strict=True):
            full=len(ids)==len(rels)
            result.append(dict(start='Q'+str(start),relations=['P'+str(r) for r in rels],
                               status='ok' if full else 'unresolved',
                               trace=['Q'+str(v) for v in ids],answer='Q'+str(ids[-1]) if full else None))
        return result,digests

    def ask(self,parser,question):
        parsed=parser.explain(question)
        if parsed['reason'] or len(parsed['relations'])>HOPS:
            return dict(status='declined',reason=parsed['reason'] or 'over_limit',answer=None)
        return self.query_many([(parsed['start'],parsed['relations'])])[0][0]
