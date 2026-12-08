"""Draft recorded-law qualification for the actual finite-catalog callbacks.

No CLI/provider/optimizer is defined. The future sealed outer runner owns data
population, original ancestor import, runtime and immutable source admission.
Postprocessing reads saved native tensors/media and does algebra only; it does
not regenerate a path, resample a target or redraw any acceptance coin.
"""
from collections import Counter
from fractions import Fraction
import json
import math
from pathlib import Path
import traceback

import torch

import paired_global_objective_v1 as q
import dynamic_pair_actor_root_v1 as actor
import finite_public_catalog_v1 as catalog_interface
import native_catalog_callbacks_v1 as native
import virtual_data_root_engine_v1 as global_engine
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import read_observation
from experiments.multimodal_output_portfolio.joint_hepta_20261029 import joint_kernel_v4


PROFILE = 'hepta.finite-catalog.recorded-native-oracle-qualification.v1'
CALLBACK_SHA = '1bd589eb9b5bc30820e6e26979772d049f02da950d64f9b2e06cb8c1a101f947'


def packet(path, reference):
    q.require(q.sha(path) == reference['file_sha256'] and Path(path).stat().st_size == reference['bytes'],
              'An original tensor packet changed')
    value = torch.load(path, map_location='cpu', weights_only=True)
    q.require(q.tensor_digest(value) == reference['payload_sha256'], 'An original tensor payload changed')
    return value


