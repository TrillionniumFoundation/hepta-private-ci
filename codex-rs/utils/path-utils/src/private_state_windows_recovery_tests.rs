use super::super::CurrentUser;
use super::*;
use crate::PrivateFileAccess;
use crate::open_private_state_child;
use crate::open_private_state_directory;
use pretty_assertions::assert_eq;
use std::io::Write;
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::Security::ACCESS_ALLOWED_ACE;
use windows_sys::Win32::Security::ACL;
use windows_sys::Win32::Security::ACL_REVISION;
use windows_sys::Win32::Security::AddAccessAllowedAceEx;
use windows_sys::Win32::Security::Authorization::SetSecurityInfo;
use windows_sys::Win32::Security::GetLengthSid;
use windows_sys::Win32::Security::InitializeAcl;
use windows_sys::Win32::Security::PROTECTED_DACL_SECURITY_INFORMATION;
use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
use windows_sys::Win32::Storage::FileSystem::READ_CONTROL;
use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;

#[test]
fn existing_only_directory_does_not_create_or_repair_a_missing_source() -> io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let missing = temporary.path().join("missing");
    assert!(open_existing_private_state_directory(&missing).is_err());
    assert!(open_existing_private_state_directory_for_sync(&missing).is_err());
    assert!(!missing.exists());
    Ok(())
}

#[test]
fn frozen_private_child_retains_bytes_and_refuses_write_and_delete_handles() -> io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private");
    let directory = open_private_state_directory(&root)?;
    let mut source = open_private_state_child(&directory, "database", PrivateFileAccess::Create)?;
    source.write_all(b"retained bytes")?;
    source.sync_all()?;
    assert!(open_frozen_private_state_child(&directory, "database").is_err());
    drop(source);
    drop(directory);
    let directory = open_existing_private_state_directory(&root)?;
    let mut source = open_frozen_private_state_child(&directory, "database")?;
    let before = private_state_file_snapshot(&source)?;
    assert!(source.write_all(b"not writable").is_err());
    assert!(
        OpenOptions::new()
            .write(true)
            .open(root.join("database"))
            .is_err()
    );
    assert!(std::fs::remove_file(root.join("database")).is_err());
    assert!(std::fs::rename(root.join("database"), root.join("moved")).is_err());
    assert_eq!(std::fs::read(root.join("database"))?, b"retained bytes");
    assert_eq!(private_state_file_snapshot(&source)?, before);
    Ok(())
}

#[test]
fn frozen_child_rejects_missing_alias_and_hard_link_without_creation() -> io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private");
    let directory = open_private_state_directory(&root)?;
    drop(open_private_state_child(
        &directory,
        "database",
        PrivateFileAccess::Create,
    )?);
    for name in [
        "missing",
        "../escape",
        "database:stream",
        "database.",
        "database ",
    ] {
        assert!(open_frozen_private_state_child(&directory, name).is_err());
    }
    assert!(!root.join("missing").exists());
    std::fs::hard_link(root.join("database"), root.join("linked"))?;
    assert!(open_frozen_private_state_child(&directory, "database").is_err());
    Ok(())
}

#[test]
fn fresh_materialization_never_opens_an_occupied_name() -> io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let directory = open_private_state_directory(&temporary.path().join("private"))?;
    let mut first = create_new_private_state_child(&directory, "candidate")?;
    first.write_all(b"original")?;
    first.sync_all()?;
    drop(first);
    assert!(create_new_private_state_child(&directory, "candidate").is_err());
    let mut source = open_frozen_private_state_child(&directory, "candidate")?;
    let mut bytes = Vec::new();
    std::io::Read::read_to_end(&mut source, &mut bytes)?;
    assert_eq!(bytes, b"original");
    Ok(())
}

#[test]
fn bounded_private_child_read_retains_exact_bytes_and_refuses_live_writers() -> io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private");
    let directory = open_private_state_directory(&root)?;
    let mut source = create_new_private_state_child(&directory, "source")?;
    source.write_all(b"retained bytes")?;
    source.sync_all()?;
    assert!(read_private_state_child(&directory, "source", 14).is_err());
    drop(source);

    let before = private_state_directory_snapshot(&directory)?;
    let (mut retained, bytes) = read_private_state_child(&directory, "source", 14)?;
    assert_eq!(bytes, b"retained bytes");
    assert_eq!(private_state_directory_snapshot(&directory)?, before);
    assert!(retained.write_all(b"not writable").is_err());
    assert!(
        OpenOptions::new()
            .write(true)
            .open(root.join("source"))
            .is_err()
    );
    assert!(std::fs::remove_file(root.join("source")).is_err());
    assert!(std::fs::rename(root.join("source"), root.join("moved")).is_err());
    assert_eq!(std::fs::read(root.join("source"))?, b"retained bytes");
    Ok(())
}

#[test]
fn bounded_private_child_read_rejects_oversize_aliases_and_links_without_repair() -> io::Result<()>
{
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private");
    let directory = open_private_state_directory(&root)?;
    let mut source = create_new_private_state_child(&directory, "source")?;
    source.write_all(b"retained bytes")?;
    source.sync_all()?;
    drop(source);

    assert!(read_private_state_child(&directory, "source", 13).is_err());
    assert!(read_private_state_child(&directory, "source", 0).is_err());
    for name in [
        "missing",
        "../escape",
        "source:stream",
        "source.",
        "source ",
    ] {
        assert!(read_private_state_child(&directory, name, 14).is_err());
    }
    assert!(!root.join("missing").exists());
    assert_eq!(std::fs::read(root.join("source"))?, b"retained bytes");

    drop(create_new_private_state_child(&directory, "empty")?);
    let (empty, bytes) = read_private_state_child(&directory, "empty", 0)?;
    assert!(bytes.is_empty());
    drop(empty);
    let (retained, bytes) = read_private_state_child(&directory, "source", u64::MAX)?;
    assert_eq!(bytes, b"retained bytes");
    drop(retained);
    std::fs::hard_link(root.join("source"), root.join("linked"))?;
    assert!(read_private_state_child(&directory, "source", 14).is_err());
    Ok(())
}

