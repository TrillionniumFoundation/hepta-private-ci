use super::*;

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAnchor;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::RunStartRecovery;
use codex_hepta_objective::ConstraintClass;
use codex_hepta_objective::ObjectiveAbstentionRuleProfileV1;
use codex_hepta_objective::ObjectiveActionProfileV1;
use codex_hepta_objective::ObjectiveConstraintComparatorV1;
use codex_hepta_objective::ObjectiveConstraintProfileV1;
use codex_hepta_objective::ObjectiveEvidenceProfileV1;
use codex_hepta_objective::ObjectiveEvidenceRequirementV1;
use codex_hepta_objective::ObjectiveFunctionV1Error;
use codex_hepta_objective::ObjectivePredicateComparatorV1;
use codex_hepta_objective::ObjectivePredicateProfileV1;
use codex_hepta_objective::ObjectiveProvenanceV1;
use codex_hepta_objective::ObjectiveResourceAxisProfileV1;
use codex_hepta_objective::ObjectiveResourceProfileV1;
use codex_hepta_objective::ObjectiveResourcesV1;
use codex_hepta_objective::ObjectiveRiskClassV1;
use codex_hepta_objective::ObjectiveRiskProfileV1;
use codex_hepta_objective::ObjectiveRiskV1;
use codex_hepta_objective::ObjectiveRollbackClassV1;
use codex_hepta_objective::ObjectiveSoftDimensionProfileV1;
use codex_hepta_objective::ObjectiveSoftDimensionV1;
use codex_hepta_objective::ObjectiveSoftDirectionV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ObjectiveSourceConstraintV1;
use codex_hepta_objective::ObjectiveSourcePredicateV1;
use codex_hepta_objective::ObjectiveSourceTrustV1;
use codex_hepta_objective::ObjectiveStructuredIntentV1;
use codex_hepta_objective::canonical_objective_intent_digest_v1;
use codex_hepta_objective::decode_objective_function_v1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Revision;

static NEXT: AtomicU64 = AtomicU64::new(0);
const OBSERVED_MICROS: u64 = 1_788_861_600_000_000;
const NOW_MICROS: u64 = OBSERVED_MICROS + 1_000_000;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid stable id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn resource_axis(name: &str, class: ConstraintClass) -> ObjectiveResourceAxisProfileV1 {
    ObjectiveResourceAxisProfileV1 {
        constraint_id: id(&format!("resource.{name}.ceiling")),
        axis: id(&format!("resource.{name}")),
        class,
        q32_per_source_unit: FixedQ32::from_raw(/*raw*/ 1),
        evidence_source: id("objective.resource.profile"),
    }
}

