//! Source held-reader APIs composed with the current catalog validators.
//! Default readers retain full validation and use the same allowance publisher.

use super::*;

impl FleetRegistry {
    /// Read only immutable catalog bytes; this creates no allowance or receipt.
    pub fn prevalidate_release(&self, release_id: &ReleaseId) -> Result<(), FleetRegistryError> {
        resolve_catalog_release_with_manifest(self, release_id, /*defer_cold_read*/ false)
            .map(|_| ())
    }

    /// Revalidate physical catalog identity before configuration publication.
    /// Changed or evicted root-custody facts require an independent full read.
    /// Ordinary user installations retain the original full-byte validation.
    pub fn allow_prevalidated_release(
        &self,
        agent_id: &AgentId,
        release_id: &ReleaseId,
    ) -> Result<(), FleetRegistryError> {
        let record = self.load()?.agent(agent_id).cloned().ok_or_else(|| {
            FleetRegistryError::Invalid(format!("unknown fleet agent {agent_id}"))
        })?;
        let (_, manifest_sha256) =
            resolve_catalog_release_with_manifest(self, release_id, /*defer_cold_read*/ true)?;
        let allowance = ReleaseAllowance {
            schema_version: RELEASE_METADATA_SCHEMA_VERSION,
            agent_id: agent_id.clone(),
            release_id: release_id.clone(),
            manifest_sha256,
        };
        publish_release_allowance(
            record.layout.releases_root(),
            agent_id,
            release_id,
            &allowance,
        )
    }
}

pub(super) fn resolve_catalog_release_with_manifest(
    registry: &FleetRegistry,
    release_id: &ReleaseId,
    defer_cold_read: bool,
) -> Result<(RegisteredRelease, String), FleetRegistryError> {
    resolve_catalog_release_with_programs(registry, release_id, |program, metadata, manifest| {
        let digest = if defer_cold_read {
            registry
                .release_digests
                .sha256_prevalidated(program, manifest)?
        } else {
            registry.release_digests.sha256(program, manifest)?
        };
        if digest != metadata.program_sha256 {
            return Err(FleetRegistryError::Corrupt(format!(
                "release {release_id} program differs from immutable metadata"
            )));
        }
        Ok(())
    })
}

pub(super) fn resolve_catalog_release_with_programs(
    registry: &FleetRegistry,
    release_id: &ReleaseId,
    mut verify_program: impl FnMut(
        &Path,
        &ReleaseProgramMetadata,
        &crate::registry::ManifestRead,
    ) -> Result<(), FleetRegistryError>,
) -> Result<(RegisteredRelease, String), FleetRegistryError> {
    let catalog_root = registry.layout().releases_root();
    validate_physical_directory(catalog_root, /*immutable*/ false)?;
    let release_root = catalog_root.join(release_id.as_str());
    validate_physical_directory(&release_root, /*immutable*/ true)?;
    let (release, manifest) = resolve_release_contents_with_context(
        &release_root,
        release_id,
        /*allow_legacy*/ true,
        |manifest_path| {
            let manifest = registry
                .release_digests
                .manifest(manifest_path, MAX_RELEASE_MANIFEST_BYTES)?;
            let metadata: CatalogReleaseMetadata = serde_json::from_slice(&manifest.bytes)
                .map_err(|error| {
                    FleetRegistryError::Corrupt(format!("invalid release JSON: {error}"))
                })?;
            Ok((metadata, manifest))
        },
        |root, metadata, id, manifest| {
            let program = root.join(&metadata.program_relative_path);
            validate_immutable_regular_file(&program, /*executable*/ true)?;
            if std::fs::metadata(&program)?.len() != metadata.program_size_bytes {
                return Err(FleetRegistryError::Corrupt(format!(
                    "release {id} program differs from immutable metadata"
                )));
            }
            verify_program(&program, metadata, manifest)?;
            Ok(program)
        },
    )?;
    #[cfg(unix)]
    manifest.verify_current()?;
    Ok((release, manifest.sha256))
}
