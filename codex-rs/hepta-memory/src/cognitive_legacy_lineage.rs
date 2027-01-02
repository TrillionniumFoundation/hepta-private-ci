//! Finite, original ARM migration identities for an explicit Current-bound transition.
//! Existing records are never relabelled or assigned replacement checksums.

use std::sync::LazyLock;

use sqlx::SqlSafeStr;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::migrate::Migration;
use sqlx::migrate::MigrationType;
use sqlx::migrate::Migrator;

use super::CognitiveStoreError;
use super::MIGRATOR;
use super::REQUIRED_SCHEMA_OBJECTS;
use super::REQUIRED_SCHEMA_ORACLE_SHA256;
use super::unavailable;

static LEGACY_MIGRATOR: LazyLock<Result<Migrator, &'static str>> = LazyLock::new(|| {
    let mut migrations = MIGRATOR
        .iter()
        .take_while(|migration| migration.version <= 17)
        .cloned()
        .collect::<Vec<_>>();
    for (version, description, sql) in [
        (
            18,
            "objective sender",
            include_str!("../legacy_migrations/0018_objective_sender.sql"),
        ),
        (
            19,
            "operation pre boundary rejections",
            include_str!("../legacy_migrations/0019_operation_pre_boundary_rejections.sql"),
        ),
        (
            20,
            "application retirement ack",
            include_str!("../legacy_migrations/0020_application_retirement_ack.sql"),
        ),
        (
            21,
            "notes fence settlement",
            include_str!("../legacy_migrations/0021_notes_fence_settlement.sql"),
        ),
        (
            22,
            "legacy destination terminal insert guard",
            include_str!("../migrations/0019_kernel_operation_destination_insert_guard.sql"),
        ),
    ] {
        migrations.push(Migration::new(
            version,
            description.into(),
            MigrationType::Simple,
            sql.into_sql_str(),
            /*no_tx*/ false,
        ));
    }
    // Preserve every original 18..=23 identity and append the proof guard
    // with its canonical checksum. Neither historical SQL nor ledger rows change.
    for version in [23, 24] {
        migrations.push(
            MIGRATOR
                .iter()
                .find(|migration| migration.version == version)
                .ok_or("compiled current legacy extension migration is missing")?
                .clone(),
        );
    }
    Ok(Migrator::with_migrations(migrations))
});

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum LegacyPrefix {
    Original18,
    Original19,
    Original20,
    Original21,
    Reconciled22,
    Reconciled23,
    Reconciled24,
}

impl LegacyPrefix {
    pub(super) const fn version(self) -> i64 {
        match self {
            Self::Original18 => 18,
            Self::Original19 => 19,
            Self::Original20 => 20,
            Self::Original21 => 21,
            Self::Reconciled22 => 22,
            Self::Reconciled23 => 23,
            Self::Reconciled24 => 24,
        }
    }

    pub(super) const fn is_complete(self) -> bool {
        matches!(self, Self::Reconciled24)
    }

    /// A previously published legacy Current must retain its exact image even
    /// when its historical schema still needs the current append-only migration.
    pub(super) const fn requires_retained_image(self) -> bool {
        matches!(
            self,
            Self::Reconciled22 | Self::Reconciled23 | Self::Reconciled24
        )
    }

    pub(super) const fn schema_digest(self) -> &'static str {
        match self {
            Self::Original18 => "e846e183f76661fea81aaf57c135d0cc7b7dab28a68edba836927f39274ea865",
            Self::Original19 => "671f11ffb2885d55c549a33a7aeead91f5ba0daf0301026d9ee7790825e314cb",
            Self::Original20 => "67e37483d8290390cd8e47d2e0f8aff300cdf0621cb7e71183b354e9dec5747d",
            Self::Original21 => "9aba39d2c5eebd144332806cd0307fc64bf357003056cd3a955a88884abd9f44",
            Self::Reconciled22 => {
                "2b8f272f51d99825f6a2e87ec015215017851bb1c1199b54bbc6d44301ca64b1"
            }
            Self::Reconciled23 => {
                "4241310d3094a566044eb1a2f45ce17fa589663925d67b41b5d88f8010fff61f"
            }
            Self::Reconciled24 => REQUIRED_SCHEMA_ORACLE_SHA256,
        }
    }

    pub(super) fn from_schema_digest(digest: &str) -> Option<Self> {
        [
            Self::Original18,
            Self::Original19,
            Self::Original20,
            Self::Original21,
            Self::Reconciled22,
            Self::Reconciled23,
            Self::Reconciled24,
        ]
        .into_iter()
        .find(|prefix| prefix.schema_digest() == digest)
    }

    pub(super) fn schema_objects(self) -> Vec<(&'static str, &'static str)> {
        let absent: &[&str] = match self {
            Self::Original18 => &[
                "cognitive_local_outbox_hos2_delivery",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_pre_boundary_rejections",
                "cognitive_operation_pre_boundary_rejections_no_delete",
                "cognitive_operation_pre_boundary_rejections_no_update",
            ],
            Self::Original19 | Self::Original20 | Self::Original21 => {
                &["cognitive_operation_destination_terminal_no_reinsert"]
            }
            Self::Reconciled22 | Self::Reconciled23 | Self::Reconciled24 => &[],
        };
        REQUIRED_SCHEMA_OBJECTS
            .iter()
            .copied()
            .filter(|(name, _)| !absent.contains(name))
            .filter(|(name, _)| {
                self.is_complete()
                    || *name != "cognitive_operation_pre_boundary_rejections_no_replace"
            })
            .collect()
    }

    fn from_version(version: i64) -> Option<Self> {
        match version {
            18 => Some(Self::Original18),
            19 => Some(Self::Original19),
            20 => Some(Self::Original20),
            21 => Some(Self::Original21),
            22 => Some(Self::Reconciled22),
            23 => Some(Self::Reconciled23),
            24 => Some(Self::Reconciled24),
            _ => None,
        }
    }
}

