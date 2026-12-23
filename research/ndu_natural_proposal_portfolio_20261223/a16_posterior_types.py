"""Immutable public observations and separate private finite-model provenance."""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import struct

import a16_law_types as typed

need,digest,sha,canonical,record=typed.need,typed.digest,typed.sha,typed.canonical,typed.record
Action,ACTIONS=typed.Action,typed.ACTIONS
UNIFORM=(F(1,8),)*8
PROFILE='a16-proposal-eight-context-uniform-terminal-posterior-v1'


@dataclass(frozen=True)
class CohortPrior:
    law_digests: tuple
    weights: tuple
    source_bindings: tuple
    reward_contract_sha256: str

    def __post_init__(self):
        need(type(self.law_digests) is tuple and len(self.law_digests)==8
             and len(set(self.law_digests))==8 and all(digest(v) for v in self.law_digests),
             'Exactly eight distinct source laws in original cohort order')
        need(type(self.weights) is tuple and all(type(v) is F for v in self.weights)
             and self.weights==UNIFORM,'This profile requires exact uniform model prior, not sample counts')
        need(type(self.source_bindings) is tuple and len(self.source_bindings)==8
             and all(type(v) is typed.ProposalSourceBinding for v in self.source_bindings)
             and self.reward_contract_sha256==typed.REWARD_CONTRACT_SHA,'Immutable original cohort/reward identity')
        first=self.source_bindings[0]
        common=('original_audit_sha256','original_archive_sha256','generator_checkpoint_sha256',
                'generator_entry_sha256','generator_core_snapshot_sha256',
                'independent_reader_manifest_sha256','batch_prefix','artifact_binding_sha256',
                'input_spec_sha256','audit_output_manifest_sha256','audit_gate_sha256',
                'audit_process_record_sha256','checkpoint_layout_sha256','configuration_sha256',
                'build_receipt_sha256','proposal_source_manifest_sha256','proposal_protocol_sha256',
                'numerical_protocol_sha256','adapter_manifest_sha256','execution_mode')
        need(all(all(getattr(v,k)==getattr(first,k) for k in common) for v in self.source_bindings),
             'One original batch, audit, archive and model version')
        indices=tuple(range(8,16))
        need(tuple(v.context_index for v in self.source_bindings)==indices,'Full original eight-context order')

    @property
    def identity(self):
        return sha(canonical(dict(profile=PROFILE,cohort_prior=record(self))))


@dataclass(frozen=True)
class PublicHistory:
    root_state_f32: bytes
    root_mask_f32: bytes
    root_public_history_sha256: str
    original_public_history_sha256: str
    visible_emissions: tuple

    def __post_init__(self):
        need(type(self.root_state_f32) is bytes and len(self.root_state_f32)==64
             and type(self.root_mask_f32) is bytes and len(self.root_mask_f32)==16
             and all(math.isfinite(v) for v in struct.unpack('<20f',self.root_state_f32+self.root_mask_f32))
             and digest(self.root_public_history_sha256) and digest(self.original_public_history_sha256)
             and type(self.visible_emissions) is tuple and len(self.visible_emissions) in (0,1)
             and all(type(v) is typed.VisibleEmission for v in self.visible_emissions),
             'Complete root and visible action/emission history; no hidden source field')

    @property
    def visible_key(self):
        # Source labels and the current latent alone cannot select a finer/coarser group.
        return sha(canonical(dict(root_state=record(self.root_state_f32),root_mask=record(self.root_mask_f32),
                                  visible_emissions=record(self.visible_emissions))))


@dataclass(frozen=True)
class PublicDecisionState:
    model_identity: str
    public_state_id: str
    history: PublicHistory
    observation: typed.ActorObservation

    def __post_init__(self):
        need(digest(self.model_identity) and digest(self.public_state_id)
             and type(self.history) is PublicHistory and type(self.observation) is typed.ActorObservation,
             'Immutable actor-visible state and model identity tag')
        need(self.observation.visible_emissions==self.history.visible_emissions
             and self.observation.original_public_history_sha256==self.history.original_public_history_sha256,
             'Actual actor observation agrees with the complete public history')
        need(self.public_state_id==sha(canonical(dict(model_identity=self.model_identity,
             history=record(self.history),observation=record(self.observation)))),
             'Public state identity contains public fields only within a fixed model')


