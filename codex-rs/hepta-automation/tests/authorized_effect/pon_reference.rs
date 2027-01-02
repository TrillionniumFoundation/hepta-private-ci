//! Test-only handoff of public NPQ6 references. No Chain submission or adoption here.
use super::*;
use codex_hepta_automation::AuthorizedTaskFlowEffectRequest;
use std::io::Write;
use std::path::PathBuf;

const LIMIT: usize = 24 * 1024;

// Frozen public outputs of the ordinary Chain fixture exporter, one per role.
const REFERENCES: [(&str, &str); 2] = [
    (
        r#"{"chain_source":"9cd1188d878b12d5c8696265c189149e58e47cbe","configuration_sha256":"3cd2c5ad6f0e00a2d62b4f1bf2ec27eda47482a5821934e9cf1209b9ae9d7947","manifest_sha256":"35fc61bc92c1317f16172663b0ff57f407111004ceced3b94edc29a7dfbee10f","packet_bytes":57412,"packet_sha256":"5de4b54c45366420e3f07ed1e3c4cf0cb3cc8e31305a0560a3ea0a5783a09b00","role":"task","schema":"hepta-pon-local-reference-v1","target_block":"02e976659a93672983ada9714b478364db13573c40eb380be2ca2f0e68a5a28d"}"#,
        "24a42d087dc665b8a0969149fea6bf79e66a83644b9385e301c01cf01cfb85bf",
    ),
    (
        r#"{"chain_source":"9cd1188d878b12d5c8696265c189149e58e47cbe","configuration_sha256":"3cd2c5ad6f0e00a2d62b4f1bf2ec27eda47482a5821934e9cf1209b9ae9d7947","manifest_sha256":"35fc61bc92c1317f16172663b0ff57f407111004ceced3b94edc29a7dfbee10f","packet_bytes":53323,"packet_sha256":"3dc15353225aae651c3f38989ca99e4ce081459e7d6506dda7e7442ef6d9bc4a","role":"evaluator","schema":"hepta-pon-local-reference-v1","target_block":"e4d31c30859dadebc7645c8b9c96927c62d471b480841177c8b54933ccfc9088"}"#,
        "ae65ff5bc446e0d7761842831d474690e0ef13dc0dfb432c9211a6f42c0d6ad6",
    ),
];

struct ReferenceSpool {
    path: PathBuf,
    writes: usize,
}

impl AuthorizedEffectDriver for ReferenceSpool {
    fn dispatch(
        &mut self,
        request: &AuthorizedEffectRequest<'_>,
    ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        let bytes = request.wire_payload;
        let digest = Sha256Digest::for_bytes(bytes);
        assert_eq!(request.intent.operation_id, "pon.stage");
        assert_eq!(request.intent.destination_id, "local:pon-reference");
        assert_eq!(&digest, &request.intent.payload_digest);
        assert_eq!(digest_bytes(&digest), request.binding.payload_sha256);
        assert!(!bytes.is_empty() && bytes.len() <= LIMIT);
        self.writes += 1;
        let mut file = std::fs::File::create_new(&self.path).expect("one local delivery");
        file.write_all(bytes).expect("stage exact reference");
        file.sync_all().expect("sync file");
        drop(file);
        let saved = std::fs::read(&self.path).expect("read staged reference");
        assert_eq!(saved, bytes);
        Ok(AuthorizedEffectProviderReceipt {
            outcome: AuthorizedEffectOutcome::Succeeded,
            receipt_digest: Sha256Digest::for_bytes(&saved),
            provider_ack: None,
        })
    }
}

#[tokio::test]
async fn staged_pon_references_survive_reopen_without_a_second_delivery() {
    for (text, expected_digest) in REFERENCES {
        let wire = text.as_bytes();
        let reference: serde_json::Value = serde_json::from_slice(wire).expect("reference");
        assert_eq!(reference["schema"], "hepta-pon-local-reference-v1");
        assert!(reference["packet_bytes"].as_u64().expect("length") > LIMIT as u64);
        let fixture = Fixture::new();
        let effect = AuthorizedEffectIntent {
            operation_id: "pon.stage".to_string(),
            destination_id: "local:pon-reference".to_string(),
            payload_digest: Sha256Digest::for_bytes(wire),
            final_use_scope_digest: Sha256Digest::for_bytes(b"local-pon-reference-v1"),
            ..intent()
        };
        assert_eq!(effect.payload_digest.as_str(), expected_digest);
        let (store, owner, effect, binding) = prepared_effect_store_for(&fixture, effect).await;
        let (authority, signed, _directory) = final_use(binding.clone(), "pon-stage-reference");
        let mut driver = ReferenceSpool {
            path: fixture._temp.path().join("reference.json"),
            writes: 0,
        };
        let first = store
            .execute_authorized_taskflow_effect(
                &authority,
                &mut driver,
                AuthorizedTaskFlowEffectRequest {
                    intent: &effect,
                    wire_payload: wire,
                    fence: &owner,
                    signed_grant: &signed,
                    expected_binding: &binding,
                    command_id: "pon-reference-dispatch",
                    now_ms: 30,
                },
            )
            .await
            .expect("stage the reference");
        assert_eq!(first.state, TaskFlowStepState::Recorded);
        assert_eq!(first.observation, Some(TaskFlowStepObservation::Succeeded));
        assert_eq!(driver.writes, 1);
        store.close().await;
        let reopened = AutomationStore::open(&fixture.layout)
            .await
            .expect("reopen");
        let again = reopened
            .execute_authorized_taskflow_effect(
                &authority,
                &mut driver,
                AuthorizedTaskFlowEffectRequest {
                    intent: &effect,
                    wire_payload: wire,
                    fence: &owner,
                    signed_grant: &signed,
                    expected_binding: &binding,
                    command_id: "pon-reference-dispatch",
                    now_ms: 31,
                },
            )
            .await;
        assert!(again.is_err());
        assert_eq!(driver.writes, 1);
        let staged = std::fs::read_to_string(&driver.path).expect("cold reference");
        assert_eq!(staged, text);
        reopened.close().await;
        println!("HEPTA_PON_STAGED {expected_digest} {staged}");
    }
}
