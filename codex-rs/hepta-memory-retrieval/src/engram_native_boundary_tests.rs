//! Failure injection through production arithmetic, codec and receipt validation.
//! Native-feature runs still execute the real rank and successful Q32 calls.

use std::cell::Cell;

use codex_hepta_types::FixedQ32Error;

use super::*;

fn nodes() -> Result<Vec<EngramNodeV1>, Box<dyn StdError>> {
    let generation_vector_digest = Digest32::of_bytes(b"engram-boundary-generation");
    ["node:one", "node:two"]
        .into_iter()
        .map(|name| {
            Ok(EngramNodeV1 {
                node_id: StableId::new(name)?,
                population: EngramPopulationV1::SemanticConcept,
                support: vec![EngramSupportV1 {
                    record_id: StableId::new("record:one")?,
                    record_revision: Revision::new(/*value*/ 1)?,
                }],
                threshold: FixedQ32::ZERO,
                confidence: ProbabilityQ32::ONE,
                generation_vector_digest,
            })
        })
        .collect()
}

#[test]
fn sparse_selection_refuses_native_subtraction_failure_without_publishing_zero_activation()
-> Result<(), Box<dyn StdError>> {
    let nodes = nodes()?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    policy.lateral_inhibition = FixedQ32::ZERO;
    let raw = [FixedQ32::ONE, FixedQ32::from_raw(FixedQ32::ONE.raw() / 2)];
    let before = [
        FixedQ32::from_raw(/*raw*/ 17),
        FixedQ32::from_raw(/*raw*/ 23),
    ];

    for fail_at in [1, 2] {
        let mut activation = before;
        let calls = Cell::new(/*value*/ 0);
        let final_order_called = Cell::new(/*value*/ false);
        let result = sparse_select_with_inhibition(
            &nodes,
            &raw,
            &mut activation,
            &policy,
            |group| {
                group.sort_unstable();
                Ok(())
            },
            |ranked| {
                final_order_called.set(/*val*/ true);
                ranked.sort_unstable();
                Ok(())
            },
            |value, inhibition| {
                calls.set(calls.get() + 1);
                fixed::inhibit_with(value, inhibition, |left, right| {
                    if calls.get() == fail_at {
                        Err(FixedQ32Error::NativeBoundary)
                    } else {
                        left.checked_sub(right)
                    }
                })
            },
        );
        assert_eq!(
            (result, activation, calls.get(), final_order_called.get()),
            (
                Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary)),
                before,
                fail_at,
                false,
            )
        );
    }
    Ok(())
}

#[test]
fn sparse_selection_retains_numeric_overflow_saturation_and_other_selected_nodes()
-> Result<(), Box<dyn StdError>> {
    let nodes = nodes()?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    policy.lateral_inhibition = FixedQ32::ZERO;
    let raw = [FixedQ32::ONE, FixedQ32::from_raw(FixedQ32::ONE.raw() / 2)];
    let mut activation = [
        FixedQ32::from_raw(/*raw*/ 17),
        FixedQ32::from_raw(/*raw*/ 23),
    ];
    let calls = Cell::new(/*value*/ 0);
    let result = sparse_select_with_inhibition(
        &nodes,
        &raw,
        &mut activation,
        &policy,
        |group| {
            group.sort_unstable();
            Ok(())
        },
        |ranked| {
            ranked.sort_unstable();
            Ok(())
        },
        |value, inhibition| {
            calls.set(calls.get() + 1);
            fixed::inhibit_with(value, inhibition, |left, right| {
                if calls.get() == 1 {
                    Err(FixedQ32Error::Overflow)
                } else {
                    left.checked_sub(right)
                }
            })
        },
    );
    assert_eq!(
        (result, activation, calls.get()),
        (Ok(()), [FixedQ32::ZERO, raw[1]], 2)
    );
    Ok(())
}

#[derive(Clone, Copy)]
enum BoundaryFault {
    Invocation,
    MalformedReply,
}

fn recalled_packet() -> Result<RecallPacketV1, EngramErrorV1> {
    let cue = cue();
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("native-boundary-engram"),
        vec![node(
            "node:recalled",
            EngramPopulationV1::SemanticConcept,
            vec![support(/*number*/ 1)],
            FixedQ32::ZERO,
        )],
        Vec::new(),
    )?;
    let packet = recall_with_engram(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
        &snapshot,
        &EngramDynamicsPolicyV1::product_default()?,
    )?;
    assert_eq!(packet.disposition, RecallDispositionV1::Recalled);
    assert!(
        !packet
            .engram
            .as_ref()
            .expect("actual Engram receipt")
            .active_nodes
            .is_empty()
    );
    Ok(packet)
}

// Fault injection uses the production codec and the real receipt -> packet
// validator chain. It does not claim an observed native-machine failure.
#[test]
fn confidence_codec_failure_survives_receipt_and_recall_packet_validation()
-> Result<(), Box<dyn StdError>> {
    let packet = recalled_packet()?;
    let before = packet.clone();
    for fault in [BoundaryFault::Invocation, BoundaryFault::MalformedReply] {
        let calls = Cell::new(/*value*/ 0);
        let result = packet.validate_with_engram(|receipt| {
            receipt.validate_with_computations(
                path_compare::before,
                EngramResourceReceiptV1::validate,
                |rows| {
                    confidence::probability_with(rows, |_, output, _| {
                        calls.set(calls.get() + 1);
                        match fault {
                            BoundaryFault::Invocation => {
                                Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
                            }
                            BoundaryFault::MalformedReply => {
                                for (chunk, word) in output
                                    .chunks_exact_mut(/*chunk_size*/ 8)
                                    .zip([2_u64, 0, ProbabilityQ32::ONE.raw()])
                                {
                                    chunk.copy_from_slice(&word.to_le_bytes());
                                }
                                Ok(24)
                            }
                        }
                    })
                },
            )
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(calls.get(), 1);
        assert_eq!(packet, before);
    }
    Ok(())
}

#[test]
fn resource_codec_failure_survives_receipt_and_recall_packet_validation()
-> Result<(), Box<dyn StdError>> {
    let packet = recalled_packet()?;
    let before = packet.clone();
    for fault in [BoundaryFault::Invocation, BoundaryFault::MalformedReply] {
        let calls = Cell::new(/*value*/ 0);
        let result = packet.validate_with_engram(|receipt| {
            receipt.validate_with_computations(
                path_compare::before,
                |resources| {
                    resource_budget::validate_with(resources, |_, output, _| {
                        calls.set(calls.get() + 1);
                        match fault {
                            BoundaryFault::Invocation => {
                                Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
                            }
                            BoundaryFault::MalformedReply => {
                                output[..8].copy_from_slice(&1_u64.to_le_bytes());
                                output[8..].copy_from_slice(&u64::MAX.to_le_bytes());
                                Ok(16)
                            }
                        }
                    })
                },
                confidence::probability,
            )
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(calls.get(), 1);
        assert_eq!(packet, before);
    }
    Ok(())
}
