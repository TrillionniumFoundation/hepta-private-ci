"""New immutable a16 original-artifact witnesses; no legacy audit relabelling."""
from dataclasses import dataclass

from a16_law_types import (A16_READER_SHA, BATCH_PREFIXES, CORE_SHA,
    NUMERIC_PROTOCOL_SHA, PROPOSAL_PROTOCOL_SHA, ProposalSourceBinding,
    canonical, digest, need, record, sha)
from a16_tree import parse

INHERITED_READER_SHA = 'b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
STAGES = tuple(prefix.split('/')[1] for prefix in BATCH_PREFIXES)
CONTEXTS = tuple(range(8, 16))
ARTIFACT_PROFILE = 'a16-proposal-original-artifact-binding-v1'


def immutable_json(raw, cap):
    value = parse(raw, cap)
    need(type(value) is dict and canonical(value) == raw, 'Canonical immutable metadata copy')
    return value


@dataclass(frozen=True)
class CheckpointBinding:
    stage: str
    whole_sha256: str
    raw_bytes_count: int
    layout_sha256: str
    checked_json: bytes
    predecessor_sha256: str | None
    predecessor_is_uncommitted: bool

    def __post_init__(self):
        need(type(self.stage) is str and self.stage in STAGES and digest(self.whole_sha256) and digest(self.layout_sha256)
             and type(self.raw_bytes_count) is int and self.raw_bytes_count == 4*827147
             and (self.predecessor_sha256 is None or digest(self.predecessor_sha256))
             and type(self.predecessor_is_uncommitted) is bool,
             'Complete proposal checkpoint identity and explicit version predecessor')
        value = immutable_json(self.checked_json, 65536)
        need(value['arm'] == 'phase_trainable' and value['parameters'] == 827147
             and value['active_parameters'] == 827147 and value['bytes'] == self.raw_bytes_count
             and value['whole_sha256'] == self.whole_sha256
             and value['all_stored_words_finite'] is True
             and value['all_declared_parameter_boxes_checked'] is True,
             'Previously audited complete F32 checkpoint, not a selected block')


@dataclass(frozen=True)
class BatchBinding:
    prefix: str
    checkpoint_sha256: str
    actual_json: bytes
    independent_json: bytes

    def __post_init__(self):
        need(type(self.prefix) is str and self.prefix in BATCH_PREFIXES and digest(self.checkpoint_sha256),
             'Original new proposal prefix and full checkpoint identity')
        actual = immutable_json(self.actual_json, 131072)
        independent = immutable_json(self.independent_json, 262144)
        need(actual['schema'] == 'natural-proposal-actual-evaluation-v1'
             and actual['prefix'] == self.prefix
             and actual['checkpoint_sha256'] == self.checkpoint_sha256
             and actual['context_indices'] == list(CONTEXTS)
             and actual['atoms'] == 584 and actual['total_mass'] == 8192,
             'Complete original new actual-evaluation record')
        need(independent['passed'] is True and independent['prefix'] == self.prefix
             and independent['context_indices'] == list(CONTEXTS)
             and independent['trees'] == 8 and independent['atom_count'] == 584
             and independent['total_count'] == 8192,
             'Corresponding independent complete media/interval batch audit')
        need(type(actual['tree_sha256']) is list and len(actual['tree_sha256']) == 8
             and all(digest(value) for value in actual['tree_sha256'])
             and type(actual['target_sha256']) is list and len(actual['target_sha256']) == 8
             and all(type(row) is list and len(row) == 4 and all(digest(v) for v in row)
                     for row in actual['target_sha256']), 'All ordered tree and target identities')
        identities = independent['tree_json_identities']
        need(type(identities) is list and len(identities) == 8
             and all(type(row) is dict and set(row) == {'bytes', 'sha256'}
                     and type(row['bytes']) is int and 0 < row['bytes'] <= 131072
                     and row['sha256'] == actual['tree_sha256'][i]
                     for i, row in enumerate(identities)),
             'Tree identity agrees across both independent record layers')

    @property
    def actual(self):
        return immutable_json(self.actual_json, 131072)

    @property
    def independent(self):
        return immutable_json(self.independent_json, 262144)


