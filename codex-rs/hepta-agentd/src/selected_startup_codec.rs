//! Decoding public selection claims never constructs a verified token.
use super::json::exact;
use super::json::invalid;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;

type ClaimResult<T> = Result<T, crate::AgentdError>;
/// Only untrusted public fields are decoded. Seals and verified owner values
/// must be recovered or admitted by their original implementations.
pub(super) trait Claim: Sized {
    fn read(value: &Value) -> ClaimResult<Self>;
}
macro_rules! record {
    ($name:ident { $($field:ident : $ty:ty),* $(,)? }) => {
        impl Claim for $name {
            fn read(value: &Value) -> ClaimResult<Self> {
                let fields = exact(value, &[$(stringify!($field)),*])?;
                Ok(Self { $($field: <$ty>::read(&fields[stringify!($field)])?),* })
            }
        }
    };
}
macro_rules! unsigned {
    ($($ty:ty),*) => {$(impl Claim for $ty {
        fn read(value: &Value) -> ClaimResult<Self> {
            Self::try_from(value.as_u64().ok_or_else(|| invalid("unsigned integer required"))?).map_err(invalid)
        }
    })*};
}
unsigned!(u32, u64, usize);
impl Claim for String {
    fn read(value: &Value) -> ClaimResult<Self> {
        value
            .as_str()
            .map(str::to_owned)
            .ok_or_else(|| invalid("string required"))
    }
}
impl Claim for Digest32 {
    fn read(value: &Value) -> ClaimResult<Self> {
        String::read(value)?.parse().map_err(invalid)
    }
}
impl Claim for StableId {
    fn read(value: &Value) -> ClaimResult<Self> {
        Self::new(String::read(value)?).map_err(invalid)
    }
}
impl Claim for Generation {
    fn read(value: &Value) -> ClaimResult<Self> {
        Self::new(u64::read(value)?).map_err(invalid)
    }
}
impl Claim for FixedQ32 {
    fn read(value: &Value) -> ClaimResult<Self> {
        Ok(Self::from_raw(
            value
                .as_i64()
                .ok_or_else(|| invalid("signed Q32 integer required"))?,
        ))
    }
}
impl<T: Claim> Claim for Vec<T> {
    fn read(value: &Value) -> ClaimResult<Self> {
        value
            .as_array()
            .ok_or_else(|| invalid("array required"))?
            .iter()
            .map(T::read)
            .collect()
    }
}
impl<T: Claim> Claim for Option<T> {
    fn read(value: &Value) -> ClaimResult<Self> {
        if value.is_null() {
            Ok(None)
        } else {
            Ok(Some(T::read(value)?))
        }
    }
}
impl<const N: usize> Claim for [u8; N] {
    fn read(value: &Value) -> ClaimResult<Self> {
        let input = value
            .as_array()
            .ok_or_else(|| invalid("fixed bytes required"))?;
        if input.len() != N {
            return Err(invalid("fixed byte length"));
        }
        let mut bytes = [0; N];
        for (byte, value) in bytes.iter_mut().zip(input) {
            *byte = u8::try_from(u64::read(value)?).map_err(invalid)?;
        }
        Ok(bytes)
    }
}
impl Claim for AuthorityPosture {
    fn read(value: &Value) -> ClaimResult<Self> {
        if value == &Value::Bool(true) {
            Ok(Self::DENY_ALL)
        } else {
            Err(invalid("authority must be deny-all"))
        }
    }
}
impl Claim for LearningEvidenceRoleV1 {
    fn read(value: &Value) -> ClaimResult<Self> {
        match value.as_str() {
            Some("generator") => Ok(Self::Generator),
            Some("observer") => Ok(Self::Observer),
            Some("evaluator") => Ok(Self::Evaluator),
            Some("selector") => Ok(Self::Selector),
            Some("credit_allocator") => Ok(Self::CreditAllocator),
            Some("unlearning_authority") => Ok(Self::UnlearningAuthority),
            _ => Err(invalid("unknown learning evidence role")),
        }
    }
}
impl Claim for EvaluationDirectionV1 {
    fn read(value: &Value) -> ClaimResult<Self> {
        match value.as_str() {
            Some("maximize") => Ok(Self::Maximize),
            Some("minimize") => Ok(Self::Minimize),
            _ => Err(invalid("unknown metric direction")),
        }
    }
}
impl Claim for ArtifactKind {
    fn read(value: &Value) -> ClaimResult<Self> {
        if value.as_str() == Some("policy") {
            Ok(Self::Policy)
        } else {
            Err(invalid("selected ranker requires a policy artifact"))
        }
    }
}
impl Claim for MetricRoleContractV2 {
    fn read(value: &Value) -> ClaimResult<Self> {
        let kind = value
            .get("kind")
            .and_then(Value::as_str)
            .ok_or_else(|| invalid("metric role kind"))?;
        let fields = match kind {
            "primary-superiority" => exact(value, &["metric_id", "kind", "minimum_improvement"]),
            "non-inferiority" => exact(value, &["metric_id", "kind", "maximum_regression"]),
            "absolute-constraint" => exact(value, &["metric_id", "kind"]),
            _ => return Err(invalid("unknown metric role")),
        }?;
        let role = match kind {
            "primary-superiority" => MetricRoleV2::PrimarySuperiority {
                minimum_improvement: FixedQ32::read(&fields["minimum_improvement"])?,
            },
            "non-inferiority" => MetricRoleV2::NonInferiority {
                maximum_regression: FixedQ32::read(&fields["maximum_regression"])?,
            },
            "absolute-constraint" => MetricRoleV2::AbsoluteConstraint,
            _ => return Err(invalid("unknown metric role")),
        };
        Ok(Self {
            metric_id: StableId::read(&fields["metric_id"])?,
            role,
        })
    }
}

