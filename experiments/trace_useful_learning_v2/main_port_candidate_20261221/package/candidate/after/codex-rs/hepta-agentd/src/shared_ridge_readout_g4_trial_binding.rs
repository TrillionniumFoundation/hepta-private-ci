//! Historical fitted facts for a bounded trial request. No exported capability.
//! Every observation rereads the actual g3 and all inherited/successor sources.
//! Copying this record grants no export, evaluation, adoption or payment right.
use std::collections::BTreeSet;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_types::Digest32;
use serde::Serialize;
use serde_json::json;

use super::Error;
use super::Guard;
use super::RegisteredRidgeReadoutOwnerV1;
use super::RegisteredRidgeReadoutVersionV1;
use super::RidgeReadoutG4FittedCandidateV1;

/// Serialize-only historical metadata. There is no constructor or deserializer
/// that turns received bytes into a native owner, fitted candidate or grant.
#[derive(Clone, Debug, Serialize)]
#[serde(transparent)]
pub struct RidgeReadoutG4TrialBindingV1 {
    wire: serde_json::Value,
}

impl RidgeReadoutG4TrialBindingV1 {
    pub fn as_json(&self) -> &serde_json::Value {
        &self.wire
    }
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// Observe one completed fit against the actual current native owner.
    ///
    /// Normal inference may advance the captured journal prefix. This operation
    /// appends no event, does no fitting and leaves NoActionChange input intact.
    /// After the first source await, an error/cancel closes the held g3 consumer.
    /// The caller still needs the real export/evaluation permission at use time.
    pub async fn observe_g4_trial_binding_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        candidate: &mut RidgeReadoutG4FittedCandidateV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutG4TrialBindingV1, Error> {
        self.require_g4_fit_owner(expected, owner, now)?;
        let current = self.g4_fit_prefix()?;
        if self.identity != candidate.capture.registration
            || *expected != candidate.capture.version
            || current.binding != candidate.capture.prefix.binding
            || current.epoch != candidate.capture.prefix.epoch
            || !self.slot.journal.state.receipts.iter().any(|receipt| {
                receipt.sequence == candidate.capture.prefix.sequence
                    && receipt.checkpoint_digest == candidate.capture.prefix.checkpoint
                    && receipt.epoch == candidate.capture.prefix.epoch
            })
        {
            return Err(Error::Binding("trial fitted owner/model/prefix"));
        }
        let mut guard = Guard {
            owner: self,
            armed: true,
        };
        guard
            .owner
            .revalidate_ridge_g4_sources_v1(
                expected,
                &mut candidate.capture.prepared,
                owner,
                now,
            )
            .await?;
        let observed = guard
            .owner
            .g4_fit_observation(expected, &candidate.capture.prepared, owner, now)
            .await?;
        let fit = &candidate.fit;
        if observed != candidate.capture.observation
            || fit.deployed_head_digest() != observed.deployed.head_digest()
            || fit.anchor_head_digest() != observed.anchor.head_digest()
            || fit.numeric_snapshot_digest() != observed.input.numerical_snapshot_digest
            || fit.numeric_snapshot_bytes() != observed.snapshot_bytes
            || fit.regularization_q24() != observed.profile.regularization_q24()
            || fit.head().generation().get() != 4
        {
            return Err(Error::Binding("trial fitted numerical identity"));
        }
        guard
            .owner
            .revalidate_ridge_g4_sources_v1(
                expected,
                &mut candidate.capture.prepared,
                owner,
                now,
            )
            .await?;
        let after = guard
            .owner
            .g4_fit_observation(expected, &candidate.capture.prepared, owner, now)
            .await?;
        if after != observed || guard.owner.g4_fit_prefix()? != current {
            return Err(Error::Binding("trial current observation changed"));
        }

        let snapshot = candidate.capture.prepared.snapshot()?;
        let profile = &observed.profile;
        let contract = profile.contract()?.digest().map_err(crate::SharedRidgeCellErrorV1::from)?;
        let semantics = Digest32::of_parts(&[
            b"hepta.fixed-q24.readout-trial-semantics.v1",
            contract.as_array(),
            profile.encoder_digest().as_array(),
            profile.feature_schema_digest().as_array(),
            profile.normalization_digest().as_array(),
            profile.action_schema_digest().as_array(),
        ]);
        let family = Digest32::of_bytes(b"hepta.fixed-g1.g3g4-readout-trial.v1");
        let parent_root = Digest32::of_parts(&[
            b"hepta.readout-service-root.v1",
            semantics.as_array(),
            fit.deployed_head_digest().as_array(),
        ]);
        let candidate_root = Digest32::of_parts(&[
            b"hepta.readout-service-root.v1",
            semantics.as_array(),
            fit.head().head_digest().as_array(),
        ]);
        // Exclude proposal/work labels, sources, times and journal tails. The
        // same parameter update must not become new work just by renaming it.
        let update = Digest32::of_parts(&[
            b"hepta.readout-parameter-update.v1",
            parent_root.as_array(),
            candidate_root.as_array(),
        ]);
        let required_training: BTreeSet<_> = snapshot
            .members
            .iter()
            .map(|member| member.sample_id.to_string())
            .chain(snapshot.source_entry_digests.iter().map(ToString::to_string))
            .chain(
                observed
                    .input
                    .source_dataset_digests
                    .iter()
                    .map(ToString::to_string),
            )
            .collect();
        let source_datasets: Vec<_> = observed
            .input
            .source_dataset_digests
            .iter()
            .map(ToString::to_string)
            .collect();
        let feature_ids: Vec<_> = profile.feature_ids().iter().map(|id| id.as_str()).collect();
        let action_ids: Vec<_> = profile.action_ids().iter().map(|id| id.as_str()).collect();
        let registration = &candidate.capture.registration;
        let mut binding = serde_json::Map::new();
        binding.insert(
            "proposal_id".to_owned(),
            json!(candidate.proposal_id().as_str()),
        );
        binding.insert(
            "cell_id".to_owned(),
            json!(profile.cell_id().as_str()),
        );
        binding.insert(
            "family_root".to_owned(),
            json!(family.to_string()),
        );
        binding.insert(
            "semantics_root".to_owned(),
            json!(semantics.to_string()),
        );
        binding.insert(
            "parent_root".to_owned(),
            json!(parent_root.to_string()),
        );
        binding.insert(
            "candidate_root".to_owned(),
            json!(candidate_root.to_string()),
        );
        binding.insert(
            "update_digest".to_owned(),
            json!(update.to_string()),
        );
        binding.insert(
            "target_digest".to_owned(),
            json!(observed.target.digest().to_string()),
        );
        binding.insert(
            "parameter_scope".to_owned(),
            json!(observed.target.parameter_scope()),
        );
        binding.insert(
            "anchor_head_digest".to_owned(),
            json!(fit.anchor_head_digest().to_string()),
        );
        binding.insert(
            "anchor_generation".to_owned(),
            json!(1),
        );
        binding.insert(
            "deployed_head_digest".to_owned(),
            json!(fit.deployed_head_digest().to_string()),
        );
        binding.insert(
            "deployed_generation".to_owned(),
            json!(3),
        );
        binding.insert(
            "candidate_head_digest".to_owned(),
            json!(fit.head().head_digest().to_string()),
        );
        binding.insert(
            "candidate_generation".to_owned(),
            json!(4),
        );
        binding.insert(
            "genesis_manifest_digest".to_owned(),
            json!(observed.genesis_manifest.manifest_digest.to_string()),
        );
        binding.insert(
            "original_parent_manifest_digest".to_owned(),
            json!(observed.original_parent_manifest.manifest_digest.to_string()),
        );
        binding.insert(
            "deployed_manifest_digest".to_owned(),
            json!(observed.deployed_manifest.manifest_digest.to_string()),
        );
        binding.insert(
            "encoder_digest".to_owned(),
            json!(profile.encoder_digest().to_string()),
        );
        binding.insert(
            "feature_schema_digest".to_owned(),
            json!(profile.feature_schema_digest().to_string()),
        );
        binding.insert(
            "normalization_digest".to_owned(),
            json!(profile.normalization_digest().to_string()),
        );
        binding.insert(
            "action_schema_digest".to_owned(),
            json!(profile.action_schema_digest().to_string()),
        );
        binding.insert(
            "feature_ids".to_owned(),
            json!(feature_ids),
        );
        binding.insert(
            "action_ids".to_owned(),
            json!(action_ids),
        );
        binding.insert(
            "regularization_q24".to_owned(),
            json!(fit.regularization_q24().to_string()),
        );
        binding.insert(
            "snapshot_digest".to_owned(),
            json!(fit.numeric_snapshot_digest().to_string()),
        );
        binding.insert(
            "snapshot_bytes".to_owned(),
            json!(fit.numeric_snapshot_bytes().to_string()),
        );
        binding.insert(
            "member_index_digest".to_owned(),
            json!(observed.input.original_member_index_digest.to_string()),
        );
        binding.insert(
            "member_count".to_owned(),
            json!(observed.input.member_count),
        );
        binding.insert(
            "additional_members_vs_g3".to_owned(),
            json!(observed.input.additional_members_vs_g3),
        );
        binding.insert(
            "new_authorization_count".to_owned(),
            json!(observed.input.new_authorization_count),
        );
        binding.insert(
            "inherited_g3_training_closure".to_owned(),
            json!(observed.input.inherited_g3_training_closure.to_string()),
        );
        binding.insert(
            "training_closure_frontier".to_owned(),
            json!(observed.input.training_closure_frontier.to_string()),
        );
        binding.insert(
            "source_dataset_digests".to_owned(),
            json!(source_datasets),
        );
        binding.insert(
            "required_training_roots".to_owned(),
            json!(required_training),
        );
        binding.insert(
            "has_action_change".to_owned(),
            json!(fit.has_action_change()),
        );
        binding.insert(
            "namespace_digest".to_owned(),
            json!(registration.namespace_digest.to_string()),
        );
        binding.insert(
            "file_pair_digest".to_owned(),
            json!(registration.file_pair_digest.to_string()),
        );
        binding.insert(
            "ledger_identity_digest".to_owned(),
            json!(registration.ledger_identity_digest.to_string()),
        );
        binding.insert(
            "selector_trust_digest".to_owned(),
            json!(registration.selector_trust_digest.to_string()),
        );
        binding.insert(
            "artifact_trust_digest".to_owned(),
            json!(registration.artifact_trust_digest.to_string()),
        );
        binding.insert(
            "artifact_storage_binding".to_owned(),
            json!(registration.artifact_storage_binding.to_string()),
        );
        binding.insert(
            "epoch".to_owned(),
            json!(candidate.capture.version.epoch().to_string()),
        );
        binding.insert(
            "captured_journal_sequence".to_owned(),
            json!(candidate.capture.prefix.sequence.to_string()),
        );
        binding.insert(
            "captured_journal_checkpoint".to_owned(),
            json!(candidate.capture.prefix.checkpoint.to_string()),
        );
        binding.insert(
            "journal_binding_digest".to_owned(),
            json!(candidate.capture.prefix.binding.to_string()),
        );
        binding.insert(
            "fit_cost".to_owned(),
            json!({
                "numeric_elapsed_micros": candidate.cost.numeric_elapsed_micros.to_string(),
                "validated_operation_elapsed_micros": candidate.cost.validated_operation_elapsed_micros.to_string(),
                "reserved_numeric_working_bytes": candidate.cost.reserved_numeric_working_bytes.to_string()
            }),
        );
        let wire = json!({
            "schema": "hepta.g4-readout-trial-binding.v1",
            "binding": serde_json::Value::Object(binding),
            "observation": {
                "checked_at_unix_seconds": now.to_string(),
                "journal_sequence": current.sequence.to_string(),
                "journal_checkpoint": current.checkpoint.to_string(),
                "epoch": current.epoch.to_string(),
                "head_digest": observed.deployed.head_digest().to_string(),
                "namespace_digest": registration.namespace_digest.to_string()
            },
            "authority": {
                "source_export_authorized": false,
                "execution_authorized": false,
                "adoption_authorized": false,
                "settlement_authorized": false,
                "consensus_work_admitted": false,
                "production_activation": false
            }
        });
        if serde_json::to_vec(&wire).map_err(crate::SharedRidgeCellErrorV1::from)?.len()
            > 8 * 1024 * 1024
        {
            return Err(Error::Binding("trial binding byte capacity"));
        }
        guard.armed = false;
        Ok(RidgeReadoutG4TrialBindingV1 { wire })
    }
}
