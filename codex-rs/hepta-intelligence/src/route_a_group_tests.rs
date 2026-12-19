use super::RouteAGroupBoundsV1;
use super::RouteAGroupCostsV1;
use super::RouteAGroupHoldV1;
use super::RouteAGroupObservedSlotV1;
use super::RouteAGroupQueryV1;
use super::RouteAGroupRadiiV1;
use super::RouteAGroupRoleV1;
use super::assess_route_a_group_v1;
use super::route_a_group_frame_digest_v1;
use super::route_a_group_profile_digest_v1;
use codex_hepta_infer_core::*;
use codex_hepta_ndu::GroupNduSubjectV1;
use codex_hepta_ndu::GroupSubjectClassV1;
use codex_hepta_ndu::canonical_group_subject_binding_digest_v1;
use codex_hepta_ndu::decide_bound_group_continuation_v1;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::fs;
use std::fs::OpenOptions;
use std::sync::Arc;

const Q: i64 = 1 << 24;
fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("{error:?}"),
    }
}
fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}
fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn definition(cell: &str) -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(1)),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("model"),
        model_manifest_digest: d("manifest"),
        encoder_digest: d("encoder"),
        head_digest: native.model_digest,
        weights_digest: d("weights"),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: 2,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: id(cell),
        bundle_digest: d("bundle"),
        state_schema_digest: d("schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("b"),
                activation_index: 1,
                kind: CellCandidateKindV1::SlowPath,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 4,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 4096,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    }
}

struct Control {
    calls: usize,
    fail_third: bool,
}
impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        if self.fail_third && self.calls == 3 {
            return Err(NeuronModelError::Indeterminate);
        }
        Ok(checked(build_neuron_feature_receipt_v1(
            r,
            NeuronModelRuntimeTupleV1 {
                model_id: r.model_id.clone(),
                model_manifest_digest: d("manifest"),
                weights_digest: r.weights_digest,
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: r.encoder_digest,
                head_digest: r.head_digest,
                drive_q24: vec![Q, Q / 2, 0, 0, 0],
                prediction_q24: vec![0; 5],
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                queue_age_micros: 3,
                latency_micros: 20,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )))
    }
}

fn open_owner(
    dir: &tempfile::TempDir,
    role: &RouteAGroupRoleV1,
    input: &CellStepInputV1,
) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    let file = |name: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(dir.path().join(name)),
        )
    };
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: d("group fixture journal"),
            objective_digest: d("group fixture owner"),
        },
        role.definition.runtime.generation,
        64,
    ));
    checked(CellOwnerJournalV1::open(
        file("journal"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: input.scope.clone(),
            definition: role.definition.clone(),
            source_frontier: input.source_frontier,
            writer_epoch: 1,
        }],
        64,
    ))
}

