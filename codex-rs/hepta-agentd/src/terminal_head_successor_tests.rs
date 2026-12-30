use std::assert_eq;

use super::*;

#[path = "terminal_head_successor_test_support.rs"]
mod support;
use support::SuccessorFixture;
use support::digest;
use support::id;

#[test]
fn actual_pinned_materials_compose_exact_bundle_without_changing_source() {
    let fixture = SuccessorFixture::new();
    let loaded = fixture.load("positive");
    let old_definition = fixture.base.definition.clone();
    let old_bundle = fixture.iteration.selected_bundle.clone();
    let result = compose_terminal_head_successor_v1(
        &fixture.prepared,
        fixture.context(&loaded),
        fixture.materials(&loaded),
    )
    .expect("content-bound composition candidate");
    let mut expected = old_bundle.clone();
    expected.artifact_id = id("bundle:candidate");
    expected.generation = fixture.prepared.head().generation();
    expected.components.heads = fixture.prepared.head().head_digest();
    expected.components.calibration = fixture.calibration.manifest.bytes_digest;
    expected.training_lineage = Some(CellTrainingLineageV1 {
        source_bundle: old_bundle.digest().expect("source"),
        dataset: fixture.prepared.candidate().dataset_digest,
        update_rule: fixture.prepared.candidate().credit_profile_digest,
        evaluation_profile: fixture.iteration.evaluation_profile,
    });
    expected.rollback_predecessor = Some(old_bundle.digest().expect("source"));
    assert_eq!(result.bundle(), &expected);
    assert_eq!(
        decode_cell_compatibility_bundle_canonical_v1(result.payload(), result.digest())
            .expect("cold bundle decode"),
        expected
    );
    let pins: [PinnedCandidateSpec; 8] = std::array::from_fn(|index| loaded[index].spec().clone());
    assert_eq!(result.material_pins(), &pins);
    assert_ne!(result.payload(), fixture.prepared.payload());
    assert_ne!(result.digest(), fixture.prepared.head().head_digest());
    assert_eq!(fixture.base.definition, old_definition);
    assert_eq!(fixture.iteration.selected_bundle, old_bundle);
}

#[test]
fn unchanged_bundle_label_cannot_substitute_original_definition_or_head() {
    let fixture = SuccessorFixture::new();
    let loaded = fixture.load("definition");
    let mut changed = fixture.base.definition.clone();
    changed.runtime.device_digest = digest("different-device");
    let mut context = fixture.context(&loaded);
    context.original_definition = &changed;
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, context, fixture.materials(&loaded)),
        Err(TerminalHeadSuccessorErrorV1::Binding(
            "exact source bundle and original definition"
        ))
    ));
    let mut context = fixture.context(&loaded);
    context.original_head = fixture.prepared.head();
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, context, fixture.materials(&loaded)),
        Err(TerminalHeadSuccessorErrorV1::Binding(
            "exact source bundle and original definition"
        ))
    ));
}

#[test]
fn genuinely_pinned_inconsistent_source_and_unmodeled_adapters_are_rejected() {
    for variant in 0_u8..3 {
        let fixture = SuccessorFixture::with_source_edit(|source| match variant {
            0 => source.components.heads = digest("different-original-head"),
            1 => source.components.cell_adapter = Some(digest("unmodeled-adapter")),
            2..=u8::MAX => source.components.normalizer = digest("different-normalizer"),
        });
        let loaded = fixture.load("inconsistent-source");
        assert!(
            matches!(
                compose_terminal_head_successor_v1(
                    &fixture.prepared,
                    fixture.context(&loaded),
                    fixture.materials(&loaded)
                ),
                Err(TerminalHeadSuccessorErrorV1::Binding(
                    "single-head source components"
                ))
            ),
            "variant {variant}"
        );
    }
}

