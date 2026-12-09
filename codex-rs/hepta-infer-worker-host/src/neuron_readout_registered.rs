//! Existing artifact eligibility composed with the original authorized worker.
//! No registry, signer, receipt issuer or adoption authority is created here.

use crate::final_use_authorizer::NeuronFinalUseEvidenceV1;
use std::fmt;
use std::fs::File;
use std::sync::Arc;

use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::load_selected_candidate;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellReadoutArtifactV1;
use codex_hepta_neuron::CellReadoutHostObserverV1;
use codex_hepta_types::Digest32;

use super::CellReconstructionExecutionV1;
use super::CellReconstructionWorkerV1;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronMicrobatchPlanV1;
use super::NeuronMicrobatchWorkerV1;
use super::SignedFinalUseGrant;
use super::readout_artifact::CellReconstructionArtifactProfileV1;
use super::readout_artifact::Error;
use super::readout_artifact::Result;
use super::readout_artifact::cell_reconstruction_artifact_manifest_v1;
use super::readout_artifact::projection;
use super::system_unix_ms;

/// A completed invocation remains history if postchecks reject continued use.
/// Its original acknowledgement is retained; this error never rolls it back.
#[derive(Debug)]
pub enum RegisteredCellReconstructionErrorV1 {
    Admission(Error),
    Worker(NeuronMicrobatchErrorV1),
    DispatchRejected {
        cause: Error,
        worker_error: NeuronMicrobatchErrorV1,
    },
    CompletedUnavailable {
        cause: Error,
        historical_execution: Box<CellReconstructionExecutionV1>,
    },
}

impl fmt::Display for RegisteredCellReconstructionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Admission(error) => write!(formatter, "readout admission: {error}"),
            Self::Worker(error) => write!(formatter, "original readout worker: {error}"),
            Self::DispatchRejected {
                cause,
                worker_error,
            } => {
                write!(
                    formatter,
                    "readout dispatch admission: {cause}; original worker: {worker_error}"
                )
            }
            Self::CompletedUnavailable { cause, .. } => {
                write!(
                    formatter,
                    "readout completed; current postcheck refused: {cause}"
                )
            }
        }
    }
}

impl std::error::Error for RegisteredCellReconstructionErrorV1 {}

struct Admission {
    cache: RevalidatingCandidate,
    manifest: ValidatedArtifactManifestV2,
    ancestors: Vec<ValidatedArtifactManifestV2>,
    selection: SignedArtifactSelectionV1,
    selector: Arc<ArtifactSelectionVerifierV1>,
    owner_trust: Digest32,
}

impl Admission {
    fn check(&mut self, owner: &LearningArtifactOwnerService) -> Result<()> {
        if owner.trust_digest() != self.owner_trust {
            return Err("registered readout owner trust changed".into());
        }
        // Artifact and selector windows use whole Unix seconds. The worker's
        // FinalUse and plan windows remain in milliseconds. Never reuse caller
        // time across claim persistence or other waits before model execution.
        let current = owner.current_registry_view(system_unix_ms()? / 1000)?;
        let now = system_unix_ms()? / 1000;
        self.selector.verify(&self.selection, &current, now)?;
        for node in std::iter::once(&self.manifest).chain(&self.ancestors) {
            let id = &node.manifest.artifact_id;
            if validate_artifact_manifest_v2(node.manifest.clone(), now)? != *node
                || current.registry().manifest(id) != Some(&projection(node))
                || !current.registry().is_eligible(id)
                || owner
                    .withdrawal_registry()
                    .admit_manifest(node.manifest.clone(), now)?
                    != *node
            {
                return Err("registered readout or ancestor is no longer eligible".into());
            }
        }
        owner.revalidate_current_registry_view(&current, system_unix_ms()? / 1000)?;
        // This callback is read-only. Dispatch happens later through the original
        // worker and its independent FinalUse fence, never inside this callback.
        self.cache.with_current(current, |_| ())?;
        Ok(())
    }
}

/// An immutable selected readout; every attempt checks the actual artifact owner
/// before dispatch, inside the private invocation, and after the terminal ACK.
/// Any failure closes it. Trust replacement requires explicit reload.
///
/// FinalUse's fence is not an Artifact-registry lock. The shared owner borrow
/// excludes same-instance publication, not distributed changes or future use.
/// Outputs and late-failure acknowledgements retain their original DENY_ALL
/// authority. This type neither installs inference.control nor grants adoption.
pub struct RegisteredCellReconstructionWorkerV1<O: CellReadoutHostObserverV1> {
    model: CellReconstructionWorkerV1<O>,
    admission: Option<Admission>,
}

