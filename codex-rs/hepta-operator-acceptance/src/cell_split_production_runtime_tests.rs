use super::*;
use std::sync::Arc;

const DIGEST_A: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const DIGEST_B: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const DIGEST_C: &str = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";

fn config() -> ProductionTargetHostRuntimeConfig {
    ProductionTargetHostRuntimeConfig {
        split_id: "split.test".to_owned(),
        namespace: "runtime.test".to_owned(),
        target_host_id: "host.test".to_owned(),
        target_host_nonce: "nonce.test".to_owned(),
        parent_generation: 7,
        child_generation: 8,
        parent_artifact_digest: DIGEST_A.to_owned(),
        child_artifact_digest: DIGEST_B.to_owned(),
        parameter_bundle_digest: DIGEST_C.to_owned(),
        migration_digest: DIGEST_A.to_owned(),
        trust_root_digest: DIGEST_C.to_owned(),
        approved_power_loss: true,
        minimum_future_window_samples: 1,
        artifact_owner: None,
        route_owner: None,
        fault_injector: None,
        tombstone_owner: None,
        taskflow_owner: None,
        telemetry_owner: None,
        hardware_attestation_owner: None,
        learning_ledger_owner: None,
        future_window_evaluator_owner: None,
        evidence_signing_owner: None,
        canonical_packet_verifier_owner: None,
    }
}

#[derive(Debug)]
struct BoundArtifact(ProductionOwnerBindingV1);
impl ArtifactOwnerHandleV1 for BoundArtifact {
    fn binding(&self) -> &ProductionOwnerBindingV1 {
        &self.0
    }

    fn load_parent_child(
        &self,
        _request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Err(ProductionExternalErrorV1 {
            detail: "test owner must not be called".to_owned(),
        })
    }
}

#[derive(Debug)]
struct RejectingCanonicalVerifier(ProductionOwnerBindingV1);

impl ProductionCanonicalPacketVerifierOwnerHandleV1 for RejectingCanonicalVerifier {
    fn binding(&self) -> &ProductionOwnerBindingV1 {
        &self.0
    }

    fn verify_canonical_packet(
        &self,
        _request: &ProductionOwnerRequestV1,
        _packet: &CellSplitProductionPacketV1,
    ) -> Result<ProductionCanonicalPacketVerificationReceiptV1, ProductionExternalErrorV1> {
        Ok(ProductionCanonicalPacketVerificationReceiptV1 {
            verifier_id: "verifier.test".to_owned(),
            canonical_packet_digest: "0".repeat(64),
            signed_envelope_digest: DIGEST_A.to_owned(),
            canonical_packet_verified: false,
            signed_envelope_verified: true,
        })
    }
}

#[derive(Debug)]
struct AcceptingCanonicalVerifier(ProductionOwnerBindingV1);

impl ProductionCanonicalPacketVerifierOwnerHandleV1 for AcceptingCanonicalVerifier {
    fn binding(&self) -> &ProductionOwnerBindingV1 {
        &self.0
    }

    fn verify_canonical_packet(
        &self,
        _request: &ProductionOwnerRequestV1,
        packet: &CellSplitProductionPacketV1,
    ) -> Result<ProductionCanonicalPacketVerificationReceiptV1, ProductionExternalErrorV1> {
        let mut packet = packet.clone();
        packet.canonical_verification = None;
        let digest = super::canonical_json(&packet)
            .map(|bytes| super::sha256(&bytes))
            .map_err(|error| ProductionExternalErrorV1 {
                detail: error.to_string(),
            })?;
        Ok(ProductionCanonicalPacketVerificationReceiptV1 {
            verifier_id: "verifier.test".to_owned(),
            canonical_packet_digest: digest,
            signed_envelope_digest: DIGEST_A.to_owned(),
            canonical_packet_verified: true,
            signed_envelope_verified: true,
        })
    }
}

