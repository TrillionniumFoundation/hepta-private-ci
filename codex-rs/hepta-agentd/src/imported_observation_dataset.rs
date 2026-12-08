//! A distinct Dataset of today's native imports. It is never DatasetSnapshotV3,
//! Decision/Outcome/OPE material, independent confirmation, or an adoption grant.
use super::*;
use codex_hepta_learning_ledger::VerifiedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_signed_independent_roles_v1;
use serde_json::Value;

const PROFILE: &str = "hepta.imported-external-observation-dataset.v1";
#[path = "imported_count_prior.rs"]
pub(super) mod prior;
pub(crate) struct ImportedObservationDatasetProposalV1 {
    snapshot_id: StableId,
    consumer: FederationConsumerAccess,
    purpose: SharedExperiencePurposeV1,
    uses: Vec<SharedExperienceUseV1>,
    payload: Vec<u8>,
}
impl ImportedObservationDatasetProposalV1 {
    pub(crate) fn signing_payload(&self) -> &[u8] {
        &self.payload
    }
    pub(crate) fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.payload)
    }
}
pub(crate) struct ImportedObservationDatasetV1 {
    proposal: ImportedObservationDatasetProposalV1,
    evaluator: SignedLearningEvidenceV1,
    digest: Digest32,
}
impl ImportedObservationDatasetV1 {
    pub(crate) fn digest(&self) -> Digest32 {
        self.digest
    }
    pub(crate) fn original_descriptor(&self) -> ImportResult<Vec<u8>> {
        let e = &self.evaluator;
        Ok(serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.imported-observation-original-dataset.v1","dataset_sha256":self.digest.to_string(),
            "original_proposal_utf8":std::str::from_utf8(&self.proposal.payload)?,"evaluator":{"evidence_id":e.evidence_id.as_str(),"principal_id":e.principal_id.as_str(),
                "role":"evaluator","trust_digest":e.trust_digest.to_string(),"scope_digest":e.scope_digest.to_string(),"objective_digest":e.objective_digest.to_string(),
                "authority_epoch":e.authority_epoch,"issued_at":e.issued_at,"expires_at":e.expires_at,"payload_digest":e.payload_digest.to_string(),"signature":e.signature.to_vec()}}),
        )?)
    }
}
pub(crate) struct ImportedLiveSourceV1 {
    pub(super) id: String,
    pub(super) body: String,
    pub(super) original: ImportedExternalSourceV1,
}
pub(crate) struct ImportedObservationDatasetEntryV1<'a> {
    pub(super) sources: &'a [ImportedLiveSourceV1],
    pub(super) dataset: Digest32,
    pub(super) parameter_scope: &'a str,
    current: &'a dyn Fn() -> ImportResult<()>,
}
impl ImportedObservationDatasetEntryV1<'_> {
    pub(crate) fn check_current(&self) -> ImportResult<()> {
        (self.current)()
    }
    pub(crate) fn dataset_digest(&self) -> Digest32 {
        self.dataset
    }
}
pub(crate) struct ImportedObservationDatasetOutcomeV1<T> {
    pub(crate) outcome: T,
    pub(crate) provenance_postcheck: ImportResult<()>,
    pub(crate) memory_postcheck: ImportResult<()>,
    pub(crate) cost: ImportedDatasetScopeCostV1,
}

#[derive(Debug, serde::Serialize)]
pub(crate) struct ImportedDatasetScopeCostV1 {
    pub(crate) full_source_admission_nanos: u128,
    pub(crate) current_revalidation_calls: u64,
    pub(crate) current_revalidation_nanos: u128,
    pub(crate) callback_scope_nanos: u128,
}