#[test]
fn valid_files_cannot_replace_head_layout_or_frozen_evaluation_bytes() {
    let mut fixture = SuccessorFixture::new();
    let original_payloads = fixture.payloads.clone();
    let original_manifests = fixture.manifests.clone();
    for index in [1, 2, 3] {
        fixture.payloads.clone_from(&original_payloads);
        fixture.manifests.clone_from(&original_manifests);
        fixture.replace_payload(
            index,
            format!("different actual payload {index}").into_bytes(),
        );
        let loaded = fixture.load(&format!("different-payload-{index}"));
        let result = compose_terminal_head_successor_v1(
            &fixture.prepared,
            fixture.context(&loaded),
            fixture.materials(&loaded),
        );
        let label = if index == 1 {
            "exact prepared head material"
        } else {
            "explicit composition and frozen evaluation bytes"
        };
        assert!(
            matches!(result, Err(TerminalHeadSuccessorErrorV1::Binding(found)) if found == label)
        );
    }
}

#[test]
fn calibration_material_must_bind_candidate_deployment_and_distinct_dataset_pin() {
    let mut fixture = SuccessorFixture::new();
    let original = fixture.calibration.clone();
    let candidate = fixture.prepared.head().head_digest();
    let definition = fixture.prepared.original_definition_digest();
    let evaluation = fixture.iteration.evaluation_profile;
    let training_data = fixture.prepared.candidate().dataset_digest;
    for variant in 0_u8..12 {
        fixture.calibration.clone_from(&original);
        fixture.amend_calibration(|manifest| match variant {
            0 => manifest.runtime_tuple_digest = digest("wrong-runtime"),
            1 => manifest.device_profile_digest = digest("wrong-device"),
            2 => manifest.normalization_digest = digest("wrong-normalization"),
            3 => {
                manifest.generation =
                    codex_hepta_types::Generation::new(/*value*/ 1).expect("generation")
            }
            4 => manifest.schema_profile_digest = digest("wrong-schema"),
            5 => manifest.source_dataset_digests = vec![training_data],
            6 => manifest.lineage_digests.retain(|value| *value != candidate),
            7 => manifest
                .lineage_digests
                .retain(|value| *value != definition),
            8 => manifest
                .lineage_digests
                .retain(|value| *value != evaluation),
            9 => manifest.objective_class_digest = digest("wrong-objective"),
            10 => {
                manifest.provenance_mode = ProvenanceModeV1::DatasetIndependent;
                manifest.source_dataset_digests.clear();
            }
            11..=u8::MAX => manifest.kind = ArtifactKind::Model,
        });
        let loaded = fixture.load(&format!("calibration-{variant}"));
        assert!(
            matches!(
                compose_terminal_head_successor_v1(
                    &fixture.prepared,
                    fixture.context(&loaded),
                    fixture.materials(&loaded)
                ),
                Err(TerminalHeadSuccessorErrorV1::Binding(
                    "calibration material lineage and deployment pins"
                ))
            ),
            "variant {variant}"
        );
    }
}

#[test]
fn mixed_registry_snapshot_relabelled_manifest_and_identity_reuse_fail_closed() {
    let mut fixture = SuccessorFixture::new();
    let first = fixture.load("first-cohort");
    // All payloads stay identical; a metadata change creates another real
    // snapshot, so digest-only comparison would miss the cohort substitution.
    fixture.manifests[0].support_digest = digest("different-registry-history");
    let second = fixture.load("second-cohort");
    let mut materials = fixture.materials(&first);
    materials.evaluation_profile = &second[3];
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, fixture.context(&first), materials),
        Err(TerminalHeadSuccessorErrorV1::Binding(
            "one registry snapshot and a new artifact identity"
        ))
    ));
    let mut materials = fixture.materials(&first);
    materials.successor_artifact_id = fixture.prepared.artifact_id().clone();
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, fixture.context(&first), materials),
        Err(TerminalHeadSuccessorErrorV1::Binding(
            "one registry snapshot and a new artifact identity"
        ))
    ));
    let mut declared = fixture.calibration.clone();
    declared.manifest_digest = digest("relabelled-calibration-manifest");
    let mut materials = fixture.materials(&first);
    materials.calibration_manifest = &declared;
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, fixture.context(&first), materials),
        Err(TerminalHeadSuccessorErrorV1::Binding(
            "canonical calibration manifest"
        ))
    ));
}