#[test]
fn missing_owner_fails_closed_before_lifecycle_receipt() {
    let mut runtime = ProductionTargetHostRuntime::new(config());
    let error = runtime
        .load_child_artifact()
        .expect_err("artifact owner is required");
    assert_eq!(
        error,
        CellSplitTargetHostRuntimeErrorV1::MissingExternalInput { input: "artifact" }
    );
    assert_eq!(runtime.phase(), None);
    assert!(!runtime.packet().schema.is_empty());
    let blocked = runtime.blocked_packet();
    assert!(!blocked.production_evidence);
    assert!(blocked.blocked_inputs.contains(&"artifact".to_owned()));
}

#[test]
fn generation_fence_requires_a_representable_successor() {
    let mut configuration = config();
    configuration.parent_generation = u64::MAX - 1;
    configuration.child_generation = u64::MAX;
    let runtime = ProductionTargetHostRuntime::new(configuration);
    assert!(
        !runtime
            .blocked_packet()
            .blocked_inputs
            .contains(&"child-generation-fence".to_owned())
    );

    let mut configuration = config();
    configuration.parent_generation = u64::MAX;
    configuration.child_generation = u64::MAX;
    let mut runtime = ProductionTargetHostRuntime::new(configuration);
    assert_eq!(
        runtime
            .load_child_artifact()
            .expect_err("invalid generation"),
        CellSplitTargetHostRuntimeErrorV1::InvalidConfiguration("generation fence")
    );
    assert!(
        runtime
            .blocked_packet()
            .blocked_inputs
            .contains(&"child-generation-fence".to_owned())
    );
    assert_eq!(runtime.phase(), None);
}

#[test]
fn wrong_trust_root_is_structured_and_does_not_call_owner() {
    let mut configuration = config();
    configuration.artifact_owner = Some(Arc::new(BoundArtifact(ProductionOwnerBindingV1 {
        owner_id: "artifact-owner".to_owned(),
        namespace: configuration.namespace.clone(),
        trust_root_digest: DIGEST_A.to_owned(),
    })));
    let mut runtime = ProductionTargetHostRuntime::new(configuration);
    let error = runtime
        .load_child_artifact()
        .expect_err("wrong trust root must fail closed");
    assert_eq!(
        error,
        CellSplitTargetHostRuntimeErrorV1::WrongTrustRoot { owner: "artifact" }
    );
    assert_eq!(runtime.phase(), None);
}

#[test]
fn lifecycle_enum_has_exactly_fourteen_steps() {
    let steps = [
        CellSplitProductionLifecycleStepV1::OwnersBound,
        CellSplitProductionLifecycleStepV1::ArtifactsLoaded,
        CellSplitProductionLifecycleStepV1::RouteCutover,
        CellSplitProductionLifecycleStepV1::Dispatched,
        CellSplitProductionLifecycleStepV1::CleanRestarted,
        CellSplitProductionLifecycleStepV1::ApprovedPowerLoss,
        CellSplitProductionLifecycleStepV1::Recovered,
        CellSplitProductionLifecycleStepV1::RolledBack,
        CellSplitProductionLifecycleStepV1::Tombstoned,
        CellSplitProductionLifecycleStepV1::OldGenerationRejected,
        CellSplitProductionLifecycleStepV1::FutureWindowEvaluated,
        CellSplitProductionLifecycleStepV1::EvidenceSigned,
        CellSplitProductionLifecycleStepV1::TaskFlowLedgerReplayed,
        CellSplitProductionLifecycleStepV1::IndependentlyVerified,
    ];
    assert_eq!(steps.len(), 14);
    assert!(steps.windows(2).all(|pair| pair[0] < pair[1]));
}

#[test]
fn error_is_displayable_without_exposing_external_secrets() {
    let error = CellSplitTargetHostRuntimeErrorV1::MissingExternalInput {
        input: "observer-signing",
    };
    let rendered = error.to_string();
    assert!(rendered.contains("observer-signing"));
    assert!(!rendered.contains("private"));
}

