"""Fixed pre-kernel, provenance, work and incomplete-enumeration negative cases."""
from dataclasses import replace
import copy
from fractions import Fraction as F
from pathlib import Path
import vector_solver as solver
from vector_atoms import Atom, AtomLaw, build_model
from vector_contracts import Continue, Family, Model, Node, ResourceFailure, Stop
from vector_promises import follow_visible, replan, replace_child
from vector_recording import Trace, write


def change(model, node_id, action_index=None, **fields):
    nodes = []
    for node in model.nodes:
        if node.node_id == node_id:
            if action_index is None:
                node = replace(node, **fields)
            else:
                actions = list(node.actions)
                actions[action_index] = replace(actions[action_index], **fields)
                node = replace(node, actions=tuple(actions))
        nodes.append(node)
    return replace(model, nodes=tuple(nodes))


def deep_model(family):
    ids = family.law_ids
    nodes = tuple(Node('n'+str(i), ids, (
        Continue('query', ('n'+str(i+1), None), tuple((k, (F(1), F(0))) for k in ids), (F(1), F(1))),))
        for i in range(5)) + (Node('n5', ids, (Stop('stop', tuple((k, F(1, 2)) for k in ids)),)),)
    return Model(family, 'n0', nodes)


def run(root, cases, owners):
    by_name = {case['name']: case['model'] for case in cases}
    single, same, fixed, zero = (by_name[n] for n in (
        'single_law', 'same_support_bayes', 'fixed_00_11_support', 'zero_nominal_possible'))
    fam = same.family
    stop_rows = next(n for n in same.nodes if n.node_id == 'h').actions[0].moments
    tests = [
        ('no_laws', lambda: replace(same, family=Family((), (), ()))),
        ('five_laws', lambda: Family(tuple('abcde'), ('0'*64,)*5, tuple((k, F(1, 5)) for k in 'abcde'))),
        ('duplicate_law', lambda: Family(('a', 'a'), fam.law_digests, fam.initial_weights)),
        ('initial_order', lambda: replace(same, family=replace(fam, initial_weights=fam.initial_weights[::-1]))),
        ('initial_sum', lambda: replace(same, family=replace(fam, initial_weights=(('a', F(1)), ('b', F(1)))))),
        ('initial_float', lambda: Family(('a',), ('0'*64,), (('a', 1.0),))),
        ('law_digest', lambda: replace(same, family=replace(fam, law_digests=('bad', '0'*64)))),
        ('moment_order', lambda: change(same, 'h', 0, moments=stop_rows[::-1])),
        ('child_drop_active', lambda: change(same, 'h0', active_ids=('a',))),
        ('child_reintroduce', lambda: change(fixed, 'h0', active_ids=('a', 'b'))),
        ('missing_null_child', lambda: change(zero, 'h', 2, children=('h0', None))),
        ('invented_impossible_child', lambda: change(fixed, 'h0', 2, children=('h00', 'h11'))),
        ('probability_sum', lambda: change(single, 'h', 2, probabilities=(('a', (F(1), F(1))),))),
        ('negative_probability', lambda: change(single, 'h', 2, probabilities=(('a', (F(-1), F(2))),))),
        ('float_probability', lambda: change(single, 'h', 2, probabilities=(('a', (0.5, 0.5)),))),
        ('cost_below_one', lambda: change(single, 'h', 2, cost_factors=(F(1, 2), F(1)))),
        ('cost_above_four', lambda: change(single, 'h', 2, cost_factors=(F(5), F(1)))),
        ('negative_ndu_fee', lambda: change(single, 'h', 2, current_ndu_fee=-0.1)),
        ('large_ndu_fee', lambda: change(single, 'h', 2, current_ndu_fee=0.2)),
        ('nonfinite_preference', lambda: change(single, 'h', 2, features=(float('nan'),)+(0.,)*7)),
        ('zero_work', lambda: change(single, 'h', 0, work=0)),
        ('bool_work', lambda: change(single, 'h', 0, work=True)),
        ('too_many_actions', lambda: change(single, 'h', actions=tuple(Stop('s'+str(i), (('a', F(1)),)) for i in range(4)))),
        ('duplicate_action', lambda: change(single, 'h', actions=(Stop('s', (('a', F(1)),)),)*2)),
        ('missing_root', lambda: replace(single, root='absent')),
        ('unreachable_node', lambda: replace(single, nodes=single.nodes+(Node('extra', ('a',), (Stop('s', (('a', F(1)),)),)),))),
        ('cycle', lambda: change(same, 'h', 2, children=('h', 'h1'))),
        ('merge', lambda: change(same, 'h', 2, children=('h0', 'h0'))),
        ('excess_depth', lambda: deep_model(single.family)),
        ('excess_nodes', lambda: replace(single, nodes=tuple(Node('n'+str(i), ('a',), (Stop('s', (('a', F(1)),)),)) for i in range(32)))),
        ('probability_underflow', lambda: change(single, 'h', 2, probabilities=(('a', (1-F(1, 10**400), F(1, 10**400))),))),
        ('terminal_underflow', lambda: change(single, 'h', 0, moments=(('a', F(1, 10**400)),))),
        ('terminal_box', lambda: change(single, 'h', 0, moments=(('a', F(1, 1000)),))),
        ('rational_resource', lambda: change(single, 'h', 0, moments=(('a', F(1, 1 << 4097)),))),
        ('wrong_semantics', lambda: replace(single, semantics='resample_hidden_law_at_each_node')),
    ]
    rows, reached = [], []
    original = solver.load_driver
    def forbidden():
        reached.append('driver_load')
        raise AssertionError('Pre-kernel refusal reached the original numerical driver')
    solver.load_driver = forbidden
    try:
        for name, make in tests:
            trace = Trace(Path(root)/(name+'.jsonl'))
            trace.emit('before_negative_factory', name=name)
            try:
                solver.compile_model(make(), 16, trace=trace)
            except (ValueError, ResourceFailure, FloatingPointError) as error:
                row = {'name': name, 'error': repr(error), 'driver_loads': len(reached)}
                rows.append(row)
                write(Path(root)/(name+'.json'), row)
            else:
                raise AssertionError('Malformed input was accepted: '+name)
        for name, kwargs in (('record_limit_zero', {'record_limit': 0}), ('cap17', {'hard_work_cap': 17})):
            trace = Trace(Path(root)/(name+'.jsonl'))
            try:
                solver.compile_model(single, trace=trace, **({'hard_work_cap': 3} | kwargs))
            except ValueError as error:
                rows.append({'name': name, 'error': repr(error), 'driver_loads': len(reached)})
            else:
                raise AssertionError('Invalid resource admission was accepted')
    finally:
        solver.load_driver = original
    write(Path(root)/'PRE_KERNEL_REFUSALS.json', rows)
    if reached or len(rows) != 37:
        raise AssertionError('The fixed pre-kernel matrix changed')

    owner = owners['carried_risk_replan']
    baseline = next(r for r in owner.records if r.action_id == 'query')
    parent = owner.commit_baseline(baseline)
    child = follow_visible(owner, parent, 0)
    other_parent = owner.commit_baseline(baseline)
    other_owner = copy.copy(owner)
    terminal = owner.commit_baseline(next(r for r in owner.records if not r.children))
    foreign = owners['no_private_actions']
    binding_tests = [
        ('other_compilation', lambda: replan(other_owner, child)),
        ('other_model_baseline', lambda: owner.against_baseline(foreign.records[0])),
        ('other_parent', lambda: replace_child(owner, other_parent, 0, child)),
        ('bool_event', lambda: follow_visible(owner, parent, True)),
        ('event_outside_alphabet', lambda: follow_visible(owner, parent, 2)),
        ('event_after_stop', lambda: follow_visible(owner, terminal, 0)),
        ('missing_root_law', lambda: foreign.select_root((('a', F(1)),))),
        ('reordered_root_laws', lambda: foreign.select_root((('b', F(1)), ('a', F(1))))),
    ]
    binding_rows = []
    for name, evaluate in binding_tests:
        owner.trace.emit('before_binding_refusal', name=name)
        try:
            evaluate()
        except ValueError as error:
            binding_rows.append({'name': name, 'error': repr(error)})
        else:
            raise AssertionError('A foreign or malformed selection context was accepted')
    write(Path(root)/'BINDING_REFUSALS.json', binding_rows)

    trace = Trace(Path(root)/'record_limit_prefix.jsonl')
    try:
        solver.compile_model(single, 3, record_limit=1, trace=trace)
    except ResourceFailure as error:
        quota = {'error': repr(error), 'ledger': error.vector_ledger}
        write(Path(root)/'RECORD_LIMIT.json', quota)
    else:
        raise AssertionError('A partial frontier escaped the record limit as an optimum')
    if quota['ledger']['records_completed'] != 1 or quota['ledger']['record_attempts'] != 2:
        raise AssertionError('The failed enumeration prefix was not accounted')
    constant = (AtomLaw('a', (Atom(F(1), 0, (0, 0, 0, 0), (F(1), F(1))),)),)
    numerical = build_model(constant, (F(1),), 4, ndu_fee=0.1)
    for node in numerical.nodes:
        if len(node.actions) == 3:
            numerical = change(numerical, node.node_id, 2, features=(-8.,)*8)
    trace = Trace(Path(root)/'child_box_prefix.jsonl')
    try:
        solver.compile_model(numerical, 5, trace=trace)
    except FloatingPointError as error:
        failed = {'error': repr(error), 'ledger': error.vector_ledger}
        write(Path(root)/'POST_KERNEL_BOX_FAILURE.json', failed)
    else:
        raise AssertionError('An out-of-box complete nominal frontier was silently repaired or pruned')
    if (failed['ledger']['implicit_completed'] <= 0
            or failed['ledger']['implicit_completed'] != failed['ledger']['implicit_attempted']):
        raise AssertionError('The returned implicit work was lost after a post-kernel domain failure')
    return {'pre_kernel_refusals': len(rows), 'binding_refusals': len(binding_rows),
            'driver_loads_on_invalid_inputs': len(reached),
            'record_limit_failures': 1, 'post_kernel_domain_failures': 1}
