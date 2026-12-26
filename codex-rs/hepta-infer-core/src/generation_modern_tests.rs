//! Compatibility with the current native checkpoint and retained file owner.
use super::*;

#[test]
fn generation_compaction_keeps_native_reference_and_live_token_identity() -> Result<(), Error> {
    let fixture = Fixture::new()?;
    let mut control = DurableInferenceControl::open(fixture.path(), /*capacity*/ 8)?;
    let native = control.reserve_native(native("native"), /*maximum_in_flight*/ 1)?;
    let binding = binding("generation");
    let (admitted, mut token) =
        control.admit_generation(/*now_micros*/ 10, binding.clone(), PAYLOAD)?;
    let receipt = control.compact_journal()?;
    assert_eq!(receipt.native_records, 1);
    assert_eq!(receipt.generation_records, 1);
    // Native maintenance must keep the same complete combined framing.
    control.compact_native_journal()?;
    assert_eq!(control.native_record("native"), Some(&native));
    assert_eq!(control.generation_record(&binding)?, Some(&admitted));
    let active = locked_bytes(&control)?;
    assert!(
        active
            .windows(b"\"CheckpointReference\"".len())
            .any(|bytes| bytes == b"\"CheckpointReference\"")
    );
    assert!(
        !active
            .windows(b"native-checkpoint-v1|".len())
            .any(|bytes| bytes == b"native-checkpoint-v1|")
    );
    // Maintenance cannot replace the live dispatch owner's Arc or reissue a
    // token. The originally issued token remains usable until its real dispatch.
    control.dispatch_generation(/*now_micros*/ 11, &mut token)?;
    assert!(token.is_none());
    let settled = control.settle_generation(&binding, b"actual terminal bytes".to_vec())?;
    drop(control);
    let complete = fs::read_to_string(fixture.path())?;
    let without_native = complete
        .lines()
        .filter(|line| !line.starts_with(super::super::super::native::JOURNAL_PREFIX))
        .map(|line| format!("{line}\n"))
        .collect::<String>();
    assert_ne!(without_native, complete);
    fs::write(fixture.path(), &without_native)?;
    assert!(DurableInferenceControl::open(fixture.path(), /*capacity*/ 8).is_err());
    assert_eq!(fs::read_to_string(fixture.path())?, without_native);
    fs::write(fixture.path(), &complete)?;
    let reopened = DurableInferenceControl::open(fixture.path(), /*capacity*/ 8)?;
    assert_eq!(reopened.native_record("native"), Some(&native));
    assert_eq!(reopened.generation_record(&binding)?, Some(&settled));
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn owned_descriptor_refuses_native_maintenance_of_a_replaced_label() -> Result<(), Error> {
    use std::fs::OpenOptions;

    let fixture = Fixture::new()?;
    let mut original = DurableInferenceControl::open(fixture.path(), /*capacity*/ 8)?;
    original.submit(/*now_ms*/ 1, legacy("retained"))?;
    drop(original);
    let retained_bytes = fs::read(fixture.path())?;
    let file = OpenOptions::new()
        .read(true)
        .append(true)
        .open(fixture.path())?;
    let moved = fixture.0.join("retained-inode");
    fs::rename(fixture.path(), &moved)?;
    fs::write(fixture.path(), b"diagnostic label is not the owned journal")?;
    let mut control =
        DurableInferenceControl::open_file(file, fixture.path(), /*capacity*/ 8)?;
    assert_eq!(
        control.compact_native_journal(),
        Err(Error::InvalidIdentity(
            "descriptor-only journal has no compaction path"
        )),
    );
    assert_eq!(
        control.compact_journal(),
        Err(Error::InvalidIdentity(
            "descriptor-only journal has no compaction path"
        )),
    );
    assert_eq!(locked_bytes(&control)?, retained_bytes);
    assert_eq!(
        fs::read(fixture.path())?,
        b"diagnostic label is not the owned journal"
    );
    assert!(!control.poisoned);
    let mut lock_name = fixture.path().as_os_str().to_os_string();
    lock_name.push(".writer.lock");
    assert_eq!(
        fs::read_dir(&fixture.0)?
            .map(|entry| entry.map(|entry| entry.path()))
            .collect::<Result<std::collections::BTreeSet<_>, _>>()?,
        std::collections::BTreeSet::from([
            fixture.path().to_path_buf(),
            std::path::PathBuf::from(lock_name),
            moved,
        ]),
    );
    Ok(())
}

#[cfg(unix)]
#[test]
fn native_post_rename_failure_retains_the_named_writer_until_drop() -> Result<(), Error> {
    use std::fs::OpenOptions;
    use std::os::unix::fs::MetadataExt;

    use super::super::super::native::NativeMaintenanceStage;

    for stage in [
        NativeMaintenanceStage::AfterGenerationRename,
        NativeMaintenanceStage::AfterParentSync,
    ] {
        let fixture = Fixture::new()?;
        let mut control = DurableInferenceControl::open(fixture.path(), /*capacity*/ 8)?;
        let original =
            control.reserve_native(native("retained-native"), /*maximum_in_flight*/ 1)?;
        let mut reached = false;
        let mut failpoint = |observed| {
            if observed == stage {
                reached = true;
                Err(Error::Io("deterministic post-rename failure".to_string()))
            } else {
                Ok(())
            }
        };
        assert!(matches!(
            control.compact_native_journal_with_failpoint(/*now_unix_ms*/ 20, &mut failpoint),
            Err(Error::Io(_))
        ));
        assert!(reached);
        assert!(control.poisoned);
        let named = fs::metadata(fixture.path())?;
        let owned = control.file.metadata()?;
        assert_eq!((named.dev(), named.ino()), (owned.dev(), owned.ino()));
        let contender = OpenOptions::new()
            .read(true)
            .append(true)
            .open(fixture.path())?;
        assert!(matches!(
            contender.try_lock(),
            Err(std::fs::TryLockError::WouldBlock)
        ));
        drop(contender);
        assert_eq!(
            control.reserve_native(native("must-not-enter"), /*maximum_in_flight*/ 1),
            Err(Error::WriterUnavailable)
        );
        drop(control);
        let reopened = DurableInferenceControl::open(fixture.path(), /*capacity*/ 8)?;
        assert_eq!(reopened.native_record("retained-native"), Some(&original));
    }
    Ok(())
}
