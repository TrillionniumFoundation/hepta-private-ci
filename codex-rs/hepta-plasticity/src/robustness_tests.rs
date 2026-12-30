//! Retained ordinary regression coverage from the original plasticity closure.
//! The current root generator API requires concrete inventories and explained gaps.

use std::fs::OpenOptions;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::DurableProposalRegistry;
use crate::DurableTopologyProposalRegistryV1;
use crate::GeneratorCoverageGapReasonV1;
use crate::GeneratorCoverageGapV1;
use crate::LayerNormDenominatorV2;
use crate::ParameterGeneratorProfileV3;
use crate::ParameterMutationRuleV1;
use crate::ParameterMutationSurfaceV1;
use crate::ParameterPlasticitySignalV3;
use crate::ProposalWindowV2;
use crate::build_generator_coverage_receipt_v1;
use crate::build_parameter_mutation_policy_v1;
use crate::generate_parameter_candidates_v3;
use crate::verify_generator_coverage_receipt_v1;

struct TempFile {
    path: PathBuf,
}

impl TempFile {
    fn new(label: &str, index: usize) -> Self {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos();
        Self {
            path: std::env::temp_dir().join(format!(
                "hepta-plasticity-robustness-{label}-{}-{nonce}-{index}.bin",
                std::process::id()
            )),
        }
    }

    fn create_with(&self, bytes: &[u8]) -> std::fs::File {
        let mut file = OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&self.path)
            .expect("create robustness file");
        file.write_all(bytes).expect("write robustness bytes");
        file.sync_all().expect("sync robustness bytes");
        file.seek(SeekFrom::Start(0))
            .expect("rewind robustness file");
        file
    }
}