#[test]
fn frozen_rule_expiry_and_output_budget_remain_constraints() {
    let fixture = SuccessorFixture::new();
    let loaded = fixture.load("scope");
    let wrong_rule = FrozenLearningScopeV2::freeze(
        &fixture.iteration,
        &fixture.owners,
        codex_hepta_learning_artifacts::LearningUpdateScopeV2::Cell,
        digest("different-update-rule"),
    )
    .expect("valid but different frozen scope");
    let mut context = fixture.context(&loaded);
    context.frozen_scope = &wrong_rule;
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, context, fixture.materials(&loaded)),
        Err(TerminalHeadSuccessorErrorV1::Iteration(
            LearningIterationError::UpdateScopeMismatch
        ))
    ));
    let mut materials = fixture.materials(&loaded);
    materials.now_unix_millis = fixture.iteration.envelope.expiry_unix_seconds * 1000;
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, fixture.context(&loaded), materials),
        Err(TerminalHeadSuccessorErrorV1::Binding(
            "frozen iteration source"
        ))
    ));
    let mut small_request = fixture.iteration.clone();
    small_request.budget.maximum_artifact_bytes = 1;
    let small_scope = FrozenLearningScopeV2::freeze(
        &small_request,
        &fixture.owners,
        codex_hepta_learning_artifacts::LearningUpdateScopeV2::Cell,
        fixture.prepared.candidate().credit_profile_digest,
    )
    .expect("bounded small artifact quota");
    let mut context = fixture.context(&loaded);
    context.iteration = &small_request;
    context.frozen_scope = &small_scope;
    assert!(matches!(
        compose_terminal_head_successor_v1(&fixture.prepared, context, fixture.materials(&loaded)),
        Err(TerminalHeadSuccessorErrorV1::Binding(
            "iteration candidate budget"
        ))
    ));
}

#[test]
fn self_consistent_profile_pins_cannot_relabel_actual_definition_semantics() {
    for index in [5, 6, 7] {
        let bytes = format!("self-consistent but false source profile {index}").into_bytes();
        let pin = Digest32::of_bytes(&bytes);
        let mut fixture = SuccessorFixture::with_source_edit(|source| {
            if index == 5 {
                source.components.numeric_profile = pin;
            } else if index == 6 {
                source.components.output_schema = pin;
            } else {
                source.components.state_semantics = pin;
            }
        });
        fixture.replace_payload(index, bytes);
        let loaded = fixture.load("false-semantics");
        assert!(matches!(
            compose_terminal_head_successor_v1(
                &fixture.prepared,
                fixture.context(&loaded),
                fixture.materials(&loaded)
            ),
            Err(TerminalHeadSuccessorErrorV1::Binding(
                "actual numeric/output/state semantics"
            ))
        ));
    }
}

#[test]
fn source_profile_encoding_tracks_real_sparse_law_and_output_mapping() {
    let fixture = SuccessorFixture::new();
    let original = terminal_head_source_profiles_v1(&fixture.base.definition, &fixture.base.head)
        .expect("profiles");
    let mut changed = fixture.base.definition.clone();
    changed.native.target_activity_q24 += 1;
    changed.runtime.native_config_digest = changed.native.digest().expect("actual changed config");
    let profiles =
        terminal_head_source_profiles_v1(&changed, &fixture.base.head).expect("valid changed law");
    assert_ne!(profiles.state, original.state);
    assert_eq!(profiles.numeric, original.numeric);
    assert_eq!(profiles.output, original.output);
    changed.clone_from(&fixture.base.definition);
    changed.candidates[0].activation_index = 1;
    let profiles = terminal_head_source_profiles_v1(&changed, &fixture.base.head)
        .expect("valid changed output map");
    assert_ne!(profiles.output, original.output);
    assert_eq!(profiles.state, original.state);
    changed.clone_from(&fixture.base.definition);
    changed.candidates.swap(/*a*/ 0, /*b*/ 1);
    let profiles = terminal_head_source_profiles_v1(&changed, &fixture.base.head)
        .expect("valid changed tie priority");
    assert_ne!(profiles.output, original.output);
    assert_eq!(profiles.state, original.state);
    changed.clone_from(&fixture.base.definition);
    changed.runtime.quantization_digest = digest("different-source-quantization");
    let profiles = terminal_head_source_profiles_v1(&changed, &fixture.base.head)
        .expect("valid changed quantization");
    assert_ne!(profiles.numeric, original.numeric);
    assert_eq!(profiles.state, original.state);
}

#[path = "terminal_head_successor_publication_tests.rs"]
mod publication;
