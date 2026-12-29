//! Synthetic artifact vectors exercising the original MP1 owner and custody port.
use super::tests::AUDIO;
use super::tests::IMAGE;
use super::tests::TEXT;
use super::tests::VIDEO;
use super::tests::d;
use super::tests::observations;
use super::tests::plan;
use super::*;
use pretty_assertions::assert_eq;

fn completion_plan() -> CompletionPlan {
    let p = plan();
    CompletionPlan {
        control_context_digest: d(b"frozen synthetic control context"),
        request_digest: p.request_digest,
        conditioning_digests: p.conditioning_digests,
        bindings: p.bindings,
        maximum_total_bytes: p.maximum_total_bytes,
        maximum_total_wire_bytes: p.maximum_total_wire_bytes,
    }
}

fn original_owner(q: &[u8]) -> SessionV1 {
    use crate::modality_portfolio::ConfigV1;
    use crate::modality_portfolio::PolicyV1;
    SessionV1::new(ConfigV1 {
        session_id: 7,
        q_index: 2,
        q_digest: d(q),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [d(b"t"), d(b"a"), d(b"i"), d(b"v")],
        policy: PolicyV1::Adaptive,
    })
    .unwrap()
}

fn choose_original(owner: &mut SessionV1, selected: usize) {
    use crate::modality_portfolio::ActionV1;
    use crate::modality_portfolio::ActionValueV1;
    let actions = [
        ActionV1::Emit,
        ActionV1::Refine(Modality::Text),
        ActionV1::Refine(Modality::Audio),
        ActionV1::Refine(Modality::Image),
        ActionV1::Refine(Modality::Video),
    ];
    let table = std::array::from_fn::<_, 5, _>(|i| ActionValueV1 {
        action: actions[i],
        value: if i == selected { 1.0 } else { 0.0 },
        cost_macs: if i == 0 { 330_240 } else { 8_704 },
    });
    let s = owner.snapshot();
    owner
        .choose(s.session_id, s.version, s.joint_digest(), &table)
        .unwrap();
}

#[derive(Eq, PartialEq)]
struct AttemptRecord {
    expected: ExpectedCompletion,
    wire: Vec<Vec<u8>>,
    canonical: Vec<Vec<u8>>,
    terminals: Vec<(Terminal, bool, bool)>,
}

#[derive(Default)]
struct MemoryRetention {
    bound: Option<ExpectedCompletion>,
    rejected: Vec<AttemptRecord>,
    // A synthetic in-memory port; this does not claim durable filesystem storage.
    records: Vec<AttemptRecord>,
    fail: bool,
    finished: bool,
}

impl RetainAttempt for MemoryRetention {
    fn bind_pending(&mut self, expected: &ExpectedCompletion) -> Result<(), JoinError> {
        if self.fail {
            return Err(JoinError::RetentionFailed);
        }
        if let Some(bound) = &self.bound {
            if bound != expected {
                return Err(JoinError::CustodyMismatch);
            }
        } else {
            self.bound = Some(expected.clone());
        }
        Ok(())
    }

