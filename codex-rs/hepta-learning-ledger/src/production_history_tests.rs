use super::*;
use crate::DatasetHistoryReplayBoundsV1;
use crate::LedgerSegmentLimits;
use pretty_assertions::assert_eq;

fn bounds() -> DatasetHistoryReplayBoundsV1 {
    DatasetHistoryReplayBoundsV1 {
        max_prefix_records: 64,
        max_encoded_bytes: 64 * 1024,
    }
}

fn authorized_freeze(
    writer: &LedgerWriter,
) -> (
    DatasetSnapshotReceiptV3,
    DatasetFreezePlanV2,
    SignedLearningEvidenceV1,
    LedgerAnchor,
) {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("historical-dataset"),
        objective_digest: writer.verifier().objective_digest(),
        inclusion_policy_digest: digest("inclusion-policy"),
    };
    let payload = must(dataset_freeze_signing_payload_v2(
        &must(writer.snapshot()),
        &plan,
    ));
    let evidence = sign_current(
        writer,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    let receipt = must(writer.freeze_dataset(plan.clone(), &evidence, /*now*/ 50));
    let anchor = LedgerAnchor {
        sequence: receipt.snapshot.eligible_frontier,
        chain_digest: receipt.snapshot.ledger_head_digest,
    };
    (receipt, plan, evidence, anchor)
}

fn reopen(fixture: &Fixture, anchor: LedgerAnchor) -> LedgerWriter {
    let ledger = must(DurableLedger::recover(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(anchor),
    ));
    let witness = must(LedgerWitnessStore::recover(
        fixture.file("witness"),
        binding(),
    ));
    let directory = fixture.directory();
    must(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &directory,
        &directory,
    ))
}

fn state(writer: &LedgerWriter) -> (LedgerSnapshot, LedgerWitnessFrontier, Digest32, u64) {
    (
        must(writer.snapshot()),
        must(writer.witness_frontier()),
        writer.trust_distribution_digest(),
        writer.trust_generation(),
    )
}

#[test]
fn historical_freeze_survives_unrelated_append_and_reopen_without_writing() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    must(append_episode(&mut writer, "original"));
    let (receipt, plan, evidence, anchor) = authorized_freeze(&writer);
    assert_eq!(
        must(writer.freeze_dataset_at_anchor(
            plan.clone(),
            anchor,
            &evidence,
            bounds(),
            /*now*/ 50
        )),
        receipt
    );
    must(append_retrieval(&mut writer));
    let current = must(writer.witness_frontier()).anchor;
    drop(writer);
    let before = (
        must(fs::read(fixture.root.join("ledger"))),
        must(fs::read(fixture.root.join("witness"))),
    );
    let writer = reopen(&fixture, current);
    let owner_before = state(&writer);
    assert!(matches!(
        writer.freeze_dataset(plan.clone(), &evidence, /*now*/ 50),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::PayloadMismatch
        ))
    ));
    // The current history is longer than this bound. Only the authentic old
    // prefix is replayed, while current active-state checks still use the owner.
    let tight = DatasetHistoryReplayBoundsV1 {
        max_prefix_records: 2,
        ..bounds()
    };
    assert_eq!(
        must(writer.freeze_dataset_at_anchor(plan, anchor, &evidence, tight, /*now*/ 50)),
        receipt
    );
    assert_eq!(state(&writer), owner_before);
    drop(writer);
    assert_eq!(
        (
            must(fs::read(fixture.root.join("ledger"))),
            must(fs::read(fixture.root.join("witness")))
        ),
        before
    );
}

