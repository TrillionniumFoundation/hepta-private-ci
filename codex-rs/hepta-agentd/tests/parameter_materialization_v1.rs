//! Synthetic numeric proposals only: these tests do not manufacture owner
//! admission, independent feedback, publication, selection, or final-use grants.

use codex_hepta_agentd::ParameterMaterializationErrorV1 as Error;
use codex_hepta_agentd::ParameterMaterializationInputV1;
use codex_hepta_agentd::ParameterMaterializationOutcomeV1;
use codex_hepta_agentd::ParameterMaterializerV1;
use codex_hepta_agentd::materialize_parameter_candidate_v1;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_worker_host::SEQUENCE_HEAD_BIAS_LAYER_V1;
use codex_hepta_infer_worker_host::SEQUENCE_HEAD_BIAS_PARAMETER_V1;
use codex_hepta_infer_worker_host::SequenceHeadBiasMaterializerV1;
use codex_hepta_infer_worker_host::model_worker::SequenceAttentionPolicyV3;
use codex_hepta_infer_worker_host::model_worker::SequenceCellHeadV3;
use codex_hepta_infer_worker_host::model_worker::SequenceHeadBindingV3;
use codex_hepta_infer_worker_host::model_worker::SequenceHeadParametersV3;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_plasticity::LayerNormDenominatorV2;
use codex_hepta_plasticity::ParameterCandidateKindV2;
use codex_hepta_plasticity::ParameterCandidateRequestV2;
use codex_hepta_plasticity::ParameterDeltaV2;
use codex_hepta_plasticity::ParameterGeneratorProfileV3;
use codex_hepta_plasticity::ParameterMutationRuleV1;
use codex_hepta_plasticity::ParameterMutationSurfaceV1;
use codex_hepta_plasticity::ParameterPlasticitySignalV3;
use codex_hepta_plasticity::ParameterProposalRequestV2;
use codex_hepta_plasticity::ParameterProposalV2;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::build_parameter_mutation_policy_v1;
use codex_hepta_plasticity::generate_parameter_candidates_v3;
use codex_hepta_plasticity::propose_v2;
use codex_hepta_plasticity::verify_generated_parameter_candidates_v3;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q24: i64 = 1 << 24;
const NOW: u64 = 10;
// Independent integer sum of squares of the eight fixture weights in Q32.
const WEIGHTS_NORM_Q64: u128 = 24_595_283_464_977_121_280;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[derive(Clone)]
struct Fixture {
    head: SequenceCellHeadV3,
    bytes: Vec<u8>,
    manifest: ArtifactManifest,
    v2: ValidatedArtifactManifestV2,
    norm: u128,
}

impl Fixture {
    fn new(bias_q24: i64) -> Self {
        let head = SequenceCellHeadV3::new(
            SequenceHeadBindingV3 {
                cell_id: id("reader"),
                encoder_digest: digest("encoder"),
                tokenizer_digest: digest("tokenizer"),
                normalizer_digest: digest("normalizer"),
                quantization_digest: digest("quantization"),
                preprocessing_digest: digest("preprocessing"),
                adapter_digest: digest("adapter"),
                modality: FeatureModalityV3::Text,
                attention: SequenceAttentionPolicyV3::Causal,
            },
            SequenceHeadParametersV3 {
                query_q24: vec![Q24, -Q24 / 2],
                key_q24: vec![-Q24 / 4, Q24 / 8],
                value_q24: vec![Q24 / 16, -Q24 / 32],
                local_q24: vec![-Q24 / 64, Q24 / 128],
                bias_q24,
            },
        )
        .expect("fixture head");
        let bytes = head.to_canonical_bytes_v1();
        let v2 = validate_artifact_manifest_v2(
            LearningArtifactManifestV2 {
                artifact_id: id("baseline-artifact"),
                kind: ArtifactKind::Parameters,
                generation: Generation::new(/*value*/ 7).expect("generation"),
                provenance_mode: ProvenanceModeV1::DatasetIndependent,
                source_dataset_digests: vec![],
                lineage_digests: vec![digest("lineage")],
                predecessor_ids: vec![id("predecessor")],
                rollback_predecessor: Some(id("predecessor")),
                bytes_digest: head.digest(),
                encoded_size_bytes: bytes.len() as u64,
                training_code_digest: digest("training"),
                runtime_tuple_digest: digest("runtime"),
                device_profile_digest: digest("device"),
                objective_class_digest: digest("objective"),
                compatibility_digest: digest("compatibility"),
                schema_profile_digest: digest("schema"),
                normalization_digest: digest("normalization"),
                producer_id: id("producer"),
                created_at: 1,
                expires_at: 1000,
            },
            NOW,
        )
        .expect("fixture manifest");
        let manifest = ArtifactManifest {
            artifact_id: v2.manifest.artifact_id.clone(),
            kind: v2.manifest.kind,
            generation: v2.manifest.generation,
            predecessor_id: Some(id("predecessor")),
            content_digest: v2.manifest.bytes_digest,
            objective_digest: v2.manifest.objective_class_digest,
            support_digest: v2.manifest_digest,
            producer_id: v2.manifest.producer_id.clone(),
            compatibility_digest: v2.manifest.compatibility_digest,
            encoded_size_bytes: v2.manifest.encoded_size_bytes,
        };
        let bias_q32 = (i128::from(bias_q24) * 256).unsigned_abs();
        Self {
            head,
            bytes,
            manifest,
            v2,
            norm: WEIGHTS_NORM_Q64 + bias_q32 * bias_q32,
        }
    }

