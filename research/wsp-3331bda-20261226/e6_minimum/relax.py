"""Check minimum word counts for weakened tasks, and roll them out without guards."""
from core import *
from extra import study,patch,Path,run_path,tempfile,subprocess,first,prove
from certify_lower import TARGET,RIVAL
_audit=run_path(str(HERE/"audit.py"))
exact_inputs,obstruction=_audit["exact_inputs"],_audit["obstruction"]
from fresh import context,codec,scores
from localize import read
from search import solve_hidden


def config(key,name):
    sign=name=='sign'
    if key=='627':
        if sign:
            coef=[0,6.7949,0,0,0,6.8007,0,0,0,0]
            unit=.07
        else:
            coef=[0,6.2013,0,.0659,0,6.2971,0,0,.0115,.0133]
            unit=.0468
    else:
        if sign:
            coef=[0,7.9807,0,0,0,7.9623,0,0,0,0]
            unit=.01
        else:
            coef=[0,6.7299,0,.0648,0,6.8253,0,0,.01,.0113]
            unit=.066
    m=np.asarray(coef)
    basis=np.array([[0.,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,-.5],[0,0,0,.5]])
    assert np.all(TARGET[m>0]>=4)
    if sign:
        assert np.all(RIVAL[m>0]==0)
    return m[:,None]*(basis[TARGET]-basis[RIVAL]),0.,np.tile(unit*np.arange(1,6),(48,1))


def run(key,case,doc,exe):
    p,t,c=case
    data=exact_inputs(*case)
    states,actions,labels=check(p,t)
    term=np.array([key in labels for key in states])[c.index]
    signed=term&(np.abs(c.competition[:,:3]).sum(1)==0)
    plans={'e6':[(F(1),present(p))],'full':[(F(1),t)]}
    proofs={}
    for name,subset in [('sign',signed),('submit',term),('except_repair3',c.index!=3),
                        ('except_read15',c.index!=15)]:
        item=doc[name]
        d=c._replace(index=c.index[subset],competition=c.competition[subset])
        slots=[86*i+j for i,j in item['hidden']]
        direct=solve_hidden(d,slots,item['delta'])[0]
        grad=sqp(d,item['hidden'])[0]
        for method,x in [('direct',direct),('sqp',grad)]:
            observed=read(p,t,c,x,subset)
            assert observed==item[method] and observed['passed_subset'] and not observed['full']
            if name=='except_repair3':
                assert [z[0] for z in observed['lost']]==[3]
                assert len(slots)==len(doc['submit']['hidden'])
            actor,receipt=joint_read(x)
            plans[name+'_'+method]=[(F(1),present(p,actor))]
        if name in ('sign','submit'):
            n=len(slots)
            ray=config(key,name)
            with patch.object(study,'rays',return_value=ray):
                detail=prove(c,exe,False,n-1)
            assert detail['excluded']==n-1
            detail['bound']=detail['bound'][:n]
            detail['audit']=obstruction(c,data,name,ray,n-1,[])
            assert detail['audit']['supports']==detail['supported']
            proofs[name]=detail
    return proofs,{k:tuple(v) for k,v in plans.items()}


def main():
    doc=json.loads((HERE/'localize.json').read_bytes())
    assert all(digest(HERE/k)==h for k,h in doc['source'].items())
    result={}
    allplans={}
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        exe=run_path(str(HERE/'replay.py'))['build'](folder)
        for key,case in [('627',get()),('10',first()[1:])]:
            proof,plans=run(key,case,doc[key],exe)
            result[key]=dict(proofs=proof)
            allplans[key]=case[0],plans
    from experiment import E6 as archive,OWN
    other=context.load_independent(codec.decode(archive)['nominal_raw'],31)
    for k,(p,batch) in allplans.items():
        for label,law in [('learned',OWN),('independent',other)]:
            result[k][label]=scores([p],[(0,batch)],law)
    return dict(result=result,source={f:digest(HERE/f) for f in ('relax.py','localize.json','audit.py')})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True,allow_nan=False))
