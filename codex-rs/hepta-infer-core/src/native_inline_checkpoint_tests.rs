use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::*;

// Inspect the owned descriptor so Windows byte-range locking does not require
// a separately opened read handle. Restore the actual cursor before returning.
fn held_journal_bytes(control: &DurableInferenceControl) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;
    let mut file = &control.file;
    let position = file.stream_position()?;
    file.rewind()?;
    let mut bytes = Vec::new();
    let read = file.read_to_end(&mut bytes);
    let restored = file.seek(SeekFrom::Start(position));
    read?;
    restored?;
    Ok(bytes)
}

// This serializer is the original two-field inline wire shape. It is used only
// to supply historical input to the real current reader; current maintenance
// continues to write its original content-addressed checkpoint format.
fn inline_checkpoint_bytes(control: &DurableInferenceControl) -> String {
    #[derive(Serialize)]
    struct NativeCheckpointRef<'a> {
        maximum_in_flight: usize,
        record: &'a NativeRunRecord,
    }

    let mut image = format!(
        "{}{}\n",
        crate::durable_control::checkpoint_frame::HEADER,
        control.native.records.len()
    );
    let maximum_in_flight = control.native.maximum_in_flight.unwrap();
    for record in control.native.records.values() {
        let checkpoint = NativeCheckpointRef {
            maximum_in_flight,
            record,
        };
        image.push_str(CHECKPOINT_PREFIX);
        image.push_str(&serde_json::to_string(&checkpoint).unwrap());
        image.push('\n');
    }
    image.push_str(crate::durable_control::checkpoint_frame::END);
    image.push('\n');
    image
}

#[test]
fn checkpoint_v3_rejects_changed_snapshot_and_wrong_version_without_repair() {
    let path = path("checkpoint-v3-corruption");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native_prepared_v2(
            prepared_request().unwrap(),
            /*maximum_in_flight*/ 1,
            input(),
        )
        .unwrap();
    let inline_image = inline_checkpoint_bytes(&control);
    drop(control);
    std::fs::write(&path, inline_image).unwrap();
    let original = std::fs::read_to_string(&path).unwrap();
    for damaged in [
        original.replace("original query", "different query"),
        original.replace("\"authority_epoch\":9", "\"authority_epoch\":10"),
        original.replace(CHECKPOINT_PREFIX, LEGACY_CHECKPOINT_PREFIX),
    ] {
        assert_ne!(damaged, original);
        std::fs::write(&path, &damaged).unwrap();
        assert!(DurableInferenceControl::open(&path, /*capacity*/ 8).is_err());
        assert_eq!(std::fs::read_to_string(&path).unwrap(), damaged);
    }
    std::fs::write(&path, &original).unwrap();
    let restored = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        restored.native_record("r1").unwrap().prepared_input_v2,
        Some(input())
    );
}

#[test]
fn legacy_checkpoint_without_prepared_input_remains_digest_only() {
    let path = path("checkpoint-v1-digest-only");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let expected = control
        .reserve_native(prepared_request().unwrap(), /*maximum_in_flight*/ 1)
        .unwrap();
    let inline_image = inline_checkpoint_bytes(&control);
    drop(control);
    std::fs::write(&path, inline_image).unwrap();
    let image = std::fs::read_to_string(&path).unwrap();
    let legacy = image.replace(CHECKPOINT_PREFIX, LEGACY_CHECKPOINT_PREFIX);
    std::fs::write(&path, &legacy).unwrap();
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native_record("r1"), Some(&expected));
    let bytes = held_journal_bytes(&control).unwrap();
    assert_eq!(
        control
            .reserve_native_prepared_v2(
                prepared_request().unwrap(),
                /*maximum_in_flight*/ 1,
                input()
            )
            .unwrap(),
        expected
    );
    assert!(
        control
            .native_record("r1")
            .unwrap()
            .prepared_input_v2
            .is_none()
    );
    assert_eq!(held_journal_bytes(&control).unwrap(), bytes);
}

#[test]
fn original_inline_images_migrate_through_current_checkpoint_writer() {
    for prepared in [None, Some(input())] {
        let path = path("inline-current-migration");
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        let expected = match prepared {
            Some(prepared) => control
                .reserve_native_prepared_v2(
                    prepared_request().unwrap(),
                    /*maximum_in_flight*/ 1,
                    prepared,
                )
                .unwrap(),
            None => control
                .reserve_native(prepared_request().unwrap(), /*maximum_in_flight*/ 1)
                .unwrap(),
        };
        let original = inline_checkpoint_bytes(&control);
        drop(control);
        std::fs::write(&path, &original).unwrap();

        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert_eq!(control.native_record("r1"), Some(&expected));
        let reserved = control.native.required_headroom_bytes().unwrap();
        control.compact_journal().unwrap();
        assert_eq!(control.native_record("r1"), Some(&expected));
        assert_eq!(control.native.required_headroom_bytes().unwrap(), reserved);
        let modern = String::from_utf8(held_journal_bytes(&control).unwrap()).unwrap();
        assert!(modern.starts_with(crate::durable_control::checkpoint_frame::NATIVE_HEADER));
        assert!(modern.contains("\"CheckpointReference\""));
        assert!(!modern.contains(CHECKPOINT_PREFIX));
        assert!(!modern.contains(LEGACY_CHECKPOINT_PREFIX));
        drop(control);

        let restored = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert_eq!(restored.native_record("r1"), Some(&expected));
        assert_eq!(restored.native.required_headroom_bytes().unwrap(), reserved);
        drop(restored);
        std::fs::remove_file(&path).unwrap();
        std::fs::remove_dir_all(sibling_directory(&path, "archive")).unwrap();
        std::fs::remove_dir_all(sibling_directory(&path, "checkpoints")).unwrap();
    }
}

