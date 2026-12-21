//! Read-only reconciliation of one retained functional fixture, using the original public owner.
use std::fs::{self, File};
use std::path::Path;
use std::str::FromStr;
use codex_hepta_learning_ledger::{DurableRunStartJournal, RunStartAnchor, RunStartObjectiveDispositionV1, RunStartRecovery};
use codex_hepta_types::Digest32;
use serde_json::{Value, json};

fn hash(value: &Value) -> Digest32 {
    let array = value.as_array().expect("32-byte digest array");
    assert_eq!(array.len(), 32);
    let mut bytes = [0_u8; 32];
    for (out, item) in bytes.iter_mut().zip(array) {
        *out = u8::try_from(item.as_u64().expect("digest byte")).expect("bounded digest byte");
    }
    Digest32::from_array(bytes)
}
fn json_file(path: &Path) -> Value {
    serde_json::from_slice(&fs::read(path).expect("retained JSON")).expect("strict JSON")
}
fn complete_frames(bytes: &[u8]) -> Vec<(usize, usize)> {
    assert!(bytes.len() >= 72 && bytes.len() <= 64 * 1024 * 1024);
    assert_eq!(&bytes[..8], b"HEPTRS01");
    let mut at = 72;
    let mut frames = Vec::new();
    while at < bytes.len() {
        assert!(bytes.len() - at >= 8);
        let size = u32::from_be_bytes(bytes[at..at + 4].try_into().unwrap()) as usize;
        let complement = u32::from_be_bytes(bytes[at + 4..at + 8].try_into().unwrap());
        assert!(size > 0 && size <= 2 * 256 * 1024 + 4096);
        assert_eq!(size as u32, !complement);
        let end = at.checked_add(size + 112).unwrap();
        assert!(end <= bytes.len());
        frames.push((at + 48, at + 48 + size));
        at = end;
    }
    assert_eq!(at, bytes.len());
    frames
}
fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 5, "before-journal after-journal runtime warm-profile-snapshot");
    let before_path = Path::new(&args[1]);
    let after_path = Path::new(&args[2]);
    let runtime = Path::new(&args[3]);
    let before_bytes = fs::read(before_path).unwrap();
    let after_bytes = fs::read(after_path).unwrap();
    assert!(after_bytes.starts_with(&before_bytes));
    let old_frames = complete_frames(&before_bytes);
    let new_frames = complete_frames(&after_bytes);
    assert_eq!(old_frames.len(), 2);
    assert_eq!(new_frames.len(), 3);
    let binding = Digest32::from_array(before_bytes[8..40].try_into().unwrap());
    // O_RDONLY handles make any attempted tail truncation or append fail closed.
    let old = DurableRunStartJournal::recover(File::open(before_path).unwrap(), binding, 4096, RunStartRecovery::Unacknowledged).unwrap();
    let old_records = old.records().unwrap();
    assert_eq!(old_records.len(), 2);
    assert!(old.conflicts().unwrap().is_empty());
    let anchor = RunStartAnchor { sequence: 2, chain_digest: old.head_digest() };
    let current = DurableRunStartJournal::recover(File::open(after_path).unwrap(), binding, 4096, RunStartRecovery::Acknowledged(anchor)).unwrap();
    let records = current.records().unwrap();
    assert_eq!(records.len(), 3);
    assert!(current.conflicts().unwrap().is_empty());
    assert_eq!(&records[..2], old_records.as_slice());
    let record = records[2];
    assert_eq!(record.snapshot.run_id.as_str(), "run.capture.3");
    assert_eq!(record.authentication.issuer_id.as_str(), "issuer:test");
    assert_eq!(record.authentication.message_id.as_str(), "objective:3");
    assert_eq!(record.authentication.sequence, 3);
    assert_eq!(record.authentication.key_epoch, 1);
    assert_eq!(record.disposition, RunStartObjectiveDispositionV1::Compiled);
    assert!(!record.admission.authority.grants_any());
    for (index, item) in records.iter().enumerate() {
        assert_eq!(item.snapshot.run_id.as_str(), format!("run.capture.{}", index + 1));
        assert_eq!(item.authentication.sequence, (index + 1) as u64);
        assert_eq!(item.admission.profile_id, record.admission.profile_id);
        assert_eq!(item.admission.profile_revision, record.admission.profile_revision);
        assert_eq!(item.admission.profile_digest, record.admission.profile_digest);
    }
    let exported = json_file(&runtime.join("WARM_EXPORT.json"));
    let owner = exported["agent_id"].as_str().unwrap();
    let profile = codex_hepta_objective::decode_admission_profile_json_v1(&fs::read(&args[4]).unwrap()).unwrap();
    assert_eq!(record.admission.profile_id, profile.profile_id);
    assert_eq!(record.admission.profile_revision, profile.profile_revision.get());
    assert_eq!(record.admission.profile_digest, profile.digest().unwrap());
    let mut domain = b"hepta:agentd:objective-run-start-owner:v1\0".to_vec();
    domain.extend_from_slice(owner.as_bytes());
    domain.extend_from_slice(record.admission.profile_digest.as_array());
    assert_eq!(binding, Digest32::of_bytes(&domain));
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(owner.as_bytes());
    assert_eq!(record.authentication.scope_digest, Digest32::of_bytes(&scope));
    assert_eq!(record.runtime_body_digest, Digest32::of_bytes(b"runtime"));
    assert_eq!(record.snapshot.preference_state_digest, Digest32::of_bytes(b"preference"));
    assert_eq!(record.snapshot.model_tuple_digest, Digest32::of_bytes(b"model"));
    assert_eq!(record.snapshot.prompt_registry_digest, Digest32::of_bytes(b"prompt"));
    assert_eq!(record.snapshot.artifact_set_digest, Digest32::of_bytes(b"artifacts"));
    assert_eq!(record.snapshot.authority_epoch, 1);
    let capture = fs::read(runtime.join("cold-task-inputs/capture")).unwrap();
    assert_eq!(&capture[..8], b"HPTPDI01");
    let size = u32::from_be_bytes(capture[40..44].try_into().unwrap()) as usize;
    assert_eq!(capture.len(), 76 + size);
    let payload = &capture[44..44 + size];
    let input: Value = serde_json::from_slice(payload).unwrap();
    assert_eq!(input["profile"], "hepta.agentd.durable-invocation-input.v1");
    assert_eq!(input["owner"].as_str().unwrap(), owner);
    assert_eq!(input["run_id"], "run.capture.3");
    assert_eq!(input["spawn_generation"], 1);
    assert_eq!(input["publication_sequence"], 3);
    assert_eq!(input["run_generation"].as_u64().unwrap(), record.snapshot.generation);
    assert_eq!(hash(&input["objective_digest"]), record.snapshot.objective_digest);
    let mut fence = b"hepta:agentd:objective-fence:v1\0".to_vec();
    fence.extend_from_slice(owner.as_bytes());
    fence.extend_from_slice(&input["spawn_generation"].as_u64().unwrap().to_be_bytes());
    fence.extend_from_slice(&record.snapshot.generation.to_be_bytes());
    assert_eq!(record.snapshot.fence_digest, Digest32::of_bytes(&fence));
    let (start, end) = new_frames[2];
    let record_digest = Digest32::of_bytes(&after_bytes[start..end]);
    assert_eq!(record_digest, hash(&input["run_start_record"]));
    assert_eq!(current.head_digest(), hash(&input["run_start_chain"]));
    let observation = Digest32::of_parts(&[
        b"hepta.agentd.observed-objective-input.v1", owner.as_bytes(),
        &input["spawn_generation"].as_u64().unwrap().to_be_bytes(), &3_u64.to_be_bytes(),
        record_digest.as_array(), current.head_digest().as_array(),
    ]);
    assert_eq!(observation, hash(&input["objective_observation"]));
    let checkpoint = Digest32::of_parts(&[
        b"hepta.agentd.predecision-frame.v1",
        Digest32::of_bytes(&capture[..40]).as_array(), &1_u64.to_be_bytes(),
        &(size as u64).to_be_bytes(), payload,
    ]);
    assert_eq!(checkpoint.as_array(), &capture[capture.len() - 32..]);
    let admission = json_file(&runtime.join("COLD_NEXT_TASK_ADMISSION.json"));
    assert_eq!(admission["run"], "run.capture.3");
    assert_eq!(Digest32::from_str(admission["task_input"].as_str().unwrap()).unwrap(), checkpoint);
    let scored = json_file(&runtime.join("COLD_SCORED_REQUEST.json"));
    assert_eq!(scored[0], "hepta.agentd.structured-predecision-request.v1");
    assert_eq!(scored[1], "cold-next-task-after-temporal-activation");
    assert_eq!(hash(&scored[2][0]), record.snapshot.objective_digest);
    let result = json_file(&runtime.join("COLD_RESULT.json"));
    assert_eq!(result["new_task"], "run.capture.3");
    assert_eq!(result["pid"], admission["pid"]);
    assert_eq!(result["actual_task_scorer_calls"], 1);
    assert_eq!(result["model_update_authority_calls"], 0);
    assert_eq!(result["new_selector_signatures"], 0);
    assert_eq!(result["new_activation_leases"], 0);
    assert_eq!(fs::read(before_path).unwrap(), before_bytes);
    assert_eq!(fs::read(after_path).unwrap(), after_bytes);
    println!("{}", json!({
        "status":"PASS_ORIGINAL_PUBLIC_JOURNAL_READBACK",
        "old_records":2,"new_records":3,"appended_records":1,"new_run":"run.capture.3",
        "old_prefix_bytes":before_bytes.len(),"new_bytes":after_bytes.len(),
        "binding":binding.to_string(),"old_head":anchor.chain_digest.to_string(),
        "new_head":hash(&input["run_start_chain"]).to_string(),
        "record_digest":record_digest.to_string(),"objective_digest":record.snapshot.objective_digest.to_string(),
        "run_generation":record.snapshot.generation,"capture_checkpoint":checkpoint.to_string(),
        "read_only_file_descriptors":true,"full_old_records_equal":true,
        "original_public_codec_recover_calls":2,"live_training_calls":0,"live_task_scorer_calls":0,
        "new_signature_or_authority":false,"historical_authentication_is_not_reissued":true
    }));
}