@dataclass(frozen=True)
class ActorInputs:
    history: PublicHistory
    observation: typed.ActorObservation

    def __post_init__(self):
        need(type(self.history) is PublicHistory and type(self.observation) is typed.ActorObservation
             and self.observation.visible_emissions==self.history.visible_emissions
             and self.observation.original_public_history_sha256==self.history.original_public_history_sha256,
             'Actor inputs contain public history only, without cohort or source identity tags')


@dataclass(frozen=True)
class SourceOccurrence:
    law_digest: str
    context_index: int
    occurrence_id: str
    state: typed.OccurrenceState

    def __post_init__(self):
        need(digest(self.law_digest) and type(self.context_index) is int and 0<=self.context_index<16
             and type(self.state) is typed.OccurrenceState and self.occurrence_id==self.state.occurrence_id,
             'Private immutable source occurrence, never an actor feature')

    @property
    def key(self):
        return (self.law_digest,self.occurrence_id)


@dataclass(frozen=True)
class PosteriorMember:
    source: SourceOccurrence
    actor_free_history_mass: F
    conditional_mass: F

    def __post_init__(self):
        need(type(self.source) is SourceOccurrence and self.source.state.terminal_kind is None
             and type(self.actor_free_history_mass) is F and type(self.conditional_mass) is F
             and 0<self.conditional_mass<=1
             and self.actor_free_history_mass==F(1,8 if self.source.state.remaining_refines==2 else 16),
             'Exact physical-history prior mass, with no actor factor')


@dataclass(frozen=True)
class PosteriorDistribution:
    public_state_id: str
    unnormalized_mass: F
    members: tuple

    def __post_init__(self):
        need(digest(self.public_state_id) and type(self.members) is tuple and 1<=len(self.members)<=16
             and all(type(v) is PosteriorMember for v in self.members)
             and len({v.source.key for v in self.members})==len(self.members)
             and type(self.unnormalized_mass) is F and self.unnormalized_mass>0,
             'Complete immutable positive posterior support')
        need(sum(v.actor_free_history_mass for v in self.members)==self.unnormalized_mass
             and sum(v.conditional_mass for v in self.members)==1
             and all(v.conditional_mass==v.actor_free_history_mass/self.unnormalized_mass for v in self.members),
             'Exact Bayesian normalization without rounded masses')


@dataclass(frozen=True)
class ConditionalAtom:
    model_mass: F
    successor_public_state_id: str
    original_atom: typed.JointAtom
    source: SourceOccurrence
    successor_source: SourceOccurrence

    def __post_init__(self):
        need(type(self.model_mass) is F and 0<self.model_mass<=1 and self.model_mass.denominator<=32
             and digest(self.successor_public_state_id) and type(self.original_atom) is typed.JointAtom
             and type(self.source) is SourceOccurrence and type(self.successor_source) is SourceOccurrence
             and self.source.law_digest==self.successor_source.law_digest
             and self.source.context_index==self.successor_source.context_index
             and self.original_atom.successor_id==self.successor_source.occurrence_id,
             'Exact conditional mass and paired original reward/successor/source')


@dataclass(frozen=True)
class PublicConditionalLaw:
    public_state_id: str
    action: Action
    retained_actor_units: int
    atoms: tuple

    def __post_init__(self):
        need(digest(self.public_state_id) and type(self.action) is Action
             and type(self.retained_actor_units) is int and 1<=self.retained_actor_units<=12
             and type(self.atoms) is tuple and 1<=len(self.atoms)<=32
             and all(type(v) is ConditionalAtom for v in self.atoms)
             and sum(v.model_mass for v in self.atoms)==1,
             'All source atoms retain paired rewards, not averaged rewards')

    @property
    def actor_mass(self):
        return F(self.retained_actor_units,16)


