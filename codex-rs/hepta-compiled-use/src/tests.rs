use super::action::ACTION_PAYLOAD_OFFSET;
use super::*;

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}
fn grant() -> CapabilityGrantV1 {
    CapabilityGrantV1 {
        digest: digest(b"grant"),
        allowed: 1 | 2 | 4 | 8 | 16,
    }
}
fn verifier() -> ActionVerifierV1 {
    ActionVerifierV1 {
        generation: 7,
        grant: grant(),
    }
}
fn click(sequence: u64) -> ActionFrameV1 {
    ActionFrameV1 {
        generation: 7,
        sequence,
        capability_digest: grant().digest,
        arguments: ActionArgumentsV1::Click {
            target_digest: digest(b"element"),
            x: 3,
            y: 4,
        },
    }
}

#[test]
fn fixed_abi_round_trips_without_executable_payload() {
    let frame = click(/*sequence*/ 1).encode().expect("encode");
    assert_eq!(frame.len(), ACTION_FRAME_BYTES_V1);
    assert!(frame[ACTION_PAYLOAD_OFFSET + 40..].iter().all(|b| *b == 0));
    assert_eq!(
        ActionFrameV1::decode(&frame).expect("decode"),
        click(/*sequence*/ 1)
    );
}

#[test]
fn queue_is_bounded_and_sequence_fenced() {
    let mut queue = SharedMemoryQueueV1::new(verifier(), /*capacity*/ 1).expect("queue");
    queue.push(click(/*sequence*/ 1)).expect("first");
    assert_eq!(
        queue.push(click(/*sequence*/ 3)),
        Err(ActionErrorV1::SequenceMismatch)
    );
    assert_eq!(
        queue.push(click(/*sequence*/ 2)),
        Err(ActionErrorV1::QueueFull)
    );
    assert_eq!(queue.pop().expect("pop").frame(), &click(/*sequence*/ 1));
    queue.push(click(/*sequence*/ 2)).expect("second");
}

#[test]
fn queue_does_not_remove_a_malformed_head() {
    let mut queue = SharedMemoryQueueV1::new(verifier(), /*capacity*/ 2).expect("queue");
    queue
        .push_batch(&[click(/*sequence*/ 1), click(/*sequence*/ 2)])
        .expect("queue frames");
    queue.frames.front_mut().expect("head")[ACTION_PAYLOAD_OFFSET + 40] = 1;
    let before = queue.frames.clone();

    assert_eq!(queue.pop(), Err(ActionErrorV1::NonCanonicalPadding));
    assert_eq!(queue.frames, before);
    assert_eq!(queue.next_sequence, 3);
}

#[test]
fn current_verifier_rejections_retain_the_queue_in_order() {
    let initial = verifier();
    let mut queue = SharedMemoryQueueV1::new(initial, /*capacity*/ 2).expect("queue");
    queue
        .push_batch(&[click(/*sequence*/ 1), click(/*sequence*/ 2)])
        .expect("queue frames");
    let before = queue.frames.clone();

    let invalid = ActionVerifierV1 {
        grant: CapabilityGrantV1 {
            allowed: u16::MAX,
            ..initial.grant
        },
        ..initial
    };
    let stale = ActionVerifierV1 {
        generation: initial.generation - 1,
        ..initial
    };
    let rotated = ActionVerifierV1 {
        grant: CapabilityGrantV1 {
            digest: digest(b"new grant"),
            ..initial.grant
        },
        ..initial
    };
    let narrowed = ActionVerifierV1 {
        grant: CapabilityGrantV1 {
            allowed: CapabilityV1::Scroll as u16,
            ..initial.grant
        },
        ..initial
    };

    for (current, error) in [
        (invalid, ActionErrorV1::InvalidCapabilityGrant),
        (stale, ActionErrorV1::GenerationMismatch),
        (rotated, ActionErrorV1::CapabilityDenied),
        (narrowed, ActionErrorV1::CapabilityDenied),
    ] {
        assert_eq!(queue.pop_with_current_verifier(current), Err(error));
        assert_eq!(queue.frames, before);
        assert_eq!(queue.next_sequence, 3);
    }

    let click_only = ActionVerifierV1 {
        grant: CapabilityGrantV1 {
            allowed: CapabilityV1::Click as u16,
            ..initial.grant
        },
        ..initial
    };
    for sequence in 1..=2 {
        assert_eq!(
            queue
                .pop_with_current_verifier(click_only)
                .expect("pop")
                .frame(),
            &click(sequence)
        );
    }
    assert_eq!(
        queue.pop_with_current_verifier(initial),
        Err(ActionErrorV1::QueueEmpty)
    );
}

