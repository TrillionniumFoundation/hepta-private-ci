#![recursion_limit = "256"]
//! A resident Rust state owner. Only a bound scalar reply crosses stdin.
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::io::Read;
use std::io::Write;

fn bounded(path: &std::ffi::OsStr, limit: usize) -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    std::fs::File::open(path)?
        .take(limit as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() != limit {
        return Err("exact artifact byte length differs".into());
    }
    Ok(bytes)
}

fn state_words(state: &hcsn_qvi::State) -> Vec<u64> {
    state
        .boundary
        .iter()
        .chain(state.active.iter().flatten())
        .chain(state.age.iter().flatten())
        .chain(&state.escape)
        .map(|v| v.to_bits())
        .collect()
}

fn counts(calls: HcsnQviFloor400CallLedgerV1) -> Value {
    let pair =
        |c: HcsnQviTree400CallCountV1| json!({"attempted": c.attempted, "completed": c.completed});
    json!({"initialization": pair(calls.initialization()), "ticks": pair(calls.ticks()),
        "paired_head": pair(calls.paired_head()), "controller_reply": pair(calls.controller()),
        "innovation": pair(calls.innovation()), "attempted_units": calls.attempted_units(),
        "completed_units": calls.completed_units()})
}

fn challenge(value: &HcsnQviFloor400ChallengeV1) -> Value {
    json!({"challenge_digest": value.digest.to_string(), "session_identity": value.session_identity.to_string(),
        "request_digest": value.request_digest.to_string(),
        "output_digest": value.output_digest.to_string(), "floor_digest": value.floor_digest.to_string(),
        "observation_digest": value.observation_digest.to_string(), "state_digest": value.state_digest.to_string(),
        "generation": value.generation, "pre_controller_remaining": value.pre_controller_remaining,
        "input_code": value.input_code, "state_words": state_words(&value.state), "calls": counts(value.calls)})
}

fn visits(values: &[HcsnQviFloor400VisitV1]) -> Vec<Value> {
    values.iter().map(|v| json!({"challenge": challenge(&v.challenge), "returned_word": v.returned_word,
        "reply_accepted": v.reply_accepted, "action": v.action, "probability_plus": v.probability_plus,
        "sign": v.sign, "quote_reconciled": v.quote_reconciled})).collect()
}

fn write_record(value: &Value) -> Result<(), Box<dyn std::error::Error>> {
    let mut stdout = std::io::stdout().lock();
    serde_json::to_writer(&mut stdout, value)?;
    writeln!(stdout)?;
    stdout.flush()?;
    Ok(())
}

fn failed(error: HcsnQviFloor400FailureV1) -> Result<(), Box<dyn std::error::Error>> {
    write_record(
        &json!({"kind": "failure", "profile": HCSN_QVI_FLOOR400_PROFILE_V1,
        "reason": format!("{:?}", error.reason), "calls": counts(error.calls),
        "committed_ticks": error.committed_ticks,
        "last_committed_state_words": error.last_committed_state.as_ref().map(state_words),
        "visits": visits(&error.visits), "authority": "deny_all"}),
    )?;
    Err(error.into())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(/*n*/ 1).collect();
    if args.len() != 3 {
        return Err("expected HCSNO002, HCSNF001 and HCSNFQ01 paths".into());
    }
    let output_bytes = bounded(&args[0], HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2)?;
    let floor_bytes = bounded(&args[1], HCSN_QVI_FLOOR400_MODEL_BYTES_V1)?;
    let request_bytes = bounded(&args[2], HCSN_QVI_FLOOR400_REQUEST_BYTES_V1)?;
    let model = HcsnQviFloor400ModelV1::decode(
        HcsnQviBoundaryOutputModelV2::decode(&output_bytes)?,
        &floor_bytes,
    )?;
    let request = HcsnQviFloor400RequestV1::decode(&request_bytes)?;
    let request_digest = request.digest();
    write_record(
        &json!({"kind": "admitted", "profile": HCSN_QVI_FLOOR400_PROFILE_V1,
        "request_digest": request_digest.to_string(), "floor_digest": model.digest().to_string(),
        "output_digest": model.output_digest().to_string(), "native_digest": model.native_digest().to_string(),
        "request_bytes": request_bytes.len(), "physical_backend": "rust-full400",
        "controller_backend": "external-retained-hia-elf-u8-u32", "actual_elf_calls_counted_by_bridge": true}),
    )?;
    let mut ready = match model.start(request) {
        Ok(value) => value,
        Err(error) => return failed(error),
    };
    loop {
        let pending = match ready.issue() {
            Ok(value) => value,
            Err(error) => return failed(error),
        };
        write_record(
            &json!({"kind": "challenge", "profile": HCSN_QVI_FLOOR400_PROFILE_V1,
            "value": challenge(pending.challenge())}),
        )?;
        let mut reply = Vec::new();
        let read = std::io::stdin()
            .lock()
            .take(HCSN_QVI_FLOOR400_REPLY_BYTES_V1 as u64)
            .read_to_end(&mut reply);
        write_record(&json!({"kind": "reply_bytes", "bytes": reply.len(),
            "sha256": Digest32::of_bytes(&reply).to_string(),
            "hex": reply.iter().map(|b| format!("{b:02x}")).collect::<String>()}))?;
        if read.is_err() {
            return failed(pending.reject_transport());
        }
        let response = match HcsnQviFloor400ReplyV1::decode(&reply) {
            Ok(value) => value,
            Err(_) => return failed(pending.reject_transport()),
        };
        match pending.accept(response) {
            Err(error) => return failed(error),
            Ok(HcsnQviFloor400TransitionV1::Continue(value)) => ready = *value,
            Ok(HcsnQviFloor400TransitionV1::Complete(result)) => {
                let output = &result.output;
                write_record(
                    &json!({"kind": "complete", "profile": HCSN_QVI_FLOOR400_PROFILE_V1,
                    "request_digest": result.request_digest.to_string(), "floor_digest": result.floor_digest.to_string(),
                    "output_digest": output.model_digest.to_string(), "source_digest": output.source_digest.to_string(),
                    "input_digest": output.input_digest.to_string(), "initial_state_words": state_words(&result.initial_state),
                    "state_words": state_words(&output.state), "encoded_words": output.encoded.map(f64::to_bits),
                    "logit_words": output.logits.map(f64::to_bits).to_vec(),
                    "token_probability_words": output.token_probabilities.map(f64::to_bits), "sampled_token": result.token,
                    "image_words": output.image.map(f64::to_bits).to_vec(), "image_u8": output.image_u8.to_vec(),
                    "visits": visits(&result.visits), "calls": counts(result.calls), "committed_ticks": output.executed_ticks,
                    "charged_units": result.charged_units, "remaining_units": result.remaining_units,
                    "inner_base_units": output.charged_units, "legacy_actor_calls": 0, "learned_policy": false,
                    "target_law_consumed": false, "authority": "deny_all"}),
                )?;
                return Ok(());
            }
        }
    }
}
