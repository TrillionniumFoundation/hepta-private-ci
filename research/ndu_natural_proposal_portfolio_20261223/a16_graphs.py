"""Complete new proposal graph conversion; never cache public groups across versions."""
from fractions import Fraction as F
import time

from a16_law_types import record as law_record
from a16_model_types import Constraints, canonical, need, sha
from a16_evidence import ProposalTreeWitness
from a16_records import pack_math
from a16_sources import postcheck_current

GAP = F(1, 1 << 32)
Q32_ERROR = F(1, 1 << 33)
REQUESTS = (('free_CE', Constraints(None, (None,)*4)),
            ('hard_failure_zero', Constraints(F(0), (None,)*4)))


def rational(pair):
    need(type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair),
         'Exact saved rational')
    value = F(int(pair[0]), int(pair[1]))
    need(pair == [str(value.numerator), str(value.denominator)], 'Canonical reduced saved rational')
    return value


def build_complete_graph(witnesses, modules):
    need(type(witnesses) is tuple and len(witnesses) == 8
         and all(type(w) is ProposalTreeWitness for w in witnesses), 'All eight new witnessed source trees')
    first = witnesses[0]
    need(all(w.artifact is first.artifact and w.batch_index == first.batch_index and w.position == i
             for i, w in enumerate(witnesses)), 'One exact original version and ordered training batch')
    tree = modules['a16_tree']
    laws = tuple(tree.from_proposal_tree(w) for w in witnesses)
    public = tree.verify_public_groups(laws)
    posterior = modules['a16_posterior'].build_posterior(laws)
    model = modules['a16_model'].from_proposal_posterior(posterior, modules)
    return laws, public, posterior, model


def baseline_value(model, modules):
    solver = modules['a16_solver']
    original_check = solver.verify_original_projection(model)
    policy = solver.original_policy(model)
    projection = solver.project(model, policy)
    coefficients = solver.coefficient_intervals(model, modules)
    bounds = {key:(lo,hi) for key,lo,hi in coefficients}
    lower = sum(mass*bounds[key][0] for key,mass in projection['terminal_mass'])
    upper = sum(mass*bounds[key][1] for key,mass in projection['terminal_mass'])
    ce = solver.ce_bounds(lower, upper, modules['interval'])
    return dict(policy=policy, projection=projection, original_projection_check=original_check,
        coefficient_intervals=coefficients, shifted_moment_interval=(lower,upper), ce_interval=ce,
        objective='exact rational terminal reward G-fee; not the separately saved Q32-rounded objective')


def bind_original_metrics(baseline, batch):
    actual = batch.actual
    metric = baseline['projection']['metrics']
    expected = dict(failure_mass=rational(actual['failure_mass']),
        modal_means=tuple(map(rational,actual['exact_modal_quality'])),
        joint_quality=rational(actual['exact_joint_quality']),fee=rational(actual['exact_fee']),
        reward=rational(actual['exact_reward']),depth_masses=tuple(map(rational,actual['depth_masses'])),
        explicit_stop_mass=rational(actual['explicit_stop_mass']),phase_compute_in_fee=False)
    need(metric == expected, 'Every exact physical baseline metric equals the passed original batch')
    qlower, qupper = (rational(actual['ce_interval'][k]) for k in ('lower','upper'))
    lower, upper = baseline['ce_interval']
    need(qlower <= qupper and lower <= qupper+Q32_ERROR and qlower-Q32_ERROR <= upper,
         'Exact reward CE and separately audited Q32 CE agree with the uniform one-policy bound')
    return dict(original_actual_evaluation=actual, exact_physical_metrics_equal=True,
        exact_reward_and_rounded_Q32_objectives_distinct=True,
        uniform_one_policy_CE_discrepancy_bound=Q32_ERROR,
        original_quantized_ce_interval=(qlower,qupper),
        exact_baseline_ce_interval=(lower,upper),phase_compute_in_original_fee=False,
        independent_original_media_or_interval_reexecuted=False)


def candidate_record(model, baseline, contract, constraints, modules):
    solver = modules['a16_solver']
    result = solver.solve_floor_count(model,constraints,modules,required_ce_gap=GAP)
    policy = result['policy']
    common = dict(contract=contract, result=result,
        objective_already_includes_original_terminal_fee=True,
        model_identity=model.identity, original_neural_actor_replaced_or_deployed=False)
    if policy is None:
        need(contract == 'hard_failure_zero' and result['status'] == 'exact_constraint_infeasible',
             'Only the fixed hard-zero contract may have no feasible policy')
        return dict(common,physical_differences=None,ce_gain_interval=None,public_actor_table=None)
    metrics, old = result['projection']['metrics'], baseline['projection']['metrics']
    delta = dict(failure_mass=metrics['failure_mass']-old['failure_mass'],
        modal_means=tuple(x-y for x,y in zip(metrics['modal_means'],old['modal_means'])),
        joint_quality=metrics['joint_quality']-old['joint_quality'],
        fee=metrics['fee']-old['fee'],reward=metrics['reward']-old['reward'],
        depth_masses=tuple(x-y for x,y in zip(metrics['depth_masses'],old['depth_masses'])),
        explicit_stop_mass=metrics['explicit_stop_mass']-old['explicit_stop_mass'])
    lower, upper = result['selected_ce_interval']
    bl, bu = baseline['ce_interval']
    return dict(common,physical_differences=delta,ce_gain_interval=(lower-bu,upper-bl),
        public_actor_table=solver.public_actor_table(model,policy),
        original_completion_is_not_semantic_success=True)


