"""Two-stage cross-cohort prediction replay. No access to new labels in predict()."""
import argparse
import csv
from hashlib import sha1,sha256
from importlib.util import module_from_spec,spec_from_file_location
import io
import json
from pathlib import Path
import numpy as np
if __package__:
    from . import motion2 as m
    from .seal import seal
else:
    import motion2 as m
    from seal import seal

PIN = 'fd4e2161cc4f1c380dc5b923c7e9e44c9f1cff94c24b306b8dc53ea6abb1b39c'
N = {'train':7352,'test':2947}
SOURCES = json.loads((m.HERE/'sources.json').read_bytes())['blobs']
LANES = 256


def digest(raw):
    return sha256(raw).hexdigest()


def jsonbytes(doc):
    return (json.dumps(doc,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()


def require(ok,note):
    m.require(ok,note)


def tally(mask):
    return int(np.count_nonzero(mask))


def check_freeze(patch):
    frozen = (m.HERE/'frozen.json').read_bytes()
    require(digest(frozen)==PIN,'V2 pin')
    live = json.loads(seal(patch))
    expected = json.loads(frozen)
    require(live['inputs']==expected['inputs'],'V2 inputs')
    for size in m.DIMS:
        for v in ['main','shared_clock']:
            for site in ['drive','time']:
                for key in ['child','parent','elements','changed','rows']:
                    require(expected['sizes'][size][v][site][key]==live['sizes'][size][v][site][key],
                            'V2 installations')


def first(path):
    for name,pin in json.loads((m.HERE/'v1.json').read_bytes()).items():
        require(digest((path/name).read_bytes())==pin,'V1 file')
    spec = spec_from_file_location('frozen_first',path/'motion.py')
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def get(folder,name):
    buf = (folder/name).read_bytes()
    oid,n = SOURCES[name]
    require(len(buf)==n and sha1(('blob %d\0'%n).encode()+buf).hexdigest()==oid,'file binding')
    return buf


def signals(folder,split):
    out = np.empty((N[split],128,6))
    for j,field in enumerate(['total_acc','body_gyro']):
        for k,axis in enumerate('xyz'):
            name = f'{split}/Inertial Signals/{field}_{axis}_{split}.txt'
            a = np.loadtxt(io.BytesIO(get(folder,name)))
            require(a.shape==(len(out),128) and np.isfinite(a).all(),'sensor layout')
            out[:,:,3*j+k] = a
    return out


def feature_matrix(model,x,variant):
    return np.vstack([model.codes(x[j:j+LANES],variant) for j in range(0,len(x),LANES)])


def physical(model,v,patch):
    pieces = [model.project(v[j:j+LANES],patch) for j in range(0,len(v),LANES)]
    return tuple(np.concatenate(blocks,axis=0) for blocks in zip(*pieces))


def overlap(a,b):
    def windows(x):
        return {digest(v.tobytes()) for v in x}
    aa,bb = windows(a),windows(b)
    return dict(distinct_train=len(aa),distinct_test=len(bb),cross_windows=len(aa&bb))


def split_predictions(x,patch,v1):
    record = dict(scores={},predictions={},field={},n=len(x),source=m.digest(x))
    cache = {}
    def put(name,values):
        require(values.shape==(len(x),6) and np.isfinite(values).all(),'score layout')
        p = m.choose(values).astype('u1')
        order = np.sort(values.astype(float),axis=1)
        gap = order[:,-1]-order[:,-2]
        cache[name] = p
        record['predictions'][name] = m.digest(p)
        record['scores'][name] = dict(scores=m.digest(values),near=tally(gap<=1.e-4),tie=tally(gap==0))
        return p
    patches = {}
    for key in ['both','shared_clock','v1']:
        patches[key] = {}
        for size in m.DIMS:
            if key=='v1':
                patches[key][size] = v1.edit(patch,size)[1]
            else:
                patches[key][size] = m.edit(patch,size,key)[1]
    for variant in [*m.VARIANTS,'v1']:
        older = variant=='v1'
        model = v1 if older else m
        v = feature_matrix(model,x,'both' if older else variant)
        expected = v1.ideal(v) if older else m.ideal(v,variant)
        s = model.score(*expected)
        y = put(variant,s)
        info = dict(codes=m.digest(v),physical={})
        record['field'][variant] = info
        if variant=='both':
            put('drive',v@m.program()[0].T)
        key = variant if variant in patches else 'both'
        for size in m.DIMS:
            d,t = physical(model,v,patches[key][size])
            q,c = model.snap(d,t)
            require(np.array_equal(expected[0],q) and np.array_equal(expected[1],c),'integer target')
            replayed = model.score(q,c)
            require(np.array_equal(s,replayed),'installed scores')
            ev = dict(drive=m.digest(d),time=m.digest(t),snapped=m.digest(replayed),
                      drive_error=float(np.max(abs(q-d))),time_error=float(np.max(abs(c-t))))
            info['physical'][size] = ev
            if variant=='both':
                f = put(size+'_float',m.pair(d,t))
                u = put(size+'_integer',m.score(d,t))
                ev.update(raw_float_changed=tally(f!=y),raw_q29_changed=tally(u!=y),raw_changed=tally(f!=u))
    return record,cache


def predict(args):
    check_freeze(args.patch)
    v1 = first(args.v1)
    fresh = signals(args.new,'train')
    exposed = signals(args.old,'test')
    record = dict(protocol=PIN,overlap=overlap(fresh,exposed),cohorts={})
    args.temp.mkdir(parents=True,exist_ok=False)
    for split,x in [('train',fresh),('test',exposed)]:
        out,cache = split_predictions(x,args.patch,v1)
        if split=='test':
            previous = json.loads((args.v1/'predictions.json').read_bytes())
            require(previous['predictions']['both']==out['predictions']['v1'],'previous ordering')
        record['cohorts'][split] = out
        with (args.temp/(split+'.npz')).open('xb') as f:
            np.savez(f,**cache)
    raw = jsonbytes(record)
    with (args.temp/'commit.json').open('xb') as f:
        f.write(raw)
    print(digest(raw))


def stats(truth,y,who,primary,previous):
    cm = np.zeros((6,6),dtype=np.int64)
    np.add.at(cm,(truth,y),1)
    correct = truth==y
    ref = truth==previous
    mobile = truth<3
    same_group = (y<3)==(primary<3)
    grouped = (y<3)==mobile
    changed = y!=primary
    def people(mask):
        return np.asarray([mask[who==k].mean() for k in np.unique(who)])
    personal = people(correct)
    delta = personal-people(ref)
    return dict(n=len(truth),correct=tally(correct),accuracy=float(correct.mean()),
                macro=float((np.diag(cm)/cm.sum(axis=1)).mean()),confusion=cm.tolist(),
                new_hits=tally(correct&~ref),lost_hits=tally(ref&~correct),different_v1=tally(previous!=y),
                subject_n=len(personal),subject_mean=float(personal.mean()),worst=float(personal.min()),
                subject_mean_delta=float(delta.mean()),subject_gains=tally(delta>0),subject_losses=tally(delta<0),
                motion_correct=tally(grouped),motion_accuracy=float(grouped.mean()),
                motion_balanced=float(.5*(grouped[mobile].mean()+grouped[~mobile].mean())),
                changed_vs_main=tally(changed),changed_within=tally(changed&same_group),
                changed_moving=tally(changed&same_group&(primary<3)),
                gained_over_main=tally(correct&(truth!=primary)),lost_from_main=tally(~correct&(truth==primary)))


def evaluate(args):
    raw = (args.temp/'commit.json').read_bytes()
    require(digest(raw)==args.commit,'prediction hash')
    record = json.loads(raw)
    require(record['protocol']==PIN,'frozen model')
    cached = {}
    for split,n in N.items():
        ref = record['cohorts'][split]['predictions']
        with np.load(args.temp/(split+'.npz'),allow_pickle=False) as data:
            require(set(ref)==set(data.files),'prediction count')
            cached[split] = {}
            for name,claimed in ref.items():
                y = data[name]
                require(y.shape==(n,) and y.dtype=='u1' and y.max()<6 and m.digest(y)==claimed,'prediction content')
                cached[split][name] = y
    # Only after verifying all predictions may new subject IDs and outcomes be read.
    catalog = [row.split() for row in get(args.old,'activity_labels.txt').decode().splitlines()]
    require(catalog==[[str(k+1),name] for k,name in enumerate(m.LABELS)],'class catalog')
    who,labels = {},{}
    for split,folder in [('train',args.new),('test',args.old)]:
        def vector(key):
            return np.loadtxt(io.BytesIO(get(folder,f'{split}/{key}_{split}.txt')),dtype=np.int32)
        who[split] = vector('subject')
        labels[split] = vector('y')-1
        require(who[split].shape==labels[split].shape==(N[split],) and
                np.array_equal(np.unique(labels[split]),np.arange(6)),'outcome shape')
    new,old = [set(np.unique(who[f])) for f in N]
    require(len(new)==21 and len(old)==9 and new.isdisjoint(old),'cohort overlap')
    outcome = dict(predictions=args.commit,protocol=PIN,overlap=dict(**record['overlap'],cross_subjects=0),cohorts={})
    for split in N:
        pred = cached[split]
        outcome['cohorts'][split]={k:stats(labels[split],y,who[split],pred['both'],pred['v1'])
                                  for k,y in pred.items()}
    print(jsonbytes(outcome).decode(),end='')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='operation',required=True)
    for stage in ['predict','evaluate']:
        opt = sub.add_parser(stage)
        for k in ['new','old','temp']:
            opt.add_argument(k,type=Path)
    sub.choices['predict'].add_argument('patch',type=Path)
    sub.choices['predict'].add_argument('v1',type=Path)
    sub.choices['evaluate'].add_argument('commit')
    args = p.parse_args()
    (predict if args.operation=='predict' else evaluate)(args)