#[test]
fn historical_freeze_refuses_wrong_anchor_and_enforces_exact_prefix_budgets() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    must(append_episode(&mut writer, "original"));
    must(append_retrieval(&mut writer));
    let (receipt, plan, evidence, anchor) = authorized_freeze(&writer);
    assert_eq!(receipt.snapshot.source_record_digests.len(), 2);
    assert_eq!(anchor.sequence, 3);
    let before = state(&writer);
    for changed in [
        LedgerAnchor {
            sequence: 0,
            chain_digest: Digest32::ZERO,
        },
        LedgerAnchor {
            sequence: 1,
            ..anchor
        },
        LedgerAnchor {
            sequence: 4,
            ..anchor
        },
        LedgerAnchor {
            sequence: u64::MAX,
            ..anchor
        },
        LedgerAnchor {
            chain_digest: digest("not-an-owner-head"),
            ..anchor
        },
    ] {
        assert!(
            writer
                .freeze_dataset_at_anchor(
                    plan.clone(),
                    changed,
                    &evidence,
                    bounds(),
                    /*now*/ 50
                )
                .is_err()
        );
    }
    let exact_bytes: usize = must(writer.records())
        .iter()
        .map(|record| must(crate::durable_codec::encode_frame(record)).len())
        .sum();
    let source_bytes: usize = must(writer.records())
        .iter()
        .filter(|record| {
            receipt
                .snapshot
                .source_record_digests
                .contains(&record.event_digest)
        })
        .map(|record| must(crate::durable_codec::encode_frame(record)).len())
        .sum();
    let exact = DatasetHistoryReplayBoundsV1 {
        max_prefix_records: 3,
        max_encoded_bytes: exact_bytes,
    };
    assert_eq!(
        must(writer.freeze_dataset_at_anchor(
            plan.clone(),
            anchor,
            &evidence,
            exact,
            /*now*/ 50
        )),
        receipt
    );
    for changed in [
        DatasetHistoryReplayBoundsV1 {
            max_prefix_records: 2,
            ..exact
        },
        DatasetHistoryReplayBoundsV1 {
            max_encoded_bytes: source_bytes,
            ..exact
        },
        DatasetHistoryReplayBoundsV1 {
            max_encoded_bytes: exact_bytes - 1,
            ..exact
        },
        DatasetHistoryReplayBoundsV1 {
            max_prefix_records: 0,
            ..exact
        },
        DatasetHistoryReplayBoundsV1 {
            max_prefix_records: usize::MAX,
            ..exact
        },
        DatasetHistoryReplayBoundsV1 {
            max_encoded_bytes: 0,
            ..exact
        },
        DatasetHistoryReplayBoundsV1 {
            max_encoded_bytes: usize::MAX,
            ..exact
        },
    ] {
        assert!(
            writer
                .freeze_dataset_at_anchor(plan.clone(), anchor, &evidence, changed, /*now*/ 50)
                .is_err()
        );
    }
    assert_eq!(state(&writer), before);
}

#[test]
fn historical_freeze_requires_original_signature_plan_and_current_time() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    must(append_episode(&mut writer, "original"));
    let (_, plan, evidence, anchor) = authorized_freeze(&writer);
    must(append_retrieval(&mut writer));
    let before = state(&writer);
    let mut bad_signature = evidence.clone();
    bad_signature.signature[0] ^= 1;
    assert!(matches!(
        writer.freeze_dataset_at_anchor(
            plan.clone(),
            anchor,
            &bad_signature,
            bounds(),
            /*now*/ 50
        ),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::InvalidSignature
        ))
    ));
    let mut bad_role = evidence.clone();
    bad_role.role = LearningEvidenceRoleV1::Generator;
    assert!(matches!(
        writer.freeze_dataset_at_anchor(plan.clone(), anchor, &bad_role, bounds(), /*now*/ 50),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::RoleMismatch
        ))
    ));
    for now in [19, 91] {
        assert!(matches!(
            writer.freeze_dataset_at_anchor(plan.clone(), anchor, &evidence, bounds(), now),
            Err(ProductionLedgerError::Evidence(
                SignedEvidenceError::ValidityWindow
            ))
        ));
    }
    for changed in [
        DatasetFreezePlanV2 {
            snapshot_id: id("forged-snapshot"),
            ..plan.clone()
        },
        DatasetFreezePlanV2 {
            inclusion_policy_digest: digest("forged-policy"),
            ..plan.clone()
        },
        DatasetFreezePlanV2 {
            objective_digest: digest("foreign-objective"),
            ..plan.clone()
        },
    ] {
        assert!(
            writer
                .freeze_dataset_at_anchor(changed, anchor, &evidence, bounds(), /*now*/ 50)
                .is_err()
        );
    }
    let foreign = Fixture::new();
    let mut other = foreign.writer();
    must(append_episode(&mut other, "other"));
    let (_, _, foreign_evidence, foreign_anchor) = authorized_freeze(&other);
    assert!(
        writer
            .freeze_dataset_at_anchor(
                plan.clone(),
                foreign_anchor,
                &foreign_evidence,
                bounds(),
                /*now*/ 50
            )
            .is_err()
    );
    assert!(matches!(
        writer.freeze_dataset_at_anchor(plan, anchor, &foreign_evidence, bounds(), /*now*/ 50),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::PayloadMismatch
        ))
    ));
    assert_eq!(state(&writer), before);
}

