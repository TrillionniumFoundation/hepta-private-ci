use super::*;
use crate::*;
use pretty_assertions::assert_eq;
#[path = "cell_head_dual_update_test_support.rs"]
mod numerical;
use numerical::TestResult;

#[test]
fn dual_rows_actual_highdim_owner_payloads_roundtrip_and_refuse_old_domain() -> TestResult {
    for width in [1024, 4096] {
        let f = numerical::fixture(
            width,
            /*actions*/ 6,
            /*rows*/ 2,
            numerical::Prior::Zero,
        )?;
        let learner = f.learner()?;
        let view = learner.source_rows_view()?;
        assert_eq!(view.rows().len(), 4);
        assert!(view.rows().iter().all(|r| r.features_q24().len() == width));
        let bytes = view.to_payload_bytes(/*maximum_bytes*/ 1_048_576)?;
        let mut documents = view.to_memory_shards(/*maximum_payload_bytes*/ 1_048_576)?;
        assert!(documents.iter().all(|d| d.len() <= 65_536));
        documents.reverse();
        let refs: Vec<_> = documents.iter().map(String::as_str).collect();
        let decoded = DecodedCellHeadDualSourceRowsV1::from_memory_shards(
            &refs, /*maximum_payload_bytes*/ 1_048_576,
        )?;
        assert_eq!(decoded.payload_digest(), Digest32::of_bytes(&bytes));
        assert_eq!(decoded.rows(), view.rows());
        decoded.require_actual_rows(&view, &view.row_bindings())?;
        assert!(
            DecodedCellHeadSourceRowsV1::from_memory_shards(
                &refs, /*maximum_payload_bytes*/ 1_048_576
            )
            .is_err()
        );
    }
    Ok(())
}
#[test]
fn dual_rows_complete_plausible_relabeling_still_fails_actual_row_equality() -> TestResult {
    let f = numerical::fixture(
        /*width*/ 1024,
        /*actions*/ 6,
        /*rows*/ 2,
        numerical::Prior::Zero,
    )?;
    let learner = f.learner()?;
    let actual = learner.source_rows_view()?;
    let mut altered = actual.clone();
    let target = &mut altered.payload.rows[0].row.targets_q24;
    let old = target
        .iter()
        .position(|v| *v == 1 << 24)
        .ok_or("no original label")?;
    target[old] = 0;
    target[(old + 1) % 6] = 1 << 24;
    let documents = altered.to_memory_shards(/*maximum_payload_bytes*/ 1_048_576)?;
    let refs: Vec<_> = documents.iter().map(String::as_str).collect();
    let decoded = DecodedCellHeadDualSourceRowsV1::from_memory_shards(
        &refs, /*maximum_payload_bytes*/ 1_048_576,
    )?;
    assert_eq!(
        decoded.require_actual_rows(&actual, &actual.row_bindings()),
        Err(E::ContextMismatch)
    );
    assert!(learner.attempt_receipt().is_none());
    Ok(())
}
#[test]
fn dual_rows_selection_and_transport_require_exact_cover_and_complete_shards() -> TestResult {
    let f = numerical::fixture(
        /*width*/ 4096,
        /*actions*/ 6,
        /*rows*/ 2,
        numerical::Prior::Zero,
    )?;
    let learner = f.learner()?;
    let actual = learner.source_rows_view()?;
    let rows = actual.row_bindings();
    let selected = actual.select(&rows[..2])?;
    assert_eq!(selected.rows().len(), 2);
    let mut duplicate = rows.clone();
    duplicate.push(rows[0].clone());
    assert!(actual.select(&duplicate).is_err());
    let documents = actual.to_memory_shards(/*maximum_payload_bytes*/ 1_048_576)?;
    assert!(documents.len() > 1);
    let mut refs: Vec<_> = documents.iter().map(String::as_str).collect();
    refs.pop();
    assert!(
        DecodedCellHeadDualSourceRowsV1::from_memory_shards(
            &refs, /*maximum_payload_bytes*/ 1_048_576
        )
        .is_err()
    );
    let mut refs: Vec<_> = documents.iter().map(String::as_str).collect();
    refs[0] = refs[1];
    assert!(
        DecodedCellHeadDualSourceRowsV1::from_memory_shards(
            &refs, /*maximum_payload_bytes*/ 1_048_576
        )
        .is_err()
    );
    assert_eq!(
        actual.to_payload_bytes(/*maximum_bytes*/ 1_048_577),
        Err(E::CapacityExceeded)
    );
    Ok(())
}
