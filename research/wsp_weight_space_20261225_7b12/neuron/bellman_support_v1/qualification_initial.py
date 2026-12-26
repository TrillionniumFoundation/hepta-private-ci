"""Analytic counterexample: a valid upper potential need not be the value function."""
from collections import defaultdict
from fractions import Fraction as F
import graph_core as graph
import qualification as previous

def run():
    result=previous.run()
    nodes=[
        dict(reachable=True,tick=0,fee=F(),positive=F(3,5),legal=(0,1,2,4,5),edges={1:((F(1),1),),2:((F(1),3),)}),
        dict(reachable=True,tick=1,fee=F(),positive=F(3,5),legal=(0,1,4,5),edges={1:((F(1),2),)}),
        dict(reachable=True,tick=2,fee=F(),positive=F(3,5),legal=(0,4,5),edges={}),
        dict(reachable=True,tick=1,fee=F(),positive=F(4,5),legal=(0,4,5),edges={})
    ]
    graph.validate(nodes)
    upper=(F(1),F(9,10),F(91,100),F(3,5));counts=defaultdict(int)
    for i,node in enumerate(nodes):
        rows=graph.scores(node,upper,F(5),counts,'synthetic_upper')
        graph.need(all(v<=upper[i] for v in rows.values()),'VALID_SUPERSOLUTION')
    wrong,info=graph.propose(nodes,upper,F(5),counts)
    graph.need(wrong==bytes([1,1,5,5]),'UPPER_GREEDY')
    values,policy=graph.price(nodes,F(5),counts)
    graph.certify(nodes,values,policy,F(5),counts)
    rows=graph.scores(nodes[0],values,F(5),counts,'synthetic_root')
    chosen=graph.first_max(rows,nodes[0]['edges'])
    graph.need(values[0]==F(29,50) and chosen==2 and policy==bytes([2,5,5,5]),'TRUE_VALUE_POLICY')
    graph.need(F(17,100)<values[0],'STRICT_UTILITY_DIFFERENCE')
    result['analytic_groups'].append('valid_upper_greedy_is_not_Bellman_greedy')
    result['additional_fixture']={'wrong_policy':[1,1,5,5],'exact_policy':[2,5,5,5],
        'old_utility':'17/100','exact_utility':'29/50','actual_Hepta_operations':0}
    result['additional_synthetic_counts']=dict(counts)
    return result
