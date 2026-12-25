//! File-backed owner/selection contract tests with explicit fixture keys/clocks.
//! No model, native library, task execution, utility claim or adoption occurs.
#![cfg(unix)]
#[path = "mem_credit_native/artifacts.rs"]
mod artifacts;
#[path = "mem_credit_native/definition.rs"]
mod definition;
#[path = "mem_credit_native/parameters.rs"]
mod parameters;

#[cfg(target_os = "linux")]
#[path = "parameter_next_use/ordinary.rs"]
mod ordinary;

use codex_hepta_agentd::AgentdCellParameterErrorV1;
use codex_hepta_agentd::AgentdCellParameterNextUseV1;
use codex_hepta_agentd::AgentdCellParameterOwnersV1;
use codex_hepta_agentd::AgentdCellParameterReaderV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const Q: i64 = 1 << 24;
const CELL: &str = "direct-quarter-head";
fn checked<T, E: std::fmt::Debug>(value: std::result::Result<T, E>) -> Result<T> {
    value.map_err(|error| format!("fixture API rejected: {error:?}").into())
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}
fn generation(value: u64) -> Generation {
    Generation::new(value).expect("fixture generation")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn scope(cell: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("fixture-agent"),
        cell_id: id(cell),
        run_id: id("fixture-origin-run"),
        principal_digest: digest("fixture-principal"),
    }
}
mod files {
    pub fn create_dir(path: &std::path::Path) -> super::Result<()> {
        std::fs::create_dir(path)?;
        Ok(())
    }
}

fn select(
    root: &Path,
    owners: &AgentdCellParameterOwnersV1,
    origin: &AgentdCellParameterReaderV1,
    target: &CellScopeV1,
    artifact_id: &StableId,
) -> Result<(ArtifactSelectionVerifierV1, SignedArtifactSelectionV1)> {
    let trust = artifacts::owner_config(root).trust;
    let key = SigningKey::from_bytes(&[31; 32]);
    let selector = TrustedArtifactSelectorV1 {
        selector_id: id("fixture-independent-selector"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: 1,
        expires_at: 1_000,
        revoked_at: None,
    };
    let verifier = checked(ArtifactSelectionVerifierV1::new(
        ArtifactSelectionTrustV1 {
            registry_id: trust.registry_id.clone(),
            withdrawal_scope_digest: trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![selector.clone()],
        },
        &trust,
    ))?;
    let owner = owners.artifacts.lock().map_err(|_| "fixture owner mutex")?;
    let current = checked(owner.current_registry_view(/*now*/ 20))?;
    let manifest = current
        .registry()
        .manifest(artifact_id)
        .ok_or("fixture manifest")?;
    let mut signed = SignedArtifactSelectionV1 {
        selection_id: checked(AgentdCellParameterNextUseV1::selection_id_for(
            origin, target,
        ))?,
        artifact_id: artifact_id.clone(),
        registry_id: trust.registry_id,
        withdrawal_scope_digest: trust.withdrawal_scope_digest,
        registry_head_digest: current.receipt().head_digest,
        current_witness_digest: current.witness_digest(),
        current_trust_digest: current.trust_digest(),
        artifact_kind: manifest.kind,
        artifact_generation: manifest.generation,
        predecessor_id: manifest.predecessor_id.clone(),
        content_digest: manifest.content_digest,
        objective_digest: manifest.objective_digest,
        support_digest: manifest.support_digest,
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
        selector_id: selector.selector_id,
        selector_credential_digest: digest("fixture-selector-credential"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        issued_at: 20,
        expires_at: 30,
        signature: [0; 64],
    };
    signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
    Ok((verifier, signed))
}

#[test]
fn next_use_keeps_origin_bytes_and_frontier_and_expires_on_original_clock() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().join("artifact-owner");
    let mut chain = parameters::Chain::new(&root)?;
    let clock = Arc::new(AtomicU64::new(/*value*/ 20));
    let sampler = Arc::clone(&clock);
    let origin = chain.publish_reader(
        /*n*/ 1,
        Q / 2,
        Box::new(move || sampler.load(Ordering::SeqCst)),
    )?;
    let owners = chain.owners();
    let before = (
        origin.scope().clone(),
        origin.bundle().clone(),
        origin.selection_receipt().clone(),
        origin.head_bytes().to_vec(),
    );
    let frontier = chain.current_head()?;
    let mut target = origin.scope().clone();
    target.run_id = id("fixture-next-run");
    let (verifier, signed) = select(
        &root,
        &owners,
        &origin,
        &target,
        &origin.bundle().head.artifact.artifact_id,
    )?;
    let mut next = checked(AgentdCellParameterNextUseV1::bind(
        origin,
        target.clone(),
        verifier,
        signed,
    ))?;
    assert_eq!(next.target_use_scope(), &target);
    assert_eq!(next.authority(), AuthorityPosture::DENY_ALL);
    assert!(!next.selection_digest().is_zero());
    checked(next.require_current())?;
    assert_eq!(
        (
            next.origin().scope().clone(),
            next.origin().bundle().clone(),
            next.origin().selection_receipt().clone(),
            next.origin().head_bytes().to_vec(),
        ),
        before
    );
    assert_eq!(
        (chain.current_head()?, chain.original_record_count()?),
        (frontier, 1)
    );
    clock.store(/*value*/ 31, Ordering::SeqCst);
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Selection(
            ArtifactSelectionError::SelectionContext
        ))
    ));
    clock.store(/*value*/ 20, Ordering::SeqCst);
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    assert_eq!(
        (chain.current_head()?, chain.original_record_count()?),
        (frontier, 1)
    );
    Ok(())
}

