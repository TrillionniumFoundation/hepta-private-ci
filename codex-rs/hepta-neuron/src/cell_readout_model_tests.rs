use std::cell::Cell;
use std::rc::Rc;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use pretty_assertions::assert_eq;

use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::scope;
use crate::*;

type Calls = Rc<Cell<(usize, usize)>>;

// Host identity, resource counters and calibration are controlled fixture
// inputs. They are not measured RSS, empirical calibration or product grants.
struct Observer {
    facts: CellReadoutHostObservationV1,
    calls: Calls,
}
impl CellReadoutHostObserverV1 for Observer {
    fn begin(&mut self, _: &NeuronModelRequestV1) -> Result<(), NeuronModelError> {
        let (begin, finish) = self.calls.get();
        self.calls.set((begin + 1, finish));
        Ok(())
    }
    fn finish(
        &mut self,
        _: &NeuronModelRequestV1,
    ) -> Result<CellReadoutHostObservationV1, NeuronModelError> {
        let (begin, finish) = self.calls.get();
        self.calls.set((begin, finish + 1));
        Ok(self.facts.clone())
    }
}

fn artifact(weights: Vec<i64>) -> CellReadoutArtifactV1 {
    let mut runtime = definition().runtime;
    runtime.input_feature_dimension = 5;
    checked(CellReadoutArtifactV1::new(
        checked(canonical_shared_encoder_space_digest_v1(&runtime)).into_array(),
        (0..5).map(|j| format!("weight-{j}")).collect(),
        weights,
    ))
}

fn bound(a: &CellReadoutArtifactV1) -> CellDefinitionV1 {
    let mut def = definition();
    let digest = checked(a.digest());
    def.native.generation = checked(Generation::new(a.generation));
    def.native.model_digest = digest;
    def.runtime.generation = def.native.generation;
    def.runtime.head_digest = digest;
    def.runtime.weights_digest = digest;
    def.runtime.input_feature_dimension = 5;
    def.runtime.native_config_digest = checked(def.native.digest());
    def.runtime.model_manifest_digest = checked(cell_readout_reconstruction_manifest_v1(a));
    def.runtime.calibration.generation = def.native.generation;
    def.runtime.calibration.zero_confidence_error_q24 = 2 * Q;
    def.runtime.calibration.maximum_in_domain_error_q24 = 2 * Q;
    def.runtime.calibration.minimum_confidence_ppm = 700_000;
    def.runtime.calibration.maximum_ood_ppm = 750_000;
    def.runtime.resource_envelope.p95_latency_micros = 1_000_000;
    def.runtime.resource_envelope.p99_latency_micros = 1_000_000;
    def.bundle_digest = d(&format!("fixture-readout-bundle:{digest}"));
    def
}

fn facts(def: &CellDefinitionV1) -> CellReadoutHostObservationV1 {
    let r = &def.runtime;
    CellReadoutHostObservationV1 {
        runtime_tuple: NeuronModelRuntimeTupleV1 {
            model_id: r.model_id.clone(),
            model_manifest_digest: r.model_manifest_digest,
            weights_digest: r.weights_digest,
            tokenizer_digest: r.tokenizer_digest,
            preprocessor_digest: r.preprocessor_digest,
            quantization_digest: r.quantization_digest,
            runtime_digest: r.runtime_digest,
            device_digest: r.device_digest,
        },
        resident_bytes: 128,
        transient_allocation_bytes: 256,
        queue_age_micros: 3,
    }
}

fn request(def: &CellDefinitionV1, features: Vec<i64>) -> NeuronModelRequestV1 {
    NeuronModelRequestV1 {
        request_id: id("invocation"),
        config_id: def.runtime.config_id.clone(),
        generation: def.runtime.generation,
        model_id: def.runtime.model_id.clone(),
        encoder_digest: def.runtime.encoder_digest,
        head_digest: def.runtime.head_digest,
        weights_digest: def.runtime.weights_digest,
        input_digest: d("semantic-operation"),
        feature_vector_q24: features,
        expected_output_width: 5,
    }
}

