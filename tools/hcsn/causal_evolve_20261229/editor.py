"""Inherit the editor's utility table. Each selectable direction is authored."""
import sys, json
from pathlib import Path
import hashlib
import numpy as np
from grammar import parse, DIR, GROUP, FAMILIES
ROOT=Path(__file__).resolve().parent
SEM=ROOT.parent/'causal_semantic_20261229'
sys.path.insert(0,str(SEM))
from model import SIZES,inputs,readout,direct,save,load_model,Native,sha,edit,digest,check,F
from lexicon import LABELS,encode,WEIGHT
from score import measure

GAINS=np.array([0.,.5,1.,2.])
ROUTES=['M0','M1']


def data(path):
    return json.loads(Path(path).read_bytes())


def encode_local(folder):
    check(sha(folder/'issues.json')==data(folder/'sources.json')['local_input_sha256'],'local digest')
    out=[]
    for r in data(folder/'issues.json'):
        tokens=r['tokens']
        out.append(dict(repo=r['repo'],id=r['id'],label=r['label'],
                     events=encode(tokens),markers=parse(tokens)))
    return out


def check_rows(rows,source):
    expected={(p,i) for p,z in data(source)['repositories'].items() for i in z['retained_issue_numbers']}
    check(len(expected)==len(rows) and {(r['repo'],r['id']) for r in rows}==expected,'unmatched sources')
    check(all(set(r)=={'repo','id','events','markers','label'} and
         r['label'] in LABELS and len(r['markers'])==2 and all(type(v)==int and
         0<=v<32 for v in r['markers']) for r in rows),'row schema')
    inputs([r['events'] for r in rows])


def group(rows):
    return np.array([r['markers'] for r in rows],int)


def split(rows):
    def order(repo):
        return hashlib.sha256(('transfer-v1/'+repo).encode('ascii')).digest()
    ranked=sorted({r['repo'] for r in rows},key=order)
    check(len(ranked)>=2,'need disjoint sources')
    return {k:[r for r in rows if r['repo'] in ranked[i::2]] for i,k in enumerate('AB')}


def base_scores(rows):
    seq=[r['events'] for r in rows]
    x,lens=inputs(seq)
    return direct(x,lens)


def feedback(rows):
    """Only the direct control's outcome deltas. Source and route balanced."""
    z=base_scores(rows)
    keys=group(rows)
    y=np.array([LABELS.index(r['label']) for r in rows])
    sources=np.array([r['repo'] for r in rows])
    delta=[]
    for repo in sorted(set(sources)):
        pos=sources==repo
        before=(z[pos].argmax(1)==y[pos]).astype(int)
        table=np.zeros((len(FAMILIES),len(GAINS)))
        for col,gain in enumerate(GAINS):
            after=(z[pos,None,:]+gain*DIR[keys[pos]]).argmax(2)==y[pos,None]
            gain_loss=after.astype(int)-before[:,None]
            for j in range(len(FAMILIES)):
                table[j,col]=np.mean(gain_loss*(GROUP[keys[pos]]==j))
        delta.append(table)
    return np.sum(delta,axis=0)


def choose(table):
    check(table.shape==(len(FAMILIES),len(GAINS)) and np.isfinite(table).all(),'feedback')
    net=100*table-.25*(GAINS-1)**2
    # Resolve numerical ties in utility to 12 decimal places.
    return [float(GAINS[max(range(len(GAINS)),key=lambda k:(
            round(float(row[k]),12),-abs(GAINS[k]-1),-GAINS[k]))]) for row in net]


def target(gains):
    check(len(gains)==len(FAMILIES) and all(v in GAINS for v in gains),'admission')
    return np.array(list(gains)+[0.])[GROUP,None]*DIR


def primitive_keys(m,op):
    x=np.zeros((33,1,32),F)
    x[:32,0]=np.eye(32)
    return m.run(x,native=op)[0][:,0]


def compile_projection(keys,gains):
    y=target(gains)
    zero=np.zeros((4,keys.shape[1]),F)
    w,meta=edit(zero,keys[:32],y,keys[32:],max_norm=8.)
    return w,meta


def corrections(keys,w):
    check(keys.shape[0]==33 and w.shape==(4,keys.shape[1]),'shape')
    y=(keys[:32]@w.T).astype('d')
    y[31]=0
    return y


def apply(z,rows,corr,route):
    q=group(rows)[:,ROUTES.index(route)]
    return (z+corr[q]).argmax(1)


def development():
    rows=encode_local(SEM/'data')
    check_rows(rows,SEM/'data'/'sources.json')
    old=[{k:v for k,v in r.items() if k!='markers'} for r in rows]
    check(old==data(SEM/'data'/'events.json'),'changed previous dataset')
    save(ROOT/'development.json',rows)
    table=feedback(rows)
    check(choose(0*table)==[1.]*len(FAMILIES),'editor initialization')
    save(ROOT/'prior.json',dict(E0=choose(0*table),E1=choose(table),feedback_D=table.tolist(),
        families=FAMILIES,options=GAINS.tolist(),source=sha(ROOT/'development.json')))


if __name__=='__main__':
    development()
