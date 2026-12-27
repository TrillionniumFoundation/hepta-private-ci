"""Regression checks for certificates, paired effects and refusal boundaries."""
from overview import get
from bounds import bitkey,number,find_edge,collision,panels
from native import *
import linear as rank
import signatures
from itertools import combinations


def local():
    rng=np.random.default_rng(13120421)
    for x in np.r_[rng.normal(size=300),-0.,+0.,np.nextafter(0.,1.)]:
        assert number(bitkey(x))==x
    for d in (-1,1):
        a,b=find_edge(.1,d,lambda z:d*(z-.1)>.01)
        assert bitkey(b)-bitkey(a)==d and d*(a-.1)<=.01<d*(b-.1)
    x=np.arange(8)
    assert collision(x,x+[0,1,2,3,4,5,2,2])
    assert not collision(x,x+[0,1,2,3,4,5,3,2])
    tiny=np.array([[1,i,i*i]for i in range(6)],dtype=float)
    assert rank.proof(rank.words(tiny))
    tiny[-1]=tiny[-2]
    assert not rank.proof(rank.words(tiny))
    assert min(round(abs(np.linalg.det(tiny[list(s)])))for s in combinations(range(6),3))==0
    releases=get('versions')
    assert len(releases)==10
    for k,item in releases.items():
        assert all(item[j]for j in ('gauge_same','fold_same','gauge_same_reach','fold_same_reach'))
        assert item['folded_zeros']==192 and item['base']['restored']
        if k in RELEASED:assert item['base']['pmf']==RELEASED[k][1]
    assert get('finite')['charged_rows']==0
    for k,n in (('Q46',31),('B17',17),('sum',36)):
        rows=get('lesion_'+k)
        assert len(rows)==n and not any(r['same_after_revert']or r['same_alone']for r in rows)
    for k,r in get('path').items():
        assert r['error']<1.e-11
        if k=='sum':assert (r['cases'],r['continuation_to_commit'],r['commit_to_continuation'])==(26,21,5)
    assert len(get('front'))==18 and len(get('ranked'))==40
    for k,n in [('E6',21),('Q46',31),('B17',27),('sum',31)]:
        r=get('bounds')[k]
        for name in ('four','nine','half','all'):
            assert all(d['flip'][name]['bits']==d['touch'][name]['bits']for d in r.values())
            assert max(d['touch'][name]['bits']for d in r.values())==n
        assert all(d['restored']and d['changes_pmf']for d in r.values())
        t=get('witness')['effect'][k]
        assert t['first_exact']and t['first_peak']<1.e-12 and t['Jdifference']!=0
        d=get('finite')['versions'][k]
        assert d['shift']['column']==0 and not d['same_pmf']
        if k!='E6':assert d['common']['at24'][0]<=1
    r=get('paired')
    assert len(r)==10 and all(len(d)==6 for d in r.values())
    for key,mode in [('E6','raw'),('Q46','scaled')]:
        up,down=r[key]['raise_'+mode],r[key]['lower_'+mode]
        assert up['same_increment']and down['same_increment']
        assert up['J']>0 and up['actions']=={'2>1':1} and up['world_changes']==1
        assert down['pooled_failure'] and down['actions']=={'1>2':1}
        assert down['risk']==0. and down['local_risk']>0 and down['local_J']>0 and down['J']<0
    assert r['sum']['raise_scaled']['same_increment']
    assert r['sum']['raise_scaled']['J']!=r['E6']['raise_raw']['J']
    assert all(q['restored'] for row in r.values()for q in row.values())
    print('ok offline')


def lower(X,f):
    t=get('lower')
    power=np.zeros(len(X),int)
    total=0
    for i,j,q in t['rows']:
        assert 0<=i<j<85 and isinstance(q,int)and q>=0
        power+=q*(X[:,i]!=X[:,j])
        total+=q
    best=int(np.max(power[names(f)<64]))
    assert best==t['per_probe'] and total==t['total'] and 8*best<4*total<=9*best


def full():
    f,w=open_train()
    X=matrix(f,w)
    lower(X,f)
    p=panels(f,w)
    nine=p['nine'];four=p['four']
    models,_=siblings(f)
    profiles=signatures.sensors(f,{**models,'sum':combo(f)})
    assert len(nine)==9 and len(four)==4
    assert len(set(names(f)[nine]))==9
    for t in [16,24]:
        a=signatures.guarantee(X[nine],f.H[nine,:48],profiles[nine],t)
        assert min(a[k]for k in ('input','unit','release'))>=4
    for i,j in combinations(range(profiles.shape[1]),2):
        q=signatures.code(profiles[four],12)
        assert (abs(q[:,i]-q[:,j])>4).all(0).any()
    assert len(set(tuple(z)for z in f.L[:,1:4]))==4
    v=rank.views(f,X)
    assert v==get('linear')
    assert v['P']['combined']['retained']==44 and v['P']['combined']['verified']
    assert all(v[k]['cover']['verified']for k in ('W','R','B','signed_linear','input_quotient'))
    assert v['all_input_words']['rank_floor']==[82]*3
    print('ok TRAIN')


if __name__=='__main__':
    local()
    if len(sys.argv)>1:full()
