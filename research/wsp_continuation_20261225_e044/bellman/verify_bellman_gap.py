"""Read-only attribution on a fixture and the saved first LS159 training world.

No encoder forward, new world, fitting, parameter write or candidate selection.
The saved world is training data and supplies no new generalization evidence.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
import bellman_gap as bg

HERE = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def fixture():
    posterior, choices = [F(1,2), F(3,4), F(1,4), F(99,100)], [0,5,4,5]
    branches = [{1:[(F(1,3),1),(F(2,3),2)]}, {1:[(F(1),3)]}, {1:[(F(1),3)]}, {}]
    nodes = []
    for i, (p, action) in enumerate(zip(posterior, choices)):
        correct = p if action == 5 else 1-p
        pmf = {F(0):F(1)} if action == 0 else {F(1):correct,F(-1):1-correct}
        nodes.append({'physical':i,'fee':F(0),'tick':[0,1,1,2][i],
                      'terminal_pmfs':{action:pmf},'continuations':branches[i]})
    problem = {'nodes':nodes,'eta':F(1),'multiplier':F(5),'call_cost':F(1,100),'tail_mass':F(1,20)}
    reference = bg.teacher(problem)
    assert reference['actions'] == bytes([1,1,1,5])
    result = bg.compare(problem, bytes([1,5,1,5]), reference)
    c, t = result['candidate'], result['teacher']
    assert c['root_support_gap'] == F(47,300)
    assert c['occupancy'] == [F(1),F(1,3),F(2,3),F(2,3)]
    assert c['metrics']['support'] == F(119,150) and t['metrics']['support'] == F(19,20)
    assert t['metrics']['eta_gap'] == F(2,5) and c['metrics']['eta_gap'] == 0
    assert result['J_difference_teacher_minus_candidate'] == F(167,300)
    assert len(c['positive_gap_states']) == 1 and c['positive_gap_states'][0]['node'] == 1
    assert bg.compare(problem,reference['actions'],reference)['candidate']['root_support_gap'] == 0
    return {'passed':True,'scope':'abstract four-node reward MDP, not a Hepta market',
            'problem':bg.identity(problem),'verification':bg.summarize(result)}


def saved_world(source_root, run_root):
    protocol, seal = load(run_root/'PROTOCOL.json'), load(run_root/'CANDIDATES_SEALED.json')
    for name, expected in protocol['sources'].items():
        assert pin((source_root/name).read_bytes()) == expected, ('frozen source changed',name)
    world_path = run_root/'FIRST_TRAIN_WORLD.private.json.gz'
    data = load(world_path)
    assert data['public'] == load(run_root/'TRAIN_PUBLICS.json')[0]
    sys.path.insert(0,str(source_root/'source'))
    import policy
    import risk_graph as risk
    import risk_summary as summary
    keys = [(int(i),F(fee)) for i,fee in data['augmented_keys']]
    index = {key:i for i,key in enumerate(keys)}
    edges = [[None if row is None else [(F(p),int(child),F(cost)) for p,child,cost in row]
              for row in state] for state in data['edges']]
    law = {'n':len(data['states']),'masks':data['masks'],'edges':edges}
    augmented = {'keys':keys,'index':index,'edges':risk.rebind(law,keys,index)}
    world = {'public':data['public'],'states':data['states'],'law':law,
             'posterior':[F(x) for x in data['posterior']], 'augmented':augmented,
             'out':np.asarray(data['out']), 'phi':np.asarray(data['phi'])}
    eta = F(protocol['eta'])
    choices = []
    for n, (physical, fee) in enumerate(keys):
        d, shift = float(2*world['posterior'][physical]-1),float(world['phi'][n,51])
        choices.append((0,4,5)[int(np.argmax([0.,-d-shift,d-shift]))])
    policies, candidate_pins = {}, {}
    e6 = bytes.fromhex(data['e6'])
    policies['e6'] = bytes(e6[i] for i,fee in keys)
    deltas = {'zero159':np.zeros((3,53))}
    for name in ('direct_raw','adam_raw','direct49_raw'):
        raw = (run_root/(name+'.f64le')).read_bytes()
        assert pin(raw) == seal['candidate_files'][name+'.f64le']
        deltas[name] = np.frombuffer(raw,dtype='<f8').reshape(3,53)
        candidate_pins[name] = pin(raw)
    for name, delta in deltas.items():
        actions = bytearray(len(keys))
        for n, (i,fee) in enumerate(keys):
            actions[n] = policy.action(np,world['out'][i,:3],0.,world['phi'][n],
                world['posterior'][i],world['law']['masks'][i],'direct159',delta)[0]
        policies[name] = bytes(actions)
    groups, machine_pmfs = {}, {}
    for scope, allowed, teacher_name, value_name in [
        ('fixed_terminal',choices,'teacher','restricted_value'),
        ('all_terminals',[(0,4,5)]*len(keys),'unrestricted','unrestricted_value')]:
        problem = bg.make_problem(world,allowed,eta)
        reference = bg.teacher(problem)
        assert reference['actions'] == bytes.fromhex(data[teacher_name])
        assert reference['values'][0] == F(data[value_name])
        reports = {}
        for label, actions in {**policies,'teacher':reference['actions']}.items():
            if scope == 'fixed_terminal' and label == 'e6':
                continue
            result = bg.compare(problem,actions,reference)
            for member, used_actions in [('candidate',actions),('teacher',reference['actions'])]:
                if used_actions not in machine_pmfs:
                    machine_pmfs[used_actions] = risk.policy_pmf(law,world['posterior'],augmented,used_actions,Counter())
                original = machine_pmfs[used_actions]
                assert result[member]['payoff'] == original['payoff']
                assert result[member]['metrics']['calls'] == original['calls']
                metrics = summary.metrics(original['payoff'],original['calls'],eta)
                assert all(result[member]['metrics'][k] == v for k,v in metrics.items())
            reports[label] = bg.summarize(result)
        groups[scope] = {'problem':bg.identity(problem),'policies':reports}
    e6_metrics = groups['all_terminals']['policies']['e6']['candidate']['metrics']
    budgets = {}
    for label, report in groups['all_terminals']['policies'].items():
        m = report['candidate']['metrics']
        budgets[label] = {'mean_minus_E6':str(F(m['mean'])-F(e6_metrics['mean'])),
            'risk_minus_E6':str(F(m['pooled_CVaR95'])-F(e6_metrics['pooled_CVaR95'])),
            'calls_minus_E6':str(F(m['calls'])-F(e6_metrics['calls'])),
            'J_minus_E6':str(F(m['J'])-F(e6_metrics['J']))}
    return {'passed':True,'world_file':pin(world_path.read_bytes()),
        'checkpoint':protocol['checkpoint'],'seal':pin((run_root/'CANDIDATES_SEALED.json').read_bytes()),
        'candidate_pins':candidate_pins,'physical_states':len(data['states']),
        'augmented_states':len(keys),'source_pins_checked':True,
        'new_worlds':0,'encoder_forwards':0,'new_training_candidates':0,
        'parameter_writes':0,'used_for_selection':False,'groups':groups,'budgets_vs_E6':budgets,
        'scope':'first saved training world; learned-law state/action attribution only; no test tuning or weight localization'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ls159-root',type=Path,required=True)
    parser.add_argument('--run-root',type=Path,required=True)
    args = parser.parse_args()
    wall,cpu = time.monotonic(),time.process_time()
    result = {'schema':'hepta-readonly-bellman-attribution-v1','fixture':fixture(),
              'saved_training_world':saved_world(args.ls159_root,args.run_root)}
    result['CPU_seconds'],result['wall_seconds'] = time.process_time()-cpu,time.monotonic()-wall
    result['helper_sources'] = {p.name:pin(p.read_bytes()) for p in [HERE/'bellman_gap.py',Path(__file__)]}
    target = HERE/'BELLMAN_GAP_VERIFICATION.json'
    with target.open('x') as stream:
        json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write('\n')
    q = result['saved_training_world']
    compact = {}
    for name,row in q['groups']['all_terminals']['policies'].items():
        c = row['candidate']
        compact[name] = {'metrics':{k:float(F(v)) for k,v in c['metrics'].items()},
            'support_gap':float(F(c['root_support_gap'])),
            'positive_gap_states':c['positive_Bellman_gap_states'],
            'gap_by_action':{k:float(F(v)) for k,v in c['gap_by_action'].items()},
            'telescoping_residual':c['telescoping_residual'],
            'J_decomposition_residual':row['J_decomposition_residual']}
    print(json.dumps({'passed':True,'physical':q['physical_states'],'augmented':q['augmented_states'],
        'policies':compact,'CPU_seconds':result['CPU_seconds'],'result':str(target)}),flush=True)


if __name__ == '__main__':
    main()
