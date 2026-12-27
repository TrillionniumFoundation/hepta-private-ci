use super::*;
use pretty_assertions::assert_eq;
use std::cell::Cell;

#[path = "production_final_use_dispatch_reference.rs"]
mod reference;

fn fixture(
    destination: &str,
) -> (
    AgentId,
    Sha256Digest,
    ProductionDispatchRequest,
    FinalUseBinding,
) {
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cde").unwrap();
    let scope = Sha256Digest::for_bytes(b"scope:final-use:complete");
    let payload = Sha256Digest::for_bytes(b"payload:complete\0tail");
    let operation = Sha256Digest::for_bytes(b"operation:complete");
    let request = ProductionDispatchRequest {
        schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
        namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
        lease_id: "production:final-use:fixture".to_string(),
        occurrence_key: "occurrence:final-use:fixture".to_string(),
        topic: "memory.write".to_string(),
        payload_json: "{\"fact\":\"完整\"}".to_string(),
        payload_sha256: payload.clone(),
        idempotency_key: "idempotency:fixture".to_string(),
        operation_scope_sha256: scope.clone(),
        operation_subject_id: owner.as_str().to_string(),
        operation_destination_id: destination.to_string(),
        operation_semantic_sha256: operation.clone(),
        operation_policy_generation: u64::MAX,
        expected_predecessor_sha256: None,
        operation_digest: operation.clone(),
    };
    let expected = FinalUseBinding {
        subject_id: owner.as_str().to_string(),
        destination_id: destination.to_string(),
        scope_sha256: digest_bytes(&scope).unwrap(),
        payload_sha256: digest_bytes(&payload).unwrap(),
        request_sha256: digest_bytes(&operation).unwrap(),
    };
    (owner, scope, request, expected)
}

fn result(value: Result<(), ProductionWriterError>) -> Result<(), String> {
    value.map_err(|error| format!("{error:?}"))
}

fn malformed(digest: &Sha256Digest, variant: u8) -> Sha256Digest {
    match variant {
        0 => digest.clone(),
        1 => serde_json::from_value(serde_json::json!("")).unwrap(),
        2 => serde_json::from_value(serde_json::json!("0".repeat(/*n*/ 63) + "g")).unwrap(),
        3 => serde_json::from_value(serde_json::json!("A".repeat(/*n*/ 64))).unwrap(),
        _ => unreachable!(),
    }
}

fn assert_original(
    owner: &AgentId,
    destination: &str,
    scope: &Sha256Digest,
    request: &ProductionDispatchRequest,
    expected: &FinalUseBinding,
) {
    assert_eq!(
        result(verify_final_use_dispatch_binding(
            owner,
            destination,
            scope,
            request,
            expected
        )),
        result(reference::verify_final_use_dispatch_binding_original(
            owner,
            destination,
            scope,
            request,
            expected
        )),
    );
}

