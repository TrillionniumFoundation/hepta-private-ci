//! Optional signed two-direction owner observation for frozen credit proposals.
use serde::Deserialize;
use serde::Serialize;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum FrozenCreditSplit {
    Training,
    FrozenEvaluation,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FrozenCreditRow {
    pub action_id: String,
    pub source_receipt_digest: String,
    pub feedback_receipt_digest: String,
    pub action_sequence: u64,
    pub feedback_sequence: u64,
    pub split: FrozenCreditSplit,
    /// The sign selects the negative or positive cell. Absolute value is drive.
    pub signed_drive_q24: [i64; 2],
    /// Probabilities of groups one and two. Group zero is the complement.
    pub probability_q24: [i64; 2],
    pub observed_group: u8,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FrozenCreditBatchV1 {
    pub cutoff_sequence: u64,
    pub global_training_count: u16,
    pub rows: Vec<FrozenCreditRow>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FrozenCreditPreviewV1 {
    pub signed_body_digest: String,
    pub causal_training_digest: String,
    pub delta_q24: [i64; 2],
    pub matched_feedback_count: u32,
}
