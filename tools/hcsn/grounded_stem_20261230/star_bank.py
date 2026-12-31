"""Physically add the frozen split estimator to the same typed recurrent checkpoint."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from packet_physical import assemble,wire,observe,compile_decoder
from star_field_vm import compiled,controls,digits,Q
from meta_physical import h,VM,SOURCE,need,event_checks,exercise,installable,read_policy,bits,digest
from meta_vm import compile_vm,pack
from meta_routes import update
from meta_scope import scoped
from joint_fields import load_vm

DATA=slice(256,832)
POL=slice(832,864)
ZONE=slice(256,864)
def encode(rows):
    return np.array([digits(v) for v in rows],dtype=np.int64).reshape(576,2)
def policy(w):
    return np.array([pack(row) for row in w],dtype=np.int64).reshape(32,2)
def unpack(field):
    rows=field[DATA,:2].reshape(64,3,6)
    counts=(rows@np.array([7**i for i in range(6)],dtype=np.int64)).tolist()
    need(np.array_equal(encode(counts),field[DATA,:2]),'counts')
    pref=read_policy(field[POL,:2])
    need(np.array_equal(policy(pref),field[POL,:2]),'preference')
    return counts,pref

def parent(got,counts):
    source=np.array(counts,dtype=np.int64).reshape(32,2,3).sum(1)
    base=installable(source)[0]
    data=dict(donor=got[160:176,34:46].tolist(),siblings={'star':dict(counts=base.tolist())})
    mv=exercise(SOURCE.root,data)
    need(mv['stats']['successes']==128 and mv['stats']['rejections']==11,'parents')
    return mv['q32']['star'],mv['graph']

def choose(agent,raw,votes):
    prefs=raw[POL,:2].reshape(8,8).tolist()
    data=[agent(x+[v+3 for v in votes[j]]+[0]*6) for j,x in enumerate(prefs)]
    return [u[0] for u in data],np.array([u[1:9] for u in data],np.int64).reshape(32,2)

def awards(options,outcome):
    def loss(group,expert,h):
        total=0
        for i in group:
            n,x=outcome[i][0],outcome[i][1+h]
            p=options[i][2*expert+h]
            total+=x*(Q-p)**2+(n-x)*p**2
        return total
    result=[]
    for c in range(8):
        ids=range(8*c,8*c+8)
        if sum(outcome[i][0] for i in ids)<16:
            result.append([0]*4)
            continue
        z=[[loss(ids,k,h) for h in (0,1)] for k in range(4)]
        better=lambda x,y:int(x[0]<y[0] and x[1]<y[1])
        result.append([sum(better(x,y)-better(y,x) for y in z) for x in z])
    return result

def predict(op,raw,feed,picks):
    old,_=unpack(raw)
    updated=[[a+b for a,b in zip(t,v,strict=True)] for t,v in zip(old,feed,strict=True)]
    pairs,sha=parent(raw,updated)
    values=[]
    for j,seq in enumerate(raw[DATA,:2].reshape(64,18).tolist()):
        v=op(seq+feed[j]+pairs[j//2]+[picks[j//8]])
        need(v[:18]==digits(updated[j]) and v[18:21]==updated[j],'arithmetic')
        values.append(v)
    written=np.array([v[:18] for v in values],np.int64).reshape(576,2)
    q=[v[21:23] for v in values]
    options=[v[23:] for v in values]
    return written,q,options,sha

def transitions(cell,plan,trace,origin,ref):
    mask=np.ones(origin.shape,dtype=bool)
    mask[ZONE,:2]=False
    need(np.all(origin[ZONE,:2]==0),'occupied')
    op,stats=compiled()
    controls(op)
    agent,log=compile_vm(VM)
    data=h.frozen('star_full.json')
    changes=[]
    undo=[]
    anchor=cell.digest()
    need(anchor==h.frozen('meta_routes.json')['full'],'wrong checkpoint')
    def commit(got,goal,tag):
        need(np.array_equal(got[mask],goal[mask]) and not np.any(goal[mask]!=origin[mask]),'scope')
        rev=update(cell,got,goal)
        undo.append(rev)
        read,err,lat=h.read(cell)
        need(np.array_equal(goal,read) and np.array_equal(read[mask],origin[mask]),'reread')
        need(lat.shape==ref.shape==(1017,1024),'shape')
        drift=bits(lat[:,:1017][mask],ref[:,:1017][mask])+bits(lat[:,1017:],ref[:,1017:])
        other=bits(lat[:,2:],ref[:,2:])
        absolute=abs(lat[:,:1017][mask]-ref[:,:1017][mask]).astype(float)
        maximum=float(absolute.max())
        inunits=maximum/float(cell.unit)
        need(other==0 and cell.actions()==trace['act'],'other channels')
        need(inunits<.25,'same-channel drift')
        need(event_checks(read)==trace['events'],'existing calls')
        changes.append(dict(tag=tag,writes=len(rev),pin=cell.digest(),field=digest(read),drift=drift,outside_columns=other,max_drift=maximum,unit_drift=inunits,error=err))
        return read
    goal=origin.copy()
    goal[DATA,:2]=encode(data['initial'])
    goal[POL,:2]=policy([[0]*4 for _ in range(8)])
    got=commit(origin,goal,'initial')
    feed=data['feedback']
    forecasts=[]
    for j in range(8):
        _,pref=unpack(got)
        picks,_=choose(agent,got,[[0]*4 for _ in range(8)])
        written,q,options,sha=predict(op,got,feed,picks)
        goal=got.copy()
        goal[DATA,:2]=written
        got=commit(got,goal,'counts'+str(j))
        # At serving time the only feedback is zero. Both parent and child come from cold reads.
        back,out,experts,again=predict(op,got,[[0,0,0] for _ in range(64)],picks)
        need(np.array_equal(back,written) and out==q and options==experts and sha==again,'served forecast')
        report=dict(picks=picks,prior=pref,q=out,parent=sha)
        forecasts.append(report)
        if j==7:
            break
        # After prediction is fixed reveal the now closed development window.
        feed=data['windows'][j]['all']
        votes=awards(experts,feed)
        same,nextpref=choose(agent,got,votes)
        need(same==picks,'late rewrite')
        goal=got.copy()
        goal[POL,:2]=nextpref
        got=commit(got,goal,'preference'+str(j))
        report['votes']=votes
        report['next']=unpack(got)[1]
    terminal=cell.digest()
    # Check old services in the new instance. One error per city on a continuous stream.
    packet=[]
    for j,i in enumerate(plan['ids']):
        t=wire(i)
        t[(j+1)%5]^=31
        packet+=t
    raw,temporal=observe(cell,[packet+[31]])
    call,hist=compile_decoder()
    decoded=[call(row.ravel().tolist()) for row in raw[:,1:].reshape(-1,5,6)]
    need(decoded==[(i,1) for i in plan['ids']],'sequence')
    read,report=load_vm(SOURCE.root)
    rows=[]
    for name,(i,_) in zip(plan['cities'],decoded,strict=True):
        a=read(i,got[i-1,2:29].tolist())[1]
        b=read(a,got[a-1,2:29].tolist())
        rows.append([name]+[plan['reverse'][str(v)][1] for v in (a,b[2],b[3])])
    raw=hashlib.sha256(''.join(','.join(v)+'\n' for v in rows).encode('ascii')).hexdigest()
    need(h.frozen('meta_routes.json')['new_digest']==raw,'city check')
    # Verify every intermediate whole-model digest on the way back.
    previous=[anchor]+[t['pin'] for t in changes[:-1]]
    for patch,pin in reversed(list(zip(undo,previous,strict=True))):
        scoped(cell,patch)
        need(cell.digest()==pin,'inverse')
    need(np.array_equal(h.read(cell)[0],origin),'restored')
    return dict(anchor=anchor,final=terminal,tag='full',states=changes,forecasts=forecasts,
       protected=int(mask.sum()),history=hist,temporal=temporal,lookup=report,body=raw,
       split_vm=stats,selection_vm=log,restored=len(previous),actions=0)

def run(root,final,typed,plan):
    np.seterr(over='raise',invalid='raise')
    base,origin,_,trace,ref=assemble(root,final,typed,plan)
    child=h.fork(base)
    result=transitions(child,plan,trace,origin,ref)
    need(child.digest()==base.digest()==result['anchor'],'ancestry')
    SOURCE.check()
    return result

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:]),json.load(sys.stdin)),sort_keys=True,separators=(',',':')))
