//! Durable V2 replay controls using synthetic, separately scoped owner fixtures.
use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> TestResult<T> {
    result.map_err(|error| std::io::Error::other(format!("{error:?}")).into())
}

fn training_no_update(owner: &Owner) -> TestResult<LearningIterationReceiptV1> {
    let mut item = receipt(&owner.state);
    item.observation =
        LearningIterationObservationV1::TrainingNoUpdateV2(LearningTrainingNoUpdateV2 {
            retained_bundle: checked(owner.state.snapshot().request.selected_bundle.digest())?,
            dataset: digest("dataset"),
            update_rule: digest("rule"),
            steps: 3,
            milliseconds: 11,
            reason: LearningTrainingNoUpdateReasonV2::QuantizedWeightsUnchanged,
        });
    Ok(item)
}

fn local_decision(
    owner: &Owner,
    disposition: LearningLocalDispositionV2,
) -> TestResult<LearningIterationReceiptV1> {
    let mut item = receipt(&owner.state);
    let candidate = owner
        .state
        .candidate()
        .ok_or_else(|| std::io::Error::other("missing qualified candidate"))?;
    let candidate_bundle = checked(candidate.digest())?;
    item.observation = LearningIterationObservationV1::LocalDecisionV2(LearningLocalDecisionV2 {
        proposal_head: owner.state.snapshot().head_digest,
        candidate_bundle,
        selected_bundle: match disposition {
            LearningLocalDispositionV2::AdoptCandidate => candidate_bundle,
            LearningLocalDispositionV2::DeferCandidate
            | LearningLocalDispositionV2::RetainParent => {
                checked(owner.state.snapshot().request.selected_bundle.digest())?
            }
        },
        policy_digest: digest("selector policy v2"),
        reason_digest: digest("selector original reason"),
        disposition,
    });
    Ok(item)
}

fn acknowledge_and_recover(
    mut owner: Owner,
    dir: &Path,
    item: LearningIterationReceiptV1,
) -> TestResult<Owner> {
    let before = checked(owner.snapshot())?.clone();
    let mut expected = owner.state.clone();
    let now = item.observed_unix_seconds;
    checked(expected.record(item.clone(), now))?;
    let stage = item.observation.stage();
    let encoded = checked(codec::encode(&item))?;
    assert_eq!(codec::decode(&before, &encoded), Ok(item.clone()));
    assert_eq!(owner.acknowledge(item.clone(), now), Err(Error::Unreserved));
    assert_eq!(owner.reserve(now), Ok(Action::Start(stage)));
    let pending = read(dir.join(LOG))?;
    drop(owner);
    let mut restored = recover(dir);
    assert_eq!(restored.reserve(now), Ok(Action::ReadBack(stage)));
    let mut foreign = item.clone();
    foreign.actor_id = id("owner:foreign");
    assert_eq!(
        restored.acknowledge(foreign, now),
        Err(Error::Rejected(LearningIterationError::WrongOwner))
    );
    assert_eq!(restored.snapshot(), Ok(&before));
    assert_eq!(read(dir.join(LOG))?, pending);
    assert_eq!(restored.acknowledge(item.clone(), now), Ok(true));
    drop(restored);
    let mut recovered = recover(dir);
    assert_eq!(recovered.snapshot(), Ok(expected.snapshot()));
    assert_eq!(recovered.acknowledge(item, now), Ok(false));
    Ok(recovered)
}

fn prefix(dir: &Path, count: usize) -> TestResult<Owner> {
    let mut owner = start(dir);
    for _ in 0..count {
        let item = receipt(&owner.state);
        owner = acknowledge_and_recover(owner, dir, item)?;
    }
    Ok(owner)
}