impl<O: CellReadoutHostObserverV1> RegisteredCellReconstructionWorkerV1<O> {
    #[allow(clippy::too_many_arguments)]
    pub fn load_selected(
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        manifest: ValidatedArtifactManifestV2,
        ancestors: Vec<ValidatedArtifactManifestV2>,
        selection: SignedArtifactSelectionV1,
        selector: Arc<ArtifactSelectionVerifierV1>,
        definition: &CellDefinitionV1,
        observer: O,
    ) -> Result<Self> {
        let now = system_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        let verified = selector.verify(&selection, &current, now)?;
        let mut cache = load_selected_candidate(snapshot, payload, verified)?;
        if cache.spec().manifest != projection(&manifest) {
            return Err("selected registry record differs from full readout V2".into());
        }
        owner.revalidate_current_registry_view(&current, system_unix_ms()? / 1000)?;
        let model = cache.with_current(current, |bytes| -> Result<_> {
            let artifact =
                CellReadoutArtifactV1::from_bytes(bytes, manifest.manifest.bytes_digest)?;
            let value = &manifest.manifest;
            let expected = cell_reconstruction_artifact_manifest_v1(
                definition,
                &artifact,
                CellReconstructionArtifactProfileV1 {
                    artifact_id: value.artifact_id.clone(),
                    producer_id: value.producer_id.clone(),
                    training_code_digest: value.training_code_digest,
                    provenance_mode: value.provenance_mode,
                    source_dataset_digests: value.source_dataset_digests.clone(),
                    created_at: value.created_at,
                    expires_at: value.expires_at,
                },
                &ancestors,
                system_unix_ms()? / 1000,
            )?;
            if expected != manifest {
                return Err("registered readout payload/definition/lineage mismatch".into());
            }
            Ok(CellReconstructionWorkerV1::from_bytes(
                definition,
                bytes,
                manifest.manifest.bytes_digest,
                observer,
            )?)
        })??;
        let mut admission = Admission {
            cache,
            manifest,
            ancestors,
            selection,
            selector,
            owner_trust: owner.trust_digest(),
        };
        admission.check(owner)?;
        Ok(Self {
            model,
            admission: Some(admission),
        })
    }

    pub fn execute_authorized(
        &mut self,
        owner: &LearningArtifactOwnerService,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        signed: &SignedFinalUseGrant,
        resources: NeuronHostResourceSampleV1,
    ) -> std::result::Result<CellReconstructionExecutionV1, RegisteredCellReconstructionErrorV1>
    {
        self.execute_with_check(
            worker,
            now_unix_ms,
            plan,
            NeuronFinalUseEvidenceV1::IssuerOnly(signed),
            resources,
            |admission| admission.check(owner),
        )
    }

    // Crate-internal: each check is read-only. No public callback can mint
    // or populate a feature receipt; the original worker remains the only path.
    fn execute_with_check(
        &mut self,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        evidence: NeuronFinalUseEvidenceV1<'_>,
        resources: NeuronHostResourceSampleV1,
        mut check: impl FnMut(&mut Admission) -> Result<()>,
    ) -> std::result::Result<CellReconstructionExecutionV1, RegisteredCellReconstructionErrorV1>
    {
        use RegisteredCellReconstructionErrorV1 as Failure;
        let mut admission = self
            .admission
            .take()
            .ok_or_else(|| Failure::Admission("registered readout reader is closed".into()))?;
        check(&mut admission).map_err(Failure::Admission)?;
        let mut dispatch_failure = None;
        let executed = self.model.execute_with_evidence_checked(
            worker,
            now_unix_ms,
            plan,
            evidence,
            resources,
            || match check(&mut admission) {
                Ok(()) => Ok(()),
                Err(error) => {
                    dispatch_failure = Some(error);
                    Err(NeuronMicrobatchErrorV1::BackendRejected)
                }
            },
        );
        let execution = match executed {
            Ok(execution) => execution,
            Err(worker_error) => {
                return Err(match dispatch_failure {
                    Some(cause) => Failure::DispatchRejected {
                        cause,
                        worker_error,
                    },
                    None => Failure::Worker(worker_error),
                });
            }
        };
        if let Err(cause) = check(&mut admission) {
            return Err(Failure::CompletedUnavailable {
                cause,
                historical_execution: Box::new(execution),
            });
        }
        self.admission = Some(admission);
        Ok(execution)
    }
}

#[path = "neuron_readout_live.rs"]
mod live;
pub use live::RegisteredCellDispatchV1;
pub use live::RegisteredCellReadbackV1;
pub use live::RegisteredCellWithdrawalRecorderV1;
