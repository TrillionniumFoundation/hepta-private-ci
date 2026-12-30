//! Bounded, immutable source partitions for one fixed action-head objective.
//!
//! A revision removes only registered whole partitions and rebuilds their exact
//! union through `HeadStatisticsV1::merge_exact`. It never subtracts caller-supplied
//! moments, changes a semantic contract, or reanchors a prior. Source bindings
//! are declarations, not authentication or permission. Removing a partition
//! changes this readout dataset only; it does not unlearn encoder or prior state.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::StableId;

use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::HeadStatisticsV1;

pub const MAX_HEAD_STATISTICS_WINDOW_PARTITIONS_V1: usize = 256;

/// Immutable observations plus their host-declared source/provenance identity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadStatisticsPartitionV1 {
    partition_id: StableId,
    source_binding_digest: Digest32,
    statistics: HeadStatisticsV1,
    digest: Digest32,
}

impl HeadStatisticsPartitionV1 {
    pub fn new(
        partition_id: StableId,
        source_binding_digest: Digest32,
        statistics: HeadStatisticsV1,
    ) -> Result<Self, HeadStatisticsWindowErrorV1> {
        if source_binding_digest.is_zero() {
            return Err(HeadStatisticsWindowErrorV1::InvalidSourceBinding);
        }
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.head-statistics.partition.v1\0");
        framed(&mut digest, partition_id.as_str().as_bytes());
        digest.update(source_binding_digest.as_array());
        digest.update(statistics.digest()?.as_array());
        Ok(Self {
            partition_id,
            source_binding_digest,
            statistics,
            digest: digest.finish(),
        })
    }

    pub fn partition_id(&self) -> &StableId {
        &self.partition_id
    }
    pub fn source_binding_digest(&self) -> Digest32 {
        self.source_binding_digest
    }
    pub fn statistics(&self) -> &HeadStatisticsV1 {
        &self.statistics
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

/// Remove exactly this already registered version, never arbitrary moments.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadStatisticsPartitionRemovalV1 {
    pub partition_id: StableId,
    pub expected_partition_digest: Digest32,
}

/// A candidate snapshot; the host owns durable currentness and atomic adoption.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadStatisticsWindowV1 {
    window_id: StableId,
    contract: HeadLearningContractV1,
    maximum_partitions: usize,
    revision: u64,
    parent_digest: Digest32,
    partitions: BTreeMap<StableId, HeadStatisticsPartitionV1>,
    statistics: Option<HeadStatisticsV1>,
    digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadStatisticsWindowErrorV1 {
    InvalidCapacity,
    InvalidSourceBinding,
    EmptyChange,
    StaleWindow,
    UnknownPartition,
    StalePartition,
    DuplicatePartition,
    PartitionCapacity,
    RevisionOverflow,
    Statistics(HeadLearningErrorV1),
}

impl fmt::Display for HeadStatisticsWindowErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for HeadStatisticsWindowErrorV1 {}
impl From<HeadLearningErrorV1> for HeadStatisticsWindowErrorV1 {
    fn from(error: HeadLearningErrorV1) -> Self {
        Self::Statistics(error)
    }
}

impl HeadStatisticsWindowV1 {
    pub fn new(
        window_id: StableId,
        contract: HeadLearningContractV1,
        maximum_partitions: usize,
    ) -> Result<Self, HeadStatisticsWindowErrorV1> {
        if !(1..=MAX_HEAD_STATISTICS_WINDOW_PARTITIONS_V1).contains(&maximum_partitions) {
            return Err(HeadStatisticsWindowErrorV1::InvalidCapacity);
        }
        contract.digest()?;
        let mut value = Self {
            window_id,
            contract,
            maximum_partitions,
            revision: 0,
            parent_digest: Digest32::ZERO,
            partitions: BTreeMap::new(),
            statistics: None,
            digest: Digest32::ZERO,
        };
        value.digest = value.compute_digest()?;
        Ok(value)
    }

