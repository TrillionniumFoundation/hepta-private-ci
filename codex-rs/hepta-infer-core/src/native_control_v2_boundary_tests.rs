use pretty_assertions::assert_eq;

use super::compatibility_tests::owned_bytes;
use super::*;

fn held_run(control: &mut DurableInferenceControl, fixture: &AuthorityFixture) -> NativeRunRecord {
    start_bound(control, fixture, "request-1", "thread-1", "turn-1");
    control
        .settle_native_authorized(
            "request-1",
            &fixture.plan,
            NOW,
            indeterminate_output("thread-1", "turn-1"),
            None,
        )
        .unwrap()
}

fn reconciliation(
    fixture: &AuthorityFixture,
    held: &NativeRunRecord,
    expires_at_unix_ms: u64,
) -> VerifiedReconciliationReceipt {
    let receipt = ReconciliationReceipt {
        schema_version: 1,
        issuer_id: "provider-reconciler".to_string(),
        authority_epoch: 3,
        request_id: "request-1".to_string(),
        principal_id: "principal-1".to_string(),
        execution_binding_digest: fixture.plan.execution_binding_digest().to_string(),
        dispatch_digest: native_dispatch_digest(held.dispatch.as_ref().unwrap()).unwrap(),
        thread_id: "thread-1".to_string(),
        turn_id: "turn-1".to_string(),
        provider_id: "provider-1".to_string(),
        model_digest: fixture.plan.manifest().model_digest.clone(),
        terminal_sequence: 9,
        terminal_status: ReconciledTerminalStatus::Completed,
        output_digest: Some("b".repeat(64)),
        encrypted_output_reference: None,
        observed_output_tokens: Some(17),
        usage_microunits: Some(23),
        issued_at_unix_ms: NOW - 1,
        expires_at_unix_ms,
    };
    let signed = SignedReconciliationReceipt {
        signature: signature(
            "reconciliation-key",
            "provider-reconciler",
            &fixture.reconciliation_key,
            &receipt.signing_bytes().unwrap(),
        ),
        receipt,
    };
    verify_reconciliation_receipt(NOW, &fixture.trust, &fixture.plan, &signed).unwrap()
}

fn retirement(
    fixture: &AuthorityFixture,
    held: &NativeRunRecord,
    expires_at_unix_ms: u64,
) -> VerifiedRetirement {
    let retirement = IndeterminateRetirement {
        schema_version: 1,
        authority_epoch: 3,
        request_id: "request-1".to_string(),
        principal_id: "principal-1".to_string(),
        execution_binding_digest: fixture.plan.execution_binding_digest().to_string(),
        dispatch_digest: native_dispatch_digest(held.dispatch.as_ref().unwrap()).unwrap(),
        record_revision: held.revision,
        reason_code: "provider_unrecoverable".to_string(),
        reason: "provider has no independently recoverable terminal record".to_string(),
        issued_at_unix_ms: NOW - 1,
        expires_at_unix_ms,
    };
    let message = retirement.signing_bytes().unwrap();
    let signed = SignedIndeterminateRetirement {
        retirement,
        approvals: vec![
            signature(
                "operator-key-a",
                "operator-a",
                &fixture.operator_a,
                &message,
            ),
            signature(
                "operator-key-b",
                "operator-b",
                &fixture.operator_b,
                &message,
            ),
        ],
    };
    verify_indeterminate_retirement(NOW, &fixture.trust, &fixture.plan, &signed).unwrap()
}

#[test]
fn reconciliation_rechecks_its_window_without_requiring_a_live_dispatch_lease() {
    for (label, expires, apply_at, accepted) in [
        ("before-issue", NOW + 100, NOW - 2, false),
        ("at-expiry", NOW + 100, NOW + 100, false),
        ("after-expiry", NOW + 100, NOW + 101, false),
        ("dispatch-expired", NOW + 2_000, NOW + 1_001, true),
    ] {
        let paths = TestPaths::new(&format!("receipt-window-{label}"));
        let fixture = authority_fixture("request-1");
        let mut control = DurableInferenceControl::open(&paths.journal, 8).unwrap();
        let held = held_run(&mut control, &fixture);
        let verified = reconciliation(&fixture, &held, expires);
        let before = owned_bytes(&mut control.file).unwrap();
        let result = control.reconcile_native("request-1", &fixture.plan, apply_at, &verified);
        if accepted {
            assert!(fixture.plan.assert_valid_at(apply_at).is_err());
            assert!(verified.assert_valid_at(apply_at).is_ok());
            let released = result.unwrap();
            assert_eq!(released.state, NativeReservationState::Released);
            assert_eq!(released.reconciliation.unwrap().terminal_sequence, 9);
            assert_eq!(
                released.observation.unwrap().output,
                format!("hepta-reconciled-output-v1:{}", "b".repeat(64))
            );
        } else {
            assert!(verified.assert_valid_at(apply_at).is_err());
            assert_eq!(result, Err(Error::InvalidTime));
            assert_eq!(control.native_record("request-1"), Some(&held));
            assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        }
    }
}

