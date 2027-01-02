//! Standalone research contract, not a dispatch permit or durable journal.
//! Original CellExecutionCostV1 and its seven-field wire encoding are untouched.

use std::collections::BTreeMap;

pub type Digest = [u8; 32];
pub const MAX_ATTEMPTS: usize = 128;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    MissingIdentity,
    ContextMismatch,
    IntentConflict,
    UnknownIntent,
    ObservationConflict,
    AttemptLimit,
    Arithmetic,
    InvalidRecord,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
#[repr(u8)]
pub enum Phase {
    Decision = 0,
    CommitValidation = 1,
    ColdRecovery = 2,
    Candidate = 3,
}

/// Digests commit to complete original records, not arbitrary selected fields.
/// A recovery episode and a candidate prefix require their original owner to
/// establish completeness. Nonzero digests alone do not establish that fact.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Subject {
    Decision { operation: Digest, snapshot: Digest },
    CommitValidation { proposed_record: Digest, snapshot: Digest },
    ColdRecovery { episode: Digest, source_record: Digest },
    Candidate { original_action: Digest, complete_prefix: Digest, candidate: Digest },
}

impl Subject {
    pub fn phase(&self) -> Phase {
        match self {
            Self::Decision { .. } => Phase::Decision,
            Self::CommitValidation { .. } => Phase::CommitValidation,
            Self::ColdRecovery { .. } => Phase::ColdRecovery,
            Self::Candidate { .. } => Phase::Candidate,
        }
    }

    pub fn commitments(&self) -> [Digest; 3] {
        match *self {
            Self::Decision { operation, snapshot } => [operation, snapshot, [0; 32]],
            Self::CommitValidation { proposed_record, snapshot } => [proposed_record, snapshot, [0; 32]],
            Self::ColdRecovery { episode, source_record } => [episode, source_record, [0; 32]],
            Self::Candidate { original_action, complete_prefix, candidate } => [original_action, complete_prefix, candidate],
        }
    }
}

/// One owner-issued invocation identity. Artifact, request, timing domain and
/// accounting changes do not create another identity for the same key.
/// A genuine later recovery invocation needs a new owner-issued intent; a
/// retry after a missing observation is NOT authorized by this data contract.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LocalAttemptIntentV1 {
    pub scope: Digest,
    pub owner_epoch: Digest,
    pub intent_id: Digest,
    pub subject: Subject,
    pub request: Digest,
    pub artifact: Digest,
    pub numeric_profile: Digest,
    pub accounting_manifest: Digest,
    pub reservation: Digest,
    pub clock_domain: Digest,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct Key {
    pub owner_epoch: Digest,
    pub intent_id: Digest,
    pub phase: Phase,
}

impl LocalAttemptIntentV1 {
    pub fn key(&self) -> Key {
        Key { owner_epoch: self.owner_epoch, intent_id: self.intent_id, phase: self.subject.phase() }
    }