#[test]
fn canonical_verifier_gate_blocks_unverified_envelope() {
    let mut configuration = config();
    configuration.canonical_packet_verifier_owner = Some(Arc::new(RejectingCanonicalVerifier(
        ProductionOwnerBindingV1 {
            owner_id: "verifier-owner".to_owned(),
            namespace: configuration.namespace.clone(),
            trust_root_digest: configuration.trust_root_digest.clone(),
        },
    )));
    let mut runtime = ProductionTargetHostRuntime::new(configuration);
    runtime.step = Some(CellSplitProductionLifecycleStepV1::IndependentlyVerified);

    assert!(!runtime.verify_canonical_packet_and_signed_envelope());
    assert!(runtime.packet().canonical_verification.is_none());
    let blocked = runtime.blocked_packet();
    assert!(!blocked.production_evidence);
}

#[test]
fn canonical_verifier_gate_accepts_exact_packet() {
    let mut configuration = config();
    configuration.canonical_packet_verifier_owner = Some(Arc::new(AcceptingCanonicalVerifier(
        ProductionOwnerBindingV1 {
            owner_id: "verifier-owner".to_owned(),
            namespace: configuration.namespace.clone(),
            trust_root_digest: configuration.trust_root_digest.clone(),
        },
    )));
    let mut runtime = ProductionTargetHostRuntime::new(configuration);
    runtime.step = Some(CellSplitProductionLifecycleStepV1::IndependentlyVerified);

    assert!(runtime.verify_canonical_packet_and_signed_envelope());
    let verification = runtime
        .packet()
        .canonical_verification
        .as_ref()
        .expect("successful verification is retained");
    assert!(verification.canonical_packet_verified);
    assert!(verification.signed_envelope_verified);
    assert_eq!(verification.canonical_packet_digest.len(), 64);
}

#[test]
fn v1_packet_json_defaults_v2_fields() {
    let packet: CellSplitProductionPacketV1 = serde_json::from_str(&format!(
        r#"{{"schema":"{CELL_SPLIT_PRODUCTION_RUNTIME_SCHEMA_V1}"}}"#
    ))
    .expect("legacy packet remains readable");
    assert_eq!(packet.schema, CELL_SPLIT_PRODUCTION_RUNTIME_SCHEMA_V1);
    assert!(packet.transient_receipts.taskflow_run_receipt.is_none());
    assert!(packet.canonical_verification.is_none());
}

#[test]
fn v1_blocked_and_lifecycle_json_default_transient_receipts() {
    let blocked: CellSplitProductionBlockedPacketV1 = serde_json::from_str(
        r#"{"schema":"hepta.learning.cell-split.production-target-host-runtime.v1","splitId":"split.test","targetHostId":"host.test","blockedInputs":[],"reason":"blocked","productionEvidence":false}"#,
    )
    .expect("legacy blocked packet remains readable");
    assert!(blocked.transient_receipts.taskflow_run_receipt.is_none());

    let lifecycle: CellSplitProductionLifecycleReceiptV1 = serde_json::from_str(
        r#"{"schema":"hepta.learning.cell-split.production-target-host-runtime.v1","splitId":"split.test","targetHostId":"host.test","finalStep":"independently-verified","receiptChainDigest":"digest","productionEvidence":false,"blockedInputs":[]}"#,
    )
    .expect("legacy lifecycle receipt remains readable");
    assert!(
        lifecycle
            .transient_receipts
            .learning_ledger_witness_receipt
            .is_none()
    );
}

#[derive(Debug)]
struct TransientOwners(ProductionOwnerBindingV1);

impl TaskFlowOwnerHandleV1 for TransientOwners {
    fn binding(&self) -> &ProductionOwnerBindingV1 {
        &self.0
    }

    fn run(
        &self,
        _request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Ok(test_receipt(
            "taskflow-run",
            CellSplitProductionLifecycleStepV1::TaskFlowLedgerReplayed,
            "run-digest",
            super::ZERO_DIGEST,
        ))
    }

