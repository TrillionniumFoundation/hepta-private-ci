"""Check saved complete records and physical flows; do not run a new optimizer."""
from fractions import Fraction as F

from a16_evidence import ProposalTreeWitness
from a16_model_types import CountPolicy, Constraints, canonical, need, sha
from a16_graphs import GAP, Q32_ERROR, REQUESTS, build_complete_graph, bind_original_metrics


def rational(value):
    need(type(value) is list and len(value) == 2 and all(type(v) is str and 0 < len(v) <= 1500 for v in value),
         'Bounded represented exact rational')
    result = F(int(value[0]),int(value[1]))
    need(max(abs(result.numerator).bit_length(),result.denominator.bit_length()) <= 4096
         and value == [str(result.numerator),str(result.denominator)], 'Canonical bounded rational words')
    return result


def pair(value):
    need(type(value) is list and len(value) == 2, 'Two saved exact endpoints')
    lo,hi = map(rational,value)
    need(lo <= hi, 'Outward endpoint order')
    return lo,hi


def policy(value, model):
    need(type(value) is dict and set(value) == {'model_identity','rows'}, 'Complete saved count-policy schema')
    need(type(value['rows']) is list and all(type(r) is list and len(r) == 2 and type(r[1]) is list
         for r in value['rows']), 'Explicit complete immutable policy rows')
    result = CountPolicy(value['model_identity'],tuple((r[0],tuple(r[1])) for r in value['rows']))
    result.validate_for(model)
    need(canonical(result) == canonical(value), 'No omitted or changed count-policy fields')
    return result


def projection(saved, model, chosen, solver):
    actual = solver.project(model,chosen)
    need(canonical(actual) == canonical(saved), 'All state, occupancy, terminal masses and physical metrics recomputed')
    return actual


def coefficients(value, model):
    keys = {t.key for t in model.terminals}
    need(type(value) is list and len(value) == len(keys)
         and all(type(row) is list and len(row) == 3 and row[0] in keys for row in value)
         and len({r[0] for r in value}) == len(keys), 'Every retained full coefficient interval')
    result = {key:(rational(lo),rational(hi)) for key,lo,hi in value}
    need(all(F(1,8) <= lo <= hi <= 1 for lo,hi in result.values()), 'Declared shifted exponential domain')
    return result


def shifted(projection_value, coeff):
    return tuple(sum(mass*coeff[key][i] for key,mass in projection_value['terminal_mass']) for i in (0,1))


def verify_scalar_bound(saved, model, terminal_values, solver):
    need(type(saved) is dict and set(saved) == {'optimum','policy','values'}, 'Complete exact scalar-DP witness')
    chosen = policy(saved['policy'],model)
    values = {key:rational(value) for key,value in saved['values']}
    nodes,kernels,_ = solver.tables(model)
    need(len(saved['values']) == len(nodes) and set(values) == set(nodes), 'Every scalar continuation')
    selected = dict(chosen.rows)
    for node in sorted(model.nodes,key=lambda v:(v.remaining,v.state_id)):
        q = tuple(sum(atom.mass*(terminal_values[atom.terminal] if atom.terminal is not None
                                else values[atom.successor]) for atom in kernels[node.state_id,a].atoms)
                  for a in solver.ACTIONS)
        index = min(range(5),key=lambda i:(q[i],i))
        need(selected[node.state_id] == tuple(12 if i == index else 1 for i in range(5))
             and values[node.state_id] == (sum(q)+11*q[index])/16, 'Exact saved minimum-failure Bellman proof')
    value = sum(mass*values[sid] for sid,mass in model.roots)
    need(rational(saved['optimum']) == value
         and sum(mass*terminal_values[key] for key,mass in solver.project(model,chosen)['terminal_mass']) == value,
         'Saved exact optimum equals physical projection and the full-root mixture')
    return value