def convert_all(session, modules, output, progress):
    binding, bundle = session['binding'], session['bundle']
    summaries = []
    for index, batch in enumerate(binding.batches):
        phase = time.monotonic_ns()
        progress.update(pending=batch.prefix,stage='preserve-complete-original-tree-words')
        raw_trees = tuple(bundle.read(batch.prefix+'/tree_%02d.json' % i,131072) for i in range(8))
        witnesses = tuple(ProposalTreeWitness(binding,index,i,raw) for i,raw in enumerate(raw_trees))
        base = 'graphs/graph_%02d' % index
        originals = dict(schema='a16-proposal-eight-original-tree-words-v1',prefix=batch.prefix,
            checkpoint_sha256=batch.checkpoint_sha256,context_indices=list(range(8,16)),
            trees=[dict(position=i,bytes=len(raw),sha256=sha(raw),exact_bytes_hex=raw.hex())
                   for i,raw in enumerate(raw_trees)])
        original_item = output.json(base+'/ORIGINAL_TREES.private.json',originals,3*1024**2)
        progress['original_trees_preserved'] += 8
        original_done = time.monotonic_ns()
        progress.update(stage='fresh-complete-public-posterior-and-fixed-requests')
        laws, groups, posterior, model = build_complete_graph(witnesses,modules)
        baseline = baseline_value(model,modules)
        metric_binding = bind_original_metrics(baseline,batch)
        candidates = tuple(candidate_record(model,baseline,name,contract,modules)
                           for name,contract in REQUESTS)
        hard = candidates[1]['result']
        bad = baseline['projection']['metrics']['failure_mass'] > 0
        need((hard['policy'] is None) is bad, 'Positive floor makes any incomplete source leaf hard-zero infeasible')
        if not bad:
            need(hard['policy'] == candidates[0]['result']['policy'],
                 'When every source leaf is valid, the unconstrained count policy is also hard-zero feasible')
        packet = dict(schema='a16-proposal-complete-law-posterior-portfolio-mathematics-v1',
            artifact_binding_sha256=binding.identity,prefix=batch.prefix,
            checkpoint_sha256=batch.checkpoint_sha256,
            checkpoint_layout_sha256=binding.checkpoints[index].layout_sha256,
            original_tree_identities=[dict(bytes=len(raw),sha256=sha(raw)) for raw in raw_trees],
            typed_laws=[law.to_record() for law in laws],public_group_checks=groups,
            posterior=posterior.to_private_record(),
            fixed_actor_projection=law_record(posterior.fixed_actor_projection),
            finite_model=model,finite_model_identity=model.identity,
            baseline=baseline,original_metric_binding=metric_binding,candidates=candidates,
            all_original_fields_retained=True,fresh_groups_built_for_this_checkpoint=True,
            previous_checkpoint_groups_reused=False,old_complete_pass_relabelled=False,
            original_model_or_codec_execution=False,actual_target_free_execution_replayed=False)
        math_done = time.monotonic_ns()
        stored, codec = pack_math(packet)
        encoded_done = time.monotonic_ns()
        math_item = output.write(base+'/MATHEMATICS.private.json.zlib',stored,12*1024**2)
        written_done = time.monotonic_ns()
        counts = dict(source_trees=8,source_laws=8,source_decisions=72,source_terminals=584,
            conditional_source_atoms=648,root_public_states=len(model.roots),
            decision_public_states=len(model.nodes),solver_requests=2)
        stage_ns = dict(original_tree_binding_and_preservation=original_done-phase,
            mathematical_operations_and_mandatory_source_checks=math_done-original_done,
            complete_canonical_codec_roundtrip=encoded_done-math_done,
            complete_compressed_record_write=written_done-encoded_done)
        summary = dict(index=index,prefix=batch.prefix,checkpoint_sha256=batch.checkpoint_sha256,
            model_identity=model.identity,posterior_identity=posterior.model_identity,
            artifact_binding_sha256=binding.identity,counts=counts,
            baseline_metrics=baseline['projection']['metrics'],baseline_ce_interval=baseline['ce_interval'],
            request_statuses=[dict(contract=c['contract'],status=c['result']['status'],
                physical_differences=c['physical_differences'],ce_gain_interval=c['ce_gain_interval'])
                for c in candidates],
            source_and_math_codec_times_separated=True,stage_nanoseconds=stage_ns,
            per_graph_clock_excludes_binding_write_and_following_source_postcheck=True)
        metadata = dict(schema='a16-proposal-complete-graph-binding-v1',
            original_trees=original_item,mathematics=math_item,codec=codec,
            summary=summary,complete_original_schedule_position=index)
        item = output.write(base+'/BINDING.private.json',canonical(metadata),131072)
        summaries.append(dict(**summary,binding_record=item))
        progress['typed_laws_preserved'] += 8
        progress['fresh_posterior_graphs_built'] += 1
        progress['solver_results_preserved'] += 2
        progress['graphs_completed'] += 1
        postcheck_current()
    progress['pending'] = None
    need(len(summaries) == len(binding.batches) in (1,3,5), 'All candidates in the complete new schedule')
    return summaries