#[test]
fn inline_checkpoint_import_requires_the_complete_counted_frame() {
    let path = path("inline-frame-integrity");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native_prepared_v2(
            prepared_request().unwrap(),
            /*maximum_in_flight*/ 1,
            input(),
        )
        .unwrap();
    let original = inline_checkpoint_bytes(&control);
    drop(control);
    let native_line = original
        .lines()
        .find(|line| line.starts_with(CHECKPOINT_PREFIX))
        .unwrap();
    let header = crate::durable_control::checkpoint_frame::HEADER;
    let end = crate::durable_control::checkpoint_frame::END;
    for damaged in [
        format!("{native_line}\n"),
        original.replacen(
            &format!("{header}1\n"),
            &format!("{header}0\n"),
            /*count*/ 1,
        ),
        original.replace(&format!("{end}\n"), ""),
        format!("{header}2\n{native_line}\n{native_line}\n{end}\n"),
        original.replace("\"maximum_in_flight\":1", "\"maximum_in_flight\":0"),
    ] {
        assert_ne!(damaged, original);
        std::fs::write(&path, &damaged).unwrap();
        assert!(DurableInferenceControl::open(&path, /*capacity*/ 8).is_err());
        assert_eq!(std::fs::read_to_string(&path).unwrap(), damaged);
    }
    std::fs::write(&path, &original).unwrap();
    let restored = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        restored.native_record("r1").unwrap().prepared_input_v2,
        Some(input())
    );
    drop(restored);
    std::fs::remove_file(path).unwrap();
}

