//! Private operation metadata. A prepared row is never a write capability.
//!
//! Callers still perform their real signed-artifact and live owner checks in
//! the transaction that writes the effect. Terminal rows are immutable history.

use codex_hepta_types::Digest32;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteRow;

use super::durable::DurableCompactionError;
use super::durable::PublicationFenceV2;
use super::durable::validate_text_identity;

#[path = "mutation_journal_attempt.rs"]
mod attempt;
#[path = "mutation_original.rs"]
mod original;
#[path = "mutation_journal_publication.rs"]
mod publication;
#[path = "mutation_journal_schema.rs"]
mod schema;
#[path = "mutation_schema_objects.rs"]
mod schema_objects;
#[path = "mutation_transaction.rs"]
pub(super) mod transaction;

pub(super) use attempt::complete;
pub(super) use attempt::complete_observed;
pub(super) use attempt::prepare;
pub(super) use attempt::verify;
pub(super) use publication::PublicationIdentityV4;
pub(super) use schema::enroll_new_owner;
pub(super) use schema::migrate;
pub(super) use schema::observe_owner;
pub(super) use schema::preflight;

const REVOKE_OPERATION_DOMAIN: &[u8] = b"hepta.compaction.revoke-operation.v1\0";
const RELEASE_OPERATION_DOMAIN: &[u8] = b"hepta.compaction.release-operation.v1\0";
const RELEASE_AUXILIARY_DOMAIN: &[u8] = b"hepta.compaction.release-auxiliary.v1\0";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Kind {
    Publish,
    Revoke,
    Release,
}

