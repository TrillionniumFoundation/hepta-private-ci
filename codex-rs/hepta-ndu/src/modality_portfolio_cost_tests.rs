use super::super::ActionV1;
use super::super::ActionValueV1;
use super::super::ModalityV1;
use super::*;
use pretty_assertions::assert_eq;

fn config(policy: PolicyV1) -> ConfigV1 {
    ConfigV1 {
        session_id: 7,
        q_index: 2,
        q_digest: Digest32::of_bytes(b"q"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [b"t".as_slice(), b"a", b"i", b"v"].map(Digest32::of_bytes),
        policy,
    }
}

fn choose(owner: &mut SessionV1, selected: ActionV1) -> Result<(), PortfolioError> {
    let actions = [
        ActionV1::Emit,
        ActionV1::Refine(ModalityV1::Text),
        ActionV1::Refine(ModalityV1::Audio),
        ActionV1::Refine(ModalityV1::Image),
        ActionV1::Refine(ModalityV1::Video),
    ]
    .map(|action| ActionValueV1 {
        action,
        value: f64::from(u8::from(action == selected)),
        cost_macs: if action == ActionV1::Emit {
            330_240
        } else {
            8_704
        },
    });
    let s = owner.snapshot();
    owner.choose(s.session_id, s.version, s.joint_digest(), &actions)?;
    Ok(())
}

fn acknowledge_refinement(owner: &mut SessionV1) -> Result<(), PortfolioError> {
    let s = owner.snapshot();
    let PhaseV1::AwaitRefinement(modality) = s.phase else {
        panic!("fixture phase")
    };
    owner.confirm_refinement(s.session_id, s.version, modality, s.latent_digests)
}

#[test]
fn unknown_is_idempotent_and_only_matching_acknowledgement_settles() -> Result<(), PortfolioError> {
    let mut owner = SessionV1::new(config(PolicyV1::Adaptive))?;
    choose(&mut owner, ActionV1::Refine(ModalityV1::Image))?;
    assert_eq!(
        owner.registered_cost_state(),
        RegisteredCostStateV1 {
            initial_macs: 3_584,
            acknowledged_macs: 0,
            reserved_macs: 8_704,
            uncertain_macs: 0,
            remaining_macs: 338_944,
        }
    );
    owner.mark_execution_uncertain(/*session_id*/ 7, /*version*/ 1)?;
    let unknown = owner.clone();
    owner.mark_execution_uncertain(/*session_id*/ 7, /*version*/ 1)?;
    assert_eq!(owner, unknown);
    assert_eq!(
        choose(&mut owner, ActionV1::Emit),
        Err(PortfolioError::PendingExecution)
    );
    assert_eq!(
        owner.confirm_refinement(
            /*session_id*/ 7,
            /*version*/ 0,
            ModalityV1::Image,
            owner.snapshot().latent_digests,
        ),
        Err(PortfolioError::SnapshotMismatch)
    );
    assert_eq!(owner, unknown);
    assert_eq!(
        owner.registered_cost_state(),
        RegisteredCostStateV1 {
            initial_macs: 3_584,
            acknowledged_macs: 0,
            reserved_macs: 0,
            uncertain_macs: 8_704,
            remaining_macs: 338_944,
        }
    );
    acknowledge_refinement(&mut owner)?;
    let ready = owner.clone();
    assert_eq!(
        owner.confirm_refinement(
            /*session_id*/ 7,
            /*version*/ 1,
            ModalityV1::Image,
            owner.snapshot().latent_digests,
        ),
        Err(PortfolioError::PendingExecution)
    );
    assert_eq!(owner, ready);
    assert_eq!(
        owner.registered_cost_state(),
        RegisteredCostStateV1 {
            initial_macs: 3_584,
            acknowledged_macs: 8_704,
            reserved_macs: 0,
            uncertain_macs: 0,
            remaining_macs: 338_944,
        }
    );
    Ok(())
}

#[test]
fn paid_stop_recovery_keeps_unknown_then_seals_without_refund() -> Result<(), PortfolioError> {
    let cfg = config(PolicyV1::Clean);
    let mut owner = SessionV1::new(cfg.clone())?;
    choose(&mut owner, ActionV1::Emit)?;
    owner.mark_execution_uncertain(/*session_id*/ 7, /*version*/ 1)?;
    let checkpoint = owner.recovery_checkpoint();
    let mut recovered = SessionV1::new(cfg.clone())?;
    recovered.restore_checkpoint(checkpoint, checkpoint.pin())?;
    assert_eq!(recovered, owner);
    assert_eq!(
        recovered.registered_cost_state(),
        RegisteredCostStateV1 {
            initial_macs: 3_584,
            acknowledged_macs: 0,
            reserved_macs: 0,
            uncertain_macs: 330_240,
            remaining_macs: 17_408,
        }
    );
    let s = recovered.snapshot();
    let before = recovered.clone();
    assert_eq!(
        recovered.confirm_emission(
            s.session_id,
            s.version,
            s.joint_digest(),
            [Digest32::ZERO; 4],
        ),
        Err(PortfolioError::InvalidOutputs)
    );
    assert_eq!(recovered, before);
    recovered.confirm_emission(s.session_id, s.version, s.joint_digest(), s.latent_digests)?;
    let sealed = recovered.recovery_checkpoint();
    let mut reopened = SessionV1::new(cfg)?;
    reopened.restore_checkpoint(sealed, sealed.pin())?;
    assert_eq!(reopened, recovered);
    assert_eq!(
        choose(&mut reopened, ActionV1::Emit),
        Err(PortfolioError::Sealed)
    );
    assert_eq!(
        reopened.registered_cost_state(),
        RegisteredCostStateV1 {
            initial_macs: 3_584,
            acknowledged_macs: 330_240,
            reserved_macs: 0,
            uncertain_macs: 0,
            remaining_macs: 17_408,
        }
    );
    Ok(())
}

#[test]
fn pin_binds_same_version_phase_and_configuration() -> Result<(), PortfolioError> {
    let cfg = config(PolicyV1::Adaptive);
    let mut owner = SessionV1::new(cfg.clone())?;
    choose(&mut owner, ActionV1::Refine(ModalityV1::Text))?;
    let pending = owner.recovery_checkpoint();
    acknowledge_refinement(&mut owner)?;
    let current = owner.recovery_checkpoint();
    let mut fresh = SessionV1::new(cfg.clone())?;
    let before = fresh.clone();
    assert_eq!(
        fresh.restore_checkpoint(pending, current.pin()),
        Err(PortfolioError::RecoveryPinMismatch)
    );
    assert_eq!(fresh, before);
    let mut other_config = cfg;
    other_config.q_digest = Digest32::of_bytes(b"other target");
    let mut other = SessionV1::new(other_config)?;
    let before = other.clone();
    assert_eq!(
        other.restore_checkpoint(current, current.pin()),
        Err(PortfolioError::InvalidCheckpoint)
    );
    assert_eq!(other, before);
    Ok(())
}

#[test]
fn invalid_checkpoint_fields_fail_even_with_matching_checksum() -> Result<(), PortfolioError> {
    let cfg = config(PolicyV1::Adaptive);
    let mut owner = SessionV1::new(cfg.clone())?;
    choose(&mut owner, ActionV1::Refine(ModalityV1::Image))?;
    let checkpoint = owner.recovery_checkpoint();
    let changes: [fn(&mut RecoveryCheckpointV1); 7] = [
        |c| c.state.remaining_macs += 1,
        |c| c.state.version += 1,
        |c| c.state.counts = [u16::MAX; 4],
        |c| c.state.session_id += 1,
        |c| c.state.latent_digests[0] = Digest32::ZERO,
        |c| c.outputs = Some(c.state.latent_digests),
        |c| c.config_digest = Digest32::ZERO,
    ];
    for change in changes {
        let mut altered = checkpoint;
        change(&mut altered);
        let mut fresh = SessionV1::new(cfg.clone())?;
        let before = fresh.clone();
        assert_eq!(
            fresh.restore_checkpoint(altered, altered.pin()),
            Err(PortfolioError::InvalidCheckpoint)
        );
        assert_eq!(fresh, before);
    }
    Ok(())
}

#[test]
fn unacknowledged_and_unselected_latents_cannot_change_on_recovery() -> Result<(), PortfolioError> {
    let cfg = config(PolicyV1::Adaptive);
    let mut owner = SessionV1::new(cfg.clone())?;
    choose(&mut owner, ActionV1::Refine(ModalityV1::Image))?;
    for index in 0..4 {
        let mut altered = owner.recovery_checkpoint();
        altered.state.latent_digests[index] = Digest32::of_bytes(b"not acknowledged");
        let mut fresh = SessionV1::new(cfg.clone())?;
        let before = fresh.clone();
        assert_eq!(
            fresh.restore_checkpoint(altered, altered.pin()),
            Err(PortfolioError::InvalidCheckpoint)
        );
        assert_eq!(fresh, before);
    }
    Ok(())
}

#[test]
fn committed_recovery_requires_exact_prefix_and_last_pending_modality() -> Result<(), PortfolioError>
{
    let cfg = config(PolicyV1::Committed(vec![
        ModalityV1::Image,
        ModalityV1::Text,
    ]));
    let mut owner = SessionV1::new(cfg.clone())?;
    choose(&mut owner, ActionV1::Refine(ModalityV1::Image))?;
    acknowledge_refinement(&mut owner)?;
    let mut early_emit = owner.recovery_checkpoint();
    early_emit.state.phase = PhaseV1::AwaitOutputs;
    early_emit.state.version = 2;
    early_emit.state.remaining_macs = 8_704;
    let mut fresh = SessionV1::new(cfg.clone())?;
    assert_eq!(
        fresh.restore_checkpoint(early_emit, early_emit.pin()),
        Err(PortfolioError::InvalidCheckpoint)
    );
    choose(&mut owner, ActionV1::Refine(ModalityV1::Text))?;
    let valid = owner.recovery_checkpoint();
    let mut wrong = valid;
    wrong.state.phase = PhaseV1::AwaitRefinement(ModalityV1::Image);
    assert_eq!(
        fresh.restore_checkpoint(wrong, wrong.pin()),
        Err(PortfolioError::InvalidCheckpoint)
    );
    fresh.restore_checkpoint(valid, valid.pin())?;
    assert_eq!(fresh, owner);
    acknowledge_refinement(&mut fresh)?;
    choose(&mut fresh, ActionV1::Emit)?;
    assert_eq!(
        fresh.registered_cost_state(),
        RegisteredCostStateV1 {
            initial_macs: 3_584,
            acknowledged_macs: 17_408,
            reserved_macs: 330_240,
            uncertain_macs: 0,
            remaining_macs: 0,
        }
    );
    Ok(())
}

#[test]
fn restore_cannot_replace_live_owner_or_refund_by_repetition() -> Result<(), PortfolioError> {
    let cfg = config(PolicyV1::Adaptive);
    let mut owner = SessionV1::new(cfg.clone())?;
    let empty = owner.recovery_checkpoint();
    choose(&mut owner, ActionV1::Refine(ModalityV1::Audio))?;
    let before = owner.clone();
    assert_eq!(
        owner.restore_checkpoint(empty, empty.pin()),
        Err(PortfolioError::RecoveryRequiresFreshSession)
    );
    assert_eq!(owner, before);
    let saved = owner.recovery_checkpoint();
    let mut recovered = SessionV1::new(cfg)?;
    recovered.restore_checkpoint(saved, saved.pin())?;
    let before = recovered.clone();
    assert_eq!(
        recovered.restore_checkpoint(saved, saved.pin()),
        Err(PortfolioError::RecoveryRequiresFreshSession)
    );
    assert_eq!(recovered, before);
    Ok(())
}

#[test]
fn unknown_requires_pending_and_cannot_be_restored_into_ready() -> Result<(), PortfolioError> {
    let cfg = config(PolicyV1::Adaptive);
    let mut owner = SessionV1::new(cfg.clone())?;
    let before = owner.clone();
    assert_eq!(
        owner.mark_execution_uncertain(/*session_id*/ 7, /*version*/ 0),
        Err(PortfolioError::PendingExecution)
    );
    assert_eq!(owner, before);
    let mut checkpoint = owner.recovery_checkpoint();
    checkpoint.pending_uncertain = true;
    let mut fresh = SessionV1::new(cfg)?;
    let before = fresh.clone();
    assert_eq!(
        fresh.restore_checkpoint(checkpoint, checkpoint.pin()),
        Err(PortfolioError::InvalidCheckpoint)
    );
    assert_eq!(fresh, before);
    Ok(())
}
