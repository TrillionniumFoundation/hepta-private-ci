"""Rebuild exactly five training graphs; fixed-generator arithmetic only."""
from fractions import Fraction as F
from pathlib import Path
import time

from portfolio_driver_sources import TRAIN_PREFIXES, need, sha

GAP = F(1, 1 << 32)
CAP_TREE_GROUP = 3 * 1024**2
CAP_MODEL = 4 * 1024**2
CAP_BASELINE = 2 * 1024**2
CAP_RESULT = 6 * 1024**2


def retained_member(root, descriptor, io, cap):
    need(type(descriptor) is dict and {'name', 'bytes', 'sha256'} <= set(descriptor),
         'Complete retained original descriptor')
    name = descriptor['name']
    need(type(name) is str and name.isascii() and not name.startswith('/') and '\\' not in name
         and all(part not in ('', '.', '..') for part in name.split('/')), 'Safe original relative member')
    raw, identity = io.read_original(Path(root) / name, cap)
    need({k: identity[k] for k in ('bytes', 'sha256')}
         == {k: descriptor[k] for k in ('bytes', 'sha256')}, 'Retained original full bytes remain bound')
    return raw


def baseline_value(model, modules):
    solver, math = modules['solver'], modules['math']
    proof = solver.verify_original_projection(model)
    policy = solver.original_policy(model)
    projection = solver.project(model, policy)
    coefficients = solver.coefficient_intervals(model, math)
    by_key = {name: (lo, hi) for name, lo, hi in coefficients}
    low = sum((mass * by_key[key][0] for key, mass in projection['terminal_mass']), F(0))
    high = sum((mass * by_key[key][1] for key, mass in projection['terminal_mass']), F(0))
    ce = solver.ce_bounds(low, high, math['interval'])
    return dict(original_projection_proof=proof, policy=policy, projection=projection,
        coefficient_intervals=coefficients, shifted_moment_lower=low, shifted_moment_upper=high,
        ce_interval=ce, objective='exact Fraction terminal G minus one full fee; eta1',
        native_Q32_interval_endpoints_required_to_match=False, model_or_codec_execution=False)


def candidate_record(model, baseline, constraints, label, modules):
    solver = modules['solver']
    result = solver.solve_floor_count(model, constraints, modules['math'], required_ce_gap=GAP)
    record = dict(schema='fixed-generator-original-portfolio-candidate-v1', contract=label,
        model_identity=model.identity, result=result, baseline_ce_interval=baseline['ce_interval'],
        candidate_minus_baseline_ce_interval=None, metric_differences=None, actor_table=None,
        deployment_authorized=False, shared_neural_actor_realizability_proved=False,
        solver_same_source_reverification_called=False, independent_optimizer_implementation=False)
    if result['policy'] is not None:
        need(result['constraint_check']['feasible'] is True
             and result['status'] in ('feasible_certified_gap', 'fixed_precision_gap_unresolved'),
             'This fixed FREE/hard0 profile does not accept an infeasible returned candidate')
        low, high = result['selected_ce_interval']
        old_low, old_high = baseline['ce_interval']
        old, new = baseline['projection']['metrics'], result['projection']['metrics']
        record.update(candidate_minus_baseline_ce_interval=(low - old_high, high - old_low),
            metric_differences=dict(
                modal_means=tuple(a - b for a, b in zip(new['modal_means'], old['modal_means'])),
                joint_quality=new['joint_quality'] - old['joint_quality'],
                fee=new['fee'] - old['fee'], reward=new['reward'] - old['reward'],
                failure_mass=new['failure_mass'] - old['failure_mass'],
                depth_masses=tuple(a - b for a, b in zip(new['depth_masses'], old['depth_masses'])),
                explicit_stop_mass=new['explicit_stop_mass'] - old['explicit_stop_mass']),
            actor_table=solver.public_actor_table(model, result['policy']))
    else:
        need(label == 'hard_failure_zero' and result['status'] == 'exact_constraint_infeasible',
             'Only a proved hard-completion failure may omit a candidate')
    return record


