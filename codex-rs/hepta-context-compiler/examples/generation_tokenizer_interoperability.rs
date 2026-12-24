//! Offline qualification of the real Rust adapter against an explicit fixture.
//! This executable never supplies a production model selection or permission.
use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::GenerationTokenizerArtifactRuntimeV1;
use codex_hepta_context_compiler::GenerationTokenizerArtifactV1;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct QualificationInput {
    python: PathBuf,
    python_sha256: String,
    producer: PathBuf,
    runtime_root: PathBuf,
    artifact_root: PathBuf,
    manifest: PathBuf,
    manifest_sha256: String,
    profile_sha256: String,
    attempt_id: String,
    mode: String,
    cases: Vec<Case>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    payload: String,
    expected_tokens: u64,
}

fn digest(value: &str) -> Result<Digest32, Box<dyn Error>> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("invalid qualification digest".into());
    }
    let mut bytes = [0_u8; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&value[index * 2..index * 2 + 2], /*radix*/ 16)?;
    }
    Ok(Digest32::from_array(bytes))
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut arguments = std::env::args_os().skip(1);
    let path = PathBuf::from(
        arguments
            .next()
            .ok_or("explicit qualification input required")?,
    );
    if arguments.next().is_some() {
        return Err("only one qualification input is accepted".into());
    }
    let input: QualificationInput = serde_json::from_slice(&std::fs::read(path)?)?;
    if input.cases.is_empty()
        || input.cases.len() > 32
        || !matches!(input.mode.as_str(), "positive" | "mutation")
    {
        return Err("invalid qualification case inventory".into());
    }
    let attempt = StableId::new(&input.attempt_id)?;
    let selection = GenerationTokenizerSelectionV1 {
        provider_id: "qualification-real-engine".to_owned(),
        model: "synthetic-causal-bpe".to_owned(),
        revision: "1".repeat(40),
        manifest_sha256: digest(&input.manifest_sha256)?,
        counting_profile_sha256: digest(&input.profile_sha256)?,
    };
    let runtime = GenerationTokenizerArtifactRuntimeV1 {
        python: input.python,
        python_sha256: digest(&input.python_sha256)?,
        producer: input.producer,
        runtime_root: input.runtime_root,
        artifact_root: input.artifact_root,
        manifest: input.manifest,
    };
    let started = Instant::now();
    let owner = GenerationTokenizerArtifactV1::prepare_for_attempt_until(
        runtime,
        selection,
        attempt.clone(),
        Instant::now() + Duration::from_secs(30),
        &AtomicBool::new(false),
    )?;
    let prepared_ns = started.elapsed().as_nanos();
    let initial = owner.assert_ready_for_attempt(&attempt)?;
    let identity = owner.identity()?;
    assert_eq!(owner.tokenizer_digest(), identity.identity_digest());
    assert_eq!(
        initial.tokenizer_identity_digest(),
        identity.identity_digest()
    );
    assert_eq!(
        initial.counting_profile_sha256(),
        owner.counting_profile_sha256()
    );
    assert_eq!(initial.attempt_id(), &attempt);
    assert!(
        owner
            .assert_ready_for_attempt(&StableId::new("another-actual-attempt")?)
            .is_err()
    );
    assert_eq!(
        owner.assert_ready_for_attempt(&attempt)?.expires_at(),
        initial.expires_at()
    );

    if input.mode == "mutation" {
        // The controlling Python qualification owns and changes only a newly
        // created private fixture. This Rust consumer writes no artifact.
        println!(
            "{}",
            json!({"phase": "prepared", "qualified_production_model": false})
        );
        std::io::stdout().flush()?;
        let mut control = [0_u8; 1];
        std::io::stdin().read_exact(&mut control)?;
        if control != [b'1'] {
            return Err("unexpected qualification control".into());
        }
        assert!(owner.assert_ready_for_attempt(&attempt).is_err());
        assert!(owner.count_tokens(b"count after asset mutation").is_err());
        owner.close()?;
        println!(
            "{}",
            json!({"schema": "hepta.generation-tokenizer-rust-interoperation.v1",
            "passed_functional": true, "mutation_rejected": true, "checked_close": true,
            "production_model_binding_qualified": false, "actual_memory_consumer_qualified": false})
        );
        return Ok(());
    }

    if input.cases.len() != 7 {
        return Err("diagnostic profile requires the original seven payloads".into());
    }
    owner.start_count_phase_diagnostics()?;
    let burst_started = Instant::now();
    let mut observed = Vec::new();
    let burst_result = (|| -> Result<(), Box<dyn Error>> {
        for case in &input.cases {
            let payload = case.payload.as_bytes();
            let context = owner.count_tokens(payload)?;
            let provider = owner.count_final_request_tokens(payload)?;
            if context != case.expected_tokens || provider != case.expected_tokens {
                return Err("diagnostic count differs from the original merge oracle".into());
            }
            observed.push(json!({"payload_sha256": Digest32::of_bytes(payload).to_string(),
                "payload_bytes": payload.len(), "context_tokens": context, "provider_tokens": provider}));
        }
        Ok(())
    })();
    let burst = burst_started.elapsed();
    if let Err(error) = burst_result {
        let closed = owner.close();
        let phases = owner.take_count_phase_diagnostics();
        // Only on failure, after the unchanged burst has stopped and close was
        // attempted. The original Python controller retains this stderr prefix.
        eprintln!(
            "{}",
            json!({
                "schema": "hepta.generation-tokenizer-diagnostic-failure.v1",
                "passed_functional": false, "count_phase_diagnostic": phases.ok(),
                "completed_payloads": observed, "checked_close": closed.is_ok(),
                "close_error": closed.err().map(|value| value.to_string()),
                "burst_ns": burst.as_nanos(), "error": error.to_string(),
                "production_model_binding_qualified": false,
                "actual_memory_consumer_qualified": false
            })
        );
        return Err(error);
    }
    assert!(owner.count_tokens(b"").is_err());
    assert!(owner.count_tokens(&[0xff]).is_err());
    assert!(owner.count_final_request_tokens(&[0xff]).is_err());
    assert_eq!(
        owner.assert_ready_for_attempt(&attempt)?.expires_at(),
        initial.expires_at()
    );
    owner.close()?;
    assert!(owner.assert_ready_for_attempt(&attempt).is_err());
    assert!(owner.count_tokens(b"after explicit close").is_err());
    let phases = owner.take_count_phase_diagnostics()?;
    println!(
        "{}",
        json!({"schema": "hepta.generation-tokenizer-rust-interoperation.v1",
        "passed_functional": true, "prepared_outside_memory_window_ns": prepared_ns,
        "both_trait_count_burst_ns": burst.as_nanos(),
        "both_trait_count_burst_within_one_second": burst < Duration::from_secs(1),
        "same_attempt_and_original_expiry": true, "cases": observed,
        "count_phase_diagnostic": phases, "diagnostic_profile": true,
        "wrong_attempt_rejected": true, "invalid_payloads_rejected": 3,
        "after_close_rejected": true, "checked_close": true,
        "production_model_binding_qualified": false, "actual_memory_consumer_qualified": false})
    );
    Ok(())
}
