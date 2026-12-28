use super::*;
use crate::FederatedEvidenceItemV2;
use crate::MAX_FEDERATED_RESULTS_V2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn fixtures() -> (
    FederatedQueryV2,
    FederatedLeaseV2,
    RemoteFederatedResponseV2,
    FederationAuthorityObservationV2,
) {
    let id = StableId::new("federation:terminal").unwrap_or_else(|error| panic!("{error}"));
    let digest = Digest32::of_bytes(b"terminal generation");
    let query = FederatedQueryV2 {
        query_id: id.clone(),
        peer_id: id.clone(),
        principal_id: id.clone(),
        scope_digest: digest,
        purpose_digest: digest,
        generation_vector_digest: digest,
        query_digest: digest,
        maximum_results: 2,
        deadline_unix_ms: u64::MAX,
        lease_epoch: 1,
        nonce_digest: digest,
    };
    let lease = FederatedLeaseV2 {
        lease_id: id.clone(),
        query_id: id.clone(),
        peer_id: id.clone(),
        principal_id: id.clone(),
        scope_digest: digest,
        purpose_digest: digest,
        generation_vector_digest: digest,
        query_binding_digest: query.binding_digest(),
        lease_epoch: 1,
        expires_unix_ms: u64::MAX - 1,
        revoked: false,
    };
    let response = RemoteFederatedResponseV2 {
        peer_id: id,
        query_binding_digest: query.binding_digest(),
        scope_digest: digest,
        purpose_digest: digest,
        generation_vector_digest: digest,
        response_digest: digest,
        observed_frontier: 1,
        expires_unix_ms: u64::MAX - 2,
        items: Vec::new(),
        completeness: FederatedCompletenessV2::Partial,
        terminal_observed: true,
    };
    let observation = FederationAuthorityObservationV2 {
        query_binding_digest: query.binding_digest(),
        lease_epoch: 1,
        observed_unix_ms: 1,
        authority_expires_unix_ms: u64::MAX,
        state: FederationAuthorityStateV2::Current,
    };
    (query, lease, response, observation)
}

fn original_plan(
    query: &FederatedQueryV2,
    lease: &FederatedLeaseV2,
    response: RemoteFederatedResponseV2,
    authority_observation: &FederationAuthorityObservationV2,
) -> TerminalPlan {
    let (items, truncated_items, completeness, validity, expires_unix_ms) = include!(
        "../../../hia/tests/fixtures/federation_terminal_plan/original_terminal_expression.rs.txt"
    );
    TerminalPlan {
        retained: items.len(),
        truncated: u32::try_from(truncated_items).unwrap_or(u32::MAX),
        completeness,
        validity,
        expires_unix_ms,
    }
}

#[test]
fn native_terminal_plan_matches_original_on_production_types() {
    let (mut query, lease, mut response, mut authority) = fixtures();
    let current_generation = query.generation_vector_digest;
    let old_generation = Digest32::of_bytes(b"older terminal generation");
    for count in [0, 1, 2, 511, 512] {
        response.items = (0..count)
            .map(|index| {
                let record_id = StableId::new(format!("record:{index}"))
                    .unwrap_or_else(|error| panic!("{error}"));
                FederatedEvidenceItemV2 {
                    source_owner_id: query.peer_id.clone(),
                    record_id,
                    record_revision: Revision::new(/*value*/ 1)
                        .unwrap_or_else(|error| panic!("{error}")),
                    record_digest: current_generation,
                    support_digest: current_generation,
                    validity_digest: current_generation,
                }
            })
            .collect();
        let terminal = if count == 0 {
            FederatedCompletenessV2::Empty
        } else {
            FederatedCompletenessV2::Complete
        };
        for maximum in [1, 2, 511, 512] {
            query.maximum_results = maximum;
            for generation in [current_generation, old_generation] {
                response.generation_vector_digest = generation;
                for state in [
                    FederationAuthorityStateV2::Current,
                    FederationAuthorityStateV2::Revoked,
                    FederationAuthorityStateV2::StaleGeneration,
                ] {
                    authority.state = state;
                    for completeness in [terminal, FederatedCompletenessV2::Partial] {
                        response.completeness = completeness;
                        let before = response.clone();
                        assert_eq!(
                            terminal_plan(&query, &lease, &response, &authority),
                            original_plan(&query, &lease, response.clone(), &authority),
                        );
                        assert_eq!(response, before);
                    }
                }
            }
        }
    }
}

#[test]
fn native_terminal_expiry_preserves_full_unsigned_domain() {
    let (base_query, base_lease, base_response, base_authority) = fixtures();
    for value in [
        1,
        2,
        (1_u64 << 32) - 1,
        1_u64 << 32,
        (1_u64 << 63) - 1,
        1_u64 << 63,
        (1_u64 << 63) + 1,
        u64::MAX - 1,
        u64::MAX,
    ] {
        for selected in 0..4 {
            let mut query = base_query.clone();
            let mut lease = base_lease.clone();
            let mut response = base_response.clone();
            let mut authority = base_authority.clone();
            match selected {
                0 => query.deadline_unix_ms = value,
                1 => lease.expires_unix_ms = value,
                2 => response.expires_unix_ms = value,
                3 => authority.authority_expires_unix_ms = value,
                _ => unreachable!(),
            }
            assert_eq!(
                terminal_plan(&query, &lease, &response, &authority),
                original_plan(&query, &lease, response, &authority),
            );
        }
    }
}

