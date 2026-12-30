//! Typed memory parameters at the actual durable learning-artifact owner.
//!
//! Publication reuses the existing fenced, retryable service. Read admission
//! additionally requires an independently verified selection and authenticated
//! CURRENT on every use. A model candidate cannot select or activate itself.

use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::GuardedSelectedCandidateV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::RegistrySnapshotReceipt;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::WithdrawalBoundArtifactAdmissionV3;
use codex_hepta_learning_artifacts::load_guarded_selected_candidate_v1;
use codex_hepta_learning_artifacts::validate_artifact_publication_v3;
use codex_hepta_types::Digest32;

#[path = "inventory_cell_release_bundle.rs"]
mod release_bundle;
pub(crate) use release_bundle::InventoryCellDecodeTokenV1;
pub use release_bundle::InventoryCellReleaseBundleV1;
pub(crate) use release_bundle::Sealed;

struct InstalledBundle<B: InventoryCellReleaseBundleV1> {
    candidate: GuardedSelectedCandidateV1,
    bundle: Arc<B>,
    admission: WithdrawalBoundArtifactAdmissionV3,
    selected_current: RegistrySnapshotReceipt,
    installed_at: u64,
    owner_trust_digest: Digest32,
    selector_trust_digest: Digest32,
    available: bool,
}

/// The inventory profile uses the existing authoritative artifact owner.
/// Restart still needs a fresh independent signed selection. This host cannot
/// create writer authority, activate a model or dispatch external effects.
pub struct TypedInventoryCellReleaseHostV1<B: InventoryCellReleaseBundleV1> {
    service: Arc<Mutex<LearningArtifactOwnerService>>,
    selection_verifier: ArtifactSelectionVerifierV1,
    selected: Mutex<Option<InstalledBundle<B>>>,
}

impl<B: InventoryCellReleaseBundleV1> TypedInventoryCellReleaseHostV1<B> {
    pub fn new(
        service: Arc<Mutex<LearningArtifactOwnerService>>,
        selection_verifier: ArtifactSelectionVerifierV1,
    ) -> Self {
        Self {
            service,
            selection_verifier,
            selected: Mutex::new(/*t*/ None),
        }
    }

    /// Publish exact typed bytes through the existing owner transaction. An
    /// owner snapshot is historical evidence; the runtime reacquires its live
    /// cut before and after every read. Publishing does not select a reader.
    pub fn publish(
        &self,
        mut request: LearningArtifactPublishRequestV1,
        snapshot: &B::OwnerSnapshot,
    ) -> Result<ArtifactPublicationReceiptV1, String> {
        let now = now()?;
        let manifest = &request.admission.validated_manifest.manifest;
        let bundle = B::decode(
            &request.payload,
            manifest.bytes_digest,
            InventoryCellDecodeTokenV1::new(),
        )?;
        bundle.validate_owner_snapshot(snapshot)?;
        bundle.validate_manifest(manifest)?;
        let mut service = self
            .service
            .lock()
            .map_err(|_| "memory artifact owner lock poisoned".to_string())?;
        validate_admission(&service, &request.admission, now)?;
        request.now = now;
        service.publish(request).map_err(|error| error.to_string())
    }

    /// Verify the original signed selection against this service's actual
    /// CURRENT while retaining the service mutex. The old opaque selection
    /// input did not retain enough public context for current owner checks;
    /// callers now supply the signed evidence, never a self-declared pin.
    pub fn install_selected(
        &self,
        snapshot: File,
        payload: File,
        signed_selection: SignedArtifactSelectionV1,
        admission: WithdrawalBoundArtifactAdmissionV3,
    ) -> Result<(), String> {
        let service = self
            .service
            .lock()
            .map_err(|_| "memory artifact owner lock poisoned".to_string())?;
        let admitted_at = now()?;
        validate_admission(&service, &admission, admitted_at)?;
        let current: VerifiedCurrentRegistryViewV1 = service
            .current_registry_view(admitted_at)
            .map_err(|error| error.to_string())?;
        let selected_current = current.receipt();
        let owner_trust_digest = current.trust_digest();
        let selection = self
            .selection_verifier
            .verify(&signed_selection, &current, admitted_at)
            .map_err(|error| error.to_string())?;
        if selection.authority().grants_any() {
            return Err("memory artifact selection grants effects".to_string());
        }
        let selector_trust_digest = selection.trust_digest();
        let mut candidate = load_guarded_selected_candidate_v1(
            snapshot,
            payload,
            selection,
            &self.selection_verifier,
            admitted_at,
        )
        .map_err(|error| error.to_string())?;
        validate_pin(candidate.manifest(), &admission)?;
        // File loading can take time. Recheck the actual owner and both
        // retained validity windows after it, without releasing this owner.
        let installed_at = now()?;
        validate_admission(&service, &admission, installed_at)?;
        service
            .revalidate_current_registry_view(&current, installed_at)
            .map_err(|error| error.to_string())?;
        let manifest = &admission.validated_manifest.manifest;
        let bundle = candidate
            .with_current(&self.selection_verifier, current, installed_at, |bytes| {
                let decoded = B::decode(
                    bytes,
                    manifest.bytes_digest,
                    InventoryCellDecodeTokenV1::new(),
                )?;
                decoded.validate_manifest(manifest)?;
                Ok::<_, String>(decoded)
            })
            .map_err(|error| error.to_string())??;
        let mut selected = self
            .selected
            .lock()
            .map_err(|_| "memory selection lock poisoned".to_string())?;
        if let Some(old) = selected.as_ref() {
            let same_version = bundle.generation() == old.bundle.generation()
                && bundle.bundle_digest() == old.bundle.bundle_digest()
                && candidate.manifest() == old.candidate.manifest();
            let valid_successor = old.bundle.generation().get().checked_add(/*rhs*/ 1)
                == Some(bundle.generation().get())
                && manifest.predecessor_ids == vec![old.candidate.manifest().artifact_id.clone()];
            if bundle.scope() != old.bundle.scope() || (!same_version && !valid_successor) {
                return Err("memory artifact generation rollback, fork or scope change".to_string());
            }
        }
        *selected = Some(InstalledBundle {
            candidate,
            bundle: Arc::new(bundle),
            admission,
            selected_current,
            installed_at,
            owner_trust_digest,
            selector_trust_digest,
            available: true,
        });
        Ok(())
    }