    fn replay(
        &self,
        _request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionTaskFlowReplayReceiptV1, ProductionExternalErrorV1> {
        Ok(ProductionTaskFlowReplayReceiptV1 {
            operation: test_receipt(
                "taskflow-replay",
                CellSplitProductionLifecycleStepV1::TaskFlowLedgerReplayed,
                "replay-digest",
                super::ZERO_DIGEST,
            ),
            taskflow: TaskFlowEventChainPacketV1 {
                taskflow_run_digest: "run-digest".to_owned(),
                event_chain_digest: DIGEST_A.to_owned(),
                replay_receipt_digest: DIGEST_B.to_owned(),
                event_count: 1,
            },
        })
    }
}

impl LearningLedgerOwnerHandleV1 for TransientOwners {
    fn binding(&self) -> &ProductionOwnerBindingV1 {
        &self.0
    }

    fn append_witness(
        &self,
        _request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Ok(test_receipt(
            "ledger-witness",
            CellSplitProductionLifecycleStepV1::TaskFlowLedgerReplayed,
            "ledger-digest",
            super::ZERO_DIGEST,
        ))
    }

    fn replay(
        &self,
        _request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionLedgerReplayReceiptV1, ProductionExternalErrorV1> {
        Ok(ProductionLedgerReplayReceiptV1 {
            operation: test_receipt(
                "ledger-replay",
                CellSplitProductionLifecycleStepV1::TaskFlowLedgerReplayed,
                "ledger-replay-digest",
                super::ZERO_DIGEST,
            ),
            frontier: LearningLedgerWitnessFrontierPacketV1 {
                ledger_namespace: "runtime.test".to_owned(),
                predecessor_frontier_digest: DIGEST_A.to_owned(),
                witness_frontier_digest: DIGEST_B.to_owned(),
                replay_receipt_digest: DIGEST_C.to_owned(),
            },
        })
    }
}

fn test_receipt(
    operation_id: &str,
    step: CellSplitProductionLifecycleStepV1,
    receipt_digest: &str,
    predecessor_receipt_digest: &str,
) -> ProductionOwnerOperationReceiptV1 {
    ProductionOwnerOperationReceiptV1 {
        operation_id: operation_id.to_owned(),
        step,
        occurred_at_unix_nanos: 1,
        generation: 8,
        predecessor_receipt_digest: predecessor_receipt_digest.to_owned(),
        artifact_digest: DIGEST_B.to_owned(),
        predecessor_route_digest: DIGEST_A.to_owned(),
        route_digest: DIGEST_C.to_owned(),
        tombstone_digest: DIGEST_A.to_owned(),
        witness_digest: DIGEST_B.to_owned(),
        receipt_digest: receipt_digest.to_owned(),
    }
}

#[test]
fn replay_step_retains_owner_transient_receipts() {
    let mut configuration = config();
    let binding = ProductionOwnerBindingV1 {
        owner_id: "transient-owner".to_owned(),
        namespace: configuration.namespace.clone(),
        trust_root_digest: configuration.trust_root_digest.clone(),
    };
    configuration.taskflow_owner = Some(Arc::new(TransientOwners(binding.clone())));
    configuration.learning_ledger_owner = Some(Arc::new(TransientOwners(binding)));
    let mut runtime = ProductionTargetHostRuntime::new(configuration);
    runtime.step = Some(CellSplitProductionLifecycleStepV1::EvidenceSigned);

    runtime
        .replay_taskflow_and_ledger()
        .expect("owner replay should complete");

    assert_eq!(
        runtime
            .packet()
            .transient_receipts
            .taskflow_run_receipt
            .as_ref()
            .map(|receipt| receipt.operation_id.as_str()),
        Some("taskflow-run")
    );
    assert_eq!(
        runtime
            .packet()
            .transient_receipts
            .learning_ledger_witness_receipt
            .as_ref()
            .map(|receipt| receipt.operation_id.as_str()),
        Some("ledger-witness")
    );
}

#[test]
fn public_lifecycle_fails_closed_without_external_bindings() {
    let mut runtime = ProductionTargetHostRuntime::new(config());
    let error = runtime
        .run_production_lifecycle()
        .expect_err("unbound production lifecycle must fail closed");
    assert_eq!(
        error,
        CellSplitTargetHostRuntimeErrorV1::MissingExternalInput { input: "artifact" }
    );
    assert_eq!(runtime.phase(), None);
    assert_eq!(
        runtime.blocked_packet().schema,
        CELL_SPLIT_PRODUCTION_RUNTIME_SCHEMA_V2
    );
}

#[test]
fn blocked_packet_retains_transient_owner_receipts() {
    let mut runtime = ProductionTargetHostRuntime::new(config());
    let receipt = |operation_id: &str| ProductionOwnerOperationReceiptV1 {
        operation_id: operation_id.to_owned(),
        step: CellSplitProductionLifecycleStepV1::TaskFlowLedgerReplayed,
        occurred_at_unix_nanos: 1,
        generation: 8,
        predecessor_receipt_digest: DIGEST_A.to_owned(),
        artifact_digest: DIGEST_B.to_owned(),
        predecessor_route_digest: DIGEST_A.to_owned(),
        route_digest: DIGEST_C.to_owned(),
        tombstone_digest: DIGEST_A.to_owned(),
        witness_digest: DIGEST_B.to_owned(),
        receipt_digest: DIGEST_C.to_owned(),
    };
    runtime.packet.transient_receipts.taskflow_run_receipt = Some(receipt("run"));
    runtime
        .packet
        .transient_receipts
        .learning_ledger_witness_receipt = Some(receipt("ledger"));
    runtime
        .packet
        .transient_receipts
        .tombstone_no_resurrection_receipt = Some(receipt("tombstone"));

    let blocked = runtime.blocked_packet();
    assert_eq!(
        blocked.transient_receipts,
        runtime.packet.transient_receipts
    );
}

#[derive(Debug)]
struct BoundRoute(ProductionOwnerBindingV1);

impl CnsRouteOwnerHandleV1 for BoundRoute {
    fn binding(&self) -> &ProductionOwnerBindingV1 {
        &self.0
    }

