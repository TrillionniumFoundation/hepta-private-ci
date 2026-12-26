//! Read-only validation of independently enrolled rollback-domain evidence.
//!
//! The expected profile digest must come from the target-host qualification
//! authority. This API checks the pinned descriptor, current opened identities
//! and the declared snapshot separation; it does not discover physical snapshot
//! domains, initialize an owner, or grant deployment/runtime authority.

use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;

use crate::AgentdError;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlasticityPathIdentityV1 {
    pub logical_name: String,
    pub path: PathBuf,
    pub exists: bool,
    pub device_id: u64,
    pub inode: u64,
    pub link_count: u64,
    pub parent_device_id: u64,
    pub parent_inode: u64,
    pub mount_identity_digest: Digest32,
    pub snapshot_identity_digest: Option<Digest32>,
    pub identity_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PlasticityRollbackDomainReceiptV1 {
    pub descriptor_digest: Digest32,
    pub paths: Vec<PlasticityPathIdentityV1>,
    pub parameter_domains_independent: bool,
    pub topology_domains_independent: bool,
    pub receipt_digest: Digest32,
}

/// Validate an independently pinned profile against the exact current process
/// descriptor. Every selected neuron segment and an optional terminal journal
/// must be covered. A receipt reports consistency with the supplied host evidence;
/// it is not an independent measurement of physical rollback isolation.
pub fn verify_plasticity_rollback_domain_profile_v1(
    descriptor_path: &Path,
    expected_descriptor_digest: Digest32,
    profile_path: &Path,
    expected_profile_digest: Digest32,
) -> Result<PlasticityRollbackDomainReceiptV1, AgentdError> {
    #[cfg(unix)]
    {
        platform::verify(
            descriptor_path,
            expected_descriptor_digest,
            profile_path,
            expected_profile_digest,
        )
    }
    #[cfg(not(unix))]
    {
        let _ = (
            descriptor_path,
            expected_descriptor_digest,
            profile_path,
            expected_profile_digest,
        );
        Err(AgentdError::Invalid(
            "plasticity rollback-domain identity qualification requires a supported Unix host"
                .into(),
        ))
    }
}

#[cfg(unix)]
mod platform {
    use std::collections::BTreeMap;
    use std::fs::File;
    use std::os::unix::fs::MetadataExt;
    use std::str::FromStr;

    use rustix::fs::AtFlags;
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use serde::Deserialize;

    use super::super::DESCRIPTOR_SCHEMA;
    use super::super::MAX_DESCRIPTOR_BYTES;
    use super::super::ProcessBootstrapDescriptorV1;
    use super::super::RegistryOpenModeV1;
    use super::super::invalid;
    use super::super::process_files;
    use super::super::process_iteration::IterationJournalOpenModeV1;
    use super::super::select_neuron_segments_v1;
    use super::super::validate_process_path_separation;
    use super::super::verify_descriptor_bytes;
    use super::AgentdError;
    use super::Digest32;
    use super::Path;
    use super::PlasticityPathIdentityV1;
    use super::PlasticityRollbackDomainReceiptV1;

    const MAX_PROFILE_BYTES: u64 = 262_144;
    const PROFILE_SCHEMA: &str = "hepta.agentd.plasticity-rollback-domain.v1";

    #[derive(Debug, Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Profile {
        schema: String,
        descriptor_digest: String,
        paths: Vec<ProfilePath>,
    }

    #[derive(Debug, Deserialize)]
    #[serde(deny_unknown_fields)]
    struct ProfilePath {
        logical_name: String,
        device_id: u64,
        mount_identity_digest: String,
        snapshot_identity_digest: String,
    }

    pub(super) fn verify(
        descriptor_path: &Path,
        expected_descriptor_digest: Digest32,
        profile_path: &Path,
        expected_profile_digest: Digest32,
    ) -> Result<PlasticityRollbackDomainReceiptV1, AgentdError> {
        let descriptor_bytes = process_files::read_bounded(
            descriptor_path,
            MAX_DESCRIPTOR_BYTES,
            "plasticity bootstrap descriptor",
        )?;
        verify_descriptor_bytes(&descriptor_bytes, expected_descriptor_digest)?;
        let descriptor: ProcessBootstrapDescriptorV1 = serde_json::from_slice(&descriptor_bytes)?;
        if descriptor.schema != DESCRIPTOR_SCHEMA {
            return invalid("plasticity bootstrap descriptor schema mismatch");
        }
        let profile_bytes = process_files::read_bounded(
            profile_path,
            MAX_PROFILE_BYTES,
            "plasticity rollback-domain profile",
        )?;
        if expected_profile_digest.is_zero()
            || Digest32::of_bytes(&profile_bytes) != expected_profile_digest
        {
            return invalid("plasticity rollback-domain profile digest mismatch");
        }
        let profile: Profile = serde_json::from_slice(&profile_bytes)?;
        if profile.schema != PROFILE_SCHEMA
            || Digest32::from_str(&profile.descriptor_digest).ok()
                != Some(expected_descriptor_digest)
        {
            return invalid("plasticity rollback-domain profile context mismatch");
        }
        let mut expected = BTreeMap::new();
        for path in &profile.paths {
            if expected.insert(path.logical_name.as_str(), path).is_some() {
                return invalid("rollback-domain profile repeats a logical path");
            }
        }
        let segments = select_neuron_segments_v1(
            descriptor.neuron.journal_path.as_deref(),
            descriptor.neuron.max_records,
            descriptor.neuron.segment_chain.as_deref(),
        )?;
        validate_process_path_separation(&descriptor, &segments)?;
        let mut entries = vec![
            (
                "artifact_registry".to_string(),
                descriptor.artifacts.path.as_path(),
                true,
            ),
            (
                "learning_ledger".to_string(),
                descriptor.ledger.path.as_path(),
                true,
            ),
            (
                "ndu_journal".to_string(),
                descriptor.ndu.journal_path.as_path(),
                true,
            ),
        ];
        for (index, segment) in segments.iter().enumerate() {
            let name = if segments.len() == 1 {
                "neuron_journal".to_string()
            } else {
                format!("neuron_journal:{index}")
            };
            entries.push((name, segment.journal_path.as_path(), true));
        }
        for (name, registry) in [
            ("parameter", &descriptor.parameter_registry),
            ("topology", &descriptor.topology_registry),
        ] {
            let required = registry.mode != RegistryOpenModeV1::BootstrapNew;
            entries.push((
                format!("{name}_registry"),
                registry.registry_path.as_path(),
                required,
            ));
            entries.push((
                format!("{name}_anchor"),
                registry.anchor_path.as_path(),
                required,
            ));
        }
        if let Some(journal) = &descriptor.iteration_journal {
            entries.push((
                "iteration_journal".to_string(),
                journal.path.as_path(),
                journal.mode != IterationJournalOpenModeV1::BootstrapNew,
            ));
        }
        if expected.len() != entries.len() {
            return invalid("rollback-domain profile path set is incomplete or unexpected");
        }
        let mut paths = Vec::with_capacity(entries.len());
        for (name, path, required) in entries {
            let expected = expected.get(name.as_str()).ok_or_else(|| {
                AgentdError::Invalid(format!("rollback-domain profile omits {name}"))
            })?;
            paths.push(inspect_path(&name, path, required, expected)?);
        }
        let by_name = paths
            .iter()
            .map(|path| (path.logical_name.as_str(), path))
            .collect::<BTreeMap<_, _>>();
        let parameter = independent(by_name["parameter_registry"], by_name["parameter_anchor"]);
        let topology = independent(by_name["topology_registry"], by_name["topology_anchor"]);
        if !parameter || !topology {
            return invalid(
                "proposal registry and anchor lack independent enrolled snapshot identities",
            );
        }
        let mut bytes = b"hepta.agentd.plasticity-rollback-domain-receipt.v1\0".to_vec();
        bytes.extend_from_slice(expected_descriptor_digest.as_array());
        for path in &paths {
            bytes.extend_from_slice(path.identity_digest.as_array());
        }
        bytes.push(u8::from(parameter));
        bytes.push(u8::from(topology));
        Ok(PlasticityRollbackDomainReceiptV1 {
            descriptor_digest: expected_descriptor_digest,
            paths,
            parameter_domains_independent: parameter,
            topology_domains_independent: topology,
            receipt_digest: Digest32::of_bytes(&bytes),
        })
    }

    fn inspect_path(
        name: &str,
        path: &Path,
        required: bool,
        expected: &ProfilePath,
    ) -> Result<PlasticityPathIdentityV1, AgentdError> {
        let (directory, leaf) = process_files::open_parent(path)?;
        let parent = directory.metadata()?;
        let opened = rustix::fs::openat(
            &directory,
            leaf.as_os_str(),
            OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map(File::from)
        .map_err(std::io::Error::from);
        let (exists, device_id, inode, link_count) = match opened {
            Ok(file) => {
                let metadata = file.metadata()?;
                if !metadata.is_file() || metadata.nlink() != 1 {
                    return invalid(&format!("{name} must have one regular file identity"));
                }
                let identity = rustix::fs::fstat(&file).map_err(std::io::Error::from)?;
                let entry =
                    rustix::fs::statat(&directory, leaf.as_os_str(), AtFlags::SYMLINK_NOFOLLOW)
                        .map_err(std::io::Error::from)?;
                if identity.st_dev != entry.st_dev || identity.st_ino != entry.st_ino {
                    return invalid(&format!("{name} changed identity during observation"));
                }
                (true, metadata.dev(), metadata.ino(), metadata.nlink())
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound && !required => {
                (false, parent.dev(), 0, 0)
            }
            Err(error) => return Err(error.into()),
        };
        let parent_path = path
            .parent()
            .ok_or_else(|| AgentdError::Invalid(format!("{name} has no parent")))?;
        let mut mount_bytes = b"hepta.agentd.plasticity-mount-identity.v1\0".to_vec();
        mount_bytes.extend_from_slice(&parent.dev().to_be_bytes());
        mount_bytes.extend_from_slice(&parent.ino().to_be_bytes());
        mount_bytes.extend_from_slice(parent_path.as_os_str().as_encoded_bytes());
        let mount_identity_digest = Digest32::of_bytes(&mount_bytes);
        let snapshot = Digest32::from_str(&expected.snapshot_identity_digest)
            .map_err(|error| AgentdError::Invalid(format!("invalid snapshot identity: {error}")))?;
        if snapshot.is_zero()
            || expected.device_id != device_id
            || Digest32::from_str(&expected.mount_identity_digest).ok()
                != Some(mount_identity_digest)
        {
            return invalid(&format!(
                "{name} does not match its enrolled rollback-domain profile"
            ));
        }
        let mut identity_bytes = b"hepta.agentd.plasticity-path-identity.v1\0".to_vec();
        identity_bytes.extend_from_slice(name.as_bytes());
        identity_bytes.extend_from_slice(path.as_os_str().as_encoded_bytes());
        identity_bytes.push(u8::from(exists));
        for value in [device_id, inode, link_count, parent.dev(), parent.ino()] {
            identity_bytes.extend_from_slice(&value.to_be_bytes());
        }
        identity_bytes.extend_from_slice(mount_identity_digest.as_array());
        identity_bytes.push(1);
        identity_bytes.extend_from_slice(snapshot.as_array());
        Ok(PlasticityPathIdentityV1 {
            logical_name: name.to_string(),
            path: path.to_path_buf(),
            exists,
            device_id,
            inode,
            link_count,
            parent_device_id: parent.dev(),
            parent_inode: parent.ino(),
            mount_identity_digest,
            snapshot_identity_digest: Some(snapshot),
            identity_digest: Digest32::of_bytes(&identity_bytes),
        })
    }

    fn independent(registry: &PlasticityPathIdentityV1, anchor: &PlasticityPathIdentityV1) -> bool {
        if registry.exists
            && anchor.exists
            && registry.device_id == anchor.device_id
            && registry.inode == anchor.inode
        {
            return false;
        }
        match (
            registry.snapshot_identity_digest,
            anchor.snapshot_identity_digest,
        ) {
            (Some(registry), Some(anchor)) => registry != anchor,
            (None, _) | (_, None) => false,
        }
    }
}

#[cfg(all(test, unix))]
#[path = "plasticity_rollback_domain_tests.rs"]
mod tests;
