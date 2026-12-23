"""Immutable enumerated model law; deliberately not an empirical sample type."""
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from fractions import Fraction as F
import hashlib
import json
import math
import re
import struct


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def record(value):
    if is_dataclass(value):
        return {item.name:record(getattr(value,item.name)) for item in fields(value)}
    if isinstance(value,Enum):
        return value.value
    if type(value) is F:
        return [str(value.numerator),str(value.denominator)]
    if type(value) is bytes:
        return {'exact_bytes_hex':value.hex()}
    if type(value) is tuple:
        return [record(item) for item in value]
    return value


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode('utf-8')


class Action(str,Enum):
    REFINE_TEXT='refine_text'
    REFINE_IMAGE='refine_image'
    REFINE_AUDIO='refine_audio'
    REFINE_VIDEO='refine_video'
    STOP='stop'


A16_READER_SHA='a16b06ca0ba67cc910f9ecce53900856752560775a28b5c2a59d0fa63b5a1550'
CORE_SHA='cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
PROPOSAL_PROTOCOL_SHA='f4c1106bf1d0f3bd1393c16093bcaf552cd3cc8d454c9ab85d73c639fe6e1de5'
NUMERIC_PROTOCOL_SHA='f1ffb139ea489aafa42a0266be13f43e03b80afd25a1d31906c2d1c29d806136'
BATCH_PREFIXES=tuple('actual/'+name for name in
    ('initial','supervised_08','supervised_32','joint_01','joint_02'))
LAW_PROFILE='a16-proposal-enumerated-joint-law-v1'
ACTIONS=tuple(Action)
MODES=('text','image','audio','video')
FEES=(F(10,64),F(15,64),F(19,64))
REWARD_CONTRACT=dict(schema='natural-terminal-episode-reward-once-v1',modal_order=list(MODES),
    joint_quality='(arithmetic_mean_of_four_qualities + minimum_quality)/2',
    full_terminal_fees=[record(v) for v in FEES],nonterminal_reward='0',
    reward_Q32='nearest-even terminal (joint_quality-full_fee), paid exactly once',
    terminal_continuation='0',hard_budget='at most two refinements; STOP preserves unspent budget',
    eta='1',discount='1',extra_phase_compute_in_fee=False)
REWARD_CONTRACT_SHA=sha(canonical(REWARD_CONTRACT))


@dataclass(frozen=True)
class EnumeratedMass:
    """General positive integer ratio within this single-tree v1 bound (1024).

    Denominators need not be dyadic. This is not a cross-context quotient API.
    """
    units: int
    total_units: int

    def __post_init__(self):
        need(type(self.units) is int and type(self.total_units) is int
             and 0<self.units<=self.total_units<=1024,'Positive exact model mass, not observation count')

    def fraction(self):
        return F(self.units,self.total_units)


@dataclass(frozen=True)
class ProposalSourceBinding:
    original_audit_sha256: str
    original_archive_sha256: str
    original_tree_sha256: str
    generator_checkpoint_sha256: str
    generator_entry_sha256: str
    generator_core_snapshot_sha256: str
    independent_reader_manifest_sha256: str
    batch_prefix: str
    context_index: int
    target_sha256: tuple
    artifact_binding_sha256: str
    input_spec_sha256: str
    audit_output_manifest_sha256: str
    audit_gate_sha256: str
    audit_process_record_sha256: str
    checkpoint_layout_sha256: str
    configuration_sha256: str
    build_receipt_sha256: str
    proposal_source_manifest_sha256: str
    proposal_protocol_sha256: str
    numerical_protocol_sha256: str
    adapter_manifest_sha256: str
    execution_mode: str

    def __post_init__(self):
        names=('original_audit_sha256','original_archive_sha256','original_tree_sha256',
            'generator_checkpoint_sha256','generator_entry_sha256','generator_core_snapshot_sha256',
            'independent_reader_manifest_sha256','artifact_binding_sha256','input_spec_sha256',
            'audit_output_manifest_sha256','audit_gate_sha256','audit_process_record_sha256',
            'checkpoint_layout_sha256','configuration_sha256','build_receipt_sha256',
            'proposal_source_manifest_sha256','proposal_protocol_sha256','numerical_protocol_sha256',
            'adapter_manifest_sha256')
        need(all(digest(getattr(self,name)) for name in names),
             'Complete new artifact, checkpoint, original process and source identities')
        need(self.independent_reader_manifest_sha256==A16_READER_SHA
             and self.generator_core_snapshot_sha256==CORE_SHA
             and self.proposal_protocol_sha256==PROPOSAL_PROTOCOL_SHA
             and self.numerical_protocol_sha256==NUMERIC_PROTOCOL_SHA,
             'Explicit new a16 profile; no old complete audit relabelling')
        need(type(self.context_index) is int and 8<=self.context_index<16
             and type(self.target_sha256) is tuple and len(self.target_sha256)==4
             and all(digest(v) for v in self.target_sha256)
             and type(self.batch_prefix) is str and self.batch_prefix in BATCH_PREFIXES
             and type(self.execution_mode) is str and self.execution_mode in ('qualify-only','capability-train')
             and (self.execution_mode!='qualify-only' or self.batch_prefix=='actual/initial'),
             'Complete new train-only provenance is separate from actor observation')


