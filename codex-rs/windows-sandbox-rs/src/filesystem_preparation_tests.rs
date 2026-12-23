//! Native request-bound root observation; no process launch or qualification.
use super::*;
use crate::capability_plan::RootRequestBinding;
use crate::path_normalization::canonical_path_key;
use codex_protocol::models::ManagedFileSystemPermissions;
use codex_protocol::models::PermissionProfile;
use codex_protocol::permissions::FileSystemAccessMode;
use codex_protocol::permissions::FileSystemPath;
use codex_protocol::permissions::FileSystemSandboxEntry;
use codex_protocol::permissions::NetworkSandboxPolicy;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::ffi::c_void;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use windows_sys::Win32::Foundation::GetHandleInformation;
use windows_sys::Win32::Foundation::HANDLE_FLAG_INHERIT;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::GetSecurityDescriptorLength;

struct DescriptorAllocation(*mut c_void);

impl Drop for DescriptorAllocation {
    fn drop(&mut self) {
        // SAFETY: fetch_dacl_handle returns a GetSecurityInfo allocation.
        unsafe { LocalFree(self.0) };
    }
}

#[derive(Debug, PartialEq, Eq)]
struct DiskState {
    registry: Vec<u8>,
    marker: Vec<u8>,
    descriptors: Vec<Vec<u8>>,
}

struct Fixture {
    _temporary: tempfile::TempDir,
    home: PathBuf,
    writable: PathBuf,
    readonly: PathBuf,
    permissions: ResolvedWindowsSandboxPermissions,
    environment: HashMap<String, String>,
    context: RootResolutionContext,
    plan: FilesystemCapabilityPlan,
    identities: Vec<String>,
}

impl Fixture {
    fn new() -> Result<Self> {
        let temporary = tempfile::tempdir()?;
        let home = temporary.path().join("home");
        let writable = temporary.path().join("writable");
        let readonly = temporary.path().join("readonly");
        std::fs::create_dir(&writable)?;
        std::fs::create_dir(&readonly)?;
        let writable = dunce::canonicalize(writable)?;
        let readonly = dunce::canonicalize(readonly)?;
        let profile = PermissionProfile::Managed {
            file_system: ManagedFileSystemPermissions::Restricted {
                entries: vec![
                    FileSystemSandboxEntry {
                        path: FileSystemPath::Path {
                            path: AbsolutePathBuf::from_absolute_path(&writable)?.into(),
                        },
                        access: FileSystemAccessMode::Write,
                        missing_path_behavior: None,
                    },
                    FileSystemSandboxEntry {
                        path: FileSystemPath::Path {
                            path: AbsolutePathBuf::from_absolute_path(&readonly)?.into(),
                        },
                        access: FileSystemAccessMode::Read,
                        missing_path_behavior: None,
                    },
                ],
                glob_scan_max_depth: None,
            },
            network: NetworkSandboxPolicy::Restricted,
        };
        let permissions = ResolvedWindowsSandboxPermissions::try_from_permission_profile(&profile)?;
        let context = RootResolutionContext {
            profile: None,
            temp: Default::default(),
        };
        let plan = crate::filesystem_capability_plan(
            &home,
            &writable,
            &[writable.clone(), readonly.clone()],
            std::slice::from_ref(&writable),
        )?
        .bind_request(RootRequestBinding {
            permissions: permissions.request_binding_value()?,
            cwd: canonical_path_key(&writable),
            codex_home: canonical_path_key(&home),
            context: context.clone(),
        })?;
        let marker = crate::setup::SetupMarker {
            version: crate::setup::SETUP_VERSION,
            filesystem_roles: Some(plan.clone()),
            offline_username: crate::setup::OFFLINE_USERNAME.into(),
            online_username: crate::setup::ONLINE_USERNAME.into(),
            created_at: None,
            proxy_ports: Vec::new(),
            allow_local_binding: false,
        };
        let marker_path = crate::setup::setup_marker_path(&home);
        std::fs::create_dir_all(marker_path.parent().expect("marker parent"))?;
        std::fs::write(marker_path, serde_json::to_vec(&marker)?)?;
        let identities = plan
            .capability_sids(FilesystemCapabilityRole::Write)
            .into_iter()
            .map(str::to_owned)
            .collect();
        Ok(Self {
            _temporary: temporary,
            home,
            writable,
            readonly,
            permissions,
            environment: HashMap::new(),
            context,
            plan,
            identities,
        })
    }