    fn with_payload(&self, bytes: Vec<u8>) -> Self {
        let mut fixture = self.clone();
        fixture.bytes = bytes;
        fixture.v2.manifest.bytes_digest = Digest32::of_bytes(&fixture.bytes);
        fixture.v2.manifest.encoded_size_bytes = fixture.bytes.len() as u64;
        fixture.v2 = validate_artifact_manifest_v2(fixture.v2.manifest, NOW).expect("manifest");
        fixture.manifest.content_digest = fixture.v2.manifest.bytes_digest;
        fixture.manifest.encoded_size_bytes = fixture.v2.manifest.encoded_size_bytes;
        fixture.manifest.support_digest = fixture.v2.manifest_digest;
        fixture
    }

    fn request(&self, raw_delta: i64) -> ParameterProposalRequestV2 {
        ParameterProposalRequestV2 {
            proposal_id: id("numeric-proposal"),
            proposer_id: id("numeric-proposer"),
            evaluator_id: id("numeric-evaluator"),
            selected_artifact_digest: self.manifest.content_digest,
            window: ProposalWindowV2 {
                window_id: id("window"),
                window_digest: digest("window"),
            },
            baseline_generation: self.manifest.generation,
            candidate_generation: self.manifest.generation.next().expect("next generation"),
            dataset_digest: digest("dataset"),
            update_rule_digest: digest("update-rule"),
            modulator_digest: digest("modulator"),
            modulator_broadcast_digest: digest("broadcast"),
            eligibility_digest: digest("eligibility"),
            evaluation_digest: digest("evaluation"),
            rollback_predecessor_digest: self.manifest.content_digest,
            norm_layers: vec![LayerNormDenominatorV2 {
                layer_id: id(SEQUENCE_HEAD_BIAS_LAYER_V1),
                baseline_squared_l2_raw_q64: self.norm,
            }],
            candidates: vec![
                ParameterCandidateRequestV2 {
                    candidate_id: id("no-change"),
                    kind: ParameterCandidateKindV2::NoChange,
                    parameter_deltas: vec![],
                },
                ParameterCandidateRequestV2 {
                    candidate_id: id("update"),
                    kind: ParameterCandidateKindV2::Update,
                    parameter_deltas: vec![ParameterDeltaV2 {
                        layer_id: id(SEQUENCE_HEAD_BIAS_LAYER_V1),
                        parameter_id: id(SEQUENCE_HEAD_BIAS_PARAMETER_V1),
                        delta: FixedQ32::from_raw(raw_delta),
                        lower_bound: FixedQ32::from_raw(/*raw*/ -1024),
                        upper_bound: FixedQ32::from_raw(/*raw*/ 1024),
                        evidence_digest: digest("numeric-evidence"),
                    }],
                },
            ],
        }
    }