struct Material {
    sources: Vec<ImportedLiveSourceV1>,
    metadata: Vec<Value>,
    observers: Vec<VerifiedLearningEvidenceV1>,
    trust: Option<(Digest32, u64)>,
}
// Only the original locked live source admission constructs this value. SQLite
// writer exclusion and the host CurrentCut mutex keep bodies/grants immutable.
// Deterministic byte/receipt/signature work is done once; every later use still
// reads the actual current trust and opaque evidence validity/revocation gates.
struct VerifiedDatasetScope {
    material: Material,
    evaluator: VerifiedLearningEvidenceV1,
}
impl ImportedObservationOwnerV1 {
    fn collect_live(&self, live: &HostCurrentReplaySourceEntryV1<'_>) -> ImportResult<Material> {
        live.check_current()?;
        let mut result = Material {
            sources: vec![],
            metadata: vec![],
            observers: vec![],
            trust: None,
        };
        let mut events = std::collections::BTreeSet::new();
        for evidence in live.sources() {
            let usage = evidence.usage();
            let memory = usage.memory();
            if usage.owner_id() != self.memory.owner_agent_id() || memory.citations.len() != 1 {
                return Err("original imported Memory owner/citation required".into());
            }
            let (envelope, receipt, source) = wire::decode(memory.content.as_bytes())?;
            let trust = (
                receipt.trust_distribution_sha256.parse()?,
                receipt.trust_generation,
            );
            if result
                .trust
                .replace(trust)
                .is_some_and(|previous| previous != trust)
            {
                return Err("imported source trust distributions differ".into());
            }
            if !events.insert((source.kind(), source.operation)) {
                return Err("duplicate external operation cannot create extra Dataset rows".into());
            }
            result.observers.push(self.authenticate(
                &envelope,
                &receipt,
                live.current_unix_milliseconds()?.0,
            )?);
            let SharedExperiencePurposeV1::Replay {
                parameter_scope,
                artifact_consumer,
            } = usage.purpose()
            else {
                return Err("actual Replay grant required".into());
            };
            result.metadata.push(serde_json::json!({"owner":usage.owner_id().as_str(),"policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),
                "consumer":usage.consumer().agent_id().as_str(),"consumer_workspace":usage.consumer().workspace_sha256().as_str(),
                "purpose":{"kind":"Replay","parameter_scope":parameter_scope,"artifact_consumer":artifact_consumer.as_str()},
                "expires_at_unix_seconds":usage.expires_at_unix_seconds(),"source_support_sha256":usage.source_support_digest().as_str(),
                "citations_sha256":evidence.citations_digest().as_str(),"memory":memory,"source_kind":source.kind(),
                "external_operation_sha256":source.operation.to_string(),"external_protocol_sha256":source.protocol.to_string()}));
            result.sources.push(ImportedLiveSourceV1 {
                id: memory.id.memory_id.as_str().into(),
                body: memory.content.clone(),
                original: source,
            });
        }
        // An imported state-management withdrawal must accompany its actual
        // original observation in this profile, under the same frozen protocol.
        for source in &result.sources {
            if source.original.kind() == "retract"
                && !result.sources.iter().any(|prior| {
                    prior.original.kind() == "observe"
                        && prior.original.operation == source.original.operation
                        && prior.original.protocol == source.original.protocol
                })
            {
                return Err(
                    "external retraction lacks its actual observation/protocol closure".into(),
                );
            }
        }
        live.check_current()?;
        Ok(result)
    }
    fn dataset_payload(snapshot: &StableId, material: &Material) -> ImportResult<Vec<u8>> {
        let bytes = serde_json::to_vec(
            &serde_json::json!({"schema":PROFILE,"snapshot_id":snapshot.as_str(),
            "origin":"native-received-content-bound-external-unanchored","native_execution_custody":false,"native_dataset_v3":false,
            "independent_science_n":0,"adoption_status":"NO_ADOPTION","sources":material.metadata}),
        )?;
        if bytes.len() > 1024 * 1024 {
            return Err("imported Dataset exceeds signed payload bound".into());
        }
        Ok(bytes)
    }

    pub(crate) async fn preview_dataset(
        &self,
        snapshot_id: StableId,
        consumer: FederationConsumerAccess,
        purpose: SharedExperiencePurposeV1,
        uses: Vec<SharedExperienceUseV1>,
        budget: SharedReplayConsumerBudgetV1,
    ) -> ImportResult<ImportedObservationDatasetProposalV1> {
        let result = self
            .memory
            .with_current_replay_sources_v1(
                &consumer,
                &purpose,
                &uses,
                budget,
                |live| -> ImportResult<_> {
                    Self::dataset_payload(&snapshot_id, &self.collect_live(live)?)
                },
            )
            .await?;
        result.source_postcheck?;
        Ok(ImportedObservationDatasetProposalV1 {
            snapshot_id,
            consumer,
            purpose,
            uses,
            payload: result.outcome?,
        })
    }

    fn validate_dataset(
        &self,
        live: &HostCurrentReplaySourceEntryV1<'_>,
        dataset: &ImportedObservationDatasetV1,
    ) -> ImportResult<VerifiedDatasetScope> {
        let material = self.collect_live(live)?;
        if Self::dataset_payload(&dataset.proposal.snapshot_id, &material)?
            != dataset.proposal.payload
        {
            return Err("original imported Dataset sources/permissions changed".into());
        }
        let now = live.current_unix_milliseconds()?.0;
        let evaluator = self
            .learning
            .try_with_writer(|writer| -> ImportResult<_> {
                if material.trust
                    != Some((
                        writer.trust_distribution_digest(),
                        writer.trust_generation(),
                    ))
                {
                    return Err("imported source trust changed before Dataset entry".into());
                }
                let evaluator = writer.verifier().verify(
                    LearningEvidenceRoleV1::Evaluator,
                    &dataset.evaluator,
                    &dataset.proposal.payload,
                    now,
                )?;
                for observer in &material.observers {
                    verify_signed_independent_roles_v1(observer, &evaluator, now)?;
                }
                Ok(evaluator)
            })??;
        live.check_current()?;
        Ok(VerifiedDatasetScope {
            material,
            evaluator,
        })
    }

