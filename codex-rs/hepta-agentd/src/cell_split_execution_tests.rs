    use super::*;
    use pretty_assertions::assert_eq;

    fn plan() -> CellSplitExecutionPlanV1 {
        CellSplitExecutionPlanV1 {
            split_id: "split-one".to_string(),
            scope_digest: "11".repeat(32),
            parent_generation: 7,
            child_generation: 8,
            parent_artifact_digest: "22".repeat(32),
            child_artifact_digest: "33".repeat(32),
            ndu_snapshot_digest: "44".repeat(32),
            route_fence_digest: "55".repeat(32),
            owner_ids: [
                "artifact-owner".to_string(),
                "migration-owner".to_string(),
                "cns-owner".to_string(),
                "supervisor-owner".to_string(),
            ],
        }
    }

    struct CurrentScope {
        expected_scope: StableId,
        control_revision: u64,
        current_digest: Digest32,
        current_objective: Digest32,
        current_ndu_snapshot: Digest32,
        route_fence_digest: Digest32,
        unavailable: bool,
    }

    impl CellSplitScopeSelectionAdmissionV1 for CurrentScope {
        type Error = &'static str;

        fn current_control_snapshot(
            &self,
            scope: &StableId,
        ) -> Result<CellSplitCurrentControlSnapshotV1, Self::Error> {
            if self.unavailable || scope != &self.expected_scope {
                Err("independent Control snapshot missing")
            } else {
                Ok(CellSplitCurrentControlSnapshotV1 {
                    control_revision: self.control_revision,
                    scope_digest: self.current_digest,
                    objective_digest: self.current_objective,
                    ndu_snapshot_digest: self.current_ndu_snapshot,
                })
            }
        }

        fn current_selected_route_fence_digest(
            &self,
            scope: &StableId,
            split_id: &StableId,
            parent_generation: u64,
            child_generation: u64,
        ) -> Result<Digest32, Self::Error> {
            if self.unavailable
                || scope != &self.expected_scope
                || split_id.as_str() != "split-one"
                || parent_generation != 7
                || child_generation != 8
            {
                Err("independent CNS binding unavailable")
            } else {
                Ok(self.route_fence_digest)
            }
        }

        fn verify_current_selection(
            &self,
            _scope: &StableId,
            _split_id: &StableId,
            _selected: &VerifiedSelfEvolutionSelectionV1,
        ) -> Result<(), Self::Error> {
            Err("fixture never issues Selector approval")
        }
    }

    #[test]
    fn scope_bound_admission_rejects_cross_scope_ndu_and_scope_frontier_drift() {
        let requested = StableId::new("scope-a").expect("scope");
        let other = StableId::new("scope-b").expect("other scope");
        let current = CurrentScope {
            expected_scope: requested.clone(),
            control_revision: 11,
            current_digest: Digest32::from_array([0x11; 32]),
            current_objective: Digest32::from_array([0x66; 32]),
            current_ndu_snapshot: Digest32::from_array([0x44; 32]),
            route_fence_digest: Digest32::from_array([0x55; 32]),
            unavailable: false,
        };
        let frozen = plan();
        let objective = Digest32::from_array([0x66; 32]);
        assert!(
            validate_current_control_binding(&frozen, &requested, &requested, objective, &current)
                .is_ok()
        );
        assert!(
            validate_current_control_binding(&frozen, &requested, &other, objective, &current)
                .is_err(),
            "a signed NDU snapshot for another scope must not prepare an intent"
        );
        let changed = CurrentScope {
            current_digest: Digest32::from_array([0x77; 32]),
            ..current
        };
        assert!(
            validate_current_control_binding(&frozen, &requested, &requested, objective, &changed)
                .is_err(),
            "a previous Control scope digest is not a current binding"
        );
        let unavailable = CurrentScope {
            unavailable: true,
            ..changed
        };
        assert!(
            validate_current_control_binding(
                &frozen,
                &requested,
                &requested,
                objective,
                &unavailable,
            )
            .is_err(),
            "loss of live scope authority fails closed"
        );
    }

    #[test]
    fn current_selected_route_fence_must_match_frozen_generation() {
        let scope = StableId::new("scope-a").expect("scope");
        let split_id = StableId::new("split-one").expect("split");
        let plan = plan();
        let current = CurrentScope {
            expected_scope: scope.clone(),
            control_revision: 11,
            current_digest: Digest32::from_array([0x11; 32]),
            current_objective: Digest32::from_array([0x66; 32]),
            current_ndu_snapshot: Digest32::from_array([0x44; 32]),
            route_fence_digest: Digest32::from_array([0x55; 32]),
            unavailable: false,
        };
        assert!(validate_selected_route_binding(&plan, &scope, &split_id, &current).is_ok());

        let another_split = StableId::new("different-split").expect("other split");
        assert!(validate_selected_route_binding(&plan, &scope, &another_split, &current).is_err());
        let another_generation = CellSplitExecutionPlanV1 {
            child_generation: 9,
            ..plan.clone()
        };
        assert!(
            validate_selected_route_binding(&another_generation, &scope, &split_id, &current)
                .is_err()
        );
        let stale = CurrentScope {
            route_fence_digest: Digest32::from_array([0x66; 32]),
            ..current
        };
        assert!(validate_selected_route_binding(&plan, &scope, &split_id, &stale).is_err());
        let zero = CurrentScope {
            route_fence_digest: Digest32::ZERO,
            ..stale
        };
        assert!(validate_selected_route_binding(&plan, &scope, &split_id, &zero).is_err());
        let missing = CurrentScope {
            unavailable: true,
            ..zero
        };
        assert!(validate_selected_route_binding(&plan, &scope, &split_id, &missing).is_err());
    }

    #[test]
    fn atomic_control_snapshot_fences_objective_ndu_and_aba_revision() {
        let scope = StableId::new("scope-a").expect("scope");
        let frozen = plan();
        let objective = Digest32::from_array([0x66; 32]);
        let original = CurrentScope {
            expected_scope: scope.clone(),
            control_revision: 11,
            current_digest: Digest32::from_array([0x11; 32]),
            current_objective: objective,
            current_ndu_snapshot: Digest32::from_array([0x44; 32]),
            route_fence_digest: Digest32::from_array([0x55; 32]),
            unavailable: false,
        };
        let observe = |owner: &CurrentScope| {
            validate_current_control_binding(&frozen, &scope, &scope, objective, owner)
        };
        let before = observe(&original).expect("current Control");
        assert!(ensure_control_frontier_unchanged(before, before).is_ok());

        let altered_objective = CurrentScope {
            current_objective: Digest32::from_array([0x77; 32]),
            ..original
        };
        assert!(observe(&altered_objective).is_err());
        let altered_ndu = CurrentScope {
            current_objective: objective,
            current_ndu_snapshot: Digest32::from_array([0x88; 32]),
            ..altered_objective
        };
        assert!(observe(&altered_ndu).is_err());

        // Digests may return to their old values after an authority change.
        // Do not treat a different Control revision as the same selection.
        let advanced_revision = CurrentScope {
            control_revision: 12,
            current_ndu_snapshot: Digest32::from_array([0x44; 32]),
            ..altered_ndu
        };
        let after = observe(&advanced_revision).expect("unchanged digest, newer revision");
        assert!(ensure_control_frontier_unchanged(before, after).is_err());

        let missing_revision = CurrentScope {
            control_revision: 0,
            ..advanced_revision
        };
        assert!(observe(&missing_revision).is_err());
    }

    #[test]
    fn independently_selected_lineage_must_match_every_frozen_identity() {
        let selected = plan();
        let assert_selection = |plan: &CellSplitExecutionPlanV1| {
            validate_selected_plan_lineage(
                plan,
                "split-one",
                /*predecessor_generation*/ 7,
                /*successor_generation*/ 8,
                &"22".repeat(32),
                &"33".repeat(32),
                &"44".repeat(32),
            )
        };
        assert!(assert_selection(&selected).is_ok());

        let mut changed = selected.clone();
        changed.split_id = "other-split".to_string();
        assert!(assert_selection(&changed).is_err());

        changed = selected.clone();
        changed.parent_generation = 6;
        assert!(assert_selection(&changed).is_err());

        changed = selected.clone();
        changed.child_generation = 9;
        assert!(assert_selection(&changed).is_err());

        changed = selected.clone();
        changed.parent_artifact_digest = "aa".repeat(32);
        assert!(assert_selection(&changed).is_err());

        changed = selected.clone();
        changed.child_artifact_digest = "bb".repeat(32);
        assert!(assert_selection(&changed).is_err());

        changed = selected;
        changed.ndu_snapshot_digest = "cc".repeat(32);
        assert!(assert_selection(&changed).is_err());
    }

    fn evidence_transcript_fixture() -> CellSplitExecutionTranscriptV1 {
        use codex_hepta_operator_acceptance::CellSplitExecutionIntentV1;
        use codex_hepta_operator_acceptance::CellSplitExecutionReceiptV1;

        let frozen = plan();
        let digest = frozen.digest().expect("frozen plan");
        let steps = [
            CellSplitExecutionStepV1::ArtifactCas,
            CellSplitExecutionStepV1::ChildStateMigration,
            CellSplitExecutionStepV1::CnsRouteCutover,
            CellSplitExecutionStepV1::SupervisorGenerationFence,
        ];
        let receipts = steps
            .iter()
            .enumerate()
            .map(|(index, step)| CellSplitExecutionReceiptV1 {
                intent: CellSplitExecutionIntentV1 {
                    schema: "hepta.learning.cell-split.execution-owner.v1".into(),
                    plan_digest: digest.clone(),
                    step: *step,
                    owner_id: frozen.owner_ids[index].clone(),
                    idempotency_key: format!("{:02x}", index + 1).repeat(32),
                    previous_receipt_digest: "66".repeat(32),
                },
                owner_sequence: index as u64 + 1,
                output_digest: "77".repeat(32),
                owner_receipt_bytes: Vec::new(),
                owner_signature_bytes: Vec::new(),
                receipt_digest: "88".repeat(32),
            })
            .collect();
        CellSplitExecutionTranscriptV1 {
            plan: frozen,
            receipts,
            transcript_digest: "99".repeat(32),
        }
    }

    #[test]
    fn original_evidence_actor_adapter_never_invents_uncommitted_split_metrics() {
        use codex_hepta_types::PhaseMetricEventV1;
        use codex_hepta_types::PhaseMetricKindV1;
        use codex_hepta_types::PhaseMetricSinkV1 as _;
        use std::os::unix::fs::PermissionsExt as _;

        let dir = tempfile::tempdir().expect("private original Evidence owner");
        std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o700))
            .expect("owner-only journal directory");
        let sink = DurablePhaseMetricSinkV1::open(
            dir.path().join("original-split-metrics.wal"),
            /*capacity*/ 8,
            /*group_size*/ 4,
            /*flush_interval_ms*/ 60_000,
        )
        .expect("original Evidence Writer");
        let transcript = evidence_transcript_fixture();
        let event = PhaseMetricEventV1 {
            scope_digest: Digest32::from_array([0x11; 32]),
            operation_digest: Digest32::from_array([0x01; 32]),
            phase: PhaseMetricKindV1::Cas,
            latency_micros: 1,
            succeeded: true,
        };
        sink.record(event).expect("queued original CAS metric");
        assert_eq!(
            read_original_cell_split_metric_candidate_v1(&sink, &transcript, /*step_index*/ 0)
                .unwrap(),
            None,
            "unflushed original WAL sample is not independent Evidence"
        );
        sink.flush()
            .expect("real original WAL and F1 fsync barriers");
        let binding =
            read_original_cell_split_metric_candidate_v1(&sink, &transcript, /*step_index*/ 0)
                .expect("original readback")
                .expect("one committed CAS metric");
        assert_eq!(binding.phase, 3);
        assert_eq!(binding.matching_rows, 1);
        assert_eq!(binding.first_group_sequence, 1);
        assert_eq!(binding.last_group_sequence, 1);
        assert_eq!(binding.terminal_group_sequence, 1);
        assert_eq!(binding.operation_digest, "01".repeat(32));
        assert_eq!(binding.scope_digest, transcript.plan.scope_digest);
        assert_eq!(
            read_original_cell_split_metric_candidate_v1(&sink, &transcript, /*step_index*/ 2)
                .unwrap(),
            None,
            "one CAS metric cannot justify an unrelated CNS effect"
        );
        sink.record(event)
            .expect("duplicated telemetry is not a second CAS");
        sink.flush().expect("second original durable metric group");
        assert!(
            read_original_cell_split_metric_candidate_v1(&sink, &transcript, /*step_index*/ 0)
                .is_err(),
            "duplicate successful CAS samples must never qualify one original effect"
        );
        assert!(
            sink.healthy(),
            "a well-formed duplicate is not WAL corruption"
        );
    }

    #[test]
    fn original_evidence_adapter_denies_invalid_or_cross_bound_transcripts_before_io() {
        use std::os::unix::fs::PermissionsExt as _;

        let dir = tempfile::tempdir().expect("private original Evidence owner");
        std::fs::set_permissions(dir.path(), std::fs::Permissions::from_mode(0o700))
            .expect("owner-only journal directory");
        let sink = DurablePhaseMetricSinkV1::open(
            dir.path().join("frozen-metrics.wal"),
            /*capacity*/ 8,
            /*group_size*/ 2,
            /*flush_interval_ms*/ 60_000,
        )
        .expect("original Evidence Writer");
        let mut forged = evidence_transcript_fixture();
        forged.receipts[0].intent.idempotency_key = "00".repeat(32);
        assert!(
            read_original_cell_split_metric_candidate_v1(&sink, &forged, /*step_index*/ 0).is_err()
        );
        let mut cross_bound = evidence_transcript_fixture();
        cross_bound.receipts[0].intent.owner_id = "unexpected-owner".into();
        assert!(
            read_original_cell_split_metric_candidate_v1(
                &sink,
                &cross_bound,
                /*step_index*/ 0
            )
            .is_err()
        );
        let mut missing = evidence_transcript_fixture();
        missing.receipts.pop();
        assert!(
            read_original_cell_split_metric_candidate_v1(&sink, &missing, /*step_index*/ 0)
                .is_err()
        );
        assert!(
            read_original_cell_split_metric_candidate_v1(
                &sink,
                &evidence_transcript_fixture(),
                /*step_index*/ 4,
            )
            .is_err()
        );
        assert!(
            sink.healthy(),
            "rejected read-only callers do not poison Evidence"
        );
    }