fn profile() -> ObjectiveAdmissionProfileV1 {
    ObjectiveAdmissionProfileV1 {
        profile_id: id("objective.profile.product.v1"),
        profile_revision: Revision::new(/*value*/ 1).expect("revision"),
        expected_input_schema_digest: digest("schema-v1"),
        expected_normalization_profile_digest: digest("normalization-v1"),
        principal_scope_digest: digest("principal-scope"),
        principal_scope: id("principal.alpha"),
        allowed_locales: vec!["en-US".to_string()],
        maximum_source_age_micros: 60_000_000,
        maximum_future_skew_micros: 1_000_000,
        deadline_required: true,
        allowed_trusted_source_identities: vec![id("adapter.console")],
        constraints: vec![ObjectiveConstraintProfileV1 {
            source_constraint_id: "latency.ceiling".to_string(),
            expected_unit: "micros".to_string(),
            class: ConstraintClass::Task,
            axis: id("latency.micros"),
        }],
        predicates: vec![
            ObjectivePredicateProfileV1 {
                source_predicate_id: "task.success".to_string(),
                expected_unit: "ratio".to_string(),
                axis: id("task.success.ratio"),
            },
            ObjectivePredicateProfileV1 {
                source_predicate_id: "task.terminal".to_string(),
                expected_unit: "boolean".to_string(),
                axis: id("task.terminal"),
            },
        ],
        actions: vec![ObjectiveActionProfileV1 {
            source_action_class: "read".to_string(),
            action_id: id("action.read"),
        }],
        soft_dimensions: vec![ObjectiveSoftDimensionProfileV1 {
            source_dimension_id: "quality".to_string(),
            expected_unit: "ratio".to_string(),
            expected_direction: ObjectiveSoftDirectionV1::Maximize,
            dimension: id("quality.ratio"),
            baseline_weight: FixedQ32::from_raw(1_i64 << 31),
        }],
        evidence_requirements: vec![ObjectiveEvidenceProfileV1 {
            source_requirement_id: "evidence.quality".to_string(),
            axis: id("evidence.confidence"),
        }],
        resources: ObjectiveResourceProfileV1 {
            time_micros: resource_axis("time", ConstraintClass::Task),
            token_count: resource_axis("tokens", ConstraintClass::Task),
            compute_micros: resource_axis("compute", ConstraintClass::Environment),
            memory_bytes: resource_axis("memory", ConstraintClass::Environment),
            network_bytes: resource_axis("network", ConstraintClass::Principal),
            external_effect_count: resource_axis("effects", ConstraintClass::Principal),
        },
        risk: ObjectiveRiskProfileV1 {
            evidence_source: id("objective.risk.profile"),
            class: ConstraintClass::Principal,
            risk_constraint_id: id("risk.class"),
            risk_axis: id("risk.class.value"),
            low_value: FixedQ32::from_raw(/*raw*/ 0),
            medium_value: FixedQ32::from_raw(/*raw*/ 1),
            high_value: FixedQ32::from_raw(/*raw*/ 2),
            critical_value: FixedQ32::from_raw(/*raw*/ 3),
            rollback_constraint_id: id("risk.rollback"),
            rollback_axis: id("risk.rollback.value"),
            rollback_none_value: FixedQ32::from_raw(/*raw*/ 0),
            rollback_reversible_value: FixedQ32::from_raw(/*raw*/ 1),
            rollback_compensatable_value: FixedQ32::from_raw(/*raw*/ 2),
            rollback_irreversible_value: FixedQ32::from_raw(/*raw*/ 3),
            compensation_constraint_id: id("risk.compensation"),
            compensation_axis: id("risk.compensation.value"),
            compensation_false_value: FixedQ32::from_raw(/*raw*/ 0),
            compensation_true_value: FixedQ32::from_raw(/*raw*/ 1),
            abstention_constraint_id: id("risk.abstention"),
            abstention_axis: id("risk.abstention.value"),
            abstention_rules: vec![ObjectiveAbstentionRuleProfileV1 {
                source_rule: "ask".to_string(),
                value: FixedQ32::from_raw(/*raw*/ 1),
            }],
        },
    }
}

fn envelope() -> ObjectiveSourceEnvelopeV1 {
    let mut envelope = ObjectiveSourceEnvelopeV1 {
        request_id: "request.001".to_string(),
        principal_scope_digest: digest("principal-scope"),
        intent_digest: Digest32::ZERO,
        structured_intent: ObjectiveStructuredIntentV1 {
            success_predicates: vec![ObjectiveSourcePredicateV1 {
                predicate_id: "task.success".to_string(),
                unit: "ratio".to_string(),
                comparator: ObjectivePredicateComparatorV1::GreaterThanOrEqual,
                bound_q32: 1_i64 << 31,
                evidence_source_id: "observer.task".to_string(),
                terminal: false,
            }],
            terminal_conditions: vec![ObjectiveSourcePredicateV1 {
                predicate_id: "task.terminal".to_string(),
                unit: "boolean".to_string(),
                comparator: ObjectivePredicateComparatorV1::Equal,
                bound_q32: FixedQ32::ONE.raw(),
                evidence_source_id: "observer.task".to_string(),
                terminal: true,
            }],
            legal_action_classes: vec!["read".to_string()],
            forbidden_action_classes: Vec::new(),
            confirmation_action_classes: Vec::new(),
            constraints: vec![ObjectiveSourceConstraintV1 {
                constraint_id: "latency.ceiling".to_string(),
                unit: "micros".to_string(),
                comparator: ObjectiveConstraintComparatorV1::LessThanOrEqual,
                bound_q32: 5_000,
                evidence_source_id: "observer.clock".to_string(),
                terminal: false,
            }],
            soft_dimensions: vec![ObjectiveSoftDimensionV1 {
                dimension_id: "quality".to_string(),
                unit: "ratio".to_string(),
                direction: ObjectiveSoftDirectionV1::Maximize,
                minimum_weight_q32: 0,
                maximum_weight_q32: FixedQ32::ONE.raw(),
            }],
            evidence_requirements: vec![ObjectiveEvidenceRequirementV1 {
                requirement_id: "evidence.quality".to_string(),
                evidence_source_id: "observer.evidence".to_string(),
                minimum_confidence_ppm: 900_000,
                terminal: true,
            }],
            resources: ObjectiveResourcesV1 {
                time_micros: 10_000,
                token_count: 1_000,
                compute_micros: 50_000,
                memory_bytes: 1_048_576,
                network_bytes: 0,
                external_effect_count: 0,
            },
            risk: ObjectiveRiskV1 {
                risk_class: ObjectiveRiskClassV1::Low,
                abstention_rule: "ask".to_string(),
                rollback_class: ObjectiveRollbackClassV1::Reversible,
                compensation_required: false,
            },
            provenance: ObjectiveProvenanceV1 {
                source_digest: digest("source-bytes"),
                normalization_profile_digest: digest("normalization-v1"),
            },
        },
        source_trust_class: ObjectiveSourceTrustV1::Principal,
        locale: "en-US".to_string(),
        observed_at: "2026-09-08T10:00:00Z".to_string(),
        deadline: Some("2026-09-08T10:05:00Z".to_string()),
        input_schema_digest: digest("schema-v1"),
    };
    refresh(&mut envelope);
    envelope
}

