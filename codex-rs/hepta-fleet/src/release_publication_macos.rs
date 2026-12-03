//! Exclusive publication and descriptor-bound sealing for a Darwin release.

use std::fs::File;
use std::fs::Metadata;
use std::fs::Permissions;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

use rustix::fs::Mode;
use rustix::fs::OFlags;
use rustix::fs::RenameFlags;

use super::FleetRegistryError;
use super::ReleaseId;

#[derive(Debug, Eq, PartialEq)]
struct Identity {
    device: u64,
    inode: u64,
    owner: u32,
}

impl Identity {
    fn from_directory(metadata: &Metadata) -> Result<Self, FleetRegistryError> {
        if !metadata.file_type().is_dir() {
            return Err(corrupt(
                "release publication path is not a physical directory",
            ));
        }
        Ok(Self {
            device: metadata.dev(),
            inode: metadata.ino(),
            owner: metadata.uid(),
        })
    }
}

fn corrupt(message: &str) -> FleetRegistryError {
    FleetRegistryError::Corrupt(message.to_string())
}

pub(super) struct Publication<'a> {
    catalog_path: &'a Path,
    stage_path: &'a Path,
    catalog: File,
    stage: File,
    catalog_identity: Identity,
    stage_identity: Identity,
}

impl<'a> Publication<'a> {
    pub(super) fn create(
        catalog_path: &'a Path,
        stage_path: &'a Path,
    ) -> Result<Self, FleetRegistryError> {
        if stage_path.parent() != Some(catalog_path) {
            return Err(corrupt("staging directory is outside the release catalog"));
        }
        let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
        let catalog = File::from(
            rustix::fs::open(catalog_path, flags, Mode::empty()).map_err(std::io::Error::from)?,
        );
        let catalog_identity = Identity::from_directory(&catalog.metadata()?)?;
        if Identity::from_directory(&std::fs::symlink_metadata(catalog_path)?)? != catalog_identity
        {
            return Err(corrupt(
                "release catalog no longer names its opened directory",
            ));
        }
        let name = stage_path
            .file_name()
            .ok_or_else(|| corrupt("staging name is missing"))?;
        rustix::fs::mkdirat(&catalog, name, Mode::RUSR | Mode::WUSR | Mode::XUSR)
            .map_err(std::io::Error::from)?;
        let stage = File::from(
            rustix::fs::openat(&catalog, name, flags, Mode::empty())
                .map_err(std::io::Error::from)?,
        );
        let stage_identity = Identity::from_directory(&stage.metadata()?)?;
        let publication = Self {
            catalog_path,
            stage_path,
            catalog,
            stage,
            catalog_identity,
            stage_identity,
        };
        publication.verify_path(stage_path, /*mode*/ 0o700)?;
        Ok(publication)
    }

    fn verify_path(&self, path: &Path, mode: u32) -> Result<(), FleetRegistryError> {
        if path.parent() != Some(self.catalog_path)
            || Identity::from_directory(&self.catalog.metadata()?)? != self.catalog_identity
            || Identity::from_directory(&std::fs::symlink_metadata(self.catalog_path)?)?
                != self.catalog_identity
        {
            return Err(corrupt("release catalog binding changed"));
        }
        let opened = self.stage.metadata()?;
        let named = std::fs::symlink_metadata(path)?;
        if Identity::from_directory(&opened)? != self.stage_identity
            || Identity::from_directory(&named)? != self.stage_identity
            || opened.mode() & 0o7777 != mode
            || named.mode() & 0o7777 != mode
        {
            return Err(corrupt(
                "release publication directory identity or mode changed",
            ));
        }
        Ok(())
    }

    fn publish_unsealed(&self, destination: &Path) -> Result<(), FleetRegistryError> {
        self.verify_path(self.stage_path, /*mode*/ 0o700)?;
        if destination.parent() != Some(self.catalog_path) {
            return Err(corrupt("release destination is outside the catalog"));
        }
        let source_name = self
            .stage_path
            .file_name()
            .ok_or_else(|| corrupt("staging name is missing"))?;
        let destination_name = destination
            .file_name()
            .ok_or_else(|| corrupt("release name is missing"))?;
        // Darwin uses RENAME_EXCL. A failed exclusive rename must never fall
        // back to a clobbering rename or a pathname permission change.
        rustix::fs::renameat_with(
            &self.catalog,
            source_name,
            &self.catalog,
            destination_name,
            RenameFlags::NOREPLACE,
        )
        .map_err(std::io::Error::from)?;
        self.verify_path(destination, /*mode*/ 0o700)
    }

