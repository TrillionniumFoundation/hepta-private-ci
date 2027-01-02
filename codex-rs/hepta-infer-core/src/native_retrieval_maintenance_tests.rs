use super::*;
use pretty_assertions::assert_eq;

#[test]
fn native_only_archive_refuses_retrieval_before_creating_any_artifact() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let token = fresh(&mut owner, "request.archive");
    let intent = token.intent().clone();
    let bytes = fs::read(fixture.journal()).unwrap();
    let entries = || {
        let mut names: Vec<_> = fs::read_dir(&fixture.0)
            .unwrap()
            .map(|entry| entry.unwrap().file_name())
            .collect();
        names.sort();
        names
    };
    let before = entries();
    assert!(matches!(
        owner.compact_native_journal(),
        Err(Error::InvalidTransition)
    ));
    assert_eq!(entries(), before);
    assert_eq!(fs::read(fixture.journal()).unwrap(), bytes);
    assert_eq!(
        owner.consume_native_retrieval_attempt_v1(token, intent.request(), intent.operation_id()),
        Ok(intent.clone()),
    );
}

#[test]
fn compaction_retains_pending_retrieval_suffix_budget_and_live_incarnation() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let padding = "\n".repeat(4096);
    owner.append(&padding).unwrap();
    let warm = fresh(&mut owner, "request.warm");
    let cold = fresh(&mut owner, "request.cold");
    let warm_intent = warm.intent().clone();
    let cold_intent = cold.intent().clone();
    let native = owner.native.records.clone();
    let before = fs::read(fixture.journal()).unwrap();
    let suffix = before[padding.len()..].to_vec();
    let reserved = owner.journal_capacity_status().reserved_headroom_bytes;

    let compacted = owner.compact_journal().unwrap();
    let after = fs::read(fixture.journal()).unwrap();
    assert!(compacted.after_bytes < compacted.before_bytes);
    assert!(after.ends_with(&suffix));
    assert_eq!(compacted.reserved_headroom_bytes, reserved);
    assert_eq!(owner.native.records, native);
    assert_eq!(
        owner.consume_native_retrieval_attempt_v1(
            warm,
            warm_intent.request(),
            warm_intent.operation_id(),
        ),
        Ok(warm_intent.clone()),
    );
    drop(owner);

    let mut reopened = fixture.open();
    assert_eq!(reopened.native.records, native);
    assert_eq!(
        reopened.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    assert_eq!(existing(&mut reopened, "request.warm"), warm_intent);
    assert_eq!(existing(&mut reopened, "request.cold"), cold_intent.clone());
    assert_eq!(
        reopened.consume_native_retrieval_attempt_v1(
            cold,
            cold_intent.request(),
            cold_intent.operation_id(),
        ),
        Err(Error::Conflict),
    );
    assert_eq!(fs::read(fixture.journal()).unwrap(), after);
}
