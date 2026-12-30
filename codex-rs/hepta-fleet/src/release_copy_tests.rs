#[cfg(unix)]
use super::tests::Fixture;
use super::*;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

#[test]
fn readonly_source_is_copied_synced_and_preserved_on_duplicate_install()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let source = temporary.path().join("source-program");
    let content = b"reviewed immutable program bytes";
    std::fs::write(&source, content)?;
    set_mode(&source, /*mode*/ 0o555)?;
    let root = HeptaFleetRoot::parse(temporary.path().join("fleet"))?;
    let registry = FleetRegistry::initialize(root.clone())?;
    let release_id = ReleaseId::parse("readonly-source")?;
    let installed = registry.install_release_bundle(
        release_id.clone(),
        &source,
        Vec::new(),
        Some(&source),
        Vec::new(),
    )?;
    let matrixd = installed.matrixd.as_ref().ok_or("missing matrixd")?;
    let release_root = registry.layout().releases_root().join(release_id.as_str());
    validate_physical_directory(&release_root, /*immutable*/ true)?;
    validate_physical_directory(&release_root.join("bin"), /*immutable*/ true)?;
    let manifest = release_root.join(RELEASE_MANIFEST_FILE);
    validate_immutable_regular_file(&manifest, /*executable*/ false)?;
    let manifest_bytes = std::fs::read(&manifest)?;
    for path in [&source, &installed.program, &matrixd.program] {
        assert_eq!(std::fs::read(path)?, content);
        validate_immutable_regular_file(path, /*executable*/ true)?;
    }
    let reopened = FleetRegistry::open_existing(root)?;
    assert!(matches!(
        reopened.install_release(release_id, &source, Vec::new()),
        Err(FleetRegistryError::Invalid(_))
    ));
    assert_eq!(std::fs::read(&installed.program)?, content);
    assert_eq!(std::fs::read(&matrixd.program)?, content);
    assert_eq!(std::fs::read(&manifest)?, manifest_bytes);
    validate_physical_directory(&release_root, /*immutable*/ true)?;
    // Windows read-only attributes also affect cleanup; restore only fixtures.
    make_tree_removable(
        installed
            .program
            .parent()
            .and_then(Path::parent)
            .ok_or("release root")?,
    );
    set_mode(&source, /*mode*/ 0o700)?;
    Ok(())
}

#[test]
fn unsealed_release_root_is_not_admitted_or_replaced_after_reopen()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let source = temporary.path().join("source-program");
    std::fs::write(&source, b"reviewed immutable program bytes")?;
    set_mode(&source, /*mode*/ 0o555)?;
    let root = HeptaFleetRoot::parse(temporary.path().join("fleet"))?;
    let registry = FleetRegistry::initialize(root.clone())?;
    let workspace = temporary.path().join("workspace");
    std::fs::create_dir(&workspace)?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    registry.register(crate::AgentManifest::new(
        agent_id.clone(),
        crate::WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
        crate::ResourceBudget::local_default(),
    )?)?;
    let release_id = ReleaseId::parse("unsealed-root")?;
    let installed = registry.install_release(release_id.clone(), &source, Vec::new())?;
    registry.allow_release(&agent_id, &release_id)?;
    let release_root = registry.layout().releases_root().join(release_id.as_str());
    let manifest = release_root.join(RELEASE_MANIFEST_FILE);
    let original_manifest = std::fs::read(&manifest)?;
    let original_program = std::fs::read(&installed.program)?;

    // Model a crash after rename but before sealing the final root. Even a
    // digest-bound allowance cannot admit that otherwise complete bundle.
    set_mode(&release_root, /*mode*/ 0o700)?;
    let reopened = FleetRegistry::open_existing(root.clone())?;
    for result in [
        reopened.resolve_release(&agent_id, &release_id).map(|_| ()),
        reopened.allow_release(&agent_id, &release_id),
        reopened
            .resolve_release_binding(&agent_id, &release_id)
            .map(|_| ()),
        reopened.allowed_releases(&agent_id).map(|_| ()),
    ] {
        assert!(matches!(result, Err(FleetRegistryError::Corrupt(_))));
    }
    assert!(matches!(
        reopened.install_release(release_id.clone(), &source, Vec::new()),
        Err(FleetRegistryError::Invalid(_))
    ));
    assert_eq!(std::fs::read(&manifest)?, original_manifest);
    assert_eq!(std::fs::read(&installed.program)?, original_program);
    assert!(is_writable(&std::fs::metadata(&release_root)?));
    assert_eq!(
        reopened
            .load()?
            .agent(&agent_id)
            .ok_or("missing agent")?
            .release_state,
        AgentReleaseState::initial(agent_id.clone())
    );
    // The release-state CAS is metadata persistence, not executable admission.
    // A stored ID must still go through the catalog resolver after recovery.
    let recorded = reopened.compare_and_set_release_state(
        &agent_id,
        /*expected_generation*/ 0,
        Some(release_id.clone()),
        /*previous*/ None,
    )?;
    let reopened = FleetRegistry::open_existing(root)?;
    assert_eq!(
        reopened
            .load()?
            .agent(&agent_id)
            .ok_or("missing agent")?
            .release_state,
        recorded
    );
    assert!(matches!(
        reopened.resolve_release(&agent_id, &release_id),
        Err(FleetRegistryError::Corrupt(_))
    ));
    // The installation API must not silently seal or replace crash residue.
    // Restore permissions only so this test's private fixtures can be removed.
    make_tree_removable(&release_root);
    set_mode(&source, /*mode*/ 0o700)?;
    Ok(())
}