    fn seal(&self, destination: &Path) -> Result<(), FleetRegistryError> {
        self.verify_path(destination, /*mode*/ 0o700)?;
        self.stage.set_permissions(Permissions::from_mode(0o555))?;
        self.stage.sync_all()?;
        self.catalog.sync_all()?;
        self.verify_path(destination, /*mode*/ 0o555)
    }

    pub(super) fn publish(
        &self,
        destination: &Path,
        release_id: &ReleaseId,
    ) -> Result<(), FleetRegistryError> {
        self.verify_path(self.stage_path, /*mode*/ 0o700)?;
        super::resolve_release_contents(self.stage_path, release_id, /*allow_legacy*/ false)?;
        self.publish_unsealed(destination)?;
        super::resolve_release_contents(destination, release_id, /*allow_legacy*/ false)?;
        self.seal(destination)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    use super::super::AGENTD_RELEASE_PROGRAM;
    use super::super::RELEASE_MANIFEST_FILE;
    use super::super::RELEASE_METADATA_SCHEMA_VERSION;
    use super::super::ReleaseMetadata;
    use super::super::ReleaseProgramMetadata;
    use super::super::resolve_catalog_release;
    use super::super::sha256_file;
    use super::super::write_new_json;

    #[test]
    fn publication_checks_complete_manifest_before_sealing() -> Result<(), FleetRegistryError> {
        let catalog = tempfile::tempdir()?;
        let stage = catalog.path().join("stage");
        let release_id = ReleaseId::parse("agentd-v2")?;
        let destination = catalog.path().join(release_id.as_str());
        let publication = Publication::create(catalog.path(), &stage)?;
        assert!(publication.publish(&destination, &release_id).is_err());
        assert!(stage.is_dir());
        assert!(!destination.exists());

        let bin = stage.join("bin");
        std::fs::create_dir(&bin)?;
        let program = stage.join(AGENTD_RELEASE_PROGRAM);
        std::fs::write(&program, b"fixture payload")?;
        std::fs::set_permissions(&program, Permissions::from_mode(0o555))?;
        std::fs::set_permissions(&bin, Permissions::from_mode(0o555))?;
        let manifest = stage.join(RELEASE_MANIFEST_FILE);
        write_new_json(
            &manifest,
            &ReleaseMetadata {
                schema_version: RELEASE_METADATA_SCHEMA_VERSION,
                release_id: release_id.clone(),
                agentd: ReleaseProgramMetadata {
                    program_relative_path: AGENTD_RELEASE_PROGRAM.into(),
                    program_sha256: sha256_file(&program)?,
                    program_size_bytes: std::fs::metadata(&program)?.len(),
                    args: Vec::new(),
                },
                matrixd: None,
            },
        )?;
        std::fs::set_permissions(&manifest, Permissions::from_mode(0o444))?;

        publication.publish(&destination, &release_id)?;
        let registered = resolve_catalog_release(catalog.path(), &release_id)?;
        assert_eq!(registered.program, destination.join(AGENTD_RELEASE_PROGRAM));

        super::super::make_tree_removable(&destination);
        Ok(())
    }

    #[test]
    fn exclusive_publication_preserves_an_occupied_slot_and_seals_only_its_own_directory()
    -> Result<(), FleetRegistryError> {
        let catalog = tempfile::tempdir()?;
        let stage = catalog.path().join("stage");
        let occupied = catalog.path().join("occupied");
        let fresh = catalog.path().join("new-release");
        let publication = Publication::create(catalog.path(), &stage)?;
        std::fs::create_dir(&occupied)?;
        let occupied_before = std::fs::symlink_metadata(&occupied)?;
        assert!(publication.publish_unsealed(&occupied).is_err());
        assert_eq!(
            Identity::from_directory(&std::fs::symlink_metadata(&occupied)?)?,
            Identity::from_directory(&occupied_before)?
        );
        assert_eq!(
            std::fs::symlink_metadata(&occupied)?.mode(),
            occupied_before.mode()
        );
        assert!(stage.is_dir());

        publication.publish_unsealed(&fresh)?;
        assert!(super::super::validate_physical_directory(&fresh, /*immutable*/ true).is_err());
        publication.seal(&fresh)?;
        super::super::validate_physical_directory(&fresh, /*immutable*/ true)?;
        publication
            .stage
            .set_permissions(Permissions::from_mode(0o700))?;
        Ok(())
    }
}