impl Kind {
    fn label(self) -> &'static str {
        match self {
            Self::Publish => "publish-checkpoint",
            Self::Revoke => "revoke-checkpoint",
            Self::Release => "release-retention",
        }
    }

    fn parse(value: &str) -> Result<Self, DurableCompactionError> {
        match value {
            "publish-checkpoint" => Ok(Self::Publish),
            "revoke-checkpoint" => Ok(Self::Revoke),
            "release-retention" => Ok(Self::Release),
            _ => Err(corrupt("unknown mutation operation kind")),
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct OperationIdentityV4 {
    owner: String,
    operation: String,
    kind: Kind,
    target: Digest32,
    auxiliary: Digest32,
}

impl OperationIdentityV4 {
    pub(super) fn publication(
        owner: &str,
        key: &str,
        checkpoint: Digest32,
        request: Digest32,
    ) -> Self {
        Self {
            owner: owner.to_owned(),
            operation: key.to_owned(),
            kind: Kind::Publish,
            target: checkpoint,
            auxiliary: request,
        }
    }
    pub(super) fn revocation(
        owner: &str,
        checkpoint: Digest32,
        reason: Digest32,
        revoked_at: u64,
    ) -> Self {
        Self {
            owner: owner.to_owned(),
            operation: Digest32::of_parts(&[
                REVOKE_OPERATION_DOMAIN,
                owner.as_bytes(),
                checkpoint.as_array(),
                reason.as_array(),
                &revoked_at.to_be_bytes(),
            ])
            .to_string(),
            kind: Kind::Revoke,
            target: checkpoint,
            auxiliary: reason,
        }
    }

    pub(super) fn release(owner: &str, checkpoint: Digest32) -> Self {
        Self {
            owner: owner.to_owned(),
            operation: Digest32::of_parts(&[
                RELEASE_OPERATION_DOMAIN,
                owner.as_bytes(),
                checkpoint.as_array(),
            ])
            .to_string(),
            kind: Kind::Release,
            target: checkpoint,
            auxiliary: Digest32::of_parts(&[RELEASE_AUXILIARY_DOMAIN, checkpoint.as_array()]),
        }
    }

    fn from_row(row: &SqliteRow) -> Result<Self, DurableCompactionError> {
        let value = Self {
            owner: row.try_get("owner_id")?,
            operation: row.try_get("operation_id")?,
            kind: Kind::parse(row.try_get::<&str, _>("operation_kind")?)?,
            target: digest(row.try_get("target_digest")?)?,
            auxiliary: digest(row.try_get("auxiliary_digest")?)?,
        };
        value.validate()?;
        Ok(value)
    }

    fn validate(&self) -> Result<(), DurableCompactionError> {
        validate_text_identity("mutation owner", &self.owner)?;
        validate_text_identity("mutation operation", &self.operation)?;
        if self.target.is_zero() || self.auxiliary.is_zero() {
            return Err(corrupt("mutation identity has a zero digest"));
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug)]
pub(super) enum EffectStateV4 {
    Absent,
    Pending,
    Committed(u64),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum State {
    Prepared,
    Committed(u64),
    // Negative observation time is execution_now, never a success timestamp.
    Quarantined,
}

impl State {
    fn from_columns(
        state: &str,
        committed_at: Option<i64>,
    ) -> Result<Self, DurableCompactionError> {
        match (state, committed_at) {
            ("prepared", None) => Ok(Self::Prepared),
            ("quarantined", None) => Ok(Self::Quarantined),
            ("committed", Some(value)) if value >= 0 => Ok(Self::Committed(value as u64)),
            _ => Err(corrupt("mutation state and commit time disagree")),
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct Attempt {
    identity: OperationIdentityV4,
    root: Digest32,
    manifest: Digest32,
    token: Digest32,
    epoch: u64,
    execution_now: u64,
    revision: u64,
    state: State,
}

impl Attempt {
    fn from_row(row: &SqliteRow) -> Result<Self, DurableCompactionError> {
        Ok(Self {
            identity: OperationIdentityV4::from_row(row)?,
            root: digest(row.try_get("root_key_digest")?)?,
            manifest: digest(row.try_get("manifest_digest")?)?,
            token: digest(row.try_get("lease_token_digest")?)?,
            epoch: positive(row.try_get("lease_epoch")?)?,
            execution_now: nonnegative(row.try_get("execution_now_unix_seconds")?)?,
            revision: positive(row.try_get("guard_revision")?)?,
            state: State::from_columns(
                row.try_get::<&str, _>("state")?,
                row.try_get("committed_at_unix_seconds")?,
            )?,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
enum Management {
    Legacy(Option<u64>),
    Managed,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct MutationAttemptV4 {
    identity: OperationIdentityV4,
    management: Management,
    attempt: Option<Attempt>,
    historical_completion: Option<u64>,
}

impl MutationAttemptV4 {
    pub(super) fn owner_id(&self) -> &str {
        &self.identity.owner
    }
    pub(super) fn operation_id(&self) -> &str {
        &self.identity.operation
    }
    pub(super) fn permits_effect_write(&self) -> bool {
        self.historical_completion.is_none()
            && self
                .attempt
                .as_ref()
                .is_some_and(|row| row.state == State::Prepared)
    }
}

pub(super) async fn require_owner(
    connection: &mut SqliteConnection,
    owner: &str,
) -> Result<(), DurableCompactionError> {
    let version: Option<i64> = sqlx::query_scalar(
        "SELECT protocol_version FROM compaction_mutation_owners_v4 WHERE owner_id = ?",
    )
    .bind(owner)
    .fetch_optional(&mut *connection)
    .await?;
    if version != Some(4) {
        return Err(corrupt("owner lost its persistent mutation protocol"));
    }
    Ok(())
}

async fn read_registry(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
) -> Result<Option<Management>, DurableCompactionError> {
    require_owner(connection, &identity.owner).await?;
    let Some(row) = sqlx::query(
        "SELECT * FROM compaction_mutation_keys_v4 WHERE owner_id = ? AND operation_id = ?",
    )
    .bind(&identity.owner)
    .bind(&identity.operation)
    .fetch_optional(&mut *connection)
    .await?
    else {
        return Ok(None);
    };
    if OperationIdentityV4::from_row(&row)? != *identity {
        return Err(conflict(
            "mutation operation key was reused with another identity",
        ));
    }
    let origin: i64 = row.try_get("origin_version")?;
    let terminal: Option<i64> = row.try_get("legacy_terminal_at_unix_seconds")?;
    let journal_owner: Option<String> = row.try_get("journal_owner_id")?;
    let journal_operation: Option<String> = row.try_get("journal_operation_id")?;
    match row.try_get::<&str, _>("management")? {
        "legacy" if origin == 2 && journal_owner.is_none() && journal_operation.is_none() => {
            let unexpected: bool = sqlx::query_scalar(
                "SELECT EXISTS(SELECT 1 FROM compaction_mutation_fences_v4 WHERE owner_id = ? AND operation_id = ?)
                 OR EXISTS(SELECT 1 FROM compaction_publication_mutations_v4 WHERE owner_id = ? AND idempotency_key = ?)",
            ).bind(&identity.owner).bind(&identity.operation).bind(&identity.owner).bind(&identity.operation)
                .fetch_one(&mut *connection).await?;
            if unexpected {
                return Err(corrupt(
                    "legacy operation has unregistered managed metadata",
                ));
            }
            Ok(Some(Management::Legacy(
                terminal.map(nonnegative).transpose()?,
            )))
        }
        "managed"
            if matches!(origin, 2..=4)
                && terminal.is_none()
                && journal_owner.as_deref() == Some(identity.owner.as_str())
                && journal_operation.as_deref() == Some(identity.operation.as_str()) =>
        {
            if origin == 3 {
                original::is_imported(connection, identity).await?;
            }
            Ok(Some(Management::Managed))
        }
        _ => Err(corrupt("invalid mutation key management relation")),
    }
}

async fn read_attempt(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
) -> Result<Attempt, DurableCompactionError> {
    let row = sqlx::query(
        "SELECT * FROM compaction_mutation_fences_v4 WHERE owner_id = ? AND operation_id = ?",
    )
    .bind(&identity.owner)
    .bind(&identity.operation)
    .fetch_optional(&mut *connection)
    .await?
    .ok_or_else(|| corrupt("managed operation lost its journal"))?;
    let attempt = Attempt::from_row(&row)?;
    if attempt.identity != *identity {
        return Err(corrupt("mutation journal and key identity disagree"));
    }
    Ok(attempt)
}

pub(super) async fn require_publication_record(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
    root: Digest32,
    manifest: Digest32,
) -> Result<(), DurableCompactionError> {
    match read_registry(connection, identity).await? {
        None => Err(corrupt(
            "original publication lost its mutation registration",
        )),
        Some(Management::Legacy(_)) => Ok(()),
        Some(Management::Managed) => {
            let row = read_attempt(connection, identity).await?;
            if row.root != root || row.manifest != manifest {
                return Err(corrupt(
                    "managed publication journal original authority drift",
                ));
            }
            let metadata: bool = sqlx::query_scalar(
                "SELECT EXISTS(SELECT 1 FROM compaction_publication_mutations_v4 WHERE owner_id = ? AND idempotency_key = ?)",
            ).bind(&identity.owner).bind(&identity.operation).fetch_one(&mut *connection).await?;
            if !metadata {
                return Err(corrupt("managed publication lost its immutable metadata"));
            }
            Ok(())
        }
    }
}

fn digest(value: &str) -> Result<Digest32, DurableCompactionError> {
    let value: Digest32 = value
        .parse()
        .map_err(|_| corrupt("invalid mutation digest"))?;
    if value.is_zero() {
        return Err(corrupt("zero mutation digest"));
    }
    Ok(value)
}

fn nonnegative(value: i64) -> Result<u64, DurableCompactionError> {
    u64::try_from(value).map_err(|_| corrupt("negative mutation time or revision"))
}

fn positive(value: i64) -> Result<u64, DurableCompactionError> {
    let value = nonnegative(value)?;
    if value == 0 {
        return Err(corrupt("zero mutation epoch or revision"));
    }
    Ok(value)
}

fn integer(value: u64) -> Result<i64, DurableCompactionError> {
    i64::try_from(value).map_err(|_| conflict("mutation integer exceeds SQLite range"))
}

fn corrupt(message: &str) -> DurableCompactionError {
    DurableCompactionError::Corrupt(message.to_owned())
}
fn conflict(message: &str) -> DurableCompactionError {
    DurableCompactionError::Conflict(message.to_owned())
}

#[cfg(test)]
pub(super) async fn schema_state_for_test(
    connection: &mut SqliteConnection,
) -> Result<&'static str, DurableCompactionError> {
    Ok(match schema_objects::inspect(connection).await?.state {
        schema_objects::SchemaState::Empty => "Empty",
        schema_objects::SchemaState::JournalOnly => "JournalOnly",
        schema_objects::SchemaState::OriginalActive => "OriginalActive",
        schema_objects::SchemaState::Enforced => "Enforced",
        schema_objects::SchemaState::EnforcedWithArchive => "EnforcedWithArchive",
    })
}

#[cfg(test)]
#[path = "mutation_journal_schema_tests.rs"]
mod tests;
