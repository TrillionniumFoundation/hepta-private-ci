"""Three-object transfer on the original MTOP English partitions. Aggregates only."""
from pathlib import Path
from hashlib import sha256
import numpy as np
import sys,io,json,zipfile
from collections import Counter
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'veto_repair'),str(ROOT)]
from repair import addresses,join,active,restore,digest,Native,load,demand,source
from bilingual.lex import tokens,encode
from bilingual.cell import choose,ExactStream
from bilingual.evaluate import load as read_old
from transport_eval.run import views
from action_field.field import predict_batch

PIN="0c086500aed2ed48d3df383c91664b152e4a46e2adef6a635fa16d508ebaec0b"
OBJECT={'alarm':0,'reminder':1,'weather':2}
DOMAINS=set('alarm calling event messaging music news people recipes reminder timer weather'.split())
def read(path):
    b=Path(path).read_bytes()
    demand(sha256(b).hexdigest()==PIN)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        demand(z.read("mtop/LICENSE.txt").startswith(b'Attribution-ShareAlike 4.0 International'))
        for k,n in [('test',4386),('eval',2235),('train',15667)]:
            raw=z.read('mtop/en/'+k+'.txt')
            rows=[x.split('\t') for x in raw.decode().splitlines()]
            demand(len(rows)==n and all(len(r)==8 for r in rows) and {r[4] for r in rows}==DOMAINS)
            yield k,sha256(raw).hexdigest(),[(r[3],r[4]) for r in rows]

def summary(pred,rows):
    y=np.array([OBJECT.get(tag,-1) for text,tag in rows])
    p=np.asarray(pred,dtype='i1')
    mat=np.zeros((4,4),int)
    np.add.at(mat,(y,p),1)
    return dict(cm=mat.tolist(),counts=mat.sum(axis=1).tolist(),correct=int(np.trace(mat)),
        by_object=mat.diagonal()[:3].tolist(),false_positive=int(mat[3,:3].sum()),
        accepted_by_domain=Counter(t for (_,t),c in zip(rows,p,strict=True) if c>=0),
        macro=float(np.mean(mat.diagonal()/mat.sum(axis=1))),
        digest=sha256(p.tobytes()).hexdigest())

def decide(s,p):
    x=encode(s,p)
    return choose(x,ExactStream().feed_scores(x).scores(),p)//3

def run(path,prior):
    earlier=[tuple(tokens(s)) for k in ('train','test','val') for s,t in source(prior,k)]
    earlier.extend(tuple(tokens(s)) for _,s,t in read_old(prior/'massive-view.gz')['en-US'])
    earlier.extend(tuple(tokens(s)) for k,rows in views(prior)[0].items()
                   if k.startswith('en-US') for _,s,t,a in rows)
    known=set(earlier)
    parent=load()
    p=json.loads((ROOT/'veto_repair/EDITS.json').read_bytes())
    native=Native()
    programs={}
    patches={'unrepaired':addresses(parent)}
    patches.update({k:v['write'] for k,v in p['variants'].items()})
    for k,v in patches.items():
        programs[k],undo=join(parent,v,native)
        demand(restore(programs[k],undo)==parent)
        if k!='unrepaired':
            demand(digest(programs[k])==p['variants'][k]['program'])
    data={}
    for name,src,rows in read(path):
        print(name,file=sys.stderr,flush=True)
        sentences=[s for s,t in rows]
        shared=sum(tuple(tokens(s)) in known for s in sentences)
        base=np.array([decide(s,parent) for s in sentences])
        pred={'parent':base}
        matches=[active(patches['unrepaired'],s) for s in sentences]
        edits={}
        for k,v in programs.items():
            q=base.copy()
            touched=[i for i,a in enumerate(matches) if a&patches[k].keys()]
            for i in touched:
                q[i]=decide(sentences[i],v)
                demand(q[i]==-1)
            pred[k]=q
            edits[k]=dict(touched=len(touched),different=int((q!=base).sum()))
        for arm in ('clock','static','transformer'):
            pred['action_'+arm]=predict_batch(sentences,arm)//3
        scores={k:summary(v,rows) for k,v in pred.items()}
        a,b=scores['parent'],scores['twice']
        tests=dict(changed=edits['twice']['different']>0,gain=b['correct']>a['correct'],
            no_positive_drop=all(x<=y for x,y in zip(a['by_object'],b['by_object'],strict=True)),
            no_more_false=a['false_positive']>=b['false_positive'])
        data[name]=dict(file_sha256=src,rows=len(rows),old_surface=shared,edits=edits,scores=scores,tests=tests)
    return dict(source=PIN,order=[*OBJECT,'reject'],results=data,hia_joins=native.calls['join'],
        primary='twice',passed=all(all(x['tests'].values()) for x in data.values()),
        authority='DENY_ALL',executed=False)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=1))
