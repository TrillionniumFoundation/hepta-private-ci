use crate::ScalarCreditCompletionV1;
use crate::error_wire::CreditErrorWire;
use crate::error_wire::HeadErrorWire;
use crate::request_wire::RequestWire;
use crate::request_wire::decode;
use crate::request_wire::encode;
use crate::request_wire::id;
use codex_hepta_head_candidate_research::ScalarCreditAttemptV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

const DOMAIN: &str = "hepta.scalar-credit.completion.v1";
#[derive(Serialize, Deserialize)]
struct CreditWire(String, i64, [u32; 4], [u8; 32]);
impl CreditWire {
    fn from_credit(c: &FrozenTemporalCreditProposalV1) -> Self {
        Self(
            c.group_deltas[0].group_id.to_string(),
            c.group_deltas[0].delta_q24,
            [
                c.matched_feedback_count,
                c.expired_feedback_count,
                c.unobserved_action_count,
                c.projection_count,
            ],
            c.causal_training_digest.into_array(),
        )
    }
    fn into_credit(self) -> Result<FrozenTemporalCreditProposalV1, E> {
        let Self(group, delta, [matched, expired, unobserved, projections], digest) = self;
        Ok(FrozenTemporalCreditProposalV1 {
            arm: TemporalCreditArmV1::Routed,
            group_deltas: vec![TemporalGroupDeltaV1 {
                group_id: id(group)?,
                delta_q24: delta,
            }],
            matched_feedback_count: matched,
            expired_feedback_count: expired,
            unobserved_action_count: unobserved,
            projection_count: projections,
            causal_training_digest: Digest32::from_array(digest),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
#[derive(Serialize, Deserialize)]
struct CandidateWire([u8; 32], Vec<String>, [u64; 3]);
#[derive(Serialize, Deserialize)]
enum OutcomeWire {
    NoUpdate,
    Candidate(CandidateWire),
    InvalidInput,
    DeadlineExceeded,
}
impl OutcomeWire {
    fn from_result(value: &Result<CellUpdateOutcomeV1, CellExecutionError>) -> Result<Self, E> {
        Ok(match value {
            Ok(CellUpdateOutcomeV1::NoUpdate) => Self::NoUpdate,
            Ok(CellUpdateOutcomeV1::Candidate(c)) => Self::Candidate(CandidateWire(
                c.candidate_artifact_digest.into_array(),
                c.changed_parameters
                    .iter()
                    .map(ToString::to_string)
                    .collect(),
                [c.executed_steps, c.elapsed_micros, c.peak_working_bytes],
            )),
            Err(CellExecutionError::InvalidInput) => Self::InvalidInput,
            Err(CellExecutionError::DeadlineExceeded) => Self::DeadlineExceeded,
            _ => return Err(E::InvalidInput),
        })
    }
    fn into_result(
        self,
        r: &CellUpdateRequestV1,
    ) -> Result<Result<CellUpdateOutcomeV1, CellExecutionError>, E> {
        Ok(match self {
            Self::NoUpdate => Ok(CellUpdateOutcomeV1::NoUpdate),
            Self::InvalidInput => Err(CellExecutionError::InvalidInput),
            Self::DeadlineExceeded => Err(CellExecutionError::DeadlineExceeded),
            Self::Candidate(CandidateWire(digest, changed, [steps, elapsed, working])) => {
                if changed.len() != 1 {
                    return Err(E::InvalidInput);
                }
                Ok(CellUpdateOutcomeV1::Candidate(Box::new(
                    CellUpdateCandidateV1 {
                        proposal_id: r.proposal_id.clone(),
                        base_bundle_digest: r.base_bundle_digest,
                        dataset_digest: r.dataset_digest,
                        credit_profile_digest: r.credit_profile_digest,
                        trainable_mask_digest: r.trainable_mask_digest,
                        candidate_generation: r.candidate_generation,
                        candidate_artifact_digest: Digest32::from_array(digest),
                        changed_parameters: changed
                            .into_iter()
                            .map(id)
                            .collect::<Result<_, _>>()?,
                        executed_steps: steps,
                        elapsed_micros: elapsed,
                        peak_working_bytes: working,
                        authority: AuthorityPosture::DENY_ALL,
                    },
                )))
            }
        })
    }
}
#[derive(Serialize, Deserialize)]
struct CompletionWire {
    domain: String,
    request: RequestWire,
    credit_calls: u32,
    credit: Option<CreditWire>,
    credit_error: Option<CreditErrorWire>,
    head_error: Option<HeadErrorWire>,
    elapsed_nanos: [u64; 2],
    outcome: OutcomeWire,
    candidate_payload: Option<Vec<u8>>,
}
pub(crate) fn encode_completion(c: &ScalarCreditCompletionV1) -> Result<Vec<u8>, E> {
    let a = &c.attempt;
    encode(&CompletionWire {
        domain: DOMAIN.into(),
        request: RequestWire::from_request(&a.request),
        credit_calls: a.credit_calls_attempted,
        credit: a.credit_receipt.as_ref().map(CreditWire::from_credit),
        credit_error: a
            .credit_error
            .as_ref()
            .map(CreditErrorWire::from_error)
            .transpose()?,
        head_error: a
            .head_error
            .as_ref()
            .map(HeadErrorWire::from_error)
            .transpose()?,
        elapsed_nanos: [(a.elapsed_nanos >> 64) as u64, a.elapsed_nanos as u64],
        outcome: OutcomeWire::from_result(&a.result)?,
        candidate_payload: c.candidate_payload.clone(),
    })
}
pub(crate) fn decode_completion(bytes: &[u8]) -> Result<ScalarCreditCompletionV1, E> {
    let w: CompletionWire = decode(bytes)?;
    if w.domain != DOMAIN
        || w.candidate_payload
            .as_ref()
            .is_some_and(|p| p.len() > 16_384)
    {
        return Err(E::InvalidInput);
    }
    let request = w.request.into_request()?;
    let result = w.outcome.into_result(&request)?;
    Ok(ScalarCreditCompletionV1 {
        attempt: ScalarCreditAttemptV1 {
            request,
            credit_calls_attempted: w.credit_calls,
            credit_receipt: w.credit.map(CreditWire::into_credit).transpose()?,
            credit_error: w
                .credit_error
                .map(CreditErrorWire::into_error)
                .transpose()?,
            head_error: w.head_error.map(HeadErrorWire::into_error).transpose()?,
            elapsed_nanos: (u128::from(w.elapsed_nanos[0]) << 64) | u128::from(w.elapsed_nanos[1]),
            result,
        },
        candidate_payload: w.candidate_payload,
    })
}