#[test]
fn dual_retirement_rechecks_its_window_without_requiring_a_live_dispatch_lease() {
    for (label, expires, apply_at, accepted) in [
        ("before-issue", NOW + 100, NOW - 2, false),
        ("at-expiry", NOW + 100, NOW + 100, false),
        ("after-expiry", NOW + 100, NOW + 101, false),
        ("dispatch-expired", NOW + 2_000, NOW + 1_001, true),
    ] {
        let paths = TestPaths::new(&format!("retirement-window-{label}"));
        let fixture = authority_fixture("request-1");
        let mut control = DurableInferenceControl::open(&paths.journal, 8).unwrap();
        let held = held_run(&mut control, &fixture);
        let verified = retirement(&fixture, &held, expires);
        let before = owned_bytes(&mut control.file).unwrap();
        let result =
            control.retire_native_indeterminate("request-1", &fixture.plan, apply_at, &verified);
        if accepted {
            assert!(fixture.plan.assert_valid_at(apply_at).is_err());
            assert!(verified.assert_valid_at(apply_at).is_ok());
            let released = result.unwrap();
            assert_eq!(released.state, NativeReservationState::Released);
            assert_eq!(
                released.retirement.unwrap().operator_ids,
                ["operator-a".to_string(), "operator-b".to_string()]
            );
        } else {
            assert!(verified.assert_valid_at(apply_at).is_err());
            assert_eq!(result, Err(Error::InvalidTime));
            assert_eq!(control.native_record("request-1"), Some(&held));
            assert_eq!(owned_bytes(&mut control.file).unwrap(), before);
        }
    }
}

#[cfg(unix)]
#[test]
fn checkpoint_reopen_rejects_aliases_permissions_directories_and_oversize() {
    use std::os::unix::fs::PermissionsExt;

    for kind in [
        "symlink",
        "hard-link",
        "permissions",
        "directory",
        "oversize",
    ] {
        let paths = TestPaths::new(&format!("checkpoint-file-{kind}"));
        let mut control = DurableInferenceControl::open(&paths.journal, 8).unwrap();
        control.reserve_native(request("request-1"), 1).unwrap();
        control
            .stop_native_before_dispatch("request-1", "test stop".to_string())
            .unwrap();
        let receipt = control.compact_native_journal().unwrap();
        drop(control);
        let checkpoint = PathBuf::from(format!("{}.checkpoints", paths.journal.display()))
            .join(format!("{}.json", receipt.checkpoint_digest));
        let saved = checkpoint.with_extension("saved");
        match kind {
            "symlink" => {
                fs::rename(&checkpoint, &saved).unwrap();
                std::os::unix::fs::symlink(&saved, &checkpoint).unwrap();
            }
            "hard-link" => fs::hard_link(&checkpoint, &saved).unwrap(),
            "permissions" => {
                fs::set_permissions(&checkpoint, fs::Permissions::from_mode(0o640)).unwrap();
            }
            "directory" => {
                fs::remove_file(&checkpoint).unwrap();
                fs::create_dir(&checkpoint).unwrap();
            }
            "oversize" => {
                OpenOptions::new()
                    .write(true)
                    .open(&checkpoint)
                    .unwrap()
                    .set_len(MAX_CHECKPOINT_BYTES + 1)
                    .unwrap();
            }
            _ => unreachable!(),
        }
        assert!(
            DurableInferenceControl::open(&paths.journal, 8).is_err(),
            "checkpoint accepted {kind}"
        );
    }
}

