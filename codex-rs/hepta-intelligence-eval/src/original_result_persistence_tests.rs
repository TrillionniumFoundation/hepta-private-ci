use super::fixture::*;
use super::*;
use pretty_assertions::assert_eq;

use std::fs;

fn pending_after_exit(name: &str, mode: &str, exit: i32, releases: usize) {
    let case = Case::new(name);
    finish(&case, mode, spawn(&case, mode), exit);
    let mut cold = Session::recover(&case, None, /*generation*/ 1);
    let pending = cold
        .evaluate()
        .expect_err("consumed incomplete original stays pending");
    assert!(matches!(
        pending,
        crate::ProductRecoverableEvaluationErrorV1::Original(
            crate::ProductOriginalResultErrorV1::Pending
        )
    ));
    assert_eq!(cold.runner.holdout_anchor().record_count, 1);
    assert_eq!(case.entries("release"), releases);
    write_retained(
        &case.file("recovery-refusal.txt"),
        format!("{pending:?}\n").as_bytes(),
    );
}

#[test]
fn r03_consumed_before_claim_actual_process_exit() {
    pending_after_exit(
        "r03-consumed",
        "consume-exit",
        /*exit*/ 73,
        /*releases*/ 0,
    );
}
#[test]
fn r04_claim_synced_before_response_actual_process_exit() {
    pending_after_exit(
        "r04-claimed",
        "claim-exit",
        /*exit*/ 74,
        /*releases*/ 0,
    );
}
#[test]
fn r05_actual_provider_entry_then_process_exit() {
    pending_after_exit(
        "r05-provider-crash",
        "provider-crash",
        /*exit*/ 75,
        /*releases*/ 1,
    );
}

#[test]
fn r06_complete_result_lost_ack_and_injected_sync_return_error() {
    let case = Case::new("r06-result-exit");
    finish(
        &case,
        "result-exit",
        spawn(&case, "result-exit"),
        /*expected*/ 76,
    );
    let before = fs::read(case.file("original.bin")).expect("original complete bytes");
    let mut cold = Session::recover(&case, None, /*generation*/ 1);
    let result = cold
        .evaluate()
        .expect("completed original survives lost response");
    assert_eq!(
        fs::read(case.file("original.bin")).expect("same bytes"),
        before
    );
    assert_eq!(
        result.disposition,
        crate::ProductOriginalResultDispositionV1::Recovered
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (0, 0));
    write_retained(
        &case.file("recovered-storage-boundary.txt"),
        format!("{result:?}\n").as_bytes(),
    );

    let fault = Case::new("r06-injected-sync-return");
    let mut session = Session::fresh(&fault, Mode::Forbidden);
    let receipt = session
        .runner
        .holdout
        .consume(&session.plan.frozen_plan)
        .expect("actual consumption");
    session
        .original
        .claim(&receipt, session.runner.holdout.anchor())
        .expect("actual claim sync");
    let minimum = session.original.anchor().expect("claim anchor");
    crate::original_result_file::controls::write_full_result_then_inject_sync_error(
        &mut session.original,
        session.provider.inputs.as_ref().expect("fixture data"),
    );
    assert!(matches!(
        session.original.read_original(),
        Err(crate::ProductOriginalResultErrorV1::Poisoned)
    ));
    let complete = fs::read(fault.file("original.bin")).expect("actual written complete bytes");
    write_retained(&fault.file("injected-outcome.txt"),
        b"Complete frame was actually written. An IO sync-return error was injected into the production completion/poison path. No physical fsync failure or power loss is claimed.\n");
    drop(session);
    let mut recovered = Session::recover(&fault, Some(minimum), /*generation*/ 1);
    let result = recovered
        .evaluate()
        .expect("cold recovery performs real sync_all");
    assert_eq!(
        fs::read(fault.file("original.bin")).expect("unmodified original bytes"),
        complete
    );
    assert_eq!(
        (fault.entries("manifest"), fault.entries("release")),
        (0, 0)
    );
    write_retained(
        &fault.file("cold-real-resync-result.txt"),
        format!("{result:?}\n").as_bytes(),
    );
}

