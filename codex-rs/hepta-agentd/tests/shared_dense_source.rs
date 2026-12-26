#![allow(
    clippy::unwrap_used,
    reason = "real owner fixture setup and integration assertions fail immediately"
)]

use codex_hepta_agentd::*;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

#[path = "support/terminal_cell_recovery.rs"]
mod ledger_recovery;
#[path = "support/terminal_cell_owner.rs"]
mod ledger_support;
#[path = "support/shared_dense_source.rs"]
mod support;
use ledger_support::digest;
use ledger_support::id;
use support::Fixture;
use support::Q;
use support::SourceFixture;
use support::collect;
use support::document;
use support::freeze;
use support::purpose;
use support::receiver_id;

#[tokio::test]
async fn source_projection_uses_real_consent_signed_ledger_and_durable_readback() {
    let doc = document();
    let source = SourceFixture::new(serde_json::to_string(&doc).unwrap(), purpose()).await;
    let fixture = Fixture::new();
    let mut ledger = fixture.writer();
    let support = source
        .granted
        .source_support_digest()
        .as_str()
        .parse()
        .unwrap();
    collect(&mut ledger, &doc, support, &[0, 1 << 32, 0]);
    let data = freeze(&ledger);
    let mut oversized = data.clone();
    oversized
        .snapshot
        .source_record_digests
        .resize(4097, Digest32::ZERO);
    assert!(matches!(
        freeze_shared_dense_source_v1(
            &source.store,
            &source.consumer,
            &Sha256Digest::for_bytes(b"absent-policy"),
            &purpose(),
            &ledger,
            &oversized,
            /*now*/ 50
        )
        .await,
        Err(SharedDenseSourceError::Binding("dataset receipt bound"))
    ));
    let forged = freeze_dataset_receipt_v3(
        DatasetFreezeRequestV1 {
            snapshot_id: data.snapshot.snapshot_id.clone(),
            producer: data.producer.clone(),
            ledger_head_digest: data.snapshot.ledger_head_digest,
            objective_digest: data.snapshot.objective_digest,
            eligible_frontier: data.snapshot.eligible_frontier + 1,
            outcome_watermark: data.snapshot.outcome_watermark + 1,
            correction_cut_digest: digest("caller-invented-correction-cut"),
            revocation_cut_digest: data.revocation_cut_digest,
            inclusion_policy_digest: data.inclusion_policy_digest,
            source_record_digests: data.snapshot.source_record_digests.clone(),
            pending_outcomes: data.snapshot.pending_outcomes,
            censored_outcomes: data.snapshot.censored_outcomes,
        },
        /*now*/ 50,
    )
    .unwrap();
    assert!(matches!(
        ledger.revalidate_dataset_snapshot(&forged, /*now*/ 50),
        Err(ProductionLedgerError::Binding(
            "dataset unwitnessed or invalid prefix"
        ))
    ));
    assert!(matches!(
        freeze_shared_dense_source_v1(
            &source.store,
            &source.consumer,
            source.granted.policy_id(),
            &purpose(),
            &ledger,
            &forged,
            /*now*/ 50
        )
        .await,
        Err(SharedDenseSourceError::Binding("current owner dataset"))
    ));
    let frozen = freeze_shared_dense_source_v1(
        &source.store,
        &source.consumer,
        source.granted.policy_id(),
        &purpose(),
        &ledger,
        &data,
        /*now*/ 50,
    )
    .await
    .unwrap();
    assert_eq!(frozen.action_ids(), &[id("abstain"), id("read")]);
    assert_eq!(
        frozen
            .rows()
            .iter()
            .map(|row| row.targets_q24.clone())
            .collect::<Vec<_>>(),
        vec![vec![Q, 0, 0], vec![0, Q, Q], vec![Q, 0, 0]]
    );
    assert_eq!(frozen.dataset(), &data);
    let frontier = ledger.witness_frontier().unwrap();
    drop(ledger);
    let recovered = fixture.recover_writer(/*limit*/ 64, frontier);
    let readback = freeze_shared_dense_source_v1(
        &source.store,
        &source.consumer,
        source.granted.policy_id(),
        &purpose(),
        &recovered,
        &data,
        /*now*/ 50,
    )
    .await
    .unwrap();
    assert_eq!(readback.rows(), frozen.rows());
    assert_eq!(readback.projection_digest(), frozen.projection_digest());
    source
        .store
        .revoke_shared_experience(&source.access, &source.granted)
        .await
        .unwrap();
    assert!(
        frozen
            .revalidate(
                &source.store,
                &source.consumer,
                &purpose(),
                &recovered,
                /*now*/ 50
            )
            .await
            .is_err()
    );
}