#[cfg(target_os = "linux")]
#[test]
fn checkpoint_and_existing_archive_reads_reject_fifo_without_waiting_for_a_writer() {
    use std::os::unix::fs::OpenOptionsExt;
    use std::os::unix::fs::PermissionsExt;
    use std::time::Duration;

    type Reader = fn(&Path) -> bool;
    let readers: [(&str, Reader); 2] = [
        ("checkpoint", |path| {
            read_native_private_file(path, MAX_CHECKPOINT_BYTES).is_err()
        }),
        ("existing-archive", |path| {
            write_content_addressed(path, b"archive").is_err()
        }),
    ];
    for (name, read) in readers {
        let paths = TestPaths::new(&format!("native-fifo-{name}"));
        let fifo = paths.directory.join("private.fifo");
        assert!(
            std::process::Command::new("mkfifo")
                .arg(&fifo)
                .status()
                .unwrap()
                .success()
        );
        fs::set_permissions(&fifo, fs::Permissions::from_mode(0o600)).unwrap();
        let reader_path = fifo.clone();
        let (sender, receiver) = std::sync::mpsc::channel();
        let reader = std::thread::spawn(move || {
            let _ = sender.send(read(&reader_path));
        });
        let observed = receiver.recv_timeout(Duration::from_secs(5));
        if observed.is_err() {
            // Release a regressed blocking open/read before reporting the
            // original timeout. Closing the writer permits EOF on a FIFO read.
            let rescue = OpenOptions::new()
                .read(true)
                .write(true)
                .custom_flags(libc::O_NONBLOCK)
                .open(&fifo)
                .unwrap();
            drop(rescue);
            if receiver.recv_timeout(Duration::from_secs(5)).is_ok() {
                reader.join().unwrap();
            }
            panic!("{name} waited for a FIFO writer");
        }
        reader.join().unwrap();
        assert!(observed.unwrap(), "{name} accepted a FIFO");
    }
}

#[test]
fn bound_rejection_keeps_every_observation_port_closed_until_dual_retirement() {
    let paths = TestPaths::new("bound-rejection-original-compatibility");
    let fixture = authority_fixture("request-1");
    let mut control = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("request-1"), /*maximum_in_flight*/ 1)
        .unwrap();
    control
        .bind_native_execution("request-1", &fixture.plan, NOW)
        .unwrap();
    control
        .dispatch_native_authorized("request-1", dispatch("thread-1"), &fixture.plan, NOW)
        .unwrap();
    let rejection = NativeDispatchRejection {
        status: NativeDispatchRejectionStatus::Rejected,
        reason: "provider acceptance remains unknown".to_string(),
        response_digest: "9".repeat(/*n*/ 64),
        retry_safe_before_admission: false,
    };
    let held = control
        .reject_native_before_start("request-1", rejection.clone())
        .unwrap();
    assert_eq!(held.state, NativeReservationState::Indeterminate);
    let before = owned_bytes(&mut control.file).unwrap();
    let liability = control.native.required_headroom_bytes().unwrap();
    assert_eq!(
        control.settle_native("request-1", terminal_output("thread-1", "turn-1", "")),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        control.settle_native_authorized(
            "request-1",
            &fixture.plan,
            NOW,
            terminal_output("thread-1", "turn-1", "must not enter the journal"),
            /*protected_output*/ None,
        ),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        control.commit_native(
            "request-1",
            Event::Observe {
                request_id: "request-1".to_string(),
                output: terminal_output("thread-1", "turn-1", ""),
                protected_output: None,
            },
        ),
        Err(Error::InvalidTransition)
    );
    let signed_terminal = reconciliation(&fixture, &held, NOW + 100);
    assert_eq!(
        control.reconcile_native("request-1", &fixture.plan, NOW, &signed_terminal),
        Err(Error::InvalidTransition)
    );
    assert_eq!(control.native_record("request-1"), Some(&held));
    assert_eq!(control.native.required_headroom_bytes().unwrap(), liability);
    assert_eq!(owned_bytes(&mut control.file).unwrap(), before);

    let verified = retirement(&fixture, &held, NOW + 100);
    let released = control
        .retire_native_indeterminate("request-1", &fixture.plan, NOW, &verified)
        .unwrap();
    assert_eq!(released.state, NativeReservationState::Released);
    assert_eq!(released.dispatch_rejection, Some(rejection));
    assert!(released.observation.is_none());
    assert!(released.protected_output.is_none());
    assert!(released.reconciliation.is_none());
    assert!(released.retirement.is_some());
    assert_eq!(control.native.required_headroom_bytes().unwrap(), 0);
    control.compact_native_journal().unwrap();
    drop(control);
    let reopened = DurableInferenceControl::open(&paths.journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("request-1"), Some(&released));
    assert_eq!(reopened.native.required_headroom_bytes().unwrap(), 0);
}