fn refresh(envelope: &mut ObjectiveSourceEnvelopeV1) {
    envelope.intent_digest =
        canonical_objective_intent_digest_v1(envelope).expect("canonical intent");
}

fn context(
    profile: &ObjectiveAdmissionProfileV1,
    envelope: &ObjectiveSourceEnvelopeV1,
) -> ObjectiveAdmissionContextV1 {
    ObjectiveAdmissionContextV1 {
        revision: Revision::new(/*value*/ 7).expect("revision"),
        now_unix_micros: NOW_MICROS,
        selected_profile_digest: profile.digest().expect("profile digest"),
        source_authentication: ObjectiveSourceAuthenticationV1::Principal {
            principal_scope_digest: envelope.principal_scope_digest,
            source_digest: envelope.structured_intent.provenance.source_digest,
        },
    }
}

fn bindings(run: &str, expected: Digest32) -> ObjectiveRunBindingsV1 {
    ObjectiveRunBindingsV1 {
        authentication: RunStartAuthenticationV1 {
            issuer_id: id("issuer.objective"),
            key_epoch: 3,
            message_id: id(&format!("message.{run}")),
            sequence: 5,
            expires_at_ms: 9_999_999,
            scope_digest: digest("objective-scope"),
            signed_body_digest: digest("signed-body"),
            signature: [7; 64],
        },
        run_id: id(run),
        runtime_body_digest: digest("runtime-body"),
        preference_state_digest: digest("preference-state"),
        model_tuple_digest: digest("model-tuple"),
        prompt_registry_digest: digest("prompt-registry"),
        artifact_set_digest: digest("artifact-set"),
        authority_epoch: 11,
        generation: 17,
        fence_digest: digest("run-fence"),
        expected_run_start_head: expected,
    }
}

