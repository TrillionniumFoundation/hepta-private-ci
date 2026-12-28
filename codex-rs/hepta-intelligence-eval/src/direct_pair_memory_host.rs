//! Actual Memory-source and current activated-trust composition for direct pairs.
//!
//! Host authentication precedes this API. FederationConsumerAccess::new is not
//! remote authentication. Each task uses one exact owner-produced Replay receipt;
//! this module neither grants it nor serializes a caller-supplied current=true.
//! Independent owners are read separately, not as one global authorization lease.

use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::RwLock;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_signed_actor_separation;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ProductArtifactPairV1;
use crate::direct_pair_codec::direct_pair_observer_signing_payload_v1;
use crate::direct_pair_codec::direct_pair_plan_signing_payload_v1;
use crate::direct_pair_types::*;
use crate::direct_pair_verify::verify_direct_pair_observations_v1;

type Error = DirectPairErrorV1;

/// Supplied by the authenticated host after its real read_shared_experience call.
pub struct DirectPairMemoryTaskSourceV1 {
    pub task_id: StableId,
    pub owner: Arc<CognitiveStore>,
    pub original_use: SharedExperienceUseV1,
}

pub struct DirectPairMemoryHostV1 {
    sources: Vec<DirectPairMemoryTaskSourceV1>,
    trust: Arc<RwLock<ActivatedLearningTrustV1>>,
    root_digest: Digest32,
    source_binding: Digest32,
}

/// A comparison is opaque and retained without asserting current source rights.
pub struct DirectPairComparedV1 {
    readback: DirectPairReadbackV1,
    plan: DirectPairPlanV1,
    original: DirectPairOriginalV1,
    evidence: DirectPairAttestationsV1,
}

impl DirectPairComparedV1 {
    pub fn readback(&self) -> &DirectPairReadbackV1 {
        &self.readback
    }
}

/// Per-owner reads; not an atomic cross-store snapshot, a lease, or reward grant.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DirectPairCurrentSourcesV1 {
    pub source_use_binding: Digest32,
    pub source_event_sha256: Vec<String>,
    pub trust_distribution_digest: Digest32,
    pub finished_at_unix_seconds: u64,
    pub atomic_cross_owner_snapshot: bool,
    pub production_reward_authorized: bool,
}

fn now() -> Result<u64, Error> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|time| time.as_secs())
        .map_err(|_| Error::Binding("actual host clock"))
}

fn append(bytes: &mut Vec<u8>, part: &[u8]) -> Result<(), Error> {
    let length = u32::try_from(part.len()).map_err(|_| Error::Arithmetic)?;
    if bytes
        .len()
        .checked_add(part.len())
        .ok_or(Error::Arithmetic)?
        > 1024 * 1024
    {
        return Err(Error::Bounds("source receipt binding"));
    }
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(part);
    Ok(())
}

fn source_token(receipt: &SharedExperienceUseV1) -> Digest32 {
    let original = receipt.source_support_digest();
    // Same exact canonical identity used by prefix_codec.identities.
    Digest32::of_bytes(format!("[\"source_event_sha256\",\"{}\"]", original.as_str()).as_bytes())
}

fn binding(sources: &[DirectPairMemoryTaskSourceV1]) -> Result<Digest32, Error> {
    let mut bytes = b"hepta.direct-pair.memory-uses.v1\0".to_vec();
    for source in sources {
        let receipt = &source.original_use;
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = receipt.purpose()
        else {
            return Err(Error::Binding("Replay source use required"));
        };
        let support = receipt.source_support_digest();
        for part in [
            source.task_id.as_str(),
            receipt.policy_id().as_str(),
            receipt.owner_id().as_str(),
            receipt.consumer().agent_id().as_str(),
            receipt.consumer().workspace_sha256().as_str(),
            parameter_scope.as_str(),
            artifact_consumer.as_str(),
            support.as_str(),
        ] {
            append(&mut bytes, part.as_bytes())?;
        }
        append(&mut bytes, &receipt.policy_revision().to_be_bytes())?;
        append(&mut bytes, &receipt.expires_at_unix_seconds().to_be_bytes())?;
    }
    Ok(Digest32::of_bytes(&bytes))
}

