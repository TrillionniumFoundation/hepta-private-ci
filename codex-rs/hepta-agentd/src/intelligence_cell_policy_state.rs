//! Versioned state contract for committed Cell scoring and physical prompts.
//! The canonical worker derives this from its retained prompt delivery. It is
//! descriptive binding data, not signer trust, a commit token or an effect grant.

use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_types::Digest32;

/// Exact state a scorer must include in newly produced policy evidence.
/// Existing V1 scorers support only `Committed`; physical composition requires
/// an explicit V2 scorer and never relabels a previously signed policy.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdCellPolicyStateBindingV2 {
    /// The original checkpoint or fixed readset state, without a physical prompt.
    Committed,
    /// State derived from the actual neural features and retained prompt stage.
    PromptConditioned { prompt_stage_digest: Digest32 },
}

impl AgentdCellPolicyStateBindingV2 {
    /// Derive the required policy state from the actual witnessed state and
    /// actual canonical neural output. This value alone confers no authority.
    pub fn required_state(
        self,
        committed_state: Digest32,
        feature_snapshot_digest: Digest32,
    ) -> Result<Digest32, CanonicalPortFailureV1> {
        if committed_state.is_zero() || feature_snapshot_digest.is_zero() {
            return Err(rejected("missing committed Cell state or features"));
        }
        match self {
            Self::Committed => Ok(committed_state),
            Self::PromptConditioned {
                prompt_stage_digest,
            } => {
                if prompt_stage_digest.is_zero() {
                    return Err(rejected("missing original prompt stage"));
                }
                Ok(crate::prompt_conditioned_state_digest_v1(
                    feature_snapshot_digest,
                    prompt_stage_digest,
                ))
            }
        }
    }

    pub(crate) fn require_committed(self) -> Result<(), CanonicalPortFailureV1> {
        match self {
            Self::Committed => Ok(()),
            Self::PromptConditioned { .. } => Err(rejected(
                "physical Cell requires a versioned scorer and completion",
            )),
        }
    }
}

fn rejected(label: &str) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class: CanonicalPortFailureClassV1::Rejected,
        evidence_digest: Digest32::of_parts(&[
            b"hepta.agentd.cell-policy-state.v2\0",
            label.as_bytes(),
        ]),
    }
}