    pub fn validate(&self) -> Result<(), Error> {
        let subject = self.subject.commitments();
        let fields = [self.scope, self.owner_epoch, self.intent_id, self.request,
            self.artifact, self.numeric_profile, self.accounting_manifest,
            self.reservation, self.clock_domain, subject[0], subject[1]];
        if fields.contains(&[0; 32])
            || (self.subject.phase() == Phase::Candidate && subject[2] == [0; 32])
        {
            return Err(Error::MissingIdentity);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Measurement {
    Unknown,
    Measured(u128),
}

/// Wall time is local monotonic duration. CPU time requires an independent
/// meter. Peak bytes mean one attempt's peak live transient allocation, never
/// a sum or a process-global high-water mark. Counts require actual meters.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(usize)]
pub enum Metric {
    WallNanos = 0,
    CpuNanos = 1,
    AttemptPeakBytes = 2,
    NativeCalls = 3,
    RequestBytes = 4,
    ReplyBytes = 5,
}

pub const METRICS: [Metric; 6] = [Metric::WallNanos, Metric::CpuNanos,
    Metric::AttemptPeakBytes, Metric::NativeCalls, Metric::RequestBytes, Metric::ReplyBytes];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum Outcome {
    Returned = 0,
    Rejected = 1,
    Unresolved = 2,
}

/// The complete typed intent is repeated, so observation binding does not
/// rely on a lossy field selection. Evidence identifies the original result,
/// rejection or unresolved-outcome witness; the owner authenticates it.
/// Returned does not imply every cost metric is known. Rejection has no refund.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LocalAttemptObservationV1 {
    pub intent: LocalAttemptIntentV1,
    pub outcome: Outcome,
    pub evidence: Digest,
    pub usage: [Measurement; 6],
}

impl LocalAttemptObservationV1 {
    pub fn validate(&self) -> Result<(), Error> {
        self.intent.validate()?;
        if self.evidence == [0; 32] { return Err(Error::MissingIdentity); }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Record {
    Intent(LocalAttemptIntentV1),
    Observation(LocalAttemptObservationV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Recorded {
    Added,
    Identical,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Entry {
    pub intent: LocalAttemptIntentV1,
    pub observation: Option<LocalAttemptObservationV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Aggregation {
    SumOfAttemptMeasurements,
    LargestAttemptPeak,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Summary {
    pub aggregation: Aggregation,
    pub known: u128,
    pub missing: usize,
    pub attempts: usize,
}

impl Summary {
    /// Unknown or pending is never reported as a complete measured zero.
    pub fn complete(&self) -> Measurement {
        if self.missing == 0 { Measurement::Measured(self.known) } else { Measurement::Unknown }
    }
}

/// Pure, bounded record validation. Persist intent before actual execution and
/// persist the original observation before authority/deadline settlement.
/// This type performs neither persistence, reservation nor execution. Both
/// Recorded outcomes are recording facts only, never permission to dispatch.
/// An unknown observation is sealed; historical repair needs a new versioned
/// adjudication mechanism and must not silently overwrite this evidence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LocalAttemptLedgerV1 {
    scope: Digest,
    owner_epoch: Digest,
    accounting_manifest: Digest,
    entries: BTreeMap<Key, Entry>,
}

impl LocalAttemptLedgerV1 {
    pub fn new(scope: Digest, owner_epoch: Digest, accounting_manifest: Digest) -> Result<Self, Error> {
        if [scope, owner_epoch, accounting_manifest].contains(&[0; 32]) {
            return Err(Error::MissingIdentity);
        }
        Ok(Self { scope, owner_epoch, accounting_manifest, entries: BTreeMap::new() })
    }

    pub fn record(&mut self, record: Record) -> Result<Recorded, Error> {
        let intent = match &record {
            Record::Intent(intent) => intent,
            Record::Observation(observation) => { observation.validate()?; &observation.intent }
        };
        intent.validate()?;
        if (intent.scope, intent.owner_epoch, intent.accounting_manifest)
            != (self.scope, self.owner_epoch, self.accounting_manifest)
        { return Err(Error::ContextMismatch); }
        let key = intent.key();
        match record {
            Record::Intent(intent) => {
                if let Some(entry) = self.entries.get(&key) {
                    return if entry.intent == intent { Ok(Recorded::Identical) } else { Err(Error::IntentConflict) };
                }
                if self.entries.len() == MAX_ATTEMPTS { return Err(Error::AttemptLimit); }
                self.entries.insert(key, Entry { intent, observation: None });
            }
            Record::Observation(observation) => {
                let entry = self.entries.get_mut(&key).ok_or(Error::UnknownIntent)?;
                if entry.intent != observation.intent { return Err(Error::IntentConflict); }
                if let Some(original) = &entry.observation {
                    return if *original == observation { Ok(Recorded::Identical) } else { Err(Error::ObservationConflict) };
                }
                entry.observation = Some(observation);
            }
        }
        Ok(Recorded::Added)
    }

    pub fn entries(&self) -> impl Iterator<Item = &Entry> { self.entries.values() }

    pub fn summary(&self, metric: Metric) -> Result<Summary, Error> {
        let aggregation = if metric == Metric::AttemptPeakBytes {
            Aggregation::LargestAttemptPeak
        } else { Aggregation::SumOfAttemptMeasurements };
        let mut summary = Summary { aggregation, known: 0, missing: 0, attempts: self.entries.len() };
        for entry in self.entries.values() {
            match entry.observation.as_ref().map(|o| o.usage[metric as usize]) {
                None | Some(Measurement::Unknown) => summary.missing += 1,
                Some(Measurement::Measured(value)) => {
                    summary.known = match aggregation {
                        Aggregation::LargestAttemptPeak => summary.known.max(value),
                        Aggregation::SumOfAttemptMeasurements => summary.known.checked_add(value).ok_or(Error::Arithmetic)?,
                    };
                }
            }
        }
        Ok(summary)
    }
}