record!(AuthenticatedPrincipalV1 {
    principal_id: StableId,
    credential_chain_digest: Digest32,
    signing_key_digest: Digest32,
    scope_digest: Digest32,
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64
});
record!(TrustedLearningSignerV1 { principal: AuthenticatedPrincipalV1, controller_id: StableId, verifying_key: [u8;32], roles: Vec<LearningEvidenceRoleV1>, revoked_at: Option<u64> });
record!(LearningEvidenceTrustV1 { scope_digest: Digest32, objective_digest: Digest32, authority_epoch: u64, signers: Vec<TrustedLearningSignerV1> });
record!(LearningTrustRootV1 { root_id: StableId, scope_digest: Digest32, verifying_key: [u8;32], valid_from: u64, expires_at: u64, revoked_at: Option<u64> });
record!(LearningTrustDistributionV1 {
    distribution_id: StableId,
    generation: u64,
    effective_at: u64,
    trust: LearningEvidenceTrustV1
});
record!(SignedLearningTrustDistributionV1 {
    distribution: LearningTrustDistributionV1,
    root_id: StableId,
    issued_at: u64,
    expires_at: u64,
    signature: [u8; 64]
});
record!(SignedLearningEvidenceV1 {
    evidence_id: StableId,
    principal_id: StableId,
    role: LearningEvidenceRoleV1,
    trust_digest: Digest32,
    scope_digest: Digest32,
    objective_digest: Digest32,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    payload_digest: Digest32,
    signature: [u8; 64]
});
record!(SignedEvaluationEvidenceV1 {
    generator_plan: SignedLearningEvidenceV1,
    evaluator_bundle: SignedLearningEvidenceV1
});
record!(DatasetSnapshotV2 { snapshot_id: StableId, ledger_head_digest: Digest32, objective_digest: Digest32, eligible_frontier: u64, outcome_watermark: u64, source_record_digests: Vec<Digest32>, pending_outcomes: u32, censored_outcomes: u32, dataset_digest: Digest32, authority: AuthorityPosture });
record!(DatasetSnapshotReceiptV3 {
    snapshot: DatasetSnapshotV2,
    producer: AuthenticatedPrincipalV1,
    correction_cut_digest: Digest32,
    revocation_cut_digest: Digest32,
    inclusion_policy_digest: Digest32
});
record!(FinalHoldoutCasAnchorV1 {
    fence_generation: u64,
    record_count: u64,
    state_digest: Digest32
});
record!(ObservedFutureWindowV1 {
    window_id: StableId,
    snapshot_id: StableId,
    starts_unix_micros: u64,
    ends_unix_micros: u64,
    observation_count: u64,
    observed_source_cut: Digest32
});
record!(LongitudinalTimeEvidenceV1 { frozen_unix_micros: u64, windows: Vec<ObservedFutureWindowV1>, observer: SignedLearningEvidenceV1 });
record!(SelfEvolutionSelectionPolicyV1 {
    no_change_baseline_id: StableId,
    no_change_baseline_digest: Digest32,
    minimum_dataset_records: u32,
    minimum_future_window_micros: u64
});
record!(SelfEvolutionSelectionRequestV1 {
    selection_id: StableId,
    predecessor_id: StableId,
    predecessor_generation: Generation,
    predecessor_artifact_digest: Digest32,
    candidate_id: StableId,
    candidate_generation: Generation,
    candidate_artifact_digest: Digest32
});
record!(EvaluationIntervalV1 {
    lower: FixedQ32,
    upper: FixedQ32
});
record!(MetricGateV1 { metric_id: StableId, direction: EvaluationDirectionV1, candidate: EvaluationIntervalV1, baseline: EvaluationIntervalV1, safety_floor: Option<FixedQ32>, support_digest: Digest32 });
#[path = "selected_startup_artifact_claims.rs"]
mod artifact;
