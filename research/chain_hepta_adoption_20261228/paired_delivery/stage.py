"""Build two local research catalogs from the exact trained bodies and selected readouts."""
from pathlib import Path
import hashlib, json, sys, shutil
import numpy as np

DATA = [('dsads',4,19),('mhealth',5,12)]
STATES = ['initial','selected']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def require(o,msg):
    if not o:
        raise ValueError(msg)


def write(p,obj):
    with p.open('x') as f:
        json.dump(obj,f,sort_keys=True,indent=1,allow_nan=False)


def stage(out,training,dsads,mhealth):
    out.mkdir()
    review=load(training/'run/review.json')
    cohorts={}
    for (name,n,classes),p in zip(DATA,[dsads,mhealth]):
        f=p/'study/frozen.json'
        t=p/'study/evaluation.json'
        plan=load(f)
        got=load(t)
        require(got['frozen']==sha(f) and plan['source']==got['source'] and
                plan['source']['review']==sha(training/'run/review.json') and
                plan['source']['hepta']==review['source'],'paired runs')
        require(sha(p/'windows.npz')==load(p/'PREPARE.json')['prepared_sha'],'windows')
        require(plan['plan']==got['plan'] and len(plan['rows'])==len(got['rows'])==n*25,'coordinates')
        cohorts[name]=dict(n=n,classes=classes,frozen=sha(f),evaluation=sha(t),
            windows=sha(p/'windows.npz'),design=sha(p/'PLAN_ZH.md'))
    schema=dict(datasets=cohorts,arch='hcsn_full',seeds=[0,1,2],arm_order=STATES,
        source=review['source'],temperature=[.05,.1,.25,.5,1.,2.,4.],
        layout='npz-v1-body-plus-paired-readouts',public_benchmarks_only=True)
    files=[]
    for state in STATES:
        root=out/state
        root.mkdir()
        write(root/'schema.json',schema)
        heads={}
        for seed in [0,1,2]:
            source=f'hcsn_full_seed{seed}'
            base=training/'run/fits'/source
            entry=review['results'][source]
            require(sha(base/'TRAIN.json')==entry['train_sha256'],'training')
            ck=entry['selected']if state=='selected'else load(base/'TRAIN.json')['initial_checkpoint']
            path=base/ck['path']
            require(sha(path)==ck['sha256'],'checkpoint')
            shutil.copyfile(path,root/f'seed{seed}.npz')
            for (name,n,classes),p in zip(DATA,[dsads,mhealth]):
                plan=load(p/'study/frozen.json')
                test=load(p/'study/evaluation.json')
                tag=source+'_'+state
                meta,=[v for v in plan['plan'] if v['key']==tag]
                require(meta['checkpoint']==ck,'same source')
                for i in range(n):
                    k=f'{i}_{tag}'
                    r=plan['rows'][k]['result']
                    fp=p/'study/fit'/(k+'.npz')
                    require(sha(fp)==r['archive'],'readout')
                    with np.load(fp,allow_pickle=False)as h:
                        sub=f'{name}_{i}_{seed}_'
                        heads[sub+'weight']=h['coefs'][r['best']]
                        heads[sub+'center']=h['mean']
                        heads[sub+'scale']=h['sigma']
                        heads[sub+'temperature']=np.array(r['temperature_index'],dtype='<i8')
                    require(heads[sub+'weight'].shape==(193,classes),'head')
        with (root/'heads.npz').open('xb')as f:
            np.savez(f,**heads)
        files.append({p.name:dict(bytes=p.stat().st_size,sha256=sha(p))for p in sorted(root.iterdir())})
    write(out/'catalog.json',dict(files=files,inputs=cohorts))
    print(json.dumps(files))


if __name__=='__main__':
    stage(*(Path(v) for v in sys.argv[1:]))
