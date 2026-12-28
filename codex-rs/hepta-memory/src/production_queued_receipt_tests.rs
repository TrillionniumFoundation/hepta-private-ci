use super::*;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use tempfile::TempDir;

#[path = "production_queued_receipt_reference.rs"]
mod reference;

struct Allow;
impl ProductionAuthorityVerifier for Allow {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        Ok(())
    }
}

struct Deny;
impl ProductionAuthorityVerifier for Deny {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        Err("fixed live verifier refusal".to_string())
    }
}

fn raw_digest(value: &str) -> Sha256Digest {
    // This is the original serde representation, not the stricter parse API.
    serde_json::from_value(serde_json::json!(value)).unwrap()
}

async fn fixture(
    lease_id: &str,
    grant: Sha256Digest,
) -> (TempDir, ProductionDurableWriter, ProductionQueuedReceipt) {
    let temp = TempDir::new().unwrap();
    let root = temp.path().join("fleet");
    std::fs::create_dir_all(&root).unwrap();
    let fleet = HeptaFleetRoot::parse(root.canonicalize().unwrap()).unwrap();
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cde").unwrap();
    let store = CognitiveStore::open(&fleet.layout().agent(&owner))
        .await
        .unwrap();
    let expiry = now_unix_seconds().unwrap() + 3600;
    // Preserve the original generation-seven receipt with a real append-only
    // history: a fresh production lease must start at generation one.
    for generation in 1..7 {
        let predecessor_authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            grant.clone(),
            /*authority_epoch*/ generation,
            /*owner_epoch*/ 4,
            expiry,
            ProductionAuthorityToken::from_verified_bytes(
                format!("independently supplied predecessor token {generation}").into_bytes(),
            )
            .unwrap(),
        )
        .unwrap();
        let predecessor = ProductionDurableWriter::open(
            store.clone(),
            predecessor_authority,
            &Allow,
            lease_id,
            generation,
        )
        .await
        .unwrap();
        predecessor.release().await.unwrap();
    }
    let authority = ProductionAuthorityLease::from_verified_parts(
        owner,
        grant,
        /*authority_epoch*/ 9,
        /*owner_epoch*/ 4,
        expiry,
        ProductionAuthorityToken::from_verified_bytes(b"independently supplied token".to_vec())
            .unwrap(),
    )
    .unwrap();
    let writer =
        ProductionDurableWriter::open(store, authority, &Allow, lease_id, /*generation*/ 7)
            .await
            .unwrap();
    let receipt = writer
        .admit(
            "receipt:binding:occurrence",
            "memory.write",
            "{\"complete\":\"界\"}",
        )
        .await
        .unwrap();
    (temp, writer, receipt)
}

fn result(value: Result<(), ProductionWriterError>) -> Result<(), String> {
    value.map_err(|error| format!("{error:?}"))
}

fn assert_original(writer: &ProductionDurableWriter, receipt: &ProductionQueuedReceipt) {
    assert_eq!(
        result(writer.validate_queued_receipt(receipt)),
        result(writer.validate_queued_receipt_original(receipt))
    );
}

#[tokio::test]
async fn queued_receipt_native_preserves_each_original_field_and_ignored_fields() {
    let (_temp, writer, receipt) =
        fixture("production:receipt:完整", Sha256Digest::for_bytes(b"grant")).await;
    assert_eq!(result(writer.validate_queued_receipt(&receipt)), Ok(()));
    let mutations: [fn(&mut ProductionQueuedReceipt); 14] = [
        |item| item.schema_version = u32::MAX,
        |item| item.namespace.push('\0'),
        |item| item.lease_id.push('x'),
        |item| {
            item.owner_agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cff").unwrap()
        },
        |item| item.authority_grant_digest = raw_digest("different complete grant"),
        |item| item.authority_epoch = u64::MAX,
        |item| item.owner_epoch = 0,
        |item| item.generation = u64::MAX,
        |item| item.inherited_from_generation = Some(item.generation),
        |item| item.inherited_from_generation = Some(u64::MAX),
        |item| item.fencing_token_digest = raw_digest(""),
        |item| item.fencing_token_digest = raw_digest("0".repeat(/*n*/ 65).as_str()),
        |item| item.payload_json.push('\0'),
        |item| item.payload_sha256 = raw_digest("not a 64 byte digest"),
    ];
    for mutate in mutations {
        let mut candidate = receipt.clone();
        mutate(&mut candidate);
        assert_original(&writer, &candidate);
        assert!(matches!(
            writer.validate_queued_receipt(&candidate),
            Err(ProductionWriterError::StaleReceipt)
        ));
    }
    for inherited in [None, Some(0), Some(6), Some(7), Some(u64::MAX)] {
        let mut candidate = receipt.clone();
        candidate.inherited_from_generation = inherited;
        assert_original(&writer, &candidate);
    }
    // These fields belong to later durable binding checks, not this predicate.
    let mut ignored = receipt.clone();
    ignored.topic.push('\0');
    ignored.occurrence_key.push('界');
    assert_original(&writer, &ignored);
    assert_eq!(result(writer.validate_queued_receipt(&ignored)), Ok(()));
}

