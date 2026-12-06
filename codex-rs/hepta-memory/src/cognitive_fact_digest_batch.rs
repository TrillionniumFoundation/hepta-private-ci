//! Bounded SQL transport for complete historical fact verification.
//! No digest, identity, citation, or current-shape check is cached or omitted.
use std::collections::VecDeque;

use codex_hepta_contracts::AgentId;
use sqlx::QueryBuilder;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::SqlitePool;
use sqlx::Transaction;
use sqlx::sqlite::SqliteRow;

use crate::CognitiveStoreError;
use crate::cognitive_store::unavailable;

const HEADER_PAGE: i64 = 32;
const BATCH_FACT_ROWS: i64 = 4096;
const LEGACY_EMPTY: &str = "legacy_pre_g3_empty_v1";

type FactSetRows = (SqliteRow, Vec<SqliteRow>, Vec<SqliteRow>);

/// Only this open-time verification owns the read snapshot. The SQL batches
/// remain bounded; every returned set still goes through the original checks.
pub(super) struct FactDigestReader {
    pub(super) transaction: Transaction<'static, Sqlite>,
    owner: AgentId,
    cursor: Option<(String, i64)>,
    page: Vec<SqliteRow>,
    pending: VecDeque<FactSetRows>,
    exhausted: bool,
    #[cfg(test)]
    timings: (std::time::Duration, std::time::Duration, usize, usize),
}

impl FactDigestReader {
    pub(super) async fn new(
        pool: &SqlitePool,
        owner: &AgentId,
    ) -> Result<Self, CognitiveStoreError> {
        Ok(Self {
            transaction: pool.begin().await.map_err(unavailable)?,
            owner: owner.clone(),
            cursor: None,
            page: Vec::new(),
            pending: VecDeque::new(),
            exhausted: false,
            #[cfg(test)]
            timings: (std::time::Duration::ZERO, std::time::Duration::ZERO, 0, 0),
        })
    }

    pub(super) async fn next(&mut self) -> Result<Option<FactSetRows>, CognitiveStoreError> {
        if let Some(rows) = self.pending.pop_front() {
            return Ok(Some(rows));
        }
        if self.exhausted {
            return Ok(None);
        }
        #[cfg(test)]
        let read_started = std::time::Instant::now();
        if self.page.is_empty() {
            self.page = read_page(&mut self.transaction, &self.owner, self.cursor.as_ref()).await?;
            let Some(last) = self.page.last() else {
                self.exhausted = true;
                #[cfg(test)]
                {
                    self.timings.0 += read_started.elapsed();
                }
                return Ok(None);
            };
            self.cursor = Some((
                last.try_get("memory_id").map_err(unavailable)?,
                last.try_get("memory_revision").map_err(unavailable)?,
            ));
            #[cfg(test)]
            {
                self.timings.2 += 1;
            }
        }
        let length = batch_len(&self.page)?;
        let batch = self.page.drain(..length).collect::<Vec<_>>();
        let (entities, relations) = read_batch(&mut self.transaction, &batch).await?;
        self.pending = batch
            .into_iter()
            .zip(entities)
            .zip(relations)
            .map(|((header, entities), relations)| (header, entities, relations))
            .collect();
        #[cfg(test)]
        {
            self.timings.0 += read_started.elapsed();
            self.timings.3 += 1;
        }
        Ok(self.pending.pop_front())
    }

    #[cfg(test)]
    pub(super) fn record_verification(&mut self, elapsed: std::time::Duration) {
        self.timings.1 += elapsed;
    }

    pub(super) async fn finish(self) -> Result<(), CognitiveStoreError> {
        self.transaction.commit().await.map_err(unavailable)?;
        #[cfg(test)]
        if self.timings.2 > 1 {
            eprintln!(
                "KG_FACT_DIGEST_TIMING header_pages={} fact_batches={} read_ns={} canonical_ns={}",
                self.timings.2,
                self.timings.3,
                self.timings.0.as_nanos(),
                self.timings.1.as_nanos(),
            );
        }
        Ok(())
    }
}

pub(super) async fn read_page(
    transaction: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
    cursor: Option<&(String, i64)>,
) -> Result<Vec<SqliteRow>, CognitiveStoreError> {
    let mut query = QueryBuilder::<Sqlite>::new(
        "SELECT s.memory_id, s.memory_revision, s.extractor_contract,
                s.fact_set_sha256, s.source_id, s.source_revision,
                s.entity_count, s.relation_count, m.content_sha256,
                m.scope_kind, m.workspace_sha256
         FROM kg_revision_fact_sets s
         JOIN memory_revisions m
           ON m.memory_id = s.memory_id AND m.revision = s.memory_revision
         WHERE m.owner_agent_id = ",
    );
    query.push_bind(owner.as_str());
    if let Some((memory_id, revision)) = cursor {
        query.push(" AND (s.memory_id, s.memory_revision) > (");
        query
            .push_bind(memory_id)
            .push(", ")
            .push_bind(*revision)
            .push(")");
    }
    query
        .push(" ORDER BY s.memory_id, s.memory_revision LIMIT ")
        .push_bind(HEADER_PAGE);
    query
        .build()
        .fetch_all(&mut **transaction)
        .await
        .map_err(unavailable)
}