    fn revalidate_dataset_scope(
        &self,
        live: &HostCurrentReplaySourceEntryV1<'_>,
        verified: &VerifiedDatasetScope,
    ) -> ImportResult<()> {
        let now = live.current_unix_milliseconds()?.0;
        self.learning
            .try_with_writer(|writer| -> ImportResult<()> {
                if verified.material.trust
                    != Some((
                        writer.trust_distribution_digest(),
                        writer.trust_generation(),
                    ))
                {
                    return Err("imported Dataset trust changed during its live scope".into());
                }
                verified
                    .evaluator
                    .revalidate_current(writer.verifier(), now)?;
                for observer in &verified.material.observers {
                    observer.revalidate_current(writer.verifier(), now)?;
                    verify_signed_independent_roles_v1(observer, &verified.evaluator, now)?;
                }
                Ok(())
            })??;
        live.check_current()?;
        Ok(())
    }

    pub(crate) async fn admit_dataset(
        &self,
        proposal: ImportedObservationDatasetProposalV1,
        evaluator: SignedLearningEvidenceV1,
        budget: SharedReplayConsumerBudgetV1,
    ) -> ImportResult<ImportedObservationDatasetV1> {
        let mut bytes = b"hepta.imported-observation-authenticated-dataset.v1".to_vec();
        let signing = evaluator.signing_bytes();
        for part in [
            proposal.payload.as_slice(),
            signing.as_slice(),
            evaluator.signature.as_slice(),
        ] {
            bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());
            bytes.extend_from_slice(part);
        }
        let dataset = ImportedObservationDatasetV1 {
            proposal,
            evaluator,
            digest: Digest32::of_bytes(&bytes),
        };
        let verified = self
            .with_current_dataset(&dataset, budget, |entry| entry.check_current())
            .await?;
        verified.provenance_postcheck?;
        verified.memory_postcheck?;
        verified.outcome?;
        Ok(dataset)
    }

    /// Read-only source permission only. A pre-created synchronous child still
    /// needs a separate actual ModelUpdate token and durable operation journal.
    pub(crate) async fn with_current_dataset<T>(
        &self,
        dataset: &ImportedObservationDatasetV1,
        budget: SharedReplayConsumerBudgetV1,
        consume: impl FnOnce(&ImportedObservationDatasetEntryV1<'_>) -> T,
    ) -> ImportResult<ImportedObservationDatasetOutcomeV1<T>> {
        let p = &dataset.proposal;
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = &p.purpose
        else {
            return Err("actual imported Dataset Replay purpose required".into());
        };
        let result = self
            .memory
            .with_current_replay_sources_v1(
                &p.consumer,
                &p.purpose,
                &p.uses,
                budget,
                |live| -> ImportResult<_> {
                    let admitting = std::time::Instant::now();
                    let verified = self.validate_dataset(live, dataset)?;
                    let full_source_admission_nanos = admitting.elapsed().as_nanos();
                    let checks = std::cell::Cell::new(0_u64);
                    let check_nanos = std::cell::Cell::new(0_u128);
                    let current = || {
                        let started = std::time::Instant::now();
                        let result = self.revalidate_dataset_scope(live, &verified);
                        checks.set(checks.get() + 1);
                        check_nanos.set(check_nanos.get() + started.elapsed().as_nanos());
                        result
                    };
                    let entry = ImportedObservationDatasetEntryV1 {
                        sources: &verified.material.sources,
                        dataset: dataset.digest(),
                        parameter_scope,
                        current: &current,
                    };
                    let consuming = std::time::Instant::now();
                    entry.check_current()?;
                    let outcome = consume(&entry);
                    let postcheck = entry.check_current();
                    Ok((
                        outcome,
                        postcheck,
                        ImportedDatasetScopeCostV1 {
                            full_source_admission_nanos,
                            current_revalidation_calls: checks.get(),
                            current_revalidation_nanos: check_nanos.get(),
                            callback_scope_nanos: consuming.elapsed().as_nanos(),
                        },
                    ))
                },
            )
            .await?;
        let (outcome, provenance_postcheck, cost) = result.outcome?;
        Ok(ImportedObservationDatasetOutcomeV1 {
            outcome,
            provenance_postcheck,
            memory_postcheck: result.source_postcheck.map_err(Into::into),
            cost,
        })
    }
}