#[test]
fn a_widened_current_grant_does_not_replace_the_queue_grant() {
    let current = verifier();
    let initial = ActionVerifierV1 {
        grant: CapabilityGrantV1 {
            allowed: CapabilityV1::Scroll as u16,
            ..current.grant
        },
        ..current
    };
    let mut queue = SharedMemoryQueueV1::new(initial, /*capacity*/ 1).expect("queue");
    let frame = click(/*sequence*/ 1).encode().expect("frame");
    queue.frames.push_back(frame);

    assert_eq!(
        queue.pop_with_current_verifier(current),
        Err(ActionErrorV1::CapabilityDenied)
    );
    assert_eq!(queue.frames.front(), Some(&frame));
}

#[test]
fn batch_preserves_prefix_and_sequence_after_a_late_rejection() {
    let mut queue = SharedMemoryQueueV1::new(verifier(), /*capacity*/ 3).expect("queue");
    queue.push(click(/*sequence*/ 1)).expect("prefix");
    let mut wrong_grant = click(/*sequence*/ 3);
    wrong_grant.capability_digest = digest(b"other");

    assert_eq!(
        queue.push_batch(&[click(/*sequence*/ 2), wrong_grant]),
        Err(ActionErrorV1::CapabilityDenied)
    );
    assert_eq!(
        queue.push_batch(&[click(/*sequence*/ 2), click(/*sequence*/ 4)]),
        Err(ActionErrorV1::SequenceMismatch)
    );
    assert_eq!(
        queue.push_batch(&[
            click(/*sequence*/ 2),
            click(/*sequence*/ 3),
            click(/*sequence*/ 4)
        ]),
        Err(ActionErrorV1::QueueFull)
    );
    assert_eq!(queue.len(), 1);

    queue
        .push_batch(&[click(/*sequence*/ 2), click(/*sequence*/ 3)])
        .expect("retry");
    for sequence in 1..=3 {
        assert_eq!(
            queue.pop().expect("verified frame").frame(),
            &click(sequence)
        );
    }
    assert!(queue.is_empty());
}

#[test]
fn batch_limits_and_sequence_overflow_leave_queue_unchanged() {
    let mut queue = SharedMemoryQueueV1::new(verifier(), MAX_QUEUE_CAPACITY).expect("queue");
    let oversized = vec![click(/*sequence*/ 1); MAX_PROPOSAL_ACTIONS + 1];
    assert_eq!(queue.push_batch(&[]), Err(ActionErrorV1::ProposalLimit));
    assert_eq!(
        queue.push_batch(&oversized),
        Err(ActionErrorV1::ProposalLimit)
    );
    assert_eq!(queue.next_sequence, 1);
    queue.next_sequence = u64::MAX - 1;

    assert_eq!(
        queue.push_batch(&[click(u64::MAX - 1), click(u64::MAX)]),
        Err(ActionErrorV1::SequenceMismatch)
    );
    assert!(queue.is_empty());
    assert_eq!(queue.next_sequence, u64::MAX - 1);
}

#[test]
fn verifier_rejects_wrong_capability_and_generation() {
    let mut action = click(/*sequence*/ 1);
    action.capability_digest = digest(b"other");
    assert_eq!(
        verifier().verify(&action),
        Err(ActionErrorV1::CapabilityDenied)
    );
    action = click(/*sequence*/ 1);
    action.generation = 8;
    assert_eq!(
        verifier().verify(&action),
        Err(ActionErrorV1::GenerationMismatch)
    );
}

#[test]
fn malformed_padding_and_digest_are_rejected() {
    let mut frame = click(/*sequence*/ 1).encode().expect("encode");
    frame[ACTION_PAYLOAD_OFFSET + 40] = 1;
    assert_eq!(
        ActionFrameV1::decode(&frame),
        Err(ActionErrorV1::NonCanonicalPadding)
    );
    let mut frame = click(/*sequence*/ 1).encode().expect("encode");
    frame[56] ^= 1;
    assert_eq!(
        ActionFrameV1::decode(&frame),
        Err(ActionErrorV1::DigestMismatch)
    );
}

