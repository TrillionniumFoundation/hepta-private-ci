//! Held byte facts never bypass the current per-Agent admission frontier.

use std::os::unix::fs::symlink;

use pretty_assertions::assert_eq;

use super::*;

#[test]
fn prepared_and_pinned_readers_reject_all_retained_revocation_entries()
-> Result<(), Box<dyn std::error::Error>> {
    for marker_kind in ["directory", "dangling", "looping"] {
        for reopen in [false, true] {
            let fixture = ReleaseFixture::new()?;
            let agent = fixture.allow_agent()?;
            let release_id = &fixture.release.release_id;
            let prepared = fixture.registry.prepare_release_for_launch(release_id)?;
            let pinned = fixture
                .registry
                .prevalidate_release_for_launch(release_id)?;
            let snapshot = fixture.registry.load()?;
            let record = snapshot.agent(&agent).ok_or("registered agent missing")?;
            let marker = revocation_path(record.layout.releases_root(), release_id);
            let missing = fixture._temporary.path().join("missing-revocation");
            match marker_kind {
                "directory" => std::fs::create_dir(&marker)?,
                "dangling" => symlink(&missing, &marker)?,
                "looping" => symlink(&marker, &marker)?,
                _ => unreachable!(),
            }
            let registry = if reopen {
                FleetRegistry::open_existing(fixture.registry.layout().fleet_root().clone())?
            } else {
                fixture.registry.clone()
            };

            assert!(matches!(
                registry
                    .resolve_release_descriptor_from_prepared_read(&agent, release_id, &prepared,),
                Err(FleetRegistryError::ReleaseRevoked { .. })
            ));
            assert!(matches!(
                registry.resolve_release_descriptor_from_read_pin(&agent, release_id, &pinned),
                Err(FleetRegistryError::ReleaseRevoked { .. })
            ));
            assert!(matches!(
                registry.verify_prepared_release_for_launch(&agent, release_id, prepared),
                Err(FleetRegistryError::ReleaseRevoked { .. })
            ));
            assert!(matches!(
                registry.resolve_release_binding(&agent, release_id),
                Err(FleetRegistryError::ReleaseRevoked { .. })
            ));
            assert!(registry.allowed_releases(&agent)?.is_empty());

            match marker_kind {
                "directory" => assert!(std::fs::symlink_metadata(&marker)?.is_dir()),
                "dangling" => assert_eq!(std::fs::read_link(&marker)?, missing),
                "looping" => assert_eq!(std::fs::read_link(&marker)?, marker),
                _ => unreachable!(),
            }
            assert!(!missing.exists());
        }
    }
    Ok(())
}

#[test]
fn prevalidated_allowance_rejects_existing_dangling_entry_without_replacement()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = ReleaseFixture::new()?;
    let agent = fixture.allow_agent()?;
    let release_id = &fixture.release.release_id;
    let snapshot = fixture.registry.load()?;
    let record = snapshot.agent(&agent).ok_or("registered agent missing")?;
    let marker = allowance_path(record.layout.releases_root(), release_id);
    std::fs::remove_file(&marker)?;
    let missing = fixture._temporary.path().join("missing-allowance");
    symlink(&missing, &marker)?;
    fixture.registry.prevalidate_release(release_id)?;

    assert!(matches!(
        fixture
            .registry
            .allow_prevalidated_release(&agent, release_id),
        Err(FleetRegistryError::Corrupt(_))
    ));
    assert!(matches!(
        fixture.registry.resolve_release(&agent, release_id),
        Err(FleetRegistryError::Corrupt(_))
    ));
    assert_eq!(std::fs::read_link(&marker)?, missing);
    assert!(!missing.exists());
    Ok(())
}