    fn request(&self) -> FilesystemPreparationRequest<'_> {
        FilesystemPreparationRequest {
            setup: SandboxSetupRequest {
                permissions: &self.permissions,
                command_cwd: &self.writable,
                env_map: &self.environment,
                codex_home: &self.home,
                proxy_enforced: false,
            },
            root_resolution: &self.context,
            filesystem_roles: &self.plan,
            role: FilesystemCapabilityRole::Write,
            transport_identities: &self.identities,
            network_route: None,
        }
    }

    fn install_fixture_grants(&self, base: BorrowedHandle<'_>) -> Result<()> {
        drop(PreparedFilesystemAclContext::prepare(
            &self.home, &self.plan, base,
        )?);
        Ok(())
    }

    fn disk_state(&self) -> Result<DiskState> {
        let mut descriptors = Vec::new();
        for (path, _) in self
            .plan
            .read_root_sids()
            .chain(self.plan.write_root_sids())
        {
            // SAFETY: the complete GetSecurityInfo allocation remains owned through the copy.
            let (_, raw) = unsafe { crate::fetch_dacl_handle(std::path::Path::new(path))? };
            let allocation = DescriptorAllocation(raw);
            ensure!(!allocation.0.is_null());
            let length = unsafe { GetSecurityDescriptorLength(allocation.0) } as usize;
            ensure!((20..=65_536).contains(&length));
            descriptors.push(
                unsafe { std::slice::from_raw_parts(allocation.0.cast::<u8>(), length) }.to_vec(),
            );
        }
        Ok(DiskState {
            registry: std::fs::read(self.home.join("cap_sid.v3.json"))?,
            marker: std::fs::read(crate::setup::setup_marker_path(&self.home))?,
            descriptors,
        })
    }
}

fn current_base() -> Result<OwnedHandle> {
    // SAFETY: successful capture transfers one owned primary token handle.
    Ok(unsafe { OwnedHandle::from_raw_handle(crate::get_current_token_for_restriction()? as _) })
}

#[test]
fn request_preparation_owns_the_base_after_the_caller_closes_its_handle() -> Result<()> {
    let fixture = Fixture::new()?;
    let base = current_base()?;
    fixture.install_fixture_grants(base.as_handle())?;
    let before = fixture.disk_state()?;
    let mut prepared =
        UnqualifiedFilesystemPreparation::observe_existing(fixture.request(), base.as_handle())?;
    drop(base);
    let mut flags = 0;
    assert_ne!(
        unsafe { GetHandleInformation(prepared.base.as_raw_handle() as _, &mut flags) },
        0
    );
    assert_eq!(flags & HANDLE_FLAG_INHERIT, 0);
    prepared.revalidate_for(fixture.request())?;
    prepared.revalidate()?;
    drop(prepared);
    assert_eq!(fixture.disk_state()?, before);
    Ok(())
}

#[test]
fn request_preparation_never_repairs_missing_root_grants() -> Result<()> {
    let fixture = Fixture::new()?;
    let base = current_base()?;
    let before = fixture.disk_state()?;
    assert!(
        UnqualifiedFilesystemPreparation::observe_existing(fixture.request(), base.as_handle())
            .is_err()
    );
    assert_eq!(fixture.disk_state()?, before);
    fixture.install_fixture_grants(base.as_handle())?;
    let after_grant = fixture.disk_state()?;
    let mut prepared =
        UnqualifiedFilesystemPreparation::observe_existing(fixture.request(), base.as_handle())?;
    prepared.revalidate_for(fixture.request())?;
    assert_eq!(fixture.disk_state()?, after_grant);
    Ok(())
}

