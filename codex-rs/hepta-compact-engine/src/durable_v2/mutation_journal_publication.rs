use super::*;
use crate::durable_v2::CompactionNonceBindingV1;
use crate::durable_v2::CompactionTrustRoleV1;
use crate::durable_v2::VerifiedCompactionPublicationV1;

// All twenty-one original publication columns, plus the original signed root
// and manifest stored in the journal. Construction requires a sealed publication.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(in crate::durable_v2) struct PublicationIdentityV4 {
    owner_id: String,
    idempotency_key: String,
    request_digest: String,
    archive_digest: String,
    scope_id: String,
    purpose_id: String,
    generation: u64,
    payload_digest: String,
    candidate_digest: String,
    evaluation_digest: String,
    proof_digest: String,
    checkpoint_digest: String,
    selector_key_id: String,
    selector_trust_epoch: u64,
    generator_key_id: String,
    generator_trust_epoch: u64,
    tokenizer_key_id: String,
    tokenizer_trust_epoch: u64,
    evaluator_key_id: String,
    evaluator_trust_epoch: u64,
    retain_source_until_unix_seconds: u64,
    root: Digest32,
    manifest: Digest32,
}

impl PublicationIdentityV4 {
    pub(in crate::durable_v2) async fn verify_observed(
        &self,
        connection: &mut SqliteConnection,
    ) -> Result<(), DurableCompactionError> {
        let identity = self.operation()?;
        require_publication_record(connection, &identity, self.root, self.manifest).await?;
        if read_registry(connection, &identity).await? == Some(Management::Managed) {
            self.verify_columns(connection).await?;
        }
        Ok(())
    }
    pub(in crate::durable_v2) fn from_verified(
        key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retention: u64,
    ) -> Result<Self, DurableCompactionError> {
        validate_text_identity("publication idempotency key", key)?;
        let checkpoint = publication.candidate().checkpoint();
        let selector = binding(publication, CompactionTrustRoleV1::RetentionSelector)?;
        let generator = binding(publication, CompactionTrustRoleV1::SemanticGenerator)?;
        let tokenizer = binding(publication, CompactionTrustRoleV1::Tokenizer)?;
        let evaluator = binding(publication, CompactionTrustRoleV1::Evaluator)?;
        Ok(Self {
            owner_id: publication.owner_id().as_str().to_owned(),
            idempotency_key: key.to_owned(),
            request_digest: publication.request_digest().to_string(),
            archive_digest: publication.archive_digest().to_string(),
            scope_id: checkpoint
                .source_snapshot
                .vector
                .scope_id
                .as_str()
                .to_owned(),
            purpose_id: checkpoint
                .source_snapshot
                .vector
                .purpose_id
                .as_str()
                .to_owned(),
            generation: checkpoint.generation.get(),
            payload_digest: checkpoint.payload_digest.to_string(),
            candidate_digest: publication.candidate().candidate_digest().to_string(),
            evaluation_digest: publication.proof().evaluation_receipt_digest.to_string(),
            proof_digest: publication.proof().proof.proof_digest.to_string(),
            checkpoint_digest: checkpoint.checkpoint_digest.to_string(),
            selector_key_id: selector.key_id.as_str().to_owned(),
            selector_trust_epoch: selector.trust_epoch,
            generator_key_id: generator.key_id.as_str().to_owned(),
            generator_trust_epoch: generator.trust_epoch,
            tokenizer_key_id: tokenizer.key_id.as_str().to_owned(),
            tokenizer_trust_epoch: tokenizer.trust_epoch,
            evaluator_key_id: evaluator.key_id.as_str().to_owned(),
            evaluator_trust_epoch: evaluator.trust_epoch,
            retain_source_until_unix_seconds: retention,
            root: publication.root_key_digest(),
            manifest: publication.registry_digest(),
        })
    }

    pub(in crate::durable_v2) fn operation(
        &self,
    ) -> Result<OperationIdentityV4, DurableCompactionError> {
        Ok(OperationIdentityV4 {
            owner: self.owner_id.clone(),
            operation: self.idempotency_key.clone(),
            kind: Kind::Publish,
            target: digest(&self.checkpoint_digest)?,
            auxiliary: digest(&self.request_digest)?,
        })
    }

    pub(in crate::durable_v2) async fn prepare(
        &self,
        connection: &mut SqliteConnection,
        fence: &PublicationFenceV2,
        effect: EffectStateV4,
    ) -> Result<MutationAttemptV4, DurableCompactionError> {
        if self.root != fence.root_key_digest {
            return Err(conflict("publication journal root differs"));
        }
        let identity = self.operation()?;
        let previous = read_registry(connection, &identity).await?;
        let attempt = super::prepare(connection, &identity, fence, self.manifest, effect).await?;
        if attempt.management == Management::Managed {
            if matches!(previous, None | Some(Management::Legacy(None))) {
                self.insert(connection).await?;
            }
            self.verify_columns(connection).await?;
        }
        Ok(attempt)
    }

