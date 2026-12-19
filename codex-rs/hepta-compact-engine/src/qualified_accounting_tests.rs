use super::*;

fn maximum_report() -> CompactionLossReportV2 {
    CompactionLossReportV2 {
        source_current_heads: u64::MAX,
        live_source_heads: u64::MAX,
        retained_records: u64::MAX,
        omitted_live_records: 0,
        deleted_records: 0,
        protected_live_records: u64::MAX,
        protected_retained_records: u64::MAX,
        protected_deleted_records: 0,
        loss_report_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn rehashed_v2_source_count_overflow_is_rejected() {
    let mut report = maximum_report();
    report.source_current_heads = 0;
    report.deleted_records = 1;
    report.protected_live_records = 0;
    report.protected_retained_records = 0;
    report.loss_report_digest = report.compute_digest();
    assert_eq!(
        report.validate(),
        Err(QualifiedCompactionError::InvalidLossAccounting)
    );
}

#[test]
fn rehashed_v2_retained_count_overflow_is_rejected() {
    let mut report = maximum_report();
    report.source_current_heads = 0;
    report.live_source_heads = 0;
    report.omitted_live_records = 1;
    report.protected_live_records = 0;
    report.protected_retained_records = 0;
    report.loss_report_digest = report.compute_digest();
    assert_eq!(
        report.validate(),
        Err(QualifiedCompactionError::InvalidLossAccounting)
    );
}

#[test]
fn rehashed_v2_protected_count_overflow_is_rejected() {
    let mut report = maximum_report();
    report.protected_deleted_records = 1;
    report.loss_report_digest = report.compute_digest();
    assert_eq!(
        report.validate(),
        Err(QualifiedCompactionError::ProtectedReferenceLost)
    );
}

#[test]
fn v2_maximum_valid_accounting_preserves_the_legacy_digest() {
    // These SHA-256 vectors were encoded independently from the legacy domain
    // and its eight u64 big-endian counters. No valid bytes change in this fix.
    for (deleted, expected_digest) in [
        (
            0,
            "f5365f0ed2d41dd11fe422c4d0e546918994e36f9752a515db20a81bebfebd74",
        ),
        (
            1,
            "7ee117b6bbb1a4023d94f9ffbe5206635bd03e123977f0e45f2f2ba422fc9392",
        ),
    ] {
        let mut report = maximum_report();
        report.live_source_heads -= deleted;
        report.retained_records -= deleted;
        report.protected_live_records -= deleted;
        report.protected_retained_records -= deleted;
        report.deleted_records = deleted;
        report.protected_deleted_records = deleted;
        report.loss_report_digest = report.compute_digest();
        assert_eq!(report.loss_report_digest.to_string(), expected_digest);
        assert_eq!(report.validate(), Ok(()));
    }
}
