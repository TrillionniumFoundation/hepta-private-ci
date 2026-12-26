//! Test-only, bounded untrusted claims. No opaque verified token is encoded.
//! Every recovered claim is re-admitted by its original owner in the child.
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;

use super::TestResult;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularOperatorCellV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Map;
use serde_json::Value;
use serde_json::json;

pub(super) const MAX_PACKET: usize = 8 * 1024 * 1024;
pub(super) trait Wire: Sized {
    fn wire(&self) -> Value;
    fn read(value: &Value) -> TestResult<Self>;
}

pub(super) fn exact<'a>(value: &'a Value, keys: &[&str]) -> TestResult<&'a Map<String, Value>> {
    let object = value.as_object().ok_or("cold claim must be an object")?;
    if object.len() != keys.len() || keys.iter().any(|key| !object.contains_key(*key)) {
        return Err("unexpected or missing cold claim field".into());
    }
    Ok(object)
}

macro_rules! record {
    ($name:ident { $($field:ident : $ty:ty),* $(,)? }) => {
        impl Wire for $name {
            fn wire(&self) -> Value {
                let mut result = Map::new();
                $(result.insert(stringify!($field).into(), self.$field.wire());)*
                Value::Object(result)
            }
            fn read(value: &Value) -> TestResult<Self> {
                let fields = exact(value, &[$(stringify!($field)),*])?;
                Ok(Self { $($field: <$ty>::read(&fields[stringify!($field)])?),* })
            }
        }
    };
}