    fn input<'a>(
        &'a self,
        proposal: &'a ParameterProposalV2,
        candidate: &str,
    ) -> Result<ParameterMaterializationInputV1<'a>, Error> {
        ParameterMaterializationInputV1::new(
            proposal,
            proposal.proposal_digest,
            &id(candidate),
            &self.manifest,
            &self.v2,
            &self.bytes,
            NOW,
        )
    }

    fn generator_profile(
        &self,
        eligibility_q24: i64,
        modulator_sign: i64,
        scale: FixedQ32,
    ) -> ParameterGeneratorProfileV3 {
        let request = self.request(/*raw_delta*/ 256);
        let lower_bound = FixedQ32::from_raw(/*raw*/ -3 * 256);
        let upper_bound = FixedQ32::from_raw(/*raw*/ 3 * 256);
        let layer_id = id(SEQUENCE_HEAD_BIAS_LAYER_V1);
        let parameter_id = id(SEQUENCE_HEAD_BIAS_PARAMETER_V1);
        let mutation_policy = build_parameter_mutation_policy_v1(
            id("numeric-bias-policy"),
            digest("numeric-bias-grammar"),
            request.selected_artifact_digest,
            request.window.clone(),
            vec![ParameterMutationRuleV1 {
                parameter_id: parameter_id.clone(),
                layer_id: layer_id.clone(),
                surface: ParameterMutationSurfaceV1::LearnableParameter,
                minimum_delta: lower_bound,
                maximum_delta: upper_bound,
            }],
        )
        .expect("numeric mutation policy");
        ParameterGeneratorProfileV3 {
            selected_artifact_digest: request.selected_artifact_digest,
            window: request.window,
            norm_layers: request.norm_layers,
            mutation_policy,
            update_scales: vec![scale],
            signals: vec![ParameterPlasticitySignalV3 {
                layer_id,
                parameter_id,
                eligibility: FixedQ32::from_raw(eligibility_q24 * 256),
                modulator: FixedQ32::from_raw(modulator_sign * FixedQ32::ONE.raw()),
                learning_rate: FixedQ32::ONE,
                lower_bound,
                upper_bound,
                evidence_digest: digest("numeric-evidence"),
            }],
        }
    }

    fn materialize(
        &self,
        proposal: &ParameterProposalV2,
        candidate: &str,
    ) -> Result<ParameterMaterializationOutcomeV1, Error> {
        materialize_parameter_candidate_v1(
            &SequenceHeadBiasMaterializerV1::new(id("reader")),
            self.input(proposal, candidate)?,
        )
    }
}

#[test]
fn exact_bias_materialization_preserves_every_other_byte_and_binds_receipt() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let proposal = propose_v2(fixture.request(/*raw_delta*/ 256)).expect("proposal");
    let output = fixture
        .materialize(&proposal, "update")
        .expect("materialize");
    let expected = Fixture::new(/*bias_q24*/ 1);
    assert_eq!(output.payload(), expected.bytes.as_slice());
    assert_eq!(
        SequenceCellHeadV3::from_canonical_bytes_v1(output.payload()).expect("canonical output"),
        expected.head
    );
    let bias_offset = fixture.bytes.len() - 8;
    assert_eq!(
        output.payload()[..bias_offset],
        fixture.bytes[..bias_offset]
    );
    let receipt = output.receipt();
    assert_eq!(
        (
            receipt.proposal_digest(),
            receipt.candidate_id(),
            receipt.candidate_kind(),
            receipt.norm_profile_digest(),
            receipt.baseline_artifact_id(),
            receipt.baseline_manifest_digest(),
        ),
        (
            proposal.proposal_digest,
            &id("update"),
            ParameterCandidateKindV2::Update,
            proposal.norm_profile.profile_digest,
            &fixture.manifest.artifact_id,
            fixture.v2.manifest_digest,
        )
    );
    assert_eq!(
        (
            receipt.baseline_content_digest(),
            receipt.baseline_generation(),
            receipt.output_digest(),
            receipt.output_generation(),
            receipt.encoded_size_bytes(),
            receipt.authority(),
        ),
        (
            fixture.head.digest(),
            fixture.manifest.generation,
            expected.head.digest(),
            fixture.manifest.generation.next().expect("next"),
            expected.bytes.len() as u64,
            AuthorityPosture::DENY_ALL,
        )
    );
}