@dataclass(frozen=True)
class VisibleEmission:
    action: Action
    payload_sha256: str
    payload_bytes: int
    feedback_f64: bytes

    def __post_init__(self):
        need(type(self.action) is Action and self.action in ACTIONS[:4] and digest(self.payload_sha256)
             and type(self.payload_bytes) is int and 0<=self.payload_bytes<=32044
             and type(self.feedback_f64) is bytes and len(self.feedback_f64)==128
             and all(math.isfinite(v) for v in struct.unpack('<16d',self.feedback_f64)),
             'Immutable finite public emitted-content observation')


@dataclass(frozen=True)
class ActorObservation:
    original_public_history_sha256: str
    state_f32: bytes
    mask_f32: bytes
    remaining_refines: int
    visible_emissions: tuple

    def __post_init__(self):
        need(digest(self.original_public_history_sha256) and type(self.state_f32) is bytes
             and len(self.state_f32)==64 and type(self.mask_f32) is bytes and len(self.mask_f32)==16
             and all(math.isfinite(v) for v in struct.unpack('<20f',self.state_f32+self.mask_f32))
             and type(self.remaining_refines) is int and self.remaining_refines in (1,2)
             and type(self.visible_emissions) is tuple and len(self.visible_emissions)==2-self.remaining_refines
             and all(type(v) is VisibleEmission for v in self.visible_emissions),
             'Immutable finite actor observation; no context, target or innovation field')


@dataclass(frozen=True)
class OccurrenceState:
    occurrence_id: str
    remaining_refines: int
    terminal_kind: str | None
    actor_observation: ActorObservation | None
    output_payload_ids: tuple
    visible_emissions: tuple
    original_node_index: int | None
    original_leaf_index: int | None

    def __post_init__(self):
        need(type(self.occurrence_id) is str and 0<len(self.occurrence_id)<=80
             and type(self.remaining_refines) is int and 0<=self.remaining_refines<=2
             and type(self.output_payload_ids) is tuple and len(self.output_payload_ids)==4
             and all(type(i) is int and 0<=i<76 for i in self.output_payload_ids)
             and type(self.visible_emissions) is tuple and len(self.visible_emissions)==2-self.remaining_refines
             and all(type(x) is VisibleEmission for x in self.visible_emissions),'Immutable occurrence/output/history fields')
        if self.terminal_kind is None:
            need(type(self.actor_observation) is ActorObservation and type(self.original_node_index) is int
                 and 0<=self.original_node_index<9 and self.original_leaf_index is None
                 and self.actor_observation.remaining_refines==self.remaining_refines
                 and self.actor_observation.visible_emissions==self.visible_emissions,'Complete nonterminal observation')
        else:
            need(self.terminal_kind in ('stop','budget_exhausted') and self.actor_observation is None
                 and self.original_node_index is None and type(self.original_leaf_index) is int
                 and 0<=self.original_leaf_index<73
                 and ((self.remaining_refines==0)==(self.terminal_kind=='budget_exhausted')),
                 'Terminal occurrence preserves unused budget and has no invented hidden state')


@dataclass(frozen=True)
class JointAtom:
    model_mass: EnumeratedMass
    successor_id: str
    net_reward_exact: F
    net_reward_q32_raw: int
    terminal_quality: F | None
    terminal_full_fee: F | None
    original_leaf_index: int | None
    provenance_innovation: int | None

    def __post_init__(self):
        need(type(self.model_mass) is EnumeratedMass and type(self.successor_id) is str
             and 0<len(self.successor_id)<=80 and type(self.net_reward_exact) is F
             and type(self.net_reward_q32_raw) is int and abs(self.net_reward_q32_raw)<=1 << 32
             and (self.provenance_innovation is None or type(self.provenance_innovation) is int
                  and self.provenance_innovation in (-1,1)), 'Exact immutable paired reward/successor/model mass')
        if self.original_leaf_index is None:
            need(self.terminal_quality is None and self.terminal_full_fee is None
                 and self.net_reward_exact==0 and self.net_reward_q32_raw==0,'Nonterminal reward is zero')
        else:
            need(type(self.original_leaf_index) is int and 0<=self.original_leaf_index<73
                 and type(self.terminal_quality) is F and type(self.terminal_full_fee) is F
                 and self.net_reward_exact==self.terminal_quality-self.terminal_full_fee
                 and self.net_reward_q32_raw==round(self.net_reward_exact*(1 << 32)),
                 'One terminal net fee and exact Q32 rounding')