    fn cutover(
        &self,
        request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Ok(route_receipt(
            request,
            CellSplitProductionLifecycleStepV1::RouteCutover,
        ))
    }

    fn dispatch(
        &self,
        request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Ok(route_receipt(
            request,
            CellSplitProductionLifecycleStepV1::Dispatched,
        ))
    }

    fn reject_old_generation(
        &self,
        request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Ok(route_receipt(
            request,
            CellSplitProductionLifecycleStepV1::OldGenerationRejected,
        ))
    }

    fn rollback_route(
        &self,
        request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Ok(route_receipt(
            request,
            CellSplitProductionLifecycleStepV1::RolledBack,
        ))
    }
}

#[derive(Clone, Copy, Debug)]
enum TombstoneReceiptFault {
    WrongTombstone,
    WrongStep,
    WrongPredecessor,
    EmptyOperationId,
    EmptyReceiptDigest,
    ZeroTimestamp,
    ReusedOperationId,
    ReusedReceiptDigest,
}

#[derive(Debug)]
struct BoundTombstone {
    binding: ProductionOwnerBindingV1,
    fault: Option<TombstoneReceiptFault>,
}

impl TombstoneOwnerHandleV1 for BoundTombstone {
    fn binding(&self) -> &ProductionOwnerBindingV1 {
        &self.binding
    }

    fn commit_tombstone(
        &self,
        request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        Ok(route_receipt(
            request,
            CellSplitProductionLifecycleStepV1::Tombstoned,
        ))
    }

