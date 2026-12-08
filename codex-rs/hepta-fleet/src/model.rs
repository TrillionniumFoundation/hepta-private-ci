use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_paths::HeptaFleetRoot;
use serde::Deserialize;
use serde::Serialize;

use crate::FleetRegistryError;

pub const AGENT_MANIFEST_SCHEMA_VERSION: u32 = 1;
pub const AGENT_STATE_SCHEMA_VERSION: u32 = 1;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct WorkspaceBinding {
    root: PathBuf,
}

impl WorkspaceBinding {
    pub fn new(
        path: impl Into<PathBuf>,
        fleet_root: &HeptaFleetRoot,
    ) -> Result<Self, FleetRegistryError> {
        let path = path.into();
        validate_absolute_normalized(&path, "workspace root")?;
        let canonical = path.canonicalize()?;
        if !same_physical_path_spelling(&path, &canonical) {
            return Err(FleetRegistryError::Invalid(format!(
                "workspace root must be canonical and must not traverse a symlink: {}",
                path.display()
            )));
        }
        if !canonical.is_dir() {
            return Err(FleetRegistryError::Invalid(format!(
                "workspace root is not a directory: {}",
                canonical.display()
            )));
        }

        let fleet = fleet_root.as_path().canonicalize()?;
        if canonical.starts_with(&fleet) || fleet.starts_with(&canonical) {
            return Err(FleetRegistryError::Invalid(
                "workspace root must not overlap the fleet control root".to_string(),
            ));
        }
        Ok(Self { root: canonical })
    }

    pub fn as_path(&self) -> &Path {
        &self.root
    }

