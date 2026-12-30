"""Offline, CPU-only digit specialization. No training corpus or target labels needed."""
import argparse
import json
from pathlib import Path
import zlib
import numpy as np
from digit_pipeline import pipeline as p
from digit_pipeline.pipeline import ENGINE, Record, check, tag, opt

PACK='dcf829c32d198dba62b6c2ce4e9b9b877ad4a96d3ae0514737c911fe4e2cf6df'
BIAS='00889f873475de9410d1d613dd6715d99398027687c3b7b9ee00b6d9f2d39f6a'


def unpack(b):
    check(tag(b)==PACK,'support pack mismatch')
    t=np.frombuffer(zlib.decompress(b),'i1').reshape(3823,63)
    a=np.pad(t.astype('i2'),((0,0),(1,0)))
    check(np.ptp(a,axis=1).max()<=16)
    return a.reshape(-1,8,8)


class Offline(p.Pipeline):
    def __init__(self,variant='inherited'):
        check(variant in ('inherited','balanced'))
        self.variant=variant
        for file,want in p.PINS.items():
            check(tag((ENGINE/file).read_bytes())==want,'unexpected source or model lock: '+file)
        check(opt.identity()==json.loads((ENGINE/'optical/LOCK.json').read_text()))
        path=ENGINE/'weights/paired.npz'
        parent=opt.PenHead.load(path)
        self.pen=p.NativeHead.from_checkpoint(path)
        ref=json.loads((ENGINE/'optical/RESULTS.json').read_text())
        key=ref['fields']['inherited_clock']
        check(parent.digest()==ref['reads']['inherited']['source'])
        xy,_=opt.recover(parent)
        img,y=opt.rasterize(xy,parent.labels)
        c=opt.embed(img,'clock')
        x=opt.embed(unpack((ENGINE/'standalone/keys.i8.z').read_bytes()),'clock')
        check(opt.fingerprint(x,c,y)==key['key_fingerprint'],'optical address mismatch')
        if variant=='inherited':
            raw=(ENGINE/'optical/weights/inherited.f32').read_bytes()
            check(tag(raw)==key['field_sha256'])
            model=tag(raw)
        else:
            params=(ENGINE/'optical_balance/RESTORED.json').read_bytes()
            check(tag(params)==BIAS)
            b=json.loads(params)
            self.bias=np.array(b['bias'])
            raw=(ENGINE/'optical_balance/weights/balanced.f32').read_bytes()
            check(tag(raw)==b['field'] and abs(self.bias.sum())<1e-11)
            model=tag(p.encode([key['key_fingerprint'],b['field'],BIAS]))
        field=np.frombuffer(raw,'<f4').reshape(3823,10)
        check(np.isfinite(field).all() and abs(field.sum(1)-1).max()<1e-6)
        self.optical=(c,y,x,field)
        self.audio,self.voice_weights=p.sound.load(p.sound.HERE)
        self.models=dict(pen=parent.digest(),optical=model,voice=self.audio['summary']['full']['sha256'])

    def scores(self,images):
        grid=np.stack([p.sensor('optical',a) for a in images])
        if self.variant=='inherited':
            return opt.apply(self.optical,grid)
        c,y,x,v=self.optical
        q=opt.embed(grid,'clock')
        seed=opt.probability(opt.scores(q,c,y)+self.bias)
        r=q@x.T
        ids=np.argsort(-r,axis=1,kind='stable')[:,:12]
        w=opt.probability(np.take_along_axis(r,ids,axis=1))
        return .25*seed+.75*(w[:,:,None]*v[ids]).sum(1)

    def observe(self,records):
        if self.variant=='inherited':
            return super().observe(records)
        check(type(records) in (tuple,list) and 1<=len(records)<=512)
        check(all(type(r) is Record and any(getattr(r,k) is not None for k in p.MODES) for r in records))
        out=[{} for r in records]
        other=[i for i,r in enumerate(records) if r.pen is not None or r.voice is not None]
        if other:
            ev=super().observe([Record(pen=records[i].pen,voice=records[i].voice) for i in other])
            for i,row in zip(other,ev,strict=True):
                out[i]=row
        which=[i for i,r in enumerate(records) if r.optical is not None]
        if which:
            imgs=[p.sensor('optical',records[i].optical) for i in which]
            for i,img,s in zip(which,imgs,self.scores(imgs),strict=True):
                out[i]['optical']=p.evidence('optical',img,s,self.models['optical'])
        return out


def authored():
    from pen_cell import prototypes
    from voice_output import synthesize
    xy,labels=prototypes(True)
    ids=[np.flatnonzero(labels==j)[0] for j in range(10)]
    imgs,_=opt.rasterize(xy[ids],labels[ids])
    return [Record(50*(xy[i]+1),imgs[2*d+1],synthesize(d)) for d,i in enumerate(ids)]


def demo(model):
    rows=authored()
    out=[]
    for d,obs in enumerate(model.observe(rows)):
        r=p.combine(obs)
        check(model.verify(rows[d],r))
        out.append([d,*[obs[k]['leader'] for k in p.MODES],r['views'][r['selected']]['accepted_digit']])
    return dict(example='authored digits, no holdout',variant=model.variant,
        columns=['written',*p.MODES,'offline_proposal'],rows=out,authority='DENY_ALL',executed=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--demo',action='store_true')
    cli.add_argument('--variant',choices=['inherited','balanced'],default='inherited')
    for k in p.MODES:
        cli.add_argument('--'+k,type=Path)
    a=cli.parse_args()
    if a.demo==any(getattr(a,k) is not None for k in p.MODES):
        cli.error('choose --demo or at least one input file, exclusively')
    model=Offline(a.variant)
    if a.demo:
        print(json.dumps(demo(model),indent=1))
    else:
        inputs={k:(p.read_wave(path) if k=='voice' else json.loads(path.read_bytes()))
                for k in p.MODES if (path:=getattr(a,k)) is not None}
        r=Record(**inputs)
        report=model(r)
        model.verify(r,report)
        print(p.encode(report).decode())
