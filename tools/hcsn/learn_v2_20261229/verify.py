"""Post-run verification from emitted values. Python integers and exact fractions only."""
from pathlib import Path
from fractions import Fraction
from hashlib import sha256
import json
import struct
import argparse

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_v2_20261229'
Q,R=2**24,2**37
START=86_400_000_000
PREFIX='cell_journal::tests::temporal::v2::learner::'
CASES=('causal_credit_arms_and_observed_zero_feedback',
       'cold_selector_recovery_and_terminal_withdrawal',
       'reject_pending_stale_history_and_every_payload_byte',
       'two_roles_two_successions_exact_states_and_reversible_selection')


def require(condition,message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def table(bias,tau,level):
    # Direct weighted sum with no bounded i128 intermediates or sign correction.
    states=[]
    previous=0
    previous_time=None
    for now,drive in zip((10,20,8212),(0,Q,level*Q),strict=True):
        value=drive*R
        if previous_time is not None:
            dt=now-previous_time
            value=int(Fraction(previous*tau+value*dt,tau+dt))
        states.append(value)
        previous=value
        previous_time=now
    return states


def mul(a,b):
    return round(Fraction(a*b,Q))


def changes(bias,states,mode='Routed'):
    integral=int(Fraction(states[1],R))
    frac=states[1]-integral*R
    row=[Q,int(Fraction(frac,2**13))]
    residual=Q-bias
    signal={'Routed':[residual,-residual],'Shuffled':[-residual,residual],
            'Scalar':[0,0],'NoEligibility':[0,0]}[mode]
    delta=[mul(mul(mul(x,Q//2),Q//2),y) for x,y in zip(row,signal,strict=True)]
    require(max(map(abs,delta))<=Q//4 and sum(map(abs,delta))<=Q//2,'trust')
    return row,delta


def vectors():
    bias,tau=0,START
    rows=[]
    for i in range(1,4):
        states=table(bias,tau,1)
        elig,delta=changes(bias,states)
        raw=struct.pack('<qQ',bias,tau)
        step=dict(generation=i,bias_q24=bias,tau_us=tau,state_q61=states,
                  projected_q24=[int(Fraction(z,R)) for z in states],
                  payload_sha256=sha(raw))
        if i!=3:
            step.update(eligibility=elig,delta_q24=delta)
            tau+=int(Fraction(tau*delta[1],Q))
            bias+=delta[0]
        rows.append(step)
    return rows


def reference():
    rows=vectors()
    def trace(i,y):
        b,t=rows[i-1]['bias_q24'],rows[i-1]['tau_us']
        return [f'Q61-TRACE {i} {k} {y} {b} {t} {value} {int(Fraction(value,R))}'
                for k,value in enumerate(table(b,t,y))]
    one=trace(1,1)
    credit=[]
    for arm in ('Routed','Shuffled','Scalar','NoEligibility'):
        _,(a,b)=changes(0,rows[0]['state_q61'],arm)
        credit.append(f'Q61-ARM {arm} {a} {b}')
    after=int(Fraction(START*rows[0]['state_q61'][2]+788*Q*R,START+788))
    return {
        PREFIX+CASES[0]:one+credit+trace(1,0),
        PREFIX+CASES[1]:[f'Q61-RESTORED 1 4 0 {after} 1','Q61-COLD {} {} {} true true 5 3'.format(
            START,rows[1]['bias_q24'],rows[1]['tau_us'])],
        PREFIX+CASES[2]:one*2,
        PREFIX+CASES[3]:(one+trace(2,1)+trace(3,1))*2,
    }


def numerics():
    rows=vectors()
    exact=reference()
    count=sum(line.startswith('Q61-TRACE') for cases in exact.values() for line in cases)
    require(count==30,'trace count')
    return dict(rows=rows,expected_trace_rows=count,after_withdrawal=exact[PREFIX+CASES[1]][0],expected_arms=4,expected_processes=5)


def verify(data,root=OUT):
    tree=json.loads((root/'TREE.json').read_bytes())
    require(sha((root/'LEARN.patch').read_bytes())==tree['patch_sha256'],'patch')
    require(tree['tree_files']==187 and len(tree['files'])==9 and
            len(tree['unchanged_history'])==3 and
            not set(tree['files']).intersection(tree['unchanged_history']),'history')
    for key in ('q61_learning.rs','q61_learning_tests.rs'):
        require(sha((HERE/key).read_bytes())==tree['files']['hepta-neuron/src/'+key]['sha256'],key)
    for k,t in [('tree','index_sha256'),('source','before'),('revision','main'),('patch','patch_sha256')]:
        require(tree[t]==data[k],k)
    require(data['build_command']==['cargo','test','-p','codex-hepta-neuron','--lib',
                                    '--offline','-j','1','--no-run'],'offline build')
    require(data['cleanup'] is True and data['listed']==351 and
            all(data[k] is False for k in ('authority','production','deployment')),'scope')
    require(type(data['all_library_tests']) is bool,'suite')
    require(data['exact_cases']==reference(),'independent numerical reconstruction')
    return dict(**numerics(),matched=True,measured_tests=len(data['exact_cases']),
                library_suite_passed=351 if data['all_library_tests'] else None,
                tree=tree['index_sha256'],native_warnings=data['warnings'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',nargs='?',type=Path)
    a=p.parse_args()
    result=verify(json.loads(a.file.read_bytes())) if a.file else numerics()
    print(json.dumps(result,indent=2,sort_keys=True))

