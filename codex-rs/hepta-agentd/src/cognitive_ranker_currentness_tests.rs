//! Currentness of real signed evaluation records, not just historical role
//! tokens. Fixture observations establish plumbing and ordering, not utility.

use std::sync::atomic::AtomicBool;
use std::sync::mpsc::Receiver;
use std::sync::mpsc::Sender;
use std::sync::mpsc::channel;
use std::time::Duration;

use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::FixedQ32;

use super::super::owners::id;
use super::*;

pub(super) fn correct_evaluation(f: &Fixture) -> u64 {
    correct_evaluation_with(f, || {})
}

fn correct_evaluation_with(f: &Fixture, while_locked: impl FnOnce()) -> u64 {
    let now = now_ms() * 1_000;
    let corrected = AuthenticatedOutcomeV1 {
        record_id: id("evaluation-b-read.corrected-record"),
        outcome_id: id("evaluation-b-read.corrected"),
        episode_id: id("evaluation-b-read.episode"),
        observer: f.sign_b.principals[1].clone(),
        observed_at: Some(now - 20_000),
        value: Some(FixedQ32::ZERO),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("corrected-actual-evaluation-support"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10_000,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: Some(id("evaluation-b-read.outcome")),
            finalized_at: Some(now - 5_000),
        },
    };
    let evidence = f.sign_b.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&corrected),
    );
    f.b.with_writer(|writer| {
        while_locked();
        let head = writer
            .witness_frontier()
            .expect("witness")
            .anchor
            .chain_digest;
        writer
            .append_outcome(head, corrected, &evidence, now)
            .expect("actual B correction");
        assert!(
            writer
                .revalidate_dataset_snapshot(&f.request.evaluation_dataset, now)
                .is_err()
        );
    })
    .expect("sole B evaluation owner");
    f.request
        .selection
        .revalidate_current(&f.sign_b.verifier, now_ms() * 1_000)
        .expect("the historical role token alone is still live");
    now
}

fn load_with_owners(
    f: &Arc<Fixture>,
    admission: Arc<dyn CurrentCognitiveAdmissionV1>,
    evaluation: Arc<CognitiveRankerEvaluationOwnerV1>,
) -> Result<PinnedCognitiveRanker, String> {
    let (selected, pin) = pins(f);
    let (snapshot, payload) = f.files();
    PinnedCognitiveRanker::load_evaluated(
        owner(),
        2,
        snapshot,
        payload,
        selected,
        pin,
        Arc::new(Registry(Arc::clone(f))),
        &f.request.selection,
        admission,
        evaluation,
    )
}

#[tokio::test]
async fn corrected_evaluation_rejects_historical_selection_at_public_load() {
    let f = Arc::new(Fixture::new().await);
    let admission = Admission::new(&f);
    let (selected, pin) = pins(&f);
    let now = correct_evaluation(&f);
    admission.now.store(now, Ordering::SeqCst);
    let error = load(&f, &admission, selected, pin)
        .err()
        .expect("corrected dataset rejected");
    assert!(error.contains("current evaluation dataset"), "{error}");
}

#[tokio::test]
async fn evaluated_loader_requires_actual_owner_and_exact_frozen_evaluation_cut() {
    let f = Arc::new(Fixture::new().await);
    let admission = Admission::new(&f);
    let wrong_owner = Arc::new(
        CognitiveRankerEvaluationOwnerV1::new(
            Arc::clone(&f.a),
            f.request.evaluation_dataset.clone(),
        )
        .expect("bounded dataset"),
    );
    let error = load_with_owners(&f, admission.clone(), wrong_owner)
        .err()
        .expect("training owner cannot replace evaluation owner");
    assert!(error.contains("different current trust"), "{error}");

    let wrong_dataset = Arc::new(
        CognitiveRankerEvaluationOwnerV1::new(Arc::clone(&f.b), f.request.training_dataset.clone())
            .expect("bounded dataset"),
    );
    let error = load_with_owners(&f, admission.clone(), wrong_dataset)
        .err()
        .expect("training receipt cannot replace selected evaluation");
    assert!(error.contains("selected cut"), "{error}");

    let mut changed_cut = f.request.evaluation_dataset.clone();
    changed_cut.snapshot.ledger_head_digest = digest("different evaluation cut");
    let wrong_cut = Arc::new(
        CognitiveRankerEvaluationOwnerV1::new(Arc::clone(&f.b), changed_cut)
            .expect("bounded dataset"),
    );
    let error = load_with_owners(&f, admission.clone(), wrong_cut)
        .err()
        .expect("original head is part of selected dataset binding");
    assert!(error.contains("selected cut"), "{error}");

    let mut oversized = f.request.evaluation_dataset.clone();
    oversized.snapshot.source_record_digests = vec![digest("bounded record"); 4097];
    assert!(CognitiveRankerEvaluationOwnerV1::new(Arc::clone(&f.b), oversized).is_err());
    let mut empty = f.request.evaluation_dataset.clone();
    empty.snapshot.source_record_digests.clear();
    assert!(CognitiveRankerEvaluationOwnerV1::new(Arc::clone(&f.b), empty).is_err());

    load_with_owners(&f, admission, evaluation_owner(&f)).expect("unchanged actual owner admitted");
}

