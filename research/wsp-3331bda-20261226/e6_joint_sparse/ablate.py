"""Re-run the actual actor on ablations, including states outside the target tree."""
from joint_verify import read
from problem import *
from task import context,codec
from experiment import E6 as archive,OWN
from schedule_scoring import worldscores,aggregate
from proof_read import base_data


def parts(x):
    yield 'base',np.zeros_like(x)
    yield 'all',x
    j=np.arange(len(x))
    for name,deleted in {
        'only_hidden':j<196,'only_readout':j>=196,
        'omit_repair_readout':(98<=j)&(j<147),'omit_belief_readout':(147<=j)&(j<196),
        'omit_hidden31':(j-196)//86==31,
        'omit_bank':(j>=196)&((j-196)%86>=76)&((j-196)%86<=84)
    }.items():yield name,np.where(deleted,0,x)


def run(key,patch):
    p,t,states=base_data(key)
    before=[a.tobytes()for a in BASE.network.values()]
    trees={}
    info={}
    for name,delta in parts(decode(patch)):
        actor,record=joint_read(delta)
        actual=present(p,actor)
        trees[name]=((F(1),actual),)
        failing=[];changed=[]
        for i,(_,_,legal,expected,state)in enumerate(states):
            pred=actor.predict(p,state)
            a=pred['q']
            competitors=[k for k,ok in enumerate(legal) if ok and k!=expected]
            gap=a[expected]-max(a[k]for k in competitors)
            if gap<LIMIT:failing.append(i)
            if gap<=0:changed.append(i)
        assert before==[a.tobytes()for a in BASE.network.values()]
        assert (not failing)==(name=='all')
        assert record['restored']
        info[name]=dict(words=record['words'],actual_leaf_count=len(actual),
              same_tree=actual==t,nonpositive_at_fixed=changed,bad_at_fixed=failing)
    assert trees['all']==((F(1),t),) and trees['base']==((F(1),present(p)),)
    other=context.load_independent(codec.decode(archive)['nominal_raw'],31)
    for label,law in [('learned',OWN),('independent',other)]:
        result=worldscores(p,law,trees)
        old=aggregate([result['base']],None)[0]
        for name,row in result.items():
            values=aggregate([row],None)[0]
            info[name][label]=dict(J=values['J'],delta={k:v-old[k] for k,v in values.items()})
    return info


if __name__=='__main__':
    patches={'627':read('upper.json')['results']['627']['patch'],'10':read('final10.json')['patch']}
    doc=dict(results={k:run(k,v)for k,v in patches.items()},
       files={f:digest(ROOT/f)for f in ('ablate.py','upper.json','final10.json',
                 '../e6_schedule/schedule_scoring.py')})
    print(json.dumps(doc,indent=2,sort_keys=True,allow_nan=False))