#[tokio::test]
async fn queued_receipt_keeps_full_deserialized_grant_and_maximum_original_lease() {
    let lease_id = "l".repeat(/*n*/ 512);
    let grant = "g".repeat(/*n*/ 193) + "\0tail界";
    let (_temp, writer, receipt) = fixture(&lease_id, raw_digest(&grant)).await;
    assert_original(&writer, &receipt);
    assert_eq!(result(writer.validate_queued_receipt(&receipt)), Ok(()));
    for offset in [0, 63, 64, 127, 128, 192] {
        let mut candidate = receipt.clone();
        let mut changed = grant.clone();
        changed.replace_range(offset..offset + 1, "q");
        candidate.authority_grant_digest = raw_digest(&changed);
        assert_original(&writer, &candidate);
        assert!(matches!(
            writer.validate_queued_receipt(&candidate),
            Err(ProductionWriterError::StaleReceipt)
        ));
    }
    for offset in [0, 63, 64, 255, 256, 511] {
        let mut candidate = receipt.clone();
        candidate.lease_id.replace_range(offset..offset + 1, "m");
        assert_original(&writer, &candidate);
        assert!(matches!(
            writer.validate_queued_receipt(&candidate),
            Err(ProductionWriterError::StaleReceipt)
        ));
    }
}

#[tokio::test]
async fn queued_receipt_missing_token_keeps_original_short_circuit_order() {
    let (_temp, mut writer, receipt) = fixture(
        "production:receipt:token-order",
        Sha256Digest::for_bytes(b"grant"),
    )
    .await;
    writer.authority.token = None;
    let mut late = receipt.clone();
    late.fencing_token_digest = raw_digest("");
    late.payload_json.push('x');
    for candidate in [&receipt, &late] {
        assert_original(&writer, candidate);
        assert!(matches!(
            writer.validate_queued_receipt(candidate),
            Err(ProductionWriterError::AuthorityRejected(_))
        ));
    }
    for mutation in [
        (|item: &mut ProductionQueuedReceipt| item.schema_version = 0)
            as fn(&mut ProductionQueuedReceipt),
        |item| item.namespace.clear(),
        |item| item.inherited_from_generation = Some(item.generation),
    ] {
        let mut earlier = late.clone();
        mutation(&mut earlier);
        assert_original(&writer, &earlier);
        assert!(matches!(
            writer.validate_queued_receipt(&earlier),
            Err(ProductionWriterError::StaleReceipt)
        ));
    }
}

#[test]
fn queued_receipt_native_preserves_full_width_epochs_and_inherited_order() {
    let mut call = codex_utils_hia_native::production_queued_receipt_binding;
    let mut policy = Policy { call: &mut call };
    let values = [0, 1, u64::from(u32::MAX), u64::MAX - 1, u64::MAX];
    for field in [
        Field::Schema,
        Field::AuthorityEpoch,
        Field::OwnerEpoch,
        Field::Generation,
    ] {
        for actual in values {
            for expected in values {
                assert_eq!(
                    policy.scalar(field, actual, expected).is_ok(),
                    actual == expected
                );
            }
        }
    }
    for generation in values {
        for source in [None, Some(0), Some(1), Some(u64::MAX - 1), Some(u64::MAX)] {
            assert_eq!(
                policy.inherited(source, generation).is_ok(),
                source.is_none_or(|value| value < generation)
            );
        }
    }
}

#[test]
fn queued_receipt_complete_bytes_cross_the_native_buffer_limit_without_truncation() {
    let mut call = codex_utils_hia_native::production_queued_receipt_binding;
    let mut policy = Policy { call: &mut call };
    for length in [0, 1, 63, 64, 65, 127, 128, 129, 257, 1_048_593] {
        let bytes: Vec<u8> = (0..length).map(|offset| (offset % 251) as u8).collect();
        assert_eq!(result(policy.bytes(Field::Grant, &bytes, &bytes)), Ok(()));
        let mut unequal_length = bytes.clone();
        unequal_length.push(0);
        assert!(matches!(
            policy.bytes(Field::Grant, &bytes, &unequal_length),
            Err(ProductionWriterError::StaleReceipt)
        ));
        if length != 0 {
            for offset in [0, length / 2, length - 1] {
                let mut changed = bytes.clone();
                changed[offset] ^= 1;
                assert!(matches!(
                    policy.bytes(Field::Grant, &bytes, &changed),
                    Err(ProductionWriterError::StaleReceipt)
                ));
            }
        }
    }
}