#[test]
fn request_preparation_refuses_changed_inputs_after_the_original_is_restored() -> Result<()> {
    let fixture = Fixture::new()?;
    let base = current_base()?;
    fixture.install_fixture_grants(base.as_handle())?;
    let before = fixture.disk_state()?;
    let mut environment = fixture.environment.clone();
    environment.insert("PREPARATION_OBSERVATION".into(), "changed".into());
    let mut context = fixture.context.clone();
    context.profile = Some(canonical_path_key(&fixture.readonly));
    let mut identities = fixture.identities.clone();
    identities.push(identities[0].clone());
    let plan = fixture
        .plan
        .clone()
        .with_network_route(Some(fixture.identities[0].clone()))?;
    let permissions = ResolvedWindowsSandboxPermissions::try_from_permission_profile(
        &PermissionProfile::read_only(),
    )?;
    enum ChangedInput {
        Permissions,
        Cwd,
        Home,
        Environment,
        Proxy,
        Context,
        Plan,
        Role,
        Identities,
        Network,
    }
    for changed in [
        ChangedInput::Permissions,
        ChangedInput::Cwd,
        ChangedInput::Home,
        ChangedInput::Environment,
        ChangedInput::Proxy,
        ChangedInput::Context,
        ChangedInput::Plan,
        ChangedInput::Role,
        ChangedInput::Identities,
        ChangedInput::Network,
    ] {
        let mut prepared = UnqualifiedFilesystemPreparation::observe_existing(
            fixture.request(),
            base.as_handle(),
        )?;
        let mut request = fixture.request();
        match changed {
            ChangedInput::Permissions => request.setup.permissions = &permissions,
            ChangedInput::Cwd => request.setup.command_cwd = &fixture.readonly,
            ChangedInput::Home => request.setup.codex_home = &fixture.writable,
            ChangedInput::Environment => request.setup.env_map = &environment,
            ChangedInput::Proxy => request.setup.proxy_enforced = true,
            ChangedInput::Context => request.root_resolution = &context,
            ChangedInput::Plan => request.filesystem_roles = &plan,
            ChangedInput::Role => request.role = FilesystemCapabilityRole::Read,
            ChangedInput::Identities => request.transport_identities = &identities,
            ChangedInput::Network => request.network_route = Some(&fixture.identities[0]),
        }
        assert!(prepared.revalidate_for(request).is_err());
        assert!(prepared.revalidate_for(fixture.request()).is_err());
        assert!(prepared.revalidate().is_err());
        assert_eq!(fixture.disk_state()?, before);
    }
    Ok(())
}

#[test]
fn request_preparation_refuses_restored_marker_or_registry_after_a_failed_readback() -> Result<()> {
    let fixture = Fixture::new()?;
    let base = current_base()?;
    fixture.install_fixture_grants(base.as_handle())?;
    let before = fixture.disk_state()?;
    for path in [
        crate::setup::setup_marker_path(&fixture.home),
        fixture.home.join("cap_sid.v3.json"),
    ] {
        let mut prepared = UnqualifiedFilesystemPreparation::observe_existing(
            fixture.request(),
            base.as_handle(),
        )?;
        let original = std::fs::read(&path)?;
        std::fs::write(&path, b"invalid")?;
        let refused = prepared.revalidate_for(fixture.request());
        std::fs::write(&path, original)?;
        assert!(refused.is_err());
        assert!(prepared.revalidate_for(fixture.request()).is_err());
        assert!(prepared.revalidate().is_err());
        let mut fresh = UnqualifiedFilesystemPreparation::observe_existing(
            fixture.request(),
            base.as_handle(),
        )?;
        fresh.revalidate_for(fixture.request())?;
        assert_eq!(fixture.disk_state()?, before);
    }
    Ok(())
}
