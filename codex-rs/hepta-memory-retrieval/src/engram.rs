//! Generation-bound HNMF local engram expansion, recurrent settling and sparse competition.
//!
//! This is a pure deterministic core. It owns no store, encoder, clock, model
//! invocation or effect authority. The supplied snapshot must already be a
//! bounded immutable projection from its owner.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use crate::CandidateUnionEntryV1;
use crate::CandidateUnionV1;
use crate::MAX_GENERATION_BOUND_CANDIDATES;
use crate::MemoryCueV1;
use crate::RecallAbstentionReasonV1;
use crate::RecallDispositionV1;
use crate::RecallErrorV1;
use crate::RecallPacketV1;
use crate::RecallSelectionV1;
use crate::RetrievalChannelCandidateV1;
use crate::RetrievalPolicyV1;
use crate::build_candidate_union;
use crate::generation_bound::admit_entries;
use crate::generation_bound::admitted_distinct_channel_count;
use crate::generation_bound::contradiction_population_count;
use crate::generation_bound::risk_admitted_entries;
use crate::generation_bound::score_admitted_entries;

pub const MAX_ENGRAM_NODES: usize = 4096;
pub const MAX_ENGRAM_SYNAPSES: usize = 32_768;
pub const MAX_ENGRAM_SETTLING_STEPS: u8 = 4;
pub const MAX_ACTIVE_PER_POPULATION: usize = 64;
pub const MAX_ACTIVE_NODES: usize = 7 * MAX_ACTIVE_PER_POPULATION;
pub const MAX_ACTIVATION_PATHS: usize = 64;
pub const MAX_ENGRAM_GRAPH_HOPS: u8 = 2;

const ENGRAM_SNAPSHOT_DOMAIN: &[u8] = b"hepta.engram-snapshot.v1";
const ENGRAM_POLICY_DOMAIN: &[u8] = b"hepta.engram-dynamics-policy.v1";
const ENGRAM_RECALL_DOMAIN: &[u8] = b"hepta.engram-recall.v1";
const ENGRAM_RESOURCE_DOMAIN: &[u8] = b"hepta.engram-resource-receipt.v1";

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum EngramPopulationV1 {
    SensoryTrace,
    EpisodicBinding,
    SemanticConcept,
    ProceduralSkill,
    PredictiveWorld,
    UtilitySalience,
    MetaMemory,
}

impl EngramPopulationV1 {
    const ALL: [Self; 7] = [
        Self::SensoryTrace,
        Self::EpisodicBinding,
        Self::SemanticConcept,
        Self::ProceduralSkill,
        Self::PredictiveWorld,
        Self::UtilitySalience,
        Self::MetaMemory,
    ];
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum SynapseRelationV1 {
    Associative,
    Temporal,
    Causal,
    Procedural,
    Predictive,
    Supports,
    Inhibitory,
    Contradicts,
}

impl SynapseRelationV1 {
    const fn negative(self) -> bool {
        matches!(self, Self::Inhibitory | Self::Contradicts)
    }
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct EngramSupportV1 {
    pub record_id: StableId,
    pub record_revision: Revision,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EngramNodeV1 {
    pub node_id: StableId,
    pub population: EngramPopulationV1,
    pub support: Vec<EngramSupportV1>,
    pub threshold: FixedQ32,
    pub confidence: ProbabilityQ32,
    pub generation_vector_digest: Digest32,
}

impl EngramNodeV1 {
    fn validate(&self, generation_vector_digest: Digest32) -> Result<(), EngramErrorV1> {
        if self.support.len() > MAX_GENERATION_BOUND_CANDIDATES {
            return Err(EngramErrorV1::PolicyBoundExceeded);
        }
        if self.support.is_empty() {
            return Err(EngramErrorV1::EmptySupport(self.node_id.to_string()));
        }
        if !strictly_sorted_unique(&self.support) {
            return Err(EngramErrorV1::NonCanonical("node_support"));
        }
        if self.threshold < FixedQ32::ZERO || self.threshold > FixedQ32::ONE {
            return Err(EngramErrorV1::ScoreOutOfRange("node_threshold"));
        }
        if self.generation_vector_digest.is_zero()
            || self.generation_vector_digest != generation_vector_digest
        {
            return Err(EngramErrorV1::GenerationMismatch);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SynapseV1 {
    pub source_node_id: StableId,
    pub target_node_id: StableId,
    pub relation: SynapseRelationV1,
    pub weight: FixedQ32,
    pub support_digest: Digest32,
    pub generation_vector_digest: Digest32,
}

impl SynapseV1 {
    fn validate(&self, generation_vector_digest: Digest32) -> Result<(), EngramErrorV1> {
        if self.source_node_id == self.target_node_id {
            return Err(EngramErrorV1::SelfSynapse(self.source_node_id.to_string()));
        }
        if self.weight < FixedQ32::from_raw(-FixedQ32::ONE.raw()) || self.weight > FixedQ32::ONE {
            return Err(EngramErrorV1::ScoreOutOfRange("synapse_weight"));
        }
        if self.support_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("synapse_support"));
        }
        if self.generation_vector_digest.is_zero()
            || self.generation_vector_digest != generation_vector_digest
        {
            return Err(EngramErrorV1::GenerationMismatch);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EngramSnapshotV1 {
    pub generation_vector_digest: Digest32,
    pub engram_generation_digest: Digest32,
    pub nodes: Vec<EngramNodeV1>,
    pub synapses: Vec<SynapseV1>,
    pub snapshot_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl EngramSnapshotV1 {
    pub fn new(
        generation_vector_digest: Digest32,
        engram_generation_digest: Digest32,
        mut nodes: Vec<EngramNodeV1>,
        mut synapses: Vec<SynapseV1>,
    ) -> Result<Self, EngramErrorV1> {
        if nodes.len() > MAX_ENGRAM_NODES {
            return Err(EngramErrorV1::NodeLimitExceeded);
        }
        if synapses.len() > MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::SynapseLimitExceeded);
        }
        for node in &nodes {
            node.validate(generation_vector_digest)?;
        }
        nodes.sort_by(|left, right| left.node_id.cmp(&right.node_id));
        synapses.sort_by(|left, right| synapse_key(left).cmp(&synapse_key(right)));
        let mut value = Self {
            generation_vector_digest,
            engram_generation_digest,
            nodes,
            synapses,
            snapshot_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
        };
        value.snapshot_digest = value.compute_snapshot_digest();
        value.validate()?;
        Ok(value)
    }

    pub fn validate(&self) -> Result<(), EngramErrorV1> {
        self.indexed().map(|_| ())
    }

    // Public snapshots can be edited between calls. Only this borrow can use
    // the resolved endpoints. Neither the address nor a caller's digest is a cache key.
    fn indexed(&self) -> Result<IndexedSnapshot<'_>, EngramErrorV1> {
        if self.generation_vector_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_generation_vector"));
        }
        if self.engram_generation_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_generation"));
        }
        if self.nodes.len() > MAX_ENGRAM_NODES {
            return Err(EngramErrorV1::NodeLimitExceeded);
        }
        if self.synapses.len() > MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::SynapseLimitExceeded);
        }
        if self.authority.grants_any() {
            return Err(EngramErrorV1::AuthorityGranted);
        }
        if self
            .nodes
            .windows(2)
            .any(|pair| pair[0].node_id >= pair[1].node_id)
        {
            return Err(EngramErrorV1::NonCanonical("nodes"));
        }
        for node in &self.nodes {
            node.validate(self.generation_vector_digest)?;
        }

        let mut endpoints = Vec::with_capacity(self.synapses.len());
        let mut offsets = vec![0_usize; self.nodes.len() + 1];
        let mut source = 0;
        let mut target = 0;
        for (i, edge) in self.synapses.iter().enumerate() {
            edge.validate(self.generation_vector_digest)?;
            source = self.resolve_endpoint(&edge.source_node_id, source)?;
            target = self.resolve_endpoint(&edge.target_node_id, target + 1)?;
            let key = synapse_key(edge);
            if i > 0 && synapse_key(&self.synapses[i - 1]) >= key {
                // The prefix is strictly sorted. A non-adjacent duplicate must
                // keep the same error priority as the old set-based validator.
                if self.synapses[..i]
                    .binary_search_by(|prior| synapse_key(prior).cmp(&key))
                    .is_ok()
                {
                    return Err(EngramErrorV1::DuplicateSynapse);
                }
                return Err(EngramErrorV1::NonCanonical("synapses"));
            }
            endpoints.push((
                u16::try_from(source).map_err(|_| EngramErrorV1::NodeLimitExceeded)?,
                u16::try_from(target).map_err(|_| EngramErrorV1::NodeLimitExceeded)?,
            ));
            offsets[source + 1] += 1;
        }
        if self.snapshot_digest != self.compute_snapshot_digest() {
            return Err(EngramErrorV1::DigestMismatch("engram_snapshot"));
        }
        for i in 1..offsets.len() {
            offsets[i] += offsets[i - 1];
        }
        Ok(IndexedSnapshot {
            snapshot: self,
            endpoints,
            offsets,
        })
    }