impl DirectPairMemoryHostV1 {
    pub async fn new(
        sources: Vec<DirectPairMemoryTaskSourceV1>,
        current_trust: Arc<RwLock<ActivatedLearningTrustV1>>,
    ) -> Result<Self, Error> {
        // One later outcome identity needs a slot in the unchanged 256-token owner.
        if sources.is_empty() || sources.len() > 255 {
            return Err(Error::Bounds("actual source cohort"));
        }
        let mut tasks = BTreeSet::new();
        let mut tokens = BTreeSet::new();
        for source in &sources {
            if !tasks.insert(source.task_id.clone())
                || !tokens.insert(*source_token(&source.original_use).as_array())
            {
                return Err(Error::Binding("duplicate actual source/task"));
            }
            source
                .owner
                .revalidate_shared_experience(&source.original_use)
                .await
                .map_err(|_| Error::Binding("actual source owner refused"))?;
        }
        let root_digest = current_trust
            .read()
            .map_err(|_| Error::Binding("poisoned current trust owner"))?
            .root_digest();
        let source_binding = binding(&sources)?;
        Ok(Self {
            sources,
            trust: current_trust,
            root_digest,
            source_binding,
        })
    }

    pub const fn source_use_binding(&self) -> Digest32 {
        self.source_binding
    }

    pub fn source_events(&self) -> Vec<String> {
        self.sources
            .iter()
            .map(|source| {
                source
                    .original_use
                    .source_support_digest()
                    .as_str()
                    .to_owned()
            })
            .collect()
    }

    pub fn task_sources(&self) -> Vec<(StableId, Digest32, Digest32)> {
        self.sources
            .iter()
            .map(|source| {
                (
                    source.task_id.clone(),
                    source_token(&source.original_use),
                    Digest32::of_bytes(source.original_use.memory().content.as_bytes()),
                )
            })
            .collect()
    }

    fn validate_plan(&self, plan: &DirectPairPlanV1) -> Result<(), Error> {
        if plan.request().source_use_receipt_digest != self.source_binding
            || plan.request().tasks.len() != self.sources.len()
        {
            return Err(Error::Binding("actual source-use binding"));
        }
        for (task, source) in plan.request().tasks.iter().zip(&self.sources) {
            if task.task_id != source.task_id
                || task.input_digest
                    != Digest32::of_bytes(source.original_use.memory().content.as_bytes())
                || task.source_tokens != vec![source_token(&source.original_use)]
            {
                return Err(Error::Binding(
                    "task must use the exact current owner's source bytes",
                ));
            }
        }
        Ok(())
    }

    /// Revalidates through the actual owner immediately before input attachment.
    /// The returned bytes are not a permission lease for later asynchronous work.
    pub async fn input_for_task(&self, task: &StableId) -> Result<Vec<u8>, Error> {
        let source = self
            .sources
            .iter()
            .find(|source| &source.task_id == task)
            .ok_or(Error::Binding("task outside the frozen source cohort"))?;
        source
            .owner
            .revalidate_shared_experience(&source.original_use)
            .await
            .map_err(|_| Error::Binding("source input currently refused"))?;
        Ok(source.original_use.memory().content.as_bytes().to_vec())
    }

    pub async fn current(
        &self,
        plan: &DirectPairPlanV1,
    ) -> Result<DirectPairCurrentSourcesV1, Error> {
        self.validate_plan(plan)?;
        for source in &self.sources {
            source
                .owner
                .revalidate_shared_experience(&source.original_use)
                .await
                .map_err(|_| Error::Binding("final source owner refused"))?;
        }
        // This is the actual host-owned trust lock, not a copied request snapshot.
        let trust = self
            .trust
            .read()
            .map_err(|_| Error::Binding("poisoned current trust owner"))?;
        if trust.root_digest() != self.root_digest {
            return Err(Error::Binding(
                "trust root changed outside the original host ceremony",
            ));
        }
        let finished_at = now()?;
        for source in &self.sources {
            source
                .original_use
                .revalidate_time_window(i64::try_from(finished_at).map_err(|_| Error::Arithmetic)?)
                .map_err(|_| Error::Binding("source window ended during final read"))?;
        }
        Ok(DirectPairCurrentSourcesV1 {
            source_use_binding: self.source_binding,
            source_event_sha256: self.source_events(),
            trust_distribution_digest: trust.distribution_digest(),
            finished_at_unix_seconds: finished_at,
            atomic_cross_owner_snapshot: false,
            production_reward_authorized: false,
        })
    }