#[test]
fn historical_freeze_rechecks_current_trust_role_and_evaluator_revocation() {
    for change in ["credential", "role", "revoked"] {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        must(append_episode(&mut writer, "original"));
        let (_, plan, evidence, anchor) = authorized_freeze(&writer);
        let payload = must(dataset_freeze_signing_payload_v2(
            &must(writer.snapshot()),
            &plan,
        ));
        let root_key = trust_root_key();
        let root = LearningTrustRootV1 {
            root_id: id("learning-root"),
            scope_digest: digest("scope"),
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: 1,
            expires_at: 200,
            revoked_at: None,
        };
        let mut next = trust();
        let evaluator = must(
            next.signers
                .iter_mut()
                .find(|row| row.principal.principal_id == id("evaluator"))
                .ok_or("evaluator"),
        );
        match change {
            "credential" => {
                evaluator.principal.credential_chain_digest = digest("current-credential")
            }
            "role" => evaluator.roles = vec![LearningEvidenceRoleV1::Generator],
            "revoked" => evaluator.revoked_at = Some(40),
            _ => unreachable!("fixed test cases"),
        }
        let mut signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("trust-successor"),
                generation: 2,
                effective_at: 40,
                trust: next,
            },
            root_id: root.root_id.clone(),
            issued_at: 35,
            expires_at: 90,
            signature: [0; 64],
        };
        signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();
        must(writer.rotate_trust(&root, signed, /*now*/ 50));
        let before = state(&writer);
        assert!(matches!(
            writer.freeze_dataset_at_anchor(
                plan.clone(),
                anchor,
                &evidence,
                bounds(),
                /*now*/ 50
            ),
            Err(ProductionLedgerError::Evidence(
                SignedEvidenceError::ContextMismatch
            ))
        ));
        let current = sign_current(
            &writer,
            "evaluator",
            LearningEvidenceRoleV1::Evaluator,
            &payload,
        );
        let result =
            writer.freeze_dataset_at_anchor(plan, anchor, &current, bounds(), /*now*/ 50);
        match change {
            "credential" => assert_eq!(
                must(result).producer.credential_chain_digest,
                digest("current-credential")
            ),
            "role" => assert!(matches!(
                result,
                Err(ProductionLedgerError::Evidence(
                    SignedEvidenceError::RoleMismatch
                ))
            )),
            "revoked" => assert!(matches!(
                result,
                Err(ProductionLedgerError::Evidence(
                    SignedEvidenceError::Revoked
                ))
            )),
            _ => unreachable!("fixed test cases"),
        }
        assert_eq!(state(&writer), before);
    }
}

#[test]
fn historical_freeze_refuses_corrected_outcome_and_unlearned_sources() {
    for source in ["correction", "decision-original", "outcome-record-original"] {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        must(append_episode(&mut writer, "original"));
        let (receipt, plan, evidence, anchor) = authorized_freeze(&writer);
        let current = must(writer.witness_frontier()).anchor.chain_digest;
        if source == "correction" {
            let mut corrected = outcome(
                "corrected-record",
                "corrected-outcome",
                Some("outcome-original"),
                /*value*/ 240,
            );
            corrected.episode_id = id("episode-original");
            let signed = sign_current(
                &writer,
                "observer",
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&corrected),
            );
            must(writer.append_outcome(current, corrected, &signed, /*now*/ 50));
        } else {
            let request = UnlearningLineageRequestV1 {
                record_id: id("unlearning-record"),
                lineage_id: id("unlearning-lineage"),
                source_record_id: id(source),
                dataset_snapshot_id: receipt.snapshot.snapshot_id.clone(),
                dataset_digest: receipt.snapshot.dataset_digest,
                artifact_id: id("retained-artifact"),
                reason_digest: digest("withdrawal"),
            };
            let signed = sign_current(
                &writer,
                "privacy-owner",
                LearningEvidenceRoleV1::UnlearningAuthority,
                &unlearning_signing_payload_v1(&request),
            );
            must(writer.append_unlearning(current, request, &receipt, &signed, /*now*/ 50));
        }
        let before = state(&writer);
        assert!(matches!(
            writer.freeze_dataset_at_anchor(plan, anchor, &evidence, bounds(), /*now*/ 50),
            Err(ProductionLedgerError::Binding(
                "dataset source revoked, corrected or unavailable"
            ))
        ));
        assert_eq!(state(&writer), before);
    }
}

