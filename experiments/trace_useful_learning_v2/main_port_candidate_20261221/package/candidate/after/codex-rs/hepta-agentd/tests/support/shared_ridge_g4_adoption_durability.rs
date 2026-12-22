//! Original-file fault images, not machine power-loss qualification.
use super::*;

#[tokio::test]
async fn g4_full_unacknowledged_tag7_is_confirmed_before_old_g3_rejection_without_epoch_append() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut runtime = registered(&s, &s.r.experiment.owner, slot).await;
    let registration = runtime.registration_identity().clone();
    let g3 = runtime.version().unwrap();
    let (mut candidate, request, identity, _) = built(&s, &mut runtime, "c75-lost-ack-fit").await;
    runtime.publish_descendant_readout_artifact_v4(&g3, &mut candidate, &mut s.r.owner, request.clone()).await.unwrap();
    let witness_before = fs::read(s.files.root.path().join("witness")).unwrap();
    let receipt = runtime.adopt_g4_v1(&g3, id("c75-lost-ack-adopt"), load4(&s, &request, &identity).await.unwrap(),
        native::selection(&s.r, &request), &s.r.owner, 50).await.unwrap();
    let history = runtime.history();
    let journal = fs::read(s.files.root.path().join("journal")).unwrap();
    let witness_after = fs::read(s.files.root.path().join("witness")).unwrap();
    assert_ne!(witness_before, witness_after);
    drop(runtime);
    // Preserve the actual file inode/pair. Only the independent witness bytes
    // are set to their saved immediately-preceding acknowledged image.
    fs::write(s.files.root.path().join("witness"), &witness_before).unwrap();
    let old = s.r.host.reopen_registered_ridge_readout_g3_v1(
        &registration, cold(&s.r, &s.files, &s.identity, &s.publish).await, s.files.handles(),
        &s.r.experiment.owner, native::selector(&s.r.publication.config.trust, native::selector_key()),
        &s.r.owner, 50,
    ).await;
    assert!(matches!(old, Err(RegisteredRidgeReadoutErrorV1::RetiredG3)));
    assert_eq!(fs::read(s.files.root.path().join("journal")).unwrap(), journal);
    assert_eq!(fs::read(s.files.root.path().join("witness")).unwrap(), witness_after);
    assert_eq!(RidgeReadoutHistoryV1::recover(s.files.handles(), &registration.original_binding.slot_id).unwrap(), history);
    let recovered = reopen4(&s, &s.r.experiment.owner, &registration, &request, &identity).await;
    assert_eq!(recovered.g4_adoption_receipt(&id("c75-lost-ack-adopt")), Some(receipt));
    let after = recovered.history();
    assert_eq!(after.records[..history.records.len()], history.records);
    assert_eq!(after.records.len(), history.records.len() + 1);
    assert_eq!(after.records.last().unwrap().kind, RidgeReadoutRecordKindV1::EpochAdvance);
    assert_eq!(after.records.iter().filter(|r| r.kind == RidgeReadoutRecordKindV1::AdoptedG4).count(), 1);
    drop(recovered);
    // A partial unacknowledged tail is repairable only after the same proven
    // prefix; a complete corrupted tag7 is never silently accepted.
    let complete = fs::read(s.files.root.path().join("journal")).unwrap();
    let mut partial = complete.clone();
    partial.extend_from_slice(&[0, 0, 0]);
    fs::write(s.files.root.path().join("journal"), &partial).unwrap();
    assert_eq!(RidgeReadoutHistoryV1::recover(s.files.handles(), &registration.original_binding.slot_id).unwrap(), after);
    assert_eq!(fs::read(s.files.root.path().join("journal")).unwrap(), complete);
    let mut corrupt = journal.clone();
    *corrupt.last_mut().unwrap() ^= 1;
    fs::write(s.files.root.path().join("journal"), &corrupt).unwrap();
    fs::write(s.files.root.path().join("witness"), &witness_after).unwrap();
    assert!(RidgeReadoutHistoryV1::recover(s.files.handles(), &registration.original_binding.slot_id).is_err());
    assert_eq!(fs::read(s.files.root.path().join("journal")).unwrap(), corrupt);
}
