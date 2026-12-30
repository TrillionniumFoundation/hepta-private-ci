//! Actual source, publication and cold-load owners with controlled boundary time.
//! The frozen numeric model and fixture keys are not new training/adoption evidence.

use std::fs::File;
use std::time::Duration;

use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_memory::CognitiveStoreError;
use pretty_assertions::assert_eq;

use crate::HcsnPenModelErrorV1;
use crate::SharedTerminalCellError;

use super::Fixture;
use super::WitnessMode;
use super::support::MODEL;
use super::support::ROWS;
use super::support::publish_with_source_lifetime;

#[tokio::test]
async fn pen_cold_load_rechecks_source_after_both_actual_current_reads() {
    for boundary in [2, 4] {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        let publication = publish_with_source_lifetime(
            &mut fixture,
            MODEL,
            Duration::from_secs(/*secs*/ 10),
            |_| {},
        )
        .await;
        let owner = fixture.owner.as_ref().expect("actual native owner");
        let before = owner.artifacts.registry().records().to_vec();
        let now = crate::authbus_ingress::now_ms().expect("live source clock");
        let expiry = u64::try_from(publication.source.expires_at_unix_seconds())
            .expect("positive expiry")
            * 1_000;
        assert!(
            now < expiry,
            "Memory read must begin with a real live grant"
        );
        let mut reads = 0;
        let result = owner
            .replay
            .load_pen_phase_with_clock(
                &owner.artifacts,
                publication.manifest.clone(),
                publication.source.policy_id(),
                File::open(&publication.snapshot).expect("actual registry file"),
                File::open(&publication.payload).expect("actual payload file"),
                || {
                    reads += 1;
                    Ok(if reads >= boundary { expiry } else { now })
                },
            )
            .await;
        assert!(matches!(
            result,
            Err(HcsnPenModelErrorV1::Source(
                SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
            ))
        ));
        assert_eq!(reads, boundary);
        assert_eq!(owner.artifacts.registry().records(), before.as_slice());
    }
}

#[tokio::test]
async fn pen_prediction_expiry_after_current_or_numeric_use_closes_the_real_cache() {
    for boundary in [2, 3] {
        let mut fixture = Fixture::new(WitnessMode::Writable).await;
        let publication = publish_with_source_lifetime(
            &mut fixture,
            MODEL,
            Duration::from_secs(/*secs*/ 10),
            |_| {},
        )
        .await;
        let owner = fixture.owner.as_ref().expect("actual native owner");
        let mut model = owner
            .replay
            .load_pen_phase(
                &owner.artifacts,
                publication.manifest.clone(),
                publication.source.policy_id(),
                File::open(&publication.snapshot).expect("snapshot"),
                File::open(&publication.payload).expect("payload"),
            )
            .await
            .expect("real public cold load");
        let now = crate::authbus_ingress::now_ms().expect("clock");
        let expiry = u64::try_from(publication.source.expires_at_unix_seconds())
            .expect("positive expiry")
            * 1_000;
        assert!(now < expiry);
        let points: [u8; 16] = ROWS[14..30].try_into().expect("frozen raw row");
        let mut reads = 0;
        let result = owner
            .replay
            .predict_pen_phase_with_clock(&mut model, &owner.artifacts, &points, || {
                reads += 1;
                Ok(if reads >= boundary { expiry } else { now })
            })
            .await;
        assert!(matches!(
            result,
            Err(HcsnPenModelErrorV1::Source(
                SharedTerminalCellError::Source(CognitiveStoreError::AccessDenied(_))
            ))
        ));
        assert_eq!(reads, boundary);
        // The current Memory owner is still live in real time. A later call
        // nevertheless cannot reuse state that the failed use already closed.
        assert!(matches!(
            owner
                .replay
                .predict_pen_phase(&mut model, &owner.artifacts, &points)
                .await,
            Err(HcsnPenModelErrorV1::Pin(
                PinnedCandidateLoadError::Unavailable
            ))
        ));
    }
}

#[tokio::test]
async fn pen_valid_source_after_current_read_preserves_actual_numeric_prediction() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let publication = publish_with_source_lifetime(
        &mut fixture,
        MODEL,
        Duration::from_secs(/*secs*/ 10),
        |_| {},
    )
    .await;
    let owner = fixture.owner.as_ref().expect("actual native owner");
    let mut reference = owner
        .replay
        .load_pen_phase(
            &owner.artifacts,
            publication.manifest.clone(),
            publication.source.policy_id(),
            File::open(&publication.snapshot).expect("snapshot"),
            File::open(&publication.payload).expect("payload"),
        )
        .await
        .expect("public current load");
    let points: [u8; 16] = ROWS[14..30].try_into().expect("frozen raw row");
    let expected = owner
        .replay
        .predict_pen_phase(&mut reference, &owner.artifacts, &points)
        .await
        .expect("public numeric result");
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let last_valid = u64::try_from(publication.source.expires_at_unix_seconds())
        .expect("positive expiry")
        * 1_000
        - 1;
    assert!(now <= last_valid);
    let mut loads = 0;
    let mut model = owner
        .replay
        .load_pen_phase_with_clock(
            &owner.artifacts,
            publication.manifest.clone(),
            publication.source.policy_id(),
            File::open(&publication.snapshot).expect("snapshot"),
            File::open(&publication.payload).expect("payload"),
            || {
                loads += 1;
                Ok(if loads == 1 { now } else { last_valid })
            },
        )
        .await
        .expect("last millisecond of the exact source window");
    assert_eq!(loads, 4);
    let mut predictions = 0;
    let actual = owner
        .replay
        .predict_pen_phase_with_clock(&mut model, &owner.artifacts, &points, || {
            predictions += 1;
            Ok(last_valid)
        })
        .await
        .expect("valid bounded prediction");
    assert_eq!(predictions, 3);
    assert_eq!(actual, expected);
}