struct Case {
    query: RouteAGroupQueryV1,
    slots: Vec<RouteAGroupObservedSlotV1>,
    journals: Vec<tempfile::TempDir>,
    control: Control,
}
fn run_case(values: [i64; 3], radii: [i64; 3], fail_third: bool) -> Case {
    let generation = checked(Generation::new(1));
    let projectors = ["text", "image", "audio", "video"]
        .into_iter()
        .map(|name| {
            let weights = vec![0; 4 * 768];
            let bias = vec![0; 4];
            let digest = canonical_modality_projector_digest_v1(
                &id(name),
                generation,
                768,
                4,
                &weights,
                &bias,
            );
            checked(ModalityProjectorV1::new(
                id(name),
                generation,
                digest,
                768,
                4,
                weights,
                bias,
            ))
        })
        .collect();
    let stem = checked(F32WordStemProfileV1::new(checked(
        MultimodalStemProjectionV1::new(generation, projectors),
    )));
    let raw = checked(stem.project(&[
        F32WordSlotV1::Present {
            modality_id: id("text"),
            kind: F32WordKindV1::Raw,
            source_digest: d("fixture raw"),
            producer_digest: d("declared fixture producer"),
            words: Arc::new([0; 768]),
        },
        F32WordSlotV1::Missing,
        F32WordSlotV1::Missing,
        F32WordSlotV1::Missing,
    ]));
    let mut slots = Vec::new();
    let mut roles = Vec::new();
    let mut journals = Vec::new();
    let mut inputs = Vec::new();
    let mut control = Control {
        calls: 0,
        fail_third,
    };
    for (index, candidate) in ["abstain", "a", "b"].iter().enumerate() {
        let mut def = definition(&format!("cell:{candidate}"));
        let base = checked(F32WordCellProfileV1::new(
            stem.clone(),
            [0, 0, 0],
            def.candidates
                .iter()
                .map(|c| c.candidate_id.clone())
                .collect(),
        ));
        let profile = checked(RouteAFrameProfileV1::new(base, 5));
        def.runtime.encoder_digest = profile.encoder_digest();
        def.runtime.input_feature_dimension = profile.feature_width();
        def.state_schema_digest = profile.state_schema_digest();
        let weights = vec![0; 5 * profile.feature_width()];
        let bias = vec![0, 0, 0, values[index], radii[index]];
        let head_digest = canonical_cell_head_digest_v1(
            &def.cell_id,
            generation,
            profile.encoder_digest(),
            profile.feature_width(),
            3,
            &weights,
            &bias,
            8 * Q,
        );
        let head = checked(CellHeadV1::new(
            def.cell_id.clone(),
            generation,
            profile.encoder_digest(),
            head_digest,
            profile.feature_width(),
            3,
            weights,
            bias,
            8 * Q,
        ));
        let bundle = checked(RouteACellBundleV1::new(profile, def, head));
        let template = CellStepInputV1 {
            operation_id: id("op"),
            scope: CellScopeV1 {
                agent_id: id("agent"),
                cell_id: bundle.definition().cell_id.clone(),
                run_id: id("group-run"),
                principal_digest: d("principal"),
            },
            source_frontier: d("frontier"),
            objective_digest: d("objective"),
            ndu_snapshot_digest: d("ndu"),
            monotonic_micros: 10,
            deadline_micros: 100,
            observation: vec![],
            candidates: bundle
                .definition()
                .candidates
                .iter()
                .map(|c| CellCandidateMaskV1 {
                    candidate_id: c.candidate_id.clone(),
                    allowed: true,
                })
                .collect(),
        };
        let bound = checked(bundle.bind(
            &raw,
            &template,
            &F32WordCellStateV1 {
                remaining_micros: 90,
                decoder: None,
                context: None,
                generated_prefix: None,
            },
        ));
        let role = RouteAGroupRoleV1 {
            candidate_id: id(candidate),
            definition: bundle.definition().clone(),
            scalar_head_digest: head_digest,
        };
        roles.push(role);
        journals.push(checked(tempfile::tempdir()));
        inputs.push(bound);
    }
    // Exact fixture: each continuation returns its constant bias; no utility fees.
    // Budget charges native latency plus queue, not total physical machine resources.
    let contract =
        b"finite constant returns; g=0; unit=1; comparison time [17,18); root-net".to_vec();
    let subject = GroupNduSubjectV1 {
        subject_id: "agent".into(),
        subject_class: GroupSubjectClassV1::Agent,
        group_id: "group".into(),
        generation: 1,
        objective_digest: d("objective"),
        encoder_digest: roles[0].definition.runtime.encoder_digest,
        utility_profile_digest: route_a_group_profile_digest_v1(&contract),
        resource_ceiling_micros: 1000,
    };
    let query = checked(RouteAGroupQueryV1::new(subject, roles, contract));
    for ((bound, role), dir) in inputs.into_iter().zip(&query.roles).zip(&journals) {
        let mut owner = open_owner(dir, role, bound.original().step_input());
        let mut times = [10, 11, 14, 15, 16].into_iter();
        let attempt = bound.execute(&mut owner, &mut control, || times.next().expect("clock"));
        slots.push(RouteAGroupObservedSlotV1 {
            input: bound,
            attempt,
        });
    }
    Case {
        query,
        slots,
        journals,
        control,
    }
}

fn statements(case: &Case) -> (RouteAGroupBoundsV1, RouteAGroupCostsV1) {
    let frame = route_a_group_frame_digest_v1(&case.slots[0]).expect("actual frame");
    (RouteAGroupBoundsV1 {
        query_digest: case.query.digest(), frame_digest: frame, valid_from_micros: 17, valid_until_micros: 18,
        radii: RouteAGroupRadiiV1::HeadUncertainty,
        coverage_document: b"Only this constant-return fixture: affine biases equal J; nonnegative head radii simultaneously cover all slots.".to_vec(),
    }, RouteAGroupCostsV1 {
        query_digest: case.query.digest(), frame_digest: frame,
        charged_micros: case.slots.iter().map(|slot| {
            let cost = &slot.attempt.result().as_ref().expect("success").cost;
            checked(cost.model_latency_micros.checked_add(cost.queue_age_micros).ok_or("overflow"))
        }).collect(),
        future_micros: vec![0, 1, 1],
        scope_document: b"Fixture sum of native latency plus queue per Cell as distinct charges; not complete physical resources.".to_vec(),
    })
}