def necessary(saved, model, hard, solver):
    terminal = {t.key:t for t in model.terminals}
    bad = tuple(sorted(k for k,t in terminal.items() if not t.completed))
    need(type(saved) is dict and set(saved) == {'minimum_failure','individual_modal_maxima',
         'infeasibility_witnesses','bad_terminal_keys','bounds_exact_for_both_floor_and_count16',
         'simultaneous_constraint_feasibility_proved_by_individual_bounds'}
         and saved['individual_modal_maxima'] == [None]*4 and saved['bad_terminal_keys'] == list(bad)
         and saved['bounds_exact_for_both_floor_and_count16'] is True
         and saved['simultaneous_constraint_feasibility_proved_by_individual_bounds'] is False,
         'Complete prospective no-modal-bound request')
    minimum = verify_scalar_bound(saved['minimum_failure'],model,{k:F(int(not t.completed))
                                   for k,t in terminal.items()},solver)
    expected = ([dict(kind='failure_budget_below_exact_minimum',bound=minimum,requested=F(0))]
                if hard and minimum > 0 else [])
    need(canonical(expected) == canonical(saved['infeasibility_witnesses'])
         and (minimum > 0) is bool(bad), 'Positive-floor hard-zero feasibility and exact witness')
    return bool(bad)


def candidate(saved, model, baseline, coeff, contract, constraints, solver):
    result = saved['result']
    need(saved['contract'] == contract and saved['model_identity'] == model.identity
         and saved['objective_already_includes_original_terminal_fee'] is True
         and saved['original_neural_actor_replaced_or_deployed'] is False
         and result['schema'] == 'a16-proposal-fixed-generator-public-floor-count-result-v1'
         and result['model_identity'] == model.identity
         and result['original_model_identity'] == model.original_model_identity
         and canonical(result['constraints']) == canonical(constraints)
         and rational(result['required_ce_gap']) == GAP
         and result['original_shared_neural_actor_realizability_proved'] is False
         and result['generator_or_actor_executed'] is False and result['general_recursive_NDU_solved'] is False,
         'Fixed request, exact new model and bounded interpretation')
    hard = contract == 'hard_failure_zero'
    bad = necessary(result['necessary_bounds'],model,hard,solver)
    if result['policy'] is None:
        need(hard and bad and result['status'] == 'exact_constraint_infeasible'
             and result['infeasible_for_both_floor_and_count16'] is True
             and saved['physical_differences'] is None and saved['ce_gain_interval'] is None
             and saved['public_actor_table'] is None, 'Exact hard-zero infeasibility, no fabricated policy')
        return None
    need(not (hard and bad), 'No feasible count policy may bypass a positive incomplete source leaf')
    chosen = policy(result['policy'],model)
    physical = projection(result['projection'],model,chosen,solver)
    need(coefficients(result['coefficient_intervals'],model) == coeff,
         'Baseline and all candidates retain the same fixed coefficient enclosures')
    lower,upper = shifted(physical,coeff)
    need(rational(result['selected_shifted_moment_lower']) == lower
         and rational(result['selected_shifted_moment_upper']) == upper,
         'Saved selected moments equal all complete physical terminal masses')
    root_lower = rational(result['optimal_shifted_moment_lower'])
    need(F(1,8) <= root_lower <= lower <= upper <= 1, 'Saved bound and selected interval order')
    ce = pair(result['selected_ce_interval'])
    optimum_upper = rational(result['unconstrained_optimal_ce_upper'])
    gap = rational(result['selected_ce_gap_upper'])
    need(optimum_upper >= ce[0] and gap == optimum_upper-ce[0]
         and canonical(result['constraint_check']) == canonical(solver.check_constraints(physical['metrics'],constraints)),
         'Saved CE-gap arithmetic and actual physical constraints')
    feasible = solver.check_constraints(physical['metrics'],constraints)['feasible']
    status = ('constrained_solver_required' if not feasible else
              'feasible_certified_gap' if gap <= GAP else 'fixed_precision_gap_unresolved')
    need(result['status'] == status, 'Predetermined fixed-precision status, no tolerance adjustment')
    bl,bu = pair(baseline['saved_ce_interval'])
    need(pair(saved['ce_gain_interval']) == (ce[0]-bu,ce[1]-bl),
         'Full outward saved baseline/candidate CE difference')
    old,metric = baseline['projection']['metrics'],physical['metrics']
    expected = dict(failure_mass=metric['failure_mass']-old['failure_mass'],
        modal_means=tuple(a-b for a,b in zip(metric['modal_means'],old['modal_means'])),
        joint_quality=metric['joint_quality']-old['joint_quality'],fee=metric['fee']-old['fee'],
        reward=metric['reward']-old['reward'],
        depth_masses=tuple(a-b for a,b in zip(metric['depth_masses'],old['depth_masses'])),
        explicit_stop_mass=metric['explicit_stop_mass']-old['explicit_stop_mass'])
    need(canonical(saved['physical_differences']) == canonical(expected)
         and canonical(saved['public_actor_table']) == canonical(solver.public_actor_table(model,chosen))
         and saved['original_completion_is_not_semantic_success'] is True,
         'All fee, quality, completion, budget and public-only actor fields')
    return chosen