#[test]
fn no_change_retains_baseline_bytes_digest_and_generation() {
    let fixture = Fixture::new(/*bias_q24*/ -1);
    let proposal = propose_v2(fixture.request(/*raw_delta*/ 256)).expect("proposal");
    let output = fixture
        .materialize(&proposal, "no-change")
        .expect("no change");
    assert_eq!(output.payload(), fixture.bytes.as_slice());
    assert_eq!(
        (
            output.receipt().candidate_id(),
            output.receipt().candidate_kind(),
            output.receipt().output_digest(),
            output.receipt().output_generation(),
            output.receipt().authority(),
        ),
        (
            &id("no-change"),
            ParameterCandidateKindV2::NoChange,
            fixture.head.digest(),
            fixture.manifest.generation,
            AuthorityPosture::DENY_ALL,
        )
    );
}

#[test]
fn independently_valid_proposals_cannot_supply_false_norm_denominators() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    for denominator in [fixture.norm - 1, fixture.norm + 1] {
        let mut request = fixture.request(/*raw_delta*/ 256);
        request.norm_layers[0].baseline_squared_l2_raw_q64 = denominator;
        let proposal = propose_v2(request).expect("structurally valid proposal");
        assert_eq!(
            fixture.materialize(&proposal, "update"),
            Err(Error::NormMismatch)
        );
        assert_eq!(
            fixture.materialize(&proposal, "no-change"),
            Err(Error::NormMismatch)
        );
    }
    let mut request = fixture.request(/*raw_delta*/ 256);
    request.norm_layers.push(LayerNormDenominatorV2 {
        layer_id: id("extra-layer"),
        baseline_squared_l2_raw_q64: fixture.norm,
    });
    let proposal = propose_v2(request).expect("valid extra layer");
    assert_eq!(
        fixture.materialize(&proposal, "update"),
        Err(Error::NormMismatch)
    );
}

#[test]
fn selected_update_must_be_exactly_the_fixed_bias_coordinate() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let mut request = fixture.request(/*raw_delta*/ 256);
    request.candidates[1].parameter_deltas[0].parameter_id = id("sequence-head-v3.query.0");
    let wrong_coordinate = propose_v2(request.clone()).expect("valid generic coordinate");
    assert_eq!(
        fixture.materialize(&wrong_coordinate, "update"),
        Err(Error::UnsupportedCoordinate)
    );
    let second = fixture.request(/*raw_delta*/ 256).candidates[1].parameter_deltas[0].clone();
    request.candidates[1].parameter_deltas.push(second);
    let multiple = propose_v2(request).expect("valid generic coordinates");
    assert_eq!(
        fixture.materialize(&multiple, "update"),
        Err(Error::UnsupportedCoordinate)
    );
}

#[test]
fn full_verifier_rejects_tampering_before_materialization() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let proposal = propose_v2(fixture.request(/*raw_delta*/ 256)).expect("proposal");
    let mut changed_header = proposal.clone();
    changed_header.evaluation_digest = digest("different-evaluation");
    let mut changed_delta = proposal.clone();
    changed_delta.candidates[1].parameter_deltas[0].delta = FixedQ32::ZERO;
    let mut changed_metrics = proposal.clone();
    changed_metrics.candidates[1]
        .norm_metrics
        .global_delta_squared_l2_raw_q64 += 1;
    let mut changed_candidate = proposal.clone();
    changed_candidate.candidates[1].candidate_id = id("different-candidate");
    for tampered in [
        changed_header,
        changed_delta,
        changed_metrics,
        changed_candidate,
    ] {
        assert_eq!(
            fixture.input(&tampered, "update").expect_err("tampered"),
            Error::InvalidProposal
        );
    }
    assert_eq!(
        fixture.input(&proposal, "missing").expect_err("missing"),
        Error::UnknownCandidate
    );
    assert_eq!(
        ParameterMaterializationInputV1::new(
            &proposal,
            Digest32::ZERO,
            &id("update"),
            &fixture.manifest,
            &fixture.v2,
            &fixture.bytes,
            NOW,
        )
        .expect_err("wrong pin"),
        Error::ProposalPin
    );
}

