use std::io::ErrorKind;

use codex_hepta_contracts::AgentId;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

use super::set_mode;
use super::sha256_file;
use crate::AgentManifest;
use crate::FleetRegistry;
use crate::FleetRegistryError;
use crate::ReleaseId;
use crate::ResourceBudget;
use crate::WorkspaceBinding;

#[test]
fn file_digest_matches_sha256_vectors_and_streaming_boundaries() -> Result<(), FleetRegistryError> {
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("program");
    for (bytes, expected) in [
        (
            b"".as_slice(),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        ),
        (
            b"abc".as_slice(),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        ),
    ] {
        std::fs::write(&path, bytes)?;
        assert_eq!(sha256_file(&path)?, expected);
    }
    for length in [1, 55, 56, 63, 64, 65, 65_535, 65_536, 65_537, 131_091] {
        let bytes: Vec<_> = (0_u8..=250).cycle().take(length).collect();
        std::fs::write(&path, &bytes)?;
        let expected: String = Sha256::digest(&bytes)
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        assert_eq!(sha256_file(&path)?, expected, "input length {length}");
    }
    Ok(())
}

#[test]
fn file_digest_preserves_open_and_read_errors() -> Result<(), FleetRegistryError> {
    let temp = tempfile::tempdir()?;
    assert!(matches!(
        sha256_file(&temp.path().join("missing")),
        Err(FleetRegistryError::Io(error)) if error.kind() == ErrorKind::NotFound
    ));
    assert!(matches!(
        sha256_file(temp.path()),
        Err(FleetRegistryError::Io(_))
    ));
    Ok(())
}

#[test]
fn admission_rehashes_same_length_agent_and_matrix_programs() -> Result<(), FleetRegistryError> {
    let temp = tempfile::tempdir()?;
    let root = HeptaFleetRoot::parse(temp.path().join("fleet"))
        .map_err(|error| FleetRegistryError::Invalid(error.to_string()))?;
    let registry = FleetRegistry::initialize(root.clone())?;
    let workspace = temp.path().join("workspace");
    std::fs::create_dir(&workspace)?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
        .map_err(|error| FleetRegistryError::Invalid(error.to_string()))?;
    registry.register(AgentManifest::new(
        agent_id.clone(),
        WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
        ResourceBudget::local_default(),
    )?)?;

    let source = temp.path().join("source-program");
    let original: Vec<_> = (0_u8..=250).cycle().take(/*n*/ 65_537).collect();
    std::fs::write(&source, &original)?;
    let release_id = ReleaseId::parse("streamed-digest-v1")?;
    let installed = registry.install_release_bundle(
        release_id.clone(),
        &source,
        Vec::new(),
        Some(&source),
        Vec::new(),
    )?;
    registry.allow_release(&agent_id, &release_id)?;
    assert_eq!(registry.resolve_release(&agent_id, &release_id)?, installed);

    let matrix_program = &installed.matrixd.as_ref().expect("matrix release").program;
    for program in [&installed.program, matrix_program] {
        let mut changed = original.clone();
        *changed.last_mut().expect("nonempty program") ^= 1;
        set_mode(program, /*mode*/ 0o755)?;
        std::fs::write(program, &changed)?;
        set_mode(program, /*mode*/ 0o555)?;
        assert_eq!(std::fs::metadata(program)?.len(), 65_537);

        assert!(matches!(
            registry.resolve_release(&agent_id, &release_id),
            Err(FleetRegistryError::Corrupt(_))
        ));
        assert!(matches!(
            registry.allow_release(&agent_id, &release_id),
            Err(FleetRegistryError::Corrupt(_))
        ));
        assert!(matches!(
            registry.resolve_release_binding(&agent_id, &release_id),
            Err(FleetRegistryError::Corrupt(_))
        ));
        assert!(matches!(
            FleetRegistry::open_existing(root.clone())?.resolve_release(&agent_id, &release_id),
            Err(FleetRegistryError::Corrupt(_))
        ));

        set_mode(program, /*mode*/ 0o755)?;
        std::fs::write(program, &original)?;
        set_mode(program, /*mode*/ 0o555)?;
        assert_eq!(registry.resolve_release(&agent_id, &release_id)?, installed);
    }
    Ok(())
}
