//! Lossless original Generator intent, not a receipt or a signature issuer.
//! The native owner still reconciles the exact historical Decision and witness.
use crate::NativeTerminalDecisionV1;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const MAX_BYTES: usize = 262_144;
const SCHEMA: &str = "hepta.native-terminal-original-decision.v1";

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Envelope {
    schema: String,
    #[serde(with = "Original")]
    original: NativeTerminalDecisionV1,
}

/// Encode the complete retained intent without replacing its evidence or nonce.
pub fn encode_native_terminal_decision_v1(value: &NativeTerminalDecisionV1) -> Result<Vec<u8>> {
    if value.decision.candidate_ids.len() > 128 {
        return Err("native Decision candidate bound".into());
    }
    decision_signing_payload_v2(&value.decision)?;
    let bytes = serde_json::to_vec(&Envelope {
        schema: SCHEMA.into(),
        original: value.clone(),
    })?;
    if bytes.len() > MAX_BYTES {
        return Err("native Decision byte bound".into());
    }
    Ok(bytes)
}

/// Decoding validates shape only. Original roles, evidence, history, source and
/// current use remain enforced by the existing live owner.
pub fn decode_native_terminal_decision_v1(bytes: &[u8]) -> Result<NativeTerminalDecisionV1> {
    if bytes.len() > MAX_BYTES {
        return Err("native Decision byte bound".into());
    }
    let envelope: Envelope = serde_json::from_slice(bytes)?;
    if envelope.schema != SCHEMA {
        return Err("native Decision schema".into());
    }
    decision_signing_payload_v2(&envelope.original.decision)?;
    Ok(envelope.original)
}

#[derive(Deserialize, Serialize)]
#[serde(remote = "NativeTerminalDecisionV1", deny_unknown_fields)]
struct Original {
    #[serde(with = "text")]
    predecessor: Digest32,
    #[serde(with = "Decision")]
    decision: ProductionDecisionV2,
    #[serde(with = "Evidence")]
    evidence: SignedLearningEvidenceV1,
}

#[derive(Deserialize, Serialize)]
#[serde(remote = "ProductionDecisionV2", deny_unknown_fields)]
struct Decision {
    #[serde(with = "id")]
    record_id: StableId,
    #[serde(with = "id")]
    episode_id: StableId,
    #[serde(with = "text")]
    run_snapshot_digest: Digest32,
    #[serde(with = "text")]
    objective_digest: Digest32,
    #[serde(with = "text")]
    policy_digest: Digest32,
    #[serde(with = "ids")]
    candidate_ids: Vec<StableId>,
    #[serde(with = "id")]
    selected_candidate_id: StableId,
    #[serde(with = "probability")]
    selected_propensity: ProbabilityQ32,
    #[serde(with = "Completeness")]
    completeness: CandidateSetCompletenessReceiptV1,
    #[serde(with = "text")]
    support_digest: Digest32,
}

#[derive(Deserialize, Serialize)]
#[serde(remote = "CandidateSetCompletenessReceiptV1", deny_unknown_fields)]
struct Completeness {
    #[serde(with = "id")]
    set_id: StableId,
    #[serde(with = "text")]
    state_digest: Digest32,
    #[serde(with = "id")]
    generator_id: StableId,
    #[serde(with = "text")]
    generator_code_digest: Digest32,
    #[serde(with = "text")]
    grammar_digest: Digest32,
    #[serde(with = "text")]
    hard_filter_digest: Digest32,
    #[serde(with = "text")]
    truncation_digest: Digest32,
    #[serde(with = "text")]
    candidates_digest: Digest32,
    candidate_count: u32,
    omitted_count_bound: u32,
    #[serde(with = "text")]
    canonical_order_digest: Digest32,
    complete_for_generator: bool,
}

#[derive(Deserialize, Serialize)]
#[serde(remote = "SignedLearningEvidenceV1", deny_unknown_fields)]
struct Evidence {
    #[serde(with = "id")]
    evidence_id: StableId,
    #[serde(with = "id")]
    principal_id: StableId,
    #[serde(with = "generator")]
    role: LearningEvidenceRoleV1,
    #[serde(with = "text")]
    trust_digest: Digest32,
    #[serde(with = "text")]
    scope_digest: Digest32,
    #[serde(with = "text")]
    objective_digest: Digest32,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    #[serde(with = "text")]
    payload_digest: Digest32,
    #[serde(with = "signature")]
    signature: [u8; 64],
}

mod text {
    use super::*;
    pub fn serialize<T: std::fmt::Display, S: serde::Serializer>(
        value: &T,
        s: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        s.collect_str(value)
    }
    pub fn deserialize<'de, T: std::str::FromStr, D: serde::Deserializer<'de>>(
        d: D,
    ) -> std::result::Result<T, D::Error>
    where
        T::Err: std::fmt::Display,
    {
        String::deserialize(d)?
            .parse()
            .map_err(serde::de::Error::custom)
    }
}

mod id {
    use super::*;
    pub fn serialize<S: serde::Serializer>(
        value: &StableId,
        s: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        s.collect_str(value)
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        d: D,
    ) -> std::result::Result<StableId, D::Error> {
        StableId::new(String::deserialize(d)?).map_err(serde::de::Error::custom)
    }
}

mod ids {
    use super::*;
    pub fn serialize<S: serde::Serializer>(
        value: &[StableId],
        s: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        value
            .iter()
            .map(StableId::as_str)
            .collect::<Vec<_>>()
            .serialize(s)
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        d: D,
    ) -> std::result::Result<Vec<StableId>, D::Error> {
        let value = Vec::<String>::deserialize(d)?;
        if !(1..=128).contains(&value.len()) {
            return Err(serde::de::Error::custom("candidate bound"));
        }
        value
            .into_iter()
            .map(|id| StableId::new(id).map_err(serde::de::Error::custom))
            .collect()
    }
}

mod probability {
    use super::*;
    pub fn serialize<S: serde::Serializer>(
        value: &ProbabilityQ32,
        s: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        s.serialize_u64(value.raw())
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        d: D,
    ) -> std::result::Result<ProbabilityQ32, D::Error> {
        ProbabilityQ32::from_raw(u64::deserialize(d)?).map_err(serde::de::Error::custom)
    }
}

mod generator {
    use super::*;
    pub fn serialize<S: serde::Serializer>(
        value: &LearningEvidenceRoleV1,
        s: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        if *value != LearningEvidenceRoleV1::Generator {
            return Err(serde::ser::Error::custom(
                "original Generator evidence required",
            ));
        }
        s.serialize_str("generator")
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        d: D,
    ) -> std::result::Result<LearningEvidenceRoleV1, D::Error> {
        if String::deserialize(d)? != "generator" {
            return Err(serde::de::Error::custom(
                "original Generator evidence required",
            ));
        }
        Ok(LearningEvidenceRoleV1::Generator)
    }
}

mod signature {
    use super::*;
    pub fn serialize<S: serde::Serializer>(
        value: &[u8; 64],
        s: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        value.as_slice().serialize(s)
    }
    pub fn deserialize<'de, D: serde::Deserializer<'de>>(
        d: D,
    ) -> std::result::Result<[u8; 64], D::Error> {
        Vec::<u8>::deserialize(d)?
            .try_into()
            .map_err(|_| serde::de::Error::custom("signature must contain exactly 64 bytes"))
    }
}

#[cfg(test)]
#[path = "native_terminal_decision_wire_tests.rs"]
mod tests;