impl Drop for TempFile {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn window() -> ProposalWindowV2 {
    ProposalWindowV2 {
        window_id: id("window:robustness"),
        window_digest: digest(b"window"),
    }
}

fn profile() -> ParameterGeneratorProfileV3 {
    let artifact = digest(b"artifact");
    let proposal_window = window();
    let rules = ["a", "b"]
        .into_iter()
        .map(|name| ParameterMutationRuleV1 {
            parameter_id: id(&format!("parameter:{name}")),
            layer_id: id("layer:1"),
            surface: ParameterMutationSurfaceV1::LearnableParameter,
            minimum_delta: FixedQ32::from_raw(/*raw*/ -1_000),
            maximum_delta: FixedQ32::from_raw(/*raw*/ 1_000),
        })
        .collect();
    ParameterGeneratorProfileV3 {
        selected_artifact_digest: artifact,
        window: proposal_window.clone(),
        norm_layers: vec![LayerNormDenominatorV2 {
            layer_id: id("layer:1"),
            baseline_squared_l2_raw_q64: 1_000_000_000_000,
        }],
        mutation_policy: build_parameter_mutation_policy_v1(
            id("policy:robustness"),
            digest(b"grammar"),
            artifact,
            proposal_window,
            rules,
        )
        .expect("policy"),
        update_scales: vec![FixedQ32::from_raw(/*raw*/ 1), FixedQ32::from_raw(/*raw*/ 2)],
        signals: vec![
            ParameterPlasticitySignalV3 {
                layer_id: id("layer:1"),
                parameter_id: id("parameter:b"),
                eligibility: FixedQ32::from_raw(/*raw*/ 2),
                modulator: FixedQ32::from_raw(/*raw*/ 3),
                learning_rate: FixedQ32::from_raw(/*raw*/ 4),
                lower_bound: FixedQ32::from_raw(/*raw*/ -1_000),
                upper_bound: FixedQ32::from_raw(/*raw*/ 1_000),
                evidence_digest: digest(b"signal-b"),
            },
            ParameterPlasticitySignalV3 {
                layer_id: id("layer:1"),
                parameter_id: id("parameter:a"),
                eligibility: FixedQ32::from_raw(/*raw*/ 5),
                modulator: FixedQ32::from_raw(/*raw*/ 6),
                learning_rate: FixedQ32::from_raw(/*raw*/ 7),
                lower_bound: FixedQ32::from_raw(/*raw*/ -1_000),
                upper_bound: FixedQ32::from_raw(/*raw*/ 1_000),
                evidence_digest: digest(b"signal-a"),
            },
        ],
    }
}

#[test]
fn generator_and_coverage_digests_bind_semantic_mutations() {
    let baseline_profile = profile();
    let baseline_generated =
        generate_parameter_candidates_v3(baseline_profile.clone()).expect("baseline generation");
    let expected_parameters = vec![id("parameter:a"), id("parameter:b")];
    let baseline_coverage = build_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        expected_parameters.clone(),
        Vec::new(),
        digest(b"owner-frontier"),
    )
    .expect("baseline coverage");
    verify_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        &baseline_coverage,
    )
    .expect("complete current baseline coverage");

    let mut scale = baseline_profile.clone();
    scale.update_scales[0] = FixedQ32::from_raw(/*raw*/ 3);
    let scale_generated = generate_parameter_candidates_v3(scale.clone()).expect("scale change");
    assert_ne!(
        baseline_generated.generator_digest,
        scale_generated.generator_digest
    );
    let scale_coverage = build_generator_coverage_receipt_v1(
        &scale,
        &scale_generated,
        expected_parameters.clone(),
        Vec::new(),
        digest(b"owner-frontier"),
    )
    .expect("scale coverage");
    verify_generator_coverage_receipt_v1(&scale, &scale_generated, &scale_coverage)
        .expect("complete current scale coverage");
    assert_ne!(
        baseline_coverage.coverage_digest,
        scale_coverage.coverage_digest
    );

    let owner_coverage = build_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        expected_parameters.clone(),
        Vec::new(),
        digest(b"other-owner-frontier"),
    )
    .expect("owner coverage");
    verify_generator_coverage_receipt_v1(&baseline_profile, &baseline_generated, &owner_coverage)
        .expect("complete current owner coverage");
    assert_ne!(
        baseline_coverage.coverage_digest,
        owner_coverage.coverage_digest
    );

    // The current contract hashes a concrete complete inventory. An additional
    // declared parameter therefore needs an explicit nonempty gap witness.
    let mut changed_inventory = expected_parameters;
    changed_inventory.push(id("parameter:c"));
    let inventory_coverage = build_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        changed_inventory,
        vec![GeneratorCoverageGapV1 {
            parameter_id: id("parameter:c"),
            reason: GeneratorCoverageGapReasonV1::UnsupportedParameter,
            evidence_digest: digest(b"unsupported-parameter-c"),
        }],
        digest(b"owner-frontier"),
    )
    .expect("inventory coverage");
    verify_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        &inventory_coverage,
    )
    .expect("complete current changed inventory coverage");
    assert_ne!(
        baseline_coverage.expected_parameter_set_digest,
        inventory_coverage.expected_parameter_set_digest
    );
    assert_ne!(
        baseline_coverage.coverage_digest,
        inventory_coverage.coverage_digest
    );
}

#[test]
fn corrupt_parameter_registry_bytes_fail_closed_without_panicking() {
    for length in 1..=256 {
        let fixture = TempFile::new("parameter", length);
        let mut state = u64::try_from(length).expect("length") | 1;
        let mut bytes = Vec::with_capacity(length);
        for _ in 0..length {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            bytes.push(state as u8);
        }
        let file = fixture.create_with(&bytes);
        let result = DurableProposalRegistry::open(
            file,
            digest(b"scope"),
            /*writer_fence*/ 7,
            /*maximum_records*/ 8,
        );
        assert!(
            result.is_err(),
            "corrupt length {length} unexpectedly opened"
        );
    }
}

#[test]
fn corrupt_topology_registry_bytes_fail_closed_without_panicking() {
    for length in 1..=256 {
        let fixture = TempFile::new("topology", length);
        let bytes = (0..length)
            .map(|index| ((index * 37 + length * 11) & 0xff) as u8)
            .collect::<Vec<_>>();
        let file = fixture.create_with(&bytes);
        let result = DurableTopologyProposalRegistryV1::resume_unacknowledged_bootstrap(
            file,
            digest(b"scope"),
            /*writer_fence*/ 9,
            /*maximum_records*/ 8,
        );
        assert!(
            result.is_err(),
            "corrupt length {length} unexpectedly opened"
        );
    }
}