#[test]
fn native_reply_admission_rejects_binding_and_accounting_mutations() {
    let mut source = [0_u8; REQUEST_BYTES];
    for (index, value) in [1_u64, 0, 2, 5, 0, 100, 90, 80, 95, 0]
        .into_iter()
        .enumerate()
    {
        source[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
    }
    source[80] = 1;
    source[112] = 1;
    let mut output = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::federation_terminal_plan(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("{error:?}"));
    assert!(admit_reply(&source, &output, written).is_ok());
    for index in 64..REPLY_BYTES {
        let mut corrupted = output;
        corrupted[index] ^= 1;
        assert!(admit_reply(&source, &corrupted, written).is_err());
    }
    for (index, value) in [
        (0, 0_u64),
        (0, 2),
        (1, 513),
        (2, 513),
        (1, 1),
        (3, 3),
        (4, 3),
        (5, 0),
        (5, 79),
        (5, 90),
        (6, 1),
        (7, 1),
    ] {
        let mut corrupted = output;
        corrupted[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
        assert!(admit_reply(&source, &corrupted, written).is_err());
    }
    for wrong_length in [0, 207, 209, u32::MAX] {
        assert!(admit_reply(&source, &output, wrong_length).is_err());
    }
}

#[test]
fn native_reply_admission_rejects_coordinated_state_and_prefix_mutations() {
    struct Case {
        name: &'static str,
        authority: u64,
        count: u64,
        remote_completeness: u64,
        generation_mismatch: bool,
        mutations: &'static [(usize, u64)],
    }
    let cases = [
        Case {
            name: "revoked observation relabeled as valid evidence",
            authority: 1,
            count: 1,
            remote_completeness: 0,
            generation_mismatch: false,
            mutations: &[(1, 1), (3, 0), (4, 0)],
        },
        Case {
            name: "stale generation relabeled as valid evidence",
            authority: 0,
            count: 1,
            remote_completeness: 0,
            generation_mismatch: true,
            mutations: &[(1, 1), (3, 0), (4, 0)],
        },
        Case {
            name: "stale authority relabeled as revoked",
            authority: 2,
            count: 1,
            remote_completeness: 0,
            generation_mismatch: false,
            mutations: &[(4, 2)],
        },
        Case {
            name: "revoked authority relabeled as stale",
            authority: 1,
            count: 1,
            remote_completeness: 0,
            generation_mismatch: false,
            mutations: &[(4, 1)],
        },
        Case {
            name: "empty partial response relabeled as empty complete coverage",
            authority: 0,
            count: 0,
            remote_completeness: 1,
            generation_mismatch: false,
            mutations: &[(3, 2)],
        },
        Case {
            name: "balanced accounting conceals an incomplete retained prefix",
            authority: 0,
            count: 5,
            remote_completeness: 0,
            generation_mismatch: false,
            mutations: &[(1, 1), (2, 4)],
        },
        Case {
            name: "nonempty partial response relabeled as complete",
            authority: 0,
            count: 1,
            remote_completeness: 1,
            generation_mismatch: false,
            mutations: &[(3, 0)],
        },
        Case {
            name: "complete response relabeled as partial",
            authority: 0,
            count: 1,
            remote_completeness: 0,
            generation_mismatch: false,
            mutations: &[(3, 1)],
        },
        Case {
            name: "empty response relabeled as partial",
            authority: 0,
            count: 0,
            remote_completeness: 2,
            generation_mismatch: false,
            mutations: &[(3, 1)],
        },
        Case {
            name: "truncated response relabeled as complete",
            authority: 0,
            count: 5,
            remote_completeness: 0,
            generation_mismatch: false,
            mutations: &[(3, 0)],
        },
    ];
    for case in cases {
        let mut source = [0_u8; REQUEST_BYTES];
        let words = [
            1,
            case.authority,
            2,
            case.count,
            case.remote_completeness,
            100,
            90,
            80,
            95,
            0,
        ];
        for (index, value) in words.into_iter().enumerate() {
            source[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
        }
        source[80] = 1;
        source[112] = if case.generation_mismatch { 2 } else { 1 };
        let mut output = [0_u8; REPLY_BYTES];
        let written =
            codex_utils_hia_native::federation_terminal_plan(&source, &mut output, &mut [])
                .unwrap_or_else(|error| panic!("{error:?}"));
        assert!(
            admit_reply(&source, &output, written).is_ok(),
            "unaltered native reply: {}",
            case.name,
        );
        for &(index, value) in case.mutations {
            output[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
        }
        assert!(
            admit_reply(&source, &output, written).is_err(),
            "coordinated mutation: {}",
            case.name,
        );
    }
}
