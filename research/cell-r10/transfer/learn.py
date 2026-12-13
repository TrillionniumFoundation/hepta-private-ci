from pathlib import Path
import numpy as np
import json,csv,sys,hashlib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.tree import DecisionTreeRegressor
p=Path(__file__).resolve().parent
def get(d,key):
    with np.load(d/(key+'.npz'))as z:return {k:z[k]for k in z.files}
def index(u):return np.r_[0,u['n'].cumsum()[:-1]]
def select(u,values):
    a=index(u);return np.array([i+np.argmax(values[i:i+n])for i,n in zip(a,u['n'])])
def train(d,key):
    u=get(d,key+'train')
    f=np.array([int(h[:8],16)*10<7*2**32 for h in u['h']])
    e=f.repeat(u['n']);z=u['docs']
    m=HistGradientBoostingClassifier(max_iter=90,max_leaf_nodes=15,learning_rate=.07,l2_regularization=1.,early_stopping=False,random_state=311)
    m.fit(z[e],u['y'][e])
    r=m.predict_proba(z)[:,1];b=select(u,r)
    delta=u['y'][b].astype(int)-u['y'][index(u)].astype(int)
    x=u['x'][~f];delta=delta[~f];gain=50*delta-1
    tree=DecisionTreeRegressor(max_leaf_nodes=3,min_samples_leaf=60,random_state=122).fit(x,delta)
    gap=x[:,0];order=np.argsort(gap,kind='stable')
    lands=np.r_[np.diff(gap[order])!=0,True]
    v=np.r_[0,gain[order].cumsum()[lands]]
    return m,tree,int(np.r_[-1,gap[order][lands]][np.argmax(v)]),int(gain.sum()>0)
def select_new(m,tree,border,fixed,x):
    return (tree.predict(x)>.02).astype(int)
def metric(scores,groups):
    sums=np.bincount(groups,weights=scores);ns=np.bincount(groups)
    ok=(ns!=0);ns=ns[ok];sums=sums[ok]
    rng=np.random.default_rng(23113)
    out=[]
    for i in range(100):
        z=rng.integers(0,len(ns),(100,len(ns)));out.extend((sums[z].sum(1)/ns[z].sum(1))*2)
    return [round(float(v),5)for v in np.quantile(out,[.025,.975])]
def compute(d,key,part,params):
    m,tree,border,fixed=params
    u=get(d,key+part);x=u['x'];a=index(u);n=len(a)
    paid=select(u,m.predict_proba(u['docs'])[:,1]);old=select(u,u['docs'][:,10])
    t=select_new(*params,x);eq=np.zeros(n,int)
    cut=set(get(d,key+'train')['h'])
    if part!='test':cut.update(get(d,key+'test')['h'])
    left=np.array([i not in cut for i in u['h']])
    ix=np.flatnonzero(left);eq[ix[np.argsort(x[ix,0],kind='stable')[:sum(t[ix])]]]=1
    base=(x[:,0]<=52698).astype(int)
    act={'cheap':(np.zeros(n,int),paid),'oldall':(np.ones(n,int),old),'oldgap':(base,old),'newall':(np.ones(n,int),paid),'newgap':(base,paid),'newfit':((x[:,0]<=border).astype(int),paid),'fixed':(np.full(n,fixed),paid),'newmatch':(eq,paid),'treeold':(t,old),'tree':(t,paid)}
    cash={};record=[]
    for mode,(bits,which)in act.items():
        hits=u['y'][np.where(bits,which,a)]
        cash[mode]=(hits*50-bits)[ix]
    print(key,part,n,len(ix),border,fixed,flush=True)
    for mode,(bits,which)in act.items():
        delta=cash['tree']-cash[mode]
        record.append([key,part,mode,n,len(ix),int(bits[ix].sum()),int((cash[mode]+bits[ix]).sum()//50),cash[mode].sum()/50,delta.sum()/50,*metric(delta,u['g'][ix]),*metric(delta,np.arange(len(ix)))])
    with (p/(key+part+'-utility.csv')).open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['group']+list(cash));w.writerows(zip(u['g'][ix],*cash.values()))
    return record
if __name__=='__main__':
    d=Path(sys.argv[1])
    for key in sys.argv[3:]:
        part=sys.argv[2]if sys.argv[2]=='test'else {'ins':'valid','wiki':'dev'}[key]
        rows=compute(d,key,part,train(d,key))
        with (p/(key+part+'-metrics.csv')).open('w')as f:
            w=csv.writer(f,lineterminator='\n');w.writerow('task split mode raw n calls hits net tree_minus_mode cluster_low cluster_high item_low item_high'.split());w.writerows(rows)
        print(*[r[:9]for r in rows],sep='\n',flush=True)
