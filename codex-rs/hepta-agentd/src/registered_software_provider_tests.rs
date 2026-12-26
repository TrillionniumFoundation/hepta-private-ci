use super::*;

use std::os::unix::fs::DirBuilderExt;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::retained::tests::RetainedTestFixture;
use crate::cell_semantic_process::retained::tests::fixture;
use crate::cell_semantic_process::retained::tests::predictor;
use crate::cell_semantic_process::retained::tests::public_request;

fn task(fixture: &RetainedTestFixture) -> RegisteredSoftwareInvocationTaskV1 {
    RegisteredSoftwareInvocationTaskV1 {
        run_id: fixture.record.snapshot.run_id.clone(),
        objective_digest: fixture.record.snapshot.objective_digest,
        public_request: public_request(fixture.record.snapshot.run_id.as_str()),
    }
}

fn attempts(fixture: &RetainedTestFixture) -> std::io::Result<PathBuf> {
    let path = fixture.root.join("attempts");
    std::fs::DirBuilder::new().mode(0o700).create(&path)?;
    Ok(path)
}

fn composer(calls: Arc<AtomicUsize>) -> Arc<SoftwareQualifiedOwnerComposerV1> {
    Arc::new(move |_, _, _, _| {
        calls.fetch_add(1, Ordering::SeqCst);
        Err(AgentdError::Protocol(
            "fixture has no qualified product receipt".into(),
        ))
    })
}

fn identity(fixture: &RetainedTestFixture) -> AgentdIdentity {
    let fleet = HeptaFleetRoot::parse(fixture.root.join("fleet")).expect("fixture fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("fixture agent");
    let layout = fleet.layout().agent(&agent_id);
    AgentdIdentity {
        agent_id,
        spawn_generation: fixture
            .record
            .snapshot
            .generation
            .checked_sub(1)
            .expect("predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: fixture.root.join("fleet"),
        workspace: fixture.root.join("work"),
        control_socket: fixture.root.join("control.sock"),
        app_server_socket: fixture.root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    }
}

#[test]
fn registration_refuses_missing_repeated_and_excess_tasks() -> SemanticPredictionResultV1<()> {
    for count in [0, 2, 65] {
        let fixture = fixture()?;
        let calls = Arc::new(AtomicUsize::new(0));
        let tasks = (0..count).map(|_| task(&fixture)).collect();
        assert!(
            RegisteredSoftwareInvocationProviderV1::new(
                predictor(&fixture)?,
                tasks,
                attempts(&fixture)?,
                composer(Arc::clone(&calls)),
            )
            .is_err()
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
    Ok(())
}

#[test]
fn registered_provider_never_falls_back_to_legacy_or_invented_physical_prompt()
-> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let calls = Arc::new(AtomicUsize::new(0));
    let attempts = attempts(&fixture)?;
    let provider = RegisteredSoftwareInvocationProviderV1::new(
        predictor(&fixture)?,
        vec![task(&fixture)],
        attempts.clone(),
        composer(Arc::clone(&calls)),
    )?;
    let identity = identity(&fixture);
    assert!(provider.build(&identity, &fixture.record).is_err());
    assert!(
        provider
            .build_product_qualified(&identity, &fixture.record)
            .is_err()
    );
    assert!(
        provider
            .build_physical_product_qualified_in_context(
                &identity,
                &fixture.record,
                &fixture.context,
            )
            .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(std::fs::read_dir(attempts)?.count(), 0);
    Ok(())
}

#[test]
fn registered_objective_and_original_file_are_checked_before_prediction()
-> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let calls = Arc::new(AtomicUsize::new(0));
    let attempts = attempts(&fixture)?;
    let mut changed = task(&fixture);
    changed.objective_digest = Digest32::of_bytes(b"another registered objective");
    let provider = RegisteredSoftwareInvocationProviderV1::new(
        predictor(&fixture)?,
        vec![changed],
        attempts.clone(),
        composer(Arc::clone(&calls)),
    )?;
    assert!(
        provider
            .build_product_qualified_in_context(
                &identity(&fixture),
                &fixture.record,
                &fixture.context,
            )
            .is_err()
    );
    let without_writer = AgentdIntelligenceInvocationContextV1::from_window(
        fixture.record.clone(),
        crate::intelligence_run_start::RunStartProvenance::from_record(&fixture.record)?,
        crate::intelligence_run_start::wall_clock_micros()?,
        fixture.context.deadline(),
        /*writer*/ None,
    )?;
    assert!(
        provider
            .build_product_qualified_in_context(
                &identity(&fixture),
                &fixture.record,
                &without_writer,
            )
            .is_err()
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    assert_eq!(std::fs::read_dir(attempts)?.count(), 0);
    Ok(())
}

#[test]
fn failed_actual_preparation_cannot_reach_owner_composition_or_create_a_retry()
-> SemanticPredictionResultV1<()> {
    let fixture = fixture()?;
    let calls = Arc::new(AtomicUsize::new(0));
    let attempts = attempts(&fixture)?;
    let provider = RegisteredSoftwareInvocationProviderV1::new(
        predictor(&fixture)?,
        vec![task(&fixture)],
        attempts.clone(),
        composer(Arc::clone(&calls)),
    )?;
    let identity = identity(&fixture);
    assert!(
        provider
            .build_product_qualified_in_context(&identity, &fixture.record, &fixture.context,)
            .is_err()
    );
    let entries = std::fs::read_dir(&attempts)?
        .map(|entry| entry.map(|entry| entry.file_name()))
        .collect::<Result<Vec<_>, _>>()?;
    assert_eq!(entries.len(), 1);
    assert!(
        provider
            .build_product_qualified_in_context(&identity, &fixture.record, &fixture.context,)
            .is_err()
    );
    assert_eq!(
        std::fs::read_dir(attempts)?
            .map(|entry| entry.map(|entry| entry.file_name()))
            .collect::<Result<Vec<_>, _>>()?,
        entries,
    );
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    Ok(())
}
