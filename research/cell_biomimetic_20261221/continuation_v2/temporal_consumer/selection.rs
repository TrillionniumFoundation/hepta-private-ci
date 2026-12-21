//! A separate local selector and real authority registry, after the finite gate.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::io::Read;
use temporal_fixture::TemporalCase;

pub(super) struct Clock;
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(source_fixture::NOW * 1000)
    }
}

pub(super) struct Selector {
    key: SigningKey,
    pub verifier: Arc<ArtifactSelectionVerifierV1>,
    pub issued: u64,
}
impl Selector {
    pub fn new(case: &TemporalCase) -> PipelineResult<Self> {
        let mut secret = [0_u8; 32];
        File::open("/dev/urandom")?.read_exact(&mut secret)?;
        let key = SigningKey::from_bytes(&secret);
        secret.fill(0);
        let trust = &case.fixture.config.trust;
        let verifier = Arc::new(ArtifactSelectionVerifierV1::new(
            ArtifactSelectionTrustV1 {
                registry_id: trust.registry_id.clone(),
                withdrawal_scope_digest: trust.withdrawal_scope_digest,
                minimum_authority_epoch: 1,
                selectors: vec![TrustedArtifactSelectorV1 {
                    selector_id: id("temporal-independent-local-selector"),
                    verifying_key: key.verifying_key().to_bytes(),
                    minimum_authority_epoch: 1,
                    maximum_authority_epoch: 1,
                    valid_from: 10,
                    expires_at: 500,
                    revoked_at: None,
                }],
            },
            trust,
        )?);
        Ok(Self {
            key,
            verifier,
            issued: 0,
        })
    }
    pub fn select(
        &mut self,
        case: &TemporalCase,
        qualification: &qualification::Qualification,
    ) -> PipelineResult<Option<SignedArtifactSelectionV1>> {
        let report: serde_json::Value = serde_json::from_slice(&qualification.bytes)?;
        if !qualification.passed || report["finite_gate"].as_str() != Some("PASS") {
            return Ok(None);
        }
        if report["model"].as_str()
            != Some(
                case.model
                    .binding()
                    .spec
                    .artifact_digest
                    .to_string()
                    .as_str(),
            )
            || Digest32::of_bytes(&qualification.bytes)
                != qualification.profile.calibration_artifact_digest
            || report["candidate_correct"].as_bool() != Some(true)
            || report["baseline_correct"].as_bool() != Some(false)
            || report["actual_probe_refused"].as_bool() != Some(true)
        {
            return Err("selector did not receive exact measured qualification".into());
        }
        let current = case.owner.current_registry_view(source_fixture::NOW)?;
        let manifest = current
            .registry()
            .manifest(case.model.artifact_id())
            .ok_or("candidate absent")?;
        let trust = &case.fixture.config.trust;
        let mut signed = SignedArtifactSelectionV1 {
            selection_id: id("temporal-finite-gate-selection"),
            artifact_id: manifest.artifact_id.clone(),
            registry_id: trust.registry_id.clone(),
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
            selector_id: id("temporal-independent-local-selector"),
            selector_credential_digest: digest("controlled-selector-enrolled-separately"),
            signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: source_fixture::NOW,
            expires_at: 300,
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        self.verifier
            .verify(&signed, &current, source_fixture::NOW)?;
        self.issued += 1;
        Ok(Some(signed))
    }
}

pub(super) fn activate(
    root: &Path,
    identity: &AgentdIdentity,
    case: &mut TemporalCase,
    qualifier: &qualification::Qualification,
    selector: &Selector,
    signed: SignedArtifactSelectionV1,
) -> PipelineResult<(CellHeadSourceColdPolicyV1, AuthorityLeaseRegistry)> {
    if !qualifier.passed {
        return Err("finite qualification HOLD".into());
    }
    private_dir(&root.join("activation-frontier"))?;
    let clock: Arc<dyn AuthorityClock> = Arc::new(Clock);
    let registry = AuthorityLeaseRegistry::open_state_dir_with_trust(
        &root.join("activation-state"),
        "temporal-local-administrator".into(),
        Arc::clone(&clock),
        Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(root.join("activation-frontier"))?,
            "temporal-local-administrator".into(),
            AuthorityLeaseFrontier::for_empty_epoch(1)?,
        )?),
    )?;
    let selected = selector.verifier.verify(
        &signed,
        &case.owner.current_registry_view(source_fixture::NOW)?,
        source_fixture::NOW,
    )?;
    let binding = cell_head_cold_start_binding_v1(
        identity,
        case.model.binding(),
        &qualifier.profile,
        selected.selection_digest(),
    )?;
    // No lease exists yet. Constructor must reject even an actually selected head.
    let missing = case.with_source(|source, owner| {
        CellHeadSourceColdPolicyV1::load(
            identity.clone(),
            source,
            owner,
            clock.as_ref(),
            signed.clone(),
            Arc::clone(&selector.verifier),
            qualifier.profile.clone(),
            CellHeadColdStartAuthorityV1 {
                verifier: registry.verifier(),
                lease_id: id("temporal-selected-model-use"),
                revision: 1,
            },
        )
    });
    assert!(missing.is_err());
    registry.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "temporal-selected-model-use".into(),
            authority_epoch: 1,
            revision: 1,
            binding,
            issued_at_unix_ms: clock.now_unix_ms()?,
            expires_at_unix_ms: clock.now_unix_ms()? + 60_000,
        },
        0,
    )?;
    let policy = case.with_source(|source, owner| {
        CellHeadSourceColdPolicyV1::load(
            identity.clone(),
            source,
            owner,
            clock.as_ref(),
            signed,
            Arc::clone(&selector.verifier),
            qualifier.profile.clone(),
            CellHeadColdStartAuthorityV1 {
                verifier: registry.verifier(),
                lease_id: id("temporal-selected-model-use"),
                revision: 1,
            },
        )
    })?;
    Ok((policy, registry))
}