    fn verify_no_resurrection(
        &self,
        request: &ProductionOwnerRequestV1,
    ) -> Result<ProductionOwnerOperationReceiptV1, ProductionExternalErrorV1> {
        let mut receipt = route_receipt(
            request,
            CellSplitProductionLifecycleStepV1::OldGenerationRejected,
        );
        receipt.operation_id = "tombstone-owner-no-resurrection".to_owned();
        receipt.receipt_digest = format!("{:064x}", 1000);
        match self.fault {
            Some(TombstoneReceiptFault::WrongTombstone) => {
                receipt.tombstone_digest = DIGEST_C.to_owned();
            }
            Some(TombstoneReceiptFault::WrongStep) => {
                receipt.step = CellSplitProductionLifecycleStepV1::Tombstoned;
            }
            Some(TombstoneReceiptFault::WrongPredecessor) => {
                receipt.predecessor_receipt_digest = DIGEST_C.to_owned();
            }
            Some(TombstoneReceiptFault::EmptyOperationId) => receipt.operation_id.clear(),
            Some(TombstoneReceiptFault::EmptyReceiptDigest) => receipt.receipt_digest.clear(),
            Some(TombstoneReceiptFault::ZeroTimestamp) => receipt.occurred_at_unix_nanos = 0,
            Some(TombstoneReceiptFault::ReusedOperationId) => {
                receipt.operation_id = "route-operation-Tombstoned".to_owned();
            }
            Some(TombstoneReceiptFault::ReusedReceiptDigest) => {
                receipt.receipt_digest = format!(
                    "{:064x}",
                    u64::from(CellSplitProductionLifecycleStepV1::Tombstoned.ordinal()) + 100
                );
            }
            None => {}
        }
        Ok(receipt)
    }
}

fn route_binding() -> ProductionOwnerBindingV1 {
    ProductionOwnerBindingV1 {
        owner_id: "route-owner".to_owned(),
        namespace: "runtime.test".to_owned(),
        trust_root_digest: DIGEST_C.to_owned(),
    }
}

fn route_receipt(
    request: &ProductionOwnerRequestV1,
    step: CellSplitProductionLifecycleStepV1,
) -> ProductionOwnerOperationReceiptV1 {
    use CellSplitProductionLifecycleStepV1 as Step;
    let (route, predecessor_route, generation) = match step {
        Step::RolledBack => (DIGEST_A, DIGEST_C, request.parent_generation),
        Step::Tombstoned | Step::OldGenerationRejected => {
            (DIGEST_A, DIGEST_A, request.parent_generation)
        }
        Step::CleanRestarted | Step::Recovered => {
            // Fault-owner state linkage is independent from the CNS predecessor.
            (DIGEST_C, "fault-owner-state-link", request.child_generation)
        }
        _ => (DIGEST_C, DIGEST_A, request.child_generation),
    };
    ProductionOwnerOperationReceiptV1 {
        operation_id: format!("route-operation-{step:?}"),
        step,
        occurred_at_unix_nanos: u128::from(step.ordinal()) + 1,
        generation,
        predecessor_receipt_digest: request.predecessor_receipt_digest.clone(),
        artifact_digest: request.child_artifact_digest.clone(),
        predecessor_route_digest: predecessor_route.to_owned(),
        route_digest: route.to_owned(),
        tombstone_digest: DIGEST_B.to_owned(),
        witness_digest: DIGEST_C.to_owned(),
        receipt_digest: format!("{:064x}", u64::from(step.ordinal()) + 100),
    }
}

fn route_runtime_before(target: CellSplitProductionLifecycleStepV1) -> ProductionTargetHostRuntime {
    use CellSplitProductionLifecycleStepV1 as Step;
    let mut configuration = config();
    configuration.route_owner = Some(Arc::new(BoundRoute(route_binding())));
    let mut runtime = ProductionTargetHostRuntime::new(configuration);
    for step in [
        Step::OwnersBound,
        Step::ArtifactsLoaded,
        Step::RouteCutover,
        Step::Dispatched,
        Step::CleanRestarted,
        Step::ApprovedPowerLoss,
        Step::Recovered,
        Step::RolledBack,
        Step::Tombstoned,
    ] {
        if step == target {
            break;
        }
        let receipt = route_receipt(&runtime.owner_request(), step);
        runtime.record(step, receipt).expect("valid owner receipt");
    }
    runtime
}

#[test]
fn route_cutover_preserves_route_identity_separately_from_receipt_order() {
    use CellSplitProductionLifecycleStepV1 as Step;
    let mut runtime = route_runtime_before(Step::RouteCutover);
    let artifact_receipt = runtime
        .receipt(Step::ArtifactsLoaded)
        .expect("artifact receipt")
        .receipt_digest
        .clone();
    let operation =
        CellSplitTargetHostRuntimeV1::route_cutover(&mut runtime).expect("bound route owner");
    let cutover = runtime.receipt(Step::RouteCutover).expect("cutover");
    let dispatch = runtime.receipt(Step::Dispatched).expect("dispatch");
    assert_eq!(operation.predecessor_digest, DIGEST_A);
    assert_eq!(operation.route_digest, DIGEST_C);
    assert_eq!(cutover.predecessor_receipt_digest, artifact_receipt);
    assert_eq!(dispatch.predecessor_receipt_digest, cutover.receipt_digest);
    assert_ne!(
        dispatch.predecessor_receipt_digest,
        operation.predecessor_digest
    );
    let packet = runtime
        .packet()
        .cns_dispatch
        .as_ref()
        .expect("CNS dispatch");
    assert_eq!(packet.predecessor_route_digest, DIGEST_A);
    assert_eq!(packet.successor_route_digest, DIGEST_C);
    assert_eq!(runtime.phase(), Some(Step::Dispatched));
}

#[test]
fn legacy_receipt_without_route_predecessor_remains_readable_but_cannot_advance() {
    use CellSplitProductionLifecycleStepV1 as Step;
    let mut runtime = route_runtime_before(Step::RouteCutover);
    let receipt = route_receipt(&runtime.owner_request(), Step::RouteCutover);
    let mut value = serde_json::to_value(&receipt).expect("receipt JSON");
    value
        .as_object_mut()
        .expect("receipt object")
        .remove("predecessorRouteDigest");
    let legacy: ProductionOwnerOperationReceiptV1 =
        serde_json::from_value(value).expect("legacy receipt remains readable");
    assert!(legacy.predecessor_route_digest.is_empty());
    let error = runtime
        .record(Step::RouteCutover, legacy)
        .expect_err("missing route predecessor must fail closed");
    assert_eq!(
        error,
        CellSplitTargetHostRuntimeErrorV1::ReceiptMismatch {
            step: Step::RouteCutover,
            detail: "cutover route binding",
        }
    );
    assert_eq!(runtime.phase(), Some(Step::ArtifactsLoaded));
    assert!(runtime.receipts.get(&Step::RouteCutover).is_none());
}

#[test]
fn invalid_owner_route_chain_never_advances_and_valid_receipts_still_do() {
    use CellSplitProductionLifecycleStepV1 as Step;
    for step in [
        Step::RouteCutover,
        Step::Dispatched,
        Step::CleanRestarted,
        Step::Recovered,
        Step::RolledBack,
        Step::Tombstoned,
        Step::OldGenerationRejected,
    ] {
        let mut runtime = route_runtime_before(step);
        let phase_before = runtime.phase();
        let valid = route_receipt(&runtime.owner_request(), step);
        let mut invalid = valid.clone();
        match step {
            Step::RouteCutover => {
                invalid.predecessor_route_digest = invalid.route_digest.clone();
            }
            Step::Dispatched => {
                invalid.predecessor_route_digest = invalid.predecessor_receipt_digest.clone();
            }
            Step::CleanRestarted | Step::Recovered => {
                invalid.route_digest = DIGEST_B.to_owned();
            }
            Step::RolledBack => invalid.predecessor_route_digest = DIGEST_A.to_owned(),
            Step::Tombstoned => invalid.predecessor_route_digest = DIGEST_C.to_owned(),
            Step::OldGenerationRejected => invalid.tombstone_digest = DIGEST_C.to_owned(),
            _ => unreachable!("selected route step"),
        }
        assert!(matches!(
            runtime.record(step, invalid),
            Err(CellSplitTargetHostRuntimeErrorV1::ReceiptMismatch { .. })
        ));
        assert_eq!(runtime.phase(), phase_before);
        assert!(runtime.receipts.get(&step).is_none());
        runtime
            .record(step, valid)
            .expect("valid bound owner receipt");
        assert_eq!(runtime.phase(), Some(step));
    }
}

#[test]
fn secondary_no_resurrection_owner_must_bind_the_committed_tombstone() {
    use CellSplitProductionLifecycleStepV1 as Step;
    use TombstoneReceiptFault as Fault;
    for fault in [
        Fault::WrongTombstone,
        Fault::WrongStep,
        Fault::WrongPredecessor,
        Fault::EmptyOperationId,
        Fault::EmptyReceiptDigest,
        Fault::ZeroTimestamp,
        Fault::ReusedOperationId,
        Fault::ReusedReceiptDigest,
    ] {
        let mut runtime = route_runtime_before(Step::OldGenerationRejected);
        runtime.config.tombstone_owner = Some(Arc::new(BoundTombstone {
            binding: route_binding(),
            fault: Some(fault),
        }));
        let error = runtime
            .reject_old_generation()
            .expect_err("invalid secondary receipt must not complete the lifecycle");
        let expected = match fault {
            Fault::WrongTombstone => CellSplitTargetHostRuntimeErrorV1::ReceiptMismatch {
                step: Step::OldGenerationRejected,
                detail: "committed tombstone",
            },
            Fault::WrongStep => CellSplitTargetHostRuntimeErrorV1::ReceiptMismatch {
                step: Step::OldGenerationRejected,
                detail: "step",
            },
            Fault::WrongPredecessor => {
                CellSplitTargetHostRuntimeErrorV1::PredecessorReceiptMissing {
                    step: Step::OldGenerationRejected,
                }
            }
            Fault::EmptyOperationId | Fault::EmptyReceiptDigest | Fault::ZeroTimestamp => {
                CellSplitTargetHostRuntimeErrorV1::ReceiptMismatch {
                    step: Step::OldGenerationRejected,
                    detail: "identity/timestamp",
                }
            }
            Fault::ReusedOperationId => CellSplitTargetHostRuntimeErrorV1::IdempotencyConflict {
                operation_id: "route-operation-Tombstoned".to_owned(),
            },
            Fault::ReusedReceiptDigest => CellSplitTargetHostRuntimeErrorV1::IdempotencyConflict {
                operation_id: "tombstone-owner-no-resurrection".to_owned(),
            },
        };
        assert_eq!(error, expected);
        assert_eq!(runtime.phase(), Some(Step::Tombstoned));
        assert!(runtime.receipts.get(&Step::OldGenerationRejected).is_none());
        assert!(runtime.packet().lifecycle_witness.is_none());
        let observed = runtime
            .packet()
            .transient_receipts
            .tombstone_no_resurrection_receipt
            .as_ref()
            .expect("failed owner observation retained");
        let expected_observation = BoundTombstone {
            binding: route_binding(),
            fault: Some(fault),
        }
        .verify_no_resurrection(&runtime.owner_request())
        .expect("fixture observation");
        assert_eq!(observed, &expected_observation);
        runtime.config.tombstone_owner = Some(Arc::new(BoundTombstone {
            binding: route_binding(),
            fault: None,
        }));
        runtime
            .reject_old_generation()
            .expect("same committed tombstone");
        assert_eq!(runtime.phase(), Some(Step::OldGenerationRejected));
        assert_eq!(
            runtime
                .packet()
                .lifecycle_witness
                .as_ref()
                .expect("lifecycle witness")
                .no_resurrection_digest,
            DIGEST_B,
        );
    }
}