@dataclass(frozen=True)
class ProjectedTerminal:
    law_digest: str
    context_index: int
    original_leaf_index: int
    model_mass: F
    mass_units_8192: int
    net_reward_exact: F
    net_reward_q32_raw: int
    original_path: tuple
    output_payload_ids: tuple
    remaining_refines: int

    def __post_init__(self):
        need(digest(self.law_digest) and type(self.context_index) is int and 0<=self.context_index<16
             and type(self.original_leaf_index) is int and 0<=self.original_leaf_index<73
             and type(self.model_mass) is F and type(self.mass_units_8192) is int
             and 0<self.mass_units_8192<=1024 and self.model_mass==F(self.mass_units_8192,8192)
             and type(self.net_reward_exact) is F and type(self.net_reward_q32_raw) is int
             and self.net_reward_q32_raw==round(self.net_reward_exact*(1<<32))
             and type(self.original_path) is tuple and type(self.output_payload_ids) is tuple
             and len(self.output_payload_ids)==4 and all(type(v) is int and 0<=v<76 for v in self.output_payload_ids)
             and type(self.remaining_refines) is int
             and self.remaining_refines in (0,1,2),'Exact private original terminal law projection')
        path=self.original_path
        action=lambda v:type(v) is int and 0<=v<4
        sign=lambda v:type(v) is int and v in (-1,1)
        if self.remaining_refines==2:
            valid=len(path)==1 and type(path[0]) is str and path[0]=='STOP'
        elif self.remaining_refines==1:
            valid=len(path)==3 and action(path[0]) and sign(path[1]) and type(path[2]) is str and path[2]=='STOP'
        else:
            valid=len(path)==4 and action(path[0]) and sign(path[1]) and action(path[2]) and sign(path[3])
        need(valid,'Canonical immutable original path agrees with its remaining budget')


@dataclass(frozen=True)
class FixedActorProjection:
    model_identity: str
    terminals: tuple

    def __post_init__(self):
        need(digest(self.model_identity) and type(self.terminals) is tuple and len(self.terminals)==584
             and all(type(v) is ProjectedTerminal for v in self.terminals)
             and len({(v.law_digest,v.original_leaf_index) for v in self.terminals})==584
             and sum(v.model_mass for v in self.terminals)==1
             and sum(v.mass_units_8192 for v in self.terminals)==8192,
             'All 584 distinct source leaves, not pseudo observations')


