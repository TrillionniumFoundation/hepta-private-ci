//! Versioned historical claims. Framing integrity is not an owner signature.
use super::super::RetrievalDatasetLineageReceiptV1;
use super::super::RetrievalDatasetRecordV1;
use super::super::RetrievalDatasetSourceV1;
use super::HistoricalRetrievalDatasetLineageV1;
use super::MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1;
use super::StoredRelation;
use crate::DatasetSnapshotReceiptV3;
use crate::DatasetSnapshotV2;
use crate::LedgerAnchor;
use crate::LedgerWitnessFrontier;
use crate::ProductionLedgerError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

#[path = "retrieval_dataset_history_wire_bound.rs"]
mod bound;
use bound::Bounded;
#[path = "retrieval_dataset_history_wire_claims.rs"]
mod claims;
use claims::Evidence;
use claims::Outcome;
use claims::Principal;
use claims::id;

const DOMAIN: &[u8] = b"hepta.learning-ledger.retrieval-dataset-history.v1\0";
fn invalid(message: &'static str) -> ProductionLedgerError {
    ProductionLedgerError::Binding(message)
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Envelope {
    schema_version: u32,
    receipt: Receipt,
    evaluator: Evidence,
    relations: Bounded<Relation, 4096>,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Receipt {
    dataset: Dataset,
    learning_binding: [u8; 32],
    retrieval_binding: [u8; 32],
    learning_witness: Witness,
    retrieval_witness: Witness,
    evaluator_evidence_digest: [u8; 32],
    sources: Bounded<Source, 4096>,
    lineage_digest: [u8; 32],
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Dataset {
    snapshot_id: String,
    ledger_head_digest: [u8; 32],
    objective_digest: [u8; 32],
    eligible_frontier: u64,
    outcome_watermark: u64,
    source_record_digests: Bounded<[u8; 32], 8192>,
    pending_outcomes: u32,
    censored_outcomes: u32,
    dataset_digest: [u8; 32],
    authority: u8,
    producer: Principal,
    correction_cut_digest: [u8; 32],
    revocation_cut_digest: [u8; 32],
    inclusion_policy_digest: [u8; 32],
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Witness {
    sequence: u64,
    chain_digest: [u8; 32],
    segment: Option<u64>,
    sealed: bool,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Record {
    record_id: String,
    sequence: u64,
    event_digest: [u8; 32],
    predecessor_chain_digest: [u8; 32],
    chain_digest: [u8; 32],
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Source {
    assignment: Record,
    decision: Record,
    outcome: Record,
    capture_digest: [u8; 32],
    relation_digest: [u8; 32],
    outcome_evidence_digest: [u8; 32],
    relation_evidence_digest: [u8; 32],
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Relation {
    capture_bytes: Bounded<u8, 32768>,
    outcome_predecessor: [u8; 32],
    outcome: Outcome,
    outcome_evidence: Evidence,
    relation_evidence: Evidence,
}

impl From<&DatasetSnapshotReceiptV3> for Dataset {
    fn from(v: &DatasetSnapshotReceiptV3) -> Self {
        let s = &v.snapshot;
        Self {
            snapshot_id: s.snapshot_id.to_string(),
            ledger_head_digest: *s.ledger_head_digest.as_array(),
            objective_digest: *s.objective_digest.as_array(),
            eligible_frontier: s.eligible_frontier,
            outcome_watermark: s.outcome_watermark,
            source_record_digests: Bounded(
                s.source_record_digests
                    .iter()
                    .map(|d| *d.as_array())
                    .collect(),
            ),
            pending_outcomes: s.pending_outcomes,
            censored_outcomes: s.censored_outcomes,
            dataset_digest: *s.dataset_digest.as_array(),
            authority: 0,
            producer: Principal::from(&v.producer),
            correction_cut_digest: *v.correction_cut_digest.as_array(),
            revocation_cut_digest: *v.revocation_cut_digest.as_array(),
            inclusion_policy_digest: *v.inclusion_policy_digest.as_array(),
        }
    }
}
impl TryFrom<Dataset> for DatasetSnapshotReceiptV3 {
    type Error = ProductionLedgerError;
    fn try_from(v: Dataset) -> Result<Self, Self::Error> {
        if v.authority != 0 {
            return Err(invalid("retrieval history authority grant"));
        }
        Ok(Self {
            snapshot: DatasetSnapshotV2 {
                snapshot_id: id(v.snapshot_id)?,
                ledger_head_digest: Digest32::from_array(v.ledger_head_digest),
                objective_digest: Digest32::from_array(v.objective_digest),
                eligible_frontier: v.eligible_frontier,
                outcome_watermark: v.outcome_watermark,
                source_record_digests: v
                    .source_record_digests
                    .0
                    .into_iter()
                    .map(Digest32::from_array)
                    .collect(),
                pending_outcomes: v.pending_outcomes,
                censored_outcomes: v.censored_outcomes,
                dataset_digest: Digest32::from_array(v.dataset_digest),
                authority: AuthorityPosture::DENY_ALL,
            },
            producer: v.producer.try_into()?,
            correction_cut_digest: Digest32::from_array(v.correction_cut_digest),
            revocation_cut_digest: Digest32::from_array(v.revocation_cut_digest),
            inclusion_policy_digest: Digest32::from_array(v.inclusion_policy_digest),
        })
    }
}
impl TryFrom<LedgerWitnessFrontier> for Witness {
    type Error = ProductionLedgerError;
    fn try_from(v: LedgerWitnessFrontier) -> Result<Self, Self::Error> {
        Ok(Self {
            sequence: v.anchor.sequence,
            chain_digest: *v.anchor.chain_digest.as_array(),
            segment: v
                .segment
                .map(u64::try_from)
                .transpose()
                .map_err(|_| invalid("retrieval history segment bound"))?,
            sealed: v.sealed,
        })
    }
}
impl TryFrom<Witness> for LedgerWitnessFrontier {
    type Error = ProductionLedgerError;
    fn try_from(v: Witness) -> Result<Self, Self::Error> {
        Ok(Self {
            anchor: LedgerAnchor {
                sequence: v.sequence,
                chain_digest: Digest32::from_array(v.chain_digest),
            },
            segment: v
                .segment
                .map(usize::try_from)
                .transpose()
                .map_err(|_| invalid("retrieval history segment bound"))?,
            sealed: v.sealed,
        })
    }
}
impl From<&RetrievalDatasetRecordV1> for Record {
    fn from(v: &RetrievalDatasetRecordV1) -> Self {
        Self {
            record_id: v.record_id.to_string(),
            sequence: v.sequence,
            event_digest: *v.event_digest.as_array(),
            predecessor_chain_digest: *v.predecessor_chain_digest.as_array(),
            chain_digest: *v.chain_digest.as_array(),
        }
    }
}
impl TryFrom<Record> for RetrievalDatasetRecordV1 {
    type Error = ProductionLedgerError;
    fn try_from(v: Record) -> Result<Self, Self::Error> {
        Ok(Self {
            record_id: id(v.record_id)?,
            sequence: v.sequence,
            event_digest: Digest32::from_array(v.event_digest),
            predecessor_chain_digest: Digest32::from_array(v.predecessor_chain_digest),
            chain_digest: Digest32::from_array(v.chain_digest),
        })
    }
}
impl From<&RetrievalDatasetSourceV1> for Source {
    fn from(v: &RetrievalDatasetSourceV1) -> Self {
        Self {
            assignment: Record::from(&v.assignment),
            decision: Record::from(&v.decision),
            outcome: Record::from(&v.outcome),
            capture_digest: *v.capture_digest.as_array(),
            relation_digest: *v.relation_digest.as_array(),
            outcome_evidence_digest: *v.outcome_evidence_digest.as_array(),
            relation_evidence_digest: *v.relation_evidence_digest.as_array(),
        }
    }
}
impl TryFrom<Source> for RetrievalDatasetSourceV1 {
    type Error = ProductionLedgerError;
    fn try_from(v: Source) -> Result<Self, Self::Error> {
        Ok(Self {
            assignment: v.assignment.try_into()?,
            decision: v.decision.try_into()?,
            outcome: v.outcome.try_into()?,
            capture_digest: Digest32::from_array(v.capture_digest),
            relation_digest: Digest32::from_array(v.relation_digest),
            outcome_evidence_digest: Digest32::from_array(v.outcome_evidence_digest),
            relation_evidence_digest: Digest32::from_array(v.relation_evidence_digest),
        })
    }
}

fn envelope(v: &HistoricalRetrievalDatasetLineageV1) -> Result<Envelope, ProductionLedgerError> {
    let r = &v.receipt;
    Ok(Envelope {
        schema_version: 1,
        receipt: Receipt {
            dataset: Dataset::from(&r.dataset),
            learning_binding: *r.learning_binding.as_array(),
            retrieval_binding: *r.retrieval_binding.as_array(),
            learning_witness: r.learning_witness.try_into()?,
            retrieval_witness: r.retrieval_witness.try_into()?,
            evaluator_evidence_digest: *r.evaluator_evidence_digest.as_array(),
            sources: Bounded(r.sources.iter().map(Source::from).collect()),
            lineage_digest: *r.lineage_digest.as_array(),
        },
        evaluator: Evidence::from(&v.evaluator),
        relations: Bounded(
            v.relations
                .iter()
                .map(|r| Relation {
                    capture_bytes: Bounded(r.capture_bytes.clone()),
                    outcome_predecessor: *r.outcome_predecessor.as_array(),
                    outcome: Outcome::from(&r.outcome),
                    outcome_evidence: Evidence::from(&r.outcome_evidence),
                    relation_evidence: Evidence::from(&r.relation_evidence),
                })
                .collect(),
        ),
    })
}

pub(super) fn encode(
    v: &HistoricalRetrievalDatasetLineageV1,
) -> Result<Vec<u8>, ProductionLedgerError> {
    let payload =
        serde_json::to_vec(&envelope(v)?).map_err(|_| invalid("retrieval history encode"))?;
    let size = DOMAIN
        .len()
        .checked_add(8)
        .and_then(|n| n.checked_add(payload.len()))
        .and_then(|n| n.checked_add(32))
        .ok_or_else(|| invalid("retrieval history byte bound"))?;
    if size > MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1 {
        return Err(invalid("retrieval history byte bound"));
    }
    let mut bytes = Vec::with_capacity(size);
    bytes.extend_from_slice(DOMAIN);
    bytes.extend_from_slice(&(payload.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&payload);
    let digest = Digest32::of_bytes(&bytes);
    bytes.extend_from_slice(digest.as_array());
    Ok(bytes)
}

pub(super) fn decode(
    bytes: &[u8],
) -> Result<HistoricalRetrievalDatasetLineageV1, ProductionLedgerError> {
    let header = DOMAIN.len() + 8;
    if bytes.len() > MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1
        || bytes.len() < header + 32
        || !bytes.starts_with(DOMAIN)
    {
        return Err(invalid("retrieval history version or byte bound"));
    }
    let length = u64::from_be_bytes(
        bytes[DOMAIN.len()..header]
            .try_into()
            .map_err(|_| invalid("retrieval history frame"))?,
    );
    let length = usize::try_from(length).map_err(|_| invalid("retrieval history byte bound"))?;
    let end = header
        .checked_add(length)
        .ok_or_else(|| invalid("retrieval history byte bound"))?;
    if end.checked_add(32) != Some(bytes.len())
        || Digest32::of_bytes(&bytes[..end]).as_array() != &bytes[end..]
    {
        return Err(invalid("retrieval history frame length or digest"));
    }
    let v: Envelope = serde_json::from_slice(&bytes[header..end])
        .map_err(|_| invalid("retrieval history canonical fields"))?;
    if v.schema_version != 1
        || serde_json::to_vec(&v).map_err(|_| invalid("retrieval history encode"))?
            != bytes[header..end]
    {
        return Err(invalid("retrieval history version or noncanonical payload"));
    }
    let r = v.receipt;
    let receipt = RetrievalDatasetLineageReceiptV1 {
        dataset: r.dataset.try_into()?,
        learning_binding: Digest32::from_array(r.learning_binding),
        retrieval_binding: Digest32::from_array(r.retrieval_binding),
        learning_witness: r.learning_witness.try_into()?,
        retrieval_witness: r.retrieval_witness.try_into()?,
        evaluator_evidence_digest: Digest32::from_array(r.evaluator_evidence_digest),
        sources: r
            .sources
            .0
            .into_iter()
            .map(TryInto::try_into)
            .collect::<Result<_, _>>()?,
        lineage_digest: Digest32::from_array(r.lineage_digest),
    };
    let relations = v
        .relations
        .0
        .into_iter()
        .map(|r| {
            Ok(StoredRelation {
                capture_bytes: r.capture_bytes.0,
                outcome_predecessor: Digest32::from_array(r.outcome_predecessor),
                outcome: r.outcome.try_into()?,
                outcome_evidence: r.outcome_evidence.try_into()?,
                relation_evidence: r.relation_evidence.try_into()?,
            })
        })
        .collect::<Result<_, ProductionLedgerError>>()?;
    Ok(HistoricalRetrievalDatasetLineageV1 {
        receipt,
        evaluator: v.evaluator.try_into()?,
        relations,
    })
}