#[tokio::test]
async fn evaluation_correction_after_load_closes_ordinary_read_before_reordering() {
    let (_root, store, items) = memory().await;
    let f = ranking_fixture(&items).await;
    let admission = Admission::new(&f);
    let (selected, pin) = pins(&f);
    let ranker = Arc::new(load(&f, &admission, selected.clone(), pin.clone()).expect("load"));
    let now = correct_evaluation(&f);
    admission.now.store(now, Ordering::SeqCst);
    let read = crate::cognitive_context::read(&store, &owner(), 2, "lemon", 1, Some(&ranker)).await;
    assert!(
        read.is_err(),
        "ordinary requests cannot consume corrected evaluation"
    );
    assert_eq!(ranker.metrics().rankings_applied, 0);
    assert_eq!(ranker.metrics().revalidation_failures, 1);
    let mut output = items.clone();
    assert!(ranker.rank(&owner(), 2, "lemon", &mut output).is_err());
    assert_eq!(output, items, "failed admission cannot reorder candidates");
    assert!(
        ranker.revalidate().is_err(),
        "the failed cache stays closed"
    );
    assert!(
        load(&f, &admission, selected, pin).is_err(),
        "cold reload still checks the owner"
    );
}

#[tokio::test]
async fn evaluation_correction_after_ordinary_read_rejects_final_use_and_closes_cache() {
    let (_root, store, items) = memory().await;
    let f = ranking_fixture(&items).await;
    let admission = Admission::new(&f);
    let (selected, pin) = pins(&f);
    let ranker = Arc::new(load(&f, &admission, selected, pin).expect("load"));
    let read = crate::cognitive_context::read(&store, &owner(), 2, "lemon", 1, Some(&ranker))
        .await
        .expect("ordinary admitted read");
    assert_eq!(read.items, vec![items[1].clone()]);
    assert_eq!(ranker.metrics().rankings_applied, 2);
    let now = correct_evaluation(&f);
    admission.now.store(now, Ordering::SeqCst);
    let result = crate::cognitive_context::revalidate_with_retrieval_context(
        crate::cognitive_context::test_context_plans(),
        &store,
        &owner(),
        &read.snapshot_digest,
        &read.read_digest,
        read.omitted_records,
        &read.items,
        read.plan.as_ref(),
        Some(&ranker),
        2,
        None,
    )
    .await;
    assert!(
        result.is_err(),
        "final use must check the current evaluation projection"
    );
    assert!(
        ranker.revalidate().is_err(),
        "historical role validity cannot reopen the cache"
    );
    assert_eq!(
        ranker.metrics().rankings_applied,
        2,
        "no new ranking after correction"
    );
    assert_eq!(ranker.metrics().revalidation_failures, 1);
}

struct PausingAdmission {
    inner: Arc<Admission>,
    armed: AtomicBool,
    entered: Sender<()>,
    resume: Mutex<Receiver<()>>,
}

impl CurrentCognitiveAdmissionV1 for PausingAdmission {
    fn current(&self) -> Result<CognitiveAdmissionCurrentV1, String> {
        if self.armed.swap(false, Ordering::SeqCst) {
            self.entered.send(()).map_err(|error| error.to_string())?;
            self.resume
                .lock()
                .map_err(|error| error.to_string())?
                .recv_timeout(Duration::from_secs(30))
                .map_err(|error| error.to_string())?;
        }
        self.inner.current()
    }
}

#[tokio::test]
async fn evaluation_correction_serializes_after_guarded_model_consumption() {
    let (_root, _store, items) = memory().await;
    let f = ranking_fixture(&items).await;
    let admission = Admission::new(&f);
    let (entered_tx, entered_rx) = channel();
    let (resume_tx, resume_rx) = channel();
    let paused = Arc::new(PausingAdmission {
        inner: Arc::clone(&admission),
        armed: AtomicBool::new(false),
        entered: entered_tx,
        resume: Mutex::new(resume_rx),
    });
    let ranker =
        Arc::new(load_with_owners(&f, paused.clone(), evaluation_owner(&f)).expect("load"));
    paused.armed.store(true, Ordering::SeqCst);
    let ranking = Arc::clone(&ranker);
    let rank_items = items.clone();
    let rank_job = tokio::task::spawn_blocking(move || {
        let mut output = rank_items;
        let result = ranking.rank(&owner(), 2, "lemon", &mut output);
        (result, output)
    });
    tokio::task::spawn_blocking(move || entered_rx.recv_timeout(Duration::from_secs(30)))
        .await
        .expect("admission barrier task")
        .expect("rank holds evaluation writer");

    let (attempted_tx, attempted_rx) = channel();
    let corrected_fixture = Arc::clone(&f);
    let observed_ranker = Arc::clone(&ranker);
    let correction_job = tokio::task::spawn_blocking(move || {
        attempted_tx.send(()).expect("announce correction attempt");
        correct_evaluation_with(&corrected_fixture, || {
            // This assertion runs under the same real writer, not a timing
            // guess. The guarded model consumption precedes the correction.
            assert_eq!(observed_ranker.metrics().rankings_applied, 1);
        })
    });
    tokio::task::spawn_blocking(move || attempted_rx.recv_timeout(Duration::from_secs(30)))
        .await
        .expect("correction barrier task")
        .expect("correction task started");
    resume_tx.send(()).expect("release admitted rank");
    let (result, output) = rank_job.await.expect("ranking task");
    result.expect("the model consumption linearizes before correction");
    assert_eq!(output[0], items[1]);
    let now = correction_job.await.expect("real correction task");
    admission.now.store(now, Ordering::SeqCst);

    let mut later = items.clone();
    assert!(ranker.rank(&owner(), 2, "lemon", &mut later).is_err());
    assert_eq!(later, items);
    assert_eq!(ranker.metrics().rankings_applied, 1);
    assert_eq!(ranker.metrics().revalidation_failures, 1);
    assert!(
        ranker.revalidate().is_err(),
        "a later call cannot reuse the invalidated cache"
    );
}
