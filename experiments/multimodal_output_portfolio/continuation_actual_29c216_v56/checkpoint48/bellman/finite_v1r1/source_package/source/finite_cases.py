"""Eight declared synthetic control graphs; no actual model/target claims."""
from fractions import Fraction as F
from copy import deepcopy

P=F(1,2000)
LEAVES=tuple('l%02d'%i for i in range(16))
UNIFORM=(F(1,16),)*16
SKEW=(F(1009,1024),)+(F(1,1024),)*15


def node(hard, *, level=0, flow=None, reset=None, probabilities=UNIFORM):
    actions={'stop':{}}
    if flow is not None:
        actions['flow:U']={'children':flow,'probabilities':probabilities,'fee':4*P}
    if reset is not None:
        actions['reset']={'child':reset}
    return {'hard':F(hard),'emit':P,'decision':P if level else F(0),
            'entry':P if level else F(0),
            'features':(F(1),F(level,2),F(level>0),F(1),F(0),F(2-level,2),F(0),F(0),F(0)),
            'actions':actions}


def base(name,root_h=(F(1,10),F(1,10)),branch_h=(F(1,8),F(1,8)),leaf_h=F(7,8)):
    children=('b0','b1')+LEAVES[:14]
    nodes={'r0':node(root_h[0],level=2,flow=children,reset='b0'),
           'r1':node(root_h[1],level=2,flow=children,reset='b1'),
           'b0':node(branch_h[0],level=1,flow=LEAVES),
           'b1':node(branch_h[1],level=1,flow=LEAVES)}
    nodes.update({key:node(leaf_h) for key in LEAVES})
    return {'schema':'ndu.finite-bellman.input.v1','case':name,'nodes':nodes,
            'roots':('r0','r1'),'prefix_costs':(10*P,10*P),
            'policy':{key:'stop' for key in nodes}}


def fixtures():
    equal=base('equal_stops',(F(1,2),)*2,(F(1,2),)*2,F(1,2))
    own=base('all_action_own_children')
    alias=base('alias_opposite_reset',(F(9,10),F(1,10)),(F(1,8),F(7,8)))
    for name in ('r0','r1','b0','b1'):
        del alias['nodes'][name]['actions']['flow:U']
    shared=base('shared_reset')
    for name in ('r0','r1'):
        del shared['nodes'][name]['actions']['flow:U']
        shared['nodes'][name]['actions']['reset']['child']='b0'
        shared['policy'][name]='reset'
    del shared['nodes']['b1']['actions']['flow:U']
    unreachable=deepcopy(shared);unreachable['case']='unreachable_local_improvement'
    for name in ('r0','r1'):
        unreachable['nodes'][name]['hard']=F(9,10)
        unreachable['policy'][name]='stop'
    tie=deepcopy(alias);tie['case']='reset_exact_tie'
    for name in ('r0','r1'):
        tie['nodes'][name]['hard']=F(1,2)
        tie['policy'][name]='reset'
    for name in ('b0','b1'):
        tie['nodes'][name]['hard']=F(1,2)
        tie['nodes'][name]['emit']=F(0)
        tie['nodes'][name]['decision']=F(0)
    skew=base('skew_probability',branch_h=(F(3,10),F(1,8)))
    for key,n in skew['nodes'].items():
        if 'flow:U' in n['actions']:
            n['actions']['flow:U']['probabilities']=SKEW
    for i,key in enumerate(LEAVES):
        skew['nodes'][key]['hard']=F(12+(i%4),16)
    skew['policy']['r0']=skew['policy']['r1']='flow:U'
    permuted=deepcopy(skew);permuted['case']='skew_atom_permutation'
    for n in permuted['nodes'].values():
        if 'flow:U' in n['actions']:
            spec=n['actions']['flow:U']
            spec['children']=tuple(reversed(spec['children']))
            spec['probabilities']=tuple(reversed(spec['probabilities']))
    return (equal,own,alias,shared,unreachable,tie,skew,permuted)
