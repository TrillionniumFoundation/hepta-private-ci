use super::super::ProductionAuthorityLease;
use super::super::ProductionAuthorityToken;
use super::super::ProductionAuthorityVerifier;
use super::super::ProductionCognitiveMutation;
use super::super::ProductionCognitiveMutationCapability;
use super::super::ProductionDurableWriter;
use super::super::now_unix_seconds;
use super::*;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::ForgetMemoryDraft;
use crate::KgFactSetDraft;
use crate::LocalLeaseOutboxError;
use crate::LocalOutcomeState;
use crate::MemoryDraft;
use crate::MemoryRevisionDraft;
use crate::SourceDraft;
use codex_hepta_contracts::AgentId;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::cell::RefCell;
use std::sync::Arc;
use tempfile::TempDir;

struct Fixture {
    writer: Arc<ProductionDurableWriter>,
    capability: ProductionCognitiveMutationCapability,
    access: CognitiveAccess,
    source: SourceDraft,
    draft: MemoryDraft,
    _temp: TempDir,
}

async fn fixture() -> Fixture {
    let temp = TempDir::new().unwrap();
    let root = temp.path().join("fleet");
    std::fs::create_dir_all(&root).unwrap();
    let fleet = HeptaFleetRoot::parse(root.canonicalize().unwrap()).unwrap();
    let owner = AgentId::parse("00000000-0000-4000-8000-000000000001").unwrap();
    let store = CognitiveStore::open(&fleet.layout().agent(&owner))
        .await
        .unwrap();
    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"original semantic receipt grant"),
        /*authority_epoch*/ 9,
        /*owner_epoch*/ 4,
        now_unix_seconds().unwrap() + 3_600,
        ProductionAuthorityToken::from_verified_bytes(b"original-semantic-receipt-token".to_vec())
            .unwrap(),
    )
    .unwrap();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(|_: &ProductionAuthorityLease, _: &AgentId| Ok(()));
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store,
            authority,
            verifier,
            "production:receipt-validation",
            /*generation*/ 1,
        )
        .await
        .unwrap(),
    );
    let capability = writer.cognitive_mutation_capability().unwrap();
    let now = i64::try_from(now_unix_seconds().unwrap()).unwrap();
    let source = SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: crate::LedgerSourceKind::ExplicitMemoryDirective,
        event_key: "receipt-validation:remember".to_string(),
        content: b"Initial durable semantic receipt.".to_vec(),
        observed_at_unix_seconds: now,
    };
    let draft = MemoryDraft {
        stable_key: "receipt-validation-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: "Initial durable semantic receipt.".to_string(),
            verification: crate::MemoryVerification::Verified,
            lifecycle: crate::MemoryLifecycleState::Active,
            valid_from_unix_seconds: now,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    Fixture {
        _temp: temp,
        writer,
        capability,
        access: CognitiveAccess::agent_private(owner),
        source,
        draft,
    }
}

async fn receipt() -> ProductionCognitiveMutationReceiptV1 {
    let fixture = fixture().await;
    fixture
        .capability
        .remember_with_kg(
            &fixture.access,
            &fixture.source,
            &fixture.draft,
            &KgFactSetDraft::default(),
        )
        .await
        .unwrap()
}

fn claimed(text: &str) -> Sha256Digest {
    // The actual type derives Deserialize over String. Test that path,
    // including values that its stricter parse constructor rejects.
    serde_json::from_value(serde_json::Value::String(text.to_string())).unwrap()
}

fn result(value: Result<(), ProductionWriterError>) -> Result<(), String> {
    value.map_err(|error| format!("{error:?}"))
}

#[tokio::test]
async fn cognitive_receipt_native_matches_full_original_and_unbounded_claims() {
    let good = receipt().await;
    let before = good.clone();
    let namespace = good.namespace.clone();
    let mut namespaces = vec![
        namespace.clone(),
        String::new(),
        format!("{namespace}x"),
        format!("{namespace}{}", "x".repeat(/*n*/ 4096)),
        "\0".to_string(),
        "完整".to_string(),
    ];
    for index in 0..namespace.len() {
        let mut bytes = namespace.as_bytes().to_vec();
        bytes[index] ^= 1;
        namespaces.push(String::from_utf8(bytes).unwrap());
    }
    for schema in [0, 1, 2, u32::MAX] {
        for namespace in &namespaces {
            for external_effect in [false, true] {
                let mut changed = good.clone();
                changed.schema_version = schema;
                changed.namespace = namespace.clone();
                changed.external_effect = external_effect;
                assert_eq!(
                    result(changed.validate()),
                    result(changed.validate_original())
                );
            }
        }
    }
    for use_write in [false, true] {
        let original = if use_write {
            &good.write_digest
        } else {
            &good.receipt_sha256
        };
        let mut texts = vec![
            original.as_str().to_string(),
            String::new(),
            original.as_str()[..63].to_string(),
            format!("{}x", original.as_str()),
            format!("{}{}", original.as_str(), "x".repeat(/*n*/ 4096)),
            "\0".repeat(/*n*/ 64),
            "é".repeat(/*n*/ 32),
        ];
        for index in 0..64 {
            let mut bytes = original.as_str().as_bytes().to_vec();
            bytes[index] = if bytes[index] == b'0' { b'1' } else { b'0' };
            texts.push(String::from_utf8(bytes).unwrap());
        }
        for text in texts {
            let mut changed = good.clone();
            if use_write {
                changed.write_digest = claimed(&text);
            } else {
                changed.receipt_sha256 = claimed(&text);
            }
            assert_eq!(
                result(changed.validate()),
                result(changed.validate_original())
            );
        }
    }
    assert_eq!(good, before);
}

