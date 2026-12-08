"""Draft native callbacks for a virtual data root and positive-flow control.

The engine owns the single primitive budget. It passes a fresh global call_id
to every public-class draw, content proposal and complete leaf query. Content
uses the original sampled Hepta model with fixed unit credits. A leaf samples
actual canonical media, then a fresh catalog posterior target, then returns
1/(1+k); the separate coin callback owns its independent acceptance stream.
There is no optimizer, provider launcher or implicit qualification claim.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import random
import time

import torch

import paired_global_objective_v1 as q
import dynamic_pair_actor_root_v1 as actor
import root_success_paired_gradient_v1 as coin_interface
import bernoulli_tilted_engine_v1 as engine
import virtual_data_root_engine_v1 as global_engine
import finite_public_catalog_v1 as catalog_interface
from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_model_v3, joint_kernel_v4
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import ControlContext


PROFILE = 'hepta.finite-catalog.native-single-output-positive-flow-callbacks.v1'
ACTOR_SHA = '62575c1ec89a4206675c486f8b273edbcb0305450967520ec09b6b546418d33b'
COIN_SHA = 'f1734a9aaae0de65b175a6b786e9f28f76a97ed607cc18a40655af9f432087d6'
ENGINE_SHA = '610deeb30cc287645b6f391869df5056fb0a7625c620b6d15a5252cc2d09070e'
VIRTUAL_ENGINE_SHA = '1d1a11e7f04b4aac9c62ce37a53d273ea067e65955870f1a02eed937a7000430'
CATALOG_SHA = 'e70d2b91c213a2f32107c3289c0f86265e684873e4590ad5874fd8eea779a33e'


@dataclass(frozen=True)
class Prefix:
    public_id: str
    depth: int
    state: object
    state_sha256: str

    @property
    def identity(self):
        return q.digest({'public_id': self.public_id, 'depth': self.depth, 'state_sha256': self.state_sha256})


class NativeCatalogCallbacks:
    def __init__(self, model, catalog, *, source_manifest, expected_environment_sha256,
                 study_seed, estimate_index, horizon, output):
        q.require(q.sha(actor.__file__) == ACTOR_SHA and q.sha(coin_interface.__file__) == COIN_SHA
                  and q.sha(engine.__file__) == ENGINE_SHA and q.sha(catalog_interface.__file__) == CATALOG_SHA
                  and q.sha(global_engine.__file__) == VIRTUAL_ENGINE_SHA
                  and q.sha(q.__file__) == actor.QUALIFIED_OBJECTIVE_SHA,
                  'Immutable generator, actor, coin, engine or catalog interface changed')
        q.verify_source(source_manifest, q.BASE_SOURCE_SHA256)
        q.require(all(Path(module.__file__).resolve().is_relative_to(Path(source_manifest).resolve().parent)
                      for module in (sampled_model_v3, joint_kernel_v4)), 'Imported base modules are outside the pinned source')
        q.require(type(catalog) is catalog_interface.Catalog and type(horizon) is int and 1 <= horizon <= 8
                  and type(study_seed) is int and 0 <= study_seed < 2**63
                  and type(estimate_index) is int and 0 <= estimate_index < 2**63, 'Invalid fixed native study identity')
        catalog.verify()
        environment = q.runtime_identity()
        q.require(q.digest(environment) == expected_environment_sha256 and tuple(joint_kernel_v4.BANDWIDTHS) == (.1, .3, 1.),
                  'Runtime or frozen external kernel changed')
        self.model, self.catalog, self.horizon = model, catalog, horizon
        self.study_seed, self.estimate_index = study_seed, estimate_index
        self.before = actor.model_identity(model); self.global_rng = torch.get_rng_state().clone()
        self.root = Path(output).resolve()
        q.require(all(not self.root.is_relative_to(Path(path).resolve().parent)
                      for path in (source_manifest, __file__, q.__file__))
                  and not self.root.is_relative_to(catalog.root), 'Callback output must not modify any source or catalog')
        self.root.mkdir(parents=True, exist_ok=False)
        for directory in ('EVENTS', 'STREAMS', 'QUERIES', 'COINS'):
            (self.root / directory).mkdir()
        self.used_streams, self.used_seeds, self.primitive_ids = {}, {}, set()
        self.event_count = 0
        self.counts = {name: 0 for name in ('public_class_draws', 'encoded_initial_states', 'content_proposals',
            'actor_scored_decisions', 'outer_score_autograd_calls', 'core_transition_calls',
            'completed_core_transitions', 'leaf_queries', 'emission_queries', 'posterior_target_draws',
            'canonical_codec_calls', 'completed_media_files', 'kernel_calls', 'coin_calls')}
        q.write_json(self.root / 'CLAIM.json', {'profile': PROFILE, 'model': self.before,
            'environment': environment, 'catalog_result_sha256': catalog.result_sha256,
            'law': catalog.law, 'horizon': horizon, 'study_seed': study_seed, 'estimate_index': estimate_index,
            'virtual_root': {'instant_utility': 0, 'beta': 1, 'actor_score': 0},
            'content_nodes': {'instant_utility': .5, 'beta': .5, 'actions': list(q.ACTIONS[:5])},
            'terminal_utility': 'G=1+k(actual_canonical_Y,fresh_posterior_T)',
            'leaf_probability': '1/(1+k); no averaging before reciprocal',
            'target_member_excluded_from_prefix_actor_seed_and_observed_clocks': True,
            'actual_physical_time_only_in_planner_ledger': True,
            'single_global_primitive_cap_owned_by_caller_engine': True,
            'frozen_generator_and_first_actor_layer': True, 'optimizer_updates': 0,
            'proper_distribution_learning_or_training_advantage_claimed': False})

    def _stream(self, call_id, role, public_id=''):
        q.require(type(call_id) is int and 1 <= call_id < 2**63 and type(role) is str,
                  'An engine-owned global primitive call identity is required')
        key = (call_id, role)
        q.require(key not in self.used_streams, 'A future innovation stream was reused')
        # Public bytes may affect the stream binding; private catalog identity,
        # member index, target, posterior choice and payoff never enter it.
        binding = [PROFILE, self.study_seed, self.estimate_index, call_id, role, public_id]
        seed = int(q.digest(binding)[:16], 16) % 2**63
        q.require(seed not in self.used_seeds, 'Owned seed collision; no replacement or reseeding')
        record = {'call_id': call_id, 'role': role, 'public_id': public_id, 'seed': seed,
                  'binding': binding, 'private_target_or_member_in_binding': False}
        self.used_streams[key] = record; self.used_seeds[seed] = key
        q.write_json(self.root / 'STREAMS' / f'{len(self.used_streams)-1:06d}.json', record)
        return seed

    def _query(self, call_id, kind):
        q.require(call_id not in self.primitive_ids, 'A primitive callback was repeated')
        self.primitive_ids.add(call_id)
        root = self.root / 'QUERIES' / f'{call_id:06d}-{kind}'; root.mkdir()
        q.write_json(root / 'STARTED.json', {'call_id': call_id, 'operation': kind,
            'private_target_not_used_to_select_primitive': True})
        return root, time.perf_counter(), time.process_time()

    def _finish(self, root, began, cpu, receipt):
        receipt = {**receipt, 'wall_seconds': time.perf_counter()-began,
                   'cpu_seconds': time.process_time()-cpu}
        q.write_json(root / 'RESULT.json', receipt)
        return receipt

    def _check_prefix(self, prefix):
        q.require(type(prefix) is Prefix and 0 <= prefix.depth <= self.horizon,
                  'A declared immutable native prefix is required')
        self.model.validate_state(prefix.state)
        group = self.catalog.public_class(prefix.public_id)
        q.require(prefix.state.steps == prefix.depth and not prefix.state.stopped
                  and not prefix.state.feedback_external and prefix.state.verified_revision == -1
                  and catalog_interface.typed_bytes(prefix.state.public_input) == group.public_bytes
                  and q.tensor_digest(prefix.state.tensors()) == prefix.state_sha256,
                  'Native prefix mutated or acquired hidden feedback/metadata')
        return group

    def sample_public_root(self, call_id):
        root, began, cpu = self._query(call_id, 'public-root')
        rng = random.Random(self._stream(call_id, 'public-class'))
        before = rng.getstate()
        value = rng.randrange(len(self.catalog.law['cases']))
        self.counts['public_class_draws'] += 1
        offset = 0; group = None
        for candidate in self.catalog.classes:
            if offset <= value < offset + len(candidate.members):
                group = candidate; break
            offset += len(candidate.members)
        q.require(group is not None, 'Complete class masses failed to cover the original prior')
        # The class draw never picks or retains a private member for generation.
        q.require(catalog_interface.typed_bytes(group.public) == group.public_bytes, 'Public root bytes changed')
        public = {key: tensor.clone() for key, tensor in group.public.items()}
        self.counts['encoded_initial_states'] += 1
        with torch.no_grad():
            state = self.model.encode(public)
        prefix = Prefix(group.public_id, 0, state, q.tensor_digest(state.tensors()))
        self._check_prefix(prefix)
        packet = q.save_packet(root / 'ROOT.pt', {'public': public, 'state': state.tensors(),
            'rng_before': before, 'rng_after': rng.getstate()})
        self._finish(root, began, cpu, {'operation': 'public_root', 'public_id': group.public_id,
            'prefix_identity': prefix.identity, 'integer_prior_draw': value,
            'class_mass_numerator': len(group.members), 'class_mass_denominator': len(self.catalog.law['cases']),
            'private_member_sampled': False, 'actor_score_token': None, 'packet': packet})
        return global_engine.PublicRoot(prefix, prefix.identity)

    def proposal(self, prefix, call_id, outer):
        q.require(type(outer) is bool and prefix.depth < self.horizon, 'Content proposal beyond fixed boundary')
        self._check_prefix(prefix)
        root, began, cpu = self._query(call_id, 'content')
        streams = {kind: torch.Generator(device='cpu').manual_seed(self._stream(call_id, kind, prefix.public_id))
                   for kind in ('action', 'core')}
        initial = {kind: rng.get_state().clone() for kind, rng in streams.items()}
        q.save_packet(root / 'START.pt', {'state': prefix.state.tensors(), 'rng': initial})
        control = ControlContext(remaining=float(self.horizon-prefix.depth), initial=float(self.horizon), horizon=self.horizon)
        self.counts['content_proposals'] += 1
        with torch.no_grad():
            features = self.model.features(prefix.state, control)
            legal = self.model.action_mask(prefix.state, control, legal_mask=[True]*5+[False, False])
            hidden = self.model.actor[1](self.model.actor[0](features))
        with (torch.enable_grad() if outer else torch.no_grad()):
            logits = self.model.actor[2](hidden)
            logp = logits.masked_fill(~legal, -torch.inf).log_softmax(-1)
            probabilities = logp.detach().exp()
            q.require(bool(torch.isfinite(logp[legal]).all()) and bool((probabilities[legal] > 0).all())
                      and bool((probabilities[~legal] == 0).all()), 'Invalid original policy support')
            index = int(torch.multinomial(probabilities[0], 1, generator=streams['action']).item())
            selected = logp[0, index]
        self.counts['actor_scored_decisions'] += 1
        with torch.no_grad():
            local = -probabilities[0].clone(); local[index] += 1
            analytic = {'actor.2.weight': local[:, None]*hidden[0][None, :], 'actor.2.bias': local}
        score = None
        if outer:
            named = [(name, parameter) for name, parameter in self.model.named_parameters() if parameter.requires_grad]
            gradient = torch.autograd.grad(selected, [parameter for _, parameter in named])
            self.counts['outer_score_autograd_calls'] += 1
            score = {name: value.detach().clone() for (name, _), value in zip(named, gradient, strict=True)}
            q.require(all(torch.allclose(score[name], analytic[name], rtol=0, atol=128*torch.finfo(torch.float64).eps)
                          for name in actor.ACTOR_PARAMETERS), 'Native actor score and analytic softmax score differ')
        policy = q.save_packet(root / 'POLICY.pt', {'features': features, 'hidden': hidden,
            'legal': legal, 'logits': logits.detach(), 'log_probabilities': logp.detach(), 'probabilities': probabilities,
            'selected_action_index': index, 'analytic_score': analytic, 'outer_score': score})
        action = q.ACTIONS[index]
        q.require(action in q.ACTIONS[:5], 'Only the five content actions are registered')
        self.counts['core_transition_calls'] += 1
        with torch.no_grad():
            state, auxiliary = self.model.advance(prefix.state, action, prefix.state.public_input,
                                                   core_generator=streams['core'])
        self.counts['completed_core_transitions'] += 1
        self._check_prefix(prefix)
        q.require(auxiliary['kernel_log_mass'] is None and all(
            row['training_gradient_representation_available'] is False and row['observed_global_hit_log_mass'] is None
            for row in auxiliary['trace']), 'Forward-only core H score must remain unavailable None')
        child = Prefix(prefix.public_id, prefix.depth+1, state, q.tensor_digest(state.tensors()))
        self._check_prefix(child)
        packet = q.save_packet(root / 'TRANSITION.pt', {'state': state.tensors(), 'trace': auxiliary['trace'],
            'whole_H_log_mass': None, 'rng_after': {kind: rng.get_state() for kind, rng in streams.items()}})
        receipt = self._finish(root, began, cpu, {'operation': 'content', 'outer_proposal': outer,
            'parent_identity': prefix.identity, 'child_identity': child.identity, 'action': action,
            'policy_packet': policy, 'transition_packet': packet, 'native_receipt': auxiliary['sampled_receipt'],
            'score_added_by_engine_only_if_this_outer_edge_is_returned': True,
            'physical_time_exposed_to_policy': False})
        token = None if not outer else {'score': score, 'policy_packet': policy,
            'call_id': call_id, 'query_receipt_sha256': q.sha(root / 'RESULT.json')}
        return engine.Proposal(child, child.identity, token)

    def leaf_probability(self, prefix, call_id):
        group = self._check_prefix(prefix)
        q.require(prefix.depth == self.horizon, 'Only the fixed native terminal boundary can query the leaf')
        root, began, cpu = self._query(call_id, 'leaf')
        self.counts['leaf_queries'] += 1
        emission = torch.Generator(device='cpu').manual_seed(self._stream(call_id, 'emission', prefix.public_id))
        target_rng = random.Random(self._stream(call_id, 'posterior-target', prefix.public_id))
        emission_before, target_before = emission.get_state().clone(), target_rng.getstate()
        q.save_packet(root / 'START.pt', {'state': prefix.state.tensors(),
            'emission_rng_before': emission_before, 'target_rng_before': target_before})
        self.counts['emission_queries'] += 1
        with torch.no_grad():
            particle = q.registered_emission_particle(self.model.outputs(prefix.state), emission)
        self.counts['canonical_codec_calls'] += 1
        actual, media = q.write_observation(particle['observation'], root / 'MEDIA')
        q.require(q.array_identity(actual) == q.array_identity(particle['observation']), 'Canonical media readback changed')
        self.counts['completed_media_files'] += 4
        # Sampling/looking up the scoring target occurs after real generation.
        member_index = target_rng.randrange(len(group.members))
        self.counts['posterior_target_draws'] += 1
        member = group.members[member_index]
        q.require(catalog_interface.typed_bytes(member.target) == member.target_bytes, 'Frozen posterior target changed')
        with (root / 'TARGET.npz').open('xb') as stream:
            q.np.savez_compressed(stream, **member.target)
        self.counts['kernel_calls'] += 1
        value = joint_kernel_v4.kernel(actual, member.target)
        q.require(math.isfinite(value) and 0 <= value <= 1, 'Canonical frozen kernel is outside its declared range')
        reciprocal = 1/(1+value)
        self._check_prefix(prefix)
        packet = q.save_packet(root / 'GENERATION.pt', {'raw_latents': particle['raw_latents'],
            'text_probabilities': particle['text_probabilities'], 'whole_H_log_mass': None,
            'emission_rng_after': emission.get_state(), 'target_rng_after': target_rng.getstate()})
        self._finish(root, began, cpu, {'operation': 'leaf', 'prefix_identity': prefix.identity,
            'public_id': prefix.public_id, 'posterior_member_position': member_index, 'case_index': member.case_index,
            'posterior_per_case_denominator': len(group.members), 'target_typed_sha256': member.target_sha256,
            'target_file_sha256': q.sha(root / 'TARGET.npz'), 'observation_sha256': q.array_identity(actual),
            'canonical_kernel': value, 'X': reciprocal, 'media': media, 'generation_packet': packet,
            'actual_text_sample_used': True, 'averaged_kernel_before_reciprocal': False,
            'terminal_target_fresh_not_reused_from_public_root': True, 'media_files': 4})
        return reciprocal

    def coin(self, probability, call_id, role):
        q.require(role in ('leaf', 'oracle_failure_stop', 'outer_race'), 'Unknown independent coin role')
        seed = self._stream(call_id, 'coin-'+role)
        result, packet = coin_interface.exact_float_coin(float(probability), seed)
        self.counts['coin_calls'] += 1
        q.save_packet(self.root / 'COINS' / f'{call_id:06d}-{role}.pt', packet)
        return result

    def terminal(self, prefix):
        self._check_prefix(prefix)
        return prefix.depth == self.horizon

    def emit(self, event):
        q.require(event['sequence'] == self.event_count, 'Engine event population was filtered or reordered')
        q.write_json(self.root / 'EVENTS' / f'{self.event_count:06d}.json', event)
        self.event_count += 1

    def seal_trace(self):
        q.require(actor.model_identity(self.model) == self.before and torch.equal(self.global_rng, torch.get_rng_state()),
                  'Callbacks changed model/flags/buffers/accumulated gradients or process-global Torch RNG')
        self.catalog.verify()
        receipt = {'profile': PROFILE, 'status': 'complete_callback_trace_pending_whole_engine_admission',
            'model': self.before, 'catalog_result_sha256': self.catalog.result_sha256,
            'counts': self.counts, 'engine_events': self.event_count,
            'primitive_callback_ids': sorted(self.primitive_ids), 'owned_streams': list(self.used_streams.values()),
            'global_torch_rng_before_sha256': q.tensor_digest(self.global_rng),
            'global_torch_rng_after_sha256': q.tensor_digest(torch.get_rng_state()),
            'all_rejected_and_inner_query_costs_included': True,
            'finite_PRNG_independence_or_binary64_exact_unbiasedness_claimed': False,
            'whole_engine_cap_failure_and_outer_only_gradient_gate_still_required': True,
            'optimizer_updates': 0, 'native_qualification_claimed': False}
        q.write_json(self.root / 'CALLBACKS.json', receipt)
        return receipt
