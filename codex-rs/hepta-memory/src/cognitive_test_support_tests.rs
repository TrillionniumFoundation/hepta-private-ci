use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn lease_test_clock_is_scoped_restored_and_not_inherited_by_spawn() {
    assert_eq!(lease_test_unix_seconds(), None);
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        assert_eq!(lease_test_unix_seconds(), Some(100));
        assert_eq!(
            tokio::spawn(async { lease_test_unix_seconds() })
                .await
                .expect("independent task joins"),
            None
        );
        with_lease_test_unix_seconds(/*seconds*/ 200, async {
            assert_eq!(lease_test_unix_seconds(), Some(200));
        })
        .await;
        assert_eq!(lease_test_unix_seconds(), Some(100));
        advance_lease_test_unix_seconds_to(/*seconds*/ 102);
        assert_eq!(lease_test_unix_seconds(), Some(102));
    })
    .await;
    assert_eq!(lease_test_unix_seconds(), None);
}
