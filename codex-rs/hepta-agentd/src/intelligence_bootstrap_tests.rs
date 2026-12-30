//! Atomic configuration regressions with real Fleet, Memory and ledger owners.
//! The provider probe always rejects and must never be invoked by bootstrap.

use std::future::Future;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::task::Context;
use std::task::Waker;

use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeErrorV1;
use crate::SharedTerminalRuntimeRequestV1;
use crate::bootstrap_agentd_intelligence_v1;

#[path = "intelligence_bootstrap_test_support.rs"]
mod support;
use support::Setup;
use support::TerminalBinding;
use support::assert_empty;
use support::assert_writer_owned;
use support::ledger;
use support::owners;
use support::reopen;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn bootstrap_installs_existing_signed_runner_and_same_ledger_owner() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap).expect("composition");
    let host = setup.config.intuition_policy_host().expect("policy host");
    assert!(host.is_product_ready());
    host.require_learning_sink(&setup.learning)
        .expect("same Arc owner");
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
    let injected: Arc<dyn AgentdIntelligenceInvocationProviderV1> = setup.provider.clone();
    assert!(Arc::ptr_eq(
        &injected,
        &setup
            .config
            .intelligence_invocation_provider()
            .expect("provider")
    ));
    let outcome = setup
        .config
        .intelligence_product_runner()
        .expect("runner")
        .prepare_and_admit(
            &mut super::product_test_coordinator(),
            setup.signed.request,
            setup.signed.inputs,
        )
        .await
        .expect("existing signed preparation uses activated trust");
    let crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = outcome
    else {
        panic!("expected existing signed preparation");
    };
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    assert!(!prepared.envelope.authority.grants_any());
    assert!(
        setup
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("same sink")
            .expect("snapshot")
            .records()
            .is_empty()
    );
}

#[tokio::test]
async fn bootstrap_rejects_equal_trust_but_distinct_ledger_owner() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    let other = ledger(
        &setup.root.path().join("second-learning"),
        setup.bootstrap.evaluation_trust.clone(),
    );
    assert_eq!(
        setup.learning.trust_digest().expect("trust"),
        other.trust_digest().expect("trust")
    );
    assert!(!Arc::ptr_eq(&setup.learning, &other));
    let identity = setup.config.identity().clone();
    setup.bootstrap.learning = other;
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("distinct owner rejected");
    assert!(error.to_string().contains("agentd.intuition.invalid_host"));
    assert_empty(&mut setup.config);
    assert_eq!(setup.config.identity(), &identity);
    assert_writer_owned(&identity);
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(Arc::strong_count(&setup.learning), 1);
}

#[tokio::test]
async fn bootstrap_rejects_terminal_agent_and_generation_mismatches() {
    for binding in [TerminalBinding::OtherAgent, TerminalBinding::NextGeneration] {
        let mut setup = Setup::new(binding).await;
        let identity = setup.config.identity().clone();
        let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
            .expect_err("identity rejected");
        assert!(
            error
                .to_string()
                .contains("shared terminal runtime identity/generation")
        );
        assert_empty(&mut setup.config);
        assert_eq!(setup.config.identity(), &identity);
        assert_writer_owned(&identity);
        assert!(matches!(
            setup
                .handle
                .call(SharedTerminalRuntimeRequestV1::Snapshot)
                .await,
            Err(SharedTerminalRuntimeErrorV1::Closed)
        ));
        assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
        assert_eq!(Arc::strong_count(&setup.learning), 1);
    }
}

#[tokio::test]
async fn bootstrap_rejects_policy_and_activated_evaluation_trust_mismatch() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    let (writer, _) = owners::learning(
        &setup.root.path().join("other-trust"),
        owners::WitnessMode::Writable,
        owners::now_ms().expect("clock"),
    )
    .expect("existing independent test trust owner");
    let other = Arc::new(IntuitionPolicyLearningSink::new(writer));
    assert_ne!(
        setup.learning.trust_digest().expect("trust"),
        other.trust_digest().expect("trust")
    );
    setup.bootstrap.learning = other;
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("trust mismatch rejected");
    assert!(
        error
            .to_string()
            .contains("intelligence bootstrap policy: agentd.intuition.invalid_host")
    );
    assert_empty(&mut setup.config);
    assert_writer_owned(setup.config.identity());
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn bootstrap_late_failure_preserves_config_and_drops_rejected_owners() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    let identity = setup.config.identity().clone();
    setup.bootstrap.authority_file = "relative-authority.json".into();
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("invalid authority path rejected after policy preparation");
    assert!(error.to_string().contains("intelligence bootstrap runner"));
    assert_empty(&mut setup.config);
    assert_eq!(setup.config.identity(), &identity);
    assert_writer_owned(&identity);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(Arc::strong_count(&setup.learning), 1);
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
    drop(setup.config);
    drop(reopen(&identity).expect("explicit config drop releases writer"));
}