@dataclass(frozen=True)
class ConditionalActionLaw:
    state_id: str
    action: Action
    retained_actor_mass: EnumeratedMass
    atoms: tuple

    def __post_init__(self):
        need(type(self.state_id) is str and 0<len(self.state_id)<=80 and type(self.action) is Action
             and type(self.retained_actor_mass) is EnumeratedMass and self.retained_actor_mass.total_units==16
             and type(self.atoms) is tuple and len(self.atoms)==(1 if self.action is Action.STOP else 2)
             and all(type(x) is JointAtom for x in self.atoms)
             and tuple(x.provenance_innovation for x in self.atoms)==((None,) if self.action is Action.STOP else (-1,1))
             and sum(x.model_mass.fraction() for x in self.atoms)==1,
             'Complete conditional model kernel, separate from retained actor mass')


@dataclass(frozen=True)
class ProposalJointLaw:
    source: ProposalSourceBinding
    original_tree_bytes: bytes
    root_state_id: str
    states: tuple
    action_laws: tuple

    def __post_init__(self):
        need(type(self.source) is ProposalSourceBinding and type(self.original_tree_bytes) is bytes
             and 0<len(self.original_tree_bytes)<=131072 and type(self.root_state_id) is str
             and 0<len(self.root_state_id)<=80
             and type(self.states) is tuple and len(self.states)==82
             and all(type(x) is OccurrenceState for x in self.states)
             and len({x.occurrence_id for x in self.states})==82
             and type(self.action_laws) is tuple and len(self.action_laws)==45
             and all(type(x) is ConditionalActionLaw for x in self.action_laws)
             and len({(x.state_id,x.action) for x in self.action_laws})==45,
             'Immutable complete 9-node/73-terminal/45-action occurrence law')

    @property
    def model_scope(self):
        source=self.source
        return sha(canonical(dict(checkpoint=source.generator_checkpoint_sha256,
            entry=source.generator_entry_sha256,core=source.generator_core_snapshot_sha256,
            law_profile=LAW_PROFILE,adapter=source.adapter_manifest_sha256,
            proposal_source=source.proposal_source_manifest_sha256,
            numerical_protocol=source.numerical_protocol_sha256)))

    @property
    def law_digest(self):
        return sha(canonical(self.to_record()))

    def to_record(self):
        return dict(schema=LAW_PROFILE,law_origin='enumerated_frozen_generator',
            empirical_observation_count=None,statistical_independence_claimed=False,
            reward_contract_sha256=REWARD_CONTRACT_SHA,source_and_typed_law=record(self),
            actor_visible_state_type='ActorObservation',occurrence_ids_are_actor_inputs=False,
            cross_context_observable_posterior_quotient_constructed=False,
            free_per_occurrence_argmax_is_only_a_relaxation=True,
            production_Rust_consumer_integrated=False,authority='DENY_ALL')

    def state(self, state_id):
        rows=[row for row in self.states if row.occurrence_id==state_id]
        need(len(rows)==1,'Unknown or duplicated state occurrence')
        return rows[0]

    def predict(self, state_id, action):
        action=Action(action)
        state=self.state(state_id)
        need(state.terminal_kind is None,'Terminal states have no eligible actions')
        rows=[row for row in self.action_laws if row.state_id==state_id and row.action==action]
        need(len(rows)==1,'Unknown, missing or duplicated supported state/action')
        return rows[0]


@dataclass(frozen=True)
class FrozenContinuation:
    law_digest: str
    reward_contract_sha256: str
    eta: float
    entries: tuple

    def __post_init__(self):
        need(digest(self.law_digest) and self.reward_contract_sha256==REWARD_CONTRACT_SHA
             and type(self.eta) is float and math.isfinite(self.eta) and self.eta>0,
             'Fixed law, terminal-only reward contract and finite positive eta')
        need(type(self.entries) is tuple and 0<len(self.entries)<=82
             and all(type(row) is tuple and len(row)==2 and type(row[0]) is str
                     and 0<len(row[0])<=80
                     and type(row[1]) is float and math.isfinite(row[1]) for row in self.entries)
             and len({row[0] for row in self.entries})==len(self.entries),
             'Unique bounded finite frozen continuations')

    @property
    def target_digest(self):
        return sha(canonical(dict(law=self.law_digest,reward_contract=self.reward_contract_sha256,
            eta_f64_hex=self.eta.hex(),entries=sorted((key,value.hex()) for key,value in self.entries))))