struct Control {
    model: CellReadoutModelPortV1<Observer>,
    config_id: StableId,
    executions: usize,
}
impl NeuronInferenceControlPort for Control {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.executions += 1;
        let out = self.model.execute(&NeuronModelRequestV1 {
            request_id: r.request_id.clone(),
            config_id: self.config_id.clone(),
            generation: r.generation,
            model_id: r.model_id.clone(),
            encoder_digest: r.encoder_digest,
            head_digest: r.head_digest,
            weights_digest: r.weights_digest,
            input_digest: r.input_digest,
            feature_vector_q24: r.feature_vector_q24.clone(),
            expected_output_width: r.expected_output_width,
        })?;
        let runtime = out.runtime_receipt;
        build_neuron_feature_receipt_v1(
            r,
            NeuronModelRuntimeTupleV1 {
                model_id: runtime.model_id,
                model_manifest_digest: runtime.model_manifest_digest,
                weights_digest: runtime.weights_digest,
                tokenizer_digest: runtime.tokenizer_digest,
                preprocessor_digest: runtime.preprocessor_digest,
                quantization_digest: runtime.quantization_digest,
                runtime_digest: runtime.runtime_digest,
                device_digest: runtime.device_identity_digest,
            },
            NeuronFeatureObservationV1 {
                encoder_digest: out.encoder_digest,
                head_digest: out.head_digest,
                drive_q24: out.drive_q24,
                prediction_q24: out.prediction_q24,
                observed_memory_bytes: runtime.resident_bytes,
                transient_allocation_bytes: out.transient_allocation_bytes,
                queue_age_micros: out.queue_age_micros,
                latency_micros: runtime.latency_micros,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

fn control(
    a: &CellReadoutArtifactV1,
    def: &CellDefinitionV1,
    observed: CellReadoutHostObservationV1,
) -> (Control, Calls) {
    let calls = Rc::new(Cell::new((0, 0)));
    let model = checked(CellReadoutModelPortV1::from_bytes(
        def,
        &checked(a.to_bytes()),
        checked(a.digest()),
        Observer {
            facts: observed,
            calls: Rc::clone(&calls),
        },
    ));
    (
        Control {
            model,
            config_id: def.runtime.config_id.clone(),
            executions: 0,
        },
        calls,
    )
}

struct Encoder(Vec<i64>);
impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 {
            encoder_digest: r.encoder_digest,
            feature_vector_q24: self.0.clone(),
            consumed_bytes: r.observation.len(),
            truncated_bytes: 0,
        })
    }
}

fn admitted(def: &CellDefinitionV1) -> CellPartitionOwnerV1 {
    let mut owner = checked(CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    ));
    checked(owner.admit(scope("run1"), def, d("frontier"), /*writer_epoch*/ 1));
    owner
}