@dataclass(frozen=True)
class PosteriorModel:
    cohort: CohortPrior
    source_laws: tuple
    model_identity: str
    decision_states: tuple
    root_distribution: tuple
    posteriors: tuple
    conditional_laws: tuple
    terminal_public_state_id: str
    fixed_actor_projection: FixedActorProjection

    def __post_init__(self):
        need(type(self.cohort) is CohortPrior and type(self.source_laws) is tuple
             and len(self.source_laws)==8 and all(type(v) is typed.ProposalJointLaw for v in self.source_laws)
             and tuple(v.law_digest for v in self.source_laws)==self.cohort.law_digests
             and tuple(v.source for v in self.source_laws)==self.cohort.source_bindings,
             'Cohort identity covers every retained source law')
        need(self.model_identity==sha(canonical(dict(profile=PROFILE,cohort_prior=self.cohort.identity,
             physical_model_scope=self.source_laws[0].model_scope,reward_contract=typed.REWARD_CONTRACT_SHA)))
             and self.terminal_public_state_id==sha(canonical(dict(model=self.model_identity,absorbing_terminal=True))),
             'Model identity includes cohort/prior and terminal reward semantics')
        need(type(self.decision_states) is tuple and 1<=len(self.decision_states)<=72
             and all(type(v) is PublicDecisionState and v.model_identity==self.model_identity for v in self.decision_states),
             'Immutable public decision-state namespace')
        ids={v.public_state_id for v in self.decision_states}
        need(len(ids)==len(self.decision_states) and self.terminal_public_state_id not in ids,
             'Unique decision identities and a distinct absorbing terminal')
        need(type(self.posteriors) is tuple and all(type(v) is PosteriorDistribution for v in self.posteriors)
             and len(self.posteriors)==len(ids) and {v.public_state_id for v in self.posteriors}==ids,
             'Exactly one complete private posterior per public state')
        by_state={v.public_state_id:v for v in self.posteriors}
        members=[m.source.key for p in self.posteriors for m in p.members]
        need(len(members)==len(set(members))==72,'Every original decision occurrence belongs to exactly one public state')
        roots={v.public_state_id for v in self.decision_states if v.observation.remaining_refines==2}
        need(type(self.root_distribution) is tuple and all(type(v) is tuple and len(v)==2
             and v[0] in roots and type(v[1]) is F and v[1]>0 for v in self.root_distribution)
             and len(self.root_distribution)==len(roots) and {v[0] for v in self.root_distribution}==roots
             and sum(v[1] for v in self.root_distribution)==1
             and all(mass==by_state[key].unnormalized_mass for key,mass in self.root_distribution),
             'Initial public-state law retains the original full prior')
        need(type(self.conditional_laws) is tuple and all(type(v) is PublicConditionalLaw for v in self.conditional_laws)
             and len(self.conditional_laws)==5*len(ids)
             and {(v.public_state_id,v.action) for v in self.conditional_laws}=={(key,a) for key in ids for a in ACTIONS}
             and sum(len(v.atoms) for v in self.conditional_laws)==648,
             'All five actions and all 648 original conditional source atoms')
        for key in ids:
            need(sum(v.retained_actor_units for v in self.conditional_laws if v.public_state_id==key)==16,
                 'The original common actor law retains sixteen units')
        for law in self.conditional_laws:
            weights={v.source.key:v.conditional_mass for v in by_state[law.public_state_id].members}
            need({v.source.key for v in law.atoms}==set(weights),'No missing posterior member in any action')
            for atom in law.atoms:
                need(atom.model_mass==weights[atom.source.key]*atom.original_atom.model_mass.fraction()
                     and atom.successor_public_state_id in ids|{self.terminal_public_state_id}
                     and (atom.successor_public_state_id==self.terminal_public_state_id)
                         ==(atom.successor_source.state.terminal_kind is not None),
                     'Each atom preserves its physical mass and paired terminal/nonterminal successor')
        need(type(self.fixed_actor_projection) is FixedActorProjection
             and self.fixed_actor_projection.model_identity==self.model_identity,
             'Fixed actor projection belongs to this complete model')

    def actor_view(self, public_state_id):
        need(digest(public_state_id),'Only a public decision identity can query the actor view')
        rows=[v for v in self.decision_states if v.public_state_id==public_state_id]
        need(len(rows)==1,'Unknown or terminal public state has no actor decision')
        return rows[0]

    def predict(self, public_state_id, action):
        self.actor_view(public_state_id)
        action=Action(action)
        rows=[v for v in self.conditional_laws if v.public_state_id==public_state_id and v.action is action]
        need(len(rows)==1,'Unknown or omitted public conditional action')
        return rows[0]

    def actor_inputs(self, public_state_id):
        state=self.actor_view(public_state_id)
        return ActorInputs(state.history,state.observation)

    def to_private_record(self):
        return dict(schema=PROFILE,model=record(self),law_origin='enumerated_model_mass',
            actor_inputs_type='ActorInputs',public_state_identity_tags_are_actor_features=False,
            posterior_members_are_actor_inputs=False,
            cohort_prior_is_a_model_identity_not_a_new_observation=True,
            empirical_observation_count=None,iid_claimed=False,terminal_continuation='0',
            numerical_Bellman_backup_executed=False,production_Rust_consumer_integrated=False,
            held_out_target_informed_model_is_not_deployed_control=True,authority='DENY_ALL')
