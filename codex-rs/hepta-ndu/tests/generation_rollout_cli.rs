use std::error::Error;
use std::io::Write;
use std::process::Command;
use std::process::Output;
use std::process::Stdio;

use codex_hepta_ndu::GENERATION_ROLLOUT_MAX_BYTES;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

fn fixture() -> (Vec<String>, String) {
    let pins: Vec<_> = [b"objective".as_slice(), b"source", b"model"]
        .into_iter()
        .map(|bytes| Digest32::of_bytes(bytes).to_string())
        .collect();
    let metric = Digest32::of_bytes(b"fixed external metric");
    let scope = format!(
        "scope\t{}\t{}\t{}\tepisode:heldout-1\t1\t3\t10\t1000000000\t2147483648\t{metric}",
        pins[0], pins[1], pins[2],
    );
    let scope_digest = Digest32::of_bytes(scope.as_bytes());
    let empty = Digest32::of_bytes(b"");
    let evidence = Digest32::of_bytes(b"completed joint text-image execution");
    let input = format!(
        "hepta.ndu.generation-rollout.v1\n{scope}\ncandidate\tabstain\t0\tfeasible\t0\t0\t0\t0\t{empty}\t{scope_digest}\ncandidate\tjoint\t3\tfeasible\t2147483648\t1073741824\t4\t123456789\t{evidence}\t{scope_digest}\n",
    );
    (pins, input)
}

fn run(pins: &[String], input: &[u8]) -> Result<Output, Box<dyn Error>> {
    let executable = codex_utils_cargo_bin::cargo_bin("ndu-generation-rollout")?;
    let mut child = Command::new(executable)
        .args(pins)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    child
        .stdin
        .take()
        .ok_or("piped stdin")?
        .write_all(input)?;
    Ok(child.wait_with_output()?)
}

fn success(output: &Output) -> serde_json::Result<Value> {
    assert!(
        output.status.success(),
        "rollout failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(output.stderr.as_slice(), b"");
    serde_json::from_slice(&output.stdout)
}

#[test]
fn cli_replays_bound_receipt_with_exact_fixed_point_resources() -> Result<(), Box<dyn Error>> {
    let (pins, input) = fixture();
    let output = run(&pins, input.as_bytes())?;
    let receipt = success(&output)?;
    let replay = run(&pins, input.as_bytes())?;
    success(&replay)?;
    assert_eq!(output.stdout, replay.stdout);
    assert_eq!(
        json!({
            "input": receipt["input_digest"],
            "objective": receipt["objective_digest"],
            "source": receipt["source_bundle_digest"],
            "model": receipt["model_snapshot_digest"],
            "episode": receipt["episode_id"],
            "generation": receipt["generation"],
            "modalities": receipt["required_modality_mask"],
            "disposition": receipt["disposition"],
            "recommendation": receipt["advisory_recommendation"],
            "authority": receipt["authority"],
            "production": receipt["production_authority"],
            "attestation": receipt["observation_attestation_verified"],
        }),
        json!({
            "input": Digest32::of_bytes(input.as_bytes()).to_string(),
            "objective": pins[0],
            "source": pins[1],
            "model": pins[2],
            "episode": "episode:heldout-1",
            "generation": 1,
            "modalities": 3,
            "disposition": "UniqueParetoRecommendation",
            "recommendation": "joint",
            "authority": "DENY_ALL",
            "production": false,
            "attestation": false,
        })
    );
    let joint = receipt["evaluated_candidates"]
        .as_array()
        .ok_or("candidate array")?
        .iter()
        .find(|candidate| candidate["candidate_id"] == "joint")
        .ok_or("joint candidate")?;
    assert_eq!(
        json!({
            "utility": joint["utility_q32"],
            "risk": joint["risk_q32"],
            "resources": joint["resource_q32"],
        }),
        json!({
            "utility": 2_147_483_648_i64,
            "risk": 1_073_741_824_i64,
            "resources": {
                "resource.modeled_units": 17_179_869_184_i64,
                "resource.measured_seconds": 530_242_872_i64,
            },
        })
    );
    assert_eq!(receipt["rejected_candidates"], json!([]));
    Ok(())
}

#[test]
fn cli_rejects_missing_malformed_or_mismatched_pins_without_stdout() -> Result<(), Box<dyn Error>> {
    let (pins, input) = fixture();
    let mut malformed = pins.clone();
    malformed[0] = "not-a-digest".to_owned();
    for arguments in [Vec::new(), pins[..2].to_vec(), malformed] {
        let output = run(&arguments, b"")?;
        assert!(!output.status.success());
        assert_eq!(output.stdout.as_slice(), b"");
        assert!(!output.stderr.is_empty());
    }
    let mut mismatched = pins;
    mismatched[2] = Digest32::of_bytes(b"different model").to_string();
    let output = run(&mismatched, input.as_bytes())?;
    assert!(!output.status.success());
    assert_eq!(output.stdout.as_slice(), b"");
    assert!(!output.stderr.is_empty());
    Ok(())
}

#[test]
fn cli_rejects_noncanonical_invalid_utf8_and_oversized_stdin() -> Result<(), Box<dyn Error>> {
    let (pins, input) = fixture();
    let mut oversized = input.as_bytes().to_vec();
    let oversized_length = GENERATION_ROLLOUT_MAX_BYTES + 1;
    oversized.resize(oversized_length, b'\n');
    for invalid in [
        input.replace('\n', "\r\n").into_bytes(),
        input
            .replace("\t123456789\t", "\t0123456789\t")
            .into_bytes(),
        vec![0xff],
        oversized,
    ] {
        let output = run(&pins, &invalid)?;
        assert!(!output.status.success());
        assert_eq!(output.stdout.as_slice(), b"");
        assert!(!output.stderr.is_empty());
    }
    Ok(())
}

#[test]
fn cli_serializes_modality_and_independent_resource_rejections() -> Result<(), Box<dyn Error>> {
    let (pins, input) = fixture();
    for (modified, reason) in [
        (
            input.replace("joint\t3\tfeasible", "joint\t1\tfeasible"),
            "HardConstraintViolation",
        ),
        (
            input.replace("\t4\t123456789\t", "\t11\t123456789\t"),
            "ResourceCeilingExceeded",
        ),
        (
            input.replace("\t4\t123456789\t", "\t4\t1000000001\t"),
            "ResourceCeilingExceeded",
        ),
    ] {
        let receipt = success(&run(&pins, modified.as_bytes())?)?;
        assert_eq!(
            receipt["rejected_candidates"],
            json!([{"candidate_id": "joint", "reasons": [reason]}])
        );
        assert_eq!(receipt["disposition"], "InfeasibleExplicitAbstain");
        assert!(
            receipt["evaluated_candidates"]
                .as_array()
                .ok_or("candidate array")?
                .iter()
                .all(|candidate| candidate["candidate_id"] != "joint")
        );
    }
    Ok(())
}

#[test]
fn cli_changed_measurement_changes_input_and_evaluation_identity() -> Result<(), Box<dyn Error>> {
    let (pins, input) = fixture();
    let original = success(&run(&pins, input.as_bytes())?)?;
    let changed = input.replace("\t123456789\t", "\t123456790\t");
    let modified = success(&run(&pins, changed.as_bytes())?)?;
    assert_ne!(original["input_digest"], modified["input_digest"]);
    assert_ne!(
        original["evaluation_digest_v2"],
        modified["evaluation_digest_v2"]
    );
    assert_eq!(
        modified["input_digest"],
        Digest32::of_bytes(changed.as_bytes()).to_string()
    );
    Ok(())
}
