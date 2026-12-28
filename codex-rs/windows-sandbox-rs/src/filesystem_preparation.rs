//! Own query-only root observations for one bound runner request.
//!
//! This preparation does not authorize execution or change ACLs. RootRead,
//! descendant denies, loader access and process-tree custody remain separate
//! obligations behind the unchanged qualified-filesystem launch guard.
use crate::FilesystemCapabilityPlan;
use crate::FilesystemCapabilityRole;
use crate::ResolvedWindowsSandboxPermissions;
use crate::RootResolutionContext;
use crate::SandboxSetupRequest;
use crate::prepared_filesystem::PreparedFilesystemAclContext;
use anyhow::Result;
use anyhow::ensure;
use std::collections::HashMap;
use std::os::windows::io::AsHandle;
use std::os::windows::io::BorrowedHandle;
use std::os::windows::io::OwnedHandle;
use std::path::PathBuf;

/// The exact request, filesystem role and untyped transport mirror to observe.
///
/// These are declarations, not launch authority. A preparation validates them
/// against the existing registry, setup marker and live root objects.
pub struct FilesystemPreparationRequest<'a> {
    pub setup: SandboxSetupRequest<'a>,
    pub root_resolution: &'a RootResolutionContext,
    pub filesystem_roles: &'a FilesystemCapabilityPlan,
    pub role: FilesystemCapabilityRole,
    pub transport_identities: &'a [String],
    pub network_route: Option<&'a str>,
}

impl FilesystemPreparationRequest<'_> {
    fn validate(&self) -> Result<()> {
        let environment = self
            .root_resolution
            .request_environment(self.setup.env_map)?;
        ensure!(
            self.setup
                .permissions
                .uses_write_capabilities_for_cwd(self.setup.command_cwd, &environment,)
                == matches!(self.role, FilesystemCapabilityRole::Write),
            "filesystem preparation role differs from the resolved request"
        );
        ensure!(
            self.setup.proxy_enforced == self.network_route.is_some(),
            "filesystem preparation proxy declaration differs from its transport"
        );
        self.filesystem_roles.validate_transport_mirror(
            self.role,
            self.transport_identities,
            self.network_route,
        )?;
        crate::validate_filesystem_plan_for_request(
            SandboxSetupRequest {
                permissions: self.setup.permissions,
                command_cwd: self.setup.command_cwd,
                env_map: self.setup.env_map,
                codex_home: self.setup.codex_home,
                proxy_enforced: self.setup.proxy_enforced,
            },
            self.root_resolution,
            self.filesystem_roles,
        )
    }
}

#[derive(PartialEq, Eq)]
struct RequestSnapshot {
    permissions: ResolvedWindowsSandboxPermissions,
    command_cwd: PathBuf,
    environment: HashMap<String, String>,
    codex_home: PathBuf,
    proxy_enforced: bool,
    root_resolution: RootResolutionContext,
    filesystem_roles: FilesystemCapabilityPlan,
    write_role: bool,
    transport_identities: Vec<String>,
    network_route: Option<String>,
}

impl From<&FilesystemPreparationRequest<'_>> for RequestSnapshot {
    fn from(request: &FilesystemPreparationRequest<'_>) -> Self {
        Self {
            permissions: request.setup.permissions.clone(),
            command_cwd: request.setup.command_cwd.to_owned(),
            environment: request.setup.env_map.clone(),
            codex_home: request.setup.codex_home.to_owned(),
            proxy_enforced: request.setup.proxy_enforced,
            root_resolution: request.root_resolution.clone(),
            filesystem_roles: request.filesystem_roles.clone(),
            write_role: matches!(request.role, FilesystemCapabilityRole::Write),
            transport_identities: request.transport_identities.to_vec(),
            network_route: request.network_route.map(str::to_owned),
        }
    }
}

/// An owned base-token handle and exact existing-root query observations.
///
/// This value cannot yield a launch token, repair grants or admit a backend.
/// It retains a non-inheritable handle to the same base token and query-only
/// handles to the observed roots. Revalidation failures permanently refuse
/// this owner. Dropping it only closes its handles; it does not revoke ACLs or
/// terminate descendants that a separately qualified owner may preserve.
pub struct UnqualifiedFilesystemPreparation {
    request: RequestSnapshot,
    base: OwnedHandle,
    filesystem: PreparedFilesystemAclContext,
    refused: bool,
}

impl UnqualifiedFilesystemPreparation {
    /// Observe the already-installed grants for this exact request.
    ///
    /// No account, root grant, token restriction or process is created here.
    pub fn observe_existing(
        request: FilesystemPreparationRequest<'_>,
        base: BorrowedHandle<'_>,
    ) -> Result<Self> {
        request.validate()?;
        let snapshot = RequestSnapshot::from(&request);
        // Duplicate the handle, not the token object. The owned copy is not inherited.
        let base = base.try_clone_to_owned()?;
        let filesystem = PreparedFilesystemAclContext::observe_existing(
            request.setup.codex_home,
            request.filesystem_roles,
            base.as_handle(),
        )?;
        let mut output = Self {
            request: snapshot,
            base,
            filesystem,
            refused: false,
        };
        output.revalidate_for(request)?;
        Ok(output)
    }

    /// Recheck the same request and live objects without granting execution.
    ///
    /// Any input, registry, marker, token or root validation failure permanently
    /// refuses this owner, even if the caller later restores the old bytes.
    pub fn revalidate_for(&mut self, request: FilesystemPreparationRequest<'_>) -> Result<()> {
        ensure!(!self.refused, "filesystem preparation remains refused");
        self.refused = true;
        ensure!(
            self.request == RequestSnapshot::from(&request),
            "filesystem preparation request changed"
        );
        self.validate_resources()
    }

    /// The original managed-process owner rechecks its frozen request and resources.
    pub(crate) fn revalidate(&mut self) -> Result<()> {
        ensure!(!self.refused, "filesystem preparation remains refused");
        self.refused = true;
        self.validate_resources()
    }

    fn validate_resources(&mut self) -> Result<()> {
        FilesystemPreparationRequest {
            setup: SandboxSetupRequest {
                permissions: &self.request.permissions,
                command_cwd: &self.request.command_cwd,
                env_map: &self.request.environment,
                codex_home: &self.request.codex_home,
                proxy_enforced: self.request.proxy_enforced,
            },
            root_resolution: &self.request.root_resolution,
            filesystem_roles: &self.request.filesystem_roles,
            role: if self.request.write_role {
                FilesystemCapabilityRole::Write
            } else {
                FilesystemCapabilityRole::Read
            },
            transport_identities: &self.request.transport_identities,
            network_route: self.request.network_route.as_deref(),
        }
        .validate()?;
        self.filesystem.validate_for_token(self.base.as_handle())?;
        self.refused = false;
        Ok(())
    }
}

#[cfg(test)]
#[path = "filesystem_preparation_tests.rs"]
mod tests;
