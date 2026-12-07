//! All-original metadata locks keep independent vetoes and one shared budget.
use super::*;
use crate::SharedOriginOwnerV1;
use crate::with_current_shared_origins_metadata_v1;
use pretty_assertions::assert_eq;

fn selected(f: &Fixture) -> SharedOriginOwnerV1<'_> {
    SharedOriginOwnerV1 {
        store: &f.store,
        access: &f.access,
        origin: &f.origin,
    }
}
fn checked<T>(value: crate::SharedOriginsMetadataOutcomeV1<T>) -> T {
    for check in value.metadata_postchecks {
        check.unwrap();
    }
    value.release_postcheck.unwrap();
    value.outcome
}

#[tokio::test]
async fn aggregate_metadata_rejects_each_independently_revoked_original_policy() {
    for revoked in 0..2 {
        let a = Fixture::new().await;
        let b = Fixture::new().await;
        assert_eq!(
            checked(
                with_current_shared_origins_metadata_v1(
                    &a.request.consumer,
                    &[selected(&a), selected(&b)],
                    budget(),
                    |metadata| {
                        for value in metadata {
                            value.check_current().unwrap();
                        }
                        19
                    },
                )
                .await
                .unwrap()
            ),
            19
        );
        let target = if revoked == 0 { &a } else { &b };
        target
            .store
            .revoke_shared_experience(&target.access, &target.usage)
            .await
            .unwrap();
        let refused = with_current_shared_origins_metadata_v1::<()>(
            &a.request.consumer,
            &[selected(&a), selected(&b)],
            budget(),
            |_| panic!("independently revoked source admitted"),
        )
        .await;
        assert!(
            matches!(refused,Err(E::AccessDenied(message)) if message=="derived origin policy revoked or changed")
        );
        a.store.close().await;
        b.store.close().await;
    }
}

#[tokio::test]
async fn aggregate_metadata_has_one_budget_rejects_alias_and_orders_actual_writers() {
    let a = Fixture::new().await;
    let b = Fixture::new().await;
    let one = a.usage.memory().content.len() + b"authored source body".len();
    let mut combined = budget();
    combined.maximum_content_bytes = (2 * one - 1) as u64;
    let refused = with_current_shared_origins_metadata_v1::<()>(
        &a.request.consumer,
        &[selected(&a), selected(&b)],
        combined,
        |_| panic!("combined budget exceeded"),
    )
    .await;
    assert!(matches!(refused,Err(E::Invalid(message)) if message.contains("budget")));
    let refused = with_current_shared_origins_metadata_v1::<()>(
        &a.request.consumer,
        &[selected(&a), selected(&a)],
        budget(),
        |_| panic!("alias admitted"),
    )
    .await;
    assert!(
        matches!(refused,Err(E::Invalid(message)) if message=="aggregate metadata canonical distinct database")
    );
    let forward_sources = [selected(&a), selected(&b)];
    let reverse_sources = [selected(&b), selected(&a)];
    let (forward, reverse) = tokio::join!(
        with_current_shared_origins_metadata_v1(
            &a.request.consumer,
            &forward_sources,
            budget(),
            |_| 17
        ),
        with_current_shared_origins_metadata_v1(
            &a.request.consumer,
            &reverse_sources,
            budget(),
            |_| 23
        ),
    );
    assert_eq!(checked(forward.unwrap()), 17);
    assert_eq!(checked(reverse.unwrap()), 23);
    a.store.close().await;
    b.store.close().await;
}

#[tokio::test]
async fn aggregate_metadata_expiry_retains_entered_result_and_each_postcheck() {
    let a = Fixture::new().await;
    let b = Fixture::new().await;
    let mut short = budget();
    short.maximum_elapsed_micros = 100_000;
    let value = with_current_shared_origins_metadata_v1(
        &a.request.consumer,
        &[selected(&a), selected(&b)],
        short,
        |metadata| {
            for value in metadata {
                value.check_current().unwrap();
            }
            std::thread::sleep(Duration::from_millis(110));
            29
        },
    )
    .await
    .unwrap();
    assert_eq!(value.outcome, 29);
    assert_eq!(value.metadata_postchecks.len(), 2);
    for post in value.metadata_postchecks {
        assert!(
            matches!(post,Err(E::Unavailable(message)) if message=="derived origin metadata deadline")
        );
    }
    value.release_postcheck.unwrap();
    a.store.close().await;
    b.store.close().await;
}