#[test]
fn compiled_plan_is_proposal_only_and_sequence_bound() {
    let proposal = propose_compiled_use_v1(
        verifier(),
        vec![click(/*sequence*/ 1), click(/*sequence*/ 2)],
    )
    .expect("proposal");
    assert_eq!(proposal.actions.len(), 2);
    assert!(!proposal.authority.grants_any());
    assert!(!proposal.proposal_digest.is_zero());
    assert_eq!(
        propose_compiled_use_v1(
            verifier(),
            vec![click(/*sequence*/ 1), click(/*sequence*/ 3)]
        ),
        Err(ActionErrorV1::SequenceMismatch)
    );
    verify_compiled_use_proposal_v1(verifier(), &proposal).expect("verify proposal");
    let mut tampered = proposal;
    tampered.actions[0].arguments = ActionArgumentsV1::Click {
        target_digest: digest(b"other-element"),
        x: 9,
        y: 9,
    };
    assert_eq!(
        verify_compiled_use_proposal_v1(verifier(), &tampered),
        Err(ActionErrorV1::DigestMismatch)
    );
}

#[test]
fn default_sandbox_never_executes() {
    let mut sandbox = DenyByDefaultSandboxV1;
    let verified = verifier()
        .verify_and_bind(&click(/*sequence*/ 1))
        .expect("verified");
    assert_eq!(sandbox.submit(verified), Err(SandboxErrorV1::NotConfigured));
}

#[test]
fn proposal_digest_preserves_the_wire_contract_for_a_full_mixed_batch() {
    let actions: Vec<_> = (1..=MAX_PROPOSAL_ACTIONS)
        .map(|index| {
            let mut action = click(u64::try_from(index).expect("bounded action index"));
            action.arguments = match index % 5 {
                0 => ActionArgumentsV1::ReadAccessibilityTree,
                1 => action.arguments,
                2 => ActionArgumentsV1::TypeText {
                    text: "界".repeat(53),
                },
                3 => ActionArgumentsV1::Scroll { delta: -12 },
                _ => ActionArgumentsV1::CaptureRegion {
                    x: -3,
                    y: 7,
                    width: 32,
                    height: 16,
                },
            };
            action
        })
        .collect();
    let binding = verifier();
    let mut wire = b"hepta.compiled-use.proposal.v1\0".to_vec();
    wire.extend_from_slice(&binding.generation.to_be_bytes());
    wire.extend_from_slice(binding.grant.digest.as_array());
    for action in &actions {
        wire.extend_from_slice(&action.encode().expect("fixed ABI frame"));
    }
    let expected = CompiledUseProposalV1 {
        generation: binding.generation,
        capability_digest: binding.grant.digest,
        actions: actions.clone(),
        proposal_digest: Digest32::of_bytes(&wire),
        authority: AuthorityPosture::DENY_ALL,
    };
    let proposal = propose_compiled_use_v1(binding, actions).expect("bounded proposal");
    assert_eq!(proposal, expected);
    assert_eq!(verify_compiled_use_proposal_v1(binding, &proposal), Ok(()));
    assert_eq!(proposal, expected);
}

#[test]
fn borrowed_proposal_validation_preserves_input_on_typed_bound_rejection() {
    let original =
        propose_compiled_use_v1(verifier(), vec![click(/*sequence*/ 1)]).expect("proposal");
    let mut too_many = original.clone();
    too_many.actions = vec![click(/*sequence*/ 1); MAX_PROPOSAL_ACTIONS + 1];
    let mut text_too_large = original;
    text_too_large.actions[0].arguments = ActionArgumentsV1::TypeText {
        text: "界".repeat(54),
    };
    for (proposal, error) in [
        (too_many, ActionErrorV1::ProposalLimit),
        (text_too_large, ActionErrorV1::TextLimit),
    ] {
        let before = proposal.clone();
        assert_eq!(
            verify_compiled_use_proposal_v1(verifier(), &proposal),
            Err(error)
        );
        assert_eq!(proposal, before);
    }
}
