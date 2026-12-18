//! Storage-only canonical decision bytes; existing signing and receipt bytes stay unchanged.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CanonicalFieldV1;
use codex_hepta_types::CanonicalValueV1 as Value;
use codex_hepta_types::StableId;
use codex_hepta_types::canonical_encode_v1;

use crate::IndependentEvaluationDecisionV1;
use crate::SignedEvaluationDecisionV1;
use crate::product_publication::ProductPublicationStoreErrorV1 as Error;

pub(super) const MAX_DECISION_BYTES: usize = 32 * 1024;

pub(super) fn encode(signed: &SignedEvaluationDecisionV1) -> Result<Vec<u8>, Error> {
    // Exhaustive destructuring makes new decision fields require a codec decision.
    let SignedEvaluationDecisionV1 {
        decision,
        trust_digest,
        authentication_digest,
    } = signed;
    let IndependentEvaluationDecisionV1 {
        evaluation_id,
        candidate_id,
        baseline_id,
        disposition,
        failed_metrics,
        evidence_digest,
        authority,
    } = decision;
    if *authority != AuthorityPosture::DENY_ALL
        || evidence_digest.is_zero()
        || trust_digest.is_zero()
        || authentication_digest.is_zero()
        || failed_metrics.len() > 128
    {
        return Err(Error::InvalidDecision);
    }
    let metrics: Vec<_> = failed_metrics.iter().map(Value::StableId).collect();
    let type_id = StableId::new("hepta.intelligence-eval:publication-decision")
        .map_err(|_| Error::InvalidDecision)?;
    let bytes = canonical_encode_v1(
        &type_id,
        /*schema_version*/ 1,
        &[
            CanonicalFieldV1 {
                name: "evaluation_id",
                value: Value::StableId(evaluation_id),
            },
            CanonicalFieldV1 {
                name: "candidate_id",
                value: Value::StableId(candidate_id),
            },
            CanonicalFieldV1 {
                name: "baseline_id",
                value: Value::StableId(baseline_id),
            },
            CanonicalFieldV1 {
                name: "disposition",
                value: Value::U64(u64::from(disposition.tag())),
            },
            CanonicalFieldV1 {
                name: "failed_metrics",
                value: Value::Array(&metrics),
            },
            CanonicalFieldV1 {
                name: "evidence_digest",
                value: Value::Digest(*evidence_digest),
            },
            CanonicalFieldV1 {
                name: "trust_digest",
                value: Value::Digest(*trust_digest),
            },
            CanonicalFieldV1 {
                name: "authentication_digest",
                value: Value::Digest(*authentication_digest),
            },
            CanonicalFieldV1 {
                name: "authority_grants_any",
                value: Value::Bool(false),
            },
        ],
    )
    .map_err(|_| Error::InvalidDecision)?;
    if bytes.len() > MAX_DECISION_BYTES {
        return Err(Error::Capacity);
    }
    Ok(bytes)
}