#[test]
fn mixed_inline_checkpoint_preserves_all_families_through_current_compaction() {
    use crate::durable_control::InferenceRequest;
    use crate::durable_control::generation::GenerationBindingV1;
    use codex_hepta_types::Digest32;

    let path = path("inline-mixed-current-migration");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .submit(
            /*now_ms*/ 10,
            InferenceRequest {
                request_id: "inline-ordinary".into(),
                principal_id: "inline-principal".into(),
                model_digest: Digest32::of_bytes(b"ordinary-model").to_string(),
                payload_digest: Digest32::of_bytes(b"ordinary-payload").to_string(),
                maximum_tokens: 32,
                deadline_ms: 100,
                semantic_digest: Digest32::of_bytes(b"ordinary-task").to_string(),
            },
        )
        .unwrap();
    let payload = b"retained opaque payload";
    let binding = GenerationBindingV1 {
        request_id: "inline-generation".into(),
        principal_id: "inline-principal".into(),
        worker_generation: 1,
        manifest_digest: *Digest32::of_bytes(b"generation-manifest").as_array(),
        request_digest: *Digest32::of_bytes(b"generation-request").as_array(),
        predecessor_digest: *Digest32::of_bytes(b"generation-predecessor").as_array(),
        payload_digest: *Digest32::of_bytes(payload).as_array(),
        payload_bytes: u32::try_from(payload.len()).unwrap(),
        result_limit_bytes: 128,
        deadline_micros: 100,
    };
    let (_, token) = control
        .admit_generation(/*now_micros*/ 10, binding, payload)
        .unwrap();
    assert!(token.is_some());
    drop(token);
    control
        .reserve_native_prepared_v2(
            prepared_request().unwrap(),
            /*maximum_in_flight*/ 1,
            input(),
        )
        .unwrap();
    let expected = (
        control.records.clone(),
        control.generation.records.clone(),
        control.native.records.clone(),
        control.journal_capacity_status().reserved_headroom_bytes,
    );
    let non_native_image = crate::durable_control::generation_maintenance::checkpoint_state_image(
        &control.records,
        &control.generation,
        &control.local_candidate,
    )
    .unwrap();
    let header_end = non_native_image
        .iter()
        .position(|byte| *byte == b'\n')
        .unwrap();
    let non_native_lines = &non_native_image[header_end + 1..];
    let native_image = inline_checkpoint_bytes(&control);
    let native_header_end = native_image.find('\n').unwrap();
    let count =
        control.records.len() + control.generation.records.len() + control.native.records.len();
    let mut mixed = format!(
        "{}{count}\n",
        crate::durable_control::checkpoint_frame::HEADER
    )
    .into_bytes();
    mixed.extend_from_slice(non_native_lines);
    mixed.extend_from_slice(native_image[native_header_end + 1..].as_bytes());
    drop(control);
    std::fs::write(&path, &mixed).unwrap();

    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        (
            control.records.clone(),
            control.generation.records.clone(),
            control.native.records.clone(),
            control.journal_capacity_status().reserved_headroom_bytes,
        ),
        expected
    );
    assert_eq!(held_journal_bytes(&control).unwrap(), mixed);
    let receipt = control.compact_journal().unwrap();
    assert_eq!(
        (
            receipt.legacy_records,
            receipt.generation_records,
            receipt.native_records
        ),
        (1, 1, 1)
    );
    assert_eq!(
        (
            control.records.clone(),
            control.generation.records.clone(),
            control.native.records.clone(),
            control.journal_capacity_status().reserved_headroom_bytes,
        ),
        expected
    );
    let modern = held_journal_bytes(&control).unwrap();
    let modern_header = format!(
        "{}{}\n",
        crate::durable_control::checkpoint_frame::NATIVE_HEADER,
        control.records.len() + control.generation.records.len()
    );
    assert!(modern.starts_with(modern_header.as_bytes()));
    let retained_non_native = modern
        .split_inclusive(|byte| *byte == b'\n')
        .filter(|line| {
            line.starts_with(crate::durable_control::LEGACY_CHECKPOINT_PREFIX.as_bytes())
                || line
                    .starts_with(crate::durable_control::generation::CHECKPOINT_PREFIX.as_bytes())
        })
        .flatten()
        .copied()
        .collect::<Vec<_>>();
    assert_eq!(retained_non_native.as_slice(), non_native_lines);
    assert!(!String::from_utf8_lossy(&modern).contains(CHECKPOINT_PREFIX));
    assert!(!String::from_utf8_lossy(&modern).contains(LEGACY_CHECKPOINT_PREFIX));
    drop(control);
    let restored = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(
        (
            restored.records.clone(),
            restored.generation.records.clone(),
            restored.native.records.clone(),
            restored.journal_capacity_status().reserved_headroom_bytes,
        ),
        expected
    );
    assert_eq!(held_journal_bytes(&restored).unwrap(), modern);
    drop(restored);
    std::fs::remove_file(&path).unwrap();
    std::fs::remove_dir_all(sibling_directory(&path, "archive")).unwrap();
    std::fs::remove_dir_all(sibling_directory(&path, "checkpoints")).unwrap();
}

#[test]
fn modern_reference_and_inline_identity_cannot_mix_in_either_order() {
    let path = path("inline-modern-lineage-rejection");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    let expected = control
        .reserve_native_prepared_v2(
            prepared_request().unwrap(),
            /*maximum_in_flight*/ 1,
            input(),
        )
        .unwrap();
    let inline = inline_checkpoint_bytes(&control);
    let native_line = inline
        .lines()
        .find(|line| line.starts_with(CHECKPOINT_PREFIX))
        .unwrap();
    control.compact_journal().unwrap();
    let modern = String::from_utf8(held_journal_bytes(&control).unwrap()).unwrap();
    let reference = modern
        .lines()
        .find(|line| line.starts_with(JOURNAL_PREFIX))
        .unwrap();
    let header = crate::durable_control::checkpoint_frame::NATIVE_HEADER;
    let end = crate::durable_control::checkpoint_frame::END;
    drop(control);
    for (damaged, expected_error) in [
        (
            format!("{header}1\n{native_line}\n{reference}\n{end}\n"),
            Error::CorruptJournal("native checkpoint generation"),
        ),
        (
            format!("{header}1\n{reference}\n{native_line}\n{end}\n"),
            Error::CorruptJournal("mixed native checkpoint formats"),
        ),
        (
            format!("{header}1\n{native_line}\n{end}\n"),
            Error::CorruptJournal("checkpoint incomplete set"),
        ),
    ] {
        std::fs::write(&path, &damaged).unwrap();
        assert_eq!(
            DurableInferenceControl::open(&path, /*capacity*/ 8).err(),
            Some(expected_error)
        );
        assert_eq!(std::fs::read_to_string(&path).unwrap(), damaged);
    }
    std::fs::write(&path, &modern).unwrap();
    let restored = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(restored.native_record("r1"), Some(&expected));
    assert_eq!(
        String::from_utf8(held_journal_bytes(&restored).unwrap()).unwrap(),
        modern
    );
    drop(restored);
    std::fs::remove_file(&path).unwrap();
    std::fs::remove_dir_all(sibling_directory(&path, "archive")).unwrap();
    std::fs::remove_dir_all(sibling_directory(&path, "checkpoints")).unwrap();
}