#[test]
fn trained_cold_weights_change_real_reconstruction_and_owner_decision() {
    let base = artifact(vec![0; 5]);
    let definition = bound(&base);
    let profile = CellReadoutFitProfileV1 {
        ridge_q24: Q,
        maximum_weight_delta_q24: Q,
        maximum_retention_delta_q24: 0,
    };
    let data = CellReadoutDatasetV1 {
        scope_digest: scope("run1").digest().into_array(),
        source_frontier: d("frontier").into_array(),
        source_receipt_digest: d("fixture-source").into_array(),
        credit_profile_digest: d("credit").into_array(),
        fit_profile_digest: checked(profile.digest()).into_array(),
        feature_schema: base.feature_schema,
        base_artifact: checked(base.digest()).into_array(),
        samples: vec![CellReadoutSampleV1 {
            sample_id: "training".to_owned(),
            features_q24: vec![Q; 5],
            targets_q24: vec![Q; 5],
        }],
        retention_probes: vec![CellReadoutProbeV1 {
            sample_id: "retention".to_owned(),
            features_q24: vec![0; 5],
        }],
    };
    let mut learner = checked(CellReadoutLearnerV1::new(
        &definition,
        base.clone(),
        data.clone(),
        profile,
    ));
    let parameters: Vec<_> = base.parameter_ids.iter().map(|name| id(name)).collect();
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    for parameter in &parameters {
        mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(parameter.as_str().as_bytes());
    }
    let update = CellUpdateRequestV1 {
        proposal_id: id("fit"),
        scope: scope("run1"),
        base_bundle_digest: definition.bundle_digest,
        source_frontier: d("frontier"),
        dataset_digest: checked(data.digest()),
        dataset_bytes: checked(data.to_bytes()).len() as u64,
        credit_profile_digest: d("credit"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: parameters,
        from_generation: definition.runtime.generation,
        candidate_generation: checked(definition.runtime.generation.next()),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 1_048_576,
            maximum_steps: 20,
            maximum_elapsed_micros: 10_000_000,
            maximum_working_bytes: learner.working_bytes_bound(),
        },
    };
    assert!(matches!(
        checked(learner.propose(&update)),
        CellUpdateOutcomeV1::Candidate(_)
    ));
    let candidate = checked(learner.candidate_artifact().cloned().ok_or("candidate"));
    assert_eq!(candidate.weights_q24, vec![Q / 2; 5]);
    for (a, predicted, confidence, selected) in [
        (&base, 0, 500_000, "abstain"),
        (&candidate, Q / 2, 750_000, "a"),
    ] {
        let def = bound(a);
        let mut owner = admitted(&def); // Fresh frozen generation, not an Adopt operation.
        let encoder = Encoder(vec![Q; 5]);
        let (mut control, calls) = control(a, &def, facts(&def));
        let prepared = checked(prepare_cell_step(
            &def,
            &owner,
            &encoder,
            input("run1"),
            /*now_micros*/ 10,
        ));
        let mut now = 10;
        let inferred = checked(infer_cell_with_clock(
            prepared,
            &mut owner,
            &mut control,
            || {
                now += 1;
                now
            },
        ));
        let proposal = checked(decide_cell(inferred, /*now_micros*/ 20));
        let receipt = checked(commit_cell_step(
            &mut owner, proposal, /*now_micros*/ 21,
        ));
        assert_eq!(
            (
                receipt.representation.drive_q24.clone(),
                receipt.representation.prediction_q24.clone()
            ),
            (vec![Q; 5], vec![predicted; 5])
        );
        assert_eq!(
            (
                receipt.confidence_ppm,
                receipt.selected_candidate.clone(),
                receipt.cost.queue_age_micros
            ),
            (confidence, id(selected), 4)
        );
        assert_eq!(checked(owner.pending_inference(&scope("run1"))), None);
        let replay = checked(enter_cell_step(
            &def,
            &owner,
            &encoder,
            input("run1"),
            /*now_micros*/ 30,
        ));
        assert!(matches!(replay, CellStepEntryV1::Replayed(found) if *found == receipt));
        assert_eq!((control.executions, calls.get()), (1, (1, 1)));
    }
}

#[test]
fn cold_port_uses_its_exact_coordinate_weights() {
    let mut a = artifact(vec![Q / 2, -Q, 0, 2 * Q, -Q / 2]);
    let def = bound(&a);
    let features = vec![Q, Q / 2, -Q, Q / 4, -Q];
    let (mut port, calls) = control(&a, &def, facts(&def));
    a.weights_q24.fill(/*value*/ 8 * Q); // Mutating a caller's DTO cannot replace cold weights.
    let output = checked(port.model.execute(&request(&def, features.clone())));
    assert_eq!(
        (output.drive_q24, output.prediction_q24),
        (features, vec![Q / 2, -Q / 2, 0, Q / 2, Q / 2])
    );
    assert_eq!(calls.get(), (1, 1));
}

#[test]
fn cold_load_requires_exact_pin_mapping_schema_and_generation() {
    let a = artifact(vec![Q / 2; 5]);
    let def = bound(&a);
    let bytes = checked(a.to_bytes());
    let mutations: [fn(&mut CellDefinitionV1); 7] = [
        |c| c.runtime.encoder_digest = d("other-schema"),
        |c| {
            c.runtime.head_digest = d("other-head");
            c.native.model_digest = c.runtime.head_digest;
            c.runtime.native_config_digest = checked(c.native.digest());
        },
        |c| c.runtime.weights_digest = d("other-weights"),
        |c| c.runtime.model_manifest_digest = d("old-profile"),
        |c| {
            c.runtime.generation = checked(Generation::new(/*value*/ 2));
            c.native.generation = c.runtime.generation;
            c.runtime.calibration.generation = c.runtime.generation;
            c.runtime.native_config_digest = checked(c.native.digest());
        },
        |c| c.runtime.input_feature_dimension = 4,
        |c| {
            c.runtime.state_width = 10;
            c.native.width = 10;
            c.runtime.native_config_digest = checked(c.native.digest());
        },
    ];
    for mutate in mutations {
        let mut changed = def.clone();
        mutate(&mut changed);
        checked(changed.semantic_digest());
        assert!(matches!(
            CellReadoutModelPortV1::from_bytes(
                &changed,
                &bytes,
                checked(a.digest()),
                Observer {
                    facts: facts(&def),
                    calls: Rc::default()
                }
            ),
            Err(NeuronModelError::Rejected)
        ));
    }
    for (wire, pin) in [
        (bytes.clone(), d("wrong-pin")),
        (
            [bytes.as_slice(), b" "].concat(),
            Digest32::of_bytes(&[bytes.as_slice(), b" "].concat()),
        ),
    ] {
        assert!(matches!(
            CellReadoutModelPortV1::from_bytes(
                &def,
                &wire,
                pin,
                Observer {
                    facts: facts(&def),
                    calls: Rc::default()
                }
            ),
            Err(NeuronModelError::Rejected)
        ));
    }
}