#[test]
fn baseline_manifest_wrapper_and_bytes_must_be_the_exact_bound_baseline() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let proposal = propose_v2(fixture.request(/*raw_delta*/ 256)).expect("proposal");
    let mut wrong_v1 = fixture.clone();
    wrong_v1.manifest.support_digest = fixture.head.digest();
    let mut forged_v2 = fixture.clone();
    forged_v2.v2.manifest_digest = digest("forged-manifest");
    for changed in [wrong_v1, forged_v2] {
        assert_eq!(
            changed.input(&proposal, "update").expect_err("manifest"),
            Error::ManifestMismatch
        );
    }
    let mut wrong_bytes = fixture.clone();
    wrong_bytes.bytes[0] ^= 1;
    assert_eq!(
        wrong_bytes.input(&proposal, "update").expect_err("bytes"),
        Error::BaselineMismatch
    );
    let mut wrong_generation = fixture.clone();
    wrong_generation.v2.manifest.generation = proposal.candidate_generation;
    wrong_generation.v2 =
        validate_artifact_manifest_v2(wrong_generation.v2.manifest, NOW).expect("manifest");
    wrong_generation.manifest.generation = proposal.candidate_generation;
    wrong_generation.manifest.support_digest = wrong_generation.v2.manifest_digest;
    assert_eq!(
        wrong_generation
            .input(&proposal, "update")
            .expect_err("generation"),
        Error::BaselineMismatch
    );
    let mut wrong_kind = fixture.clone();
    wrong_kind.v2.manifest.kind = ArtifactKind::Policy;
    wrong_kind.v2 = validate_artifact_manifest_v2(wrong_kind.v2.manifest, NOW).expect("manifest");
    wrong_kind.manifest.kind = ArtifactKind::Policy;
    wrong_kind.manifest.support_digest = wrong_kind.v2.manifest_digest;
    assert_eq!(
        wrong_kind.input(&proposal, "update").expect_err("kind"),
        Error::UnsupportedArtifactKind
    );
    assert_eq!(
        ParameterMaterializationInputV1::new(
            &proposal,
            proposal.proposal_digest,
            &id("update"),
            &fixture.manifest,
            &fixture.v2,
            &fixture.bytes,
            /*now*/ 1001,
        )
        .expect_err("expired"),
        Error::InvalidManifest
    );
}

#[test]
fn exact_conversion_bias_bound_cell_pin_and_canonical_bound_are_enforced() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let inexact = propose_v2(fixture.request(/*raw_delta*/ 257)).expect("valid Q32 proposal");
    assert_eq!(
        fixture.materialize(&inexact, "update"),
        Err(Error::InexactDelta)
    );
    let boundary = Fixture::new(/*bias_q24*/ 8 * Q24);
    let proposal = propose_v2(boundary.request(/*raw_delta*/ 256)).expect("small relative delta");
    assert_eq!(
        boundary.materialize(&proposal, "update"),
        Err(Error::ParameterBound)
    );
    let proposal = propose_v2(fixture.request(/*raw_delta*/ 256)).expect("proposal");
    assert_eq!(
        materialize_parameter_candidate_v1(
            &SequenceHeadBiasMaterializerV1::new(id("other-cell")),
            fixture.input(&proposal, "update").expect("input"),
        ),
        Err(Error::CellMismatch)
    );
    for (bytes, error) in [
        (vec![0; 16_765], Error::InputLimit),
        (vec![0; 10], Error::InvalidPayload),
    ] {
        let changed = fixture.with_payload(bytes);
        let proposal = propose_v2(changed.request(/*raw_delta*/ 256)).expect("envelope only");
        assert_eq!(changed.materialize(&proposal, "update"), Err(error));
    }
}

#[test]
fn oversize_inputs_are_rejected_before_verifier_clones() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let proposal = propose_v2(fixture.request(/*raw_delta*/ 256)).expect("proposal");
    let mut candidates = proposal.clone();
    candidates.candidates = vec![proposal.candidates[0].clone(); 33];
    let mut deltas = proposal.clone();
    deltas.candidates[1].parameter_deltas =
        vec![proposal.candidates[1].parameter_deltas[0].clone(); 4097];
    let mut layers = proposal.clone();
    layers.norm_profile.layers = vec![proposal.norm_profile.layers[0].clone(); 257];
    let mut metrics = proposal.clone();
    metrics.candidates[1].norm_metrics.layers =
        vec![proposal.candidates[1].norm_metrics.layers[0].clone(); 257];
    for oversized in [candidates, deltas, layers, metrics] {
        assert_eq!(
            fixture.input(&oversized, "update").expect_err("limit"),
            Error::InputLimit
        );
    }
    let oversized = fixture.with_payload(vec![0; 65_537]);
    assert_eq!(
        oversized
            .input(&proposal, "update")
            .expect_err("payload limit"),
        Error::InputLimit
    );
    let mut manifest = fixture;
    manifest.v2.manifest.lineage_digests = vec![digest("lineage"); 1025];
    assert_eq!(
        manifest
            .input(&proposal, "update")
            .expect_err("manifest limit"),
        Error::InputLimit
    );
}

