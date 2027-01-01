//! Lazy host adapter: the actual durable RunStart arrives through State::build.
//! Required resource owners supply real selections/files; no signature is minted.
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AgentdIntelligenceInvocationProviderV1;
use codex_hepta_agentd::AgentdIntelligenceInvocationV1;
use codex_hepta_agentd::AgentdIntelligenceInvocationV2;
use codex_hepta_agentd::AgentdMemoryCellClockV1;
use codex_hepta_agentd::AgentdMemoryCellOpenModeV1;
use codex_hepta_agentd::AgentdMemoryCellPlanV1;
use codex_hepta_agentd::AgentdMemoryCellRunV1;
use codex_hepta_agentd::AgentdPublishedObjectiveInputV1;
use codex_hepta_agentd::AgentdSelectedMemoryCellV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence::build_legal_candidates;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

use super::NativeObservedTurnV1;
use super::NativeTurnObservationOwnerV1;
use super::memory_history_input::NativeHistoricalMemoryInputV1;
use super::memory_history_input::failure;

pub struct NativeHistoricalMemoryPlanV1 {
    pub plans: Vec<AgentdMemoryCellPlanV1>,
    pub clock: Arc<dyn AgentdMemoryCellClockV1>,
}

pub struct NativeHistoricalMemoryOpenV1 {
    pub selected: Vec<AgentdSelectedMemoryCellV1>,
    pub journal: File,
    pub witness: FileAnchorWitnessStore,
    pub mode: AgentdMemoryCellOpenModeV1,
}

/// Mandatory host material owner, never implemented from daemon request JSON.
/// select must obtain original verifier-produced tokens for input.binding().
/// An implementation and compatible encoder/model qualification are not supplied
/// by this interface; missing material must return an error, never fake a token.
pub trait NativeHistoricalMemoryResourcesV1: Send + Sync {
    fn prepare(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        invocation: &AgentdIntelligenceInvocationV1,
        history: &NativeObservedTurnV1,
    ) -> Result<NativeHistoricalMemoryPlanV1, AgentdError>;
    fn select(
        &self,
        input: &NativeHistoricalMemoryInputV1,
    ) -> Result<NativeHistoricalMemoryOpenV1, AgentdError>;
}

struct Prepared {
    record: RunStartRecordV1,
    agent_id: AgentId,
    spawn_generation: u64,
    snapshot_digest: Digest32,
    candidates_digest: Digest32,
    run: Arc<AgentdMemoryCellRunV1>,
    history: NativeObservedTurnV1,
}

#[derive(Default)]
struct Preparation {
    attempted: bool,
    ready: Option<Prepared>,
}

pub struct NativeHistoricalMemoryInvocationProviderV1 {
    delegate: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    source: Arc<NativeTurnObservationOwnerV1>,
    request_id: String,
    resources: Arc<dyn NativeHistoricalMemoryResourcesV1>,
    preparation: Mutex<Preparation>,
}

impl NativeHistoricalMemoryInvocationProviderV1 {
    /// Install before ObjectiveStart. The future original RunStart is obtained
    /// only when State invokes build after its real publication/current check.
    pub fn new(
        delegate: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        source: Arc<NativeTurnObservationOwnerV1>,
        request_id: String,
        resources: Arc<dyn NativeHistoricalMemoryResourcesV1>,
    ) -> Result<Self, AgentdError> {
        if request_id.is_empty() || request_id.len() > 256 {
            return Err(failure("invalid original Native request identity"));
        }
        Ok(Self {
            delegate,
            source,
            request_id,
            resources,
            preparation: Mutex::new(Preparation::default()),
        })
    }

    pub fn historical_turn(&self) -> Result<Option<NativeObservedTurnV1>, AgentdError> {
        let state = self.preparation.lock().map_err(failure)?;
        Ok(state.ready.as_ref().map(|value| value.history.clone()))
    }
}

