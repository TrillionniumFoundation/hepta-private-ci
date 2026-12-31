//! Host-selected product pins retain their existing meanings and validation.
use crate::AgentdIntuitionPolicyPinsV2;
use crate::shared_terminal_process_ledger::trust::parse;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Deserializer;
use serde::de::Error;

#[derive(Deserialize)]
#[serde(remote = "AgentdIntuitionPolicyPinsV2", deny_unknown_fields)]
pub(super) struct Pins {
    #[serde(deserialize_with = "parse")]
    policy_profile_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    policy_digest: Digest32,
    #[serde(deserialize_with = "generation")]
    policy_generation: PolicyGeneration,
    #[serde(deserialize_with = "parse")]
    objective_class_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    model_artifact_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    scorer_contract_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    calibration_artifact_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    ood_artifact_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    risk_rule_digest: Digest32,
    #[serde(deserialize_with = "optional_digest")]
    rng_owner_digest: Option<Digest32>,
}

fn generation<'de, D: Deserializer<'de>>(de: D) -> Result<PolicyGeneration, D::Error> {
    PolicyGeneration::new(u64::deserialize(de)?).map_err(D::Error::custom)
}

fn optional_digest<'de, D: Deserializer<'de>>(de: D) -> Result<Option<Digest32>, D::Error> {
    Option::<String>::deserialize(de)?
        .map(|value| value.parse().map_err(D::Error::custom))
        .transpose()
}