struct Fixture {
    root: PathBuf,
}
impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-objective-product-run-{}-{serial}",
            std::process::id()
        ));
        fs::create_dir(&root).expect("create dir");
        OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(root.join("run-start"))
            .expect("create file");
        Self { root }
    }
    fn file(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(self.root.join("run-start"))
            .expect("open")
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

#[test]
fn authenticated_objective_is_durable_before_product_receipt_returns() {
    let fixture = Fixture::new();
    let mut journal = DurableRunStartJournal::create(
        fixture.file(),
        digest("principal-run-start-scope"),
        /*max_records*/ 16,
    )
    .expect("journal");
    let profile = profile();
    let envelope = envelope();
    let admission_context = context(&profile, &envelope);
    let receipt = compile_and_publish_objective_run_v1(
        &envelope,
        &profile,
        &admission_context,
        bindings("run-1", Digest32::ZERO),
        &mut journal,
    )
    .expect("publish");

    assert_eq!(AuthorityPosture::DENY_ALL, receipt.authority);
    assert_eq!(
        receipt.objective.objective.semantic_digest,
        receipt.run_start.objective_digest
    );
    assert_eq!(
        receipt.objective.objective.hard_constraint_digest,
        receipt.run_start.hard_constraint_digest
    );
    assert_eq!(
        RunStartAppendDisposition::Appended,
        receipt.publication.disposition
    );
    let anchor = RunStartAnchor {
        sequence: receipt.publication.sequence,
        chain_digest: receipt.publication.chain_digest,
    };
    drop(journal);

    let reopened = DurableRunStartJournal::recover(
        fixture.file(),
        digest("principal-run-start-scope"),
        /*max_records*/ 16,
        RunStartRecovery::Acknowledged(anchor),
    )
    .expect("recover");
    let durable = reopened.get(&id("run-1")).expect("read").expect("record");
    assert_eq!(durable.snapshot, receipt.run_start);
    assert_eq!(
        durable.admission.admitted_source_digest,
        receipt.admission.admitted_source_digest
    );
    assert_eq!(durable.runtime_body_digest, digest("runtime-body"));
    assert_eq!(
        Digest32::of_bytes(&durable.objective_semantic_bytes),
        receipt.objective.objective.semantic_digest
    );
    assert_eq!(
        durable.objective_function_v1_digest,
        receipt.objective_function_v1_digest
    );
    assert_ne!(
        durable.objective_function_v1_digest, receipt.objective.objective.semantic_digest,
        "registered protocol identity must remain distinct from native semantic identity"
    );
    let decoded = decode_objective_function_v1(&durable.objective_function_v1_bytes)
        .expect("canonical ObjectiveFunctionV1");
    assert_eq!(
        decoded.protocol_digest(),
        durable.objective_function_v1_digest
    );
    let mut noncanonical = b" ".to_vec();
    noncanonical.extend_from_slice(&durable.objective_function_v1_bytes);
    assert_eq!(
        decode_objective_function_v1(&noncanonical),
        Err(ObjectiveFunctionV1Error::NonCanonicalEncoding)
    );
}

#[test]
fn exact_product_retry_is_idempotent_and_semantic_drift_conflicts() {
    let fixture = Fixture::new();
    let mut journal = DurableRunStartJournal::create(
        fixture.file(),
        digest("principal-run-start-scope"),
        /*max_records*/ 16,
    )
    .expect("journal");
    let profile = profile();
    let envelope = envelope();
    let admission_context = context(&profile, &envelope);
    let first = compile_and_publish_objective_run_v1(
        &envelope,
        &profile,
        &admission_context,
        bindings("run-1", Digest32::ZERO),
        &mut journal,
    )
    .expect("first");
    let retry = compile_and_publish_objective_run_v1(
        &envelope,
        &profile,
        &admission_context,
        bindings("run-1", Digest32::ZERO),
        &mut journal,
    )
    .expect("retry");
    assert_eq!(
        RunStartAppendDisposition::IdempotentReplay,
        retry.publication.disposition
    );
    assert_eq!(
        first.publication.chain_digest,
        retry.publication.chain_digest
    );

    let mut changed = envelope.clone();
    changed.structured_intent.success_predicates[0].bound_q32 += 1;
    refresh(&mut changed);
    let changed_context = context(&profile, &changed);
    assert!(matches!(
        compile_and_publish_objective_run_v1(
            &changed,
            &profile,
            &changed_context,
            bindings("run-1", Digest32::ZERO),
            &mut journal,
        ),
        Err(ObjectiveRunError::RunStart(RunStartStoreError::Conflict))
    ));
}

#[test]
fn compiler_conflict_is_durably_published_without_runtime_snapshot() {
    let fixture = Fixture::new();
    let mut journal = DurableRunStartJournal::create(
        fixture.file(),
        digest("principal-run-start-scope"),
        /*max_records*/ 16,
    )
    .expect("journal");
    let profile = profile();
    let mut envelope = envelope();
    envelope.structured_intent.forbidden_action_classes = vec!["read".to_string()];
    refresh(&mut envelope);
    let context = context(&profile, &envelope);
    let first = compile_and_publish_objective_run_v1(
        &envelope,
        &profile,
        &context,
        bindings("run-conflict", Digest32::ZERO),
        &mut journal,
    );
    let (conflict, publication) = match first {
        Err(ObjectiveRunError::Conflict {
            conflict,
            publication,
        }) => (conflict, publication),
        other => panic!("expected durable conflict, got {other:?}"),
    };
    assert_eq!(RunStartAppendDisposition::Appended, publication.disposition);
    assert!(journal.records().expect("records").is_empty());
    let durable = journal
        .get_conflict(&id("run-conflict"))
        .expect("read conflict")
        .expect("durable conflict");
    assert_eq!(durable.conflict_digest, conflict.conflict_digest);
    assert_eq!(
        Digest32::of_bytes(&durable.conflict_receipt_bytes),
        conflict.conflict_digest
    );

    let retry = compile_and_publish_objective_run_v1(
        &envelope,
        &profile,
        &context,
        bindings("run-conflict", Digest32::ZERO),
        &mut journal,
    );
    match retry {
        Err(ObjectiveRunError::Conflict {
            conflict: replayed,
            publication: replay,
        }) => {
            assert_eq!(replayed, conflict);
            assert_eq!(
                RunStartAppendDisposition::IdempotentReplay,
                replay.disposition
            );
            assert_eq!(replay.chain_digest, publication.chain_digest);
        }
        other => panic!("expected idempotent durable conflict, got {other:?}"),
    }
}

#[test]
fn multiple_action_conflicts_replay_legacy_and_minimal_records_after_reopen() {
    let fixture = Fixture::new();
    let domain = digest("principal-run-start-scope");
    let mut journal =
        DurableRunStartJournal::create(fixture.file(), domain, /*max_records*/ 16)
            .expect("journal");
    let mut profile = profile();
    profile.actions.push(ObjectiveActionProfileV1 {
        source_action_class: "report".to_string(),
        action_id: id("action.report"),
    });
    let mut envelope = envelope();
    envelope.structured_intent.legal_action_classes =
        vec!["report".to_string(), "read".to_string()];
    envelope.structured_intent.forbidden_action_classes =
        vec!["read".to_string(), "report".to_string()];
    refresh(&mut envelope);
    let context = context(&profile, &envelope);
    let result = compile_and_publish_objective_run_v1(
        &envelope,
        &profile,
        &context,
        bindings("minimal", Digest32::ZERO),
        &mut journal,
    );
    let Err(ObjectiveRunError::Conflict {
        conflict: minimal,
        publication: minimal_publication,
    }) = result
    else {
        panic!("expected a newly published minimal conflict, got {result:?}");
    };
    assert_eq!(minimal.conflicting_ids, vec![id("action.read")]);
    assert_eq!(
        minimal_publication.disposition,
        RunStartAppendDisposition::Appended
    );

    // Persist the original V1 representation containing all overlaps using
    // the original record format and the ordinary durable destination owner.
    let legacy_bindings = bindings("legacy", minimal_publication.chain_digest);
    let mut legacy = minimal.clone();
    legacy.conflicting_ids.push(id("action.report"));
    let legacy_bytes = canonical_native_objective_conflict_bytes_v1(&legacy);
    legacy.conflict_digest = Digest32::of_bytes(&legacy_bytes);
    let mut legacy_record = journal
        .get_conflict(&id("minimal"))
        .expect("read")
        .expect("minimal")
        .clone();
    legacy_record.run_id = legacy_bindings.run_id.clone();
    legacy_record.authentication = legacy_bindings.authentication.clone();
    legacy_record.conflict_digest = legacy.conflict_digest;
    legacy_record.conflict_receipt_bytes = legacy_bytes;
    let legacy_publication = journal
        .append_conflict(legacy_bindings.expected_run_start_head, legacy_record)
        .expect("write legacy conflict");
    let anchor = RunStartAnchor {
        sequence: legacy_publication.sequence,
        chain_digest: legacy_publication.chain_digest,
    };
    drop(journal);
    let file_before = fs::read(fixture.root.join("run-start")).expect("legacy bytes");
    let mut journal = DurableRunStartJournal::recover(
        fixture.file(),
        domain,
        /*max_records*/ 16,
        RunStartRecovery::Acknowledged(anchor),
    )
    .expect("recover mixed conflict formats");

    for (run, expected_conflict, expected_publication) in [
        ("minimal", minimal, minimal_publication),
        ("legacy", legacy, legacy_publication),
    ] {
        let outcome = compile_and_publish_objective_run_v1(
            &envelope,
            &profile,
            &context,
            bindings(run, Digest32::ZERO),
            &mut journal,
        );
        let Err(ObjectiveRunError::Conflict {
            conflict,
            publication,
        }) = outcome
        else {
            panic!("expected to replay {run}, got {outcome:?}");
        };
        assert_eq!(conflict, expected_conflict);
        assert_eq!(
            publication.disposition,
            RunStartAppendDisposition::IdempotentReplay
        );
        assert_eq!(
            publication.record_digest,
            expected_publication.record_digest
        );
        assert_eq!(publication.chain_digest, expected_publication.chain_digest);
    }

    let mut changed_bindings = legacy_bindings;
    changed_bindings.runtime_body_digest = digest("different runtime body");
    assert!(matches!(
        compile_and_publish_objective_run_v1(
            &envelope,
            &profile,
            &context,
            changed_bindings,
            &mut journal
        ),
        Err(ObjectiveRunError::RunStart(RunStartStoreError::Conflict))
    ));
    drop(journal);
    assert_eq!(
        fs::read(fixture.root.join("run-start")).expect("unchanged journal"),
        file_before
    );
}

fn journal_bytes(mut file: &File) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;

    // The test probe shares the owner's file object and preserves its cursor.
    let offset = file.stream_position()?;
    file.rewind()?;
    let mut bytes = Vec::new();
    let result = file.read_to_end(&mut bytes);
    file.seek(SeekFrom::Start(offset))?;
    result.map(|_| bytes)
}

