"""Post-hoc factorial attribution and calibration gauge; no new model edit."""
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import time

import numpy as np

HERE = Path(__file__).parent
ROOT = HERE.parent
GRAPH_ROOT = Path('/tmp/hepta-wsp-3fa/neuron/advantage_confirmation_v1')
ORACLE = ROOT/'neuron_audit_repo/qualification/wsp_robust_actual_replay_20261201/validate.py'


def pair(x):
    return [str(x.numerator), str(x.denominator)]


def gauge(old, new_terminal):
    result = old.copy()
    result[:, 4:] = new_terminal
    old_c = np.maximum(0., old[:, 4:].max(1))
    new_c = np.maximum(0., result[:, 4:].max(1))
    result[:, 1:4] += (new_c-old_c)[:, None]
    return result


def main():
    started = time.process_time()
    assert hashlib.sha256(ORACLE.read_bytes()).hexdigest() == 'c03df07b0595f043c31b3bf8309d3ccc15ca7733663ab7306188d7702e552449'
    spec = importlib.util.spec_from_file_location('independent_exact_policy', ORACLE)
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    controls = []
    fixtures = [
        ('stop_anchor_tie_becomes_continuation_tie', [0.,0.,-1.,-1.,0.,0.], [-.5,.5]),
        ('positive_anchor_tie_becomes_stop_tie', [0.,.5,-1.,-1.,-.5,.5], [0.,0.]),
        ('strict_old_margin_lost_in_binary64_addition', [0.,math.nextafter(1e-20,-math.inf),-1.,-1.,-1e-20,1e-20], [-.5,.5]),
    ]
    for name, old, new in fixtures:
        result = gauge(np.asarray([old]), np.asarray([new]))[0]
        assert int(np.argmax(old)) != int(np.argmax(result))
        controls.append({'name':name, 'old_scores':old, 'new_terminal_scores':new,
                         'gauge_scores':result.tolist(), 'old_action':int(np.argmax(old)),
                         'gauge_action':int(np.argmax(result)), 'general_policy_invariance_refuted':True})
    out = HERE/'counterfactuals'
    out.mkdir(exist_ok=False)
    worlds = []
    for ordinal in range(128):
        directory = GRAPH_ROOT/f'world_{ordinal:03d}'
        graph_raw = (directory/'graph.private.json.gz').read_bytes()
        graph = json.loads(gzip.decompress(graph_raw))
        old = np.load(directory/'arrays.private.npz',allow_pickle=False)['KEEP_scores']
        new_raw = (HERE/'observations'/f'world_{ordinal:03d}.npz').read_bytes()
        import io
        new = np.load(io.BytesIO(new_raw),allow_pickle=False)['COMPILE_B_scores']
        record = json.loads((HERE/'observations'/f'world_{ordinal:03d}.json').read_bytes())
        masks = np.asarray(graph['masks'],dtype=bool)
        base_actions = np.where(masks,old,-np.inf).argmax(1)
        base_values = oracle.exact_values(graph,base_actions)
        root = graph['initial']
        keep_q = old.copy()
        keep_q[:,4:] = new[:,4:]
        shifted = gauge(old,new[:,4:])
        sign = old.copy()
        for i in range(len(old)):
            t = graph['terminal'][i]
            if (t[4] > t[5] and old[i,4] < old[i,5]) or (t[5] > t[4] and old[i,5] < old[i,4]):
                sign[i,4],sign[i,5] = old[i,5],old[i,4]
        arms = {}
        saved = {}
        gains = {}
        for name,scores in [('KEEP_Q_COMPILED_B',keep_q),('COUPLED_GAUGE',shifted),('ORACLE_WORD_SWAP',sign)]:
            actions = np.where(masks,scores,-np.inf).argmax(1)
            values = oracle.exact_values(graph,actions)
            d = [a-b for a,b in zip(values,base_values)]
            gains[name] = d[root]
            arms[name] = {'root_gain':pair(d[root]),'root_gain_display':float(d[root]),
                          'negative_states':sum(v<0 for v in d),
                          'stop_continue_changes':int(np.sum(np.isin(actions,[0,4,5])!=np.isin(base_actions,[0,4,5])))}
            saved[name+'_actions'] = actions.astype(np.uint8)
        diff = int(np.sum(saved['COUPLED_GAUGE_actions'] != saved['ORACLE_WORD_SWAP_actions']))
        q = F(*map(int,record['arms']['PRUNE_Q']['root_gain_exact']))
        both = F(*map(int,record['arms']['COMPILE_B']['root_gain_exact']))
        b = gains['KEEP_Q_COMPILED_B']
        shapley_q,shapley_b = (q+both-b)/2,(b+both-q)/2
        assert shapley_q+shapley_b == both
        row={'ordinal':ordinal,'domain':record['domain'],'states':len(old),
             'graph_sha256':hashlib.sha256(graph_raw).hexdigest(),
             'frozen_candidate_forward_sha256':hashlib.sha256(new_raw).hexdigest(),
             'arms':arms,'gauge_vs_word_swap_action_differences':diff,
             'factorial':{'Q_pruning_shapley':pair(shapley_q),'B_replacement_shapley':pair(shapley_b),
                          'interaction':pair(both-q-b),'combined_gain':pair(both)}}
        (out/f'world_{ordinal:03d}.json').write_text(json.dumps(row,indent=2)+'\n')
        np.savez_compressed(out/f'world_{ordinal:03d}.npz',**saved)
        worlds.append(row)
    summary=[]
    for domain in ('IID','OOD'):
        group=[w for w in worlds if w['domain']==domain]
        for name in ('KEEP_Q_COMPILED_B','COUPLED_GAUGE','ORACLE_WORD_SWAP'):
            gs=[F(*map(int,w['arms'][name]['root_gain'])) for w in group]
            summary.append({'domain':domain,'arm':name,'mean_gain_display':float(sum(gs,F(0))/64),
                            'win_tie_loss':[sum(v>0 for v in gs),sum(v==0 for v in gs),sum(v<0 for v in gs)],
                            'worst_root_gain':float(min(gs)),
                            'negative_states':sum(w['arms'][name]['negative_states'] for w in group),
                            'stop_continue_changes':sum(w['arms'][name]['stop_continue_changes'] for w in group)})
    result={'schema':'hepta.one-unit-posthoc-factorial.v1','status':'COMPLETE_DIAGNOSTIC_ONLY',
            'worlds':128,'exact_policy_DPs':512,'new_forward_passes':0,'new_weight_edits':0,
            'new_holdout_worlds':0,'training_steps':0,'production_adoption':False,
            'gauge_counterexamples':controls,
            'gauge_vs_word_swap_differences':sum(w['gauge_vs_word_swap_action_differences'] for w in worlds),
            'factorial_means':{d:{k:float(sum((F(*map(int,w['factorial'][k])) for w in worlds if w['domain']==d),F(0))/64)
                                 for k in ['Q_pruning_shapley','B_replacement_shapley','interaction','combined_gain']}
                               for d in ['IID','OOD']},
            'cpu_seconds':time.process_time()-started,'summary':summary}
    with (HERE/'COUNTERFACTUAL_RESULT.private.json').open('x') as f:
        json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result))


if __name__=='__main__':
    main()