def verify_packet(packet, tree_raws, binding, index, modules):
    need(type(packet) is dict and type(tree_raws) is tuple and len(tree_raws) == 8
         and type(index) is int and 0 <= index < len(binding.batches), 'One complete version-bound graph')
    batch, cp = binding.batches[index],binding.checkpoints[index]
    need(packet['schema'] == 'a16-proposal-complete-law-posterior-portfolio-mathematics-v1'
         and packet['artifact_binding_sha256'] == binding.identity
         and packet['prefix'] == batch.prefix and packet['checkpoint_sha256'] == cp.whole_sha256
         and packet['checkpoint_layout_sha256'] == cp.layout_sha256
         and packet['original_tree_identities'] == [dict(bytes=len(raw),sha256=sha(raw)) for raw in tree_raws]
         and packet['all_original_fields_retained'] is True
         and packet['fresh_groups_built_for_this_checkpoint'] is True
         and packet['previous_checkpoint_groups_reused'] is False
         and packet['old_complete_pass_relabelled'] is False
         and packet['original_model_or_codec_execution'] is False
         and packet['actual_target_free_execution_replayed'] is False,
         'Complete new graph and explicit source/runtime boundary')
    witnesses = tuple(ProposalTreeWitness(binding,index,i,raw) for i,raw in enumerate(tree_raws))
    laws,groups,posterior,model = build_complete_graph(witnesses,modules)
    expected = dict(typed_laws=[law.to_record() for law in laws],public_group_checks=groups,
        posterior=posterior.to_private_record(),fixed_actor_projection=modules['a16_law_types'].record(
            posterior.fixed_actor_projection),finite_model=model,finite_model_identity=model.identity)
    for key,value in expected.items():
        need(canonical(packet[key]) == canonical(value), 'Every saved full new mathematical source field: '+key)
    solver = modules['a16_solver']
    saved = packet['baseline']
    chosen = policy(saved['policy'],model)
    need(chosen == solver.original_policy(model), 'Original actor counts, no new baseline selection')
    physical = projection(saved['projection'],model,chosen,solver)
    need(canonical(saved['original_projection_check']) == canonical(solver.verify_original_projection(model)),
         'All original 584 source-leaf masses preserved')
    coeff = coefficients(saved['coefficient_intervals'],model)
    need(pair(saved['shifted_moment_interval']) == shifted(physical,coeff), 'Complete saved baseline moment mixture')
    ce = pair(saved['ce_interval'])
    reconstructed = dict(projection=physical,ce_interval=ce)
    need(canonical(packet['original_metric_binding']) == canonical(bind_original_metrics(reconstructed,batch)),
         'Exact original mean qualities, fee, completion and rounded-objective boundary')
    baseline = dict(projection=physical,saved_ce_interval=saved['ce_interval'])
    need(type(packet['candidates']) is list and len(packet['candidates']) == 2,
         'Both complete fixed portfolio requests')
    policies = [candidate(row,model,baseline,coeff,name,constraint,solver)
                for row,(name,constraint) in zip(packet['candidates'],REQUESTS)]
    if policies[1] is not None:
        need(policies[0] == policies[1], 'Hard-zero adds no restriction when all source terminals are complete')
    return dict(passed=True,model_identity=model.identity,posterior_identity=posterior.model_identity,
        full_typed_law_and_posterior_words_reconstructed=True,
        all_saved_policy_physical_flows_recomputed=True,exact_minimum_failure_proof_checked=True,
        optimizer_or_exp_log_reexecution=False,
        saved_exponential_and_log_bounds_inherit_frozen_producer_recipe=True,
        independent_solver_implementation=False,original_neural_media_or_target_free_execution_replayed=False,
        counts=dict(source_trees=8,source_laws=8,source_decisions=72,source_terminals=584,
            conditional_source_atoms=648,root_public_states=len(model.roots),
            decision_public_states=len(model.nodes),solver_requests=2))