#[test]
fn invalid_utc_timestamps_leave_the_destination_journal_unchanged() {
    let fixture = Fixture::new();
    let domain = digest("principal-run-start-scope");
    let file = fixture.file();
    let file_probe = file.try_clone().expect("journal byte probe");
    let mut journal =
        DurableRunStartJournal::create(file, domain, /*max_records*/ 16).expect("journal");
    let profile = profile();
    let original = envelope();
    let before = journal_bytes(&file_probe).expect("empty journal bytes");
    for (index, (observed, deadline, expected_field)) in [
        ("2100-02-29T10:00:00Z", "2026-09-08T10:05:00Z", "observedAt"),
        ("2026-09-08T10:00:60Z", "2026-09-08T10:05:00Z", "observedAt"),
        ("2026-09-08T10:00:00Z", "2100-02-29T10:05:00Z", "deadline"),
        (
            "2026-09-08T10:00:00Z",
            "2026-09-08T10:05:00.1234567Z",
            "deadline",
        ),
    ]
    .into_iter()
    .enumerate()
    {
        let mut invalid = original.clone();
        invalid.observed_at = observed.to_string();
        invalid.deadline = Some(deadline.to_string());
        let admission_context = context(&profile, &invalid);
        let run = format!("invalid-timestamp-{index}");
        let result = compile_and_publish_objective_run_v1(
            &invalid,
            &profile,
            &admission_context,
            bindings(&run, Digest32::ZERO),
            &mut journal,
        );
        let Err(ObjectiveRunError::Admission(error)) = result else {
            panic!("expected timestamp admission error, got {result:?}");
        };
        pretty_assertions::assert_eq!(
            error,
            ObjectiveAdmissionError::InvalidTimestamp(expected_field)
        );
        pretty_assertions::assert_eq!(error.code(), "OBJ-E001");
        assert!(journal.records().expect("records").is_empty());
        assert!(
            journal
                .get_conflict(&id(&run))
                .expect("conflict query")
                .is_none()
        );
        pretty_assertions::assert_eq!(
            journal_bytes(&file_probe).expect("rejected journal bytes"),
            before
        );
    }

    // The same real owner can still append and recover a valid request.
    let admission_context = context(&profile, &original);
    let published = compile_and_publish_objective_run_v1(
        &original,
        &profile,
        &admission_context,
        bindings("valid-after-timestamp-rejection", Digest32::ZERO),
        &mut journal,
    )
    .expect("valid publication after rejected timestamps");
    pretty_assertions::assert_eq!(journal.records().expect("records").len(), 1);
    let anchor = RunStartAnchor {
        sequence: published.publication.sequence,
        chain_digest: published.publication.chain_digest,
    };
    drop(journal);
    let reopened = DurableRunStartJournal::recover(
        fixture.file(),
        domain,
        /*max_records*/ 16,
        RunStartRecovery::Acknowledged(anchor),
    )
    .expect("recover valid publication after rejected timestamps");
    pretty_assertions::assert_eq!(reopened.records().expect("recovered records").len(), 1);
    for index in 0..4 {
        let run = id(&format!("invalid-timestamp-{index}"));
        assert!(reopened.get(&run).expect("rejected run query").is_none());
        assert!(
            reopened
                .get_conflict(&run)
                .expect("rejected conflict query")
                .is_none()
        );
    }
}
