use super::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use serde::Deserialize;
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[test]
fn prospective_q32_rejects_unrecordable_probabilities_without_rounding() -> TestResult {
    for p in [0.0, 0.25, 0.5, 0.75, 1.0, 1.0 / (1_u64 << 32) as f64] {
        assert_eq!(wire::probability(p)?.raw() as f64 / (1_u64 << 32) as f64, p);
    }
    for p in [
        0.1,
        -0.1,
        1.1,
        f64::NAN,
        f64::INFINITY,
        1.0 / (1_u64 << 33) as f64,
    ] {
        assert!(wire::probability(p).is_err());
    }
    assert_eq!(wire::probability(0.5)?.raw() * 2, ProbabilityQ32::ONE.raw());
    Ok(())
}

#[test]
fn prospective_probability_codec_preserves_python_source_numbers() -> TestResult {
    for (v, expected) in [
        (0.0, "0.0"),
        (1.0, "1.0"),
        (0.25, "0.25"),
        (1.0 / 131072.0, "7.62939453125e-06"),
        (1.0 / (1_u64 << 32) as f64, "2.3283064365386963e-10"),
    ] {
        assert_eq!(
            String::from_utf8(wire::canonical_policy(&serde_json::json!(v))?)?,
            expected
        );
    }
    assert!(wire::canonical_policy(&serde_json::json!(0.1)).is_err());
    Ok(())
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Inputs {
    python: PathBuf,
    project_root: PathBuf,
    sources: BTreeMap<PathBuf, String>,
    workload: PathBuf,
    workload_sha256: String,
    output: PathBuf,
}

#[test]
#[ignore = "requires the original frozen Python prospective SDK and registered workload; performs one real entropy draw and no model or program execution"]
fn actual_original_prospective_prepare_recover_and_no_redraw() -> TestResult {
    let input: Inputs = serde_json::from_slice(&std::fs::read(std::env::var(
        "HEPTA_PROSPECTIVE_PREPARE_CONFIG",
    )?)?)?;
    let workload: serde_json::Value = serde_json::from_slice(&std::fs::read(&input.workload)?)?;
    let public: crate::SoftwareInferenceRequestV1 =
        serde_json::from_value(workload["episodes"][0]["public_request"].clone())?;
    let policy = |role: &str, p: [f64; 2]| ProspectiveBehaviorPolicyV1 {
        policy_id: format!("boundary-constant-{role}"),
        source_sha256: Digest32::of_bytes(role.as_bytes()).to_string(),
        artifact_sha256: Digest32::of_bytes(format!("explicit-constant-{role}").as_bytes())
            .to_string(),
        public_request_sha256: Digest32::of_bytes(&public.canonical_bytes().unwrap()).to_string(),
        candidate_ids: public.candidates.clone().map(|c| c.candidate_id),
        action_probabilities: p,
    };
    let request = ProspectiveBehaviorRequestV1 {
        schema: "hepta.prospective-program-request.v1".into(),
        run_id: "actual-native-prepare-boundary".into(),
        action_id: "actual-native-prepare-action".into(),
        workload_episode_id: "registered-software/0".into(),
        owner_context: ProspectiveBehaviorOwnerContextV1 {
            principal_id: "unqualified-boundary-principal".into(),
            fold_id: "unqualified-boundary-fold".into(),
            window_id: "unqualified-boundary-window".into(),
            episode_id: "unqualified-boundary-episode".into(),
            objective_id: "unqualified-boundary-objective".into(),
        },
        policies: BTreeMap::from([
            ("baseline".into(), policy("baseline", [1.0, 0.0])),
            ("candidate".into(), policy("candidate", [0.25, 0.75])),
        ]),
    };
    let sources = input
        .sources
        .into_iter()
        .map(|(p, d)| Ok((p, d.parse()?)))
        .collect::<TestResult<_>>()?;
    let host = ProspectiveBehaviorProcessV1::new(
        ProspectiveBehaviorProcessConfigV1 {
            python: input.python,
            project_root: input.project_root,
            source_pins: sources,
            workload: input.workload,
            workload_digest: input.workload_sha256.parse()?,
            maximum_elapsed: std::time::Duration::from_secs(30),
        },
        Arc::new(codex_hepta_contracts::SystemAuthorityClock),
    )?;
    let prepared = host.prepare_in_new_directory(request.clone(), &input.output)?;
    let recovered = host.recover_completed(&input.output)?;
    assert_eq!(prepared.source_bytes(), recovered.source_bytes());
    assert_eq!(prepared.request(), &request);
    let original = std::fs::read(input.output.join("draw/SAMPLE.json"))?;
    assert!(
        host.prepare_in_new_directory(request, &input.output)
            .is_err()
    );
    assert_eq!(
        std::fs::read(input.output.join("draw/SAMPLE.json"))?,
        original
    );
    let mut tampered: serde_json::Value = serde_json::from_slice(&original)?;
    tampered["chosen_index"] = serde_json::json!(1 - prepared.chosen);
    std::fs::write(
        input.output.join("draw/SAMPLE.json"),
        serde_json::to_vec(&tampered)?,
    )?;
    assert!(host.recover_completed(&input.output).is_err());
    std::fs::write(input.output.join("draw/SAMPLE.json"), &original)?;
    assert_eq!(
        host.recover_completed(&input.output)?.source_digest(),
        prepared.source_digest()
    );
    let report = serde_json::json!({"schema":"hepta.actual-native-prospective-prepare-boundary.v1","source_sha256":prepared.source_digest().to_string(),"chosen_candidate":prepared.chosen_candidate_id(),"same_attempt_recovered":true,"repeat_rejected_without_redraw":true,"tamper_rejected":true,"actual_entropy_draws":1,"actual_model_forwards":0,"actual_program_executions":0,"native_identity_authenticated":false,"effect_authority":false,"adoption_status":"NO_ADOPTION","scientific_cases":0});
    crate::cell_semantic_process::write_new(
        &input.output.join("NATIVE_PREPARE_BOUNDARY.json"),
        &serde_json::to_vec_pretty(&report)?,
    )?;
    println!("{report}");
    Ok(())
}