#[tokio::test]
async fn cognitive_receipt_native_preserves_digest_effect_order_and_original_error() {
    let good = receipt().await;
    for scenario in 0..7 {
        let mut changed = good.clone();
        match scenario {
            0 => changed.schema_version = 0,
            1 => changed.namespace.push('x'),
            2 => changed.external_effect = true,
            4 => changed.write_digest = claimed("write mismatch"),
            5 => changed.receipt_sha256 = claimed("receipt mismatch"),
            3 | 6 => {}
            _ => unreachable!(),
        }
        let calls = RefCell::new(Vec::new());
        let write = |_: &CognitiveWriteReceipt| {
            calls.borrow_mut().push("write");
            if scenario == 3 {
                Err(ProductionWriterError::Invalid(
                    "original serializer failure".to_string(),
                ))
            } else {
                Ok(good.write_digest.clone())
            }
        };
        let digest = |_: &ProductionCognitiveMutationReceiptV1| {
            calls.borrow_mut().push("receipt");
            good.receipt_sha256.clone()
        };
        let actual = validate_with(
            &changed,
            write,
            digest,
            codex_utils_hia_native::production_cognitive_receipt_validation,
        );
        let actual_calls = calls.take();
        let expected = changed.validate_with_digests_original(write, digest);
        assert_eq!(result(actual), result(expected));
        assert_eq!(actual_calls, calls.take());
    }
    let message = "preserve the exact original serialization error allocation".to_string();
    let pointer = message.as_ptr();
    let actual = validate_with(
        &good,
        |_| Err(ProductionWriterError::Invalid(message)),
        |_| panic!("receipt digest must not run after the original write error"),
        codex_utils_hia_native::production_cognitive_receipt_validation,
    );
    let Err(ProductionWriterError::Invalid(message)) = actual else {
        panic!("original serialization error must pass through");
    };
    assert_eq!(message.as_ptr(), pointer);
}

#[tokio::test]
async fn cognitive_receipt_native_rejects_wrong_reply_edges_before_following_effects() {
    let good = receipt().await;
    for failed_phase in 1..=3 {
        for fault in 0..5 {
            let writes = Cell::new(/*value*/ 0);
            let receipts = Cell::new(/*value*/ 0);
            let calls = Cell::new(/*value*/ 0);
            let actual = validate_with(
                &good,
                |_| {
                    writes.set(writes.get() + 1);
                    Ok(good.write_digest.clone())
                },
                |_| {
                    receipts.set(receipts.get() + 1);
                    good.receipt_sha256.clone()
                },
                |source, output, workspace| {
                    calls.set(calls.get() + 1);
                    if calls.get() == failed_phase && fault == 0 {
                        return Err(NativeAbiError::InvalidRequest);
                    }
                    let length = codex_utils_hia_native::production_cognitive_receipt_validation(
                        source, output, workspace,
                    )?;
                    if calls.get() == failed_phase {
                        match fault {
                            0 => unreachable!(),
                            1 => return Ok(length - 1),
                            2 => output[0] ^= 1,
                            3 => {
                                let invalid_edge = (failed_phase % 3 + 1) as u64;
                                output[codec::REQUEST_BYTES..]
                                    .copy_from_slice(&invalid_edge.to_le_bytes());
                            }
                            4 => output[codec::REQUEST_BYTES..]
                                .copy_from_slice(&u64::MAX.to_le_bytes()),
                            _ => unreachable!(),
                        }
                    }
                    Ok(length)
                },
            );
            assert!(matches!(
                actual,
                Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
                    CognitiveStoreError::NativeBoundary(_)
                )))
            ));
            assert_eq!(calls.get(), failed_phase);
            assert_eq!(writes.get(), usize::from(failed_phase >= 2));
            assert_eq!(receipts.get(), usize::from(failed_phase == 3));
        }
    }
}

#[tokio::test]
async fn cognitive_receipt_native_real_remember_correct_forget_keep_durable_results() {
    let fixture = fixture().await;
    let remembered = fixture
        .capability
        .remember_with_kg(
            &fixture.access,
            &fixture.source,
            &fixture.draft,
            &KgFactSetDraft::default(),
        )
        .await
        .unwrap();
    let mut source = fixture.source.clone();
    source.event_key = "receipt-validation:correct".to_string();
    source.content = b"Corrected durable semantic receipt.".to_vec();
    let mut draft = fixture.draft.revision.clone();
    draft.content = "Corrected durable semantic receipt.".to_string();
    let corrected = fixture
        .capability
        .correct_with_kg(
            &fixture.access,
            &remembered.write.memory.id.memory_id,
            remembered.write.memory.id.revision,
            &source,
            &draft,
            &KgFactSetDraft::default(),
        )
        .await
        .unwrap();
    source.event_key = "receipt-validation:forget".to_string();
    source.content = b"Withdraw durable semantic receipt.".to_vec();
    let forgotten = fixture
        .capability
        .forget_with_kg(
            &fixture.access,
            &corrected.write.memory.id.memory_id,
            corrected.write.memory.id.revision,
            &source,
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: "Withdraw durable semantic receipt.".to_string(),
                valid_from_unix_seconds: source.observed_at_unix_seconds,
                citations: Vec::new(),
            },
        )
        .await
        .unwrap();
    for receipt in [remembered, corrected, forgotten] {
        let before = receipt.clone();
        assert_eq!(
            result(receipt.validate()),
            result(receipt.validate_original())
        );
        assert_eq!(result(receipt.validate()), Ok(()));
        let occurrence = format!("cognitive-mutation:{}", receipt.operation_digest.as_str());
        assert_eq!(
            fixture.writer.status(&occurrence).await.unwrap(),
            LocalOutcomeState::Committed
        );
        assert_eq!(receipt, before);
    }
}
