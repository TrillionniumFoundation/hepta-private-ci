//! Bounded, immutable source membership for one frozen learning contract.
//!
//! Withdrawal rebuilds exact moments from retained contributions. It never accepts
//! caller-provided negative moments or reuses a fitted inverse/parameter state.
//! Source manifests and withdrawal events are declarations whose authentication,
//! persistent currentness and publication remain responsibilities of their owners.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::HeadStatisticsV1;
use crate::head_learning_contract::MAX_ROWS;

pub const MAX_HEAD_LEARNING_LEDGER_SOURCES_V1: usize = 256;

#[derive(Clone, Debug, Eq, PartialEq)]
struct Contribution {
    manifest_digest: Digest32,
    statistics: HeadStatisticsV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct Withdrawal {
    manifest_digest: Digest32,
    statistics_digest: Digest32,
    event_digest: Digest32,
    sample_count: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadLearningLedgerErrorV1 {
    InvalidSourceLimit,
    InvalidIdentity,
    StaleSnapshot,
    SourceAlreadyPresent,
    SourceWithdrawn,
    UnknownSource,
    DuplicateSample,
    Capacity,
    Statistics(HeadLearningErrorV1),
}

impl fmt::Display for HeadLearningLedgerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HeadLearningLedgerErrorV1 {}

impl From<HeadLearningErrorV1> for HeadLearningLedgerErrorV1 {
    fn from(error: HeadLearningErrorV1) -> Self {
        Self::Statistics(error)
    }
}

/// A numerical training epoch with bounded lifetime identities.
///
/// Active and withdrawn sources together count toward the configured source cap.
/// All previously admitted sample IDs, including withdrawn IDs, count toward the
/// 65,536-sample cap and cannot be reintroduced under another source name. A new
/// externally admitted epoch is required to change the contract or these caps.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadLearningLedgerV1 {
    contract: HeadLearningContractV1,
    maximum_sources: usize,
    active: BTreeMap<Digest32, Contribution>,
    withdrawn: BTreeMap<Digest32, Withdrawal>,
    seen_samples: BTreeSet<Digest32>,
    statistics: Option<HeadStatisticsV1>,
}

impl HeadLearningLedgerV1 {
    pub fn new(
        contract: HeadLearningContractV1,
        maximum_sources: usize,
    ) -> Result<Self, HeadLearningLedgerErrorV1> {
        contract.digest()?;
        if !(1..=MAX_HEAD_LEARNING_LEDGER_SOURCES_V1).contains(&maximum_sources) {
            return Err(HeadLearningLedgerErrorV1::InvalidSourceLimit);
        }
        Ok(Self {
            contract,
            maximum_sources,
            active: BTreeMap::new(),
            withdrawn: BTreeMap::new(),
            seen_samples: BTreeSet::new(),
            statistics: None,
        })
    }

    pub fn contract(&self) -> &HeadLearningContractV1 {
        &self.contract
    }

    /// `None` means no retained observations, not a newly learned prior-only head.
    pub fn statistics(&self) -> Option<&HeadStatisticsV1> {
        self.statistics.as_ref()
    }

    pub fn active_source_count(&self) -> usize {
        self.active.len()
    }

    pub fn withdrawn_source_count(&self) -> usize {
        self.withdrawn.len()
    }

    pub fn lifetime_sample_count(&self) -> usize {
        self.seen_samples.len()
    }

    /// Canonical content identity, independent of source insertion order.
    /// This is neither a persistent frontier nor source authorization.
    pub fn digest(&self) -> Result<Digest32, HeadLearningLedgerErrorV1> {
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.head-learning-ledger.v1\0");
        digest.update(self.contract.digest()?.as_array());
        digest.update(&(self.maximum_sources as u64).to_be_bytes());
        digest.update(&(self.active.len() as u64).to_be_bytes());
        for (source, contribution) in &self.active {
            digest.update(source.as_array());
            digest.update(contribution.manifest_digest.as_array());
            digest.update(contribution.statistics.digest()?.as_array());
        }
        digest.update(&(self.withdrawn.len() as u64).to_be_bytes());
        for (source, withdrawal) in &self.withdrawn {
            digest.update(source.as_array());
            digest.update(withdrawal.manifest_digest.as_array());
            digest.update(withdrawal.statistics_digest.as_array());
            digest.update(withdrawal.event_digest.as_array());
            digest.update(&(withdrawal.sample_count as u64).to_be_bytes());
        }
        digest.update(&(self.seen_samples.len() as u64).to_be_bytes());
        for sample in &self.seen_samples {
            digest.update(sample.as_array());
        }
        Ok(digest.finish())
    }

