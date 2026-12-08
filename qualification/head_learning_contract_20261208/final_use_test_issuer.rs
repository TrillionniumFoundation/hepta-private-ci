//! Separate qualification issuer process. Keys exist in RAM only and never
//! enter the consumer input, repository, fixture, log or evidence archive.
use std::fs;
use std::io::Read;
use std::path::Path;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;

mod regular_json;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: final_use_test_issuer NEW_ROOT BINDING.json CASE".into());
    }
    let root = Path::new(&args[1]);
    fs::create_dir(root)?;
    let value: Value = regular_json::read_json(Path::new(&args[2]), /*maximum*/ 65_536)?;
    let mut binding: FinalUseBinding = serde_json::from_value(value["binding"].clone())?;
    let mut key_bytes = [0_u8; 32];
    fs::File::open("/dev/urandom")?.read_exact(&mut key_bytes)?;
    let key = SigningKey::from_bytes(&key_bytes);
    let mut nonce = [0_u8; 32];
    fs::File::open("/dev/urandom")?.read_exact(&mut nonce)?;
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let mut start = now.saturating_sub(1000);
    let mut end = now.checked_add(240_000).ok_or("clock overflow")?;
    let mut revoked_grant_ids = std::collections::BTreeSet::new();
    match args[3].as_str() {
        "valid" | "bad_signature" => {}
        "wrong_payload" => binding.payload_sha256[0] ^= 1,
        "wrong_scope" => binding.scope_sha256[0] ^= 1,
        "wrong_request" => binding.request_sha256[0] ^= 1,
        "wrong_subject" => binding.subject_id.push_str(":other"),
        "expired" => {
            start = now.saturating_sub(2000);
            end = now.saturating_sub(1000);
        }
        "revoked" => {
            revoked_grant_ids.insert("qualification:one".to_string());
        }
        _ => return Err("unknown qualification case".into()),
    }
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "qualification:independent-issuer".to_string(),
        authority_epoch: 1,
        grant_id: "qualification:one".to_string(),
        nonce,
        binding,
        not_before_unix_ms: start,
        expires_at_unix_ms: end,
    };
    let mut signature = key.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    if args[3] == "bad_signature" {
        signature[0] ^= 1;
    }
    let config = json!({"state_dir":root.join("authority"),"signer_id":grant.signer_id,
    "verifying_key":key.verifying_key().to_bytes(),"revocations":FinalUseRevocations {
        authority_epoch:1, revision:1, revoked_grant_ids,
    }});
    fs::write(root.join("trust.json"), serde_json::to_vec_pretty(&config)?)?;
    fs::write(
        root.join("grant.json"),
        serde_json::to_vec_pretty(&SignedFinalUseGrant { grant, signature })?,
    )?;
    println!(
        "{}",
        json!({"issuer_pid":std::process::id(),"case":args[3],
        "private_key_written":false,"trust":"synthetic_qualification_only"})
    );
    Ok(())
}