#[tokio::test]
async fn bootstrap_duplicate_install_preserves_existing_owners_and_rejects_new_ones() {
    let mut first = Setup::new(TerminalBinding::Current).await;
    let second = Setup::new(TerminalBinding::Current).await;
    let identity = first.config.identity().clone();
    bootstrap_agentd_intelligence_v1(&mut first.config, first.bootstrap).expect("first install");
    let runner = first
        .config
        .intelligence_product_runner()
        .expect("old runner");
    let policy = first.config.intuition_policy_host().expect("old policy");
    let provider = first
        .config
        .intelligence_invocation_provider()
        .expect("old provider");
    let error = bootstrap_agentd_intelligence_v1(&mut first.config, second.bootstrap)
        .expect_err("duplicate rejected");
    assert!(error.to_string().contains("empty owner slots"));
    assert!(Arc::ptr_eq(
        &runner,
        &first.config.intelligence_product_runner().expect("runner")
    ));
    assert!(Arc::ptr_eq(
        &policy,
        &first.config.intuition_policy_host().expect("policy")
    ));
    assert!(Arc::ptr_eq(
        &provider,
        &first
            .config
            .intelligence_invocation_provider()
            .expect("provider")
    ));
    assert_eq!(first.config.identity(), &identity);
    assert_writer_owned(&identity);
    assert_writer_owned(second.config.identity());
    assert!(matches!(
        second
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    let mut pending = Box::pin(first.handle.call(SharedTerminalRuntimeRequestV1::Snapshot));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(pending);
    drop(runner);
    drop(policy);
    drop(provider);
    drop(first.config);
    assert!(matches!(
        first
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(first.provider.0.load(Ordering::SeqCst), 0);
    assert_eq!(second.provider.0.load(Ordering::SeqCst), 0);
    assert_eq!(Arc::strong_count(&first.learning), 1);
    assert_eq!(Arc::strong_count(&second.learning), 1);
    drop(reopen(&identity).expect("explicit drop released first writer"));
}

#[tokio::test]
async fn bootstrap_cancelled_waiter_and_config_drop_release_owned_resources() {
    let mut setup = Setup::new(TerminalBinding::Current).await;
    bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap).expect("composition");
    let identity = setup.config.identity().clone();
    assert_writer_owned(&identity);
    let mut request = Box::pin(setup.handle.call(SharedTerminalRuntimeRequestV1::Snapshot));
    assert!(
        request
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(request);
    drop(setup.config);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert!(
        setup
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("external owner retained")
            .expect("snapshot")
            .records()
            .is_empty()
    );
    assert_eq!(Arc::strong_count(&setup.learning), 1);
    let weak = Arc::downgrade(&setup.learning);
    drop(setup.learning);
    assert!(weak.upgrade().is_none(), "no leaked ledger owner");
    drop(reopen(&identity).expect("cancelled waiter did not retain the fleet writer"));
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn bootstrap_rejects_same_verifier_under_a_different_activated_distribution() {
    use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
    use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
    use codex_hepta_learning_ledger::LearningTrustDistributionV1;
    use codex_hepta_learning_ledger::LearningTrustRootV1;
    use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
    use codex_hepta_learning_ledger::TrustedLearningSignerV1;
    use codex_hepta_learning_ledger::activate_learning_trust;
    use codex_hepta_types::StableId;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;

    let mut setup = Setup::new(TerminalBinding::Current).await;
    let active = &setup.bootstrap.evaluation_trust;
    let bundle = &setup
        .signed
        .inputs
        .signed_evaluation
        .as_ref()
        .expect("signed fixture")
        .bundle;
    // Reuse the existing signed_fixture principals, roles and test keys. Only
    // the distribution ID changes; no new production principal is introduced.
    let signers = [
        (
            bundle.generator.clone(),
            SigningKey::from_bytes(&[31; 32]),
            LearningEvidenceRoleV1::Generator,
        ),
        (
            bundle.evaluator.clone(),
            SigningKey::from_bytes(&[47; 32]),
            LearningEvidenceRoleV1::Evaluator,
        ),
    ]
    .into_iter()
    .map(|(principal, key, role)| TrustedLearningSignerV1 {
        controller_id: principal.principal_id.clone(),
        principal,
        verifying_key: key.verifying_key().to_bytes(),
        roles: vec![role],
        revoked_at: None,
    })
    .collect();
    let definition = LearningEvidenceTrustV1 {
        scope_digest: active.verifier().scope_digest(),
        objective_digest: active.verifier().objective_digest(),
        authority_epoch: active.verifier().authority_epoch(),
        signers,
    };
    let now = active
        .effective_at()
        .checked_add(100)
        .expect("fixture activation time");
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: active.root_id().clone(),
        scope_digest: active.verifier().scope_digest(),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 200,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut redistribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: StableId::new("bootstrap-redistribution").expect("distribution ID"),
            generation: active.generation(),
            effective_at: active.effective_at(),
            trust: definition,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 150,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    redistribution.signature = root_key
        .sign(
            &redistribution
                .signing_bytes()
                .expect("distribution payload"),
        )
        .to_bytes();
    let alternate = activate_learning_trust(&root, redistribution, /*previous*/ None, now)
        .expect("same existing test root activates the alternate distribution");
    assert_eq!(alternate.root_digest(), active.root_digest());
    assert_eq!(
        alternate.verifier().trust_digest(),
        active.verifier().trust_digest()
    );
    assert_ne!(
        alternate.distribution_digest(),
        active.distribution_digest()
    );
    let before = setup
        .learning
        .with_writer(|writer| writer.witness_frontier())
        .expect("owner")
        .expect("witness frontier");
    setup.bootstrap.evaluation_trust = alternate;
    let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
        .expect_err("different activated distribution rejected");
    assert!(
        error
            .to_string()
            .contains("activated trust distribution mismatch")
    );
    assert_empty(&mut setup.config);
    assert_writer_owned(setup.config.identity());
    let after = setup
        .learning
        .with_writer(|writer| writer.witness_frontier())
        .expect("owner")
        .expect("witness frontier");
    assert_eq!(before, after);
    assert!(matches!(
        setup
            .handle
            .call(SharedTerminalRuntimeRequestV1::Snapshot)
            .await,
        Err(SharedTerminalRuntimeErrorV1::Closed)
    ));
    assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
}

#[tokio::test]
async fn bootstrap_rejects_partial_installation_without_replacing_existing_owner() {
    enum OccupiedSlot {
        Runner,
        Provider,
    }
    for slot in [OccupiedSlot::Runner, OccupiedSlot::Provider] {
        let mut setup = Setup::new(TerminalBinding::Current).await;
        let identity = setup.config.identity().clone();
        let runner = Arc::new(
            AgentdIntelligenceProductRunnerV1::new(
                setup.bootstrap.authority_file.clone(),
                super::authority_verifier(),
            )
            .expect("existing authority runner")
            .with_evaluation_trust(setup.bootstrap.evaluation_trust.clone())
            .expect("existing activated trust"),
        );
        let provider: Arc<dyn AgentdIntelligenceInvocationProviderV1> = setup.provider.clone();
        setup.config = match slot {
            OccupiedSlot::Runner => setup
                .config
                .with_intelligence_product_runner(Arc::clone(&runner)),
            OccupiedSlot::Provider => setup
                .config
                .with_intelligence_invocation_provider(Arc::clone(&provider)),
        }
        .expect("one pre-existing owner");

        let error = bootstrap_agentd_intelligence_v1(&mut setup.config, setup.bootstrap)
            .expect_err("partial installation is not silently completed");
        assert!(error.to_string().contains("empty owner slots"));
        match slot {
            OccupiedSlot::Runner => {
                assert!(Arc::ptr_eq(
                    &runner,
                    &setup
                        .config
                        .intelligence_product_runner()
                        .expect("retained runner"),
                ));
                assert!(setup.config.intelligence_invocation_provider().is_none());
            }
            OccupiedSlot::Provider => {
                assert!(Arc::ptr_eq(
                    &provider,
                    &setup
                        .config
                        .intelligence_invocation_provider()
                        .expect("retained provider"),
                ));
                assert!(setup.config.intelligence_product_runner().is_none());
            }
        }
        assert!(setup.config.intuition_policy_host().is_none());
        assert!(setup.config.take_shared_terminal_runtime().is_none());
        assert_eq!(setup.config.identity(), &identity);
        assert_writer_owned(&identity);
        assert_eq!(setup.provider.0.load(Ordering::SeqCst), 0);
        assert!(matches!(
            setup
                .handle
                .call(SharedTerminalRuntimeRequestV1::Snapshot)
                .await,
            Err(SharedTerminalRuntimeErrorV1::Closed)
        ));
    }
}
