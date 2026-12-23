"""New a16 in-memory mathematical adapter; complete original admission stays explicit."""
from fractions import Fraction as F

from a16_sources import postcheck_current as postcheck
from a16_model_types import (ACTIONS, NATURAL, Branch, ProposalFiniteModel, Kernel, Node,
                          Terminal, need)


def leaf_key(law_digest, index):
    return law_digest+':'+str(index)


def from_proposal_posterior(model, modules):
    """Requires the original source-admitted type. Does not reauthenticate its audit."""
    typed, adapter = modules['a16_law_types'], modules['a16_tree']
    need(type(model) is modules['a16_posterior_types'].PosteriorModel, 'Exact new proposal posterior type')
    modules['a16_posterior'].validate_posterior(model)
    bindings = model.cohort.source_bindings
    prefix = bindings[0].batch_prefix
    need(prefix in typed.BATCH_PREFIXES,
         'Only the frozen training cohort; no held-out target-informed actor construction')
    need(all(binding.batch_prefix == prefix and binding.context_index == 8+i
             for i, binding in enumerate(bindings)), 'One complete ordered training cohort')
    nodes = tuple(Node(state.public_state_id,
                       typed.canonical(typed.record(model.actor_inputs(state.public_state_id))),
                       state.observation.remaining_refines)
                  for state in model.decision_states)
    terminals = []
    for law in model.source_laws:
        tree = adapter.parse(law.original_tree_bytes, 131072)
        need(tree['context_index'] == law.source.context_index
             and tuple(tree['target_sha256']) == law.source.target_sha256,
             'Private terminal attributes use the same original tree/target binding')
        leaves = {state.original_leaf_index: state for state in law.states if state.terminal_kind is not None}
        for index in range(73):
            leaf, state = tree['leaves'][index], leaves[index]
            payloads = tuple(tree['payloads'][key] for key in state.output_payload_ids)
            quality = tuple(adapter.rational(payload['quality']) for payload in payloads)
            complete = True
            for mode, payload in enumerate(payloads):
                need(payload['mode'] == typed.MODES[mode] and type(payload['decoded_valid']) is bool
                     and type(payload['bytes']) is int and payload['bytes'] >= 0,
                     'Original per-modality validity and complete payload length')
                complete = complete and payload['decoded_valid'] and (mode != 0 or payload['bytes'] > 0)
            terminals.append(Terminal(leaf_key(law.law_digest, index), quality, complete,
                adapter.rational(leaf['reward']), adapter.rational(leaf['fee']), leaf['depth'],
                law.source.target_sha256, tuple(payload['sha256'] for payload in payloads)))
    terminal_map = {row.key: row for row in terminals}
    kernels = []
    action_names = dict(zip(typed.ACTIONS, ACTIONS))
    for row in model.conditional_laws:
        atoms = []
        for atom in row.atoms:
            if atom.successor_public_state_id == model.terminal_public_state_id:
                key = leaf_key(atom.successor_source.law_digest, atom.original_atom.original_leaf_index)
                terminal = terminal_map[key]
                need(atom.original_atom.net_reward_exact == terminal.reward
                     and atom.original_atom.terminal_full_fee == terminal.fee
                     and atom.original_atom.terminal_quality == terminal.reward+terminal.fee,
                     'Reward, private attributes and once-only terminal fee remain paired')
                atoms.append(Branch(atom.model_mass, None, key))
            else:
                need(atom.original_atom.net_reward_exact == 0
                     and atom.original_atom.net_reward_q32_raw == 0
                     and atom.original_atom.terminal_full_fee is None,
                     'Ordinary posterior is used only before zero intermediate reward')
                atoms.append(Branch(atom.model_mass, atom.successor_public_state_id, None))
        kernels.append(Kernel(row.public_state_id, action_names[row.action], row.retained_actor_units,
                              tuple(atoms)))
    projection = tuple((leaf_key(row.law_digest, row.original_leaf_index), row.model_mass)
                       for row in model.fixed_actor_projection.terminals)
    first = bindings[0]
    identity = (
        ('new_adapter_source_manifest', first.adapter_manifest_sha256),
        ('artifact_binding', first.artifact_binding_sha256),
        ('original_input_spec', first.input_spec_sha256),
        ('original_audit_manifest', first.audit_output_manifest_sha256),
        ('original_audit_gate', first.audit_gate_sha256),
        ('original_audit_process', first.audit_process_record_sha256),
        ('original_audit', first.original_audit_sha256),
        ('original_archive', first.original_archive_sha256),
        ('original_reader', first.independent_reader_manifest_sha256),
        ('generator_entry', first.generator_entry_sha256),
        ('generator_core_snapshot', first.generator_core_snapshot_sha256),
        ('proposal_source_manifest', first.proposal_source_manifest_sha256),
        ('proposal_protocol', first.proposal_protocol_sha256),
        ('numerical_protocol', first.numerical_protocol_sha256),
        ('configuration', first.configuration_sha256),
        ('build_receipt', first.build_receipt_sha256),
        ('checkpoint_layout', first.checkpoint_layout_sha256),
        ('cohort', model.cohort.identity),
    )
    result = ProposalFiniteModel(NATURAL, model.model_identity, first.generator_checkpoint_sha256, prefix,
                        identity, nodes, model.root_distribution, tuple(kernels),
                        tuple(terminals), projection)
    postcheck(modules)
    return result


def actor_input_bytes(actor_inputs, modules):
    need(type(actor_inputs) is modules['a16_posterior_types'].ActorInputs,
         'Only complete public ActorInputs, without private source/context')
    return modules['a16_law_types'].canonical(
        modules['a16_law_types'].record(actor_inputs))


def scope():
    return dict(in_memory_source_reconstruction=True, outer_new_a16_completion_gate_required=True,
        previous_audit_artifact_or_runtime_attestation_reauthenticated=False,
        original_media_neural_encoder_or_actor_reexecuted=False,
        target_or_hidden_source_exposed_to_actor=False,
        completion_predicate='all four original decoders valid and text serialized bytes nonempty',
        semantic_success_proved_by_completion=False, model_mass_is_iid_observation_count=False)
