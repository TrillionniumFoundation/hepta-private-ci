//! Original learning Evaluation receipts over the existing signed execution.
//! The host supplies an already enrolled Evaluator key, original files, witness
//! and Trainer connection. No key, role, holdout, Root or CURRENT is provisioned.
//! Qualification remains signed material: this owner does not establish its
//! publication sink's custody or assemble the production learning stage ports.

use std::fs::File;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence_eval::FinalHoldoutCasStoreV1;
use codex_hepta_intelligence_eval::ProductEvaluationExecutionClaimV1;
use codex_hepta_intelligence_eval::ProductEvaluationExecutionKeyV1;
use codex_hepta_intelligence_eval::ProductEvaluationExecutionStateV1;
use codex_hepta_intelligence_eval::ProductEvaluationExecutionStoreErrorV1;
use codex_hepta_intelligence_eval::ProductEvaluationExecutionStoreV1;
use codex_hepta_intelligence_eval::SignedEvaluationEvidenceV1;
use codex_hepta_intelligence_eval::TemporalEvaluationPlan;
use codex_hepta_intelligence_eval::evaluation_signing_payload_v2;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductEvaluationExecutionRequestV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductProviderErrorV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductQualificationContextV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductTimingEvidenceV1;
use codex_hepta_intelligence_eval::product_source16d_v1::product_evaluation_execution_key_v1;
use codex_hepta_learning_artifacts::FrozenLearningScopeV2;
use codex_hepta_learning_artifacts::LearningIterationCoordinatorV1;
use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1;
use codex_hepta_learning_artifacts::LearningIterationStageV1;
use codex_hepta_learning_artifacts::learning_iteration_receipt_signing_bytes_v1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_signed_actor_separation;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::LearningIterationRuntimeErrorV1;
use crate::Source16dLearningIterationEvidenceClientV1 as LearningIterationEvidenceClientV1;
use crate::learning_owner_evidence;
use crate::learning_owner_journal::LearningOriginalOwnerErrorV1 as OwnerError;
use crate::learning_owner_journal::LearningOwnerJournalV1;
use crate::neuron_cell_evaluation_qualification_owner::TrainingRead;
use crate::neuron_cell_evaluation_source16d::CellEvaluationErrorV1;
use crate::neuron_cell_evaluation_source16d::CellEvaluationJournalsV1;
use crate::neuron_cell_evaluation_source16d::CellEvaluationPlanV1;
use crate::neuron_cell_evaluation_source16d::CellEvaluationQualificationRequestV1;
use crate::neuron_cell_evaluation_source16d::CellEvaluationQualificationV1;
use crate::neuron_cell_evaluation_source16d::CellEvaluationReceiptV1;
use crate::neuron_cell_evaluation_source16d::CellEvaluationRunnerV1;
use crate::neuron_cell_evaluation_source16d::CellLearningEvaluationErrorV1;
use crate::neuron_cell_evaluation_source16d::OriginalCellEvaluationSigningConfigV1;
use crate::neuron_cell_evaluation_source16d::prepare_cell_learning_evaluation_v1;
use crate::neuron_cell_evaluation_training_source::OriginalCellEvaluationTrainerReadbackV1;

#[path = "neuron_cell_evaluation_receipt_operation.rs"]
mod operation;