    fn retain(
        &mut self,
        expected: &ExpectedCompletion,
        rows: &[DecoderObservation<'_>],
    ) -> Result<(), JoinError> {
        if self.fail {
            return Err(JoinError::RetentionFailed);
        }
        let record = AttemptRecord {
            expected: expected.clone(),
            wire: rows.iter().map(|r| r.wire.bytes.to_vec()).collect(),
            canonical: rows.iter().map(|r| r.output_bytes.to_vec()).collect(),
            terminals: rows
                .iter()
                .map(|r| (r.terminal, r.terminal_observed, r.wire.complete))
                .collect(),
        };
        if self.bound.as_ref() != Some(expected) {
            self.rejected.push(record);
            return Err(JoinError::CustodyMismatch);
        }
        if self.finished && !self.records.contains(&record) {
            self.rejected.push(record);
            return Err(JoinError::RetentionFailed);
        }
        if !self.records.contains(&record) {
            self.records.push(record);
        }
        self.finished |= rows.len() == 4
            && rows.iter().all(|row| {
                row.terminal == Terminal::Succeeded && row.terminal_observed && row.wire.complete
            });
        Ok(())
    }
}

#[test]
fn binds_only_actual_await_outputs_and_first_emit_is_version_one() {
    let mut retained = MemoryRetention::default();
    let mut owner = original_owner(b"q");
    assert_eq!(owner.snapshot().version, 0);
    assert_eq!(
        PendingEmission::bind(&owner, completion_plan(), &mut retained),
        Err(JoinError::OwnerMismatch)
    );
    choose_original(&mut owner, 0);
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    assert_eq!(ticket.expected().pending_version, 1);
    assert_eq!(ticket.expected().session_id, owner.snapshot().session_id);
    assert_eq!(
        ticket.expected().state_digest,
        state_digest(owner.snapshot(), d(b"frozen synthetic control context"))
    );
    let mut refine = original_owner(b"q");
    choose_original(&mut refine, 2);
    assert_eq!(
        PendingEmission::bind(&refine, completion_plan(), &mut retained),
        Err(JoinError::OwnerMismatch)
    );
}

#[test]
fn original_owner_commit_and_exact_recovery_do_not_recharge() {
    let mut retained = MemoryRetention::default();
    let mut owner = original_owner(b"q");
    choose_original(&mut owner, 0);
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    let found = observations(ticket.expected());
    let remaining = owner.snapshot().remaining_macs;
    assert_eq!(
        ticket.complete(&mut owner, &found, &mut retained),
        Ok(CommitOutcome::Committed)
    );
    let committed = owner.clone();
    assert_eq!(owner.snapshot().phase, PhaseV1::Sealed);
    assert_eq!(owner.snapshot().remaining_macs, remaining);
    assert_eq!(
        owner.output_digests(),
        Some([d(TEXT), d(AUDIO), d(IMAGE), d(VIDEO)])
    );
    assert_eq!(
        ticket.complete(&mut owner, &found, &mut retained),
        Ok(CommitOutcome::AlreadyCommitted)
    );
    assert_eq!(owner, committed);
    assert_eq!(retained.records.len(), 1);
    assert_eq!(
        PendingEmission::bind(&owner, completion_plan(), &mut retained),
        Err(JoinError::OwnerMismatch)
    );
}

#[test]
fn same_snapshot_with_different_original_configuration_is_rejected() {
    let mut retained = MemoryRetention::default();
    let mut owner = original_owner(b"q");
    let mut other = original_owner(b"different q identity");
    choose_original(&mut owner, 0);
    choose_original(&mut other, 0);
    assert_eq!(owner.snapshot(), other.snapshot());
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    let before = other.clone();
    assert_eq!(
        ticket.complete(&mut other, &observations(ticket.expected()), &mut retained),
        Err(JoinError::OwnerMismatch)
    );
    assert_eq!(other, before);
}

#[test]
fn failed_attempt_retains_wire_and_canonical_prefix_without_sealing() {
    let mut retained = MemoryRetention::default();
    let mut owner = original_owner(b"q");
    choose_original(&mut owner, 0);
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    let before = owner.clone();
    let mut found = observations(ticket.expected());
    found[2].terminal = Terminal::Failed;
    found[2].wire.bytes = b"raw";
    found[2].wire.digest = d(b"raw");
    found[2].wire.complete = false;
    found[2].output_bytes = &[1];
    assert_eq!(
        ticket.complete(&mut owner, &found, &mut retained),
        Err(JoinError::NotSuccessful)
    );
    assert_eq!(owner, before);
    assert_eq!(retained.records[0].wire[2], b"raw");
    assert_eq!(retained.records[0].canonical[2], [1]);
    assert_eq!(
        retained.records[0].terminals[2],
        (Terminal::Failed, true, false)
    );
}

#[test]
fn retention_failure_preserves_owner_and_does_not_claim_commit() {
    let mut retained = MemoryRetention::default();
    let mut owner = original_owner(b"q");
    choose_original(&mut owner, 0);
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    let before = owner.clone();
    retained.fail = true;
    assert_eq!(
        ticket.complete(&mut owner, &observations(ticket.expected()), &mut retained),
        Err(JoinError::RetentionFailed)
    );
    assert_eq!(owner, before);
}

#[test]
fn partial_set_is_retained_before_incomplete_set_failure() {
    let mut retained = MemoryRetention::default();
    let mut owner = original_owner(b"q");
    choose_original(&mut owner, 0);
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    let found = observations(ticket.expected());
    let before = owner.clone();
    assert_eq!(
        ticket.complete(&mut owner, &found[..3], &mut retained),
        Err(JoinError::IncompleteSet)
    );
    assert_eq!(
        retained.records[0].wire,
        vec![TEXT.to_vec(), AUDIO.to_vec(), IMAGE.to_vec()]
    );
    assert_eq!(owner, before);
}

#[test]
fn recovery_rejects_conflicting_wire_even_when_canonical_outputs_match() {
    let mut retained = MemoryRetention::default();
    let mut owner = original_owner(b"q");
    choose_original(&mut owner, 0);
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    let mut found = observations(ticket.expected());
    assert_eq!(
        ticket.complete(&mut owner, &found, &mut retained),
        Ok(CommitOutcome::Committed)
    );
    let before = owner.clone();
    found[0].wire.bytes = b"no";
    found[0].wire.digest = d(b"no");
    assert_eq!(
        ticket.complete(&mut owner, &found, &mut retained),
        Err(JoinError::RetentionFailed)
    );
    assert_eq!(owner, before);
}

#[test]
fn one_pending_freezes_the_entire_expected_record_before_outputs() {
    let mut owner = original_owner(b"q");
    choose_original(&mut owner, 0);
    let before = owner.clone();
    let mut retained = MemoryRetention::default();
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    for field in 0..5 {
        let mut changed = completion_plan();
        match field {
            0 => changed.control_context_digest = d(b"other control context"),
            1 => changed.conditioning_digests[0] = d(b"other conditioning"),
            2 => {
                changed.bindings[0].backend = BackendIdentity::HostedOpaque {
                    provider_binding_digest: d(b"other provider"),
                    requested_model: "other model".to_string(),
                    client_source_digest: d(b"other client"),
                }
            }
            3 => changed.maximum_total_bytes += 1,
            4 => changed.bindings[0].maximum_wire_bytes += 1,
            _ => unreachable!(),
        }
        assert_eq!(changed.request_digest, ticket.expected().request_digest);
        assert_eq!(
            PendingEmission::bind(&owner, changed, &mut retained),
            Err(JoinError::CustodyMismatch)
        );
        assert_eq!(retained.bound.as_ref(), Some(ticket.expected()));
        assert_eq!(owner, before);
    }
    assert_eq!(
        PendingEmission::bind(&owner, completion_plan(), &mut retained),
        Ok(ticket)
    );
}

#[test]
fn fresh_custody_cannot_self_attest_a_request_from_a_sealed_owner() {
    let mut owner = original_owner(b"q");
    choose_original(&mut owner, 0);
    let mut retained = MemoryRetention::default();
    let ticket = PendingEmission::bind(&owner, completion_plan(), &mut retained).unwrap();
    let found = observations(ticket.expected());
    assert_eq!(
        ticket.complete(&mut owner, &found, &mut retained),
        Ok(CommitOutcome::Committed)
    );
    let before = owner.clone();
    let mut fresh = MemoryRetention::default();
    assert_eq!(
        ticket.complete(&mut owner, &found, &mut fresh),
        Err(JoinError::CustodyMismatch)
    );
    assert_eq!(fresh.bound, None);
    assert_eq!(fresh.rejected.len(), 1);
    assert_eq!(
        PendingEmission::bind(&owner, completion_plan(), &mut fresh),
        Err(JoinError::OwnerMismatch)
    );
    assert_eq!(owner, before);
}