    fn resolve_endpoint(&self, id: &StableId, hint: usize) -> Result<usize, EngramErrorV1> {
        if self.nodes.get(hint).is_some_and(|node| &node.node_id == id) {
            return Ok(hint);
        }
        self.nodes
            .binary_search_by(|node| node.node_id.cmp(id))
            .map_err(|_| EngramErrorV1::MissingSynapseEndpoint)
    }

    #[must_use]
    pub fn compute_snapshot_digest(&self) -> Digest32 {
        let mut state = Digest32Builder::default();
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ENGRAM_SNAPSHOT_DOMAIN);
        push_digest(&mut bytes, self.generation_vector_digest);
        push_digest(&mut bytes, self.engram_generation_digest);
        push_len(&mut bytes, self.nodes.len());
        for node in &self.nodes {
            push_id(&mut bytes, &node.node_id);
            bytes.push(population_code(node.population));
            push_i64(&mut bytes, node.threshold.raw());
            push_u64(&mut bytes, node.confidence.raw());
            push_len(&mut bytes, node.support.len());
            for support in &node.support {
                push_id(&mut bytes, &support.record_id);
                push_u64(&mut bytes, support.record_revision.get());
                if bytes.len() >= 32 * 1024 {
                    state.update(&bytes);
                    bytes.clear();
                }
            }
        }
        push_len(&mut bytes, self.synapses.len());
        for synapse in &self.synapses {
            push_id(&mut bytes, &synapse.source_node_id);
            push_id(&mut bytes, &synapse.target_node_id);
            bytes.push(relation_code(synapse.relation));
            push_i64(&mut bytes, synapse.weight.raw());
            push_digest(&mut bytes, synapse.support_digest);
            if bytes.len() >= 32 * 1024 {
                state.update(&bytes);
                bytes.clear();
            }
        }
        state.update(&bytes);
        state.finish()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EngramDynamicsPolicyV1 {
    pub policy_id: StableId,
    pub maximum_nodes: u32,
    pub maximum_synapses: u32,
    pub maximum_active_per_population: u32,
    pub maximum_active_nodes: u32,
    pub maximum_settling_steps: u8,
    pub maximum_graph_hops: u8,
    pub maximum_activation_paths: u32,
    pub leak: FixedQ32,
    pub lateral_inhibition: FixedQ32,
    pub minimum_activation: FixedQ32,
    pub contradiction_forces_abstention: bool,
}

impl EngramDynamicsPolicyV1 {
    pub fn product_default() -> Result<Self, EngramErrorV1> {
        let value = Self {
            policy_id: StableId::new("policy:hnmf-engram-v1")
                .map_err(|error| EngramErrorV1::InvalidId(error.to_string()))?,
            maximum_nodes: u32::try_from(MAX_ENGRAM_NODES).unwrap_or(u32::MAX),
            maximum_synapses: u32::try_from(MAX_ENGRAM_SYNAPSES).unwrap_or(u32::MAX),
            maximum_active_per_population: u32::try_from(MAX_ACTIVE_PER_POPULATION)
                .unwrap_or(u32::MAX),
            maximum_active_nodes: u32::try_from(MAX_ACTIVE_NODES).unwrap_or(u32::MAX),
            maximum_settling_steps: MAX_ENGRAM_SETTLING_STEPS,
            maximum_graph_hops: MAX_ENGRAM_GRAPH_HOPS,
            maximum_activation_paths: u32::try_from(MAX_ACTIVATION_PATHS).unwrap_or(u32::MAX),
            leak: FixedQ32::from_raw(1_i64 << 30),
            lateral_inhibition: FixedQ32::from_raw(1_i64 << 26),
            minimum_activation: FixedQ32::from_raw(/*raw*/ 1),
            contradiction_forces_abstention: true,
        };
        value.validate()?;
        Ok(value)
    }