    /// Recheck a fit's input snapshot against the current owner-selected ledger.
    /// The owner must supply its current state under its own concurrency control.
    pub fn require_current(
        &self,
        expected_snapshot: Digest32,
    ) -> Result<(), HeadLearningLedgerErrorV1> {
        if self.digest()? != expected_snapshot {
            return Err(HeadLearningLedgerErrorV1::StaleSnapshot);
        }
        Ok(())
    }

    /// Propose an exact append. Errors leave the original ledger unchanged.
    pub fn append(
        &self,
        expected_snapshot: Digest32,
        source_id: Digest32,
        source_manifest_digest: Digest32,
        statistics: HeadStatisticsV1,
    ) -> Result<Self, HeadLearningLedgerErrorV1> {
        use HeadLearningLedgerErrorV1 as E;
        self.require_current(expected_snapshot)?;
        if source_id.is_zero() || source_manifest_digest.is_zero() {
            return Err(E::InvalidIdentity);
        }
        if self.withdrawn.contains_key(&source_id) {
            return Err(E::SourceWithdrawn);
        }
        if self.active.contains_key(&source_id) {
            return Err(E::SourceAlreadyPresent);
        }
        if statistics.contract() != &self.contract {
            return Err(E::Statistics(HeadLearningErrorV1::ContractMismatch));
        }
        if !self.seen_samples.is_disjoint(statistics.sample_ids()) {
            return Err(E::DuplicateSample);
        }
        if self.active.len() + self.withdrawn.len() >= self.maximum_sources
            || self.seen_samples.len() + statistics.sample_count() > MAX_ROWS
        {
            return Err(E::Capacity);
        }
        let aggregate = match &self.statistics {
            Some(current) => current.merge_exact(&statistics)?,
            None => statistics.clone(),
        };
        let mut next = self.clone();
        next.seen_samples.extend(statistics.sample_ids());
        next.active.insert(
            source_id,
            Contribution {
                manifest_digest: source_manifest_digest,
                statistics,
            },
        );
        next.statistics = Some(aggregate);
        Ok(next)
    }

    /// Remove one retained source, rebuild from the remaining exact contributions
    /// and retain its identity/event tombstone. A fitted head must be recomputed
    /// with an independently valid prior; this operation does not unlearn a prior
    /// or encoder that itself depended on the withdrawn source.
    pub fn withdraw(
        &self,
        expected_snapshot: Digest32,
        source_id: Digest32,
        withdrawal_event_digest: Digest32,
    ) -> Result<Self, HeadLearningLedgerErrorV1> {
        use HeadLearningLedgerErrorV1 as E;
        self.require_current(expected_snapshot)?;
        if source_id.is_zero() || withdrawal_event_digest.is_zero() {
            return Err(E::InvalidIdentity);
        }
        if self.withdrawn.contains_key(&source_id) {
            return Err(E::SourceWithdrawn);
        }
        if !self.active.contains_key(&source_id) {
            return Err(E::UnknownSource);
        }
        let mut next = self.clone();
        let removed = next.active.remove(&source_id).ok_or(E::UnknownSource)?;
        next.withdrawn.insert(
            source_id,
            Withdrawal {
                manifest_digest: removed.manifest_digest,
                statistics_digest: removed.statistics.digest()?,
                event_digest: withdrawal_event_digest,
                sample_count: removed.statistics.sample_count(),
            },
        );
        let mut aggregate: Option<HeadStatisticsV1> = None;
        for contribution in next.active.values() {
            aggregate = Some(match aggregate {
                Some(current) => current.merge_exact(&contribution.statistics)?,
                None => contribution.statistics.clone(),
            });
        }
        next.statistics = aggregate;
        Ok(next)
    }
}

#[cfg(test)]
#[path = "head_learning_ledger_tests.rs"]
mod tests;