#[test]
fn request_binding_rejection_never_starts_forward() {
    let a = artifact(vec![Q / 2; 5]);
    let def = bound(&a);
    let (mut port, calls) = control(&a, &def, facts(&def));
    let mutations: [fn(&mut NeuronModelRequestV1); 10] = [
        |r| r.config_id = id("other-config"),
        |r| r.model_id = id("other-model"),
        |r| r.generation = checked(Generation::new(/*value*/ 2)),
        |r| r.encoder_digest = d("other-encoder"),
        |r| r.head_digest = d("other-head"),
        |r| r.weights_digest = d("other-weights"),
        |r| r.input_digest = Digest32::ZERO,
        |r| r.expected_output_width = 4,
        |r| r.feature_vector_q24.clear(),
        |r| r.feature_vector_q24[0] = i64::MIN,
    ];
    for mutate in mutations {
        let mut changed = request(&def, vec![Q; 5]);
        mutate(&mut changed);
        assert_eq!(
            port.model.execute(&changed),
            Err(NeuronModelError::Rejected)
        );
    }
    assert_eq!(calls.get(), (0, 0));
    assert!(port.model.execute(&request(&def, vec![Q; 5])).is_ok());
    assert_eq!(calls.get(), (1, 1));
}

#[test]
fn host_observed_runtime_tuple_must_match_frozen_binding() {
    let a = artifact(vec![Q / 2; 5]);
    let def = bound(&a);
    let mutations: [fn(&mut NeuronModelRuntimeTupleV1); 8] = [
        |t| t.model_id = id("wrong"),
        |t| t.model_manifest_digest = d("wrong"),
        |t| t.weights_digest = d("wrong"),
        |t| t.tokenizer_digest = d("wrong"),
        |t| t.preprocessor_digest = d("wrong"),
        |t| t.quantization_digest = d("wrong"),
        |t| t.runtime_digest = d("wrong"),
        |t| t.device_digest = d("wrong"),
    ];
    for mutate in mutations {
        let mut observed = facts(&def);
        mutate(&mut observed.runtime_tuple);
        let (mut port, calls) = control(&a, &def, observed);
        assert_eq!(
            port.model.execute(&request(&def, vec![Q; 5])),
            Err(NeuronModelError::Rejected)
        );
        assert_eq!(calls.get(), (1, 1));
    }
}

#[test]
fn actual_output_boundary_rejects_without_clipping_or_clearing_pending() {
    let a = artifact(vec![8 * Q; 5]);
    let def = bound(&a);
    assert_eq!(checked(a.evaluate(&[8 * Q; 5])), vec![64 * Q; 5]);
    let (mut port, _) = control(&a, &def, facts(&def));
    let out = checked(port.model.execute(&request(&def, vec![Q; 5])));
    assert_eq!(out.prediction_q24, vec![8 * Q; 5]);
    let (mut control, calls) = control(&a, &def, facts(&def));
    let mut owner = admitted(&def);
    let before = checked(owner.snapshot(&scope("run1")));
    let encoder = Encoder(vec![Q + 1; 5]);
    let prepared = checked(prepare_cell_step(
        &def,
        &owner,
        &encoder,
        input("run1"),
        /*now_micros*/ 10,
    ));
    assert!(matches!(
        infer_cell_with_clock(prepared, &mut owner, &mut control, || 12),
        Err(CellExecutionError::Backend(NeuronModelError::Rejected))
    ));
    assert_eq!(checked(owner.snapshot(&scope("run1"))), before);
    assert!(checked(owner.pending_inference(&scope("run1"))).is_some());
    assert!(matches!(
        enter_cell_step(
            &def,
            &owner,
            &encoder,
            input("run1"),
            /*now_micros*/ 20
        ),
        Err(CellExecutionError::InferencePending)
    ));
    assert_eq!((control.executions, calls.get()), (1, (1, 1)));
}