#[tokio::test]
async fn queued_receipt_native_reply_faults_never_fall_back_or_skip_a_piece() {
    let lease_id = "q".repeat(/*n*/ 512);
    let (_temp, writer, receipt) = fixture(&lease_id, Sha256Digest::for_bytes(b"grant")).await;
    for fault in 0..7 {
        let calls = Cell::new(/*value*/ 0);
        let actual = validate_with(&writer, &receipt, &mut |source, output, workspace| {
            calls.set(calls.get() + 1);
            let field = u64::from_le_bytes(source[8..16].try_into().unwrap());
            if (fault == 5 && field != Field::Lease as u64)
                || (fault == 6 && field != Field::Inherited as u64)
            {
                return codex_utils_hia_native::production_queued_receipt_binding(
                    source, output, workspace,
                );
            }
            if fault == 0 {
                return Err(NativeAbiError::InvalidRequest);
            }
            let length = codex_utils_hia_native::production_queued_receipt_binding(
                source, output, workspace,
            )?;
            match fault {
                1 => return Ok(length - 1),
                2 => output[0] ^= 1,
                3 => output[192..200].copy_from_slice(&u64::MAX.to_le_bytes()),
                4 => output[192..200].copy_from_slice(&2_u64.to_le_bytes()),
                5 => output[192..200].copy_from_slice(&1_u64.to_le_bytes()),
                6 => output[192..200].copy_from_slice(&16_u64.to_le_bytes()),
                _ => unreachable!(),
            }
            Ok(length)
        });
        assert!(matches!(
            actual,
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
                CognitiveStoreError::NativeBoundary(_)
            )))
        ));
        assert_eq!(
            calls.get(),
            match fault {
                5 => 3,
                6 => 16,
                _ => 1,
            }
        );
    }
}

#[test]
fn queued_receipt_empty_field_cannot_be_relabelled_as_stale() {
    let mut corrupt = |source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
        let length =
            codex_utils_hia_native::production_queued_receipt_binding(source, output, workspace)?;
        output[192..200].copy_from_slice(&16_u64.to_le_bytes());
        Ok(length)
    };
    let mut policy = Policy { call: &mut corrupt };
    assert!(matches!(
        policy.bytes(Field::Grant, &[], &[]),
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
            CognitiveStoreError::NativeBoundary(_)
        )))
    ));
    assert!(matches!(
        policy.inherited(/*source*/ None, /*generation*/ 0),
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
            CognitiveStoreError::NativeBoundary(_)
        )))
    ));
}

#[test]
fn queued_receipt_invalid_frame_keeps_output_and_workspace_unchanged() {
    let source = [0_u8; codec::REQUEST_BYTES];
    let mut output = [0xA5_u8; codec::REPLY_BYTES];
    let mut workspace = [0x67_u8; 7];
    assert_eq!(
        codex_utils_hia_native::production_queued_receipt_binding(
            &source,
            &mut output,
            &mut workspace
        ),
        Err(NativeAbiError::InvalidRequest),
    );
    assert_eq!(output, [0xA5_u8; codec::REPLY_BYTES]);
    assert_eq!(workspace, [0x67_u8; 7]);
}

#[tokio::test]
async fn queued_receipt_public_callers_keep_live_verification_before_native_binding() {
    let (_temp, mut writer, receipt) = fixture(
        "production:receipt:call-order",
        Sha256Digest::for_bytes(b"grant"),
    )
    .await;
    let mut stale = receipt.clone();
    stale.schema_version = 0;
    let before = writer.lease.head_witness().await.unwrap();
    assert!(matches!(
        writer
            .final_use_binding(&stale, "qualified-destination")
            .await,
        Err(ProductionWriterError::StaleReceipt)
    ));
    assert!(matches!(
        writer
            .claim_dispatch_lease(&stale, /*lease_duration_ms*/ 1000)
            .await,
        Err(ProductionWriterError::StaleReceipt)
    ));
    assert_eq!(writer.lease.head_witness().await.unwrap(), before);
    writer.live_verifier = Some(Arc::new(Deny));
    for result in [
        writer
            .final_use_binding(&stale, "qualified-destination")
            .await
            .map(|_| ()),
        writer
            .claim_dispatch_lease(&stale, /*lease_duration_ms*/ 1000)
            .await
            .map(|_| ()),
    ] {
        assert!(
            matches!(result, Err(ProductionWriterError::AuthorityRejected(ref message)) if message == "fixed live verifier refusal")
        );
    }
    assert_eq!(writer.lease.head_witness().await.unwrap(), before);
}