#[test]
fn a_changed_but_still_private_dacl_changes_the_snapshot() -> io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("source");
    let directory = open_private_state_directory(&root)?;
    drop(open_private_state_child(
        &directory,
        "data",
        PrivateFileAccess::Create,
    )?);
    let file = open_frozen_private_state_child(&directory, "data")?;
    let before = private_state_file_snapshot(&file)?;
    let user = CurrentUser::read()?;
    let sid_length = unsafe { GetLengthSid(user.sid()) } as usize;
    let ace_bytes = size_of::<ACCESS_ALLOWED_ACE>() - size_of::<u32>() + sid_length;
    let size = size_of::<ACL>() + 2 * ace_bytes;
    let mut words = vec![0_u32; size.div_ceil(size_of::<u32>())];
    let dacl = words.as_mut_ptr().cast::<ACL>();
    if unsafe { InitializeAcl(dacl, size as u32, ACL_REVISION) } == 0 {
        return Err(io::Error::last_os_error());
    }
    let ace_flags = 0;
    for mask in [FILE_ALL_ACCESS, FILE_GENERIC_READ] {
        if unsafe { AddAccessAllowedAceEx(dacl, ACL_REVISION, ace_flags, mask, user.sid()) } == 0 {
            return Err(io::Error::last_os_error());
        }
    }
    // The same trusted user retains all access. A redundant read ACE makes
    // an actual valid ACL change; merely rechecking policy would miss it.
    let control = std::fs::OpenOptions::new()
        .access_mode(READ_CONTROL | WRITE_DAC)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .open(root.join("data"))?;
    let file_object = 1; // SE_FILE_OBJECT.
    let status = unsafe {
        SetSecurityInfo(
            control.as_raw_handle() as HANDLE,
            file_object,
            DACL_SECURITY_INFORMATION | PROTECTED_DACL_SECURITY_INFORMATION,
            ptr::null_mut(),
            ptr::null_mut(),
            dacl,
            ptr::null_mut(),
        )
    };
    if status != ERROR_SUCCESS {
        return Err(io::Error::from_raw_os_error(status as i32));
    }
    let after = private_state_file_snapshot(&file)?;
    assert_ne!(before.descriptor, after.descriptor);
    assert_ne!(before, after);
    Ok(())
}

#[test]
fn identity_uses_every_file_id_byte_and_kind_but_not_mutation_metadata() -> io::Result<()> {
    let temporary = tempfile::tempdir()?;
    let directory = open_private_state_directory(&temporary.path().join("private"))?;
    let original = private_state_directory_snapshot(&directory)?;
    let current = private_state_directory_snapshot(&directory)?;
    assert!(original.same_file_identity(&current));

    for byte in 0..16 {
        let mut changed = original.clone();
        changed.file_id[byte] ^= 1;
        assert!(
            !original.same_file_identity(&changed),
            "all 128 identity bits participate; byte {byte}"
        );
    }
    let mut changed_volume = original.clone();
    changed_volume.volume ^= 1;
    assert!(!original.same_file_identity(&changed_volume));
    let mut changed_kind = original.clone();
    changed_kind.attributes ^= FILE_ATTRIBUTE_DIRECTORY;
    assert!(!original.same_file_identity(&changed_kind));

    // Identity is deliberately not a content/security observation. The existing
    // full snapshot equality and native validation keep that separate contract.
    let mut changed_metadata = original.clone();
    changed_metadata.written = changed_metadata.written.wrapping_add(1);
    changed_metadata.changed = changed_metadata.changed.wrapping_add(1);
    changed_metadata.descriptor.push(0);
    assert!(original.same_file_identity(&changed_metadata));
    assert_ne!(original, changed_metadata);
    Ok(())
}

#[test]
fn retained_snapshot_observes_real_allocation_growth_without_changing_file_identity()
-> io::Result<()> {
    use std::io::Seek;
    use windows_sys::Win32::Storage::FileSystem::FILE_ALLOCATION_INFO;
    use windows_sys::Win32::Storage::FileSystem::FileAllocationInfo;

    let temporary = tempfile::tempdir()?;
    let directory = open_private_state_directory(&temporary.path().join("private"))?;
    let mut file = create_new_private_state_child(&directory, "allocated")?;
    file.write_all(b"retained bytes")?;
    file.sync_all()?;
    let before = private_state_file_snapshot(&file)?;
    let requested = before
        .allocation
        .checked_add(65_536)
        .expect("small retained fixture allocation");
    let allocation = FILE_ALLOCATION_INFO {
        AllocationSize: requested,
    };
    // The original handle performs a real allocation change without extending
    // EOF or rewriting data. No path is reopened for the metadata operation.
    if unsafe {
        SetFileInformationByHandle(
            file.as_raw_handle() as HANDLE,
            FileAllocationInfo,
            (&allocation as *const FILE_ALLOCATION_INFO).cast(),
            size_of::<FILE_ALLOCATION_INFO>() as u32,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    file.sync_all()?;
    let after = private_state_file_snapshot(&file)?;
    assert!(after.allocation >= requested);
    assert_ne!(before.allocation, after.allocation);
    assert_eq!(before.length, after.length);
    assert!(before.same_file_identity(&after));
    assert_ne!(before, after);
    file.rewind()?;
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)?;
    assert_eq!(bytes, b"retained bytes");
    assert_eq!(private_state_file_snapshot(&file)?, after);
    Ok(())
}