#[test]
fn next_use_rejects_real_owner_advance_and_never_revives() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().join("artifact-owner");
    let mut chain = parameters::Chain::new(&root)?;
    let origin = chain.publish_reader(/*n*/ 1, Q / 2, Box::new(|| 20))?;
    let original = origin.bundle().clone();
    let mut target = origin.scope().clone();
    target.run_id = id("fixture-next-run");
    let (verifier, signed) = select(
        &root,
        &chain.owners(),
        &origin,
        &target,
        &origin.bundle().head.artifact.artifact_id,
    )?;
    let mut next = checked(AgentdCellParameterNextUseV1::bind(
        origin, target, verifier, signed,
    ))?;
    let successor = chain.publish(/*n*/ 2, -Q / 2)?;
    assert_ne!(
        successor.parameters().bundle_digest(),
        original.bundle_digest
    );
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Closure(
            CellParameterClosureErrorV1::RecordNotCurrent
        ))
    ));
    // Both Readers still use the original fixture clock 20; no time advance
    // or expired selection is needed to reject the old parameter frontier.
    assert!(matches!(
        next.require_current(),
        Err(AgentdCellParameterErrorV1::Invalidated)
    ));
    assert_eq!(next.origin().bundle(), &original);
    assert_eq!(chain.original_record_count()?, 2);
    Ok(())
}

#[test]
fn independent_selection_cannot_be_relabelled_for_another_scope_or_artifact() -> Result<()> {
    enum Change {
        Run,
        OriginRun,
        Principal,
        Agent,
        Cell,
        Head,
    }
    for change in [
        Change::Run,
        Change::OriginRun,
        Change::Principal,
        Change::Agent,
        Change::Cell,
        Change::Head,
    ] {
        let directory = tempfile::tempdir()?;
        let root = directory.path().join("artifact-owner");
        let mut chain = parameters::Chain::new(&root)?;
        let origin = chain.publish_reader(/*n*/ 1, Q / 2, Box::new(|| 20))?;
        let frontier = chain.current_head()?;
        let mut target = origin.scope().clone();
        target.run_id = id("fixture-selected-run");
        let artifact_id = match change {
            Change::Head => id("base"),
            Change::Run | Change::OriginRun | Change::Principal | Change::Agent | Change::Cell => {
                origin.bundle().head.artifact.artifact_id.clone()
            }
        };
        let (verifier, signed) = select(&root, &chain.owners(), &origin, &target, &artifact_id)?;
        match change {
            Change::Run => target.run_id = id("fixture-unselected-run"),
            Change::OriginRun => target.run_id = origin.scope().run_id.clone(),
            Change::Principal => target.principal_digest = digest("other-principal"),
            Change::Agent => target.agent_id = id("other-agent"),
            Change::Cell => target.cell_id = id("other-cell"),
            Change::Head => {}
        }
        assert!(matches!(
            AgentdCellParameterNextUseV1::bind(origin, target, verifier, signed),
            Err(AgentdCellParameterErrorV1::Binding)
        ));
        assert_eq!(
            (chain.current_head()?, chain.original_record_count()?),
            (frontier, 1)
        );
    }
    Ok(())
}
