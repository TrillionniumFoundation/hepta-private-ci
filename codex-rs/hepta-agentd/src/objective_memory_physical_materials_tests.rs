//! Exercise retained material reads through the actual SQLite and encoded-body
//! path. Admission/model/tokenizer fixtures remain qualification-only; no
//! production material issuer or provider delivery is claimed here.

use std::sync::Arc;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::AgentdMemoryPhysicalAdaptersV1;

use super::cut_digest;
use super::now_ms;
use super::physical_fixture::Adapters;
use super::physical_fixture::Host;
use super::physical_fixture::prepared;
use super::physical_probe;
use super::seed_memory_value;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_material_read_retains_exact_receipt_through_guard_and_body() {
    let (test, model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(Adapters::new()),
        )
        .expect("original physical source");
    let cut_before = cut_digest(&test).await;
    let read = contributor
        .read_for_materials(host.input("explicit-material-read"))
        .await
        .expect("one real bounded read and prepared owner");
    let original = read.memory().observation().clone();
    assert_eq!(read.rank_predictions().original_observation(), &original);
    assert_eq!(read.rank_predictions().model_pin(), &model.pin);
    let materials = read
        .prepared_adapters()
        .compilation_materials(read.memory(), read.rank_predictions(), read.request())
        .expect("explicit independent qualification material phase");
    for admission in &materials.admissions {
        assert_eq!(
            admission.admission.source_digest.to_string(),
            original.candidate_receipt_digest
        );
    }
    let (proposal, evidence) = read
        .compile(materials)
        .await
        .expect("consume the admitted read");
    assert_eq!(
        evidence.memory_observations().expect("retained reads")[0],
        original
    );
    let attempt = prepared(proposal, "independent fixture instructions");
    attempt
        .guard
        .revalidate_for_provider_attempt(attempt.binding.clone())
        .await
        .expect("actual final-use owner guard");
    attempt
        .observer
        .observe_encoded_body(&attempt.body)
        .await
        .expect("original complete encoded-body path");
    let proof = evidence
        .final_request_proof()
        .expect("read proof")
        .expect("body proof");
    assert_eq!(
        proof.final_request_digest(),
        Digest32::of_bytes(&attempt.body)
    );
    let observations = evidence
        .memory_observations()
        .expect("all distinct owner observations");
    assert_eq!(observations.len(), 5);
    assert_eq!(observations[0], original);
    assert!(
        observations
            .iter()
            .all(|read| read.candidates == original.candidates)
    );
    assert_eq!(cut_digest(&test).await, cut_before);
    assert!(
        evidence
            .terminal_observation()
            .expect("no provider result")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_material_read_rejects_material_for_a_separate_real_read() {
    let (test, _model, source) = physical_probe(/*extra*/ None).await;
    let host = Host::new();
    let contributor = source
        .physical_input(
            host.scope(),
            "lemon".to_owned(),
            /*limit*/ 4,
            Arc::new(Adapters::new()),
        )
        .expect("original physical source");
    let read = contributor
        .read_for_materials(host.input("wrong-material-read"))
        .await
        .expect("retained first receipt");
    let original = read.memory().observation().clone();
    tokio::time::timeout(std::time::Duration::from_secs(3), async {
        while i64::try_from(now_ms().expect("actual clock") / 1000).expect("seconds")
            <= original.observed_at_unix_seconds
        {
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("actual time advances within the original Objective deadline");
    let separate = source
        .read_candidates("lemon", /*limit*/ 4)
        .await
        .expect("separate actual read");
    let predictions = separate
        .observe_rank_predictions()
        .await
        .expect("its actual rank read");
    assert_eq!(separate.observation().candidates, original.candidates);
    assert_ne!(
        separate.observation().candidate_receipt_digest,
        original.candidate_receipt_digest
    );
    let materials = read
        .prepared_adapters()
        .compilation_materials(&separate, &predictions, read.request())
        .expect("materials bind the other authentic receipt");
    let result = read.compile(materials).await;
    test.stop().await;
    assert!(
        result.is_err(),
        "another authentic read cannot replace the retained receipt"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_material_read_rechecks_owners_after_independent_material_phase() {
    for fault in ["memory", "configuration"] {
        let (test, _model, source) = physical_probe(/*extra*/ None).await;
        let host = Host::new();
        let contributor = source
            .physical_input(
                host.scope(),
                "lemon".to_owned(),
                /*limit*/ 4,
                Arc::new(Adapters::new()),
            )
            .expect("original physical source");
        let read = contributor
            .read_for_materials(host.input("material-owner-drift"))
            .await
            .expect("real first read");
        let materials = read
            .prepared_adapters()
            .compilation_materials(read.memory(), read.rank_predictions(), read.request())
            .expect("materials for this exact receipt");
        match fault {
            "memory" => {
                seed_memory_value(
                    &test,
                    "new-material-phase-lemon",
                    "lemon changed in the actual SQLite owner",
                )
                .await
            }
            "configuration" => {
                let mut changed = host.selected.clone();
                changed.tools_sha256 = super::physical_fixture::sha("material-phase-config-change");
                host.owner
                    .observe(changed)
                    .expect("real host changes its configuration");
            }
            _ => unreachable!(),
        }
        let result = read.compile(materials).await;
        test.stop().await;
        assert!(
            result.is_err(),
            "retained material cannot bypass current {fault} owner"
        );
    }
}