    pub fn validate(&self) -> Result<(), EngramErrorV1> {
        let maximum_nodes = usize::try_from(self.maximum_nodes).unwrap_or(usize::MAX);
        let maximum_synapses = usize::try_from(self.maximum_synapses).unwrap_or(usize::MAX);
        let maximum_active_per_population =
            usize::try_from(self.maximum_active_per_population).unwrap_or(usize::MAX);
        let maximum_active_nodes = usize::try_from(self.maximum_active_nodes).unwrap_or(usize::MAX);
        let maximum_activation_paths =
            usize::try_from(self.maximum_activation_paths).unwrap_or(usize::MAX);
        if maximum_nodes == 0 || maximum_nodes > MAX_ENGRAM_NODES {
            return Err(EngramErrorV1::NodeLimitExceeded);
        }
        if maximum_synapses == 0 || maximum_synapses > MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::SynapseLimitExceeded);
        }
        if maximum_active_per_population == 0
            || maximum_active_per_population > MAX_ACTIVE_PER_POPULATION
        {
            return Err(EngramErrorV1::ActivePopulationLimitExceeded);
        }
        if maximum_active_nodes == 0 || maximum_active_nodes > MAX_ACTIVE_NODES {
            return Err(EngramErrorV1::ActiveNodeLimitExceeded);
        }
        if !(1..=MAX_ENGRAM_SETTLING_STEPS).contains(&self.maximum_settling_steps) {
            return Err(EngramErrorV1::SettlingStepLimitExceeded);
        }
        if self.maximum_graph_hops > MAX_ENGRAM_GRAPH_HOPS {
            return Err(EngramErrorV1::GraphHopLimitExceeded);
        }
        if maximum_activation_paths == 0 || maximum_activation_paths > MAX_ACTIVATION_PATHS {
            return Err(EngramErrorV1::ActivationPathLimitExceeded);
        }
        for (name, value) in [
            ("leak", self.leak),
            ("lateral_inhibition", self.lateral_inhibition),
            ("minimum_activation", self.minimum_activation),
        ] {
            if value < FixedQ32::ZERO || value > FixedQ32::ONE {
                return Err(EngramErrorV1::ScoreOutOfRange(name));
            }
        }
        Ok(())
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ENGRAM_POLICY_DOMAIN);
        push_id(&mut bytes, &self.policy_id);
        push_u64(&mut bytes, u64::from(self.maximum_nodes));
        push_u64(&mut bytes, u64::from(self.maximum_synapses));
        push_u64(&mut bytes, u64::from(self.maximum_active_per_population));
        push_u64(&mut bytes, u64::from(self.maximum_active_nodes));
        bytes.push(self.maximum_settling_steps);
        bytes.push(self.maximum_graph_hops);
        push_u64(&mut bytes, u64::from(self.maximum_activation_paths));
        push_i64(&mut bytes, self.leak.raw());
        push_i64(&mut bytes, self.lateral_inhibition.raw());
        push_i64(&mut bytes, self.minimum_activation.raw());
        bytes.push(u8::from(self.contradiction_forces_abstention));
        Digest32::of_bytes(&bytes)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ActiveEngramNodeV1 {
    pub node_id: StableId,
    pub population: EngramPopulationV1,
    pub activation: FixedQ32,
    pub confidence: ProbabilityQ32,
    pub support: Vec<EngramSupportV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EngramActivationPathV1 {
    pub source_node_id: StableId,
    pub target_node_id: StableId,
    pub relation: SynapseRelationV1,
    pub contribution: FixedQ32,
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct EngramContradictionV1 {
    pub left_node_id: StableId,
    pub right_node_id: StableId,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EngramResourceReceiptV1 {
    pub candidate_records: u32,
    pub expanded_nodes: u32,
    pub traversed_synapses: u32,
    pub active_nodes: u32,
    pub settling_steps: u8,
    pub receipt_digest: Digest32,
}

impl EngramResourceReceiptV1 {
    fn compute_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ENGRAM_RESOURCE_DOMAIN);
        push_u64(&mut bytes, u64::from(self.candidate_records));
        push_u64(&mut bytes, u64::from(self.expanded_nodes));
        push_u64(&mut bytes, u64::from(self.traversed_synapses));
        push_u64(&mut bytes, u64::from(self.active_nodes));
        bytes.push(self.settling_steps);
        Digest32::of_bytes(&bytes)
    }

    pub fn validate(&self) -> Result<(), EngramErrorV1> {
        #[cfg(feature = "hia-native")]
        resource_budget::validate(self)?;
        #[cfg(not(feature = "hia-native"))]
        {
            if self.settling_steps == 0 || self.settling_steps > MAX_ENGRAM_SETTLING_STEPS {
                return Err(EngramErrorV1::SettlingStepLimitExceeded);
            }
            let candidate_records =
                usize::try_from(self.candidate_records).map_err(|_| EngramErrorV1::Arithmetic)?;
            let expanded_nodes =
                usize::try_from(self.expanded_nodes).map_err(|_| EngramErrorV1::Arithmetic)?;
            let traversed_synapses =
                usize::try_from(self.traversed_synapses).map_err(|_| EngramErrorV1::Arithmetic)?;
            let active_nodes =
                usize::try_from(self.active_nodes).map_err(|_| EngramErrorV1::Arithmetic)?;
            if candidate_records > MAX_GENERATION_BOUND_CANDIDATES {
                return Err(EngramErrorV1::PolicyBoundExceeded);
            }
            if expanded_nodes > MAX_ENGRAM_NODES {
                return Err(EngramErrorV1::NodeLimitExceeded);
            }
            if active_nodes > MAX_ACTIVE_NODES || active_nodes > expanded_nodes {
                return Err(EngramErrorV1::ActiveNodeLimitExceeded);
            }
            let maximum_traversals = MAX_ENGRAM_SYNAPSES
                .checked_mul(usize::from(self.settling_steps))
                .ok_or(EngramErrorV1::Arithmetic)?;
            if traversed_synapses > maximum_traversals {
                return Err(EngramErrorV1::SynapseLimitExceeded);
            }
        }
        if self.receipt_digest != self.compute_digest() {
            return Err(EngramErrorV1::DigestMismatch("engram_resource"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EngramRecallReceiptV1 {
    pub generation_vector_digest: Digest32,
    pub engram_snapshot_digest: Digest32,
    pub dynamics_policy_digest: Digest32,
    pub active_nodes: Vec<ActiveEngramNodeV1>,
    pub activation_paths: Vec<EngramActivationPathV1>,
    pub contradictions: Vec<EngramContradictionV1>,
    pub selected_support: Vec<EngramSupportV1>,
    pub coverage: ProbabilityQ32,
    pub confidence: ProbabilityQ32,
    pub settling_steps: u8,
    pub resources: EngramResourceReceiptV1,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl EngramRecallReceiptV1 {
    pub fn validate(&self) -> Result<(), EngramErrorV1> {
        self.validate_with_path_comparison(path_compare::before)
    }

    fn validate_with_path_comparison(
        &self,
        before: impl FnMut(
            &EngramActivationPathV1,
            &EngramActivationPathV1,
        ) -> Result<bool, EngramErrorV1>,
    ) -> Result<(), EngramErrorV1> {
        self.validate_with_computations(
            before,
            EngramResourceReceiptV1::validate,
            confidence::probability,
        )
    }

    fn validate_with_computations(
        &self,
        mut before: impl FnMut(
            &EngramActivationPathV1,
            &EngramActivationPathV1,
        ) -> Result<bool, EngramErrorV1>,
        validate_resources: impl FnOnce(&EngramResourceReceiptV1) -> Result<(), EngramErrorV1>,
        confidence: impl FnOnce(&[ActiveEngramNodeV1]) -> Result<ProbabilityQ32, EngramErrorV1>,
    ) -> Result<(), EngramErrorV1> {
        if self.generation_vector_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_generation_vector"));
        }
        if self.engram_snapshot_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_snapshot"));
        }
        if self.dynamics_policy_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_policy"));
        }
        if self.settling_steps == 0 || self.settling_steps > MAX_ENGRAM_SETTLING_STEPS {
            return Err(EngramErrorV1::SettlingStepLimitExceeded);
        }
        if self.active_nodes.len() > MAX_ACTIVE_NODES {
            return Err(EngramErrorV1::ActiveNodeLimitExceeded);
        }
        if self.activation_paths.len() > MAX_ACTIVATION_PATHS {
            return Err(EngramErrorV1::ActivationPathLimitExceeded);
        }
        if self.selected_support.len() > MAX_GENERATION_BOUND_CANDIDATES {
            return Err(EngramErrorV1::PolicyBoundExceeded);
        }
        if self.contradictions.len() > MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::SynapseLimitExceeded);
        }
        let mut active_ids = BTreeSet::new();
        let mut population_counts = BTreeMap::<EngramPopulationV1, usize>::new();
        let mut previous_active: Option<&ActiveEngramNodeV1> = None;
        for node in &self.active_nodes {
            if node.support.len() > MAX_GENERATION_BOUND_CANDIDATES {
                return Err(EngramErrorV1::PolicyBoundExceeded);
            }
            if node.activation <= FixedQ32::ZERO || node.activation > FixedQ32::ONE {
                return Err(EngramErrorV1::ScoreOutOfRange("active_node_activation"));
            }
            if node.support.is_empty() {
                return Err(EngramErrorV1::EmptySupport(node.node_id.to_string()));
            }
            if !strictly_sorted_unique(&node.support) {
                return Err(EngramErrorV1::NonCanonical("active_node_support"));
            }
            if !active_ids.insert(node.node_id.clone()) {
                return Err(EngramErrorV1::DuplicateNode(node.node_id.to_string()));
            }
            let population_count = population_counts.entry(node.population).or_insert(0);
            *population_count = population_count
                .checked_add(1)
                .ok_or(EngramErrorV1::Arithmetic)?;
            if *population_count > MAX_ACTIVE_PER_POPULATION {
                return Err(EngramErrorV1::ActivePopulationLimitExceeded);
            }
            if let Some(left) = previous_active {
                let ordered = left.activation > node.activation
                    || (left.activation == node.activation && left.node_id < node.node_id);
                if !ordered {
                    return Err(EngramErrorV1::NonCanonical("active_nodes"));
                }
            }
            previous_active = Some(node);
        }

        let mut path_keys = BTreeSet::new();
        let mut previous_path: Option<&EngramActivationPathV1> = None;
        for path in &self.activation_paths {
            if path.source_node_id == path.target_node_id
                || !active_ids.contains(&path.source_node_id)
                || !active_ids.contains(&path.target_node_id)
            {
                return Err(EngramErrorV1::MissingSynapseEndpoint);
            }
            if path.contribution == FixedQ32::ZERO || abs_fixed(path.contribution)? > FixedQ32::ONE
            {
                return Err(EngramErrorV1::ScoreOutOfRange(
                    "activation_path_contribution",
                ));
            }
            if path.relation.negative() && path.contribution > FixedQ32::ZERO {
                return Err(EngramErrorV1::NonCanonical("activation_path_sign"));
            }
            if !path_keys.insert((
                path.source_node_id.clone(),
                path.target_node_id.clone(),
                path.relation,
            )) {
                return Err(EngramErrorV1::DuplicateSynapse);
            }
            if let Some(left) = previous_path
                && !before(left, path)?
            {
                return Err(EngramErrorV1::NonCanonical("activation_paths"));
            }
            previous_path = Some(path);
        }

        if !strictly_sorted_unique(&self.selected_support) {
            return Err(EngramErrorV1::NonCanonical("selected_support"));
        }
        if self.selected_support.iter().any(|support| {
            !self
                .active_nodes
                .iter()
                .any(|node| node.support.binary_search(support).is_ok())
        }) {
            return Err(EngramErrorV1::NonCanonical("selected_support"));
        }
        if !strictly_sorted_unique(&self.contradictions) {
            return Err(EngramErrorV1::NonCanonical("contradictions"));
        }
        if self.contradictions.iter().any(|contradiction| {
            contradiction.left_node_id >= contradiction.right_node_id
                || !active_ids.contains(&contradiction.left_node_id)
                || !active_ids.contains(&contradiction.right_node_id)
        }) {
            return Err(EngramErrorV1::NonCanonical("contradictions"));
        }
        if self.authority.grants_any() {
            return Err(EngramErrorV1::AuthorityGranted);
        }
        validate_resources(&self.resources)?;
        if usize::try_from(self.resources.traversed_synapses).unwrap_or(0)
            < self.activation_paths.len().max(self.contradictions.len())
            || self.resources.settling_steps != self.settling_steps
            || usize::try_from(self.resources.active_nodes).unwrap_or(usize::MAX)
                != self.active_nodes.len()
            || usize::try_from(self.resources.expanded_nodes).unwrap_or(0) < self.active_nodes.len()
            || usize::try_from(self.resources.candidate_records).unwrap_or(0)
                < self.selected_support.len()
        {
            return Err(EngramErrorV1::NonCanonical("engram_resources"));
        }
        let expected_coverage = coverage::probability(
            self.selected_support.len(),
            usize::try_from(self.resources.candidate_records)
                .map_err(|_| EngramErrorV1::Arithmetic)?,
        )?;
        if self.coverage != expected_coverage {
            return Err(EngramErrorV1::NonCanonical("engram_coverage"));
        }
        if self.confidence != confidence(&self.active_nodes)? {
            return Err(EngramErrorV1::NonCanonical("engram_confidence"));
        }
        if self.receipt_digest != self.compute_receipt_digest() {
            return Err(EngramErrorV1::DigestMismatch("engram_recall"));
        }
        Ok(())
    }

    #[cfg(any(not(feature = "hia-native"), test))]
    pub(crate) fn support_strength(
        &self,
        record_id: &StableId,
        record_revision: Revision,
    ) -> Option<FixedQ32> {
        self.active_nodes
            .iter()
            .filter(|node| {
                // Callers validate the receipt first, including canonical support order.
                node.support
                    .binary_search_by(|support| {
                        support
                            .record_id
                            .cmp(record_id)
                            .then_with(|| support.record_revision.cmp(&record_revision))
                    })
                    .is_ok()
            })
            .map(|node| node.activation)
            .max()
    }

    #[must_use]
    pub fn compute_receipt_digest(&self) -> Digest32 {
        // Preserve the exact framing. Hash contiguous batches so a receipt
        // with outside supports does not need a second multi-megabyte copy.
        let mut state = Digest32Builder::default();
        let mut flush = |bytes: &mut Vec<u8>| {
            if bytes.len() >= 16 * 1024 {
                state.update(bytes);
                bytes.clear();
            }
        };
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ENGRAM_RECALL_DOMAIN);
        push_digest(&mut bytes, self.generation_vector_digest);
        push_digest(&mut bytes, self.engram_snapshot_digest);
        push_digest(&mut bytes, self.dynamics_policy_digest);
        push_u64(&mut bytes, self.coverage.raw());
        push_u64(&mut bytes, self.confidence.raw());
        bytes.push(self.settling_steps);
        push_digest(&mut bytes, self.resources.receipt_digest);
        push_len(&mut bytes, self.active_nodes.len());
        for node in &self.active_nodes {
            push_id(&mut bytes, &node.node_id);
            bytes.push(population_code(node.population));
            push_i64(&mut bytes, node.activation.raw());
            push_u64(&mut bytes, node.confidence.raw());
            push_len(&mut bytes, node.support.len());
            for support in &node.support {
                push_id(&mut bytes, &support.record_id);
                push_u64(&mut bytes, support.record_revision.get());
                flush(&mut bytes);
            }
        }
        push_len(&mut bytes, self.activation_paths.len());
        for path in &self.activation_paths {
            push_id(&mut bytes, &path.source_node_id);
            push_id(&mut bytes, &path.target_node_id);
            bytes.push(relation_code(path.relation));
            push_i64(&mut bytes, path.contribution.raw());
            flush(&mut bytes);
        }
        push_len(&mut bytes, self.contradictions.len());
        for contradiction in &self.contradictions {
            push_id(&mut bytes, &contradiction.left_node_id);
            push_id(&mut bytes, &contradiction.right_node_id);
            flush(&mut bytes);
        }
        push_len(&mut bytes, self.selected_support.len());
        for support in &self.selected_support {
            push_id(&mut bytes, &support.record_id);
            push_u64(&mut bytes, support.record_revision.get());
            flush(&mut bytes);
        }
        state.update(&bytes);
        state.finish()
    }
}

pub fn settle_engram(
    cue: &MemoryCueV1,
    union: &CandidateUnionV1,
    snapshot: &EngramSnapshotV1,
    policy: &EngramDynamicsPolicyV1,
) -> Result<EngramRecallReceiptV1, EngramErrorV1> {
    #[cfg(feature = "hia-native")]
    {
        settle_engram_with_path_order(cue, union, snapshot, policy, path_order::order_paths)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        settle_engram_with_path_order(cue, union, snapshot, policy, |last_paths| {
            let path_key =
                |&(i, value): &(usize, FixedQ32)| (std::cmp::Reverse(abs_raw(value.raw())), i);
            last_paths.sort_unstable_by_key(path_key);
            Ok(())
        })
    }
}

fn settle_engram_with_path_order(
    cue: &MemoryCueV1,
    union: &CandidateUnionV1,
    snapshot: &EngramSnapshotV1,
    policy: &EngramDynamicsPolicyV1,
    order_paths: impl FnOnce(&mut [(usize, FixedQ32)]) -> Result<(), EngramErrorV1>,
) -> Result<EngramRecallReceiptV1, EngramErrorV1> {
    settle_engram_with_orders(
        cue,
        union,
        snapshot,
        policy,
        |active_nodes| {
            #[cfg(feature = "hia-native")]
            {
                crate::generation_bound::order_admitted_scores(active_nodes, |node| {
                    node.activation.raw()
                })
            }
            #[cfg(not(feature = "hia-native"))]
            {
                active_nodes.sort_by(|left, right| {
                    right
                        .activation
                        .cmp(&left.activation)
                        .then_with(|| left.node_id.cmp(&right.node_id))
                });
                Ok(())
            }
        },
        order_paths,
    )
}

fn settle_engram_with_orders(
    cue: &MemoryCueV1,
    union: &CandidateUnionV1,
    snapshot: &EngramSnapshotV1,
    policy: &EngramDynamicsPolicyV1,
    order_active: impl FnOnce(&mut [ActiveEngramNodeV1]) -> Result<(), RecallErrorV1>,
    order_paths: impl FnOnce(&mut [(usize, FixedQ32)]) -> Result<(), EngramErrorV1>,
) -> Result<EngramRecallReceiptV1, EngramErrorV1> {
    cue.validate().map_err(EngramErrorV1::Recall)?;
    union.validate().map_err(EngramErrorV1::Recall)?;
    let graph = snapshot.indexed()?;
    policy.validate()?;
    if cue.digest() != union.cue_digest {
        return Err(EngramErrorV1::NonCanonical("engram_cue"));
    }
    if cue.snapshot_key.vector_digest != union.generation_vector_digest
        || cue.snapshot_key.vector_digest != snapshot.generation_vector_digest
    {
        return Err(EngramErrorV1::GenerationMismatch);
    }
    if snapshot.nodes.len() > usize::try_from(policy.maximum_nodes).unwrap_or(usize::MAX)
        || snapshot.synapses.len() > usize::try_from(policy.maximum_synapses).unwrap_or(usize::MAX)
    {
        return Err(EngramErrorV1::PolicyBoundExceeded);
    }

    let candidate_scores = union
        .entries
        .iter()
        .map(|entry| {
            (
                EngramSupportV1 {
                    record_id: entry.record.record_id.clone(),
                    record_revision: entry.record.revision,
                },
                entry.weighted_score,
            )
        })
        .collect::<BTreeMap<_, _>>();

    let size = snapshot.nodes.len();
    let mut distance = vec![u8::MAX; size];
    let mut direct = vec![FixedQ32::ZERO; size];
    for (id, node) in snapshot.nodes.iter().enumerate() {
        let mut drive = FixedQ32::ZERO;
        for support in &node.support {
            if let Some(score) = candidate_scores.get(support) {
                // A supported node is a seed even if its total drive is zero.
                distance[id] = 0;
                drive = drive.checked_add(*score).map_err(fixed::error)?;
            }
        }
        direct[id] = drive
            .clamp(FixedQ32::ZERO, FixedQ32::ONE)
            .map_err(fixed::error)?;
    }
    if !distance.contains(&0) {
        return empty_receipt(union, snapshot, policy);
    }
    graph.expand(&mut distance, policy.maximum_graph_hops);
    let expanded = distance
        .iter()
        .enumerate()
        .filter_map(|(id, &d)| (d != u8::MAX).then_some(id))
        .collect::<Vec<_>>();

    // The receipt counts every eligible edge at every step, including
    // inactive sources. Compute this logical count before skipping any work.
    let edges_per_step = graph
        .endpoints
        .iter()
        .zip(&snapshot.synapses)
        .filter(|&(&(source, target), edge)| {
            edge.weight != FixedQ32::ZERO
                && distance[usize::from(source)] != u8::MAX
                && distance[usize::from(target)] != u8::MAX
        })
        .count();
    let traversed_synapses = edges_per_step
        .checked_mul(usize::from(policy.maximum_settling_steps))
        .ok_or(EngramErrorV1::Arithmetic)?;

    let mut activation = vec![FixedQ32::ZERO; size];
    let mut raw = vec![FixedQ32::ZERO; size];
    let mut last_paths = Vec::new();
    for step in 0..policy.maximum_settling_steps {
        for &id in &expanded {
            raw[id] = direct[id]
                .checked_add(
                    activation[id]
                        .checked_mul(policy.leak)
                        .map_err(fixed::error)?,
                )
                .and_then(|value| value.checked_sub(snapshot.nodes[id].threshold))
                .map_err(fixed::error)?;
        }
        // Edges are grouped by source in the validated snapshot. Scattering
        // in this order leaves every target's checked Q32 additions in the
        // original incoming order. No activation is changed mid-step.
        for &source in &expanded {
            if activation[source] <= FixedQ32::ZERO {
                continue;
            }
            for i in graph.outgoing(source) {
                let edge = &snapshot.synapses[i];
                let target = usize::from(graph.endpoints[i].1);
                if edge.weight == FixedQ32::ZERO || distance[target] == u8::MAX {
                    continue;
                }
                let delta = contribution(edge, activation[source])?;
                raw[target] = raw[target].checked_add(delta).map_err(fixed::error)?;
                if step + 1 == policy.maximum_settling_steps && delta != FixedQ32::ZERO {
                    last_paths.push((i, delta));
                }
            }
        }
        for &id in &expanded {
            raw[id] = raw[id]
                .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                .map_err(fixed::error)?;
        }
        sparse_select(&snapshot.nodes, &raw, &mut activation, policy)?;
    }

    let active =
        |id: usize| activation[id] > FixedQ32::ZERO && activation[id] >= policy.minimum_activation;
    let mut active_nodes = expanded
        .iter()
        .copied()
        .filter(|&id| active(id))
        .map(|id| {
            let node = &snapshot.nodes[id];
            ActiveEngramNodeV1 {
                node_id: node.node_id.clone(),
                population: node.population,
                activation: activation[id],
                confidence: node.confidence,
                support: node.support.clone(),
            }
        })
        .collect::<Vec<_>>();
    order_active(&mut active_nodes).map_err(|error| match error {
        RecallErrorV1::NativeBoundary => EngramErrorV1::Recall(error),
        _ => EngramErrorV1::Arithmetic,
    })?;

    // Exactly one contribution per canonical edge. The edge ordinal breaks
    // ties by source, target and relation, without cloning discarded IDs.
    last_paths.retain(|&(i, _)| {
        let (source, target) = graph.endpoints[i];
        active(usize::from(source)) && active(usize::from(target))
    });
    let path_limit = usize::try_from(policy.maximum_activation_paths).unwrap_or(usize::MAX);
    let path_key = |&(i, value): &(usize, FixedQ32)| (std::cmp::Reverse(abs_raw(value.raw())), i);
    if last_paths.len() > path_limit {
        last_paths.select_nth_unstable_by_key(path_limit, path_key);
        last_paths.truncate(path_limit);
    }
    order_paths(&mut last_paths)?;
    let activation_paths = last_paths
        .into_iter()
        .map(|(i, contribution)| {
            let edge = &snapshot.synapses[i];
            EngramActivationPathV1 {
                source_node_id: edge.source_node_id.clone(),
                target_node_id: edge.target_node_id.clone(),
                relation: edge.relation,
                contribution,
            }
        })
        .collect();

    let mut pairs = BTreeSet::new();
    for &source in &expanded {
        if active(source) {
            for i in graph.outgoing(source) {
                let edge = &snapshot.synapses[i];
                let target = usize::from(graph.endpoints[i].1);
                if edge.relation == SynapseRelationV1::Contradicts
                    && edge.weight != FixedQ32::ZERO
                    && active(target)
                {
                    pairs.insert((source.min(target), source.max(target)));
                }
            }
        }
    }
    let contradictions = pairs
        .into_iter()
        .map(|(left, right)| EngramContradictionV1 {
            left_node_id: snapshot.nodes[left].node_id.clone(),
            right_node_id: snapshot.nodes[right].node_id.clone(),
        })
        .collect();

    let selected_support = active_nodes
        .iter()
        .flat_map(|node| node.support.iter())
        .filter(|support| candidate_scores.contains_key(*support))
        .cloned()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    let coverage = coverage::probability(selected_support.len(), candidate_scores.len())?;
    let confidence = confidence::probability(&active_nodes)?;
    let mut resources = EngramResourceReceiptV1 {
        candidate_records: u32::try_from(union.entries.len()).unwrap_or(u32::MAX),
        expanded_nodes: u32::try_from(expanded.len()).unwrap_or(u32::MAX),
        traversed_synapses: u32::try_from(traversed_synapses).unwrap_or(u32::MAX),
        active_nodes: u32::try_from(active_nodes.len()).unwrap_or(u32::MAX),
        settling_steps: policy.maximum_settling_steps,
        receipt_digest: Digest32::ZERO,
    };
    resources.receipt_digest = resources.compute_digest();
    let mut receipt = EngramRecallReceiptV1 {
        generation_vector_digest: snapshot.generation_vector_digest,
        engram_snapshot_digest: snapshot.snapshot_digest,
        dynamics_policy_digest: policy.digest(),
        active_nodes,
        activation_paths,
        contradictions,
        selected_support,
        coverage,
        confidence,
        settling_steps: policy.maximum_settling_steps,
        resources,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = receipt.compute_receipt_digest();
    receipt.validate()?;
    Ok(receipt)
}

pub(crate) fn build_admitted_union(
    full: &CandidateUnionV1,
    admitted: &[&CandidateUnionEntryV1],
) -> Result<CandidateUnionV1, RecallErrorV1> {
    let entries = admitted
        .iter()
        .map(|entry| (*entry).clone())
        .collect::<Vec<_>>();
    let distinct_channels = entries
        .iter()
        .flat_map(|entry| entry.channels.iter().copied())
        .collect::<BTreeSet<_>>()
        .len();
    let mut value = CandidateUnionV1 {
        cue_digest: full.cue_digest,
        policy_digest: full.policy_digest,
        generation_vector_digest: full.generation_vector_digest,
        entries,
        distinct_channels: u32::try_from(distinct_channels).unwrap_or(u32::MAX),
        omitted_by_channel_limits: full.omitted_by_channel_limits,
        union_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    value.union_digest = value.compute_union_digest();
    value.validate()?;
    Ok(value)
}

pub fn recall_with_engram(
    cue: &MemoryCueV1,
    retrieval_policy: &RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    engram_snapshot: &EngramSnapshotV1,
    dynamics_policy: &EngramDynamicsPolicyV1,
) -> Result<RecallPacketV1, EngramErrorV1> {
    recall_with_engram_with(
        cue,
        retrieval_policy,
        candidates,
        engram_snapshot,
        dynamics_policy,
        settle_engram,
        select_engram_candidates,
    )
}

fn recall_with_engram_with(
    cue: &MemoryCueV1,
    retrieval_policy: &RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    engram_snapshot: &EngramSnapshotV1,
    dynamics_policy: &EngramDynamicsPolicyV1,
    settle: impl FnOnce(
        &MemoryCueV1,
        &CandidateUnionV1,
        &EngramSnapshotV1,
        &EngramDynamicsPolicyV1,
    ) -> Result<EngramRecallReceiptV1, EngramErrorV1>,
    select: impl FnOnce(
        &CandidateUnionV1,
        &RetrievalPolicyV1,
        &EngramRecallReceiptV1,
    ) -> Result<(Vec<EngramSupportV1>, Vec<RecallSelectionV1>), RecallErrorV1>,
) -> Result<RecallPacketV1, EngramErrorV1> {
    cue.validate().map_err(EngramErrorV1::Recall)?;
    retrieval_policy.validate().map_err(EngramErrorV1::Recall)?;
    let union =
        build_candidate_union(cue, retrieval_policy, candidates).map_err(EngramErrorV1::Recall)?;
    let (score_admitted, admitted) =
        admit_entries(&union.entries, retrieval_policy).map_err(EngramErrorV1::Recall)?;
    let admitted_union = build_admitted_union(&union, &admitted).map_err(EngramErrorV1::Recall)?;
    let engram = settle(cue, &admitted_union, engram_snapshot, dynamics_policy)?;

    let (_, mut selections) =
        select(&admitted_union, retrieval_policy, &engram).map_err(EngramErrorV1::Recall)?;
    let contradiction_policy = if dynamics_policy.contradiction_forces_abstention {
        EngramContradictionPolicy::ForceAbstention
    } else {
        EngramContradictionPolicy::DeferToRetrieval
    };
    let disposition = engram_disposition_for_admitted(
        &union,
        retrieval_policy,
        &engram,
        &selections,
        contradiction_policy,
        &score_admitted,
        &admitted,
    );
    let omitted_count = if disposition == RecallDispositionV1::Recalled {
        u32::try_from(union.entries.len().saturating_sub(selections.len())).unwrap_or(u32::MAX)
    } else {
        selections.clear();
        0
    };

    let mut packet = RecallPacketV1 {
        cue_digest: union.cue_digest,
        policy_digest: union.policy_digest,
        candidate_union_digest: union.union_digest,
        generation_vector_digest: union.generation_vector_digest,
        disposition,
        selections,
        omitted_count,
        distinct_channels: admitted_union.distinct_channels,
        engram: Some(engram),
        packet_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    packet.packet_digest = packet.compute_packet_digest();
    packet.validate().map_err(EngramErrorV1::Recall)?;
    Ok(packet)
}

#[derive(Clone, Copy)]
pub(crate) enum EngramContradictionPolicy {
    ForceAbstention,
    DeferToRetrieval,
}

// The observation API lacks the dynamics policy. It can accept either
// contradiction posture, but must still enforce every known retrieval gate.
pub(crate) fn engram_disposition(
    union: &CandidateUnionV1,
    retrieval_policy: &RetrievalPolicyV1,
    engram: &EngramRecallReceiptV1,
    selections: &[RecallSelectionV1],
    contradiction_policy: EngramContradictionPolicy,
) -> RecallDispositionV1 {
    let score_admitted = score_admitted_entries(&union.entries, retrieval_policy);
    let admitted = risk_admitted_entries(&score_admitted, retrieval_policy);
    engram_disposition_for_admitted(
        union,
        retrieval_policy,
        engram,
        selections,
        contradiction_policy,
        &score_admitted,
        &admitted,
    )
}

fn engram_disposition_for_admitted(
    union: &CandidateUnionV1,
    retrieval_policy: &RetrievalPolicyV1,
    engram: &EngramRecallReceiptV1,
    selections: &[RecallSelectionV1],
    contradiction_policy: EngramContradictionPolicy,
    score_admitted: &[&CandidateUnionEntryV1],
    admitted: &[&CandidateUnionEntryV1],
) -> RecallDispositionV1 {
    let contradiction =
        !engram.contradictions.is_empty() || contradiction_population_count(admitted) > 0;
    let reason = if union.entries.is_empty() {
        Some(RecallAbstentionReasonV1::NoCandidate)
    } else if score_admitted.is_empty() {
        Some(RecallAbstentionReasonV1::ScoreBelowFloor)
    } else if admitted.is_empty() {
        Some(RecallAbstentionReasonV1::OutOfDistribution)
    } else if engram.selected_support.is_empty() {
        Some(RecallAbstentionReasonV1::NoCandidate)
    } else if admitted_distinct_channel_count(admitted)
        < usize::try_from(retrieval_policy.minimum_distinct_channels).unwrap_or(usize::MAX)
    {
        Some(RecallAbstentionReasonV1::InsufficientChannelCoverage)
    } else if contradiction
        && (retrieval_policy.abstain_on_contradiction
            || matches!(
                contradiction_policy,
                EngramContradictionPolicy::ForceAbstention
            ))
    {
        Some(RecallAbstentionReasonV1::ContradictoryEvidence)
    } else if selections.is_empty() {
        Some(RecallAbstentionReasonV1::ScoreBelowFloor)
    } else {
        None
    };
    match reason {
        Some(reason) => RecallDispositionV1::Abstained(reason),
        None => RecallDispositionV1::Recalled,
    }
}

// Share ranking with assignment verification so a legal but lower-ranked
// replacement cannot be attributed to the deterministic HNMF policy.
pub(crate) fn select_engram_candidates(
    union: &CandidateUnionV1,
    policy: &RetrievalPolicyV1,
    engram: &EngramRecallReceiptV1,
) -> Result<(Vec<EngramSupportV1>, Vec<RecallSelectionV1>), RecallErrorV1> {
    select_engram_candidates_with_order(union, policy, engram, |ranked| {
        // The validated union and both admission filters preserve descending
        // weighted score and complete identity/revision order. Retaining these
        // input positions for equal activation preserves all four original keys.
        #[cfg(feature = "hia-native")]
        {
            crate::generation_bound::order_admitted_scores(ranked, |(_, activation)| {
                activation.raw()
            })
        }
        #[cfg(not(feature = "hia-native"))]
        {
            ranked.sort_by(|(left, left_activation), (right, right_activation)| {
                right_activation
                    .cmp(left_activation)
                    .then_with(|| right.weighted_score.cmp(&left.weighted_score))
                    .then_with(|| left.record.record_id.cmp(&right.record.record_id))
                    .then_with(|| left.record.revision.cmp(&right.record.revision))
            });
            Ok(())
        }
    })
}

fn select_engram_candidates_with_order<'a>(
    union: &'a CandidateUnionV1,
    policy: &RetrievalPolicyV1,
    engram: &EngramRecallReceiptV1,
    order: impl FnOnce(&mut [(&'a CandidateUnionEntryV1, FixedQ32)]) -> Result<(), RecallErrorV1>,
) -> Result<(Vec<EngramSupportV1>, Vec<RecallSelectionV1>), RecallErrorV1> {
    select_engram_candidates_with_support(
        union,
        policy,
        engram,
        |union, engram| {
            #[cfg(feature = "hia-native")]
            {
                support_strength::collect(union, engram)
            }
            #[cfg(not(feature = "hia-native"))]
            {
                Ok(active_support_strength(union, engram))
            }
        },
        order,
    )
}

fn select_engram_candidates_with_support<'a>(
    union: &'a CandidateUnionV1,
    policy: &RetrievalPolicyV1,
    engram: &EngramRecallReceiptV1,
    collect: impl FnOnce(
        &CandidateUnionV1,
        &EngramRecallReceiptV1,
    ) -> Result<BTreeMap<EngramSupportV1, FixedQ32>, RecallErrorV1>,
    order: impl FnOnce(&mut [(&'a CandidateUnionEntryV1, FixedQ32)]) -> Result<(), RecallErrorV1>,
) -> Result<(Vec<EngramSupportV1>, Vec<RecallSelectionV1>), RecallErrorV1> {
    let active_strength = collect(union, engram)?;
    let mut eligible_support = union
        .entries
        .iter()
        .map(support_for_entry)
        .filter(|support| active_strength.contains_key(support))
        .collect::<Vec<_>>();
    eligible_support.sort();
    let mut ranked = union
        .entries
        .iter()
        .filter_map(|entry| {
            let activation = active_strength.get(&support_for_entry(entry)).copied()?;
            (entry.weighted_score >= policy.minimum_total_score).then_some((entry, activation))
        })
        .collect::<Vec<_>>();
    order(&mut ranked)?;
    let selections = ranked
        .into_iter()
        .take(usize::try_from(policy.maximum_results).unwrap_or(0))
        .map(|(entry, _)| RecallSelectionV1 {
            record_id: entry.record.record_id.clone(),
            record_revision: entry.record.revision,
            record_digest: entry.record.record_digest(),
            weighted_score: entry.weighted_score,
            maximum_ood: entry.maximum_ood,
            channels: entry.channels.clone(),
            support_digests: entry.support_digests.clone(),
            contradiction_evidence: entry.contradiction_evidence.clone(),
        })
        .collect();
    Ok((eligible_support, selections))
}

fn empty_receipt(
    union: &CandidateUnionV1,
    snapshot: &EngramSnapshotV1,
    policy: &EngramDynamicsPolicyV1,
) -> Result<EngramRecallReceiptV1, EngramErrorV1> {
    let mut resources = EngramResourceReceiptV1 {
        candidate_records: u32::try_from(union.entries.len()).unwrap_or(u32::MAX),
        expanded_nodes: 0,
        traversed_synapses: 0,
        active_nodes: 0,
        settling_steps: policy.maximum_settling_steps,
        receipt_digest: Digest32::ZERO,
    };
    resources.receipt_digest = resources.compute_digest();
    let mut receipt = EngramRecallReceiptV1 {
        generation_vector_digest: snapshot.generation_vector_digest,
        engram_snapshot_digest: snapshot.snapshot_digest,
        dynamics_policy_digest: policy.digest(),
        active_nodes: Vec::new(),
        activation_paths: Vec::new(),
        contradictions: Vec::new(),
        selected_support: Vec::new(),
        coverage: ProbabilityQ32::ZERO,
        confidence: ProbabilityQ32::ZERO,
        settling_steps: policy.maximum_settling_steps,
        resources,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = receipt.compute_receipt_digest();
    receipt.validate()?;
    Ok(receipt)
}

// Node ordinals are stable because nodes and edges have both been validated
// in canonical order. Every edge stays at its original position, including
// zero-weight edges which are excluded from expansion and resource accounting.
struct IndexedSnapshot<'a> {
    snapshot: &'a EngramSnapshotV1,
    endpoints: Vec<(u16, u16)>,
    offsets: Vec<usize>,
}

impl IndexedSnapshot<'_> {
    fn expand(&self, distance: &mut [u8], hops: u8) {
        if !distance.contains(&u8::MAX) {
            return;
        }
        for hop in 0..hops {
            let mut changed = false;
            for (&(source, target), edge) in self.endpoints.iter().zip(&self.snapshot.synapses) {
                if edge.weight == FixedQ32::ZERO {
                    continue;
                }
                let source = usize::from(source);
                let target = usize::from(target);
                if distance[source] == hop && distance[target] == u8::MAX {
                    distance[target] = hop + 1;
                    changed = true;
                }
                if matches!(
                    edge.relation,
                    SynapseRelationV1::Associative | SynapseRelationV1::Contradicts
                ) && distance[target] == hop
                    && distance[source] == u8::MAX
                {
                    distance[source] = hop + 1;
                    changed = true;
                }
            }
            if !changed {
                break;
            }
        }
    }

    fn outgoing(&self, source: usize) -> std::ops::Range<usize> {
        self.offsets[source]..self.offsets[source + 1]
    }
}

fn contribution(edge: &SynapseV1, source: FixedQ32) -> Result<FixedQ32, EngramErrorV1> {
    let magnitude = source
        .checked_mul(abs_fixed(edge.weight)?)
        .map_err(fixed::error)?;
    if edge.relation.negative() || edge.weight < FixedQ32::ZERO {
        FixedQ32::ZERO.checked_sub(magnitude).map_err(fixed::error)
    } else {
        Ok(magnitude)
    }
}

fn sparse_select(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    activation: &mut [FixedQ32],
    policy: &EngramDynamicsPolicyV1,
) -> Result<(), EngramErrorV1> {
    #[cfg(feature = "hia-native")]
    {
        sparse_select_with_orders(
            nodes,
            raw,
            activation,
            policy,
            sparse_order::order_ranked,
            sparse_order::order_ranked,
        )
    }
    #[cfg(not(feature = "hia-native"))]
    {
        sparse_select_with(nodes, raw, activation, policy, |ranked| {
            ranked.sort_unstable();
            Ok(())
        })
    }
}

#[cfg(any(not(feature = "hia-native"), test))]
fn sparse_select_with(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    activation: &mut [FixedQ32],
    policy: &EngramDynamicsPolicyV1,
    order: impl FnOnce(&mut [(std::cmp::Reverse<FixedQ32>, usize)]) -> Result<(), EngramErrorV1>,
) -> Result<(), EngramErrorV1> {
    sparse_select_with_orders(
        nodes,
        raw,
        activation,
        policy,
        |group| {
            group.sort_unstable();
            Ok(())
        },
        order,
    )
}

fn sparse_select_with_orders(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    activation: &mut [FixedQ32],
    policy: &EngramDynamicsPolicyV1,
    order_group: impl FnMut(&mut [(std::cmp::Reverse<FixedQ32>, usize)]) -> Result<(), EngramErrorV1>,
    order: impl FnOnce(&mut [(std::cmp::Reverse<FixedQ32>, usize)]) -> Result<(), EngramErrorV1>,
) -> Result<(), EngramErrorV1> {
    sparse_select_with_inhibition(
        nodes,
        raw,
        activation,
        policy,
        order_group,
        order,
        fixed::inhibit,
    )
}

fn sparse_select_with_inhibition(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    activation: &mut [FixedQ32],
    policy: &EngramDynamicsPolicyV1,
    mut order_group: impl FnMut(
        &mut [(std::cmp::Reverse<FixedQ32>, usize)],
    ) -> Result<(), EngramErrorV1>,
    order: impl FnOnce(&mut [(std::cmp::Reverse<FixedQ32>, usize)]) -> Result<(), EngramErrorV1>,
    mut inhibit: impl FnMut(FixedQ32, FixedQ32) -> Result<FixedQ32, EngramErrorV1>,
) -> Result<(), EngramErrorV1> {
    use std::cmp::Reverse;

    let mut groups = EngramPopulationV1::ALL.map(|_| Vec::new());
    for (id, (node, value)) in nodes.iter().zip(raw).enumerate() {
        if *value > FixedQ32::ZERO {
            let population = usize::from(population_code(node.population));
            groups[population].push((Reverse(*value), id));
        }
    }
    let maximum = usize::try_from(policy.maximum_active_per_population).unwrap_or(usize::MAX);
    let mut ranked = Vec::new();
    for mut group in groups {
        // The node ordinal breaks ties exactly as StableId did. Partition
        // before sorting to keep work bounded by the population cutoff.
        if group.len() > maximum {
            group.select_nth_unstable(maximum);
            group.truncate(maximum);
        }
        order_group(&mut group)?;
        for (rank, (Reverse(value), id)) in group.into_iter().enumerate() {
            let inhibition = rank_inhibition::for_rank(policy.lateral_inhibition, rank)?;
            let inhibited = inhibit(value, inhibition)?;
            ranked.push((Reverse(inhibited), id));
        }
    }
    order(&mut ranked)?;
    ranked.truncate(usize::try_from(policy.maximum_active_nodes).unwrap_or(usize::MAX));
    activation.fill(FixedQ32::ZERO);
    for (Reverse(value), id) in ranked {
        activation[id] = value;
    }
    Ok(())
}

#[cfg(any(not(feature = "hia-native"), test))]
fn active_support_strength(
    union: &CandidateUnionV1,
    engram: &EngramRecallReceiptV1,
) -> BTreeMap<EngramSupportV1, FixedQ32> {
    // Ranking needs only the current cut. Keep this working set at the
    // candidate ceiling instead of cloning all active nodes' outside supports.
    let mut values = union
        .entries
        .iter()
        .map(|entry| (support_for_entry(entry), FixedQ32::ZERO))
        .collect::<BTreeMap<_, _>>();
    for node in &engram.active_nodes {
        // Probe the smaller side, so a large union with sparse node support
        // does not require visiting every candidate for every active node.
        if node.support.len() < values.len() {
            for support in &node.support {
                if let Some(current) = values.get_mut(support) {
                    *current = (*current).max(node.activation);
                }
            }
        } else {
            for (support, current) in &mut values {
                if node.support.binary_search(support).is_ok() {
                    *current = (*current).max(node.activation);
                }
            }
        }
    }
    // Validated active nodes are strictly positive, so zero means unsupported.
    values.retain(|_, activation| *activation > FixedQ32::ZERO);
    values
}

#[cfg(any(not(feature = "hia-native"), test))]
fn active_confidence(active_nodes: &[ActiveEngramNodeV1]) -> Result<ProbabilityQ32, EngramErrorV1> {
    if active_nodes.is_empty() {
        return Ok(ProbabilityQ32::ZERO);
    }
    let mut activation_total = 0_u128;
    let mut weighted_confidence = 0_u128;
    for node in active_nodes {
        let activation =
            u128::try_from(node.activation.raw()).map_err(|_| EngramErrorV1::Arithmetic)?;
        activation_total = activation_total
            .checked_add(activation)
            .ok_or(EngramErrorV1::Arithmetic)?;
        weighted_confidence = weighted_confidence
            .checked_add(
                activation
                    .checked_mul(u128::from(node.confidence.raw()))
                    .ok_or(EngramErrorV1::Arithmetic)?,
            )
            .ok_or(EngramErrorV1::Arithmetic)?;
    }
    if activation_total == 0 {
        return Err(EngramErrorV1::Arithmetic);
    }
    let raw = weighted_confidence / activation_total;
    ProbabilityQ32::from_raw(u64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?)
        .map_err(fixed::error)
}

#[cfg(any(not(feature = "hia-native"), test))]
fn ratio_probability(
    numerator: usize,
    denominator: usize,
) -> Result<ProbabilityQ32, EngramErrorV1> {
    if denominator == 0 {
        return Ok(ProbabilityQ32::ZERO);
    }
    let numerator = u128::try_from(numerator).map_err(|_| EngramErrorV1::Arithmetic)?;
    let denominator = u128::try_from(denominator).map_err(|_| EngramErrorV1::Arithmetic)?;
    let raw = numerator
        .checked_mul(u128::from(ProbabilityQ32::ONE.raw()))
        .ok_or(EngramErrorV1::Arithmetic)?
        / denominator;
    ProbabilityQ32::from_raw(u64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?)
        .map_err(fixed::error)
}

fn support_for_entry(entry: &CandidateUnionEntryV1) -> EngramSupportV1 {
    EngramSupportV1 {
        record_id: entry.record.record_id.clone(),
        record_revision: entry.record.revision,
    }
}

fn abs_fixed(value: FixedQ32) -> Result<FixedQ32, EngramErrorV1> {
    if value.raw() == i64::MIN {
        return Err(EngramErrorV1::Arithmetic);
    }
    if value >= FixedQ32::ZERO {
        return Ok(value);
    }
    FixedQ32::ZERO.checked_sub(value).map_err(fixed::error)
}

fn scalar_mul(value: FixedQ32, scalar: usize) -> Result<FixedQ32, EngramErrorV1> {
    let raw = i128::from(value.raw())
        .checked_mul(i128::try_from(scalar).map_err(|_| EngramErrorV1::Arithmetic)?)
        .ok_or(EngramErrorV1::Arithmetic)?;
    Ok(FixedQ32::from_raw(
        i64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?,
    ))
}

fn abs_raw(value: i64) -> u64 {
    value.unsigned_abs()
}

#[cfg(any(not(feature = "hia-native"), test))]
fn activation_path_before(left: &EngramActivationPathV1, right: &EngramActivationPathV1) -> bool {
    let left_magnitude = abs_raw(left.contribution.raw());
    let right_magnitude = abs_raw(right.contribution.raw());
    left_magnitude > right_magnitude
        || (left_magnitude == right_magnitude
            && (left.source_node_id < right.source_node_id
                || (left.source_node_id == right.source_node_id
                    && (left.target_node_id < right.target_node_id
                        || (left.target_node_id == right.target_node_id
                            && left.relation < right.relation)))))
}

fn synapse_key(synapse: &SynapseV1) -> (&StableId, &StableId, SynapseRelationV1) {
    (
        &synapse.source_node_id,
        &synapse.target_node_id,
        synapse.relation,
    )
}

fn strictly_sorted_unique<T: Ord>(values: &[T]) -> bool {
    values.windows(2).all(|pair| pair[0] < pair[1])
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum EngramErrorV1 {
    Recall(RecallErrorV1),
    InvalidId(String),
    EmptyDigest(&'static str),
    EmptySupport(String),
    DuplicateNode(String),
    DuplicateSynapse,
    SelfSynapse(String),
    MissingSynapseEndpoint,
    MissingNode,
    GenerationMismatch,
    NonCanonical(&'static str),
    ScoreOutOfRange(&'static str),
    NodeLimitExceeded,
    SynapseLimitExceeded,
    ActivePopulationLimitExceeded,
    ActiveNodeLimitExceeded,
    SettlingStepLimitExceeded,
    GraphHopLimitExceeded,
    ActivationPathLimitExceeded,
    PolicyBoundExceeded,
    AuthorityGranted,
    DigestMismatch(&'static str),
    Arithmetic,
}

impl fmt::Display for EngramErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for EngramErrorV1 {}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    push_len(bytes, raw.len());
    bytes.extend_from_slice(raw);
}

fn push_digest(bytes: &mut Vec<u8>, value: Digest32) {
    bytes.extend_from_slice(value.as_array());
}

fn push_len(bytes: &mut Vec<u8>, value: usize) {
    push_u64(bytes, u64::try_from(value).unwrap_or(u64::MAX));
}

fn push_u64(bytes: &mut Vec<u8>, value: u64) {
    bytes.extend_from_slice(&value.to_be_bytes());
}

fn push_i64(bytes: &mut Vec<u8>, value: i64) {
    bytes.extend_from_slice(&value.to_be_bytes());
}

const fn population_code(value: EngramPopulationV1) -> u8 {
    match value {
        EngramPopulationV1::SensoryTrace => 0,
        EngramPopulationV1::EpisodicBinding => 1,
        EngramPopulationV1::SemanticConcept => 2,
        EngramPopulationV1::ProceduralSkill => 3,
        EngramPopulationV1::PredictiveWorld => 4,
        EngramPopulationV1::UtilitySalience => 5,
        EngramPopulationV1::MetaMemory => 6,
    }
}

const fn relation_code(value: SynapseRelationV1) -> u8 {
    match value {
        SynapseRelationV1::Associative => 0,
        SynapseRelationV1::Temporal => 1,
        SynapseRelationV1::Causal => 2,
        SynapseRelationV1::Procedural => 3,
        SynapseRelationV1::Predictive => 4,
        SynapseRelationV1::Supports => 5,
        SynapseRelationV1::Inhibitory => 6,
        SynapseRelationV1::Contradicts => 7,
    }
}

#[path = "engram_coverage.rs"]
mod coverage;

#[path = "engram_confidence.rs"]
mod confidence;

#[path = "engram_rank_inhibition.rs"]
mod rank_inhibition;

#[path = "engram_fixed.rs"]
mod fixed;

#[cfg(any(feature = "hia-native", test))]
#[path = "engram_sparse_order.rs"]
mod sparse_order;

#[cfg(any(feature = "hia-native", test))]
#[path = "engram_path_order.rs"]
mod path_order;

#[cfg(any(feature = "hia-native", test))]
#[path = "engram_resource_budget.rs"]
mod resource_budget;

#[cfg(test)]
#[path = "engram_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "engram_order_tests.rs"]
mod order_tests;

#[path = "engram_path_compare.rs"]
mod path_compare;

#[cfg(any(feature = "hia-native", test))]
#[path = "engram_support_strength.rs"]
mod support_strength;
