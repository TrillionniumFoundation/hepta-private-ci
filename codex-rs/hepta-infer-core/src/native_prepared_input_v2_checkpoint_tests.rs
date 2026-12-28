use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::*;

#[test]
fn checkpoint_retains_complete_v3_input_authority_loss_and_uncertain_dispatch() {
    let path = path("checkpoint-v3");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native_prepared_v2(
            prepared_request().unwrap(),
            /*maximum_in_flight*/ 1,
            input(),
        )
        .unwrap();
    let (_, token) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    drop(token);
    let dispatching = control.native_record("r1").unwrap().clone();
    control.compact_journal().unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&dispatching));
    assert_eq!(dispatching.prepared_input_v2, Some(input()));
    assert_eq!(
        control.dispatch_native("r1", dispatch()),
        Err(Error::InvalidTransition)
    );
    assert_eq!(
        control.stop_native_before_dispatch("r1", "not a recovered proof".into()),
        Err(Error::InvalidTransition)
    );
    let mut observed = output(NativeRunStatus::Indeterminate, /*tokens*/ None);
    observed.owner_authority = NativeOwnerAuthority::Lost {
        reason: "owner fenced".into(),
    };
    control.settle_native("r1", observed.clone()).unwrap();
    observed.status = NativeRunStatus::Completed;
    observed.boundary_status = NativeBoundaryStatus::Quarantined;
    observed.terminal_observed = true;
    observed.codex_terminal_correlation_digest = Some("d".repeat(/*n*/ 64));
    let expected = control.settle_native("r1", observed.clone()).unwrap();
    control.compact_journal().unwrap();
    drop(control);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&expected));
    assert_eq!(expected.prepared_input_v2, Some(input()));
    assert_eq!(expected.dispatch, dispatching.dispatch);
    assert!(!expected.observation.as_ref().unwrap().succeeded());
    observed.owner_authority = NativeOwnerAuthority::ObservedReady;
    assert_eq!(control.settle_native("r1", observed), Err(Error::Conflict));
}

#[test]
fn content_addressed_checkpoint_keeps_prepared_input_and_ndu_owner_cut() {
    let path = path("prepared-v2-modern-checkpoint");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native_prepared_v2(
            prepared_request().unwrap(),
            /*maximum_in_flight*/ 1,
            input(),
        )
        .unwrap();
    let (dispatching, abort) = control
        .dispatch_native_with_pre_effect_abort("r1", dispatch())
        .unwrap();
    let evidence_json = serde_json::json!({
        "schema": "hepta.native-generation.ndu-final-use.v1",
        "native_request_id": "r1",
        "owner_record_digest": native_ndu_record_digest_v1(&dispatching).unwrap().to_string(),
    })
    .to_string();
    let evidence = control
        .record_native_ndu_final_use("r1", evidence_json)
        .unwrap();
    assert_eq!(control.native_record("r1"), Some(&dispatching));
    let released = control
        .abort_native_before_effect(abort, "no external send".to_string())
        .unwrap();
    control.compact_native_journal().unwrap();
    let original_journal = String::from_utf8(
        control
            .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
            .unwrap(),
    )
    .unwrap();
    drop(control);

    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("r1"), Some(&released));
    assert_eq!(released.prepared_input_v2, Some(input()));
    assert_eq!(
        reopened.native_ndu_final_use("r1").unwrap(),
        Some(&evidence)
    );
    drop(reopened);

    let reference_line = original_journal
        .lines()
        .find(|line| line.starts_with(JOURNAL_PREFIX))
        .unwrap();
    let reference: Event =
        serde_json::from_str(reference_line.strip_prefix(JOURNAL_PREFIX).unwrap()).unwrap();
    let Event::CheckpointReference {
        checkpoint_path, ..
    } = &reference
    else {
        panic!("maintenance must retain its content-addressed checkpoint reference");
    };
    let checkpoint_path = PathBuf::from(checkpoint_path);
    let original_checkpoint = std::fs::read(&checkpoint_path).unwrap();

    for changed_field in ["prepared_payload", "ndu_owner_cut"] {
        let mut checkpoint: serde_json::Value =
            serde_json::from_slice(&original_checkpoint).unwrap();
        if changed_field == "prepared_payload" {
            checkpoint["records"]["r1"]["prepared_input_v2"]["context_query"] =
                serde_json::json!("changed original query");
        } else {
            let removed = checkpoint["records"]["r1"]
                .as_object_mut()
                .unwrap()
                .remove("prepared_input_v2");
            assert!(removed.is_some());
            assert_eq!(
                checkpoint["ndu_final_use"]["r1"]["owner_record"]["prepared_input_v2"],
                serde_json::to_value(input()).unwrap()
            );
        }
        let damaged_checkpoint = serde_json::to_vec(&checkpoint).unwrap();
        assert_ne!(damaged_checkpoint, original_checkpoint);
        let digest = sha256_hex(
            b"hepta.inference-control.checkpoint.v1\0",
            &damaged_checkpoint,
        );
        let damaged_path = checkpoint_path
            .parent()
            .unwrap()
            .join(format!("{digest}.json"));
        write_content_addressed(&damaged_path, &damaged_checkpoint).unwrap();
        let mut replacement = reference.clone();
        let Event::CheckpointReference {
            checkpoint_path,
            checkpoint_digest,
            ..
        } = &mut replacement
        else {
            panic!("same checkpoint event");
        };
        *checkpoint_path = damaged_path.to_str().unwrap().to_string();
        *checkpoint_digest = digest;
        let damaged_journal = original_journal.replace(
            &format!("{reference_line}\n"),
            &format!(
                "{JOURNAL_PREFIX}{}\n",
                serde_json::to_string(&replacement).unwrap()
            ),
        );
        assert_ne!(damaged_journal, original_journal);
        std::fs::write(&path, &damaged_journal).unwrap();
        if changed_field == "prepared_payload" {
            assert!(matches!(
                DurableInferenceControl::open(&path, /*capacity*/ 8),
                Err(Error::Conflict)
            ));
        } else {
            assert!(matches!(
                DurableInferenceControl::open(&path, /*capacity*/ 8),
                Err(Error::CorruptJournal("native NDU checkpoint owner binding"))
            ));
        }
        assert_eq!(std::fs::read_to_string(&path).unwrap(), damaged_journal);
    }
    std::fs::write(&path, &original_journal).unwrap();
    let restored = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(restored.native_record("r1"), Some(&released));
    assert_eq!(
        restored.native_ndu_final_use("r1").unwrap(),
        Some(&evidence)
    );
    drop(restored);
    std::fs::remove_file(&path).unwrap();
    std::fs::remove_dir_all(sibling_directory(&path, "archive")).unwrap();
    std::fs::remove_dir_all(sibling_directory(&path, "checkpoints")).unwrap();
}
