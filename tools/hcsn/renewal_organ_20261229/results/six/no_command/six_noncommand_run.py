"""Read-only, synthetic-only test of the pinned six-slot decoder. No external actions."""
from pathlib import Path
import sys,hashlib,json,collections
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import six_front as g
import six_nonspeech as synth
PLAN='ef3b86c56d680bcfe1259f3afca7dc03aebd3c9772baa80ea1444425e4f2f21d'


def check(ok,name):
    if not ok:raise ValueError(name)


def sha(b):return hashlib.sha256(b).hexdigest()


def models(src):
    plan=(ROOT/'NO_COMMAND_PLAN_ZH.md').read_bytes()
    check(sha(plan)==PLAN,'plan digest')
    for name in ('six_sources.json','six_front.py','six_nonspeech.py'):
        check(sha((ROOT/name).read_bytes())in plan.decode('utf8'),name)
    pins=json.loads((ROOT/'six_sources.json').read_bytes())
    for name,digest in pins.items():
        check(sha((src/name).read_bytes())==digest,name)
    sys.path.insert(0,str(src/'six32judge1'))
    import grid_stem,six_child,six_writes,six_control
    parent=grid_stem.load_core(src/grid_stem.ARTIFACT)
    serialized=six_child.write(parent).encode()
    check(sha(serialized)==six_writes.STEM,'child identity')
    kid=six_child.read(parent,serialized)
    h=src/'six32heads1'
    d=src/'six32duration1'
    rec=json.loads((h/'readouts.json').read_bytes())
    dr=json.loads((d/'control.json').read_bytes())
    out={k:six_writes.reopen(h/(k+'.npz'),rec['heads'][k])for k in ('hdiff0','hdiff4','ediff4')}
    out['duration']=six_control.recover(d/'duration.npz',dr)
    return kid,out,sha(serialized)


def decode(frames,kid,weights):
    from six_field import expand
    from six_curve import decode as original,calc,project
    from six_encoding import batches
    from six_viterbi import search
    from six_duration import predict
    flat=np.concatenate(frames)
    offset=np.cumsum([0]+list(map(len,frames)))
    result={}
    normalized=np.empty(len(frames))
    for family in ('hdiff','ediff'):
        expanded=expand(kid,flat,offset,(family,))[family]
        for name,w in weights.items():
            if not name.startswith(family):continue
            rows=original(expanded,offset,np.ones(len(frames),bool),w,.35,1.)
            result[name]=rows
            if name=='hdiff4':
                for ids,lens,ix,_ in batches(expanded,offset,limit=8):
                    a=expanded[ix]
                    raw=calc(w['emit'],a)+calc(w['curve'],project(a,w))
                    pred,score=search((.35*raw).reshape(len(ids),ix.shape[1],51,9),lens,w['leave'],w['gaps'])
                    check(np.array_equal(pred,rows[ids]),'reconstructed hdiff4')
                    normalized[ids]=score/lens
    result['duration']=np.array([predict(weights['duration'],f)for f in frames],dtype='i4')
    return result,normalized


def gates(y):
    return all(y.values())


def run_kind(kind,kid,w):
    from six_wave import analysis
    counts=collections.Counter(n=synth.COUNT)
    failures=collections.Counter()
    pending=[]
    diag=[]
    for i in range(synth.COUNT):
        x=synth.clip(kind,i)
        try:f=analysis(x)
        except ValueError as e:
            counts['reject_'+str(e)]+=1
            check(not g.accept_wave(x),'overshort accepted')
            continue
        counts['analysis']+=1
        check(np.array_equal(g._features(g.mono(x)),f),'analysis drift')
        q=g.frame_report(f)
        p=g.wave_report(x,f=f)
        check(gates(p)==g.accept_wave(x) and gates(q)==g.accept_frames(f),'api drift')
        diag.append((gates(q),gates(p)))
        failures.update({name:int(not value)for name,value in p.items()})
        pending.append(f)
    if not pending:return dict(counts=dict(counts),rejected_by_test=dict(failures))
    predictions,scores=decode(pending,kid,w)
    for i,(q,p)in enumerate(diag):
        a,b,c,d=(predictions[k][i]for k in ('hdiff4','hdiff0','ediff4','duration'))
        for name,v in predictions.items():
            legal=g.agreement(v[i],v[i],full=True)
            check(legal or (v[i]==-1).all(),'invalid six')
            counts[name]+=int(legal)
        main=g.agreement(a,a)
        counts['q9']+=int(q and main)
        counts['wave']+=int(p and main)
        for name,y in (('ancestor',b),('ewma',c),('duration',d)):
            for full in (False,True):
                match=g.agreement(a,y,full=full)
                label=name+('_6' if full else '_4')
                counts['same_'+label]+=int(match)
                counts['q9_'+label]+=int(q and match)
                counts['wave_'+label]+=int(p and match)
        for threshold in (0,1,3,5):
            counts['score_gt_'+str(threshold)]+=int(main and scores[i]>threshold)
    keep=scores[np.isfinite(scores)]
    return dict(counts=dict(counts),rejected_by_test=dict(failures),
                score_range=[round(float(z),6)for z in (keep.min(),np.median(keep),keep.max())]if len(keep)else [])


def negative_cases():
    x=np.zeros(16000)
    bad=[x,np.array([float('nan')]*16000),np.ones(16000)*2.,x[:,None],np.zeros(16000,dtype='u1'),np.zeros(1599999,dtype='i1')]
    check(not any(g.accept_wave(z)for z in bad)and not g.accept_wave(x,8000),'bad wave')
    check(not any(g.accept_frames(z)for z in (np.zeros((201,31)),np.ones((201,30),dtype='i2'),np.full((201,31),32767,dtype='i2'))),'bad frames')
    a=np.array([0,1,2,3,4,0]); b=a.copy();b[-1]=1
    check(g.agreement(a,b)and not g.agreement(a,b,full=True),'independent word')
    for z in ([-1]*6,[-1,1,2,3,4,0],[4,1,2,3,4,0],[0.]*6,[0]*5):
        check(not g.agreement(z,z),'bad output')
    # Absolute RMS is erased by relative normalization. Pick one analytic, nonspeech tone.
    t=np.arange(32000)/16000.
    tone=np.sin(2*np.pi*310*t)
    return dict(bad_wave_rejections=len(bad)+1,bad_frames_rejections=3,bad_joint_rejections=5,
                tonal_q9_scaling_equal=bool(np.array_equal(g._features(.3*tone),g._features(.003*tone))))


def main(src):
    kid,w,child_sha=models(src)
    stats={}
    sums=collections.Counter()
    failures=collections.Counter()
    for kind in synth.KINDS:
        r=run_kind(kind,kid,w)
        stats[kind]=r
        sums.update(r['counts']);failures.update(r['rejected_by_test'])
        print(kind,*(r['counts'].get(k,0)for k in ('analysis','hdiff4','duration','q9','wave','same_duration_4','wave_duration_4')),flush=True)
    print('total',dict(sums),flush=True)
    return dict(plan=PLAN,seed=synth.SEED,batch=synth.COUNT,child=child_sha,checks=negative_cases(),
                all=dict(counts=dict(sums),rejected_by_test=dict(failures)),by_kind=stats)


if __name__=='__main__':
    result=main(Path(sys.argv[1]).resolve())
    data=(json.dumps(result,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
    path=ROOT/'noncommand.json'
    if '--check'in sys.argv:check(data==path.read_bytes(),'replay')
    else:
        with path.open('xb')as handle:handle.write(data)
    print(len(data),sha(data),flush=True)