#[test]
fn learning_owner_replays_training_no_update_v2_without_a_candidate() -> TestResult {
    let tmp = tempfile::tempdir()?;
    let dir = tmp.path();
    let mut owner = prefix(dir, 2)?;
    let observed = training_no_update(&owner)?;
    let signed = checked(learning_iteration_receipt_signing_bytes_v1(&observed))?;
    assert!(signed.starts_with(b"hepta.learning.iteration-observation.v1\0"));
    owner = acknowledge_and_recover(owner, dir, observed.clone())?;
    assert_eq!(owner.state.candidate(), None);
    assert_eq!(owner.state.snapshot().receipts.last(), Some(&observed));
    assert_eq!(
        owner.state.next_stage(),
        Some(LearningIterationStageV1::Selection)
    );
    assert_eq!(owner.selected(), Ok(None));
    for _ in 0..2 {
        let item = receipt(&owner.state);
        owner = acknowledge_and_recover(owner, dir, item)?;
    }
    assert_eq!(owner.state.snapshot().receipts.len(), 5);
    assert_eq!(owner.reserve(u64::MAX), Ok(Action::Complete));
    assert_eq!(owner.selected(), Ok(Some(&request().selected_bundle)));
    Ok(())
}

#[test]
fn learning_owner_replays_all_local_v2_choices_through_the_eighth_receipt() -> TestResult {
    for disposition in [
        LearningLocalDispositionV2::AdoptCandidate,
        LearningLocalDispositionV2::DeferCandidate,
        LearningLocalDispositionV2::RetainParent,
    ] {
        let tmp = tempfile::tempdir()?;
        let dir = tmp.path();
        let mut owner = prefix(dir, 5)?;
        let qualified = owner.state.snapshot().receipts.clone();
        let observed = local_decision(&owner, disposition)?;
        let signed = checked(learning_iteration_receipt_signing_bytes_v1(&observed))?;
        assert!(signed.starts_with(b"hepta.learning.iteration-local-decision.v2\0"));
        owner = acknowledge_and_recover(owner, dir, observed.clone())?;
        assert_eq!(&owner.state.snapshot().receipts[..5], qualified.as_slice());
        assert_eq!(owner.state.snapshot().receipts.last(), Some(&observed));
        assert_eq!(
            owner.state.next_stage(),
            Some(LearningIterationStageV1::Selection)
        );
        assert_eq!(owner.selected(), Ok(None));
        for _ in 0..2 {
            let item = receipt(&owner.state);
            owner = acknowledge_and_recover(owner, dir, item)?;
        }
        assert_eq!(owner.state.snapshot().receipts.len(), 8);
        assert_eq!(owner.anchor.sequence, 17);
        assert_eq!(owner.reserve(u64::MAX), Ok(Action::Complete));
        assert_eq!(owner.selected(), Ok(owner.state.next_task_bundle()));
        assert_eq!(
            checked(owner.selected())? == Some(&request().selected_bundle),
            disposition != LearningLocalDispositionV2::AdoptCandidate
        );
    }
    Ok(())
}

#[test]
fn learning_owner_v2_codec_rejects_changed_fields_tags_padding_and_owner() -> TestResult {
    for local in [false, true] {
        let tmp = tempfile::tempdir()?;
        let owner = prefix(tmp.path(), if local { 5 } else { 2 })?;
        let item = if local {
            local_decision(&owner, LearningLocalDispositionV2::RetainParent)?
        } else {
            training_no_update(&owner)?
        };
        let snapshot = checked(owner.snapshot())?;
        let bytes = checked(codec::encode(&item))?;
        let field_starts: &[usize] = if local {
            &[8, 40, 48, 80, 81, 113, 145, 177, 209, 241, 511]
        } else {
            &[8, 40, 48, 80, 81, 113, 145, 177, 185, 193, 511]
        };
        for &offset in field_starts {
            let mut changed = bytes;
            changed[offset] ^= 0xff;
            assert_eq!(
                codec::decode(snapshot, &changed),
                Err(Error::InvalidJournal)
            );
        }
        let mut foreign = item.clone();
        foreign.actor_id = id("owner:foreign");
        assert_eq!(
            codec::decode(snapshot, &checked(codec::encode(&foreign))?),
            Err(Error::InvalidJournal)
        );
        let mut rebound = snapshot.clone();
        rebound.head_digest = digest("foreign predecessor");
        assert_eq!(codec::decode(&rebound, &bytes), Err(Error::InvalidJournal));
        rebound = snapshot.clone();
        rebound.request.operation_id = id("iteration:foreign");
        assert_eq!(codec::decode(&rebound, &bytes), Err(Error::InvalidJournal));
    }
    Ok(())
}