    pub(in crate::durable_v2) async fn verify(
        &self,
        connection: &mut SqliteConnection,
        attempt: &MutationAttemptV4,
        fence: &PublicationFenceV2,
    ) -> Result<(), DurableCompactionError> {
        if attempt.identity != self.operation()?
            || self.root != fence.root_key_digest
            || attempt
                .attempt
                .as_ref()
                .is_some_and(|row| row.root != self.root || row.manifest != self.manifest)
        {
            return Err(conflict(
                "publication differs from the complete mutation identity",
            ));
        }
        super::verify(connection, attempt, fence).await?;
        if attempt.management == Management::Managed {
            self.verify_columns(connection).await?;
        }
        Ok(())
    }

    async fn insert(
        &self,
        connection: &mut SqliteConnection,
    ) -> Result<(), DurableCompactionError> {
        sqlx::query(
            "INSERT INTO compaction_publication_mutations_v4
             (owner_id, idempotency_key, request_digest, archive_digest, scope_id, purpose_id, generation, payload_digest, candidate_digest, evaluation_digest, proof_digest, checkpoint_digest, selector_key_id, selector_trust_epoch, generator_key_id, generator_trust_epoch, tokenizer_key_id, tokenizer_trust_epoch, evaluator_key_id, evaluator_trust_epoch, retain_source_until_unix_seconds)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        )
        .bind(&self.owner_id)
        .bind(&self.idempotency_key)
        .bind(&self.request_digest)
        .bind(&self.archive_digest)
        .bind(&self.scope_id)
        .bind(&self.purpose_id)
        .bind(integer(self.generation)?)
        .bind(&self.payload_digest)
        .bind(&self.candidate_digest)
        .bind(&self.evaluation_digest)
        .bind(&self.proof_digest)
        .bind(&self.checkpoint_digest)
        .bind(&self.selector_key_id)
        .bind(integer(self.selector_trust_epoch)?)
        .bind(&self.generator_key_id)
        .bind(integer(self.generator_trust_epoch)?)
        .bind(&self.tokenizer_key_id)
        .bind(integer(self.tokenizer_trust_epoch)?)
        .bind(&self.evaluator_key_id)
        .bind(integer(self.evaluator_trust_epoch)?)
        .bind(integer(self.retain_source_until_unix_seconds)?)
        .execute(&mut *connection).await?;
        Ok(())
    }

    async fn verify_columns(
        &self,
        connection: &mut SqliteConnection,
    ) -> Result<(), DurableCompactionError> {
        let exact: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM compaction_publication_mutations_v4
             WHERE owner_id = ?
               AND idempotency_key = ?
               AND request_digest = ?
               AND archive_digest = ?
               AND scope_id = ?
               AND purpose_id = ?
               AND generation = ?
               AND payload_digest = ?
               AND candidate_digest = ?
               AND evaluation_digest = ?
               AND proof_digest = ?
               AND checkpoint_digest = ?
               AND selector_key_id = ?
               AND selector_trust_epoch = ?
               AND generator_key_id = ?
               AND generator_trust_epoch = ?
               AND tokenizer_key_id = ?
               AND tokenizer_trust_epoch = ?
               AND evaluator_key_id = ?
               AND evaluator_trust_epoch = ?
               AND retain_source_until_unix_seconds = ?)",
        )
        .bind(&self.owner_id)
        .bind(&self.idempotency_key)
        .bind(&self.request_digest)
        .bind(&self.archive_digest)
        .bind(&self.scope_id)
        .bind(&self.purpose_id)
        .bind(integer(self.generation)?)
        .bind(&self.payload_digest)
        .bind(&self.candidate_digest)
        .bind(&self.evaluation_digest)
        .bind(&self.proof_digest)
        .bind(&self.checkpoint_digest)
        .bind(&self.selector_key_id)
        .bind(integer(self.selector_trust_epoch)?)
        .bind(&self.generator_key_id)
        .bind(integer(self.generator_trust_epoch)?)
        .bind(&self.tokenizer_key_id)
        .bind(integer(self.tokenizer_trust_epoch)?)
        .bind(&self.evaluator_key_id)
        .bind(integer(self.evaluator_trust_epoch)?)
        .bind(integer(self.retain_source_until_unix_seconds)?)
        .fetch_one(&mut *connection)
        .await?;
        if !exact {
            return Err(corrupt(
                "managed publication lost or changed its full signed identity",
            ));
        }
        Ok(())
    }
}

fn binding(
    publication: &VerifiedCompactionPublicationV1,
    role: CompactionTrustRoleV1,
) -> Result<&CompactionNonceBindingV1, DurableCompactionError> {
    publication
        .nonce_bindings()
        .iter()
        .find(|binding| binding.role == role)
        .ok_or_else(|| corrupt("verified publication lacks a required role binding"))
}