#[test]
fn unsealed_final_name_never_grants_admission_even_after_reopen()
-> Result<(), Box<dyn std::error::Error>> {
    use crate::AgentManifest;
    use crate::ResourceBudget;
    use crate::WorkspaceBinding;

    let temporary = tempfile::tempdir()?;
    let source = temporary.path().join("source-program");
    std::fs::write(&source, b"sealed program bytes")?;
    let root = HeptaFleetRoot::parse(temporary.path().join("fleet"))?;
    let registry = FleetRegistry::initialize(root.clone())?;
    let workspace = temporary.path().join("workspace");
    std::fs::create_dir(&workspace)?;
    let workspace = workspace.canonicalize()?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let record = registry.register(AgentManifest::new(
        agent.clone(),
        WorkspaceBinding::new(workspace, &root)?,
        ResourceBudget::local_default(),
    )?)?;
    let release_id = ReleaseId::parse("sealed-publication")?;
    let installed = registry.install_release(release_id.clone(), &source, Vec::new())?;
    registry.allow_release(&agent, &release_id)?;
    let binding = registry.resolve_release_binding(&agent, &release_id)?;
    let state = registry.load()?;
    let marker = allowance_path(record.layout.releases_root(), &release_id);
    let marker_bytes = std::fs::read(&marker)?;
    let final_root = registry.layout().releases_root().join(release_id.as_str());

    // Model the post-rename/pre-seal residue without granting a repair API.
    // Even a pre-existing allow marker cannot make this name admissible.
    set_mode(&final_root, /*mode*/ 0o755)?;
    validate_immutable_regular_file(&installed.program, /*executable*/ true)?;
    let reopened = FleetRegistry::open_existing(root)?;
    for owner in [&registry, &reopened] {
        assert!(matches!(
            resolve_catalog_release(owner.layout().releases_root(), &release_id),
            Err(FleetRegistryError::Corrupt(_))
        ));
        assert!(matches!(
            owner.resolve_release_binding(&agent, &release_id),
            Err(FleetRegistryError::Corrupt(_))
        ));
        assert!(matches!(
            owner.allow_release(&agent, &release_id),
            Err(FleetRegistryError::Corrupt(_))
        ));
        assert!(matches!(
            owner.install_release(release_id.clone(), &source, Vec::new()),
            Err(FleetRegistryError::Invalid(_))
        ));
        assert_eq!(owner.load()?, state);
        assert_eq!(std::fs::read(&marker)?, marker_bytes);
    }
    // Fixture-only restoration; production errors never auto-seal residue.
    set_mode(&final_root, /*mode*/ 0o555)?;
    sync_directory(&final_root)?;
    sync_directory(reopened.layout().releases_root())?;
    assert_eq!(reopened.resolve_release(&agent, &release_id)?, installed);
    assert_eq!(
        reopened.resolve_release_binding(&agent, &release_id)?,
        binding
    );
    reopened.revoke_release(&agent, &release_id)?;
    assert!(reopened.resolve_release(&agent, &release_id).is_err());
    make_tree_removable(&final_root);
    Ok(())
}

#[cfg(unix)]
#[test]
fn unsealed_release_root_cannot_be_resolved_or_first_allowed_after_reopen()
-> Result<(), FleetRegistryError> {
    let fixture = Fixture::new()?;
    let release_id = ReleaseId::parse("interrupted-publication")?;
    let installed =
        fixture
            .registry
            .install_release(release_id.clone(), &fixture.source, Vec::new())?;
    let catalog = fixture.registry.layout().releases_root();
    let release_root = catalog.join(release_id.as_str());
    let manifest = release_root.join(RELEASE_MANIFEST_FILE);
    let before = std::fs::read(&manifest)?;
    // Model interruption after rename but before sealing the private root.
    set_mode(&release_root, /*mode*/ 0o700)?;
    let reopened = FleetRegistry::open_existing(fixture.root.clone())?;
    assert!(matches!(
        resolve_catalog_release(catalog, &release_id),
        Err(FleetRegistryError::Corrupt(_))
    ));
    assert!(matches!(
        reopened.allow_release(&fixture.first, &release_id),
        Err(FleetRegistryError::Corrupt(_))
    ));
    assert!(
        !allowance_path(
            reopened.layout().agent(&fixture.first).releases_root(),
            &release_id,
        )
        .exists()
    );
    set_mode(&release_root, /*mode*/ 0o555)?;
    sync_directory(&release_root)?;
    sync_directory(catalog)?;
    assert_eq!(std::fs::read(&manifest)?, before);
    reopened.allow_release(&fixture.first, &release_id)?;
    assert_eq!(
        reopened.resolve_release(&fixture.first, &release_id)?,
        installed
    );
    make_tree_removable(&release_root);
    Ok(())
}