struct TestAdapter(Vec<u8>);

impl ParameterMaterializerV1 for TestAdapter {
    fn profile_digest(&self) -> Digest32 {
        digest("test-only-adapter")
    }

    fn maximum_payload_bytes(&self) -> usize {
        16_764
    }

    fn materialize_bytes(
        &self,
        _input: &ParameterMaterializationInputV1<'_>,
    ) -> Result<Vec<u8>, Error> {
        Ok(self.0.clone())
    }
}

#[test]
fn common_wrapper_rejects_changed_no_change_and_unchanged_update_bytes() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let proposal = propose_v2(fixture.request(/*raw_delta*/ 256)).expect("proposal");
    let changed = Fixture::new(/*bias_q24*/ 1);
    for (candidate, bytes) in [
        ("no-change", changed.bytes),
        ("update", fixture.bytes.clone()),
    ] {
        assert_eq!(
            materialize_parameter_candidate_v1(
                &TestAdapter(bytes),
                fixture.input(&proposal, candidate).expect("input"),
            ),
            Err(Error::OutputMismatch)
        );
    }
}

#[test]
fn original_generator_signed_q24_profile_materializes_its_exact_candidate_set() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    for eligibility_q24 in [-Q24, -257, -1, 0, 1, 257, Q24] {
        for sign in [-1, 0, 1] {
            let profile = fixture.generator_profile(eligibility_q24, sign, FixedQ32::ONE);
            let generated = generate_parameter_candidates_v3(profile.clone()).expect("generate");
            verify_generated_parameter_candidates_v3(profile, &generated)
                .expect("verify generator");
            let delta_q24 = (eligibility_q24 * sign).clamp(/*min*/ -3, /*max*/ 3);
            let kind = if delta_q24 == 0 {
                ParameterCandidateKindV2::NoChange
            } else {
                ParameterCandidateKindV2::Update
            };
            assert_eq!(
                generated.candidates.len(),
                if delta_q24 == 0 { 1 } else { 2 }
            );
            let mut request = fixture.request(/*raw_delta*/ 256);
            request.candidates = generated.candidates;
            let proposal = propose_v2(request).expect("original generated candidate envelope");
            let candidate = proposal
                .candidates
                .iter()
                .find(|value| value.kind == kind)
                .expect("candidate");
            if kind == ParameterCandidateKindV2::Update {
                assert_eq!(candidate.parameter_deltas[0].delta.raw(), delta_q24 * 256);
            }
            let output = fixture
                .materialize(&proposal, candidate.candidate_id.as_str())
                .expect("materialize");
            assert_eq!(output.payload(), Fixture::new(delta_q24).bytes.as_slice());
            assert_eq!(output.receipt().candidate_id(), &candidate.candidate_id);
        }
    }
}

#[test]
fn original_generator_fractional_scale_is_not_silently_requantized() {
    let fixture = Fixture::new(/*bias_q24*/ 0);
    let profile = fixture.generator_profile(
        /*eligibility_q24*/ 1,
        /*modulator_sign*/ 1,
        FixedQ32::from_raw(FixedQ32::ONE.raw() / 2),
    );
    let generated = generate_parameter_candidates_v3(profile.clone()).expect("generate");
    verify_generated_parameter_candidates_v3(profile, &generated).expect("verify generator");
    let mut request = fixture.request(/*raw_delta*/ 256);
    request.candidates = generated.candidates;
    let proposal = propose_v2(request).expect("valid original envelope");
    let candidate = proposal
        .candidates
        .iter()
        .find(|value| value.kind == ParameterCandidateKindV2::Update)
        .expect("update");
    assert_eq!(candidate.parameter_deltas[0].delta.raw(), 128);
    assert_eq!(
        fixture.materialize(&proposal, candidate.candidate_id.as_str()),
        Err(Error::InexactDelta)
    );
}