def solve_five(spec, audit_raw, audit_sha, bundle, checkpoints, posterior_result, modules, output, progress):
    io, source = modules['io'], modules['source']
    adapter = source.adapter
    st = modules['solver_types']
    rows = []
    need(tuple(row['prefix'] for row in posterior_result['batches'][:5]) == TRAIN_PREFIXES,
         'Exactly the original first five training prefixes')
    for index, prefix in enumerate(TRAIN_PREFIXES):
        started = time.monotonic_ns()
        progress['pending'] = prefix
        original = posterior_result['batches'][index]
        need(original['prefix'] == prefix and original['selected_checkpoint_index'] == index
             and original['checkpoint'] == checkpoints[index],
             'Each original proposal graph uses checkpoint0..4, including rejected proposals')
        checkpoint = checkpoints[index]['descriptor']['sha256']
        stem = 'graphs/graph_%02d' % index
        laws, tree_records = [], []
        for position in range(8):
            raw = bundle.read(prefix + '/tree_%02d.json' % position, 131072)
            retained = retained_member(spec['posterior_root'], original['original_trees'][position], io, 131072)
            need(raw == retained, 'Original science ZIP tree equals complete retained posterior input byte for byte')
            law = adapter.from_audited_tree(audit_raw, audit_sha, raw, prefix, position, checkpoint)
            need(law.source.context_index == position + 8
                 and law.source.original_archive_sha256 == bundle.expected
                 and law.source.original_audit_sha256 == audit_sha
                 and law.source.generator_checkpoint_sha256 == checkpoint,
                 'One ordered training cohort and exact original checkpoint per graph')
            laws.append(law)
            tree_records.append(dict(position=position, context_index=position + 8,
                archive_member=prefix + '/tree_%02d.json' % position,
                retained_member=original['original_trees'][position],
                bytes=len(raw), sha256=sha(raw), exact_original_bytes_hex=raw.hex()))
        original_trees = output.json(stem + '/ORIGINAL_TREES.private.json',
            dict(schema='fixed-generator-eight-exact-original-trees-v1', prefix=prefix,
                 checkpoint_sha256=checkpoint, trees=tree_records), CAP_TREE_GROUP)
        progress['original_trees_preserved'] += 8
        posterior = modules['constructor'].build_posterior(tuple(laws))
        rebuilt = io.canonical(posterior.to_private_record())
        saved = retained_member(spec['posterior_root'], original['posterior'], io, 16 * 1024**2)
        need(rebuilt == saved, 'Complete reconstructed a237 record equals retained original canonical bytes')
        need(posterior.model_identity == original['model_identity']
             and posterior.cohort.identity == original['cohort_prior_identity'],
             'No substituted posterior, prior, grouping, target or checkpoint')
        progress['posterior_graphs_reconstructed'] += 1
        model = modules['solver_adapter'].from_posterior(posterior, modules['math'])
        need(model.batch_prefix == prefix and model.checkpoint_sha256 == checkpoint,
             'Solver adapter preserves original training graph identity')
        model_file = output.write(stem + '/SOLVER_MODEL.private.json', st.canonical(model), CAP_MODEL)
        baseline = baseline_value(model, modules)
        baseline_file = output.write(stem + '/BASELINE.private.json', st.canonical(baseline), CAP_BASELINE)
        candidates, descriptors = [], []
        for label, constraints, name in (
            ('free_CE', st.Constraints(None, (None,) * 4), 'FREE.private.json'),
            ('hard_failure_zero', st.Constraints(F(0), (None,) * 4), 'HARD_ZERO.private.json')):
            value = candidate_record(model, baseline, constraints, label, modules)
            descriptors.append(output.write(stem + '/' + name, st.canonical(value), CAP_RESULT))
            candidates.append(value)
            progress['solver_results_preserved'] += 1
        free, hard = (value['result'] for value in candidates)
        bad = any(not terminal.completed for terminal in model.terminals)
        need(free['policy'] is not None, 'The unconstrained positive floor class is nonempty')
        need((bad and hard['status'] == 'exact_constraint_infeasible')
             or (not bad and hard['policy'] == free['policy']),
             'Positive-support hard0 is impossible exactly when a retained source terminal is incomplete')
        summary = dict(prefix=prefix, checkpoint_index=index, checkpoint=checkpoints[index],
            original_trees=original_trees, original_posterior_descriptor=original['posterior'],
            reconstructed_posterior_identity=dict(bytes=len(rebuilt), sha256=sha(rebuilt)),
            reconstructed_posterior_byte_equal=True, original_model_identity=posterior.model_identity,
            cohort_identity=posterior.cohort.identity, model_identity=model.identity,
            solver_model=model_file, baseline=baseline_file, candidates=tuple(descriptors),
            contracts=('free_CE', 'hard_failure_zero'), statuses=tuple(v['result']['status'] for v in candidates),
            baseline_ce_interval=baseline['ce_interval'],
            candidate_minus_baseline_ce_intervals=tuple(v['candidate_minus_baseline_ce_interval'] for v in candidates),
            terminal_sources=584, conditional_atoms=648, all_five_actions_retained=True,
            hard_zero_infeasible=bad, elapsed_nanoseconds=time.monotonic_ns() - started,
            natural_model_or_codec_executed=False, evaluation_graph_optimized=False,
            outcome_based_checkpoint_selection=False, actor_table_deployed=False)
        encoded = st.encode(summary)
        output.json(stem + '/BINDING.private.json', encoded, 65536)
        rows.append(encoded)
        progress['graphs_completed'] += 1
    need(len(rows) == 5 and progress['solver_results_preserved'] == 10,
         'All five original training graphs and ten fixed-contract results are retained')
    progress['pending'] = None
    return rows
