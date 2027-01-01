"""Fixed pure-synthetic checks, before any actual input path is admitted."""
from copy import deepcopy
from fractions import Fraction as F
from exact_math import Arithmetic
from filter_rule import filter_saved,verify_against_original_gate,need
from policy_flow import root_flow,verify_hinge_bound
from directed_mixture import envelopes
from qualification_reference import fixtures,reference,mean,h


def chosen_flags(law,parent,policy):
    flags=[]
    for i,action in enumerate(policy):
        a,b=law['A'][i][action],law['B'][i][action]
        value=1|int(a>=0)<<1|int(b<=0)<<2|int(a>=0 and b<=0)<<3
        for bit,k in ((4,5),(5,20),(6,80)):value|=int(a-k*b>=0)<<bit
        value|=int(action==parent[i])<<7;flags.append(value)
    return bytes(flags)


def run():
    ar=Arithmetic(max_operations=1000000,cpu_seconds=8,wall_seconds=10)
    cases=fixtures();need([len(x['policies']) for x in cases]==[12,192,108,108,4,2],'fixed complete fixture axes')
    policies=flow_calls=scalar_checks=mean_hinge_checks=0;changed=kept=max_nodes=max_leaves=0
    for case in cases:
        law,parent,eta=case['law'],case['parent'],case['eta']
        parent_flow=root_flow(law,parent,ar,eta);flow_calls+=1
        need(parent_flow['loss_pmf']==reference(law,parent,eta)['loss_pmf'],'independent parent path PMF')
        for policy in case['policies']:
            flags=chosen_flags(law,parent,policy)
            filtered,stats=filter_saved(parent,policy,flags)
            verify_against_original_gate(parent,policy,filtered,case['gates'],law['masks'])
            changed+=stats['replaced_old_actions'];kept+=stats['retained_nonparent_actions']
            for candidate,is_filtered in ((policy,False),(filtered,True)):
                actual=root_flow(law,candidate,ar,eta,old_policy=policy if is_filtered else None)
                expected=reference(law,candidate,eta,old=policy if is_filtered else None)
                need(all(actual[k]==v for k,v in expected.items()),'complete independent terminal-path reference')
                verify_hinge_bound(actual,parent_flow,ar,filtered=is_filtered)
                flow_calls+=1;scalar_checks+=len(expected);mean_hinge_checks+=1
                max_nodes=max(max_nodes,actual['nodes']);max_leaves=max(max_leaves,actual['terminal_paths'])
            policies+=1
    need(policies==426 and flow_calls==858 and mean_hinge_checks==852 and changed>0 and kept>0 and
         max_nodes==121 and max_leaves==27,'fixed scope and nontrivial filter/tree coverage')
    # A second independent min-eta reference checks the reused directed envelope consumer.
    pmfs=[[dict(payoff='-1',mass='1/4'),dict(payoff='1',mass='3/4')],
          [dict(payoff='0',mass='1/3'),dict(payoff='1/2',mass='2/3')]]
    exact={}
    for rows in pmfs:
        for row in rows:
            loss=-F(row['payoff']);exact[loss]=exact.get(loss,F(0))+F(row['mass'])/2
    target_mean=-mean(exact);target_risk=min(p+20*h(exact,p) for p in exact)
    envelope=envelopes(pmfs,['synthetic-one','synthetic-two'])
    need(F(envelope['reward_mean_interval'][0])<=target_mean<=F(envelope['reward_mean_interval'][1]) and
         F(envelope['cvar95_interval'][0])<=target_risk<=F(envelope['cvar95_interval'][1]),
         'exact synthetic uniform-mixture values enclosed')
    rejected=[]
    def rejects(name,function):
        try:function()
        except ValueError:rejected.append(name)
        else:raise ValueError('invalid synthetic accepted: '+name)
    rejects('nonbytes_parent',lambda:filter_saved([0],b'\x00',b'\xff'))
    rejects('short_flags',lambda:filter_saved(b'\x00',b'\x00',b''))
    rejects('action_outside_six',lambda:filter_saved(b'\x00',b'\x06',b'\x01'))
    rejects('parent_bit_lie',lambda:filter_saved(b'\x00',b'\x01',b'\xff'))
    rejects('joint_bit_lie',lambda:filter_saved(b'\x00',b'\x01',bytes([9])))
    rejects('nonzero_parent_advantage_flag',lambda:filter_saved(b'\x00',b'\x00',bytes([129])))
    mask=[[True,True,False,False,True,True]]
    rejects('parent_not_in_gate',lambda:verify_against_original_gate(b'\x00',b'\x01',b'\x01',
        [dict(joint_safe_bits=2)],mask))
    rejects('wrong_filtered_action',lambda:verify_against_original_gate(b'\x00',b'\x01',b'\x00',
        [dict(joint_safe_bits=3)],mask))
    rejects('nonboolean_mask',lambda:verify_against_original_gate(b'\x00',b'\x01',b'\x00',
        [dict(joint_safe_bits=1)],[[1,True,False,False,True,True]]))
    base=cases[0];law=base['law'];parent=base['parent'];eta=base['eta']
    bad=deepcopy(law);bad['edges'][0][1]=[(F(1,2),1,F(1,10))]
    rejects('incomplete_probability',lambda:root_flow(bad,parent,ar,eta))
    bad=deepcopy(law);bad['posterior'][0]=F(2)
    rejects('outside_posterior',lambda:root_flow(bad,bytes([5,4]),ar,eta))
    bad=deepcopy(law);bad['edges'][0][1]=[(F(1),1,F(-1,10))]
    rejects('negative_fee',lambda:root_flow(bad,parent,ar,eta))
    bad=deepcopy(law);bad['edges'][0][1]=[(F(1),0,F(0))]
    rejects('backward_edge',lambda:root_flow(bad,parent,ar,eta))
    bad=deepcopy(law);bad['intervals'][0]=(F(1),F(2))
    rejects('fee_outside_saved_interval',lambda:root_flow(bad,parent,ar,eta))
    rejects('unbounded_exponent_lexeme',lambda:ar.parse('1e100000000'))
    rejects('duplicate_payoff_atom',lambda:envelopes([[dict(payoff='0',mass='1/2'),dict(payoff='0',mass='1/2')]],['x']))
    need(len(rejected)==16,'complete fixed invalid-fixture axis')
    return dict(complete=True,actual_inputs_read=0,synthetic_graphs=6,policies=policies,
        root_flow_calls=flow_calls,independent_path_comparisons=852,independent_scalar_or_PMF_checks=scalar_checks,
        mean_hinge_proof_checks=mean_hinge_checks,maximum_prefix_nodes=max_nodes,maximum_terminal_paths=max_leaves,
        replaced_actions=changed,retained_nonparent_actions=kept,rejections=rejected,
        exact_uniform_mixture_envelope_check=True,arithmetic=ar.summary())
