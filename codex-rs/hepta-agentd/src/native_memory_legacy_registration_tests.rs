//! Original live-factory checks applied independently to legacy enrollment.
use super::current_tests::factory_fixture_with_document;
use super::current_tests::registered_source;
use super::*;
use crate::native_memory_shadow_namespace::NativeMemoryShadowStartV1;
use crate::native_memory_shadow_namespace::tests::files;
use crate::native_memory_shadow_namespace::tests::profile;
use std::assert_eq;

#[tokio::test]
async fn legacy_installation_requires_no_admitted_run_and_runtime_drop_closes_live_factory_children()
-> anyhow::Result<()> {
    let f = factory_fixture_with_document(
        crate::native_memory_test_support::controlled_document_bytes(),
    )
    .await?;
    let state = &f.current.objective.state;
    let cancelled = state
        .response(
            /*request_id*/ 101,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunCancel {
                run_id: "run.current".into(),
                expected_revision: 1,
                reason: "registration-test".into(),
            },
        )
        .await
        .unwrap();
    let crate::AgentdPayload::RunCancellation(cancelled) = cancelled.payload else {
        panic!("expected actual run cancellation")
    };
    state
        .response(
            /*request_id*/ 102,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::RunReleaseClosed {
                run_id: "run.current".into(),
                expected_revision: cancelled.receipt.revision,
            },
        )
        .await
        .unwrap();
    assert!(f.registration.host().is_err());
    let runtime = CancellationToken::new();
    let lifetime = f
        .registration
        .attach(state, Arc::clone(&f.writer), &runtime)
        .unwrap();
    let _tasks = super::current_tests::managed_tasks(&f.registration, &runtime)?;
    let host = f.registration.host().unwrap();
    let mut query = f.current.query("factory-later-run")?;
    query.key = f.source.admission.query().key.clone();
    assert!(host.prepare_read("run.current", query.clone()).is_err());
    assert!(
        f.registration
            .attach(state, Arc::clone(&f.writer), &runtime)
            .is_err()
    );
    state
        .start_current_run_start_record(&f.current.objective.record)
        .unwrap();
    let prepared = host.prepare_read("run.current", query.clone()).unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "factory-later-run")?;
    let owner = host
        .open_legacy_shadow(
            prepared,
            &signed,
            registered_source(&f),
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config),
        )
        .await
        .unwrap();
    drop(lifetime);
    // The child token itself does not cancel its parent. In this original
    // current-thread test, the required factory has not been polled again yet.
    assert!(!runtime.is_cancelled());
    assert!(f.registration.host().is_err());
    assert!(host.prepare_read("run.current", query.clone()).is_err());
    assert!(owner.read(query).await.is_err());
    assert!(state.checked_current_objective("run.current").is_ok());
    // A required factory lifetime ending now propagates to the host.
    runtime.cancelled().await;
    assert!(runtime.is_cancelled());
    Ok(())
}

#[tokio::test]
async fn legacy_factory_rejects_foreign_preparation_and_key_before_spending_grant()
-> anyhow::Result<()> {
    let f = factory_fixture_with_document(
        crate::native_memory_test_support::controlled_document_bytes(),
    )
    .await?;
    let state = &f.current.objective.state;
    let runtime = CancellationToken::new();
    let _lifetime = f
        .registration
        .attach(state, Arc::clone(&f.writer), &runtime)
        .unwrap();
    let _tasks = super::current_tests::managed_tasks(&f.registration, &runtime)?;
    let host = f.registration.host().unwrap();
    let mut query = f.current.query("factory-exact-query")?;
    query.key = f.source.admission.query().key.clone();
    // Same real owners, different enrolled host: equality of owner IDs alone
    // does not permit an opaque preparation to cross runtime handles.
    let prepared = f
        .current
        .host
        .prepare_read("run.current", query.clone())
        .unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "foreign-preparation")?;
    let before = f.current.authority.frontier().unwrap();
    assert!(
        host.open_legacy_shadow(
            prepared,
            &signed,
            registered_source(&f),
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config)
        )
        .await
        .is_err()
    );
    assert_eq!(f.current.authority.frontier().unwrap(), before);
    let prepared = host.prepare_read("run.current", query.clone()).unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "wrong-source-key")?;
    let mut source = registered_source(&f);
    source.key.relation = "another-repair".to_string();
    assert!(
        host.open_legacy_shadow(
            prepared,
            &signed,
            source,
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config)
        )
        .await
        .is_err()
    );
    assert_eq!(f.current.authority.frontier().unwrap(), before);
    let prepared = host.prepare_read("run.current", query.clone()).unwrap();
    let signed = f
        .current
        .sign(prepared.binding().clone(), "correct-source-key")?;
    let owner = host
        .open_legacy_shadow(
            prepared,
            &signed,
            registered_source(&f),
            files(f.source.temp.path(), NativeMemoryShadowStartV1::Bootstrap),
            profile(&f.source.config),
        )
        .await
        .unwrap();
    let mut substitute = query.clone();
    substitute.request_id = crate::native_memory_current_test_support::id("different-read")?;
    assert!(owner.read(substitute).await.is_err());
    runtime.cancel();
    assert!(f.registration.host().is_err());
    assert!(host.prepare_read("run.current", query.clone()).is_err());
    assert!(owner.read(query).await.is_err());
    assert!(state.checked_current_objective("run.current").is_ok());
    Ok(())
}
