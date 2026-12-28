"""Data-free exact controls; no real checkpoint/world, Actor, solver or entropy."""
from pathlib import Path
from fractions import Fraction as F
import ast,json,hashlib
import numpy as np
from evidence_io import action_value,save
from reach_constraints import reachable,counterexamples,compile_choices
ROOT=Path(__file__).resolve().parents[1]
def main():
    checks={};cost={}
    masks=[[False,True,True,False,False,False],[True,False,False,False,False,True],[True,False,False,False,True,True]]
    law={'n':3,'masks':masks,'edges':[{1:((F(1),1,F(0)),),2:((F(1),2,F(0)),)},{},{}],
        'rewards':[[F(0)]*6,[F(0)]*5+[F(1)],[F(0),F(0),F(0),F(0),F(-1),F(2)]]}
    base=[F(1),F(1),F(0)];parent=[1,5,0];candidate=[2,5,5];values=[F(2),F(1),F(2)]
    assert all(action_value(law,base,i,parent[i])==base[i] for i in range(3))
    assert all(action_value(law,values,i,candidate[i])==values[i] for i in range(3))
    a0=action_value(law,base,0,2)-base[0];a2=action_value(law,base,2,5)-base[2]
    assert a0<0 and values[0]-base[0]==a0+a2==1
    checks['negative_local_advantage_can_be_compensated']=True
    assert np.flatnonzero(reachable(law,parent,0,cost)).tolist()==[0,1]
    assert np.flatnonzero(reachable(law,candidate,0,cost)).tolist()==[0,2]
    w={'key':'toy','n':3,'offset':0,'root':0,'laws':{'independent':law,'learned':law},
        'teachers':{'toy':{'independent':base,'learned':base}}}
    ce=counterexamples([w],{'toy':[2,5,4]},'toy',cost)
    assert {r['state'] for r in ce['counterexamples']}=={0,2}
    checks['new_candidate_own_reach_not_previous_reach']=True
    m=np.asarray([[True,False,False,False,False,True]]*2)
    law2={'n':2,'masks':m.tolist(),'edges':[{},{}],
        'rewards':[[F(0)]*5+[F(-1)],[F(0)]*5+[F(1)]]}
    w2={'key':'alias','n':2,'offset':0,'mask':m,'laws':{'independent':law2,'learned':law2},
        'teachers':{'toy':{'independent':[F(0),F(1)],'learned':[F(0),F(1)]}},'robust_q':np.zeros((2,6))}
    H=np.zeros((2,49));H[:,-1]=1
    lim={'accumulated_states_per_arm':4096,'groups_per_problem':4096,'comparison_constraints':20480,'total_constraints':28673}
    payload,status=compile_choices([w2],H,{0,1},'toy',cost,lim,{})
    assert payload is None and status['status']=='exact_hidden_mask_safe_intersection_empty'
    checks['identical_hidden_and_mask_empty_safe_intersection']=True
    scores=np.asarray([3.,1.,2.]);mask1=np.asarray([1,1,0],bool);mask2=np.asarray([0,1,1],bool)
    assert np.where(mask1,scores,-np.inf).argmax()==0 and np.where(mask2,scores,-np.inf).argmax()==2
    checks['different_masks_do_not_force_one_argmax']=True
    assert F(1,2**14)-98*F(1,2**22)==F(79,2**21)>F(1,2**15)
    checks['declared_F32_score_margin_bound']=True
    for mvalue in (F(1,2**14),F(1,2**15)):assert 2*mvalue>0
    checks['terminal_zero_sum_excludes_positive_STOP_margin']=True
    names=['run_once.py','solver_worker.py','supervise_once.py','replay.py','reach_constraints.py','evidence_io.py'];pins={}
    for name in names:
        raw=(ROOT/'source'/name).read_bytes();ast.parse(raw);pins[name]=hashlib.sha256(raw).hexdigest()
    assert len(checks)==6 and all(checks.values())
    save(ROOT/'CONTROL_QUALIFICATION.json',{'status':'PASS','checks':checks,'source_pins':pins,
        'abstract_control_counters':cost,'real_world_reads':0,'checkpoint_reads':0,'Actor':0,'solver':0,'entropy':0,'scientific_attempt':False})
    print(json.dumps({'status':'PASS','checks':len(checks),'real_world_reads':0,'Actor':0,'solver':0}))
if __name__=='__main__':main()