#[test]
fn route_a_group_uses_actual_scalar_values_in_next_continuation_ranking() {
    for (values, expected) in [([0, 3 * Q / 4, Q / 4], "a"), ([0, Q / 4, 3 * Q / 4], "b")] {
        let case = run_case(values, [Q / 32, Q / 16, Q / 16], false);
        let before: Vec<_> = case
            .journals
            .iter()
            .map(|dir| checked(fs::read(dir.path().join("journal"))))
            .collect();
        let (bounds, costs) = statements(&case);
        assert_eq!(costs.charged_micros, vec![26, 26, 26]);
        let report = assess_route_a_group_v1(
            &case.query,
            case.slots.clone(),
            Some(bounds),
            Some(costs),
            17,
        );
        let assessed = report.outcome().as_ref().expect("conditional comparison");
        assert_eq!(assessed.decision().selected_candidate_id, expected);
        assert_eq!(assessed.decision().net_value_q32, 21 * (1_i64 << 32) / 32);
        assert_eq!(assessed.gap_upper_q32(), 1_u64 << 29);
        assert_eq!(report.authority(), AuthorityPosture::DENY_ALL);
        assert_eq!(assessed.budget().requested_future_micros, 1);
        assert_eq!(case.control.calls, 3);
        // Negative control: old Group does not rank these trace values.
        let mut trace = assessed.trace().clone();
        let old = trace.cells[1].value_q32;
        trace.cells[1].value_q32 = trace.cells[2].value_q32;
        trace.cells[2].value_q32 = old;
        let unchanged = checked(decide_bound_group_continuation_v1(
            case.query.subject(),
            &trace,
            assessed.candidates(),
            canonical_group_subject_binding_digest_v1(case.query.subject()),
        ));
        assert_eq!(unchanged.selected_candidate_id, expected);
        assert_ne!(unchanged.trace_digest, assessed.decision().trace_digest);
        for (dir, bytes) in case.journals.iter().zip(before) {
            assert_eq!(checked(fs::read(dir.path().join("journal"))), bytes);
        }
    }
}

#[test]
fn route_a_group_uncertainty_unknowns_and_pending_work_hold_without_redispatch() {
    let mut case = run_case([0, 3 * Q / 4, Q / 4], [Q / 32, Q, Q / 2], false);
    let (bounds, costs) = statements(&case);
    let report = assess_route_a_group_v1(
        &case.query,
        case.slots.clone(),
        Some(bounds.clone()),
        Some(costs.clone()),
        17,
    );
    let assessed = report.outcome().as_ref().expect("bounded baseline");
    assert_eq!(assessed.decision().selected_candidate_id, "abstain");
    assert_eq!(assessed.decision().net_value_q32, 0);
    assert_eq!(assessed.intervals_q32()[1][0], -(1_i64 << 30));
    assert_eq!(assessed.budget().requested_future_micros, 0);
    let unknown = assess_route_a_group_v1(
        &case.query,
        case.slots.clone(),
        None,
        Some(costs.clone()),
        17,
    );
    assert_eq!(unknown.outcome(), &Err(RouteAGroupHoldV1::UnknownBounds));
    let unknown = assess_route_a_group_v1(
        &case.query,
        case.slots.clone(),
        Some(bounds.clone()),
        None,
        17,
    );
    assert_eq!(unknown.outcome(), &Err(RouteAGroupHoldV1::UnknownCosts));
    let mut late_quote = costs.clone();
    late_quote.future_micros[1] = 84;
    let late = assess_route_a_group_v1(
        &case.query,
        case.slots.clone(),
        Some(bounds.clone()),
        Some(late_quote),
        17,
    );
    assert_eq!(late.outcome(), &Err(RouteAGroupHoldV1::InvalidCosts));
    let stale = assess_route_a_group_v1(
        &case.query,
        case.slots.clone(),
        Some(bounds),
        Some(costs),
        18,
    );
    assert_eq!(stale.outcome(), &Err(RouteAGroupHoldV1::InvalidBounds));
    let bound = case.slots[0].input.clone();
    let mut owner = open_owner(
        &case.journals[0],
        &case.query.roles[0],
        bound.original().step_input(),
    );
    let replay = bound.execute(&mut owner, &mut case.control, || 17);
    assert!(replay.replayed() && replay.observation().is_none());
    let mut replayed = case.slots.clone();
    replayed[0].attempt = replay;
    let held = assess_route_a_group_v1(&case.query, replayed, None, None, 17);
    assert_eq!(held.outcome(), &Err(RouteAGroupHoldV1::MissingObservation));
    assert_eq!(case.control.calls, 3);
    drop(owner);
    let mut failed = run_case([0, 3 * Q / 4, Q / 4], [0; 3], true);
    let report = assess_route_a_group_v1(&failed.query, failed.slots.clone(), None, None, 17);
    assert_eq!(report.outcome(), &Err(RouteAGroupHoldV1::OriginalCellError));
    assert_eq!(
        report.slots()[2].attempt.result(),
        &Err(CellExecutionError::Backend(NeuronModelError::Indeterminate))
    );
    assert_eq!(
        report.slots()[2]
            .attempt
            .observation()
            .expect("actual head")
            .native(),
        Some(&Err(NeuronModelError::Indeterminate))
    );
    assert!(report.costs().is_none());
    let bound = failed.slots[2].input.clone();
    let mut owner = open_owner(
        &failed.journals[2],
        &failed.query.roles[2],
        bound.original().step_input(),
    );
    assert!(checked(owner.pending_inference(&bound.original().step_input().scope)).is_some());
    let held = bound.execute(&mut owner, &mut failed.control, || 17);
    assert_eq!(held.result(), &Err(CellExecutionError::InferencePending));
    assert_eq!(failed.control.calls, 3);
}