#[test]
fn final_use_native_preserves_original_five_fields_and_digest_error_precedence() {
    let destination = "destination:完整\0tail";
    let (owner, scope, request, expected) = fixture(destination);
    assert_eq!(
        result(verify_final_use_dispatch_binding(
            &owner,
            destination,
            &scope,
            &request,
            &expected
        )),
        Ok(())
    );
    for mask in 0..32 {
        let mut changed = expected.clone();
        if mask & 1 != 0 {
            changed.subject_id.push('\0');
        }
        if mask & 2 != 0 {
            changed.destination_id.push('界');
        }
        if mask & 4 != 0 {
            changed.scope_sha256[31] ^= 1;
        }
        if mask & 8 != 0 {
            changed.payload_sha256[31] ^= 1;
        }
        if mask & 16 != 0 {
            changed.request_sha256[31] ^= 1;
        }
        for scope_fault in 0..4 {
            for payload_fault in 0..4 {
                for request_fault in 0..4 {
                    let candidate_scope = malformed(&scope, scope_fault);
                    let mut candidate_request = request.clone();
                    candidate_request.payload_sha256 =
                        malformed(&request.payload_sha256, payload_fault);
                    candidate_request.operation_digest =
                        malformed(&request.operation_digest, request_fault);
                    assert_original(
                        &owner,
                        destination,
                        &candidate_scope,
                        &candidate_request,
                        &changed,
                    );
                }
            }
        }
    }
    // Each byte of every fixed digest remains significant, including the end.
    for field in [Field::Scope, Field::Payload, Field::Request] {
        for index in 0..32 {
            let mut changed = expected.clone();
            match field {
                Field::Scope => changed.scope_sha256[index] ^= 1,
                Field::Payload => changed.payload_sha256[index] ^= 1,
                Field::Request => changed.request_sha256[index] ^= 1,
                Field::Subject | Field::Destination => unreachable!(),
            }
            assert_original(&owner, destination, &scope, &request, &changed);
            assert!(matches!(
                verify_final_use_dispatch_binding(&owner, destination, &scope, &request, &changed),
                Err(ProductionWriterError::FinalUse(
                    FinalUseError::BindingMismatch
                ))
            ));
        }
    }
    // The original predicate does not validate these later/independent fields.
    let mut unrelated = request;
    unrelated.namespace.clear();
    unrelated.lease_id.push('\0');
    unrelated.payload_json.push('界');
    unrelated.operation_scope_sha256 = malformed(&scope, /*variant*/ 1);
    unrelated.operation_semantic_sha256 = malformed(&scope, /*variant*/ 2);
    unrelated.expected_predecessor_sha256 = Some(malformed(&scope, /*variant*/ 3));
    assert_original(&owner, destination, &scope, &unrelated, &expected);
    assert_eq!(
        result(verify_final_use_dispatch_binding(
            &owner,
            destination,
            &scope,
            &unrelated,
            &expected
        )),
        Ok(())
    );
}

#[test]
fn final_use_native_preserves_complete_destinations_across_the_abi_buffer_limit() {
    for length in [0, 1, 63, 64, 65, 127, 128, 193, 1_048_593] {
        let destination = "d".repeat(length) + "\0尾";
        let (owner, scope, request, expected) = fixture(&destination);
        assert_original(&owner, &destination, &scope, &request, &expected);
        assert_eq!(
            result(verify_final_use_dispatch_binding(
                &owner,
                &destination,
                &scope,
                &request,
                &expected
            )),
            Ok(())
        );
        let mut other_length = expected.clone();
        other_length.destination_id.push('\0');
        assert_original(&owner, &destination, &scope, &request, &other_length);
        assert!(matches!(
            verify_final_use_dispatch_binding(
                &owner,
                &destination,
                &scope,
                &request,
                &other_length
            ),
            Err(ProductionWriterError::FinalUse(
                FinalUseError::BindingMismatch
            ))
        ));
        for index in [0, length / 2, length.saturating_sub(/*rhs*/ 1)] {
            if index < length {
                let mut changed = expected.clone();
                changed.destination_id.replace_range(index..index + 1, "x");
                assert_original(&owner, &destination, &scope, &request, &changed);
                assert!(matches!(
                    verify_final_use_dispatch_binding(
                        &owner,
                        &destination,
                        &scope,
                        &request,
                        &changed
                    ),
                    Err(ProductionWriterError::FinalUse(
                        FinalUseError::BindingMismatch
                    ))
                ));
            }
        }
    }
    let mut call = codex_utils_hia_native::production_final_use_dispatch_binding;
    let mut policy = Policy { call: &mut call };
    for bytes in [b"".as_slice(), b"a\0b".as_slice(), "主体\0尾".as_bytes()] {
        assert_eq!(result(policy.bytes(Field::Subject, bytes, bytes)), Ok(()));
        assert_eq!(
            result(policy.bytes(Field::Destination, bytes, bytes)),
            Ok(())
        );
    }
}

