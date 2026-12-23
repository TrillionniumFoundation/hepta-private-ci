//! Failure injection at the production sparse selector's arithmetic boundary.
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
                final_order_called.set(true);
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
