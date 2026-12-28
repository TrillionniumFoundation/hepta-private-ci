//! Original Registry/lock behavior; the privileged test opens a real fresh DB.

use super::*;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::WorkspaceBinding;
use pretty_assertions::assert_eq;

fn original_config(parent: &Path) -> anyhow::Result<(tempfile::TempDir, AgentdConfig)> {
    let temporary = tempfile::tempdir_in(parent)?;
    let fleet = HeptaFleetRoot::parse(temporary.path().join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = temporary.path().join("workspace");
    std::fs::create_dir(&workspace)?;
    let agent = AgentId::parse("019a2a19-0000-7000-8000-000000000006")?;
    let record = registry.register(AgentManifest::new(
        agent.clone(),
        WorkspaceBinding::new(workspace.clone(), &fleet)?,
        ResourceBudget::local_default(),
    )?)?;
    let starting = registry.compare_and_transition(
        &agent,
        record.lifecycle.generation,
        AgentLifecycle::Starting,
    )?;
    let config = AgentdConfig::load(
        fleet.as_path().to_owned(),
        agent,
        starting.generation,
        record.layout.home_root().to_owned(),
        record.layout.run_root().to_owned(),
        record.layout.home_root().to_owned(),
        workspace,
    )?;
    Ok((temporary, config))
}

#[test]
fn root_handoff_rejects_zero_uid_or_gid_without_releasing_a_runtime() {
    for (uid, gid) in [(0, 60001), (60001, 0), (0, 0)] {
        let parent = tempfile::tempdir().unwrap();
        let (_temporary, config) = original_config(parent.path()).unwrap();
        let error = config.prepare_root_handoff(uid, gid).err().unwrap();
        assert!(
            matches!(error, AgentdError::Invalid(message) if message.contains("dedicated non-Root UID/GID"))
        );
    }
}

#[tokio::test]
#[ignore = "explicit actual Root original Registry, file lock and SQLite preparation"]
async fn original_root_preparation_releases_same_lock_for_fresh_owner_without_changing_registry() {
    // SAFETY: geteuid only reads this process's actual kernel credential.
    assert_eq!(unsafe { libc::geteuid() }, 0);
    let parent =
        std::env::var_os("HEPTA_CHECKPOINT_TEST_ROOT").expect("explicit private Root test parent");
    let (_temporary, config) = original_config(Path::new(&parent)).unwrap();
    let identity = config.identity().clone();
    let before = config.registry.load_agent(&identity.agent_id).unwrap();
    let contender = OpenOptions::new()
        .read(true)
        .write(true)
        .open(identity.layout.writer_lock())
        .unwrap();
    assert!(
        contender.try_lock().is_err(),
        "the original constructor still owns its actual lock"
    );
    let prepared = config
        .prepare_root_handoff(/*expected_uid*/ 60001, /*expected_gid*/ 60001)
        .unwrap();
    assert_eq!(prepared.identity(), &identity);
    assert_eq!(
        prepared
            .config
            .registry
            .load_agent(&identity.agent_id)
            .unwrap(),
        before
    );
    contender.try_lock().unwrap();
    contender.unlock().unwrap();
    let registered = crate::HostAuthorityRegisteredIdentity {
        agent_id: identity.agent_id.clone(),
        spawn_generation: identity.spawn_generation,
        fleet_root: identity.fleet_root.clone(),
        workspace: identity.workspace.clone(),
        resources: identity.resources.clone(),
    };
    let fresh = crate::FreshHostCognitiveState::prepare(&registered)
        .await
        .unwrap();
    assert!(
        contender.try_lock().is_err(),
        "Root fresh factory now owns the same original lock"
    );
    assert_eq!(
        prepared
            .config
            .registry
            .load_agent(&identity.agent_id)
            .unwrap(),
        before
    );
    drop(fresh);
    contender.try_lock().unwrap();
    contender.unlock().unwrap();
    let metadata = prepared.config._writer_lock.metadata().unwrap();
    let path = std::fs::symlink_metadata(identity.layout.writer_lock()).unwrap();
    assert_eq!((metadata.dev(), metadata.ino()), (path.dev(), path.ino()));
    assert_eq!((metadata.uid(), metadata.mode() & 0o7777), (0, 0o600));
    assert_eq!(
        std::fs::metadata(identity.layout.run_root()).unwrap().uid(),
        0
    );
    // Without a real active Root session there is no finish/usable Config.
    drop(prepared);
}

fn unadmitted_preparation(config: AgentdConfig) -> anyhow::Result<PreparedRootAgentdConfig> {
    let metadata = config._writer_lock.metadata()?;
    let agent = File::open(config.identity.layout.agent_root())?;
    let run = File::open(config.identity.layout.run_root())?;
    // This deliberately invalid private test fixture is never a production
    // constructor. Its wrong PID must fail before cloning an owner File.
    Ok(PreparedRootAgentdConfig {
        config,
        process_id: u32::MAX,
        expected_uid: 60001,
        expected_gid: 60001,
        lock_device: metadata.dev(),
        lock_inode: metadata.ino(),
        _agent_custody: agent,
        _run_custody: run,
    })
}

#[test]
fn prepared_receiver_refuses_another_process_before_retaining_the_writer() -> anyhow::Result<()> {
    let parent = tempfile::tempdir()?;
    let (_temporary, config) = original_config(parent.path())?;
    let before = config.registry.load_agent(&config.identity.agent_id)?;
    let prepared = unadmitted_preparation(config)?;
    assert_eq!(
        std::sync::Arc::strong_count(&prepared.config._writer_lock),
        1
    );
    assert!(matches!(
        prepared.retain_writer_for_receive(),
        Err(AgentdError::GenerationFenced(message))
            if message.contains("original non-Root process")
    ));
    assert_eq!(
        std::sync::Arc::strong_count(&prepared.config._writer_lock),
        1
    );
    assert_eq!(
        prepared
            .config
            .registry
            .load_agent(&prepared.identity().agent_id)?,
        before
    );
    Ok(())
}

#[tokio::test]
async fn elapsed_prepared_receiver_end_is_not_restarted_before_first_work() -> anyhow::Result<()> {
    use std::io::Seek;
    use std::io::Write;

    let parent = tempfile::tempdir()?;
    let (_temporary, config) = original_config(parent.path())?;
    let prepared = unadmitted_preparation(config)?;
    let mut bootstrap = tempfile::tempfile()?;
    bootstrap.write_all(b"unsealed original test input")?;
    let mut retained = bootstrap.try_clone()?;
    let position = retained.stream_position()?;
    let (pidfd, _peer) = std::os::unix::net::UnixStream::pair()?;
    let end = std::time::Instant::now();
    let result = crate::root_production_inputs::receive_prepared_root_production_inputs(
        bootstrap,
        pidfd.into(),
        &prepared,
        std::time::Duration::from_millis(/*millis*/ 100),
        end,
    )
    .await;
    assert!(matches!(
        result,
        Err(AgentdError::Protocol(message))
            if message.contains("original Root bootstrap lifetime elapsed")
    ));
    assert_eq!(retained.stream_position()?, position);
    assert_eq!(
        std::sync::Arc::strong_count(&prepared.config._writer_lock),
        1
    );
    Ok(())
}
