use std::fs::OpenOptions;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use crate::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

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

    fn create_with(&self, bytes: &[u8]) -> std::io::Result<std::fs::File> {
        let mut file = OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&self.path)?;
        file.write_all(bytes)?;
        file.sync_all()?;
        file.seek(SeekFrom::Start(0))?;
        Ok(file)
    }
}

impl Drop for TempFile {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

fn id(value: &str) -> TestResult<StableId> {
    Ok(StableId::new(value)?)
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn window() -> TestResult<ProposalWindowV2> {
    Ok(ProposalWindowV2 {
        window_id: id("window:robustness")?,
        window_digest: digest(b"window"),
    })
}

fn profile() -> TestResult<ParameterGeneratorProfileV3> {
    let artifact = digest(b"artifact");
    let proposal_window = window()?;
    let rules = ["a", "b"]
        .into_iter()
        .map(|name| -> TestResult<_> {
            Ok(ParameterMutationRuleV1 {
                parameter_id: id(&format!("parameter:{name}"))?,
                layer_id: id("layer:1")?,
                surface: ParameterMutationSurfaceV1::LearnableParameter,
                minimum_delta: FixedQ32::from_raw(/*raw*/ -1_000),
                maximum_delta: FixedQ32::from_raw(/*raw*/ 1_000),
            })
        })
        .collect::<TestResult<Vec<_>>>()?;
    Ok(ParameterGeneratorProfileV3 {
        selected_artifact_digest: artifact,
        window: proposal_window.clone(),
        norm_layers: vec![LayerNormDenominatorV2 {
            layer_id: id("layer:1")?,
            baseline_squared_l2_raw_q64: 1_000_000_000_000,
        }],
        mutation_policy: build_parameter_mutation_policy_v1(
            id("policy:robustness")?,
            digest(b"grammar"),
            artifact,
            proposal_window,
            rules,
        )?,
        update_scales: vec![FixedQ32::from_raw(/*raw*/ 1), FixedQ32::from_raw(/*raw*/ 2)],
        signals: vec![
            ParameterPlasticitySignalV3 {
                layer_id: id("layer:1")?,
                parameter_id: id("parameter:b")?,
                eligibility: FixedQ32::from_raw(/*raw*/ 2),
                modulator: FixedQ32::from_raw(/*raw*/ 3),
                learning_rate: FixedQ32::from_raw(/*raw*/ 4),
                lower_bound: FixedQ32::from_raw(/*raw*/ -1_000),
                upper_bound: FixedQ32::from_raw(/*raw*/ 1_000),
                evidence_digest: digest(b"signal-b"),
            },
            ParameterPlasticitySignalV3 {
                layer_id: id("layer:1")?,
                parameter_id: id("parameter:a")?,
                eligibility: FixedQ32::from_raw(/*raw*/ 5),
                modulator: FixedQ32::from_raw(/*raw*/ 6),
                learning_rate: FixedQ32::from_raw(/*raw*/ 7),
                lower_bound: FixedQ32::from_raw(/*raw*/ -1_000),
                upper_bound: FixedQ32::from_raw(/*raw*/ 1_000),
                evidence_digest: digest(b"signal-a"),
            },
        ],
    })
}

#[test]
fn candidate_and_profile_order_do_not_change_generated_identity() -> TestResult {
    let canonical_profile = profile()?;
    let canonical = generate_parameter_candidates_v3(canonical_profile.clone())?;
    let mut reordered = canonical_profile.clone();
    reordered.norm_layers.reverse();
    reordered.update_scales.reverse();
    reordered.signals.reverse();
    reordered.mutation_policy.rules.reverse();
    // A sealed policy is canonical; mutating its rule order must stay invalid.
    assert_eq!(
        generate_parameter_candidates_v3(reordered.clone()),
        Err(ParameterGeneratorErrorV3::MutationPolicy(
            ParameterMutationPolicyErrorV1::DigestMismatch,
        ))
    );
    // Reordering constructor input preserves the policy's canonical identity.
    reordered.mutation_policy = build_parameter_mutation_policy_v1(
        reordered.mutation_policy.policy_id.clone(),
        reordered.mutation_policy.mutation_grammar_digest,
        reordered.mutation_policy.selected_artifact_digest,
        reordered.mutation_policy.window.clone(),
        reordered.mutation_policy.rules.clone(),
    )?;
    assert_eq!(canonical_profile.mutation_policy, reordered.mutation_policy);
    let observed = generate_parameter_candidates_v3(reordered)?;
    assert_eq!(canonical, observed);
    Ok(())
}

#[test]
fn generator_and_coverage_digests_bind_semantic_mutations() -> TestResult {
    let baseline_profile = profile()?;
    let baseline_generated = generate_parameter_candidates_v3(baseline_profile.clone())?;
    let expected = baseline_profile
        .signals
        .iter()
        .map(|signal| signal.parameter_id.clone())
        .collect::<Vec<_>>();
    let baseline_coverage = build_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        expected.clone(),
        Vec::new(),
        digest(b"owner-frontier"),
    )?;
    let mut scale = baseline_profile.clone();
    scale.update_scales[0] = FixedQ32::from_raw(/*raw*/ 3);
    let scale_generated = generate_parameter_candidates_v3(scale.clone())?;
    assert_ne!(
        baseline_generated.generator_digest,
        scale_generated.generator_digest
    );
    let scale_coverage = build_generator_coverage_receipt_v1(
        &scale,
        &scale_generated,
        expected.clone(),
        Vec::new(),
        digest(b"owner-frontier"),
    )?;
    assert_ne!(
        baseline_coverage.coverage_digest,
        scale_coverage.coverage_digest
    );
    let owner_coverage = build_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        expected.clone(),
        Vec::new(),
        digest(b"other-owner-frontier"),
    )?;
    assert_ne!(
        baseline_coverage.coverage_digest,
        owner_coverage.coverage_digest
    );
    let extra = id("parameter:explicitly-unsupported")?;
    let mut changed_inventory = expected;
    changed_inventory.push(extra.clone());
    let inventory_coverage = build_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        changed_inventory,
        vec![GeneratorCoverageGapV1 {
            parameter_id: extra,
            reason: GeneratorCoverageGapReasonV1::UnsupportedParameter,
            evidence_digest: digest(b"unsupported-parameter-owner-evidence"),
        }],
        digest(b"owner-frontier"),
    )?;
    assert_ne!(
        baseline_coverage.coverage_digest,
        inventory_coverage.coverage_digest
    );
    verify_generator_coverage_receipt_v1(
        &baseline_profile,
        &baseline_generated,
        &inventory_coverage,
    )?;
    Ok(())
}

#[test]
fn corrupt_parameter_registry_bytes_fail_closed_without_panicking() -> TestResult {
    for length in 1..=256 {
        let fixture = TempFile::new("parameter", length);
        let mut state = u64::try_from(length)? | 1;
        let mut bytes = Vec::with_capacity(length);
        for _ in 0..length {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            bytes.push(state as u8);
        }
        let file = fixture.create_with(&bytes)?;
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
    Ok(())
}

#[test]
fn corrupt_topology_registry_bytes_fail_closed_without_panicking() -> TestResult {
    for length in 1..=256 {
        let fixture = TempFile::new("topology", length);
        let bytes = (0..length)
            .map(|index| ((index * 37 + length * 11) & 0xff) as u8)
            .collect::<Vec<_>>();
        let file = fixture.create_with(&bytes)?;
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
    Ok(())
}