    pub fn load_current(&self) -> Result<Arc<B>, String> {
        let service = self
            .service
            .lock()
            .map_err(|_| "memory artifact owner lock poisoned".to_string())?;
        let mut selected = self
            .selected
            .lock()
            .map_err(|_| "memory selection lock poisoned".to_string())?;
        let state = selected
            .as_mut()
            .ok_or_else(|| "memory parameters have no verified selection".to_string())?;
        revalidate_state(&service, &self.selection_verifier, state, now()?)?;
        Ok(Arc::clone(&state.bundle))
    }

    pub fn revalidate(&self, bundle: &B) -> Result<(), String> {
        let service = self
            .service
            .lock()
            .map_err(|_| "memory artifact owner lock poisoned".to_string())?;
        let mut selected = self
            .selected
            .lock()
            .map_err(|_| "memory selection lock poisoned".to_string())?;
        let state = selected
            .as_mut()
            .ok_or_else(|| "memory parameters have no verified selection".to_string())?;
        if !std::ptr::eq(bundle, state.bundle.as_ref()) {
            return Err("memory reader retained a superseded selection".to_string());
        }
        revalidate_state(&service, &self.selection_verifier, state, now()?)
    }
}

fn revalidate_state<B: InventoryCellReleaseBundleV1>(
    service: &LearningArtifactOwnerService,
    verifier: &ArtifactSelectionVerifierV1,
    state: &mut InstalledBundle<B>,
    now: u64,
) -> Result<(), String> {
    if !state.available {
        return Err("memory selection failed freshness; explicit reload required".to_string());
    }
    // Mark unavailable before every fallible check. No stale fallback may
    // revive this reader after a failed CURRENT/withdrawal refresh.
    state.available = false;
    if now < state.installed_at {
        return Err("memory selection validity window elapsed".to_string());
    }
    validate_admission(service, &state.admission, now)?;
    let current: VerifiedCurrentRegistryViewV1 = service
        .current_registry_view(now)
        .map_err(|error| error.to_string())?;
    if current.receipt() != state.selected_current
        || current.trust_digest() != state.owner_trust_digest
        || current.trust_digest() != service.trust_digest()
        || state.selector_trust_digest != verifier.trust_digest()
    {
        return Err("memory registry changed; a new verified selection is required".to_string());
    }
    state
        .candidate
        .with_current(verifier, current, now, |_| ())
        .map_err(|error| error.to_string())?;
    state.available = true;
    Ok(())
}

fn validate_admission(
    service: &LearningArtifactOwnerService,
    admission: &WithdrawalBoundArtifactAdmissionV3,
    now: u64,
) -> Result<(), String> {
    let withdrawals = service.withdrawal_registry();
    validate_artifact_publication_v3(admission, withdrawals, now)
        .map_err(|error| error.to_string())?;
    // Admission receipts contain public fields. Recompute eligibility against
    // the actual owner frontier, not just their self-consistent digest.
    let checked = withdrawals
        .admit_manifest(admission.validated_manifest.manifest.clone(), now)
        .map_err(|error| error.to_string())?;
    if checked != admission.validated_manifest
        || checked
            .manifest
            .lineage_digests
            .iter()
            .any(|source| withdrawals.is_withdrawn(*source))
    {
        return Err(
            "memory artifact training lineage is withdrawn or admission differs".to_string(),
        );
    }
    Ok(())
}

fn validate_pin(
    pin: &ArtifactManifest,
    admission: &WithdrawalBoundArtifactAdmissionV3,
) -> Result<(), String> {
    let manifest = &admission.validated_manifest.manifest;
    let expected = ArtifactManifest {
        artifact_id: manifest.artifact_id.clone(),
        kind: manifest.kind,
        generation: manifest.generation,
        predecessor_id: manifest.predecessor_ids.first().cloned(),
        content_digest: manifest.bytes_digest,
        objective_digest: manifest.objective_class_digest,
        support_digest: admission.validated_manifest.manifest_digest,
        producer_id: manifest.producer_id.clone(),
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
    };
    if *pin != expected {
        return Err(
            "memory signed selection differs from complete parameter admission".to_string(),
        );
    }
    Ok(())
}

fn now() -> Result<u64, String> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .map_err(|error| error.to_string())
}

#[cfg(test)]
#[path = "inventory_cell_release_test_support.rs"]
pub(crate) mod test_support;