#[test]
fn existing_owner_deadline_and_resource_guards_remain_effective() {
    let a = artifact(vec![Q / 2; 5]);
    let def = bound(&a);
    let encoder = Encoder(vec![Q; 5]);
    let mut owner = admitted(&def);
    let (mut control, calls) = control(&a, &def, facts(&def));
    let prepared = checked(prepare_cell_step(
        &def,
        &owner,
        &encoder,
        input("run1"),
        /*now_micros*/ 10,
    ));
    let mut clock = 98;
    assert!(matches!(
        infer_cell_with_clock(prepared, &mut owner, &mut control, || {
            clock += 1;
            clock
        }),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!((control.executions, calls.get()), (0, (0, 0)));
    assert!(checked(owner.pending_inference(&scope("run1"))).is_some());
    for field in 0..3 {
        let mut observed = facts(&def);
        match field {
            0 => observed.resident_bytes = def.max_resident_bytes + 1,
            1 => {
                observed.transient_allocation_bytes =
                    def.runtime.resource_envelope.transient_allocation_bytes + 1
            }
            _ => observed.queue_age_micros = def.max_queue_age_micros + 1,
        }
        let expected = observed.clone();
        let (mut port, calls) = self::control(&a, &def, observed);
        let mut owner = admitted(&def);
        let prepared = checked(prepare_cell_step(
            &def,
            &owner,
            &encoder,
            input("run1"),
            /*now_micros*/ 10,
        ));
        let inferred = checked(infer_cell_with_clock(
            prepared,
            &mut owner,
            &mut port,
            || 12,
        ));
        let proposal = checked(decide_cell(inferred, /*now_micros*/ 20));
        let receipt = checked(commit_cell_step(
            &mut owner, proposal, /*now_micros*/ 21,
        ));
        assert_eq!(
            (
                receipt.selected_candidate,
                receipt.confidence_ppm,
                receipt.representation.prediction_q24.clone()
            ),
            (id("abstain"), 750_000, vec![Q / 2; 5])
        );
        assert_eq!(
            (
                receipt.cost.resident_bytes,
                receipt.cost.transient_allocation_bytes,
                receipt.cost.queue_age_micros
            ),
            (
                expected.resident_bytes,
                expected.transient_allocation_bytes,
                expected.queue_age_micros
            )
        );
        assert_eq!(calls.get(), (1, 1));
    }
}

#[test]
fn cold_weights_reject_recipe_changes_before_observer_contact() {
    let a = artifact(vec![Q / 2; 5]);
    let original = bound(&a);
    let bytes = checked(a.to_bytes());
    let mutations: [fn(&mut CellDefinitionV1); 4] = [
        |definition| definition.runtime.tokenizer_digest = d("new-tokenizer"),
        |definition| definition.runtime.preprocessor_digest = d("new-preprocessor"),
        |definition| {
            definition.runtime.normalization_digest = d("new-normalization");
            definition.native.normalization_digest = definition.runtime.normalization_digest;
            definition.runtime.native_config_digest = checked(definition.native.digest());
        },
        |definition| definition.runtime.quantization_digest = d("new-quantization"),
    ];
    for mutate in mutations {
        let mut changed = original.clone();
        mutate(&mut changed);
        checked(changed.semantic_digest());
        let calls = Calls::default();
        assert!(matches!(
            CellReadoutModelPortV1::from_bytes(
                &changed,
                &bytes,
                checked(a.digest()),
                Observer {
                    facts: facts(&changed),
                    calls: Rc::clone(&calls),
                },
            ),
            Err(NeuronModelError::Rejected)
        ));
        assert_eq!(calls.get(), (0, 0));
    }
    let (mut port, calls) = control(&a, &original, facts(&original));
    checked(port.model.execute(&request(&original, vec![Q; 5])));
    assert_eq!(calls.get(), (1, 1));
}