#[test]
fn r09_bounded_corruption_and_rollback_preserve_bytes() {
    let case = Case::new("r09-mutants");
    let mut session = Session::fresh(&case, Mode::Return);
    session.evaluate().expect("source original");
    let minimum = session.original.anchor().expect("complete witness");
    let binding = session.provider.binding.clone();
    let bytes = fs::read(case.file("original.bin")).expect("real retained original");
    let claim_end = crate::original_result_frames::HEADER + 5 + 112 + 32;
    let mut body_changed = bytes.clone();
    let offset = body_changed.len() - 33;
    body_changed[offset] ^= 1;
    let mut duplicate_result = bytes.clone();
    duplicate_result.extend_from_slice(&bytes[claim_end..]);
    let mut duplicate_claim = bytes[..claim_end].to_vec();
    duplicate_claim.extend_from_slice(&bytes[crate::original_result_frames::HEADER..claim_end]);
    let mut unknown = bytes.clone();
    unknown.extend_from_slice(&[3, 0, 0, 0, 1, 0]);
    unknown.extend_from_slice(&[0; 32]);
    let mut huge = bytes[..claim_end].to_vec();
    huge.push(2);
    huge.extend_from_slice(&u32::MAX.to_be_bytes());
    let cases = [
        (
            "truncated-header",
            bytes[..7].to_vec(),
            None,
            binding.clone(),
        ),
        (
            "truncated-result",
            bytes[..bytes.len() - 1].to_vec(),
            None,
            binding.clone(),
        ),
        ("changed-body", body_changed, None, binding.clone()),
        ("duplicate-result", duplicate_result, None, binding.clone()),
        ("duplicate-claim", duplicate_claim, None, binding.clone()),
        ("unknown-frame", unknown, None, binding.clone()),
        ("huge-declared-length", huge, None, binding.clone()),
        (
            "removed-complete-result",
            bytes[..claim_end].to_vec(),
            Some(minimum),
            binding.clone(),
        ),
        (
            "wrong-minimum",
            bytes.clone(),
            Some(crate::ProductOriginalResultAnchorV1 {
                request_digest: digest("wrong-minimum"),
                ..minimum
            }),
            binding.clone(),
        ),
        (
            "wrong-request",
            bytes.clone(),
            None,
            crate::ProductOriginalResultBindingV1::new(
                binding.namespace(),
                digest("wrong-request"),
            )
            .expect("different request"),
        ),
    ];
    for (name, mutant, anchor, expected_binding) in cases {
        let path = case.file(&format!("{name}.bin"));
        write_retained(&path, &mutant);
        let error = match Original::recover(existing_file(&path), expected_binding, anchor) {
            Ok(_) => panic!("mutant unexpectedly accepted: {name}"),
            Err(error) => error,
        };
        assert_eq!(fs::read(&path).expect("retained mutant"), mutant);
        write_retained(
            &case.file(&format!("{name}-refusal.txt")),
            format!("{error:?}\n").as_bytes(),
        );
    }
    assert_eq!(
        fs::read(case.file("original.bin")).expect("untouched original"),
        bytes
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
}

#[test]
fn r11_real_process_lock_contention_and_empty_replacement() {
    let case = Case::new("r11-contention");
    let winner = spawn(&case, "held-provider");
    wait_for(&case.file("provider-entered"));
    let loser = crate::LockedFileFinalHoldoutCasStoreV1::recover(
        existing_file(&case.file("holdout.bin")),
        case.risk().binding(),
        None,
    );
    assert!(matches!(loser, Err(crate::LockedFileCasErrorV1::Busy)));
    write_retained(
        &case.file("contender-refusal.txt"),
        format!(
            "contender_pid={}\nActual competing locked-file holdout open returned Busy.\n",
            std::process::id()
        )
        .as_bytes(),
    );
    write_retained(
        &case.file("release-provider"),
        b"bounded parent barrier released\n",
    );
    finish(&case, "held-provider", winner, /*expected*/ 0);
    let mut cold = Session::recover(&case, None, /*generation*/ 1);
    let mut replacement = Original::create(
        new_file(&case.file("empty-replacement.bin")),
        cold.provider.binding.clone(),
    )
    .expect("new empty matching result file");
    let refused = cold
        .runner
        .evaluate_temporal_comparison_recoverable_v1(
            &cold.plan,
            &cold.fixture.candidate_plan,
            &cold.fixture.baseline_plan,
            &cold.policy,
            &mut replacement,
            &mut cold.provider,
        )
        .expect_err("old consume cannot become fresh");
    assert!(matches!(
        refused,
        crate::ProductRecoverableEvaluationErrorV1::Original(
            crate::ProductOriginalResultErrorV1::Pending
        )
    ));
    let recovered = cold.evaluate().expect("original recovery after contention");
    assert_eq!(
        recovered.disposition,
        crate::ProductOriginalResultDispositionV1::Recovered
    );
    assert_eq!(cold.runner.holdout_anchor().record_count, 1);
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
    write_retained(
        &case.file("post-contention-recovery.txt"),
        format!("{refused:?}\n{recovered:?}\n").as_bytes(),
    );
}

#[test]
fn r15_separate_original_read_and_comparison_processes() {
    let case = Case::new("r15-cost-scopes");
    let mut session = Session::fresh(&case, Mode::Return);
    let original = session.evaluate().expect("initial original");
    let expected = format!("{:?}\n", original.original);
    drop(session);
    finish(
        &case,
        "raw-read",
        spawn(&case, "raw-read"),
        /*expected*/ 0,
    );
    finish(
        &case,
        "recompute",
        spawn(&case, "recompute"),
        /*expected*/ 0,
    );
    assert_eq!(
        fs::read_to_string(case.file("raw-read-identity.txt")).expect("read identity"),
        expected
    );
    assert_eq!(
        fs::read_to_string(case.file("recompute-identity.txt")).expect("recomputed identity"),
        expected
    );
    assert_eq!((case.entries("manifest"), case.entries("release")), (1, 1));
    if std::env::var_os("HEPTA_RECOVERY_CHILD_COLLECTOR").is_some() {
        assert!(case.file("raw-read-owned-process.json").is_file());
        assert!(case.file("recompute-owned-process.json").is_file());
    }
    write_retained(&case.file("cost-scope.txt"),
        b"Separate whole owned invocations: raw-read includes startup/load/verification/decode; recompute includes startup/load/decode and actual same-input nuisance fitting/comparison. No subtraction, independent-unit split, native-inference cost or release authority is claimed.\n");
}