macro_rules! unsigned {
    ($($ty:ty),*) => {$ (
        impl Wire for $ty {
            fn wire(&self) -> Value { json!(*self) }
            fn read(value: &Value) -> TestResult<Self> {
                Ok(Self::try_from(value.as_u64().ok_or("unsigned cold integer")?)?)
            }
        }
    )*};
}
unsigned!(u32, u64, usize);
impl Wire for String {
    fn wire(&self) -> Value {
        json!(self)
    }
    fn read(value: &Value) -> TestResult<Self> {
        let text = value.as_str().ok_or("cold string")?;
        if text.len() > 1_048_576 {
            return Err("cold string bound".into());
        }
        Ok(text.to_owned())
    }
}
impl Wire for bool {
    fn wire(&self) -> Value {
        json!(*self)
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(value.as_bool().ok_or("cold boolean")?)
    }
}
impl Wire for Digest32 {
    fn wire(&self) -> Value {
        json!(self.to_string())
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(String::read(value)?.parse()?)
    }
}
impl Wire for StableId {
    fn wire(&self) -> Value {
        json!(self.as_str())
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(Self::new(String::read(value)?)?)
    }
}
impl Wire for Generation {
    fn wire(&self) -> Value {
        json!(self.get())
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(Self::new(u64::read(value)?)?)
    }
}
impl Wire for FixedQ32 {
    fn wire(&self) -> Value {
        json!(self.raw())
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(Self::from_raw(value.as_i64().ok_or("signed Q32 value")?))
    }
}
impl<T: Wire> Wire for Vec<T> {
    fn wire(&self) -> Value {
        Value::Array(self.iter().map(Wire::wire).collect())
    }
    fn read(value: &Value) -> TestResult<Self> {
        let rows = value.as_array().ok_or("cold array")?;
        if rows.len() > 32_768 {
            return Err("cold array bound".into());
        }
        rows.iter().map(T::read).collect()
    }
}
impl<T: Wire> Wire for Option<T> {
    fn wire(&self) -> Value {
        self.as_ref().map_or(Value::Null, Wire::wire)
    }
    fn read(value: &Value) -> TestResult<Self> {
        if value.is_null() {
            Ok(None)
        } else {
            Ok(Some(T::read(value)?))
        }
    }
}
impl<const N: usize> Wire for [u8; N] {
    fn wire(&self) -> Value {
        Value::Array(self.iter().map(|byte| json!(byte)).collect())
    }
    fn read(value: &Value) -> TestResult<Self> {
        let bytes = value.as_array().ok_or("cold fixed bytes")?;
        if bytes.len() != N {
            return Err("cold fixed byte length".into());
        }
        let mut out = [0; N];
        for (byte, input) in out.iter_mut().zip(bytes) {
            *byte = u8::try_from(input.as_u64().ok_or("cold byte")?)?;
        }
        Ok(out)
    }
}
impl Wire for AuthorityPosture {
    fn wire(&self) -> Value {
        json!(*self == Self::DENY_ALL)
    }
    fn read(value: &Value) -> TestResult<Self> {
        if bool::read(value)? {
            Ok(Self::DENY_ALL)
        } else {
            Err("cold authority grant".into())
        }
    }
}
impl Wire for LearningEvidenceRoleV1 {
    fn wire(&self) -> Value {
        json!(match self {
            Self::Generator => "generator",
            Self::Observer => "observer",
            Self::Evaluator => "evaluator",
            Self::Selector => "selector",
            Self::CreditAllocator => "credit",
            Self::UnlearningAuthority => "unlearning",
        })
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(match String::read(value)?.as_str() {
            "generator" => Self::Generator,
            "observer" => Self::Observer,
            "evaluator" => Self::Evaluator,
            "selector" => Self::Selector,
            "credit" => Self::CreditAllocator,
            "unlearning" => Self::UnlearningAuthority,
            _ => return Err("unknown cold role".into()),
        })
    }
}
impl Wire for EvaluationDirectionV1 {
    fn wire(&self) -> Value {
        json!(match self {
            Self::Maximize => "maximize",
            Self::Minimize => "minimize",
        })
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(match String::read(value)?.as_str() {
            "maximize" => Self::Maximize,
            "minimize" => Self::Minimize,
            _ => return Err("unknown metric direction".into()),
        })
    }
}
impl Wire for ArtifactKind {
    fn wire(&self) -> Value {
        json!(*self == Self::Policy)
    }
    fn read(value: &Value) -> TestResult<Self> {
        if bool::read(value)? {
            Ok(Self::Policy)
        } else {
            Err("this fixture only accepts policy artifacts".into())
        }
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
record!(LedgerAnchor {
    sequence: u64,
    chain_digest: Digest32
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
record!(TabularOperatorCellV1 {
    sensor_id: StableId,
    action_id: StableId,
    sample_count: u32,
    mean_target: FixedQ32,
    minimum_target: FixedQ32,
    maximum_target: FixedQ32,
    evidence_digest: Digest32
});
record!(TabularOperatorArtifactV1 { artifact_id: StableId, producer_id: StableId, generation: Generation, objective_digest: Digest32, dataset_digest: Digest32, sensor_core_digest: Digest32, training_profile_digest: Digest32, cells: Vec<TabularOperatorCellV1>, artifact_digest: Digest32, authority: AuthorityPosture });
record!(TabularPayloadPinV1 {
    payload_digest: Digest32,
    artifact_digest: Digest32,
    objective_digest: Digest32,
    dataset_digest: Digest32,
    sensor_core_digest: Digest32,
    training_profile_digest: Digest32,
    generation: Generation
});
record!(ArtifactManifest { artifact_id: StableId, kind: ArtifactKind, generation: Generation, predecessor_id: Option<StableId>, content_digest: Digest32, objective_digest: Digest32, support_digest: Digest32, producer_id: StableId, compatibility_digest: Digest32, encoded_size_bytes: u64 });
record!(RegistrySnapshotReceipt {
    binding: Digest32,
    head_digest: Digest32,
    file_digest: Digest32,
    records: usize,
    encoded_bytes: usize
});
record!(TrustedArtifactSignerV1 { signer_id: StableId, verifying_key: [u8;32], minimum_authority_epoch: u64, maximum_authority_epoch: u64, valid_from: u64, expires_at: u64, revoked_at: Option<u64> });
record!(ArtifactOwnerTrustV1 { registry_id: StableId, withdrawal_scope_digest: Digest32, minimum_registry_generation: Generation, genesis_predecessor_head_digest: Digest32, minimum_authority_epoch: u64, writer_signers: Vec<TrustedArtifactSignerV1>, head_signers: Vec<TrustedArtifactSignerV1> });
record!(RegistryHeadWitnessV1 {
    registry_id: StableId,
    generation: Generation,
    head_digest: Digest32,
    predecessor_head_digest: Digest32,
    authority_epoch: u64,
    signer_id: StableId,
    signing_key_digest: Digest32,
    issued_at: u64,
    expires_at: u64
});
record!(SignedCurrentArtifactHeadV1 {
    withdrawal_scope_digest: Digest32,
    binding: Digest32,
    witness: RegistryHeadWitnessV1,
    signature: [u8; 64]
});
record!(RegistryHeadRequirementV1 {
    registry_id: StableId,
    minimum_generation: Generation,
    expected_predecessor_head_digest: Digest32,
    minimum_authority_epoch: u64,
    now: u64
});

impl Wire for MetricRoleContractV2 {
    fn wire(&self) -> Value {
        // This private fixture preregisters exactly one primary-superiority role.
        match &self.role {
            MetricRoleV2::PrimarySuperiority {
                minimum_improvement,
            } => {
                json!({"metric_id":self.metric_id.wire(),"kind":"primary-superiority","minimum_improvement":minimum_improvement.wire()})
            }
            _ => Value::Null,
        }
    }
    fn read(value: &Value) -> TestResult<Self> {
        let fields = exact(value, &["metric_id", "kind", "minimum_improvement"])?;
        if fields["kind"] != "primary-superiority" {
            return Err("unknown cold fixture metric role".into());
        }
        Ok(Self {
            metric_id: StableId::read(&fields["metric_id"])?,
            role: MetricRoleV2::PrimarySuperiority {
                minimum_improvement: FixedQ32::read(&fields["minimum_improvement"])?,
            },
        })
    }
}

pub(super) fn bundle(value: &IndependentEvaluationBundleV1) -> Value {
    json!({
        "evaluation_id":value.evaluation_id.wire(), "candidate_id":value.candidate_id.wire(), "baseline_id":value.baseline_id.wire(),
        "claim_scope":"system-longitudinal", "generator":value.generator.wire(), "evaluator":value.evaluator.wire(),
        "plan_digest":value.frozen_plan.plan_digest.wire(), "objective_digest":value.objective_digest.wire(), "dataset_digest":value.dataset_digest.wire(), "estimand_digest":value.estimand_digest.wire(),
        "estimate_receipt_digest":value.estimate_receipt_digest.wire(), "support_audit_digest":value.support_audit_digest.wire(), "confidence_receipt_digest":value.confidence_receipt_digest.wire(),
        "retention_receipt_digests":value.retention_receipt_digests.wire(), "unlearning_receipt_digest":value.unlearning_receipt_digest.wire(),
        "snapshot_ids":value.snapshot_ids.wire(), "future_window_ids":value.future_window_ids.wire(), "family_alpha_ppm":value.family_alpha_ppm.wire(),
        "simultaneous_comparisons":value.simultaneous_comparisons.wire(), "metrics":value.metrics.wire()
    })
}

pub(super) fn read_bundle(
    value: &Value,
    retained: &FinalHoldoutJournalRecordV1,
) -> TestResult<IndependentEvaluationBundleV1> {
    let f = exact(
        value,
        &[
            "evaluation_id",
            "candidate_id",
            "baseline_id",
            "claim_scope",
            "generator",
            "evaluator",
            "plan_digest",
            "objective_digest",
            "dataset_digest",
            "estimand_digest",
            "estimate_receipt_digest",
            "support_audit_digest",
            "confidence_receipt_digest",
            "retention_receipt_digests",
            "unlearning_receipt_digest",
            "snapshot_ids",
            "future_window_ids",
            "family_alpha_ppm",
            "simultaneous_comparisons",
            "metrics",
        ],
    )?;
    if f["claim_scope"] != "system-longitudinal"
        || Digest32::read(&f["plan_digest"])? != retained.plan.plan_digest
    {
        return Err("cold bundle is not the original retained holdout plan".into());
    }
    Ok(IndependentEvaluationBundleV1 {
        evaluation_id: StableId::read(&f["evaluation_id"])?,
        candidate_id: StableId::read(&f["candidate_id"])?,
        baseline_id: StableId::read(&f["baseline_id"])?,
        claim_scope: EvaluationClaimScopeV1::SystemLongitudinal,
        generator: AuthenticatedPrincipalV1::read(&f["generator"])?,
        evaluator: AuthenticatedPrincipalV1::read(&f["evaluator"])?,
        frozen_plan: retained.plan.clone(),
        holdout_use: retained.use_receipt.clone(),
        objective_digest: Digest32::read(&f["objective_digest"])?,
        dataset_digest: Digest32::read(&f["dataset_digest"])?,
        estimand_digest: Digest32::read(&f["estimand_digest"])?,
        estimate_receipt_digest: Digest32::read(&f["estimate_receipt_digest"])?,
        support_audit_digest: Digest32::read(&f["support_audit_digest"])?,
        confidence_receipt_digest: Digest32::read(&f["confidence_receipt_digest"])?,
        retention_receipt_digests: Vec::<Digest32>::read(&f["retention_receipt_digests"])?,
        unlearning_receipt_digest: Digest32::read(&f["unlearning_receipt_digest"])?,
        snapshot_ids: Vec::<StableId>::read(&f["snapshot_ids"])?,
        future_window_ids: Vec::<StableId>::read(&f["future_window_ids"])?,
        family_alpha_ppm: u32::read(&f["family_alpha_ppm"])?,
        simultaneous_comparisons: u32::read(&f["simultaneous_comparisons"])?,
        metrics: Vec::<MetricGateV1>::read(&f["metrics"])?,
    })
}

pub(super) fn save(path: &Path, value: &Value) -> TestResult<Digest32> {
    let bytes = serde_json::to_vec(value)?;
    if bytes.len() > MAX_PACKET {
        return Err("cold packet bound".into());
    }
    let mut output = OpenOptions::new().create_new(true).write(true).open(path)?;
    output.write_all(&bytes)?;
    output.sync_all()?;
    File::open(path.parent().ok_or("cold file parent")?)?.sync_all()?;
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn read_pinned(path: &Path, expected: Digest32) -> TestResult<Value> {
    let file = File::open(path)?;
    if !file.metadata()?.is_file() || file.metadata()?.len() > MAX_PACKET as u64 {
        return Err("cold file bounds/type".into());
    }
    let mut bytes = Vec::new();
    file.take((MAX_PACKET + 1) as u64).read_to_end(&mut bytes)?;
    if bytes.len() > MAX_PACKET || Digest32::of_bytes(&bytes) != expected {
        return Err("cold host-pinned input changed".into());
    }
    Ok(serde_json::from_slice(&bytes)?)
}

// This is only the two-node physical fixture's original retrieval context.
// The complete captured vector and binding digest are retained independently;
// neither a predicted score nor cold claim can replace the SQLite owner cut.
impl Wire for codex_hepta_types::Revision {
    fn wire(&self) -> Value {
        json!(self.get())
    }
    fn read(value: &Value) -> TestResult<Self> {
        Ok(Self::new(u64::read(value)?)?)
    }
}

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
record!(LaneCGenerationVectorV1 {
    scope_id: StableId,
    purpose_id: StableId,
    memory_ledger_frontier: u64,
    knowledge_fact_frontier: u64,
    tombstone_frontier: u64,
    source_ledger_frontier: u64,
    knowledge_graph_generation: Generation,
    compact_checkpoint_generation: Generation,
    prompt_registry_revision: codex_hepta_types::Revision,
    retrieval_profile_digest: Digest32,
    encoder_preprocessor_digest: Digest32,
    authority_epoch: u64,
    model_digest: Digest32,
    tokenizer_digest: Digest32,
    template_digest: Digest32,
    tool_schema_digest: Digest32
});

pub(super) fn retrieval_context(
    value: &codex_hepta_memory::RetrievalExecutionContextV1,
) -> TestResult<Value> {
    use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
    use codex_hepta_memory_retrieval::EngramPopulationV1;
    value.validate()?;
    if value.retrieval_policy != codex_hepta_memory::sqlite_owner_retrieval_policy_v1()?
        || value.dynamics_policy != EngramDynamicsPolicyV1::product_default()?
        || value.engram_snapshot.nodes.len() != 2
        || !value.engram_snapshot.synapses.is_empty()
        || value.engram_snapshot.authority != AuthorityPosture::DENY_ALL
    {
        return Err("not the original two-memory qualification retrieval profile".into());
    }
    let mut nodes = Vec::new();
    for node in &value.engram_snapshot.nodes {
        if node.population != EngramPopulationV1::SemanticConcept
            || node.threshold != FixedQ32::ZERO
            || node.confidence != codex_hepta_types::ProbabilityQ32::ONE
            || node.generation_vector_digest != value.generation_vector.digest()
            || node.support.len() != 1
        {
            return Err("original qualification engram node changed".into());
        }
        nodes.push(json!({"node_id":node.node_id.wire(),"record_id":node.support[0].record_id.wire(),"record_revision":node.support[0].record_revision.wire()}));
    }
    Ok(
        json!({"schema":"qualification.original-retrieval-context.v1",
        "vector":value.generation_vector.wire(),"objective":value.objective_digest.wire(),
        "approved_context":value.approved_context_digest.wire(),"cue_profile":value.cue_profile_digest.wire(),
        "policy":value.retrieval_policy.digest().wire(),"dynamics":value.dynamics_policy.digest().wire(),
        "engram_generation":value.engram_snapshot.engram_generation_digest.wire(),
        "engram_snapshot":value.engram_snapshot.snapshot_digest.wire(),"nodes":nodes,
        "binding":value.binding_digest().wire()}),
    )
}

pub(super) fn read_retrieval_context(
    value: &Value,
    expected: Digest32,
) -> TestResult<codex_hepta_memory::RetrievalExecutionContextV1> {
    use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
    use codex_hepta_memory_retrieval::EngramNodeV1;
    use codex_hepta_memory_retrieval::EngramPopulationV1;
    use codex_hepta_memory_retrieval::EngramSnapshotV1;
    use codex_hepta_memory_retrieval::EngramSupportV1;
    let f = exact(
        value,
        &[
            "schema",
            "vector",
            "objective",
            "approved_context",
            "cue_profile",
            "policy",
            "dynamics",
            "engram_generation",
            "engram_snapshot",
            "nodes",
            "binding",
        ],
    )?;
    if f["schema"] != "qualification.original-retrieval-context.v1" {
        return Err("retrieval context schema".into());
    }
    let vector = LaneCGenerationVectorV1::read(&f["vector"])?;
    let rows = f["nodes"].as_array().ok_or("retrieval nodes")?;
    if rows.len() != 2 {
        return Err("original complete two-node fixture required".into());
    }
    let mut nodes = Vec::new();
    for row in rows {
        let row = exact(row, &["node_id", "record_id", "record_revision"])?;
        nodes.push(EngramNodeV1 {
            node_id: StableId::read(&row["node_id"])?,
            population: EngramPopulationV1::SemanticConcept,
            support: vec![EngramSupportV1 {
                record_id: StableId::read(&row["record_id"])?,
                record_revision: codex_hepta_types::Revision::read(&row["record_revision"])?,
            }],
            threshold: FixedQ32::ZERO,
            confidence: codex_hepta_types::ProbabilityQ32::ONE,
            generation_vector_digest: vector.digest(),
        });
    }
    let value = codex_hepta_memory::RetrievalExecutionContextV1 {
        engram_snapshot: EngramSnapshotV1::new(
            vector.digest(),
            Digest32::read(&f["engram_generation"])?,
            nodes,
            Vec::new(),
        )?,
        generation_vector: vector,
        objective_digest: Digest32::read(&f["objective"])?,
        approved_context_digest: Digest32::read(&f["approved_context"])?,
        cue_profile_digest: Digest32::read(&f["cue_profile"])?,
        retrieval_policy: codex_hepta_memory::sqlite_owner_retrieval_policy_v1()?,
        dynamics_policy: EngramDynamicsPolicyV1::product_default()?,
    };
    value.validate()?;
    if value.binding_digest() != expected
        || value.binding_digest() != Digest32::read(&f["binding"])?
        || value.retrieval_policy.digest() != Digest32::read(&f["policy"])?
        || value.dynamics_policy.digest() != Digest32::read(&f["dynamics"])?
        || value.engram_snapshot.snapshot_digest != Digest32::read(&f["engram_snapshot"])?
    {
        return Err(
            "cold retrieval context differs from independently retained original binding".into(),
        );
    }
    Ok(value)
}