#[test]
fn final_use_native_reply_faults_fail_at_the_original_boundary_without_fallback() {
    let destination = "r".repeat(/*n*/ 193);
    let (owner, scope, request, expected) = fixture(&destination);
    let original_request = request.clone();
    let original_expected = expected.clone();
    let calls = Cell::new(/*value*/ 0_usize);
    assert_eq!(
        result(verify_with(
            &owner,
            &destination,
            &scope,
            &request,
            &expected,
            &mut |source, output, workspace| {
                calls.set(calls.get() + 1);
                codex_utils_hia_native::production_final_use_dispatch_binding(
                    source, output, workspace,
                )
            }
        )),
        Ok(())
    );
    let total = calls.get();
    for failed_call in 1..=total {
        for fault in 0..5 {
            calls.set(/*val*/ 0);
            let actual = verify_with(
                &owner,
                &destination,
                &scope,
                &request,
                &expected,
                &mut |source, output, workspace| {
                    calls.set(calls.get() + 1);
                    if calls.get() == failed_call && fault == 0 {
                        return Err(NativeAbiError::InvalidRequest);
                    }
                    let length = codex_utils_hia_native::production_final_use_dispatch_binding(
                        source, output, workspace,
                    )?;
                    if calls.get() == failed_call {
                        match fault {
                            1 => return Ok(length - 1),
                            2 => output[127] ^= 1,
                            3 => output[192..200].copy_from_slice(&u64::MAX.to_le_bytes()),
                            4 => {
                                let full_length =
                                    u64::from_le_bytes(source[24..32].try_into().unwrap());
                                let offset = u64::from_le_bytes(source[48..56].try_into().unwrap());
                                let count = u64::from_le_bytes(source[56..64].try_into().unwrap());
                                let illegal = if count == full_length - offset {
                                    2_u64
                                } else {
                                    1_u64
                                };
                                output[192..200].copy_from_slice(&illegal.to_le_bytes());
                            }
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
            assert_eq!(calls.get(), failed_call);
            assert_eq!(
                (&request, &expected),
                (&original_request, &original_expected)
            );
        }
    }
    calls.set(/*val*/ 0);
    let late = verify_with(
        &owner,
        &destination,
        &scope,
        &request,
        &expected,
        &mut |source, output, workspace| {
            calls.set(calls.get() + 1);
            let length = codex_utils_hia_native::production_final_use_dispatch_binding(
                source, output, workspace,
            )?;
            if calls.get() == total {
                output[192..200].copy_from_slice(&16_u64.to_le_bytes());
            }
            Ok(length)
        },
    );
    assert!(matches!(
        late,
        Err(ProductionWriterError::FinalUse(
            FinalUseError::BindingMismatch
        ))
    ));
    assert_eq!(
        (&request, &expected),
        (&original_request, &original_expected)
    );
}

#[test]
fn final_use_native_rejects_impossible_empty_edges_and_malformed_frames_atomically() {
    let mut relabel_empty = |source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
        let length = codex_utils_hia_native::production_final_use_dispatch_binding(
            source, output, workspace,
        )?;
        output[192..200].copy_from_slice(&16_u64.to_le_bytes());
        Ok(length)
    };
    let mut policy = Policy {
        call: &mut relabel_empty,
    };
    assert!(matches!(
        policy.bytes(Field::Destination, &[], &[]),
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
            CognitiveStoreError::NativeBoundary(_)
        )))
    ));
    let mut accept_unequal_length = |source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
        let length = codex_utils_hia_native::production_final_use_dispatch_binding(
            source, output, workspace,
        )?;
        output[192..200].copy_from_slice(&1_u64.to_le_bytes());
        Ok(length)
    };
    let mut policy = Policy {
        call: &mut accept_unequal_length,
    };
    assert!(matches!(
        policy.bytes(Field::Destination, b"a", b"aa"),
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
            CognitiveStoreError::NativeBoundary(_)
        )))
    ));
    for source in [
        vec![0_u8; codec::REQUEST_BYTES],
        vec![0_u8; codec::REQUEST_BYTES - 1],
        vec![0_u8; codec::REQUEST_BYTES + 1],
    ] {
        let mut output = [0xA5_u8; codec::REPLY_BYTES];
        let mut workspace = [0x67_u8; 7];
        assert_eq!(
            codex_utils_hia_native::production_final_use_dispatch_binding(
                &source,
                &mut output,
                &mut workspace
            ),
            Err(NativeAbiError::InvalidRequest)
        );
        assert_eq!(output, [0xA5_u8; codec::REPLY_BYTES]);
        assert_eq!(workspace, [0x67_u8; 7]);
    }
}