#[cfg(target_os = "linux")]
#[test]
fn historical_freeze_refuses_real_io_poison_and_unwitnessed_commit_until_owner_retry() {
    // Match the existing native durable-ledger Linux read-only-handle fault
    // control. Other platforms retain their original lock/I/O qualification.
    for target in ["ledger", "witness"] {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        must(append_episode(&mut writer, "original"));
        let (receipt, plan, evidence, anchor) = authorized_freeze(&writer);
        drop(writer);
        let ledger_file = if target == "ledger" {
            must(File::open(fixture.root.join("ledger")))
        } else {
            fixture.file("ledger")
        };
        let witness_file = if target == "witness" {
            must(File::open(fixture.root.join("witness")))
        } else {
            fixture.file("witness")
        };
        let ledger = must(DurableLedger::recover(
            ledger_file,
            binding(),
            /*max_records*/ 64,
            LedgerRecovery::Acknowledged(anchor),
        ));
        let witness = must(LedgerWitnessStore::recover(witness_file, binding()));
        let directory = fixture.directory();
        let mut writer = must(LedgerWriter::from_durable(
            ledger,
            witness,
            activated_trust(),
            &directory,
            &directory,
        ));
        assert!(append_retrieval(&mut writer).is_err());
        assert!(matches!(
            writer.freeze_dataset_at_anchor(
                plan.clone(),
                anchor,
                &evidence,
                bounds(),
                /*now*/ 50
            ),
            Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
        ));
        drop(writer);
        let mut recovered = reopen(&fixture, anchor);
        if target == "witness" {
            let before = state(&recovered);
            assert!(matches!(
                recovered.freeze_dataset_at_anchor(
                    plan.clone(),
                    anchor,
                    &evidence,
                    bounds(),
                    /*now*/ 50
                ),
                Err(ProductionLedgerError::WitnessLag)
            ));
            assert_eq!(state(&recovered), before);
            // Only the existing exact retry can reconcile this real committed
            // record. Historical freeze itself must never advance the witness.
            must(append_retrieval(&mut recovered));
        }
        assert_eq!(
            must(recovered.freeze_dataset_at_anchor(
                plan,
                anchor,
                &evidence,
                bounds(),
                /*now*/ 50
            )),
            receipt
        );
    }
}

#[test]
fn historical_freeze_replays_prefix_across_real_segments_after_owner_recovery() {
    let fixture = Fixture::new();
    for name in ["owner", "segment-0", "segment-1"] {
        drop(must(File::create(fixture.root.join(name))));
    }
    let limits = LedgerSegmentLimits {
        records: 8,
        bytes: 64 * 1024,
    };
    let ledger = must(SegmentedLedger::create(
        fixture.file("owner"),
        fixture.file("segment-0"),
        binding(),
        limits,
    ));
    let witness = must(LedgerWitnessStore::create(
        fixture.file("witness"),
        binding(),
    ));
    let directory = fixture.directory();
    let mut writer = must(LedgerWriter::from_segmented(
        ledger,
        witness,
        activated_trust(),
        &directory,
        &directory,
    ));
    must(append_episode(&mut writer, "first"));
    let first = must(writer.witness_frontier()).anchor;
    must(writer.rotate_segment(fixture.file("segment-1"), first, &directory));
    must(append_episode(&mut writer, "second"));
    let (receipt, plan, evidence, anchor) = authorized_freeze(&writer);
    must(append_retrieval(&mut writer));
    let checkpoint = must(must(writer.segmented_checkpoint()).ok_or("segmented checkpoint"));
    drop(writer);
    let ledger = must(SegmentedLedger::recover(
        fixture.file("owner"),
        vec![fixture.file("segment-0"), fixture.file("segment-1")],
        binding(),
        limits,
        checkpoint,
    ));
    let witness = must(LedgerWitnessStore::recover(
        fixture.file("witness"),
        binding(),
    ));
    let writer = must(LedgerWriter::from_segmented(
        ledger,
        witness,
        activated_trust(),
        &directory,
        &directory,
    ));
    let before = state(&writer);
    assert_eq!(
        must(writer.freeze_dataset_at_anchor(plan, anchor, &evidence, bounds(), /*now*/ 50)),
        receipt
    );
    assert_eq!(state(&writer), before);
}
