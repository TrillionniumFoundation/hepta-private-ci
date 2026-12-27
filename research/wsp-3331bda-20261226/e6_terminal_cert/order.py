"""One local charge-order witness. No private data or model retraining."""
from fractions import Fraction as F
from argparse import ArgumentParser
from pathlib import Path
import json
from model import scenarios,ROOT,S,sha,canonical


def run(repo):
    cfg,ctx,own,confusion,worlds=scenarios(repo.resolve())
    info=json.loads((ROOT/'trace.json').read_bytes())['witnesses'][1]
    assert info['allow'] is False
    case,=info['strict_advantage']
    w=worlds[case['world']]
    assert case['world']==45 and case['weight']['ratio']=='1/128'
    assert w['read_price'][2]==w['read_price'][3] and w['read_delay'][2:4]==[2,1]
    oracle=ctx.Oracle(w,own,confusion)
    def path(mode,orders):
        state=ctx.initial(w)
        fee=F(0)
        additions=[]
        for i,a in enumerate(orders):
            assert ctx.legal(w,state)[a]
            if a==2:
                additions.append(w['read_price'][i])
                fee+=F(additions[-1])
            additions.append(w['latency_price']*w['duration'][i])
            fee+=F(additions[-1])
            if i<3:
                state=ctx.successor(w,state,a)
        assert ctx.due_request(w,state,orders[3])==4
        raw=oracle.belief(state) @ oracle.transitions[3] @ oracle.emissions[3]
        leaves=case[mode+'_leaves']
        check=[]
        for event,leaf in zip((-1,0,1),leaves,strict=True):
            completion={'failure':True} if event==-1 else {'observation':event}
            s=ctx.successor(w,state,orders[3],dict(observation_tick=4,**completion))
            assert ctx.legal(w,s)[leaf['action']] and leaf['calls']==5
            assert leaf['suffix']==[[orders[2],-2],[orders[3],event]]
            assert F(s['charges'])==F(leaf['fee'])
            posterior=F(oracle.posterior(s))
            assert posterior==F(leaf['posterior'])
            check.append((posterior,leaf['action']))
        sequential=0.
        for x in additions:
            sequential+=x
        assert all(F(x['fee'])==F(sequential) for x in leaves)
        return (fee,tuple(map(float,raw)),check),dict(additions=[str(x) for x in additions],
                exact_sum=str(fee),rounded_sum=str(F(sequential)),q24=round(S*F(sequential)))

    left,old=path('old',(1,1,1,2))
    right,new=path('new',(1,1,2,1))
    assert left==right and old['q24']==new['q24']
    benefit=F(old['rounded_sum'])-F(new['rounded_sum'])
    assert benefit==F(1,2**58)==F(case['local_gap']['ratio'])
    assert benefit/128==F(info['loss']['ratio'])
    return dict(world=case['world'],old=old,new=new,unmixed_difference=str(benefit),
                weighted_difference=str(benefit/128))


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('--repo',type=Path,required=True)
    options=parser.parse_args()
    print(json.dumps(run(options.repo),sort_keys=True))
