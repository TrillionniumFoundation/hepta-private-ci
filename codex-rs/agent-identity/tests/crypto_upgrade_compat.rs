//! Wire-compatibility regressions for the curve25519-dalek 5.1 upgrade.
//!
//! The seed/public key and empty-message signature are RFC 8032 section 7.1 TEST 1:
//! https://www.rfc-editor.org/rfc/rfc8032.html#section-7.1
//! PKCS#8, registration signature, and sealed task fixtures were generated with the
//! official ed25519-dalek 2.2.0 and crypto_box 0.9.1 APIs using that public test seed.
//! They intentionally stay frozen so these checks also cover persisted legacy data.

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use codex_agent_identity::AgentIdentityKey;
use codex_agent_identity::curve25519_secret_key_from_private_key_pkcs8_base64;
use codex_agent_identity::decrypt_task_id_response;
use codex_agent_identity::sign_task_registration_payload;
use codex_agent_identity::verifying_key_from_private_key_pkcs8_base64;
use ed25519_dalek::Signer as _;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

const RFC8032_SEED: &str = "nWGxne/9WmC6hEr0kuwsxERJxWl7MmkZcDusAxyuf2A=";
const RFC8032_PUBLIC_KEY: &str = "11qYAYKxCrfVS/7TyWQHOg7hcvPapiMlrwIaaPcHURo=";
const RFC8032_EMPTY_SIGNATURE: &str =
    "5VZDAMNgrHKQhuLMgG6CioSHfx645dl02HPgZSJJAVVfuIIVkKM7rMYeOXAc+bRr0lv18FlbviRlUUFDjnoQCw==";
const LEGACY_PRIVATE_KEY_PKCS8: &str = "MFECAQEwBQYDK2VwBCIEIJ1hsZ3v/VpguoRK9JLsLMREScVpezJpGXA7rAMcrn9ggSEA11qYAYKxCrfVS/7TyWQHOg7hcvPapiMlrwIaaPcHURo=";
const LEGACY_CURVE_PUBLIC_KEY: &str = "2F4H7CKwrYgVN8L0TWYtGhQ8+DDFespDBdhcepD2ti4=";
const LEGACY_REGISTRATION_SIGNATURE: &str =
    "rOF7oO9RyB+ferfSdwgohaqdcmpNiG1DIbMDTeNlqtsnsofUj6gAGomEBlzNl3ySapJ8iII6GhjdzcPeP5/2BQ==";
const LEGACY_SEALED_TASK: &str =
    "mvkqfZnG+qI+m6EDHL1M0NTchJHLglTnVYd7aQ7vw0fhYW5ak3RnvtUAJuCZysp0FEiFhVedeYA5wfl0r6P8Cb4=";

fn fixture_bytes<const N: usize>(encoded: &str) -> [u8; N] {
    STANDARD
        .decode(encoded)
        .unwrap_or_else(|error| panic!("decode public fixture: {error:?}"))
        .try_into()
        .unwrap_or_else(|error| panic!("fixture has the expected size: {error:?}"))
}

#[test]
fn rfc8032_empty_message_signature_is_unchanged() {
    let signer = SigningKey::from_bytes(&fixture_bytes(RFC8032_SEED));
    assert_eq!(
        (
            signer.verifying_key().to_bytes(),
            signer.sign(b"").to_bytes()
        ),
        (
            fixture_bytes(RFC8032_PUBLIC_KEY),
            fixture_bytes(RFC8032_EMPTY_SIGNATURE),
        ),
    );
}

#[test]
fn stored_legacy_private_key_preserves_signing_and_encryption_keys() {
    let signing_key = verifying_key_from_private_key_pkcs8_base64(LEGACY_PRIVATE_KEY_PKCS8)
        .expect("load legacy signing key");
    let encryption_key =
        curve25519_secret_key_from_private_key_pkcs8_base64(LEGACY_PRIVATE_KEY_PKCS8)
            .expect("load legacy encryption key");
    assert_eq!(
        (
            signing_key.to_bytes(),
            *encryption_key.public_key().as_bytes()
        ),
        (
            fixture_bytes(RFC8032_PUBLIC_KEY),
            fixture_bytes(LEGACY_CURVE_PUBLIC_KEY),
        ),
    );
}

#[test]
fn registration_signature_matches_the_legacy_wire_format() {
    let key = AgentIdentityKey {
        agent_runtime_id: "agent-rfc8032",
        private_key_pkcs8_base64: LEGACY_PRIVATE_KEY_PKCS8,
    };
    let signature = sign_task_registration_payload(key, "2026-12-10T00:00:00Z")
        .expect("sign registration with stored legacy key");
    assert_eq!(signature, LEGACY_REGISTRATION_SIGNATURE);
}

#[test]
fn stored_legacy_sealed_task_id_remains_readable() {
    let key = AgentIdentityKey {
        agent_runtime_id: "agent-rfc8032",
        private_key_pkcs8_base64: LEGACY_PRIVATE_KEY_PKCS8,
    };
    let task_id = decrypt_task_id_response(key, LEGACY_SEALED_TASK)
        .expect("decrypt ciphertext created by crypto_box 0.9.1 with curve25519-dalek 4.1.3");
    assert_eq!(task_id, "task-legacy-22661");
}
