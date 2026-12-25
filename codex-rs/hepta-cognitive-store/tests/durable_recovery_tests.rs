#![cfg(unix)]

use std::collections::BTreeMap;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Mutex;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use codex_hepta_cognitive_store::CognitiveAccess;
use codex_hepta_cognitive_store::CognitiveRecoveryAnchor;
use codex_hepta_cognitive_store::CognitiveRecoveryError;
use codex_hepta_cognitive_store::CognitiveRecoveryRequirement;
use codex_hepta_cognitive_store::CognitiveScope;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_cognitive_store::LedgerSourceKind;
use codex_hepta_cognitive_store::ProductionAuthorityLease;
use codex_hepta_cognitive_store::ProductionAuthorityToken;
use codex_hepta_cognitive_store::ProductionAuthorityVerifier;
use codex_hepta_cognitive_store::SourceDraft;

// Verify forwarding of the exact externally supplied lease and expected owner.
// Cryptographic admission is exercised separately at the process boundary.
struct ExactAuthority {
    expected: ProductionAuthorityLease,
    observations: Mutex<Vec<(ProductionAuthorityLease, AgentId)>>,
}

impl ExactAuthority {
    fn new(expected: ProductionAuthorityLease) -> Self {
        Self {
            expected,
            observations: Mutex::new(Vec::new()),
        }
    }

    fn assert_checked_exactly(&self) {
        let observations = self.observations.lock().expect("verifier observations");
        assert!(
            !observations.is_empty(),
            "external verifier was never called"
        );
        let expected = (self.expected.clone(), self.expected.agent_id.clone());
        for observed in observations.iter() {
            assert_eq!(observed, &expected);
        }
    }
}

impl ProductionAuthorityVerifier for ExactAuthority {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        self.observations
            .lock()
            .map_err(|_| "verifier observations poisoned".to_string())?
            .push((authority.clone(), expected_agent.clone()));
        if authority != &self.expected || expected_agent != &self.expected.agent_id {
            return Err("external controller rejected this exact lease or owner".to_string());
        }
        Ok(())
    }
}

struct RecoveryFixture {
    _directory: TempDir,
    layout: HeptaAgentLayout,
    original_path: PathBuf,
    anchor: CognitiveRecoveryAnchor,
    authority: ProductionAuthorityLease,
    original_image: BTreeMap<String, Vec<u8>>,
}

fn empty_layout() -> (TempDir, HeptaAgentLayout) {
    let directory = tempfile::tempdir().expect("temporary fleet");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical temporary root")
        .join("fleet");
    fs::create_dir(&root).expect("new fleet root");
    let owner = AgentId::parse("00000000-0000-4000-8000-000000000c01").expect("owner");
    let layout = HeptaFleetRoot::parse(root)
        .expect("fleet root")
        .layout()
        .agent(&owner);
    (directory, layout)
}

fn authority_for(owner: &AgentId) -> ProductionAuthorityLease {
    let expiry = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("wall clock")
        .as_secs()
        .checked_add(3_600)
        .expect("future expiry");
    ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"independently-verified-controller-grant"),
        /*authority_epoch*/ 11,
        /*owner_epoch*/ 13,
        expiry,
        ProductionAuthorityToken::from_verified_bytes(b"external-verifier-token".to_vec())
            .expect("opaque verified token"),
    )
    .expect("typed controller lease")
}

fn directory_image(root: &Path) -> BTreeMap<String, Vec<u8>> {
    fs::read_dir(root)
        .expect("cognitive directory")
        .map(|entry| {
            let entry = entry.expect("cognitive entry");
            assert!(entry.file_type().expect("entry type").is_file());
            (
                entry.file_name().into_string().expect("fixture filename"),
                fs::read(entry.path()).expect("cognitive file bytes"),
            )
        })
        .collect()
}

impl RecoveryFixture {
    async fn initialized() -> Self {
        let (directory, layout) = empty_layout();
        let store = DurableCognitiveStore::open(&layout)
            .await
            .expect("trusted external initializer");
        store
            .append_source(
                &CognitiveAccess::agent_private(layout.agent_id().clone()),
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "public-facade-retained-cut".to_string(),
                    content: b"nonempty independently retained history".to_vec(),
                    observed_at_unix_seconds: 100,
                },
            )
            .await
            .expect("initialize nonempty owner history");
        let original_path = store.path().to_path_buf();
        let anchor = store.recovery_anchor().await.expect("retain exact cut");
        store.close().await;
        let original_image = directory_image(layout.cognitive_root());
        let authority = authority_for(layout.agent_id());
        Self {
            _directory: directory,
            layout,
            original_path,
            anchor,
            authority,
            original_image,
        }
    }

    fn assert_no_recovery_publication(&self) {
        assert_eq!(
            directory_image(self.layout.cognitive_root()),
            self.original_image
        );
    }
}

