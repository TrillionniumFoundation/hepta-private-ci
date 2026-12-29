"""Two-stage replay. The prediction command has no code path to individual labels."""
import argparse
import io
import json
from hashlib import sha1,sha256
from pathlib import Path
import numpy as np
if __package__:
    from . import motion as m
    from .seal import seal
else:
    import motion as m
    from seal import seal

N = 2947
PIN = 'cee381f4edb74029de90370c7aed7ad57a326845241a70ae05edba360bd04d42'
SOURCES = json.loads((m.HERE/'sources.json').read_text())['blobs']


def digest(value):
    return sha256(value).hexdigest()


def jsonbytes(x):
    return (json.dumps(x,allow_nan=False,indent=2,sort_keys=True)+'\n').encode()


def bound(folder,name):
    raw = (folder/name).read_bytes()
    oid,n = SOURCES[name]
    m.require(len(raw)==n and sha1(('blob %d\0'%n).encode()+raw).hexdigest()==oid,'public file digest')
    return raw


def signals(folder):
    x = np.empty((N,128,6),dtype=float)
    i = 0
    for unit in ['total_acc','body_gyro']:
        for axis in 'xyz':
            file = f'test/Inertial Signals/{unit}_{axis}_test.txt'
            v = np.loadtxt(io.BytesIO(bound(folder,file)))
            m.require(v.shape==(N,128) and np.isfinite(v).all(),'signal matrix')
            x[:,:,i] = v
            i += 1
    return x


def tally(ok):
    return int(np.count_nonzero(ok))


def model_seal(patch):
    frozen = (m.HERE/'frozen.json').read_bytes()
    m.require(digest(frozen)==PIN,'frozen file')
    baked = json.loads(frozen)
    live = json.loads(seal(patch))
    m.require(live['inputs']==baked['inputs'],'code pins')
    for size in m.DIMS:
        for name in ('drive','time'):
            for k in ('parent','child','elements','changed','rows'):
                m.require(live['sizes'][size][name][k]==baked['sizes'][size][name][k],'weights')
    return baked


def predict(folder,patch,temp):
    model_seal(patch)
    x = signals(folder)
    cache = {}
    summary = dict(protocol=PIN,windows=len(x),signals=m.digest(x),scores={},field={},predictions={})
    def put(name,values):
        m.require(values.shape==(N,6) and np.isfinite(values).all(),'scores')
        y = m.choose(values).astype('u1')
        order = np.sort(values.astype(float),axis=1)
        gap = order[:,-1]-order[:,-2]
        mask = (gap<=1.e-4)
        cache[name] = y
        summary['scores'][name] = dict(sha256=m.digest(values),near=tally(mask),ties=tally(gap==0))
        return y
    for variant in m.VARIANTS:
        v = m.codes(x,variant)
        expected = m.ideal(v)
        ref = m.score(*expected)
        y = put(variant,ref)
        summary['field'][variant] = dict(codes=m.digest(v),physical={})
        if variant=='both':
            put('integer_drive',v@m.program()[0].T)
        for size in m.DIMS:
            parent,edited,_ = m.edit(patch,size)
            if variant=='both':
                put(size+'_parent',m.pair(*m.project(v,parent)))
            d,t = m.project(v,edited)
            a,b = m.snap(d,t)
            m.require(np.array_equal(a,expected[0]) and np.array_equal(b,expected[1]),'ideal grid mismatch')
            folded = m.score(a,b)
            m.require(np.array_equal(folded,ref),'Q29 scores')
            ev = dict(drive=m.digest(d),time=m.digest(t),drive_error=float(np.max(abs(d-a))),
                      time_error=float(np.max(abs(t-b))),snapped_q29=m.digest(folded),
                      snapped_q29_changed=tally(m.choose(folded)!=y))
            if variant=='both':
                fp = put(size+'_float',m.pair(d,t))
                fixed = put(size+'_q29',m.score(d,t))
                ev.update(raw_q29_vs_f32=tally(fp!=fixed),raw_f32_vs_snap=tally(fp!=y),
                          raw_q29_vs_snap=tally(fixed!=y))
            summary['field'][variant]['physical'][size] = ev
    summary['predictions'] = {name:m.digest(y) for name,y in cache.items()}
    temp.mkdir(parents=True,exist_ok=False)
    with (temp/'predictions.npz').open('xb') as f:
        np.savez(f,**cache)
    with (temp/'commit.json').open('xb') as f:
        f.write(jsonbytes(summary))
    return digest(jsonbytes(summary))


def metrics(labels,prediction,people,primary):
    cm = np.zeros((6,6),dtype=int)
    np.add.at(cm,(labels,prediction),1)
    correct = prediction==labels
    personal = np.array([correct[people==p].mean() for p in np.unique(people)])
    assert_group = labels<3
    is_motion = prediction<3
    binary = is_motion==assert_group
    return dict(n=N,correct=tally(correct),top1=float(correct.mean()),macro=float(np.diag(cm/cm.sum(axis=1,keepdims=True)).mean()),
                confusion=cm.tolist(),mobility_correct=tally(binary),mobility_accuracy=float(binary.mean()),
                mobility_balanced=float(.5*(binary[assert_group].mean()+binary[~assert_group].mean())),
                changed_vs_full=tally(prediction!=primary),subjects=len(personal),
                subject_min=float(personal.min()),subject_mean=float(personal.mean()),
                subject_median=float(np.median(personal)),subject_max=float(personal.max()))


def evaluate(folder,temp,commit):
    raw = (temp/'commit.json').read_bytes()
    m.require(digest(raw)==commit,'prediction commitment')
    document = json.loads(raw)
    m.require(document['protocol']==PIN,'freeze id')
    cache = {}
    with np.load(temp/'predictions.npz',allow_pickle=False) as archive:
        m.require(set(archive.files)==set(document['predictions']),'variant list')
        for name,pin in document['predictions'].items():
            y = archive[name]
            m.require(m.digest(y)==pin and y.dtype=='u1' and y.shape==(N,) and y.max()<6,'prediction binding')
            cache[name] = y
    catalog = [s.split() for s in bound(folder,'activity_labels.txt').decode().splitlines()]
    m.require(catalog==[[str(i+1),k] for i,k in enumerate(m.LABELS)],'label mapping')
    labels = np.loadtxt(io.BytesIO(bound(folder,'test/y_test.txt')),dtype='i4')-1
    people = np.loadtxt(io.BytesIO(bound(folder,'test/subject_test.txt')),dtype='i4')
    m.require(labels.shape==people.shape==(N,) and np.array_equal(np.unique(labels),np.arange(6))
              and len(np.unique(people))==9,'official holdout')
    return dict(protocol=PIN,predictions=commit,results={
        name:metrics(labels,y,people,cache['both']) for name,y in cache.items()})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='stage',required=True)
    for key in ('predict','evaluate'):
        t = sub.add_parser(key)
        t.add_argument('source',type=Path)
        t.add_argument('temp',type=Path)
    sub.choices['predict'].add_argument('patch',type=Path)
    sub.choices['evaluate'].add_argument('commit')
    args = p.parse_args()
    if args.stage=='predict':
        print(predict(args.source,args.patch,args.temp))
    else:
        print(jsonbytes(evaluate(args.source,args.temp,args.commit)).decode(),end='')


if __name__=='__main__':
    main()
