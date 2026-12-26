"""One frozen real-world complete eta sweep; no model training or fresh data."""
import copy
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import alpha_runner
import compiler
from circuit import Circuit
import evidence as ev
import fast_compiler
import io_tools as io
import scalar_oracle as oracle


def interrupt(signum,frame):
    raise TimeoutError('frozen global-eta resource limit')


def support(pmf,eta):
    return sum((probability*(reward-5*max(-reward-eta,F(0))-F(calls,100))
        for (reward,calls),probability in pmf.items()),F(0))-eta/4


def main(protocol,inputs):
    cpu,wall=time.process_time(),time.monotonic()
    counts=defaultdict(int)
    result=dict(schema='hepta-real-global-eta-result-v1',completed=False,
        protocol=io.pin(io.encoded(protocol)),new_E6_Actor_calls=0,new_worlds=0,
        new_holdout_reads=0,new_training_gradients=0,original_E6_weight_updates=0,
        scope='one pre-existing development world, original initial prior, exact normalized learned kernel',
        primary='unconstrained global-eta optimum; separate three-budget and strict-J adoption check',
        physical_compute_price='unknown',completed_eta_count=0,eta_records=[])
    placeholder=dict(completed=False,not_started=True)
    for name in protocol['scientific_artifacts']:
        ev.atomic(name,b'' if name.endswith('.bin') else placeholder,binary=name.endswith('.bin'))
    ev.atomic('SUMMARY.json',result)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(500,520))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,)*2)
    signal.signal(signal.SIGXCPU,interrupt);signal.signal(signal.SIGALRM,interrupt);signal.alarm(540)
    sys.set_int_max_str_digits(100000)
    def phase(name,bounds):
        result.update(phase=name,counts=dict(counts),unfinished_phase_bounds=bounds)
        ev.atomic('SUMMARY.json',result)
    try:
        import numpy as np
        assert np.__version__ in ('2.3.5','2.4.6'),'frozen dependency whitelist'
        result['environment']=dict(numpy=np.__version__,python=sys.version,
            affinity=sorted(os.sched_getaffinity(0)))
        metadata=io.load(inputs/'INPUT_METADATA.private.json')
        model=io.load(inputs/'model.json.gz',metadata['model'])
        world=io.load(inputs/'world.json.gz',metadata['world'])
        namespace=dict(np=np,copy=copy,Path=Path)
        assert alpha_runner.definitions(io.read(inputs/'joint_task.py',metadata['joint_source']),
            ['validate_public','initial','legal','due_request','successor'],['SCHEMA'],namespace)==metadata['joint_AST']
        context=SimpleNamespace(**namespace)
        prior_ns=dict(np=np)
        assert alpha_runner.definitions(io.read(inputs/'joint_deploy.py',metadata['deploy_source']),
            ['prior_mass'],[],prior_ns)==metadata['prior_AST']
        phase('original_prior_construction',dict(prior_mass_calls=[0,1],original_initial_calls=[0,1]))
        prior=tuple(F(float(x)) for x in prior_ns['prior_mass'](model['n_grid'],world['public']['prior_distance']))
        counts['original_prior_constructions']+=1
        assert sum(prior,F(0))==1
        counts['original_initial_state_calls']+=1
        assert context.initial(world['public'])==world['states'][0]
        phase('compile_complete_control_program',dict(control_nodes=[0,396],control_edges=[0,437]))
        machine=fast_compiler.Compiler(model,world,context,F(protocol['anchor_eta']),counts)
        circuit=Circuit(machine,metadata['roots'],counts)
        expected=[(i,F(fee)) for i,fee in io.load(inputs/'AUGMENTED_KEYS.private.json')]
        assert circuit.ordered==expected and len(expected)==396
        assert sum(len(rows) for node in circuit.nodes.values() for rows in node['branches'].values())==437
        phase('exact_learned_probability_closure',dict(nodes=[0,396],edges=[0,437],
            predictive_vectors=[0,396],terminal_probability_dots=[0,396]))
        start=time.process_time()
        nodes=oracle.build_closure(machine,circuit,prior,counts)
        result['probability_closure_CPU_seconds']=time.process_time()-start
        result['closure_artifact']=ev.closure(nodes)
        result['closure_reachable_nodes']=sum(node['reachable'] for node in nodes)
        result['kernel_maximum_row_l1_change']={key:str(value) for key,value in machine.row_change.items()}
        fees=sorted({fee for _,fee in circuit.ordered})
        etas=sorted({fee+offset for fee in fees for offset in (-1,0,1)})
        assert len(fees)==92 and len(etas)==276
        assert all(-1<=eta<=3 for eta in etas)
        assert all(max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=128 for x in etas)
        baseline=io.load(inputs/'E6_BASELINE_ACTIONS.private.json',protocol['baseline_actions'])
        e6=tuple(bytes.fromhex(baseline['actions']['hex']))
        assert ev.policy(e6)==baseline['actions']
        assert all(action in node['legal'] for node,action in zip(nodes,e6))
        policies={'e6':e6,'stop':(0,)*396}
        anchor=F(protocol['anchor_eta'])
        phase('old_fixed_eta_scalar_regression',dict(eta_DPs=[0,1],nodes=[0,396],legal_actions=[0,2376]))
        fixed=oracle.solve_eta(nodes,anchor,counts=counts)
        previous=io.load(inputs/'V3_COMPLETED_REFERENCES.private.json',protocol['v3_completed_references'])
        assert previous['completed'] is True and len(previous['cases'])==12
        reference=next(case for case in previous['cases'] if case['root']==0 and case['belief']==34)
        assert set(map(str,fixed['root_actions']))==set(reference['values'])
        for action,value in fixed['root_actions'].items():
            actual=ev.record(value);saved=reference['values'][str(action)]
            assert actual['sha256']==saved['sha256'] and list(actual['Q48'])==saved['Q48']
            counts['v3_full_horizon_root_action_equalities']+=1
        assert compiler.Compiler.action(fixed['root_actions'])==reference['selected_action']
        policies['anchor']=fixed['policy']
        result['fixed_eta_root_values']={str(action):ev.record(value) for action,value in fixed['root_actions'].items()}
        policy_file=dict(schema='hepta-complete-global-eta-policies-v1',completed=False,
            node_order='original canonical full state and fee, all396 nodes',
            inherited_policies={key:ev.policy(value) for key,value in policies.items()},eta_policies=[])
        ev.atomic('POLICIES.private.json',policy_file)
        eta_rows=[];eta_policies=[]
        start=time.process_time()
        for ordinal,eta in enumerate(etas):
            assert time.process_time()-cpu<470,'frozen per-eta reserve exhausted'
            result['active_eta']=dict(ordinal=ordinal,eta=str(eta))
            phase('complete_eta_pricing',dict(eta_DPs=[0,1],nodes=[0,396],legal_actions=[0,2376]))
            answer=oracle.solve_eta(nodes,eta,counts=counts)
            score=ev.checked(answer['root']-eta/4)
            eta_rows.append((eta,score));eta_policies.append(answer['policy'])
            result['eta_parts']=ev.slots('ETA',eta_rows,2,138,2)
            item=dict(ordinal=ordinal,eta=str(eta),score=ev.record(score),policy=ev.policy(answer['policy']))
            policy_file['eta_policies'].append(item)
            ev.atomic('POLICIES.private.json',policy_file)
            result['eta_records'].append({key:value for key,value in item.items() if key!='policy'})
            result.update(completed_eta_count=len(eta_rows),counts=dict(counts),phase='eta_completed')
            result.pop('unfinished_phase_bounds',None)
            ev.atomic('SUMMARY.json',result)
        result['eta_sweep_CPU_seconds']=time.process_time()-start
        assert len(eta_rows)==276 and counts['pricing_eta_completions']==277
        assert all(eta_rows[i][0]<eta_rows[i+1][0] for i in range(275))
        chosen=max(range(276),key=lambda index:eta_rows[index][1])
        selected_eta,selected_score=eta_rows[chosen]
        policies['global']=eta_policies[chosen]
        policy_file.update(completed=True,selected_ordinal=chosen,selected_eta=str(selected_eta),
            selected_policy=ev.policy(policies['global']),all_eta_complete_before_selection=True)
        assert len(io.encoded(policy_file))<=1024**2
        result['frozen_policy_family']=ev.atomic('POLICIES.private.json',policy_file)
        result['selected']=dict(ordinal=chosen,eta=str(selected_eta),score=ev.record(selected_score),
            policy_sha256=ev.policy(policies['global'])['sha256'])
        result['policy_family_frozen_before_independent_evaluation']=True
        phase('secondary_archived_independent_law',dict(nodes=[0,396],edges=[0,437]))
        independent,correction=ev.independent_closure(circuit,world,counts)
        result['independent_law']=dict(interpretation='archived F64 conditional rows exactly normalized; no hidden-core recomputation',
            maximum_probability_sum_correction=str(correction),evaluation_only=True)
        result['metrics']={};result['adoption_gates']={}
        for law_name,law in (('learned_exact',nodes),('archived_independent',independent)):
            metrics={};summaries={}
            for label in ('e6','anchor','global','stop'):
                result['active_PMF']=dict(law=law_name,label=label)
                phase('exact_policy_PMF',dict(policy_PMFs=[0,1],nodes=[0,396],root_atoms=[0,54]))
                pmf=oracle.policy_pmf(law,policies[label],counts)
                metric=oracle.metrics(pmf);metrics[label]=metric
                artifact=ev.pmf('PMF_'+law_name+'_'+label,pmf)
                anchor_objective=support(pmf,anchor)
                chosen_objective=support(pmf,selected_eta)
                assert metric['J']>=anchor_objective and metric['J']>=chosen_objective
                summaries[label]=dict(metrics={key:ev.record(value) for key,value in metric.items()},
                    PMF=artifact,policy_sha256=ev.policy(policies[label])['sha256'],
                    anchor_support=ev.record(anchor_objective),selected_eta_support=ev.record(chosen_objective),
                    anchor_eta_gap=ev.record(metric['J']-anchor_objective),
                    selected_eta_gap=ev.record(metric['J']-chosen_objective))
                if law_name=='learned_exact' and label=='global':
                    assert metric['J']==selected_score==chosen_objective
                    counts['global_eta_optimum_PMF_exact_equalities']+=1
                if law_name=='learned_exact' and label=='anchor':
                    assert anchor_objective==fixed['root']-anchor/4
                    counts['anchor_policy_PMF_exact_equalities']+=1
                if label=='stop':
                    assert metric==dict(mean=F(0),calls=F(1),CVaR=F(0),J=F(-1,100))
                    counts['all_STOP_reference_equalities']+=1
                counts['completed_root_policy_PMFs']+=1
                result['metrics'][law_name]=summaries
                ev.atomic('SUMMARY.json',result)
            parent=metrics['e6'];gates={}
            for label in ('anchor','global','stop'):
                values=metrics[label]
                decision=dict(mean_not_lower=values['mean']>=parent['mean'],
                    CVaR_not_higher=values['CVaR']<=parent['CVaR'],
                    calls_not_higher=values['calls']<=parent['calls'],
                    J_strictly_higher=values['J']>parent['J'])
                decision['all_four']=all(decision.values())
                decision['deltas']={key:ev.record(values[key]-parent[key]) for key in parent}
                gates[label]=decision
            result['adoption_gates'][law_name]=gates
        assert counts['completed_root_policy_PMFs']==8
        assert counts['v3_full_horizon_root_action_equalities']==5
        assert counts['global_eta_optimum_PMF_exact_equalities']==1
        result.update(completed=True,phase='completed',three_budget_constrained_LP_solved=False,
            whole177_quality_evaluated=False,global_eta_unconstrained_optimality_verified=True,
            max_exported_fraction_bits=65536)
        result.pop('unfinished_phase_bounds',None)
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),completed=False)
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),CPU_seconds_before_final_results=time.process_time()-cpu,
            wall_seconds_before_final_results=time.monotonic()-wall,
            max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:ev.atomic('RESULT.json',result)
        finally:ev.atomic('SUMMARY.json',result)
        print(json.dumps(dict(completed=result['completed'],completed_eta_count=result['completed_eta_count'],
            counts=dict(counts),CPU_seconds=result['CPU_seconds_before_final_results'])),flush=True)
    return 0 if result['completed'] else 1
