"""Score only the sealed hand-written predictor. No fitting or choice based on outcomes."""
from pathlib import Path
from fractions import Fraction as F
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pen_input import sha,member,features,check,np
SEAL='dbfd196d79a9a60737c6d13ef4ef709c47a934706e30dd35d512f3ba6750a701'
NAMES={'position','stroke','phase','silent','joint','joint_silent','tilt_stroke','tilt_joint'}
def score(pred,y):
    n=[int((y==i).sum()) for i in range(10)]
    check(min(n)>0)
    correct={k:y==v for k,v in pred.items()}
    metrics={}
    macro={}
    for k,c in correct.items():
        hit=[int((c&(y==i)).sum()) for i in range(10)]
        r=sum(F(h,t)for h,t in zip(hit,n))/10
        macro[k]=r
        metrics[k]=dict(total=sum(hit),macro=float(r),hits=hit)
    pairs={}
    for a,b in (('stroke','joint'),('joint_silent','joint'),('stroke','tilt_stroke'),
            ('joint','tilt_joint'),('phase','joint'),('silent','phase')):
        x,z=correct[a],correct[b]
        win=int((~x&z).sum())
        loss=int((x&~z).sum())
        pairs[a+'_to_'+b]=dict(changed=int((pred[a]!=pred[b]).sum()),improved=win,lost=loss,
            net=win-loss,macro_gain=float(macro[b]-macro[a]),
            strict_gain=win>loss and macro[b]>macro[a],retention=(loss==0))
    return dict(n=len(y),labels=n,metrics=metrics,edits=pairs)
def run(src,d):
    b=(d/'receipt.json').read_bytes()
    check(sha(b)==SEAL)
    q=json.loads(b)['held']
    check(set(q['digests'])==NAMES)
    pred={}
    for name,h in q['digests'].items():
        u=(d/(name+'.u8')).read_bytes()
        check(sha(u)==h and len(u)==7494 and max(u)<10)
        pred[name]=np.frombuffer(u,dtype='u1')
    x=features(src,'train')
    check(sha(x.tobytes())==q['source_input'])
    ref=set(row.tobytes() for row in features(src,'test'))
    keep=np.array([row.tobytes() not in ref for row in x])
    y=member(src,'train_label').reshape(-1)
    check(len(y)==7494 and y.dtype=='u1' and y.max()<10)
    fresh=score({k:v[keep] for k,v in pred.items()},y[keep]) if not keep.all() else 'same'
    return dict(program=sha(Path(__file__).read_bytes()),seal=SEAL,labels=sha(y.tobytes()),
        all=score(pred,y),duplicate_rows=int((~keep).sum()),unique_within=len(set(z.tobytes()for z in x)),
        disjoint=fresh)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