impl AgentdIntelligenceInvocationProviderV1 for NativeHistoricalMemoryInvocationProviderV1 {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.build_legacy_with(identity, record, || self.delegate.build(identity, record))
    }

    fn build_from_published_objective(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.build_legacy_with(identity, objective.record(), || {
            self.delegate
                .build_from_published_objective(identity, objective)
        })
    }

    fn build_with_owner_sources(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV2, AgentdError> {
        self.build_legacy_with(identity, objective.record(), || {
            match self
                .delegate
                .build_with_owner_sources(identity, objective)?
            {
                AgentdIntelligenceInvocationV2::Legacy(value) => Ok(*value),
                AgentdIntelligenceInvocationV2::CurrentMemory(_)
                | AgentdIntelligenceInvocationV2::CurrentMemoryContext(_) => Err(failure(
                    "historical selected Cells require the delegate's explicit Legacy route",
                )),
            }
        })
        .map(AgentdIntelligenceInvocationV2::from)
    }

    fn memory_cells_for_run_start(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<Option<Arc<AgentdMemoryCellRunV1>>, AgentdError> {
        let state = self.preparation.lock().map_err(failure)?;
        let ready = state
            .ready
            .as_ref()
            .ok_or_else(|| failure("no completed original-run preparation"))?;
        require_successor(ready, identity, record)?;
        Ok(Some(Arc::clone(&ready.run)))
    }
}

impl NativeHistoricalMemoryInvocationProviderV1 {
    // Share the original one-attempt state machine without replacing the
    // delegate's actual PublishedObjective entry with its legacy build method.
    fn build_legacy_with(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        build: impl FnOnce() -> Result<AgentdIntelligenceInvocationV1, AgentdError>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let previous = {
            let mut state = self.preparation.lock().map_err(failure)?;
            match &state.ready {
                Some(ready) => {
                    require_successor(ready, identity, record)?;
                    Some((ready.snapshot_digest, ready.candidates_digest))
                }
                None if state.attempted => {
                    return Err(failure(
                        "uncertain preparation requires original-owner reconciliation",
                    ));
                }
                None => {
                    state.attempted = true;
                    None
                }
            }
        };
        // No preparation/source mutex is held across any external owner call.
        let invocation = build()?;
        if self
            .delegate
            .memory_cells_for_run_start(identity, record)?
            .is_some()
        {
            return Err(failure("delegate already owns a selected Memory resource"));
        }
        let candidates = build_legal_candidates(invocation.request.legal_candidates.clone())
            .map_err(failure)?
            .candidate_set_digest;
        if let Some((snapshot, original_candidates)) = previous {
            if snapshot != invocation.request.snapshot.digest() || original_candidates != candidates
            {
                return Err(failure("delegate changed the frozen canonical invocation"));
            }
            return Ok(invocation);
        }
        let history = self
            .source
            .get(&self.request_id)
            .map_err(failure)?
            .ok_or_else(|| failure("original settled Native observation unavailable"))?;
        let plan = self
            .resources
            .prepare(identity, record, &invocation, &history)?;
        let input = NativeHistoricalMemoryInputV1::bind(
            history,
            identity,
            record.clone(),
            &invocation.request,
            plan.clock.epoch(),
            plan.plans,
        )?;
        // The selector sees the exact support only now, after the actual record
        // and historical source exist. There is no pre-signed future RunStart.
        let selected = self.resources.select(&input)?;
        let run = AgentdMemoryCellRunV1::open(
            input.binding,
            selected.selected,
            selected.journal,
            selected.witness,
            selected.mode,
            plan.clock,
        )?;
        let ready = Prepared {
            record: input.record,
            agent_id: input.agent_id,
            spawn_generation: input.spawn_generation,
            snapshot_digest: input.snapshot_digest,
            candidates_digest: input.candidates_digest,
            run: Arc::new(run),
            history: input.history,
        };
        self.preparation.lock().map_err(failure)?.ready = Some(ready);
        // The exact original request, utility/confidence/OOD, assignment and
        // qualification material are returned unchanged to State.
        Ok(invocation)
    }
}

fn require_successor(
    ready: &Prepared,
    identity: &AgentdIdentity,
    record: &RunStartRecordV1,
) -> Result<(), AgentdError> {
    if identity.agent_id != ready.agent_id
        || identity.spawn_generation != ready.spawn_generation
        || record != &ready.record
    {
        return Err(failure(
            "provider belongs to another original successor RunStart",
        ));
    }
    Ok(())
}
