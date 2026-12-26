//! Bounded two-purpose composition of actual current-cut Memory owners.
use super::*;
use crate::cell_head_memory_source::bind_current_memory;
use codex_hepta_memory::with_shared_replay_pair_v1;
use std::time::Duration;

/// Descriptive selection of one existing current owner and its original grants.
/// The fields are not authority and cannot restore an owner from arbitrary JSON.
pub struct CellHeadCurrentReplayRequestV1<'a> {
    pub owner: &'a HostCurrentCutMemoryV1,
    pub target: &'a CellHeadMemoryReplayTargetV1,
    pub rows: &'a CellHeadSourceRowsViewV1,
    pub expected: &'a [SharedExperienceUseV1],
}

/// Retain an entered callback and every independent postcheck separately.
/// None means the callback was refused before entry. This is historical data.
pub struct CellHeadCurrentReplayPairOutcomeV1<T> {
    pub outcome: std::result::Result<T, CellHeadTrainingErrorV1>,
    pub memory_postcheck: std::result::Result<(), CognitiveStoreError>,
    pub current_postchecks: Option<[std::result::Result<(), CellHeadTrainingErrorV1>; 2]>,
}

/// Preserve both exact purposes while excluding both original Memory writers.
/// Operation permits and SQLite writers follow the same actual (agent, path) order;
/// the callback receives the original input order. A duplicate DB is refused.
///
/// Permit acquisition has its own bounded wait, at most the declared elapsed
/// budget. The unchanged Replay budget then covers both SQLite admissions and
/// the callback together; it remains the same value committed in each source
/// frontier. These are separate intervals, not one end-to-end elapsed claim.
///
/// No async issuer or reentrant Memory operation is allowed inside the callback.
/// Prepare a journal preview and issue fresh ModelUpdate before reentry. Every
/// nested entry retains its own external CurrentCut/registry/clock check. An
/// entered result survives either host postcheck or SQLite release failure.
pub async fn with_current_cell_head_replay_pair_v1<T>(
    consumer: &FederationConsumerAccess,
    requests: [CellHeadCurrentReplayRequestV1<'_>; 2],
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(
        &CellHeadMemoryReplayEntryV1<'_>,
        &CellHeadMemoryReplayEntryV1<'_>,
    ) -> std::result::Result<T, CellHeadTrainingErrorV1>,
) -> Result<CellHeadCurrentReplayPairOutcomeV1<T>> {
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
        || requests[0].owner.database_path() == requests[1].owner.database_path()
    {
        return Err(E::Invalid(
            "paired current Replay bounds or duplicate database",
        ));
    }
    let purposes = [
        requests[0].target.purpose(consumer)?,
        requests[1].target.purpose(consumer)?,
    ];
    for (request, purpose) in requests.iter().zip(&purposes) {
        request.owner.check_purpose(consumer, purpose)?;
    }
    let key = |index: usize| {
        (
            requests[index].owner.owner_agent_id().as_str(),
            requests[index].owner.database_path(),
        )
    };
    let locks = async {
        if key(0) < key(1) {
            let first = requests[0].owner.begin_operation().await?;
            let second = requests[1].owner.begin_operation().await?;
            Ok::<_, E>((first, second))
        } else {
            let second = requests[1].owner.begin_operation().await?;
            let first = requests[0].owner.begin_operation().await?;
            Ok::<_, E>((first, second))
        }
    };
    let _permits =
        tokio::time::timeout(Duration::from_micros(budget.maximum_elapsed_micros), locks)
            .await
            .map_err(|_| E::Fenced("paired Current mutex acquisition deadline"))??;
    requests[0]
        .owner
        .with_current(|current| requests[0].owner.require_current(current))?;
    requests[1]
        .owner
        .with_current(|current| requests[1].owner.require_current(current))?;
    let check_first = || {
        requests[0]
            .owner
            .with_current(|current| requests[0].owner.require_current(current))
            .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)
    };
    let check_second = || {
        requests[1]
            .owner
            .with_current(|current| requests[1].owner.require_current(current))
            .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)
    };
    let groups = requests.each_ref().map(|request| {
        [CellHeadMemoryPayloadGroupV1 {
            owner_id: request.owner.owner_agent_id().clone(),
            policy_ids: request
                .expected
                .iter()
                .map(|usage| usage.policy_id().clone())
                .collect(),
        }]
    });
    let owners = requests.each_ref().map(|request| SharedReplayOwnerV1 {
        store: &request.owner.store,
        expected: request.expected,
    });
    let mut current_postchecks = None;
    let result = with_shared_replay_pair_v1(
        consumer,
        [&purposes[0], &purposes[1]],
        owners,
        budget,
        |first, second| {
            let first = bind_current_memory(
                first,
                requests[0].target,
                requests[0].rows,
                &groups[0],
                budget,
            )?;
            let second = bind_current_memory(
                second,
                requests[1].target,
                requests[1].rows,
                &groups[1],
                budget,
            )?;
            first.with_additional_current(&check_first, |first| {
                second.with_additional_current(&check_second, |second| {
                    let outcome = consume(first, second);
                    let old = first.check_current();
                    let new = second.check_current();
                    current_postchecks = Some([old, new]);
                    outcome
                })
            })
        },
    )
    .await?;
    Ok(CellHeadCurrentReplayPairOutcomeV1 {
        outcome: result.outcome,
        memory_postcheck: result.source_postcheck,
        current_postchecks,
    })
}