def selection(value, stage, checkpoint_by_stage, anchor_sha256):
    """Bind an already audited selection; do not choose from quality anew."""
    steps = (8, 32) if stage == 'supervised' else (1, 2)
    need(type(value) is dict and value['schema'] == 'natural-proposal-fixed-first-pass-selection-v1'
         and value['stage'] == stage and value['anchor_checkpoint_sha256'] == anchor_sha256
         and value['all_fixed_candidates_scored_before_selection'] is True
         and value['evaluation_data_used'] is False, 'Original fixed first-pass decision and anchor')
    candidates = value['candidates']
    need(type(candidates) is list and len(candidates) == 2
         and tuple(row['step'] for row in candidates) == steps
         and all(type(row['step']) is int and row['checkpoint_sha256']
                 == checkpoint_by_stage[stage+'_%02d' % row['step']].whole_sha256
                 and type(row['gate']['accepted']) is bool for row in candidates),
         'Both complete originally scored candidates, including unselected ones')
    chosen = value['selected_step']
    need(chosen is None or type(chosen) is int and chosen in steps, 'Original selected step or retained anchor')
    selected_sha = (anchor_sha256 if chosen is None else
                    checkpoint_by_stage[stage+'_%02d' % chosen].whole_sha256)
    first = next((row['step'] for row in candidates if row['gate']['accepted']), None)
    need(chosen == first and value['selected_checkpoint_sha256'] == selected_sha
         and value['retained_anchor'] is (chosen is None), 'No new selection or reordered first pass')
    return selected_sha