pub(super) fn migrator() -> Result<&'static Migrator, CognitiveStoreError> {
    LEGACY_MIGRATOR
        .as_ref()
        .map_err(|message| CognitiveStoreError::Corrupt((*message).to_string()))
}

/// Recognizes only an exact successful original prefix or its approved append.
/// It reads bounded identity fields and supplies no authority or Current witness.
pub(super) async fn recognize(
    connection: &mut SqliteConnection,
) -> Result<Option<LegacyPrefix>, CognitiveStoreError> {
    let exists: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE type = 'table' AND name = '_sqlx_migrations'",
    )
    .fetch_one(&mut *connection)
    .await
    .map_err(unavailable)?;
    if exists == 0 {
        return Ok(None);
    }
    type Identity = (i64, String, i64, i64, Vec<u8>, i64, String);
    let rows: Vec<Identity> = sqlx::query_as(
        "SELECT version, substr(description, 1, 129), length(CAST(description AS BLOB)),
                success, substr(checksum, 1, 49), length(checksum), typeof(checksum)
         FROM _sqlx_migrations ORDER BY version LIMIT 25",
    )
    .fetch_all(&mut *connection)
    .await
    .map_err(unavailable)?;
    let legacy_migrator = migrator()?;
    let original18 = legacy_migrator
        .iter()
        .find(|migration| migration.version == 18)
        .ok_or_else(|| {
            CognitiveStoreError::Corrupt("compiled legacy migration 18 is missing".to_string())
        })?;
    let claims_original = rows
        .iter()
        .any(|row| row.0 == 18 && row.4.as_slice() == original18.checksum.as_ref());
    if !claims_original {
        return Ok(None);
    }
    let prefix = LegacyPrefix::from_version(rows.len() as i64).ok_or_else(|| {
        CognitiveStoreError::Corrupt(
            "original ARM migration 18 lineage is incomplete or has unknown entries".to_string(),
        )
    })?;
    for (row, expected) in rows.iter().zip(legacy_migrator.iter()) {
        if row.0 != expected.version
            || row.1 != expected.description
            || row.2 != expected.description.len() as i64
            || row.3 != 1
            || row.4.as_slice() != expected.checksum.as_ref()
            || row.5 != expected.checksum.len() as i64
            || row.6 != "blob"
        {
            return Err(CognitiveStoreError::Corrupt(format!(
                "original ARM migration identity {} does not match the retained lineage",
                row.0
            )));
        }
    }
    Ok(Some(prefix))
}

pub(super) async fn normal_migrator(
    connection: &mut SqliteConnection,
) -> Result<&'static Migrator, CognitiveStoreError> {
    match recognize(connection).await? {
        Some(prefix) if prefix.is_complete() => migrator(),
        Some(prefix) => Err(CognitiveStoreError::Corrupt(format!(
            "migration 18 begins an original ARM lineage at prefix {}; explicit independently authenticated Current transition is required",
            prefix.version()
        ))),
        None => Ok(&MIGRATOR),
    }
}

pub(super) async fn verify_completed_if_legacy(
    pool: &SqlitePool,
) -> Result<bool, CognitiveStoreError> {
    let prefix = {
        let mut connection = pool.acquire().await.map_err(unavailable)?;
        recognize(&mut connection).await?
    };
    match prefix {
        Some(prefix) if prefix.is_complete() => Ok(true),
        Some(prefix) => Err(CognitiveStoreError::Corrupt(format!(
            "original ARM migration 18 lineage at prefix {} has no completed transition",
            prefix.version()
        ))),
        None => Ok(false),
    }
}