#[derive(Debug, thiserror::Error)]
pub enum OriginalCellEvaluationReceiptErrorV1 {
    #[error("original Evaluation owner: {0}")]
    Owner(#[from] OwnerError),
    #[error("original Cell execution: {0}")]
    Cell(#[from] CellEvaluationErrorV1),
    #[error("original qualification: {0}")]
    Preparation(#[from] CellLearningEvaluationErrorV1),
    #[error("original iteration: {0}")]
    Iteration(#[from] LearningIterationError),
    #[error("original Trainer connection: {0}")]
    Trainer(#[from] LearningIterationRuntimeErrorV1),
    #[error("original role evidence: {0}")]
    Evidence(#[from] SignedEvidenceError),
}
type Error = OriginalCellEvaluationReceiptErrorV1;

/// Fixed by the original host before giving this owner its signing capability.
/// The Training cut, Cell comparison and original execution namespace are exact.
#[derive(Clone)]
pub struct OriginalCellEvaluationReceiptConfigV1 {
    pub training: LearningIterationSnapshotV1,
    pub scope: FrozenLearningScopeV2,
    pub plan: CellEvaluationPlanV1,
    pub signing: OriginalCellEvaluationSigningConfigV1,
}

#[path = "neuron_cell_evaluation_receipt_sources.rs"]
mod sources;
pub use sources::OriginalCellEvaluationReceiptSourcesV1;
pub(crate) use sources::ReceiptSources;

enum HostOrigin {
    FreshCreate,
    ReadbackOnly,
}

pub struct OriginalCellEvaluationReceiptOwnerV1<W: AnchorWitnessStore> {
    journal: LearningOwnerJournalV1<W>,
    config: OriginalCellEvaluationReceiptConfigV1,
    key: SigningKey,
    execution: ProductEvaluationExecutionKeyV1,
    saved: ProductEvaluationExecutionKeyV1,
    host_origin: HostOrigin,
}

impl<W: AnchorWitnessStore> OriginalCellEvaluationReceiptOwnerV1<W> {
    // A shared host observation belongs only to its actual external Trainer
    // connection. OriginalQ24 keeps its independent original-owner readback.
    async fn original_training_evidence(
        &self,
        trainer: OriginalCellEvaluationTrainerReadbackV1<'_>,
        snapshot: &LearningIterationSnapshotV1,
        training: TrainingRead<'_>,
    ) -> Result<SignedLearningEvidenceV1, Error> {
        match (trainer, training) {
            (OriginalCellEvaluationTrainerReadbackV1::External(client), training) => {
                training
                    .receipt_evidence(
                        OriginalCellEvaluationTrainerReadbackV1::External(client),
                        snapshot,
                        &self.config,
                    )
                    .await
            }
            (
                original @ OriginalCellEvaluationTrainerReadbackV1::OriginalQ24(_),
                TrainingRead::Independent,
            ) => Ok(OriginalCellEvaluationTrainerReadbackV1::readback(
                &original,
                snapshot,
                self.training()?,
            )
            .await?),
            (
                OriginalCellEvaluationTrainerReadbackV1::OriginalQ24(_),
                TrainingRead::Operation(_),
            ) => Err(OwnerError::Binding(
                "shared external Trainer observation cannot replace original Q24 readback",
            )
            .into()),
        }
    }

    pub(crate) fn require_original_training(
        &self,
        training: &LearningIterationSnapshotV1,
        scope: &FrozenLearningScopeV2,
    ) -> Result<(), Error> {
        if training != &self.config.training || scope != &self.config.scope {
            return Err(OwnerError::Binding("exact original Evaluation training cut").into());
        }
        validate_config(&self.config, &self.key)?;
        Ok(())
    }

    /// Reuse the original execution-key restriction when composing Model
    /// inputs. The aggregate cannot substitute an execution namespace by
    /// reading the underlying store through a less specific runner entry.
    pub(crate) fn read_original_execution<
        S: FinalHoldoutCasStoreV1,
        C: AnchorWitnessStore,
        F: AnchorWitnessStore,
        E: ProductEvaluationExecutionStoreV1,
    >(
        &self,
        mut source: ReceiptSources<'_, S, C, F, E>,
    ) -> Result<CellEvaluationReceiptV1, Error> {
        self.prepare(&mut source).map(|(_, execution)| execution)
    }

    /// Preserve the original external-client API and its pinned peer checks.
    pub async fn attest_original_completion<
        S: FinalHoldoutCasStoreV1,
        C: AnchorWitnessStore,
        F: AnchorWitnessStore,
        E: ProductEvaluationExecutionStoreV1,
    >(
        &mut self,
        source: OriginalCellEvaluationReceiptSourcesV1<'_, S, C, F, E>,
    ) -> Result<(LearningIterationReceiptV1, SignedLearningEvidenceV1), Error> {
        self.attest_original_sources(source.into()).await
    }

    /// The external path keeps its exact existing readback-only semantics.
    pub async fn readback<
        S: FinalHoldoutCasStoreV1,
        C: AnchorWitnessStore,
        F: AnchorWitnessStore,
        E: ProductEvaluationExecutionStoreV1,
    >(
        &mut self,
        source: OriginalCellEvaluationReceiptSourcesV1<'_, S, C, F, E>,
    ) -> Result<(LearningIterationReceiptV1, SignedLearningEvidenceV1), Error> {
        self.readback_sources(source.into()).await
    }

    pub fn create(
        file: File,
        witness: W,
        config: OriginalCellEvaluationReceiptConfigV1,
        key: SigningKey,
    ) -> Result<Self, Error> {
        let (execution, saved) = validate_config(&config, &key)?;
        let journal = LearningOwnerJournalV1::create(file, witness, saved.binding_digest)?;
        Ok(Self {
            journal,
            config,
            key,
            execution,
            saved,
            host_origin: HostOrigin::FreshCreate,
        })
    }

    /// Reopen the same file and independent witness. This never signs or
    /// resolves Pending, and cannot renew an original validity window.
    pub fn recover(
        file: File,
        witness: W,
        config: OriginalCellEvaluationReceiptConfigV1,
        key: SigningKey,
    ) -> Result<Self, Error> {
        let (execution, saved) = validate_config(&config, &key)?;
        let journal = LearningOwnerJournalV1::recover(file, witness, saved.binding_digest)?;
        Ok(Self {
            journal,
            config,
            key,
            execution,
            saved,
            host_origin: HostOrigin::ReadbackOnly,
        })
    }

    /// Sign only the exact Evaluation reconstructed from the original completed
    /// execution and current, independent Trainer evidence. The durable claim
    /// precedes signing; ambiguous claims never retry the signing closure.
    pub(crate) async fn attest_original_sources<
        S: FinalHoldoutCasStoreV1,
        C: AnchorWitnessStore,
        F: AnchorWitnessStore,
        E: ProductEvaluationExecutionStoreV1,
    >(
        &mut self,
        source: ReceiptSources<'_, S, C, F, E>,
    ) -> Result<(LearningIterationReceiptV1, SignedLearningEvidenceV1), Error> {
        self.attest_sources_with_training(source, TrainingRead::Independent)
            .await
    }

    /// Read the original signature, including after the work deadline while all
    /// original evidence remains current. No claim, signature or holdout release
    /// occurs. Missing, Pending and invalid evidence are errors, never NoUpdate.
    pub(crate) async fn readback_sources<
        S: FinalHoldoutCasStoreV1,
        C: AnchorWitnessStore,
        F: AnchorWitnessStore,
        E: ProductEvaluationExecutionStoreV1,
    >(
        &mut self,
        source: ReceiptSources<'_, S, C, F, E>,
    ) -> Result<(LearningIterationReceiptV1, SignedLearningEvidenceV1), Error> {
        self.readback_sources_with_training(source, TrainingRead::Independent)
            .await
    }

    pub(crate) fn original_host_profile(&self) -> (&OriginalCellEvaluationReceiptConfigV1, bool) {
        (
            &self.config,
            matches!(self.host_origin, HostOrigin::ReadbackOnly),
        )
    }

    /// Final physical read for the closed host, after its complete panel I/O.
    /// This never claims, signs, restores missing state or renews a window.
    pub(crate) fn require_original_host_completed(
        &mut self,
        receipt: &LearningIterationReceiptV1,
        signed: &SignedLearningEvidenceV1,
    ) -> Result<(), Error> {
        let payload = learning_iteration_receipt_signing_bytes_v1(receipt)?;
        let expected = learning_owner_evidence::encode(&payload, signed)?;
        if self.journal.read(&self.saved)? != expected {
            return Err(OwnerError::CommitUncertain.into());
        }
        Ok(())
    }

    fn training(&self) -> Result<&LearningIterationReceiptV1, Error> {
        // Construction validates this exact, nonempty Training cut.
        self.config
            .training
            .receipts
            .last()
            .ok_or(OwnerError::Binding("original Training cut").into())
    }

    fn prepare<
        S: FinalHoldoutCasStoreV1,
        C: AnchorWitnessStore,
        F: AnchorWitnessStore,
        E: ProductEvaluationExecutionStoreV1,
    >(
        &self,
        source: &mut ReceiptSources<'_, S, C, F, E>,
    ) -> Result<(LearningIterationReceiptV1, CellEvaluationReceiptV1), Error> {
        LearningIterationCoordinatorV1::from_snapshot(source.snapshot.clone())?;
        self.config.scope.validate_snapshot(source.snapshot)?;
        if source.snapshot.request != self.config.training.request
            || source.snapshot.owners != self.config.training.owners
            || !source
                .snapshot
                .receipts
                .starts_with(&self.config.training.receipts)
            || source.context.evaluator != self.config.signing.signer.principal
        {
            return Err(OwnerError::Binding("original Evaluation scope and principal").into());
        }
        let clock = || now().map_err(|_| ProductProviderErrorV1::Unavailable);
        let runner: &mut CellEvaluationRunnerV1<S> = source.runner;
        let evaluation = runner.readback_completed(
            &self.config.plan,
            CellEvaluationJournalsV1 {
                candidate: source.journals.candidate,
                fixed_expert: source.journals.fixed_expert,
            },
            &ProductEvaluationExecutionRequestV1 {
                plan: self.config.plan.product_plan(),
                candidate_plan: source.candidate_plan,
                baseline_plan: source.baseline_plan,
                evaluator: &self.config.signing.signer.principal,
                verifier: &self.config.signing.verifier,
                clock: &clock,
            },
            &mut OriginalExecution {
                inner: source.executions,
                key: &self.execution,
            },
        )?;
        let timing = match &source.timing {
            ProductTimingEvidenceV1::Qualification => ProductTimingEvidenceV1::Qualification,
            ProductTimingEvidenceV1::SystemLongitudinal {
                timing,
                minimum_window_micros,
            } => ProductTimingEvidenceV1::SystemLongitudinal {
                timing,
                minimum_window_micros: *minimum_window_micros,
            },
        };
        let receipt = prepare_cell_learning_evaluation_v1(
            source.runner,
            &self.config.training,
            &evaluation,
            source.qualification,
            &CellEvaluationQualificationRequestV1 {
                context: source.context,
                evidence: source.evidence,
                timing,
                verifier: &self.config.signing.verifier,
                now: now()?,
            },
        )?;
        if source
            .snapshot
            .receipts
            .get(self.config.training.receipts.len())
            .is_some_and(|saved| saved != &receipt)
        {
            return Err(OwnerError::Binding("original retained Evaluation receipt").into());
        }
        Ok((receipt, evaluation))
    }

    fn authenticate_roles<
        S: FinalHoldoutCasStoreV1,
        C: AnchorWitnessStore,
        F: AnchorWitnessStore,
        E,
    >(
        &self,
        source: &ReceiptSources<'_, S, C, F, E>,
        execution: &CellEvaluationReceiptV1,
        training: &SignedLearningEvidenceV1,
    ) -> Result<(), Error> {
        let config = &self.config.signing;
        let now = now()?;
        config.verifier.require_signer_binding(
            LearningEvidenceRoleV1::Evaluator,
            &config.signer,
            now,
        )?;
        let generator = config.verifier.verify(
            LearningEvidenceRoleV1::Generator,
            training,
            &learning_iteration_receipt_signing_bytes_v1(self.training()?)?,
            now,
        )?;
        let bundle = source
            .runner
            .qualification_bundle(execution, source.context)?;
        let payload = evaluation_signing_payload_v2(&bundle, &config.plan.metric_roles)
            .map_err(|_| OwnerError::Binding("original qualification payload"))?;
        let evaluator = config.verifier.verify(
            LearningEvidenceRoleV1::Evaluator,
            &source.evidence.evaluator_bundle,
            &payload,
            now,
        )?;
        if generator.principal() != &source.context.generator
            || generator.principal().principal_id != self.config.training.owners.trainer
            || evaluator.principal() != &config.signer.principal
            || evaluator.controller_id() != &config.signer.controller_id
        {
            return Err(OwnerError::Binding("original Training and Evaluation principals").into());
        }
        verify_signed_actor_separation(&generator, &evaluator, now)?;
        Ok(())
    }
}

fn validate_config(
    config: &OriginalCellEvaluationReceiptConfigV1,
    key: &SigningKey,
) -> Result<
    (
        ProductEvaluationExecutionKeyV1,
        ProductEvaluationExecutionKeyV1,
    ),
    Error,
> {
    let coordinator = LearningIterationCoordinatorV1::from_snapshot(config.training.clone())?;
    config.scope.validate_snapshot(&config.training)?;
    let signing = &config.signing;
    if coordinator.next_stage() != Some(LearningIterationStageV1::Evaluation)
        || key.verifying_key().to_bytes() != signing.signer.verifying_key
        || signing.signer.principal.principal_id != config.training.owners.evaluator
        || config.training.owners.evidence_trust_digest != signing.verifier.trust_digest()
        || config.training.request.envelope.objective_digest != signing.verifier.objective_digest()
        || config.plan.product_plan() != &signing.plan
        || config.plan.record().learning_evaluation_profile
            != Some(config.training.request.evaluation_profile.into_array())
        || !(1..=86_400).contains(&signing.maximum_signature_lifetime_seconds)
    {
        return Err(OwnerError::Binding("original Evaluation signing capability").into());
    }
    signing.verifier.require_signer_binding(
        LearningEvidenceRoleV1::Evaluator,
        &signing.signer,
        now()?,
    )?;
    let execution = product_evaluation_execution_key_v1(
        &signing.plan,
        signing.execution_namespace,
        &signing.signer.principal,
    )
    .map_err(|_| OwnerError::Binding("original execution identity"))?;
    let saved = ProductEvaluationExecutionKeyV1 {
        plan_id: config.training.request.operation_id.clone(),
        binding_digest: Digest32::of_parts(&[
            b"hepta.agentd.original-evaluation-receipt.v1\0",
            config.training.head_digest.as_array(),
            config.scope.binding().as_array(),
            execution.binding_digest.as_array(),
            signing.verifier.trust_digest().as_array(),
            &signing.maximum_signature_lifetime_seconds.to_be_bytes(),
        ]),
    };
    Ok((execution, saved))
}

// Restrict the original store to the host-pinned execution key. The runner
// derives that key from its actual holdout namespace, not from caller metadata.
struct OriginalExecution<'a, E> {
    inner: &'a mut E,
    key: &'a ProductEvaluationExecutionKeyV1,
}
impl<E: ProductEvaluationExecutionStoreV1> ProductEvaluationExecutionStoreV1
    for OriginalExecution<'_, E>
{
    fn claim(
        &mut self,
        _: &ProductEvaluationExecutionKeyV1,
    ) -> Result<ProductEvaluationExecutionClaimV1, ProductEvaluationExecutionStoreErrorV1> {
        Err(ProductEvaluationExecutionStoreErrorV1::Rejected)
    }
    fn complete(
        &mut self,
        _: &ProductEvaluationExecutionKeyV1,
        _: &[u8],
    ) -> Result<(), ProductEvaluationExecutionStoreErrorV1> {
        Err(ProductEvaluationExecutionStoreErrorV1::Rejected)
    }
    fn readback(
        &mut self,
        key: &ProductEvaluationExecutionKeyV1,
    ) -> Result<ProductEvaluationExecutionStateV1, ProductEvaluationExecutionStoreErrorV1> {
        if key != self.key {
            return Err(ProductEvaluationExecutionStoreErrorV1::Conflict);
        }
        ProductEvaluationExecutionStoreV1::readback(self.inner, key)
    }
}
fn evidence_id(identity: Digest32) -> Result<StableId, OwnerError> {
    StableId::new(format!("original-evaluation-receipt:{identity}"))
        .map_err(|_| OwnerError::Binding("evidence id"))
}
fn now() -> Result<u64, OwnerError> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .map_err(|_| OwnerError::Binding("original owner clock"))
}

impl OriginalCellEvaluationReceiptOwnerV1<codex_hepta_neuron::FileAnchorWitnessStore> {
    /// Move this original Evaluator capability into the fixed panel host.
    /// The private create/recover/attempt history determines execution versus
    /// readback. The caller cannot select or reset that history.
    pub fn into_original_evaluation_host(
        self,
        panel: crate::OriginalCellEvaluationPanelOwnerV1<
            codex_hepta_neuron::FileAnchorWitnessStore,
            codex_hepta_neuron::FileAnchorWitnessStore,
            codex_hepta_neuron::FileAnchorWitnessStore,
            codex_hepta_neuron::FileAnchorWitnessStore,
        >,
    ) -> Result<crate::OriginalCellEvaluationHostV1, crate::OriginalCellEvaluationCommandErrorV1>
    {
        crate::OriginalCellEvaluationHostV1::from_original_receipt_owner(self, panel)
    }
}

#[cfg(test)]
impl<W: AnchorWitnessStore> OriginalCellEvaluationReceiptOwnerV1<W> {
    /// Fail the real original claim before any signature. This fixture seam
    /// exercises durable Pending; it never creates a completed receipt.
    pub(crate) fn fixture_pending_original_host(&mut self) -> anyhow::Result<()> {
        anyhow::ensure!(matches!(
            self.journal.read(&self.saved),
            Err(OwnerError::Store(
                ProductEvaluationExecutionStoreErrorV1::Missing
            )),
        ));
        self.host_origin = HostOrigin::ReadbackOnly;
        let result = self.journal.commit_once(&self.saved, || {
            Err(OwnerError::Binding(
                "explicit test failure after original claim",
            ))
        });
        anyhow::ensure!(matches!(result, Err(OwnerError::Binding(_))));
        anyhow::ensure!(matches!(
            self.journal.read(&self.saved),
            Err(OwnerError::Pending)
        ));
        Ok(())
    }
}
