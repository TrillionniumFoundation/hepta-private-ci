//! Native credential object tests; no sandbox account is created or reset.
use super::*;
use pretty_assertions::assert_eq;
use std::ptr;
use windows_sys::Win32::Security::Authorization as authorization;

fn versioned_bytes() -> Vec<u8> {
    let record = |name: &str| crate::setup::SandboxUserRecord {
        username: name.to_owned(),
        password: "retained-test-ciphertext".to_owned(),
    };
    serde_json::to_vec(&SandboxUsersFile {
        version: crate::setup::SETUP_VERSION,
        offline: record(OFFLINE_USERNAME),
        online: record(ONLINE_USERNAME),
    })
    .unwrap()
}

fn vacant(home: &Path) -> ProtectedCredentialStore {
    let owner = native_primary_user_name().unwrap();
    match prepare_protected_sandbox_credentials(home, &owner).unwrap() {
        ProtectedCredentialState::Vacant(store) => store,
        ProtectedCredentialState::Existing(_) => panic!("new fixture unexpectedly had credentials"),
    }
}

fn set_descriptor(path: &Path, descriptor: win_security::PSECURITY_DESCRIPTOR) {
    let mut present = 0;
    let mut defaulted = 0;
    let mut dacl = ptr::null_mut();
    check(unsafe {
        win_security::GetSecurityDescriptorDacl(descriptor, &mut present, &mut dacl, &mut defaulted)
    })
    .unwrap();
    assert!(present != 0 && defaulted == 0 && !dacl.is_null());
    let mut name = to_wide(path.as_os_str());
    let status = unsafe {
        authorization::SetNamedSecurityInfoW(
            name.as_mut_ptr(),
            authorization::SE_FILE_OBJECT,
            win_security::DACL_SECURITY_INFORMATION
                | win_security::PROTECTED_DACL_SECURITY_INFORMATION,
            ptr::null_mut(),
            ptr::null_mut(),
            dacl,
            ptr::null_mut(),
        )
    };
    assert_eq!(status, foundation::ERROR_SUCCESS);
}

fn world_descriptor(directory: bool) -> security::LocalDescriptor {
    let flags = if directory { "OICI" } else { "" };
    let text = to_wide(format!("D:P(A;{flags};FA;;;WD)"));
    let mut descriptor = ptr::null_mut();
    check(unsafe {
        authorization::ConvertStringSecurityDescriptorToSecurityDescriptorW(
            text.as_ptr(),
            authorization::SDDL_REVISION_1,
            &mut descriptor,
            ptr::null_mut(),
        )
    })
    .unwrap();
    security::LocalDescriptor(descriptor)
}

#[test]
fn native_owner_identity_is_bound_without_environment_authority() {
    let name = native_primary_user_name().unwrap();
    verify_sandbox_credential_owner(&name).unwrap();
    assert!(verify_sandbox_credential_owner("NT AUTHORITY\\SYSTEM").is_err());
    assert!(verify_sandbox_credential_owner("invalid\0name").is_err());
}

#[test]
fn original_create_new_handle_writes_once_and_keeps_exact_bytes() {
    let home = tempfile::tempdir().unwrap();
    let path = sandbox_users_path(home.path());
    let raw = versioned_bytes();
    let mut owner = vacant(home.path()).create_users_file().unwrap();
    let identity = owner.identity;
    owner.write_new_users(&raw).unwrap();
    assert_eq!(owner.read_bytes().unwrap(), raw);
    assert_eq!(
        object_state(&owner.file, /*directory*/ false)
            .unwrap()
            .identity,
        identity
    );
    assert!(OpenOptions::new().write(true).open(&path).is_err());
    assert!(std::fs::rename(&path, path.with_extension("replacement")).is_err());
    assert!(std::fs::rename(home.path(), home.path().with_extension("replacement")).is_err());
    assert!(owner.write_new_users(&raw).is_err());
    assert!(owner.read_bytes().is_err());
    assert_eq!(std::fs::read(&path).unwrap(), raw);
    drop(owner);
    let mut reopened = existing_file(home.path()).unwrap().unwrap();
    assert_eq!(reopened.read_bytes().unwrap(), raw);
    assert_eq!(reopened.identity, identity);
}