#[tokio::test]
async fn public_durable_facade_recovers_exact_cut_with_the_supplied_authority() {
    let fixture = RecoveryFixture::initialized().await;
    let verifier = ExactAuthority::new(fixture.authority.clone());
    // Exercise the existing ?Sized contract through Agentd's public re-export.
    let verifier_ref: &dyn ProductionAuthorityVerifier = &verifier;
    let recovered = DurableCognitiveStore::open_with_recovery(
        &fixture.layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&fixture.anchor),
        &fixture.authority,
        verifier_ref,
    )
    .await
    .expect("recover independently retained exact current cut");

    verifier.assert_checked_exactly();
    assert_eq!(
        recovered.recovery_anchor().await.expect("recovered cut"),
        fixture.anchor
    );
    assert_eq!(recovered.owner_agent_id(), fixture.layout.agent_id());
    assert_ne!(recovered.path(), fixture.original_path.as_path());
    assert_eq!(
        fs::read(&fixture.original_path).expect("untouched predecessor"),
        fixture.original_image[fixture
            .original_path
            .file_name()
            .expect("database basename")
            .to_str()
            .expect("fixture basename")]
    );
    recovered.close().await;
}

#[tokio::test]
async fn public_durable_facade_rejects_changed_authority_before_publication() {
    let fixture = RecoveryFixture::initialized().await;
    let verifier = ExactAuthority::new(fixture.authority.clone());
    let mut changed_authority = fixture.authority.clone();
    changed_authority.owner_epoch += 1;
    let result = DurableCognitiveStore::open_with_recovery(
        &fixture.layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&fixture.anchor),
        &changed_authority,
        &verifier,
    )
    .await;

    assert!(matches!(
        result,
        Err(CognitiveRecoveryError::AccessDenied(_))
    ));
    assert_eq!(
        *verifier.observations.lock().expect("observations"),
        vec![(changed_authority, fixture.layout.agent_id().clone())]
    );
    fixture.assert_no_recovery_publication();
}

#[tokio::test]
async fn public_durable_facade_rejects_a_different_cut_without_altering_source() {
    let fixture = RecoveryFixture::initialized().await;
    let verifier = ExactAuthority::new(fixture.authority.clone());
    let mut wrong_cut = fixture.anchor.clone();
    wrong_cut.state_digest = Sha256Digest::for_bytes(b"another-logical-state");
    let result = DurableCognitiveStore::open_with_recovery(
        &fixture.layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&wrong_cut),
        &fixture.authority,
        &verifier,
    )
    .await;

    assert!(matches!(
        result,
        Err(CognitiveRecoveryError::AccessDenied(message))
            if message.contains("differs from independently retained current cut")
    ));
    verifier.assert_checked_exactly();
    fixture.assert_no_recovery_publication();
}

#[tokio::test]
async fn public_durable_facade_honors_revocation_before_verifier_or_filesystem() {
    let (_directory, layout) = empty_layout();
    let authority = authority_for(layout.agent_id());
    let verifier = ExactAuthority::new(authority.clone());
    assert!(!layout.cognitive_root().exists());
    let result = DurableCognitiveStore::open_with_recovery(
        &layout,
        CognitiveRecoveryRequirement::Revoked,
        &authority,
        &verifier,
    )
    .await;

    assert!(matches!(
        result,
        Err(CognitiveRecoveryError::AccessDenied(message))
            if message == "cognitive recovery is revoked"
    ));
    assert!(
        verifier
            .observations
            .lock()
            .expect("observations")
            .is_empty()
    );
    assert!(!layout.cognitive_root().exists());
}

#[tokio::test]
async fn public_durable_facade_preserves_the_existing_exclusive_owner_fence() {
    let fixture = RecoveryFixture::initialized().await;
    let verifier = ExactAuthority::new(fixture.authority.clone());
    let recovered = DurableCognitiveStore::open_with_recovery(
        &fixture.layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&fixture.anchor),
        &fixture.authority,
        &verifier,
    )
    .await
    .expect("first recovered owner");
    let active_pointer = fixture.layout.cognitive_root().join(".cognitive-active-v1");
    let pointer_before = fs::read(&active_pointer).expect("active generation pointer");
    let second = DurableCognitiveStore::open_with_recovery(
        &fixture.layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&fixture.anchor),
        &fixture.authority,
        &verifier,
    )
    .await;

    assert!(matches!(
        second,
        Err(CognitiveRecoveryError::Unavailable(_))
    ));
    assert_eq!(
        fs::read(active_pointer).expect("unchanged generation pointer"),
        pointer_before
    );
    assert_eq!(
        recovered
            .recovery_anchor()
            .await
            .expect("original owner remains usable"),
        fixture.anchor
    );
    verifier.assert_checked_exactly();
    recovered.close().await;
}
