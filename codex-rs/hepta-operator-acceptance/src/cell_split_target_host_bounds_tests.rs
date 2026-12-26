use super::*;
use pretty_assertions::assert_eq;

#[test]
fn exhausted_generation_is_rejected_before_creation_and_after_cold_read() {
    assert!(matches!(
        CellSplitTargetHostHarnessV1::new("split.limit", "host.fixture", u64::MAX, u64::MAX, 1),
        Err(CellSplitTargetHostErrorV1::Invalid(
            "identity/generation/budget"
        ))
    ));
    let harness =
        CellSplitTargetHostHarnessV1::new("split.limit", "host.fixture", 1, 2, 1).expect("harness");
    let directory = crate::test_support::private_tempdir("target-host generation bound");
    let path = directory.path().join("report.json");
    crate::durable::write_private_new(&path, b"").expect("private report");
    harness.persist(&path).expect("persist");
    let mut report = harness.report().clone();
    report.parent_generation = u64::MAX;
    report.child_generation = u64::MAX;
    std::fs::write(&path, serde_json::to_vec(&report).expect("encode")).expect("physical tamper");
    assert!(matches!(
        CellSplitTargetHostHarnessV1::reopen(&path),
        Err(CellSplitTargetHostErrorV1::Invalid("report schema/origin"))
    ));
}

#[test]
fn oversized_report_is_rejected_before_touching_the_existing_private_object() {
    let harness = CellSplitTargetHostHarnessV1::new(
        "x".repeat(crate::durable::MAX_SMALL_FILE_BYTES),
        "host.fixture",
        1,
        2,
        1,
    )
    .expect("harness");
    let directory = crate::test_support::private_tempdir("target-host publication bound");
    let path = directory.path().join("report.json");
    crate::durable::write_private_new(&path, b"original").expect("private report");
    assert!(matches!(
        harness.persist(&path),
        Err(CellSplitTargetHostErrorV1::Invalid(
            "report exceeds read bound"
        ))
    ));
    assert_eq!(std::fs::read(&path).expect("unchanged report"), b"original");
    assert!(
        !path
            .with_extension("tmp")
            .try_exists()
            .expect("temporary state")
    );
}

#[test]
fn oversized_private_input_is_rejected_by_the_durable_reader_before_json_decode() {
    let directory = crate::test_support::private_tempdir("target-host private read bound");
    let path = directory.path().join("report.json");
    let bytes = vec![b' '; crate::durable::MAX_SMALL_FILE_BYTES + 1];
    crate::durable::write_private_new(&path, &bytes).expect("private oversized fixture");
    assert!(matches!(
        CellSplitTargetHostHarnessV1::reopen(&path),
        Err(CellSplitTargetHostErrorV1::Durable(_))
    ));
    assert_eq!(std::fs::read(&path).expect("original input remains"), bytes);
}