// These are the existing migration 0003 limits, not the tighter product-writer
// draft limits. A legitimate larger historical set remains a single-set batch.
fn declared_counts(row: &SqliteRow) -> Result<(i64, i64), CognitiveStoreError> {
    let entities: i64 = row.try_get("entity_count").map_err(unavailable)?;
    let relations: i64 = row.try_get("relation_count").map_err(unavailable)?;
    if !(0..=10_000).contains(&entities) {
        return Err(CognitiveStoreError::Corrupt(
            "KG fact-set entity count changed after publication".to_string(),
        ));
    }
    if !(0..=50_000).contains(&relations) {
        return Err(CognitiveStoreError::Corrupt(
            "KG fact-set relation count changed after publication".to_string(),
        ));
    }
    Ok((entities, relations))
}

pub(super) fn batch_len(rows: &[SqliteRow]) -> Result<usize, CognitiveStoreError> {
    let mut total = 0;
    for (index, row) in rows.iter().enumerate() {
        let contract: &str = row.try_get("extractor_contract").map_err(unavailable)?;
        let (entities, relations) = if contract == LEGACY_EMPTY {
            (0, 0)
        } else {
            declared_counts(row)?
        };
        let next = total + entities + relations;
        if index > 0 && next > BATCH_FACT_ROWS {
            return Ok(index);
        }
        total = next;
    }
    Ok(rows.len())
}

struct RequestedSet {
    ordinal: i64,
    memory_id: String,
    revision: i64,
}

fn requested_sets(keys: &[RequestedSet]) -> QueryBuilder<Sqlite> {
    let mut query = QueryBuilder::new("WITH requested(ordinal, memory_id, memory_revision) AS (");
    query.push_values(keys, |mut row, key| {
        row.push_bind(key.ordinal)
            .push_bind(&key.memory_id)
            .push_bind(key.revision);
    });
    query.push(") ");
    query
}

type FactGroups = Vec<Vec<SqliteRow>>;

fn group_rows(rows: Vec<SqliteRow>, count: usize) -> Result<FactGroups, CognitiveStoreError> {
    let mut groups = (0..count).map(|_| Vec::new()).collect::<FactGroups>();
    for row in rows {
        let ordinal = row.try_get::<i64, _>("ordinal").map_err(unavailable)?;
        let group = usize::try_from(ordinal)
            .ok()
            .and_then(|index| groups.get_mut(index))
            .ok_or_else(|| {
                CognitiveStoreError::Corrupt(
                    "KG fact batch returned an invalid ordinal".to_string(),
                )
            })?;
        group.push(row);
    }
    Ok(groups)
}

pub(super) async fn read_batch(
    transaction: &mut Transaction<'_, Sqlite>,
    rows: &[SqliteRow],
) -> Result<(FactGroups, FactGroups), CognitiveStoreError> {
    let mut keys = Vec::with_capacity(rows.len());
    let mut entity_count = 0;
    let mut relation_count = 0;
    for (index, row) in rows.iter().enumerate() {
        let contract: &str = row.try_get("extractor_contract").map_err(unavailable)?;
        if contract == LEGACY_EMPTY {
            continue;
        }
        let (entities, relations) = declared_counts(row)?;
        entity_count += entities;
        relation_count += relations;
        keys.push(RequestedSet {
            ordinal: super::to_i64_len(index, "fact batch ordinal")?,
            memory_id: row.try_get("memory_id").map_err(unavailable)?,
            revision: row.try_get("memory_revision").map_err(unavailable)?,
        });
    }
    if keys.is_empty() {
        return Ok((
            group_rows(Vec::new(), rows.len())?,
            group_rows(Vec::new(), rows.len())?,
        ));
    }
    let mut entity_query = requested_sets(&keys);
    entity_query
        .push(
            "SELECT r.ordinal, e.entity_key, e.canonical_entity_id, e.entity_type, e.label,
                e.source_id, e.source_revision
         FROM requested r JOIN kg_revision_entities e
           ON e.memory_id = r.memory_id AND e.memory_revision = r.memory_revision
         ORDER BY r.ordinal, e.entity_key LIMIT ",
        )
        .push_bind(entity_count + 1);
    let entity_rows = entity_query
        .build()
        .fetch_all(&mut **transaction)
        .await
        .map_err(unavailable)?;
    let mut relation_query = requested_sets(&keys);
    relation_query
        .push(
            "SELECT r.ordinal, q.relation_key, q.canonical_relation_id, q.from_entity_key,
                q.from_canonical_entity_id, q.to_entity_key, q.to_canonical_entity_id,
                q.relation, q.source_id, q.source_revision
         FROM requested r JOIN kg_revision_relations q
           ON q.memory_id = r.memory_id AND q.memory_revision = r.memory_revision
         ORDER BY r.ordinal, q.relation_key LIMIT ",
        )
        .push_bind(relation_count + 1);
    let relation_rows = relation_query
        .build()
        .fetch_all(&mut **transaction)
        .await
        .map_err(unavailable)?;
    // The extra row retains the original per-set count-mismatch rejection even
    // if stored facts are corrupt. No successful result silently truncates data.
    Ok((
        group_rows(entity_rows, rows.len())?,
        group_rows(relation_rows, rows.len())?,
    ))
}

#[cfg(test)]
#[path = "cognitive_fact_digest_batch_tests.rs"]
mod tests;
