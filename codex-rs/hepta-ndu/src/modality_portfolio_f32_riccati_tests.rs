use pretty_assertions::assert_eq;

use super::*;

// This conditional utility law is an explicit fixture computed from the real
// returned encoder feature. It is not a natural decoder reward estimate.
// Each refine child includes a future Emit flow and the complete terminal fee;
// that future fee is not subtracted again at the outer refine service.
fn riccati_fixture_table(
    session: &F32PortfolioSessionV1,
    preferred: usize,
    clock: u8,
    paid: i64,
) -> crate::RiccatiActionTableV1 {
    use crate::RiccatiContextV1;
    use crate::RiccatiContinuationV1;
    use crate::RiccatiServiceV1;
    use codex_hepta_types::FixedQ32;

    let amplitude = session.latents()[0].values_q24()[0] * 256;
    let fee = (1_i64 << 32) / 4_096;
    let context = RiccatiContextV1 {
        objective_digest: Digest32::of_bytes(b"fixture-complete-terminal-cost"),
        units_digest: Digest32::of_bytes(b"fixture-integer-clock-and-q32-utility"),
        conditional_law_digest: Digest32::of_bytes(b"fixture-visible-uniform-two-world-law"),
        continuation_digest: Digest32::of_bytes(b"fixture-refine-then-one-emit"),
        preference_digest: Digest32::of_bytes(b"fixture-two-zero-preference-axes"),
        world_mask: 3,
        preference_axes_q32: [FixedQ32::ZERO; 2],
        clock,
        deadline: 11,
        accumulated_cost_q32: FixedQ32::from_raw(paid),
    };
    let services = std::array::from_fn(|index| {
        let extra_emit = index != 0;
        let terminal_clock = clock + 1 + u8::from(extra_emit);
        let terminal_cost = paid + fee + if extra_emit { fee } else { 0 };
        let terminal_rows = (0..2)
            .map(|world| {
                let factor = if index == preferred {
                    1 + world
                } else {
                    3 + world
                };
                RiccatiContinuationV1 {
                    evidence_digest: Digest32::of_parts(&[
                        b"fixture-riccati-assessment",
                        session.latents()[0].encoder_binding_digest().as_array(),
                        &amplitude.to_be_bytes(),
                        &(index as u64).to_be_bytes(),
                        &(world as u64).to_be_bytes(),
                        &terminal_cost.to_be_bytes(),
                    ]),
                    world_mask: 1 << world,
                    value: must(crate::riccati_terminal_assessment_v1(
                        FixedQ32::from_raw(-amplitude * factor),
                        FixedQ32::from_raw(terminal_cost),
                    )),
                    child_clock: terminal_clock,
                    child_accumulated_cost_q32: FixedQ32::from_raw(terminal_cost),
                }
            })
            .collect();
        let children = if extra_emit {
            let mut tail_context = context.clone();
            tail_context.clock += 1;
            tail_context.accumulated_cost_q32 = FixedQ32::from_raw(paid + fee);
            let tail = must(crate::evaluate_riccati_common_clock_v1(
                &tail_context,
                &RiccatiServiceV1 {
                    duration: 1,
                    terminal_fee_q32: FixedQ32::from_raw(fee),
                    children: terminal_rows,
                },
            ));
            vec![RiccatiContinuationV1 {
                evidence_digest: tail.evidence_digest,
                world_mask: 3,
                value: tail.value,
                child_clock: clock + 1,
                child_accumulated_cost_q32: FixedQ32::from_raw(paid + fee),
            }]
        } else {
            terminal_rows
        };
        Some(RiccatiServiceV1 {
            duration: 1,
            terminal_fee_q32: FixedQ32::from_raw(fee),
            children,
        })
    });
    crate::RiccatiActionTableV1 {
        snapshot: session.snapshot(),
        context,
        services,
    }
}

#[test]
fn riccati_choice_uses_real_forward_and_keeps_cost_clock_and_acks_distinct() {
    let mut f = Fixture::new();
    let (mut encoder, calls, macs) = driver();
    let mut session = start(&f, &mut encoder);
    let initial = session.clone();
    let first = riccati_fixture_table(
        &session, /*preferred*/ 3, /*clock*/ 0, /*paid*/ 0,
    );
    let choice = must(session.choose_riccati_common_clock(session.snapshot(), &first));
    assert_eq!((choice.selected_index, choice.eligible_mask), (3, 31));
    assert_eq!(
        choice.pending.phase,
        PhaseV1::AwaitRefinement(ModalityV1::Image)
    );
    assert_eq!(
        choice.pending.latent_digests,
        initial.snapshot().latent_digests
    );
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    let selected = choice.services[3].as_ref().expect("selected refine");
    let (projected_clock, projected_cost) = (
        selected.projected_child_clock,
        selected.projected_child_cost_q32.raw(),
    );
    let pending = session.clone();
    let mut premature = first.clone();
    premature.snapshot = session.snapshot();
    assert!(
        session
            .choose_riccati_common_clock(session.snapshot(), &premature)
            .is_err()
    );
    assert_eq!(session, pending);

    f.bytes[1] = 0x3fc0_0000_u32.to_le_bytes();
    let inputs = f.inputs();
    must(session.refine_from_f32(
        session.snapshot(),
        &mut encoder,
        f.input(&inputs, "riccati-refine-forward"),
    ));
    assert_eq!(session.latents()[1].values_q24(), &[7 * Q / 8]);
    for i in [0, 2, 3] {
        assert_eq!(session.latents()[i], initial.latents()[i]);
    }
    // The caller advances its declared clock/cost only after actual refinement ACK.
    let second = riccati_fixture_table(
        &session,
        /*preferred*/ 0,
        projected_clock,
        projected_cost,
    );
    let emit = must(session.choose_riccati_common_clock(session.snapshot(), &second));
    assert_eq!(emit.selected_index, 0);
    assert_eq!(emit.pending.remaining_macs, 8_704);
    assert_eq!(emit.pending.phase, PhaseV1::AwaitOutputs);
    assert_eq!(
        first.services[3].as_ref().expect("refine row").children[0].value,
        emit.services[0].as_ref().expect("emit row").value,
    );
    let artifacts = session
        .latents()
        .each_ref()
        .map(|latent| format!("fixture-q24:{:?}", latent.values_q24()).into_bytes());
    let hashes = OWNER_TO_CANONICAL.map(|i| Digest32::of_bytes(&artifacts[i]));
    must(session.confirm_output_bytes(session.snapshot(), artifacts.each_ref().map(Vec::as_slice)));
    assert_eq!(session.snapshot().phase, PhaseV1::Sealed);
    assert_eq!(session.output_digests(), Some(hashes));
    assert_eq!(
        (calls.load(Ordering::SeqCst), macs.load(Ordering::SeqCst)),
        (2, 64)
    );
    let final_service = emit.services[0].as_ref().expect("completed output");
    assert_eq!(final_service.projected_child_clock, 2);
    assert_eq!(
        final_service.projected_child_cost_q32.raw(),
        2 * ((1_i64 << 32) / 4_096)
    );
    assert!(!choice.authority.grants_any());
}