#[tokio::test]
async fn source_projection_refuses_missing_permission_wrong_source_and_overlap() {
    enum Attack {
        Recall,
        WrongSupport,
        WrongRun,
        DuplicateInput,
        UnknownField,
        WrongWorkspace,
    }
    for attack in [
        Attack::Recall,
        Attack::WrongSupport,
        Attack::WrongRun,
        Attack::DuplicateInput,
        Attack::UnknownField,
        Attack::WrongWorkspace,
    ] {
        let mut doc = document();
        let grant_purpose = match attack {
            Attack::Recall => SharedExperiencePurposeV1::Recall,
            Attack::WrongSupport
            | Attack::WrongRun
            | Attack::DuplicateInput
            | Attack::UnknownField
            | Attack::WrongWorkspace => purpose(),
        };
        match attack {
            Attack::WrongRun => doc.rows[2].run_snapshot_digest = digest("other-run").into_array(),
            Attack::DuplicateInput => {
                doc.rows[2].input_features_q24 = doc.rows[0].input_features_q24.clone()
            }
            Attack::Recall
            | Attack::WrongSupport
            | Attack::UnknownField
            | Attack::WrongWorkspace => {}
        }
        let mut content = serde_json::to_string(&doc).unwrap();
        if matches!(attack, Attack::UnknownField) {
            content.insert_str(1, "\"targets_q24\":[1],");
        }
        let mut source = SourceFixture::new(content, grant_purpose).await;
        let fixture = Fixture::new();
        let mut ledger = fixture.writer();
        let support = if matches!(attack, Attack::WrongSupport) {
            digest("unrelated-source")
        } else {
            source
                .granted
                .source_support_digest()
                .as_str()
                .parse()
                .unwrap()
        };
        collect(&mut ledger, &doc, support, &[0, 1 << 32, 0]);
        let data = freeze(&ledger);
        if matches!(attack, Attack::WrongWorkspace) {
            source.consumer = FederationConsumerAccess::new(
                receiver_id(),
                Sha256Digest::for_bytes(b"other-workspace"),
            );
        }
        assert!(
            freeze_shared_dense_source_v1(
                &source.store,
                &source.consumer,
                source.granted.policy_id(),
                &purpose(),
                &ledger,
                &data,
                /*now*/ 50
            )
            .await
            .is_err()
        );
    }
}

#[tokio::test]
async fn signed_terminal_values_use_explicit_nearest_even_not_clipping() {
    let doc = document();
    let source = SourceFixture::new(serde_json::to_string(&doc).unwrap(), purpose()).await;
    let support = source
        .granted
        .source_support_digest()
        .as_str()
        .parse()
        .unwrap();
    for (values, expected) in [
        ([128, 384, -384], Some([0, 2, -2])),
        ([0, 0, 8 * (1 << 32) + 1], None),
    ] {
        let fixture = Fixture::new();
        let mut ledger = fixture.writer();
        collect(&mut ledger, &doc, support, &values);
        let data = freeze(&ledger);
        let result = freeze_shared_dense_source_v1(
            &source.store,
            &source.consumer,
            source.granted.policy_id(),
            &purpose(),
            &ledger,
            &data,
            /*now*/ 50,
        )
        .await;
        match expected {
            Some(values) => assert_eq!(
                result
                    .unwrap()
                    .rows()
                    .iter()
                    .map(|row| row.targets_q24[2])
                    .collect::<Vec<_>>(),
                values
            ),
            None => assert!(result.is_err()),
        }
    }
}