#[test]
fn directory_and_file_dacl_drift_stay_refused_after_repair() {
    for directory in [true, false] {
        let home = tempfile::tempdir().unwrap();
        let mut owner = vacant(home.path()).create_users_file().unwrap();
        let raw = versioned_bytes();
        owner.write_new_users(&raw).unwrap();
        let path = if directory {
            owner.store.path.clone()
        } else {
            owner.path.clone()
        };
        let identity = owner.identity;
        let original = descriptor(&owner.store.trusted, directory).unwrap();
        let changed = world_descriptor(directory);
        set_descriptor(&path, changed.0);
        assert!(owner.read_bytes().is_err());
        set_descriptor(&path, original.0);
        assert_eq!(
            object_state(&owner.file, /*directory*/ false)
                .unwrap()
                .identity,
            identity
        );
        assert!(owner.read_bytes().is_err());
        drop(owner);
        let mut fresh_owner = existing_file(home.path()).unwrap().unwrap();
        assert_eq!(fresh_owner.read_bytes().unwrap(), raw);
    }
}

#[test]
fn create_new_collision_preserves_the_existing_object_and_bytes() {
    let home = tempfile::tempdir().unwrap();
    let store = vacant(home.path());
    let path = sandbox_users_path(home.path());
    let bytes = b"uncertain-existing-credential-evidence";
    std::fs::write(&path, bytes).unwrap();
    assert!(store.create_users_file().is_err());
    assert_eq!(std::fs::read(&path).unwrap(), bytes);
}

#[test]
fn invalid_existing_credentials_and_legacy_evidence_are_never_replaced() {
    let home = tempfile::tempdir().unwrap();
    let path = sandbox_users_path(home.path());
    let mut owner = vacant(home.path()).create_users_file().unwrap();
    owner.write_new_users(&versioned_bytes()).unwrap();
    drop(owner);
    let invalid = b"invalid-existing-credential-evidence";
    std::fs::write(&path, invalid).unwrap();
    assert!(read_protected_users(home.path()).is_err());
    assert_eq!(std::fs::read(&path).unwrap(), invalid);

    let legacy_home = tempfile::tempdir().unwrap();
    let legacy = crate::setup::sandbox_dir(legacy_home.path()).join("sandbox_users.json");
    std::fs::create_dir_all(legacy.parent().unwrap()).unwrap();
    std::fs::write(&legacy, invalid).unwrap();
    assert!(read_protected_users(legacy_home.path()).is_err());
    assert_eq!(std::fs::read(&legacy).unwrap(), invalid);
    assert!(!sandbox_secrets_dir(legacy_home.path()).exists());
}

#[test]
fn malformed_first_write_fences_the_original_empty_file() {
    let home = tempfile::tempdir().unwrap();
    let mut owner = vacant(home.path()).create_users_file().unwrap();
    assert!(owner.write_new_users(b"{}").is_err());
    assert!(owner.write_new_users(&versioned_bytes()).is_err());
    assert!(owner.read_bytes().is_err());
    assert_eq!(std::fs::read(sandbox_users_path(home.path())).unwrap(), b"");
}

#[test]
fn absent_home_and_oversized_retained_file_preserve_failure_boundaries() {
    // Input validation rejects a nonlocal namespace before attempting any I/O.
    assert!(read_protected_users(Path::new(r"\\localhost\credential-test")).is_err());
    let parent = tempfile::tempdir().unwrap();
    let absent = parent.path().join("missing").join("home");
    assert!(read_protected_users(&absent).unwrap().is_none());
    assert!(!absent.parent().unwrap().exists());

    let home = tempfile::tempdir().unwrap();
    let mut owner = vacant(home.path()).create_users_file().unwrap();
    let raw = versioned_bytes();
    owner.write_new_users(&raw).unwrap();
    owner.file.set_len(MAX_SECRET_BYTES + 1).unwrap();
    assert!(owner.read_bytes().is_err());
    owner.file.set_len(raw.len() as u64).unwrap();
    assert!(owner.read_bytes().is_err());
    drop(owner);
    let mut reopened = existing_file(home.path()).unwrap().unwrap();
    assert_eq!(reopened.read_bytes().unwrap(), raw);
}