@dataclass(frozen=True)
class ProposalArtifactBinding:
    adapter_manifest_sha256: str
    original_input_spec_sha256: str
    archive_sha256: str
    archive_bytes: int
    audit_terminal_bytes: bytes
    audit_manifest_sha256: str
    audit_gate_bytes: bytes
    audit_process_record_sha256: str
    configuration_sha256: str
    build_receipt_sha256: str
    checkpoints: tuple
    batches: tuple

    def __post_init__(self):
        need(all(digest(v) for v in (self.adapter_manifest_sha256, self.original_input_spec_sha256, self.archive_sha256,
             self.audit_manifest_sha256, self.audit_process_record_sha256,
             self.configuration_sha256, self.build_receipt_sha256))
             and type(self.archive_bytes) is int and 0 < self.archive_bytes <= 98041856,
             'Externally fixed new source, full archive and original process/file identities')
        terminal = parse(self.audit_terminal_bytes, 4*1024**2)
        gate = immutable_json(self.audit_gate_bytes, 65536)
        need(terminal['schema'] == 'natural-proposal-independent-complete-artifact-audit-v1'
             and terminal['passed'] is True and terminal['verification_passed'] is True
             and terminal['finalization_complete'] is True and terminal['finalization_pending'] is False
             and terminal['source_manifest_sha256'] == A16_READER_SHA
             and terminal['inherited_reader_manifest_sha256'] == INHERITED_READER_SHA
             and terminal['old_b86_complete_pass_relabelled'] is False
             and terminal['original_archive'] == dict(bytes=self.archive_bytes, sha256=self.archive_sha256)
             and terminal['output_manifest']['sha256'] == self.audit_manifest_sha256,
             'New a16 full-pass identity is not an inherited b86 complete-pass assertion')
        need(gate['schema'] == 'natural-proposal-independent-audit-completion-gate-v1'
             and gate['passed'] is True and type(gate['original_process_exit_code']) is int
             and gate['original_process_exit_code'] == 0 and gate['complete_actual_namespace'] is True
             and gate['source_manifest_sha256'] == A16_READER_SHA
             and gate['original_archive_sha256'] == self.archive_sha256
             and gate['audit_result'] == dict(name='TERMINAL.private.json',
                 bytes=len(self.audit_terminal_bytes), sha256=sha(self.audit_terminal_bytes)),
             'Original completion gate binds this exact terminal and original ZIP')
        binding, schedule = terminal['source_binding'], terminal['schedule']
        need(binding['configuration_sha256'] == self.configuration_sha256
             and binding['build_receipt_sha256'] == self.build_receipt_sha256
             and binding['core_snapshot_sha256'] == CORE_SHA
             and binding['original_core_files'] == 21 and binding['original_core_bytes'] == 182756
             and binding['numerical_protocol_sha256'] == NUMERIC_PROTOCOL_SHA,
             'New complete producer and unchanged generator-core binding')
        need(type(self.checkpoints) is tuple and type(self.batches) is tuple
             and len(self.checkpoints) == len(self.batches) in (1, 3, 5)
             and all(type(v) is CheckpointBinding for v in self.checkpoints)
             and all(type(v) is BatchBinding for v in self.batches), 'Immutable complete 1/3/5 schedule')
        expected = STAGES[:len(self.batches)]
        need(tuple(v.stage for v in self.checkpoints) == expected
             and tuple(v.prefix for v in self.batches) == tuple('actual/'+v for v in expected)
             and schedule['actual_batches'] == len(expected)
             and schedule['checkpoints'] == [immutable_json(v.checked_json, 65536) for v in self.checkpoints]
             and schedule['batches'] == [dict(actual=v.actual, independent=v.independent) for v in self.batches],
             'All original candidates in exact order, with no dropped or manufactured graph')
        need(all(b.checkpoint_sha256 == c.whole_sha256 for b, c in zip(self.batches, self.checkpoints))
             and all(b.actual['target_sha256'] == self.batches[0].actual['target_sha256'] for b in self.batches),
             'Same ordered training cohort and exact candidate-checkpoint binding')
        mode = terminal['mode']
        need(schedule['mode'] == mode and schedule['arm'] == 'phase_trainable'
             and schedule['fresh_new_complete_schedule'] is True
             and schedule['inherited_b86_complete_schedule_executed'] is False,
             'Explicit new completed schedule and train-only architecture')
        initial = self.checkpoints[0]
        need(initial.predecessor_sha256 is None and not initial.predecessor_is_uncommitted,
             'The sealed initial checkpoint has no invented update parent')
        if mode == 'qualify-only':
            need(len(expected) == 1 and schedule['parameter_updates'] == 0,
                 'Qualification-only has exactly one original graph and no update')
        else:
            need(mode == 'capability-train' and len(expected) in (3, 5), 'Both legal completed training branches')
            by_stage = {v.stage: v for v in self.checkpoints}
            for checkpoint in self.checkpoints[1:3]:
                need(checkpoint.predecessor_sha256 == initial.whole_sha256
                     and not checkpoint.predecessor_is_uncommitted,
                     'Both supervised milestones share the initial trajectory anchor')
            warm = selection(schedule['supervised_selection'], 'supervised', by_stage, initial.whole_sha256)
            entered_joint = schedule['supervised_selection']['selected_step'] is not None
            need((len(expected) == 5) is entered_joint,
                 'Joint graphs exist exactly when a supervised candidate passed')
            final = warm
            if entered_joint:
                need(self.checkpoints[3].predecessor_sha256 == warm
                     and not self.checkpoints[3].predecessor_is_uncommitted
                     and self.checkpoints[4].predecessor_sha256 == self.checkpoints[3].whole_sha256
                     and self.checkpoints[4].predecessor_is_uncommitted,
                     'Joint2 uses the uncommitted Joint1 candidate from the same selected warmup')
                final = selection(schedule['joint_selection'], 'joint', by_stage, warm)
            else:
                need('joint' not in schedule and 'joint_selection' not in schedule, 'No phantom joint trajectory')
            need(schedule['final_checkpoint']['sha256'] == final,
                 'The final retained checkpoint is inherited, never selected by the adapter')

    @property
    def terminal(self):
        return parse(self.audit_terminal_bytes, 4*1024**2)

    @property
    def identity(self):
        return sha(canonical(self.to_private_record()))

    def to_private_record(self):
        return dict(schema=ARTIFACT_PROFILE, adapter_manifest_sha256=self.adapter_manifest_sha256,
            original_input_spec_sha256=self.original_input_spec_sha256,
            gate_representation='canonical verified value; original raw gate stdout bound by the input spec',
            original_archive=dict(bytes=self.archive_bytes, sha256=self.archive_sha256),
            audit_terminal_sha256=sha(self.audit_terminal_bytes), audit_manifest_sha256=self.audit_manifest_sha256,
            audit_gate_sha256=sha(self.audit_gate_bytes), audit_process_record_sha256=self.audit_process_record_sha256,
            configuration_sha256=self.configuration_sha256, build_receipt_sha256=self.build_receipt_sha256,
            checkpoints=record(self.checkpoints), batches=[dict(prefix=b.prefix, checkpoint_sha256=b.checkpoint_sha256,
                actual_sha256=sha(b.actual_json), independent_sha256=sha(b.independent_json)) for b in self.batches],
            old_b86_complete_pass_relabelled=False, original_neural_or_codec_execution_replayed=False)