    /// The host obtains this before the exact owner's execute-once claim.
    /// A successful return is not a reusable provider permission.
    pub async fn admit(
        &self,
        plan: &DirectPairPlanV1,
        artifacts: ProductArtifactPairV1<'_>,
        generator: &SignedLearningEvidenceV1,
        evaluator: &SignedLearningEvidenceV1,
    ) -> Result<DirectPairCurrentSourcesV1, Error> {
        self.validate_plan(plan)?;
        if artifacts.baseline.identity() != plan.parent()
            || artifacts.candidate.identity() != plan.candidate()
        {
            return Err(Error::Binding("actual input artifact pair"));
        }
        let payload = direct_pair_plan_signing_payload_v1(plan)?;
        let distribution = {
            let trust = self
                .trust
                .read()
                .map_err(|_| Error::Binding("poisoned current trust owner"))?;
            if trust.root_digest() != self.root_digest {
                return Err(Error::Binding("current root differs"));
            }
            let timestamp = now()?;
            let old = trust.verifier().verify(
                LearningEvidenceRoleV1::Generator,
                generator,
                &payload,
                timestamp,
            )?;
            let new = trust.verifier().verify(
                LearningEvidenceRoleV1::Evaluator,
                evaluator,
                &payload,
                timestamp,
            )?;
            if old.principal().principal_id != plan.request().generator_id
                || new.principal().principal_id != plan.request().evaluator_id
            {
                return Err(Error::Binding("frozen plan actors"));
            }
            verify_signed_actor_separation(&old, &new, timestamp)?;
            trust.distribution_digest()
        };
        let current = self.current(plan).await?;
        if current.trust_distribution_digest != distribution {
            return Err(Error::Binding("trust changed during source admission"));
        }
        Ok(current)
    }

    pub fn compare(
        &self,
        plan: &DirectPairPlanV1,
        artifacts: ProductArtifactPairV1<'_>,
        expected_execution_claim: Digest32,
        original: &DirectPairOriginalV1,
        evidence: &DirectPairAttestationsV1,
    ) -> Result<DirectPairComparedV1, Error> {
        self.validate_plan(plan)?;
        if expected_execution_claim.is_zero()
            || original.execution_claim_digest != expected_execution_claim
        {
            return Err(Error::Binding("actual committed execution claim"));
        }
        let trust = self
            .trust
            .read()
            .map_err(|_| Error::Binding("poisoned current trust owner"))?;
        if trust.root_digest() != self.root_digest {
            return Err(Error::Binding("current host root differs"));
        }
        let readback = verify_direct_pair_observations_v1(
            plan,
            artifacts,
            original,
            evidence,
            &trust,
            now()?,
        )?;
        Ok(DirectPairComparedV1 {
            readback,
            plan: plan.clone(),
            original: original.clone(),
            evidence: evidence.clone(),
        })
    }

    /// Call after comparison/receipt construction. This performs no execution,
    /// observation, signing, reservation, source grant, or credit write.
    pub async fn revalidate_after_comparison(
        &self,
        compared: &DirectPairComparedV1,
    ) -> Result<DirectPairCurrentSourcesV1, Error> {
        let mut current = self.current(&compared.plan).await?;
        let trust = self
            .trust
            .read()
            .map_err(|_| Error::Binding("poisoned current trust owner"))?;
        if trust.root_digest() != self.root_digest
            || trust.distribution_digest() != compared.readback.trust_distribution_digest
            || trust.distribution_digest() != current.trust_distribution_digest
        {
            return Err(Error::Binding("trust takeover after comparison"));
        }
        let plan_payload = direct_pair_plan_signing_payload_v1(&compared.plan)?;
        let observer_payload = direct_pair_observer_signing_payload_v1(&compared.original)?;
        let timestamp = now()?;
        for (role, signed, payload) in [
            (
                LearningEvidenceRoleV1::Generator,
                &compared.evidence.generator_plan,
                &plan_payload,
            ),
            (
                LearningEvidenceRoleV1::Evaluator,
                &compared.evidence.evaluator_plan,
                &plan_payload,
            ),
            (
                LearningEvidenceRoleV1::Observer,
                &compared.evidence.observer_outcomes,
                &observer_payload,
            ),
        ] {
            trust.verifier().verify(role, signed, payload, timestamp)?;
        }
        for source in &self.sources {
            source
                .original_use
                .revalidate_time_window(i64::try_from(timestamp).map_err(|_| Error::Arithmetic)?)
                .map_err(|_| Error::Binding("source expired during trust read"))?;
        }
        current.finished_at_unix_seconds = timestamp;
        Ok(current)
    }
}
