"""Predeclared synthetic qualification of the new all-prior verifier."""
from collections import defaultdict
from copy import deepcopy
from fractions import Fraction as F
from hull_core import Algebra, Compiler, action_at
from local_certificate import Verifier
from reference import Reference
import legacy_qualification as legacy


def verify_cache(compiler, laws, eta, cost):
    counts = defaultdict(int)
    verifier = Verifier(laws,eta,cost,counts)
    receipts = []
    for index,depth in sorted(compiler.cache,key=lambda key:(key[1],-key[0])):
        receipts.append(verifier.verify_node(index,depth,compiler.cache[(index,depth)]))
    assert len(verifier.verified) == len(compiler.cache)
    return verifier, counts, receipts


def run():
    fixtures = []
    left = [legacy.row(0,F(1),edges={2:((F(9,10),1),(F(1,10),2))}),
            legacy.row(1,F(1)),legacy.row(2,F(1))]
    right = [legacy.row(0,F(0),edges={2:((F(1,10),1),(F(9,10),2))}),
             legacy.row(1,F(0)),legacy.row(2,F(0))]
    fixtures.append(('law_information',(left,right),F(2),F(1,100),1))
    left = deepcopy(left);right = deepcopy(right)
    left[0]['edges'][2] = ((F(1),1),(F(0),2))
    right[0]['edges'][2] = ((F(0),1),(F(1),2))
    fixtures.append(('zero_law_weight',(left,right),F(2),F(1,100),1))
    terminal = ([legacy.row(0,F(1,2))],[legacy.row(0,F(1,2))])
    fixtures.append(('strict_tie',terminal,F(2),F(0),0))
    fees = ([legacy.row(0,F(1,2),edges={1:((F(1),1),)}),
             legacy.row(1,F(1,2),F(1,5))],)*2
    fixtures.append(('physical_fee_once',fees,F(2),F(1,100),1))
    left = [legacy.row(0,F(1),edges={2:((F(1),1),(F(0),2),(F(0),3))}),
            legacy.row(1,F(1)),legacy.row(2,F(1)),legacy.row(3,F(1,2))]
    right = [legacy.row(0,F(0),edges={2:((F(0),1),(F(1),2),(F(0),3))}),
             legacy.row(1,F(0)),legacy.row(2,F(0)),legacy.row(3,F(1,2))]
    fixtures.append(('both_laws_zero_branch',(left,right),F(2),F(1,100),1))
    records = []
    information = None
    for name,laws,eta,cost,depth in fixtures:
        compiler,heads,counts,old_proofs = legacy.compare(laws,eta,cost,depth)
        verifier,proof_counts,receipts = verify_cache(compiler,laws,eta,cost)
        records.append(dict(name=name,old_Cartesian_and_Bayes_counts=dict(counts),
            new_certificate_counts=dict(proof_counts),node_certificates=receipts))
        if name == 'law_information':
            assert heads['value']['cuts'] == (F(0),F(21,200),F(179,200),F(1))
            assert [action_at(compiler.algebra,heads,t)[0] for t in (F(0),F(1,2),F(1))] == [4,2,5]
            information = (compiler,verifier,laws,eta,cost)
        elif name == 'strict_tie':
            assert action_at(compiler.algebra,heads,F(1,2))[0] == 0
        elif name == 'physical_fee_once':
            assert action_at(compiler.algebra,heads,F(1,2))[1][1] == -F(11,50)
    # A complete seven-tick deterministic chain has only 21 stopping policies.
    chain = tuple([legacy.row(i,F(1-law),F(i,10),
                     {1:((F(1),i+1),)} if i<6 else {}) for i in range(7)] for law in range(2))
    counts = defaultdict(int);eta,cost=F(2),F(1,100)
    compiler = Compiler(chain,eta,cost,counts)
    heads = compiler.compile(0,6)
    reference = Reference(chain,eta,cost,counts)
    policies = [tuple(x-cost*i for x in reference.terminal_pair(i,a)) for i in range(7) for a in (0,4,5)]
    compiler.algebra.certificate(heads['value'],policies)
    for theta in (F(0),F(1,2),F(1)):
        assert action_at(compiler.algebra,heads,theta)[1] == reference.bayes(0,6,theta)
    verifier,proof_counts,receipts = verify_cache(compiler,chain,eta,cost)
    records.append(dict(name='full_depth_six_chain_21_stopping_policies',
        independent_stopping_policies=21,compiler_and_reference_counts=dict(counts),
        new_certificate_counts=dict(proof_counts),node_certificates=receipts))
    # Exact line families include equal slopes, point-only lines and endpoint ties.
    line_counts=defaultdict(int);proof_counts=defaultdict(int)
    algebra=Algebra(line_counts);v=Verifier(terminal,F(2),F(0),proof_counts)
    families=[((F(0),F(0)),),((F(1),F(0)),(F(0),F(1))),
        ((F(1),F(0)),(F(0),F(1)),(F(1,2),F(1,2))),
        ((F(0),F(0)),(F(1),F(1)),(F(2),F(2)),(F(2),F(2))),
        tuple((F(a),F(b)) for a in range(-2,3) for b in range(-2,3))]
    for family in families:
        head=algebra.upper(family);algebra.certificate(head,family)
        claimed=v.canonical(head)
        actions={i:v.canonical(dict(vectors=(pair,),cuts=(F(0),F(1)))) for i,pair in enumerate(family)}
        v.maximum(claimed,actions)
    rejected=[]
    def must_reject(name,operation):
        try:
            operation()
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError('unrejected invalid certificate: '+name)
    good_left=v.canonical(dict(vectors=((F(1),F(0)),),cuts=(F(0),F(1))))
    good_right=v.canonical(dict(vectors=((F(0),F(1)),),cuts=(F(0),F(1))))
    endpoints_only=v.canonical(dict(vectors=((F(1),F(1)),),cuts=(F(0),F(1))))
    assert all(v.value(endpoints_only,t)==max(v.value(good_left,t),v.value(good_right,t)) for t in (F(0),F(1)))
    assert v.value(endpoints_only,F(1,2)) != max(v.value(good_left,F(1,2)),v.value(good_right,F(1,2)))
    must_reject('global_endpoints_match_but_interior_wrong',lambda:v.maximum(endpoints_only,{0:good_left,1:good_right}))
    must_reject('membership_alone_misses_dominant_line',lambda:v.maximum(good_left,{0:good_left,1:good_right}))
    must_reject('wrong_internal_crossing',lambda:v.canonical(dict(vectors=((F(0),F(1)),(F(1),F(0))),cuts=(F(0),F(1,3),F(1)))))
    must_reject('decreasing_slopes',lambda:v.canonical(dict(vectors=((F(1),F(0)),(F(0),F(1))),cuts=(F(0),F(1,2),F(1)))))
    must_reject('duplicate_parallel_retained_lines',lambda:v.canonical(dict(vectors=((F(1),F(1)),(F(2),F(2))),cuts=(F(0),F(1,2),F(1)))))
    compiler,good_verifier,laws,eta,cost=information
    bad=deepcopy(compiler.cache[(0,1)])
    bad['actions'][2]['vectors']=tuple(tuple(x-cost for x in pair) for pair in bad['actions'][2]['vectors'])
    bad_verifier=Verifier(laws,eta,cost,defaultdict(int))
    bad_verifier.verified={key:value for key,value in good_verifier.verified.items() if key!=(0,1)}
    must_reject('current_call_cost_subtracted_twice',lambda:bad_verifier.verify_node(0,1,bad))
    return dict(passed=True,graph_fixtures=records,line_families=len(families),
        line_family_counts=dict(line_counts),line_certificate_counts=dict(proof_counts),
        rejected_invalid_certificates=rejected,actual_worlds_loaded=0,actual_Actor_calls=0,
        actual_graph_value_DPs=0,new_worlds=0)
