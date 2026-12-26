//! Finite original migration identities for an explicit Current-bound transition.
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

static LEGACY_MIGRATOR: LazyLock<Migrator> = LazyLock::new(|| {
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
        (
            23,
            "legacy pre boundary rejection insert guard",
            include_str!("../migrations/0023_pre_boundary_rejection_insert_guard.sql"),
        ),
        (
            24,
            "legacy replay grant effect",
            include_str!("../migrations/0024_replay_grant_effect.sql"),
        ),
        (
            25,
            "federation terminal revision",
            include_str!("../migrations/0025_federation_terminal_revision.sql"),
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
    Migrator::with_migrations(migrations)
});

static SOURCE16D_MIGRATOR: LazyLock<Migrator> = LazyLock::new(|| {
    let mut migrations = MIGRATOR
        .iter()
        .take_while(|migration| migration.version <= 15)
        .cloned()
        .collect::<Vec<_>>();
    for (version, description, sql) in [
        (
            16,
            "operation pre boundary rejections",
            include_str!(
                "../legacy_migrations/source16d/0016_operation_pre_boundary_rejections.sql"
            ),
        ),
        (
            17,
            "objective sender",
            include_str!("../legacy_migrations/source16d/0017_objective_sender.sql"),
        ),
        (
            18,
            "application retirement ack",
            include_str!("../legacy_migrations/source16d/0018_application_retirement_ack.sql"),
        ),
        (
            19,
            "notes fence exclusion",
            include_str!("../legacy_migrations/source16d/0019_notes_fence_exclusion.sql"),
        ),
        (
            20,
            "pre boundary rejection insert guard",
            include_str!(
                "../legacy_migrations/source16d/0020_pre_boundary_rejection_insert_guard.sql"
            ),
        ),
        (
            21,
            "source16d atomic semantic commits",
            include_str!("../migrations/0016_atomic_semantic_commits.sql"),
        ),
        (
            22,
            "source16d destination terminal",
            include_str!("../migrations/0017_kernel_operation_destination_terminal.sql"),
        ),
        (
            23,
            "source16d destination terminal insert guard",
            include_str!("../migrations/0019_kernel_operation_destination_insert_guard.sql"),
        ),
        (
            24,
            "source16d replay grant effect",
            include_str!("../migrations/0024_replay_grant_effect.sql"),
        ),
        (
            25,
            "federation terminal revision",
            include_str!("../migrations/0025_federation_terminal_revision.sql"),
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
    Migrator::with_migrations(migrations)
});

// The original ordinary814 lineage shares canonical migrations 1..=22 but
// committed Replay at 23 and the pre-boundary guard at 24. These fixed SQL
// bytes retain its original descriptions/checksums; existing rows are not
// relabelled to the canonical guard23/Replay24 order.
static REPLAY_GRANT_MIGRATOR: LazyLock<Migrator> = LazyLock::new(|| {
    let mut migrations = MIGRATOR
        .iter()
        .take_while(|migration| migration.version <= 22)
        .cloned()
        .collect::<Vec<_>>();
    for (version, description, sql) in [
        (
            23,
            "replay grant effect",
            include_str!("../migrations/0024_replay_grant_effect.sql"),
        ),
        (
            24,
            "pre boundary rejection insert guard",
            include_str!("../migrations/0023_pre_boundary_rejection_insert_guard.sql"),
        ),
        (
            25,
            "federation terminal revision",
            include_str!("../migrations/0025_federation_terminal_revision.sql"),
        ),
    ] {
        migrations.push(Migration::new(
            version,
            description.into(),
            MigrationType::Simple,
            sql.into_sql_str(),
            false,
        ));
    }
    Migrator::with_migrations(migrations)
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
    Reconciled25,
    Source16d16,
    Source16d17,
    Source16d18,
    Source16d19,
    Source16d20,
    Source16d21,
    Source16d22,
    Source16dReconciled23,
    Source16dReconciled24,
    Source16dReconciled25,
    ReplayGrant23,
    ReplayGrantReconciled24,
    ReplayGrantReconciled25,
    Canonical24,
    Canonical25,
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
            Self::Reconciled25 => 25,
            Self::Source16d16 => 16,
            Self::Source16d17 => 17,
            Self::Source16d18 => 18,
            Self::Source16d19 => 19,
            Self::Source16d20 => 20,
            Self::Source16d21 => 21,
            Self::Source16d22 => 22,
            Self::Source16dReconciled23 => 23,
            Self::Source16dReconciled24 => 24,
            Self::Source16dReconciled25 => 25,
            Self::ReplayGrant23 => 23,
            Self::ReplayGrantReconciled24 => 24,
            Self::ReplayGrantReconciled25 => 25,
            Self::Canonical24 => 24,
            Self::Canonical25 => 25,
        }
    }

    // These prefixes were completed protected publications. The prior ARM
    // image at 22 retains artifact custody while appending the new guard.
    pub(super) const fn is_complete(self) -> bool {
        matches!(
            self,
            Self::Reconciled22
                | Self::Reconciled23
                | Self::Reconciled24
                | Self::Reconciled25
                | Self::Source16dReconciled23
                | Self::Source16dReconciled24
                | Self::Source16dReconciled25
                | Self::ReplayGrantReconciled24
                | Self::ReplayGrantReconciled25
                | Self::Canonical24
                | Self::Canonical25
        )
    }

    pub(super) const fn is_current_schema(self) -> bool {
        matches!(
            self,
            Self::Reconciled25
                | Self::Source16dReconciled25
                | Self::ReplayGrantReconciled25
                | Self::Canonical25
        )
    }

    const fn is_source16d(self) -> bool {
        matches!(
            self,
            Self::Source16d16
                | Self::Source16d17
                | Self::Source16d18
                | Self::Source16d19
                | Self::Source16d20
                | Self::Source16d21
                | Self::Source16d22
                | Self::Source16dReconciled23
                | Self::Source16dReconciled24
                | Self::Source16dReconciled25
        )
    }

    pub(super) const fn completed_prefix(self) -> Self {
        if matches!(self, Self::Canonical24 | Self::Canonical25) {
            Self::Canonical25
        } else if self.is_source16d() {
            Self::Source16dReconciled25
        } else if matches!(
            self,
            Self::ReplayGrant23
                | Self::ReplayGrantReconciled24
                | Self::ReplayGrantReconciled25
        ) {
            Self::ReplayGrantReconciled25
        } else {
            Self::Reconciled25
        }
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
                "32a44894d12d39f2bd34e66692a16bc8b15bf2ddb44d368e2705034528c4bc83"
            }
            Self::Reconciled24 => {
                "e0b259dd1ad130d818d65367aaf35e7a624f8273bf771021e777e1d16f203d87"
            }
            Self::Reconciled25 => REQUIRED_SCHEMA_ORACLE_SHA256,
            Self::Source16d16 => "c448a01d9749d7c409bb9c384ceaa7245ef6aca0eda722ac3ec8b2501602bed0",
            Self::Source16d17 => "55a697816bedf97c5fa3ef36a4d9d39d98f6f572d825a38541afe62e19203773",
            Self::Source16d18 => "efe57698e8999796cd0aa95a279ba85ef5ed05a823d016fb8cefd0d36d7dd46d",
            Self::Source16d19 => "4e2fbe096bc4f6c936a932fe279d47b6709da9468499358f34df48ae6cc1c025",
            Self::Source16d20 => "bd1b427a9f23ee9f9ce0afa19d304869f0d50197fd9acaffe6aaabc67e442e08",
            Self::Source16d21 => "a4ce85f4bb57e1ba2027e4ca1852533d130fd00ab6fb7f3bdc95e59d399b4512",
            Self::Source16d22 => "fa61a9d2238668933bf08890d8ed76afefaab1f4fd7db30e32b9c8fa52d37d60",
            Self::Source16dReconciled23 => {
                "32a44894d12d39f2bd34e66692a16bc8b15bf2ddb44d368e2705034528c4bc83"
            }
            Self::Source16dReconciled24 => {
                "e0b259dd1ad130d818d65367aaf35e7a624f8273bf771021e777e1d16f203d87"
            }
            Self::Source16dReconciled25 => REQUIRED_SCHEMA_ORACLE_SHA256,
            Self::ReplayGrant23 => {
                "1da33d701c2e6d0e538f8a825e3eddebef19513d7a6cb9d9e28cefea606174cc"
            }
            Self::ReplayGrantReconciled24 => {
                "e0b259dd1ad130d818d65367aaf35e7a624f8273bf771021e777e1d16f203d87"
            }
            Self::ReplayGrantReconciled25 => REQUIRED_SCHEMA_ORACLE_SHA256,
            Self::Canonical24 => {
                "e0b259dd1ad130d818d65367aaf35e7a624f8273bf771021e777e1d16f203d87"
            }
            Self::Canonical25 => REQUIRED_SCHEMA_ORACLE_SHA256,
        }
    }

    // A schema selects only the finite custody class. If completed lineages
    // share a schema, the authenticated copy's exact ledger resolves the family
    // before the complete original cut (including that ledger) is compared.
    pub(super) fn from_schema_digest(digest: &str) -> Option<Self> {
        [
            Self::Original18,
            Self::Original19,
            Self::Original20,
            Self::Original21,
            Self::Reconciled22,
            Self::Reconciled23,
            Self::Reconciled24,
            Self::Reconciled25,
            Self::Source16d16,
            Self::Source16d17,
            Self::Source16d18,
            Self::Source16d19,
            Self::Source16d20,
            Self::Source16d21,
            Self::Source16d22,
            Self::Source16dReconciled23,
            Self::Source16dReconciled24,
            Self::Source16dReconciled25,
            Self::ReplayGrant23,
            Self::ReplayGrantReconciled24,
            Self::ReplayGrantReconciled25,
            Self::Canonical24,
            Self::Canonical25,
        ]
        .into_iter()
        .find(|prefix| prefix.schema_digest() == digest)
    }

    pub(super) fn schema_objects(self) -> Vec<(&'static str, &'static str)> {
        let absent: &[&str] = match self {
            Self::Original18 => &[
                "cognitive_operation_pre_boundary_rejections",
                "cognitive_operation_pre_boundary_rejections_no_update",
                "cognitive_operation_pre_boundary_rejections_no_delete",
                "cognitive_local_outbox_hos2_delivery",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Original19 => &[
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Original20 => &[
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Original21 => &[
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Reconciled22 => &["cognitive_operation_pre_boundary_rejections_no_replace"],
            Self::Reconciled23 | Self::Reconciled24 | Self::Reconciled25 => &[],
            Self::Source16d16 => &[
                "cognitive_objective_sender_requests",
                "cognitive_objective_sender_requests_no_update",
                "cognitive_objective_sender_requests_no_delete",
                "cognitive_objective_sender_events",
                "cognitive_objective_sender_events_no_update",
                "cognitive_objective_sender_events_no_delete",
                "cognitive_objective_sender_events_append",
                "cognitive_atomic_semantic_commits",
                "cognitive_atomic_semantic_commits_no_update",
                "cognitive_atomic_semantic_commits_no_delete",
                "cognitive_operation_destination_terminal",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_destination_terminal_no_update",
                "cognitive_operation_destination_terminal_no_delete",
                "cognitive_operation_destination_terminal_disposition_lookup",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Source16d17 => &[
                "cognitive_atomic_semantic_commits",
                "cognitive_atomic_semantic_commits_no_update",
                "cognitive_atomic_semantic_commits_no_delete",
                "cognitive_operation_destination_terminal",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_destination_terminal_no_update",
                "cognitive_operation_destination_terminal_no_delete",
                "cognitive_operation_destination_terminal_disposition_lookup",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Source16d18 => &[
                "cognitive_atomic_semantic_commits",
                "cognitive_atomic_semantic_commits_no_update",
                "cognitive_atomic_semantic_commits_no_delete",
                "cognitive_operation_destination_terminal",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_destination_terminal_no_update",
                "cognitive_operation_destination_terminal_no_delete",
                "cognitive_operation_destination_terminal_disposition_lookup",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Source16d19 => &[
                "cognitive_atomic_semantic_commits",
                "cognitive_atomic_semantic_commits_no_update",
                "cognitive_atomic_semantic_commits_no_delete",
                "cognitive_operation_destination_terminal",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_destination_terminal_no_update",
                "cognitive_operation_destination_terminal_no_delete",
                "cognitive_operation_destination_terminal_disposition_lookup",
                "cognitive_operation_pre_boundary_rejections_no_replace",
            ],
            Self::Source16d20 => &[
                "cognitive_atomic_semantic_commits",
                "cognitive_atomic_semantic_commits_no_update",
                "cognitive_atomic_semantic_commits_no_delete",
                "cognitive_operation_destination_terminal",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_destination_terminal_no_update",
                "cognitive_operation_destination_terminal_no_delete",
                "cognitive_operation_destination_terminal_disposition_lookup",
            ],
            Self::Source16d21 => &[
                "cognitive_operation_destination_terminal",
                "cognitive_operation_destination_terminal_no_reinsert",
                "cognitive_operation_destination_terminal_no_update",
                "cognitive_operation_destination_terminal_no_delete",
                "cognitive_operation_destination_terminal_disposition_lookup",
            ],
            Self::Source16d22 => &["cognitive_operation_destination_terminal_no_reinsert"],
            Self::Source16dReconciled23
            | Self::Source16dReconciled24
            | Self::Source16dReconciled25 => &[],
            Self::ReplayGrant23 => &["cognitive_operation_pre_boundary_rejections_no_replace"],
            Self::ReplayGrantReconciled24 | Self::ReplayGrantReconciled25 => &[],
            Self::Canonical24 | Self::Canonical25 => &[],
        };
        REQUIRED_SCHEMA_OBJECTS
            .iter()
            .copied()
            .filter(|(name, _)| !absent.contains(name))
            .filter(|(name, _)| {
                matches!(
                    self,
                    Self::Reconciled24
                        | Self::Reconciled25
                        | Self::Source16dReconciled24
                        | Self::Source16dReconciled25
                        | Self::ReplayGrant23
                        | Self::ReplayGrantReconciled24
                        | Self::ReplayGrantReconciled25
                        | Self::Canonical24
                        | Self::Canonical25
                ) || ![
                    "replay_grant_effect_v1",
                    "replay_grant_effect_v1_no_replace",
                    "replay_grant_effect_v1_no_update",
                    "replay_grant_effect_v1_no_delete",
                ]
                .contains(name)
            })
            .collect()
    }

    fn from_version(version: i64, source16d: bool, replay_grant: bool) -> Option<Self> {
        if replay_grant {
            return match version {
                23 => Some(Self::ReplayGrant23),
                24 => Some(Self::ReplayGrantReconciled24),
                25 => Some(Self::ReplayGrantReconciled25),
                _ => None,
            };
        }
        match (source16d, version) {
            (false, 18) => Some(Self::Original18),
            (false, 19) => Some(Self::Original19),
            (false, 20) => Some(Self::Original20),
            (false, 21) => Some(Self::Original21),
            (false, 22) => Some(Self::Reconciled22),
            (false, 23) => Some(Self::Reconciled23),
            (false, 24) => Some(Self::Reconciled24),
            (false, 25) => Some(Self::Reconciled25),
            (true, 16) => Some(Self::Source16d16),
            (true, 17) => Some(Self::Source16d17),
            (true, 18) => Some(Self::Source16d18),
            (true, 19) => Some(Self::Source16d19),
            (true, 20) => Some(Self::Source16d20),
            (true, 21) => Some(Self::Source16d21),
            (true, 22) => Some(Self::Source16d22),
            (true, 23) => Some(Self::Source16dReconciled23),
            (true, 24) => Some(Self::Source16dReconciled24),
            (true, 25) => Some(Self::Source16dReconciled25),
            _ => None,
        }
    }
}

pub(super) fn migrator() -> &'static Migrator {
    &LEGACY_MIGRATOR
}

pub(super) fn migrator_for(prefix: LegacyPrefix) -> &'static Migrator {
    if matches!(prefix, LegacyPrefix::Canonical24 | LegacyPrefix::Canonical25) {
        &MIGRATOR
    } else if matches!(
        prefix,
        LegacyPrefix::ReplayGrant23
            | LegacyPrefix::ReplayGrantReconciled24
            | LegacyPrefix::ReplayGrantReconciled25
    ) {
        &REPLAY_GRANT_MIGRATOR
    } else if prefix.is_source16d() {
        &SOURCE16D_MIGRATOR
    } else {
        migrator()
    }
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
         FROM _sqlx_migrations ORDER BY version LIMIT 26",
    )
    .fetch_all(&mut *connection)
    .await
    .map_err(unavailable)?;
    let original18 = migrator()
        .iter()
        .find(|migration| migration.version == 18)
        .ok_or_else(|| {
            CognitiveStoreError::Corrupt("compiled legacy migration 18 is missing".to_string())
        })?;
    let claims_original = rows
        .iter()
        .any(|row| row.0 == 18 && row.4.as_slice() == original18.checksum.as_ref());
    let source16 = SOURCE16D_MIGRATOR
        .iter()
        .find(|migration| migration.version == 16)
        .ok_or_else(|| {
            CognitiveStoreError::Corrupt("compiled source16d migration 16 is missing".to_string())
        })?;
    let claims_source = rows
        .iter()
        .any(|row| row.0 == 16 && row.4.as_slice() == source16.checksum.as_ref());
    let replay23 = REPLAY_GRANT_MIGRATOR
        .iter()
        .find(|migration| migration.version == 23)
        .ok_or_else(|| {
            CognitiveStoreError::Corrupt(
                "compiled original Replay migration 23 is missing".to_string(),
            )
        })?;
    let claims_replay = rows
        .iter()
        .any(|row| row.0 == 23 && row.4.as_slice() == replay23.checksum.as_ref());
    if u8::from(claims_original) + u8::from(claims_source) + u8::from(claims_replay) > 1 {
        return Err(CognitiveStoreError::Corrupt(
            "mixed original migration lineages".to_string(),
        ));
    }
    let prefix = if !claims_original && !claims_source && !claims_replay {
        // Only these two complete canonical publications can use artifact
        // custody. Every row is checked against MIGRATOR below; an unknown
        // identity does not become an unverified canonical fallback.
        match rows.len() {
            24 => LegacyPrefix::Canonical24,
            25 => LegacyPrefix::Canonical25,
            _ => return Ok(None),
        }
    } else {
        LegacyPrefix::from_version(rows.len() as i64, claims_source, claims_replay).ok_or_else(
            || {
                CognitiveStoreError::Corrupt(
                    "original migration lineage is incomplete or has unknown entries".to_string(),
                )
            },
        )?
    };
    for (row, expected) in rows.iter().zip(migrator_for(prefix).iter()) {
        if row.0 != expected.version
            || row.1 != expected.description
            || row.2 != expected.description.len() as i64
            || row.3 != 1
            || row.4.as_slice() != expected.checksum.as_ref()
            || row.5 != expected.checksum.len() as i64
            || row.6 != "blob"
        {
            return Err(CognitiveStoreError::Corrupt(format!(
                "original migration identity {} does not match the retained lineage",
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
        Some(prefix) if prefix.is_complete() => Ok(migrator_for(prefix)),
        // This exact original canonical-prefix branch appended its guard at 24.
        // Preserve that ordinary upgrade without rewriting its Replay23 record.
        Some(LegacyPrefix::ReplayGrant23) => Ok(&REPLAY_GRANT_MIGRATOR),
        Some(
            prefix @ (LegacyPrefix::Original18
            | LegacyPrefix::Original19
            | LegacyPrefix::Original20
            | LegacyPrefix::Original21),
        ) => Err(CognitiveStoreError::Corrupt(format!(
            "original ARM migration lineage beginning at migration 18, prefix {}; explicit independently authenticated Current transition is required",
            prefix.version()
        ))),
        Some(prefix) => Err(CognitiveStoreError::Corrupt(format!(
            "original migration lineage at prefix {}; explicit independently authenticated Current transition is required",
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
        Some(prefix) if prefix.is_current_schema() => Ok(true),
        Some(prefix) => Err(CognitiveStoreError::Corrupt(format!(
            "original migration lineage at prefix {} has no completed transition",
            prefix.version()
        ))),
        None => Ok(false),
    }
}