@dataclass(frozen=True)
class ProposalTreeWitness:
    artifact: ProposalArtifactBinding
    batch_index: int
    position: int
    original_tree_bytes: bytes

    def __post_init__(self):
        self.validate()

    def validate(self):
        need(type(self.artifact) is ProposalArtifactBinding and type(self.batch_index) is int
             and 0 <= self.batch_index < len(self.artifact.batches)
             and type(self.position) is int and 0 <= self.position < 8,
             'One exact new immutable original-artifact/batch/tree witness')
        batch = self.artifact.batches[self.batch_index]
        tree = parse(self.original_tree_bytes, 131072)
        identity = batch.independent['tree_json_identities'][self.position]
        need(identity == dict(bytes=len(self.original_tree_bytes), sha256=sha(self.original_tree_bytes))
             and tree['context_index'] == CONTEXTS[self.position]
             and tree['target_sha256'] == batch.actual['target_sha256'][self.position],
             'Complete original tree and target occurrence bind all independent record layers')

    @property
    def source(self):
        artifact, position = self.artifact, self.position
        terminal = artifact.terminal
        binding = terminal['source_binding']
        checkpoint, batch = artifact.checkpoints[self.batch_index], artifact.batches[self.batch_index]
        return ProposalSourceBinding(original_audit_sha256=sha(artifact.audit_terminal_bytes),
            original_archive_sha256=artifact.archive_sha256, original_tree_sha256=sha(self.original_tree_bytes),
            generator_checkpoint_sha256=checkpoint.whole_sha256, generator_entry_sha256=binding['entry_sha256'],
            generator_core_snapshot_sha256=CORE_SHA, independent_reader_manifest_sha256=A16_READER_SHA,
            batch_prefix=batch.prefix, context_index=CONTEXTS[position],
            target_sha256=tuple(batch.actual['target_sha256'][position]), artifact_binding_sha256=artifact.identity,
            input_spec_sha256=artifact.original_input_spec_sha256,
            audit_output_manifest_sha256=artifact.audit_manifest_sha256, audit_gate_sha256=sha(artifact.audit_gate_bytes),
            audit_process_record_sha256=artifact.audit_process_record_sha256,
            checkpoint_layout_sha256=checkpoint.layout_sha256, configuration_sha256=artifact.configuration_sha256,
            build_receipt_sha256=artifact.build_receipt_sha256,
            proposal_source_manifest_sha256=binding['producer_manifest_sha256'],
            proposal_protocol_sha256=PROPOSAL_PROTOCOL_SHA, numerical_protocol_sha256=NUMERIC_PROTOCOL_SHA,
            adapter_manifest_sha256=artifact.adapter_manifest_sha256, execution_mode=terminal['mode'])


def bind_proposal_tree(artifact, batch_index, position, raw):
    return ProposalTreeWitness(artifact, batch_index, position, raw)
