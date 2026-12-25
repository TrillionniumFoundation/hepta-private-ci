"""Small adversarial examples isolate real decision and downstream risks."""
from fractions import Fraction as F
from collections import Counter
from conditional_gate import backup,choose,backward,evaluate,save
from pathlib import Path

def graph(reward,edges,masks):
    return dict(n=len(reward),rewards=tuple(tuple(map(F,r)) for r in reward),
        edges=tuple(tuple(r) for r in edges),masks=tuple(tuple(m) for m in masks))

def main():
    records=[]
    def check(name,condition):
        if not condition:raise AssertionError(name)
        records.append(dict(name=name,passed=True))
    masks=[[True,True,False,False,False,False],[True,False,False,False,False,True]]
    edges=[[None,((F(1),1,F(0)),),None,None,None,None],[None]*6]
    rewards=[[0]*6,[0,0,0,0,0,-1]]
    law=graph(rewards,edges,masks);laws={k:law for k in ("independent","learned")}
    parent=[1,0];candidate=[1,5];v0={k:[F(0),F(0)] for k in laws}
    adv={k:[backup(law,v0[k],i,a)-v0[k][i] for i,a in enumerate(candidate)] for k in laws}
    root_only=choose(parent,candidate,0,adv,"root_only")
    both=choose(parent,candidate,0,adv,"both_one_step")
    check("root_action_unchanged_and_root_advantage_zero_but_root_harm",
        root_only==candidate and adv["independent"][0]==0 and evaluate(law,root_only,Counter(),1,2)[0]==-1)
    check("all_state_gate_blocks_downstream_harm",both==parent)
    edges[0][1]=((F(1),1,F(1,2)),);rewards[1][5]=1
    law=graph(rewards,edges,masks);laws={k:law for k in laws};parent=[0,0];candidate=[1,5]
    adv={k:[backup(law,v0[k],i,a)-v0[k][i] for i,a in enumerate(candidate)] for k in laws}
    one=choose(parent,candidate,0,adv,"both_one_step");later,val=backward(laws,v0,parent,candidate,Counter())
    check("parent_continuation_guard_is_sufficient_but_not_necessary",one==[0,5] and later==candidate and val["learned"][0]==F(1,2))
    adv={"independent":[F(1)],"learned":[F(-1)]};parent=[0];candidate=[5]
    check("single_law_gate_can_harm_other_law",choose(parent,candidate,0,adv,"independent_only")==candidate and choose(parent,candidate,0,adv,"both_one_step")==parent)
    adv={k:[F(1,2048)] for k in laws}
    check("positive_error_margin_abstains_on_too_small_improvement",choose(parent,candidate,0,adv,"both_one_step")==candidate and choose(parent,candidate,0,adv,"both_margin_1over1024")==parent)
    save(Path(__file__).parent.parent/"SYNTHETIC_QUALIFICATION.json",dict(checks=records,passed=len(records),scientific_worlds=0,new_actor_calls=0))

if __name__=="__main__":main()