#[test]
fn learning_owner_v2_partial_or_lost_ack_recovers_only_the_original_record() -> TestResult {
    for local in [false, true] {
        for delivered in [193, codec::SIZE] {
            let tmp = tempfile::tempdir()?;
            let dir = tmp.path();
            let mut owner = prefix(dir, if local { 5 } else { 2 })?;
            let item = if local {
                local_decision(&owner, LearningLocalDispositionV2::DeferCandidate)?
            } else {
                training_no_update(&owner)?
            };
            let before = checked(owner.snapshot())?.clone();
            let bytes = checked(codec::encode(&item))?;
            let now = item.observed_unix_seconds;
            let stage = item.observation.stage();
            assert_eq!(owner.reserve(now), Ok(Action::Start(stage)));
            drop(owner);
            let mut payload = read(dir.join(DATA))?;
            let start = payload.len();
            payload.extend_from_slice(&bytes[..delivered]);
            write(dir.join(DATA), &payload)?;
            let mut recovered = recover(dir);
            assert_eq!(recovered.snapshot(), Ok(&before));
            assert_eq!(recovered.reserve(now), Ok(Action::ReadBack(stage)));
            let mut replacement = item.clone();
            replacement.evidence_digest = digest("substituted observation");
            assert_eq!(
                recovered.acknowledge(replacement, now),
                Err(Error::ConflictingTail)
            );
            assert_eq!(recovered.snapshot(), Ok(&before));
            assert_eq!(recovered.acknowledge(item.clone(), now), Ok(true));
            drop(recovered);
            payload.truncate(start);
            payload.extend_from_slice(&bytes);
            assert_eq!(read(dir.join(DATA))?, payload);
            for retained in [0, 80, 193, 241, codec::SIZE - 1] {
                write(dir.join(DATA), &payload[..start + retained])?;
                assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
            }
            write(dir.join(DATA), &payload)?;
            let mut complete = recover(dir);
            assert_eq!(complete.state.snapshot().receipts.last(), Some(&item));
            assert_eq!(complete.acknowledge(item, now), Ok(false));
        }
    }
    Ok(())
}

#[test]
fn learning_owner_reopens_the_original_fifteen_anchor_file_without_rewriting_it() -> TestResult {
    use codex_hepta_neuron::AnchorWitnessStore;
    use codex_hepta_neuron::FileAnchorWitnessStore;
    use codex_hepta_neuron::JournalScope;

    let tmp = tempfile::tempdir()?;
    let dir = tmp.path();
    let owner = prefix(dir, 7)?;
    let expected = checked(owner.snapshot())?.clone();
    drop(owner);
    let original_payload = read(dir.join(DATA))?;
    let original_witness = read(dir.join(LOG))?;
    let initial = binding();
    let witness = checked(FileAnchorWitnessStore::open(
        rw(dir, LOG),
        JournalScope {
            scope_digest: initial.scope.binding(),
            objective_digest: initial.request.envelope.objective_digest,
        },
        initial.request.selected_bundle.generation,
        15,
    ))?;
    assert_eq!(
        checked(witness.current())?.map(|anchor| anchor.sequence),
        Some(15)
    );
    drop(witness);
    let mut recovered = recover(dir);
    assert_eq!(recovered.snapshot(), Ok(&expected));
    assert_eq!(recovered.reserve(u64::MAX), Ok(Action::Complete));
    assert_eq!(read(dir.join(DATA))?, original_payload);
    assert_eq!(read(dir.join(LOG))?, original_witness);
    Ok(())
}