    pub(crate) fn validate(&self, fleet_root: &HeptaFleetRoot) -> Result<(), FleetRegistryError> {
        Self::new(self.root.clone(), fleet_root).map(|_| ())
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResourceBudget {
    pub max_concurrent_turns: u16,
    pub memory_limit_mib: u32,
    pub max_tool_processes: u16,
    pub turn_queue_capacity: u32,
}

impl ResourceBudget {
    pub fn local_default() -> Self {
        Self {
            max_concurrent_turns: 2,
            memory_limit_mib: 4_096,
            max_tool_processes: 16,
            turn_queue_capacity: 256,
        }
    }

    pub(crate) fn validate(&self) -> Result<(), FleetRegistryError> {
        if !(1..=32).contains(&self.max_concurrent_turns)
            || !(128..=262_144).contains(&self.memory_limit_mib)
            || !(1..=128).contains(&self.max_tool_processes)
            || !(1..=4_096).contains(&self.turn_queue_capacity)
        {
            return Err(FleetRegistryError::Invalid(
                "resource budget exceeds supported local-agent bounds".to_string(),
            ));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AgentManifest {
    pub schema_version: u32,
    pub agent_id: AgentId,
    pub workspace: WorkspaceBinding,
    pub resources: ResourceBudget,
}

impl AgentManifest {
    pub fn new(
        agent_id: AgentId,
        workspace: WorkspaceBinding,
        resources: ResourceBudget,
    ) -> Result<Self, FleetRegistryError> {
        resources.validate()?;
        Ok(Self {
            schema_version: AGENT_MANIFEST_SCHEMA_VERSION,
            agent_id,
            workspace,
            resources,
        })
    }

    pub(crate) fn validate(&self, fleet_root: &HeptaFleetRoot) -> Result<(), FleetRegistryError> {
        if self.schema_version != AGENT_MANIFEST_SCHEMA_VERSION {
            return Err(FleetRegistryError::Corrupt(format!(
                "unsupported agent manifest schema {}",
                self.schema_version
            )));
        }
        self.workspace.validate(fleet_root)?;
        self.resources.validate()
    }
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AgentLifecycle {
    Stopped,
    Starting,
    Running,
    Draining,
    Failed,
}

impl AgentLifecycle {
    pub(crate) fn can_transition_to(self, next: Self) -> bool {
        matches!(
            (self, next),
            (Self::Stopped, Self::Starting)
                | (Self::Starting, Self::Running | Self::Failed | Self::Stopped)
                | (Self::Running, Self::Draining | Self::Failed)
                | (Self::Draining, Self::Stopped | Self::Failed)
                | (Self::Failed, Self::Starting | Self::Stopped)
        )
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AgentLifecycleState {
    pub schema_version: u32,
    pub agent_id: AgentId,
    pub generation: u64,
    pub lifecycle: AgentLifecycle,
}

impl AgentLifecycleState {
    pub(crate) fn initial(agent_id: AgentId) -> Self {
        Self {
            schema_version: AGENT_STATE_SCHEMA_VERSION,
            agent_id,
            generation: 0,
            lifecycle: AgentLifecycle::Stopped,
        }
    }

    pub(crate) fn successor(&self, lifecycle: AgentLifecycle) -> Result<Self, FleetRegistryError> {
        if !self.lifecycle.can_transition_to(lifecycle) {
            return Err(FleetRegistryError::InvalidTransition {
                agent_id: self.agent_id.clone(),
                current: self.lifecycle,
                requested: lifecycle,
            });
        }
        let generation = self
            .generation
            .checked_add(1)
            .ok_or_else(|| FleetRegistryError::Corrupt("agent generation overflow".to_string()))?;
        Ok(Self {
            schema_version: AGENT_STATE_SCHEMA_VERSION,
            agent_id: self.agent_id.clone(),
            generation,
            lifecycle,
        })
    }
}

fn validate_absolute_normalized(path: &Path, label: &str) -> Result<(), FleetRegistryError> {
    if !path.is_absolute()
        || !path
            .components()
            .any(|component| matches!(component, Component::Normal(_)))
        || path
            .components()
            .any(|component| matches!(component, Component::CurDir | Component::ParentDir))
    {
        return Err(FleetRegistryError::Invalid(format!(
            "{label} must be absolute, normalized, and non-root"
        )));
    }
    Ok(())
}

pub(crate) fn same_physical_path_spelling(requested: &Path, canonical: &Path) -> bool {
    let same_spelling = requested == canonical;
    #[cfg(windows)]
    let same_spelling = same_spelling || windows_canonical_prefix_only(requested, canonical);
    same_spelling
}

#[cfg(windows)]
fn windows_canonical_prefix_only(requested: &Path, canonical: &Path) -> bool {
    use std::os::windows::ffi::OsStrExt as _;
    use std::path::Prefix;

    const VERBATIM_DISK: &[u16] = &[92, 92, 63, 92];
    const VERBATIM_UNC: &[u16] = &[92, 92, 63, 92, 85, 78, 67, 92];
    const UNC: &[u16] = &[92, 92];

    let Some(Component::Prefix(prefix)) = requested.components().next() else {
        return false;
    };
    let (requested_prefix, canonical_prefix) = match prefix.kind() {
        Prefix::Disk(_) => (&[][..], VERBATIM_DISK),
        Prefix::UNC(_, _) => (UNC, VERBATIM_UNC),
        _ => return false,
    };
    // Compare the exact UTF-16 suffix, including case and separators. Resolving
    // the input instead of comparing it would also accept a redirected link.
    let requested: Vec<u16> = requested.as_os_str().encode_wide().collect();
    let canonical: Vec<u16> = canonical.as_os_str().encode_wide().collect();
    matches!(
        (
            requested.strip_prefix(requested_prefix),
            canonical.strip_prefix(canonical_prefix)
        ),
        (Some(requested), Some(canonical)) if requested == canonical
    )
}

#[cfg(all(test, windows))]
mod windows_workspace_tests {
    use super::*;

    #[test]
    fn windows_canonicalization_may_only_change_the_drive_or_unc_prefix() {
        let drive = Path::new(r"C:\temp\workspace");
        let verbatim_drive = Path::new(r"\\?\C:\temp\workspace");
        assert!(windows_canonical_prefix_only(drive, verbatim_drive));
        for other in [
            r"C:\temp\different",
            r"C:\temp\.\workspace",
            r"C:\temp\..\temp\workspace",
            r"D:\temp\workspace",
        ] {
            assert!(!windows_canonical_prefix_only(
                Path::new(other),
                verbatim_drive
            ));
        }
        let verbatim_unc = Path::new(r"\\?\UNC\server\share\workspace");
        assert!(windows_canonical_prefix_only(
            Path::new(r"\\server\share\workspace"),
            verbatim_unc,
        ));
        assert!(!windows_canonical_prefix_only(
            Path::new(r"\\server\other-share\workspace"),
            verbatim_unc,
        ));
        assert!(!windows_canonical_prefix_only(
            Path::new(r"\\.\C:\temp\workspace"),
            verbatim_drive,
        ));
    }

    #[test]
    fn windows_workspace_binding_accepts_a_physical_drive_path() {
        let temp = tempfile::tempdir().expect("private Windows temp root");
        let workspace = temp.path().join("workspace");
        let fleet = temp.path().join("fleet");
        std::fs::create_dir(&workspace).expect("create workspace");
        std::fs::create_dir(&fleet).expect("create fleet root");
        let root = HeptaFleetRoot::parse(fleet).expect("fleet root");
        let binding = WorkspaceBinding::new(workspace.clone(), &root).expect("workspace path");
        assert_eq!(
            binding.as_path(),
            workspace.canonicalize().expect("canonical workspace"),
        );
    }
}
