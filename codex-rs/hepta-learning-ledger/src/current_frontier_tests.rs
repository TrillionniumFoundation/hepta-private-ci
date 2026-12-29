//! A current learner cannot consume a committed but unwitnessed suffix.

use pretty_assertions::assert_eq;

use super::*;

#[test]
fn acknowledged_head_tracks_real_owner_and_is_readonly_after_reopen() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let before = persistent_state(&mut writer);
    for _ in 0..3 {
        assert_eq!(
            must(writer.acknowledged_head_digest()),
            episode.outcome_receipt.chain_digest,
        );
    }
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(
        must(writer.acknowledged_head_digest()),
        episode.outcome_receipt.chain_digest,
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
#[cfg(unix)]
fn unwitnessed_head_is_rejected_before_and_after_owner_reopen_without_repair() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let mut next = episode.decision;
    next.record_id = id("unwitnessed-current-decision");
    next.episode_id = id("unwitnessed-current-episode");
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&next)),
    );
    let Err(error) = writer.append_decision(
        episode.outcome_receipt.chain_digest,
        next,
        &evidence,
        /*now*/ 50,
    ) else {
        panic!("real witness write must fail");
    };
    assert!(matches!(
        error,
        ProductionLedgerError::IndeterminateAfterLedgerCommit { .. }
    ));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.acknowledged_head_digest(),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let recovered = persistent_state(&mut writer);
    assert_eq!(
        (&before.0, &before.1, &before.2),
        (&recovered.0, &recovered.1, &recovered.2),
    );
    for _ in 0..3 {
        assert!(matches!(
            writer.acknowledged_head_digest(),
            Err(ProductionLedgerError::WitnessLag)
        ));
    }
    assert_eq!(persistent_state(&mut writer), recovered);
}