def inspect_catalog(catalog):
    """Independently regroup complete recorded public bytes, preserving masses."""
    catalog.verify(); root = catalog.root
    recorded = json.loads((root / 'CATALOG.json').read_bytes())
    files = recorded['files']
    q.require({p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
              == set(files) | {'CATALOG.json'}, 'Incomplete or additional original catalog members')
    for name, row in files.items():
        path = root / name
        q.require(not Path(name).is_absolute() and '..' not in Path(name).parts and not path.is_symlink()
                  and path.resolve().is_relative_to(root) and path.stat().st_size == row['bytes']
                  and q.sha(path) == row['sha256'], 'Catalog file bytes differ from the complete original index')
    grouped = {}; observed = {}
    for index, row in enumerate(recorded['cases']):
        case_root = root / f'CASE-{index:04d}'
        q.require(row['case_index'] == index and [row['source_id'], row['subset']] == catalog.law['cases'][index],
                  'Complete finite case population changed')
        public = packet(case_root / 'PUBLIC.pt', row['public_packet'])
        with q.np.load(case_root / 'TARGET.npz', allow_pickle=False) as archive:
            target = {name: archive[name].copy() for name in archive.files}
        public_bytes = (case_root / 'PUBLIC.typed.bin').read_bytes()
        target_bytes = (case_root / 'TARGET.typed.bin').read_bytes()
        q.require(catalog_interface.typed_bytes(public) == public_bytes
                  and catalog_interface.typed_bytes(target) == target_bytes
                  and catalog_interface.bytes_sha(public_bytes) == row['public_id']
                  and catalog_interface.bytes_sha(target_bytes) == row['target_typed_sha256'],
                  'Complete original public or target typed bytes differ')
        source = json.loads((case_root / 'SOURCE.json').read_bytes())
        q.require(source['observation_sha256'] == q.array_identity(target)
                  and source['source_id'] == row['source_id'] and source['namespace'] == catalog.law['namespace'],
                  'Original target constructor provenance differs')
        grouped.setdefault(public_bytes, []).append(index)
        observed[index] = target_bytes
    expected = []
    for public_bytes, members in sorted(grouped.items()):
        denominator = len(members); target_counts = Counter(observed[index] for index in members)
        # Exhaust all possible integer posterior draws; no RNG or data redraw.
        expanded = Counter(observed[members[i]] for i in range(denominator))
        q.require(expanded == target_counts and sum(Fraction(count, denominator) for count in expanded.values()) == 1,
                  'Posterior integer partition lost repeated-target mass')
        expected.append({'public_id': catalog_interface.bytes_sha(public_bytes),
            'public_typed_bytes': len(public_bytes), 'case_indices': members,
            'prior_mass': catalog_interface.rational(Fraction(len(members), len(observed))),
            'posterior_per_case': catalog_interface.rational(Fraction(1, denominator)),
            'distinct_target_law': [{'target_typed_sha256': catalog_interface.bytes_sha(value),
                'case_indices': [index for index in members if observed[index] == value],
                'posterior_mass': catalog_interface.rational(Fraction(count, denominator))}
                for value, count in sorted(target_counts.items())], 'full_public_byte_comparison_performed': True})
    q.require(expected == recorded['classes'], 'Original public classes or exact prior/posterior masses differ')
    return {'catalog_result_sha256': catalog.result_sha256, 'complete_cases': len(observed),
        'public_classes': len(expected), 'mixed_target_classes': sum(len(row['distinct_target_law']) > 1 for row in expected),
        'posterior_integer_positions_exhaustively_checked': len(observed),
        'all_original_files_and_bytes_checked': True, 'duplicate_target_mass_preserved': True,
        'additional_data_constructor_calls': 0, 'additional_rng_draws': 0, 'additional_neural_calls': 0}


def inspect_trace(callbacks, outcome):
    root, model, catalog = callbacks.root, callbacks.model, callbacks.catalog
    events = [json.loads(path.read_bytes()) for path in sorted((root / 'EVENTS').glob('*.json'))]
    q.require([event['sequence'] for event in events] == list(range(len(events)))
              and events[0]['kind'] == 'global_path_started' and events[-1]['kind'] == 'global_path_finished'
              and events[-1]['status'] == outcome.status, 'Complete unfiltered global engine trace required')
    starts = [event for event in events if event['kind'] == 'primitive_started']
    q.require([row['call_id'] for row in starts] == list(range(1, outcome.primitives+1))
              and sorted(callbacks.primitive_ids) == list(range(1, outcome.primitives+1)),
              'Global public/content/leaf call population differs')
    result_rows, scores, public_ids = {}, {}, {}
    kinds = Counter(); mixed_leaves = hits = survivors = 0
    maxima = {'actor.2.weight': 0., 'actor.2.bias': 0.}
    for event in starts:
        call_id = event['call_id']; operation = event['operation']
        q.require(operation in ('public_root', 'oracle_proposal', 'outer_proposal', 'leaf'), 'Unknown primitive kind')
        suffix = 'public-root' if operation == 'public_root' else 'leaf' if operation == 'leaf' else 'content'
        directory = root / 'QUERIES' / f'{call_id:06d}-{suffix}'
        result = json.loads((directory / 'RESULT.json').read_bytes()); result_rows[call_id] = result
        kinds[suffix] += 1
        if suffix == 'public-root':
            data = packet(directory / 'ROOT.pt', result['packet']); group = catalog.public_class(result['public_id'])
            draw = result['integer_prior_draw']; offset = 0
            for candidate in catalog.classes:
                if candidate.public_id == group.public_id:
                    break
                offset += len(candidate.members)
            q.require(offset <= draw < offset+len(group.members) and result['private_member_sampled'] is False
                      and result['actor_score_token'] is None
                      and result['class_mass_numerator'] == len(group.members)
                      and result['class_mass_denominator'] == len(catalog.law['cases'])
                      and catalog_interface.typed_bytes(data['public']) == group.public_bytes,
                      'Public root used the wrong complete class mass or private member')
            state = model.state_from_tensors(data['state'])
            prefix = native.Prefix(group.public_id, 0, state, q.tensor_digest(data['state']))
            callbacks._check_prefix(prefix)
            q.require(result['prefix_identity'] == prefix.identity, 'Original public root identity differs')
        elif suffix == 'content':
            policy = packet(directory / 'POLICY.pt', result['policy_packet'])
            transition = packet(directory / 'TRANSITION.pt', result['transition_packet'])
            q.require(result['outer_proposal'] == (operation == 'outer_proposal')
                      and transition['whole_H_log_mass'] is None, 'Outer/inner or forward-only H-score scope changed')
            p, hidden, chosen = policy['probabilities'][0], policy['hidden'][0], policy['selected_action_index']
            q.require(result['action'] == q.ACTIONS[chosen] and result['action'] in q.ACTIONS[:5]
                      and policy['legal'].tolist() == [[True]*5+[False,False]]
                      and bool(torch.isfinite(p).all()) and bool((p[:5]>0).all()) and bool((p[5:]==0).all()),
                      'Actual content policy support differs')
            with torch.no_grad():
                local = -p.clone(); local[chosen] += 1
                rebuilt = {'actor.2.weight': local[:,None]*hidden[None,:], 'actor.2.bias': local}
            for name in actor.ACTOR_PARAMETERS:
                q.require(torch.equal(rebuilt[name], policy['analytic_score'][name]), 'Recorded analytic policy score differs')
                if operation == 'outer_proposal':
                    error = float((rebuilt[name]-policy['outer_score'][name]).abs().max())
                    maxima[name] = max(maxima[name], error)
                    q.require(error <= 128*torch.finfo(torch.float64).eps, 'Autograd and independent local softmax score differ')
            q.require((policy['outer_score'] is not None) == (operation == 'outer_proposal'), 'Inner score token was fabricated')
            if operation == 'outer_proposal':
                scores[call_id] = policy['outer_score']
            state = model.state_from_tensors(transition['state'])
            public_id = catalog_interface.bytes_sha(catalog_interface.typed_bytes(state.public_input))
            public_ids[call_id] = public_id
            child = native.Prefix(public_id, state.steps, state, q.tensor_digest(transition['state']))
            callbacks._check_prefix(child)
            start = torch.load(directory / 'START.pt', map_location='cpu', weights_only=True)
            parent_state = model.state_from_tensors(start['state'])
            parent = native.Prefix(public_id, parent_state.steps, parent_state, q.tensor_digest(start['state']))
            callbacks._check_prefix(parent)
            q.require(result['parent_identity'] == parent.identity and result['child_identity'] == child.identity
                      and child.depth == parent.depth+1, 'Original content prefix edge changed')
            for layer in transition['trace']:
                q.require(layer['training_gradient_representation_available'] is False
                          and layer['observed_global_hit_log_mass'] is None, 'No-grad native kernel acquired an H score')
                active, hit = layer['active'], layer['hit'].bool()
                hits += int((active & hit).sum()); survivors += int((active & ~hit).sum())
        else:
            actual, media = read_observation(directory / 'MEDIA')
            group = catalog.public_class(result['public_id']); member = group.members[result['posterior_member_position']]
            public_ids[call_id] = group.public_id
            with q.np.load(directory / 'TARGET.npz', allow_pickle=False) as archive:
                target = {name: archive[name].copy() for name in archive.files}
            q.require(catalog_interface.typed_bytes(target) == member.target_bytes and member.case_index == result['case_index']
                      and result['posterior_per_case_denominator'] == len(group.members)
                      and result['media'] == media and q.array_identity(actual) == result['observation_sha256'],
                      'Fresh leaf posterior member or canonical media identity differs')
            value = joint_kernel_v4.kernel(actual, target)
            q.require(result['canonical_kernel'] == value and result['X'] == 1/(1+value)
                      and result['actual_text_sample_used'] and not result['averaged_kernel_before_reciprocal'],
                      'Leaf used a different reciprocal utility')
            generation = packet(directory / 'GENERATION.pt', result['generation_packet'])
            q.require(generation['whole_H_log_mass'] is None, 'Leaf fabricated native H-score')
            mixed_leaves += len({member.target_bytes for member in group.members}) > 1
    coins = [event for event in events if event['kind'] == 'coin_returned']
    q.require(len(coins) == callbacks.counts['coin_calls'] == len(list((root/'COINS').glob('*.pt'))), 'A coin was filtered')
    for event in coins:
        call_id, role = event['call_id'], event['role']
        coin = torch.load(root / 'COINS' / f'{call_id:06d}-{role}.pt', map_location='cpu', weights_only=True)
        numerator, denominator = event['probability'].as_integer_ratio()
        q.require((coin['numerator'], coin['denominator']) == (numerator, denominator)
                  and denominator == 2**coin['uniform_bits'] and 0 <= coin['integer_draw'] < denominator
                  and event['result'] == (coin['integer_draw'] < numerator)
                  and coin['seed'] == callbacks.used_streams[(call_id,'coin-'+role)]['seed'], 'Original exact coin differs')
        q.require(event['probability'] == (result_rows[call_id]['X'] if role == 'leaf' else .5),
                  'Boundary or fixed-half coin probability changed')
    stream_rows = [json.loads(path.read_bytes()) for path in sorted((root/'STREAMS').glob('*.json'))]
    q.require(stream_rows == list(callbacks.used_streams.values())
              and len({row['seed'] for row in stream_rows}) == len(stream_rows), 'Complete owned stream records differ')
    expected_streams = {}
    for event in starts:
        call_id, operation = event['call_id'], event['operation']
        roles = ('public-class',) if operation == 'public_root' else ('emission','posterior-target') if operation == 'leaf' else ('action','core')
        for role in roles:
            expected_streams[call_id,role] = '' if operation == 'public_root' else public_ids[call_id]
    expected_streams.update({(event['call_id'],'coin-'+event['role']): '' for event in coins})
    q.require(set(expected_streams) == set(callbacks.used_streams), 'Missing or undeclared owned innovation stream')
    for row in stream_rows:
        public_id = expected_streams[row['call_id'],row['role']]
        binding = [native.PROFILE, callbacks.study_seed, callbacks.estimate_index,row['call_id'],row['role'],public_id]
        q.require(row['public_id'] == public_id and row['binding'] == binding
                  and row['seed'] == int(q.digest(binding)[:16],16) % 2**63
                  and row['private_target_or_member_in_binding'] is False, 'Generation stream depends on undeclared private information')
    accepted = [event for event in events if event['kind'] == 'outer_edge_returned']
    expected_ids = [] if outcome.status == 'primitive_cap_zero_gradient' else [row['call_id'] for row in accepted]
    q.require([edge.score_token['call_id'] for edge in outcome.gradient_edges] == expected_ids
              and outcome.completed_outer_edges == len(accepted), 'Gradient includes inner, rejected or capped prefix scores')
    for edge in outcome.gradient_edges:
        token = edge.score_token; call_id = token['call_id']
        q.require(edge.identity == result_rows[call_id]['child_identity']
                  and all(torch.equal(token['score'][name], scores[call_id][name]) for name in actor.ACTOR_PARAMETERS),
                  'Returned live outer score differs from its complete original policy packet')
    q.require(kinds['public-root'] == outcome.public_root_queries == callbacks.counts['public_class_draws']
              and kinds['content'] == outcome.content_proposals == callbacks.counts['completed_core_transitions']
              and kinds['leaf'] == outcome.leaf_queries == callbacks.counts['leaf_queries']
              and sum(kinds.values()) == outcome.primitives
              and callbacks.counts['completed_media_files'] == 4*kinds['leaf'], 'Native/primitive/media counts disagree')
    expected_counts = {'public_class_draws': kinds['public-root'], 'encoded_initial_states': kinds['public-root'],
        'content_proposals': kinds['content'], 'actor_scored_decisions': kinds['content'],
        'outer_score_autograd_calls': sum(event['operation']=='outer_proposal' for event in starts),
        'core_transition_calls': kinds['content'], 'completed_core_transitions': kinds['content'],
        'leaf_queries': kinds['leaf'], 'emission_queries': kinds['leaf'], 'posterior_target_draws': kinds['leaf'],
        'canonical_codec_calls': kinds['leaf'], 'completed_media_files': 4*kinds['leaf'],
        'kernel_calls': kinds['leaf'], 'coin_calls': len(coins)}
    q.require(callbacks.counts == expected_counts and len(accepted) <= callbacks.horizon
              and kinds['content'] >= kinds['leaf'], 'Complete native work accounting differs')
    return {'primitives': outcome.primitives, 'public_root_queries': outcome.public_root_queries,
        'content_proposals': outcome.content_proposals, 'leaf_queries': outcome.leaf_queries,
        'accepted_outer_edges': len(expected_ids), 'completed_outer_edges_before_cap': len(accepted),
        'actual_mixed_posterior_leaf_queries': mixed_leaves, 'actual_hit_coordinates': hits,
        'actual_survivor_coordinates': survivors, 'analytic_score_max_absolute_error': maxima,
        'complete_query_coin_and_media_records_read': True, 'coin_checked_without_redrawing': True,
        'additional_neural_forward_calls': 0, 'additional_rng_draws': 0}


def qualify_estimate(model, catalog, *, source_manifest, expected_environment_sha256,
                     study_seed, estimate_index, horizon, primitive_cap, ambient_grad_enabled, output):
    q.require(q.sha(native.__file__) == CALLBACK_SHA and type(ambient_grad_enabled) is bool,
              'Reviewed callback source or entry mode changed')
    root = Path(output).resolve(); root.mkdir(parents=True, exist_ok=False)
    q.write_json(root / 'CLAIM.json', {'profile': PROFILE, 'horizon': horizon, 'primitive_cap': primitive_cap,
        'study_seed': study_seed, 'estimate_index': estimate_index, 'ambient_grad_enabled': ambient_grad_enabled,
        'no_adaptive_extra_roots_or_leaves': True, 'optimizer_updates': 0})
    try:
        callbacks = native.NativeCatalogCallbacks(model, catalog, source_manifest=source_manifest,
            expected_environment_sha256=expected_environment_sha256, study_seed=study_seed,
            estimate_index=estimate_index, horizon=horizon, output=root/'NATIVE')
        sampler = global_engine.GlobalDataRootSampler(primitive_cap=primitive_cap, public_root=callbacks.sample_public_root,
            proposal=callbacks.proposal, leaf_probability=callbacks.leaf_probability, coin=callbacks.coin,
            terminal=callbacks.terminal, emit=callbacks.emit)
        ambient_before = torch.is_grad_enabled()
        with torch.set_grad_enabled(ambient_grad_enabled):
            outcome = sampler.sample_global(horizon)
            q.require(torch.is_grad_enabled() == ambient_grad_enabled, 'Native callback changed ambient grad mode')
        q.require(torch.is_grad_enabled() == ambient_before, 'Outer ambient grad mode was not restored')
        q.require(outcome.status in ('complete_fixed_boundary', 'complete_auxiliary_kill', 'primitive_cap_zero_gradient')
                  and 1 <= outcome.primitives <= primitive_cap and outcome.public_root_queries >= 1,
                  'Unknown stopping status or global primitive budget overrun')
        if outcome.status == 'primitive_cap_zero_gradient':
            q.require(outcome.primitives == primitive_cap, 'A partial failure was reclassified as a primitive cap')
        with torch.no_grad():
            audit = inspect_trace(callbacks, outcome)
            gradient = {name: torch.zeros_like(parameter) for name, parameter in model.named_parameters()
                        if name in actor.ACTOR_PARAMETERS}
            for edge in outcome.gradient_edges:
                for name in gradient:
                    gradient[name] -= edge.score_token['score'][name]
        q.require(all(bool(torch.isfinite(value).all()) for value in gradient.values()), 'Nonfinite global log-U actor gradient')
        q.require(outcome.status != 'primitive_cap_zero_gradient' or all(bool((value==0).all()) for value in gradient.values()),
                  'A hard primitive cap retained a partial gradient')
        trace = callbacks.seal_trace()
        result = {'profile': PROFILE, 'status': 'qualified_recorded_estimate_interfaces',
            'outcome_status': outcome.status, 'declared_primitive_cap': primitive_cap, 'horizon': horizon,
            'ambient_grad_enabled': ambient_grad_enabled, 'ambient_grad_mode_restored': True,
            'estimate_index': estimate_index, 'audit': audit, 'native_counts': trace['counts'],
            'gradient_packet': q.save_packet(root/'LOG_U_ASCENT_GRADIENT.pt', gradient),
            'gradient_L2': math.sqrt(math.fsum(float(value.square().sum()) for value in gradient.values())),
            'gradient': 'negative_sum_of_returned_live_outer_last_layer_actor_scores',
            'catalog_result_sha256': catalog.result_sha256, 'callbacks_sha256': q.sha(callbacks.root/'CALLBACKS.json'),
            'capped_gradient_common_scaling_or_optimum_preservation_claimed': False,
            'fixed_terminal_proper_pair_objective_claimed': False, 'additional_neural_calls': 0,
            'optimizer_updates': 0, 'native_variance_or_training_advantage_claimed': False}
        q.write_json(root/'QUALIFICATION.json', result)
        return result
    except BaseException as error:
        q.write_json(root/'FAILED.json', {'profile': PROFILE, 'exception': type(error).__name__,
            'message': str(error), 'traceback': traceback.format_exc(), 'all_existing_prefix_bytes_retained': True,
            'ordinary_failure_reclassified_as_mathematical_cap': False, 'automatic_retry_or_extra_queries': False,
            'partial_gradient_admissible': False, 'optimizer_updates': 0})
        raise