    /// Prepare an all-or-nothing revision of this exact snapshot. Removals and
    /// additions form one final union, so rolling replacement may occur at the
    /// existing 65,536-row limit without an over-capacity intermediate union.
    /// All failures leave `self` unchanged. The host must still compare the
    /// parent with its CURRENT pointer atomically when adopting the result.
    /// Re-adding removed data requires fresh host permission; this is no ban list.
    pub fn revise(
        &self,
        expected_window_digest: Digest32,
        removals: &[HeadStatisticsPartitionRemovalV1],
        additions: &[HeadStatisticsPartitionV1],
    ) -> Result<Self, HeadStatisticsWindowErrorV1> {
        use HeadStatisticsWindowErrorV1 as E;
        if expected_window_digest != self.digest {
            return Err(E::StaleWindow);
        }
        if removals.is_empty() && additions.is_empty() {
            return Err(E::EmptyChange);
        }
        if removals.len() > self.maximum_partitions || additions.len() > self.maximum_partitions {
            return Err(E::PartitionCapacity);
        }
        let mut removed = BTreeSet::new();
        for removal in removals {
            if !removed.insert(&removal.partition_id) {
                return Err(E::DuplicatePartition);
            }
            let registered = self
                .partitions
                .get(&removal.partition_id)
                .ok_or(E::UnknownPartition)?;
            if registered.digest != removal.expected_partition_digest {
                return Err(E::StalePartition);
            }
        }
        let mut added = BTreeSet::new();
        for addition in additions {
            if addition.statistics.contract() != &self.contract {
                return Err(E::Statistics(HeadLearningErrorV1::ContractMismatch));
            }
            if !added.insert(&addition.partition_id)
                || (self.partitions.contains_key(&addition.partition_id)
                    && !removed.contains(&addition.partition_id))
            {
                return Err(E::DuplicatePartition);
            }
        }
        if self.partitions.len() - removed.len() + added.len() > self.maximum_partitions {
            return Err(E::PartitionCapacity);
        }
        let revision = self.revision.checked_add(1).ok_or(E::RevisionOverflow)?;
        let mut partitions = self
            .partitions
            .iter()
            .filter(|(id, _)| !removed.contains(id))
            .collect::<BTreeMap<_, _>>();
        for addition in additions {
            partitions.insert(&addition.partition_id, addition);
        }
        let mut statistics: Option<HeadStatisticsV1> = None;
        for partition in partitions.values() {
            statistics = Some(match statistics {
                Some(current) => current.merge_exact(&partition.statistics)?,
                None => partition.statistics.clone(),
            });
        }
        // Clone retained blocks only after the exact union passed its row limit.
        let mut next = Self {
            window_id: self.window_id.clone(),
            contract: self.contract.clone(),
            maximum_partitions: self.maximum_partitions,
            revision,
            parent_digest: self.digest,
            partitions: partitions
                .into_iter()
                .map(|(id, partition)| (id.clone(), partition.clone()))
                .collect(),
            statistics,
            digest: Digest32::ZERO,
        };
        next.digest = next.compute_digest()?;
        Ok(next)
    }

    pub fn window_id(&self) -> &StableId {
        &self.window_id
    }
    pub fn maximum_partitions(&self) -> usize {
        self.maximum_partitions
    }
    pub fn partitions(&self) -> impl ExactSizeIterator<Item = &HeadStatisticsPartitionV1> {
        self.partitions.values()
    }
    pub fn contract(&self) -> &HeadLearningContractV1 {
        &self.contract
    }
    /// Empty windows deliberately have no solver input.
    pub fn statistics(&self) -> Option<&HeadStatisticsV1> {
        self.statistics.as_ref()
    }
    pub fn partition(&self, partition_id: &StableId) -> Option<&HeadStatisticsPartitionV1> {
        self.partitions.get(partition_id)
    }
    pub fn partition_count(&self) -> usize {
        self.partitions.len()
    }
    pub fn revision(&self) -> u64 {
        self.revision
    }
    pub fn parent_digest(&self) -> Digest32 {
        self.parent_digest
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    fn compute_digest(&self) -> Result<Digest32, HeadStatisticsWindowErrorV1> {
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.head-statistics.window.v1\0");
        framed(&mut digest, self.window_id.as_str().as_bytes());
        digest.update(self.contract.digest()?.as_array());
        digest.update(&(self.maximum_partitions as u64).to_be_bytes());
        // The chain distinguishes a later return to the same retained dataset.
        digest.update(&self.revision.to_be_bytes());
        digest.update(self.parent_digest.as_array());
        digest.update(&(self.partitions.len() as u64).to_be_bytes());
        for partition in self.partitions.values() {
            digest.update(partition.digest.as_array());
        }
        match &self.statistics {
            Some(statistics) => {
                digest.update(&[1]);
                digest.update(statistics.digest()?.as_array());
            }
            None => digest.update(&[0]),
        }
        Ok(digest.finish())
    }
}

fn framed(digest: &mut Digest32Builder, bytes: &[u8]) {
    digest.update(&(bytes.len() as u64).to_be_bytes());
    digest.update(bytes);
}

#[cfg(test)]
#[path = "head_statistics_window_tests.rs"]
mod tests;
