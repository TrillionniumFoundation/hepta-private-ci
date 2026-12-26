//! A tabular use reservation survives loss of the in-memory evaluation panel.
//! Only the owner of the existing witnessed selection may anchor this record.
use super::AgentdTerminalPanelV1;
use super::AgentdTerminalProbeV1;
use super::AgentdTerminalUseV1;
use super::Capture;
use super::Coordinator;
use super::Digest32;
use super::Disposition;
use super::Error;
use super::FixedQ32;
use super::INVALID;
use super::LedgerEvent;
use super::Observation;
use super::Reply;
use super::Request;
use super::SharedTerminalRuntimeHandleV1;
use super::Snapshot;
use super::StableId;
use super::Stage;
use super::require_stage;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::inspect_ledger;
use std::fs::File;

const MAX_RECORD: usize = 2048;

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct Saved {
    evaluation_head: String,
    evidence: String,
    retained: bool,
    predecessor: String,
    offset: usize,
    unit: String,
    run: String,
    action: String,
}

fn pin(bytes: &[u8]) -> Digest32 {
    Digest32::of_parts(&[b"hepta.terminal.selection.next-use.v1", bytes])
}

impl AgentdTerminalPanelV1 {
    /// Before selection, verify the signed panel and commit to one fresh use.
    /// Persist the bytes before acknowledging Selection. Its evidence_digest
    /// must come from this method through the trusted selection owner.
    pub async fn prepare_next_use(
        &self,
        pairs: &[[Capture; 2]],
        run: StableId,
    ) -> Result<(Vec<u8>, Digest32), Error> {
        let (disposition, evidence) = self.read_back(pairs).await?;
        let predecessor = pairs.last().ok_or(INVALID)?[1].append.chain_digest;
        let Reply::Snapshot(ledger) = self.window.terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let offset = self.window.offset + 4 * self.plan.len();
        if ledger.head_digest!=predecessor || ledger.records().len()!=offset ||
            ledger.records().iter().any(|r| {
                matches!(&r.event,LedgerEvent::AuthenticatedDecisionV2(d) if d.episode_id==run)
                    || matches!(&r.event,LedgerEvent::AuthenticatedOutcomeV2(o) if o.episode_id==run)
            }){
            return Err(INVALID);
        }
        let retained = disposition == Disposition::NoUpdate;
        let (proposed, incumbent) = self.actions();
        let record = Saved {
            evaluation_head: self.evaluation_head.to_string(),
            evidence: evidence.to_string(),
            retained,
            predecessor: predecessor.to_string(),
            offset,
            unit: self.window.unit.to_string(),
            run: run.to_string(),
            action: (if retained { incumbent } else { proposed }).to_string(),
        };
        let bytes = serde_json::to_vec(&record).map_err(|_| INVALID)?;
        if bytes.len() > MAX_RECORD {
            return Err(INVALID);
        }
        let commitment = pin(&bytes);
        Ok((bytes, commitment))
    }
}

struct Restored {
    probe: AgentdTerminalProbeV1,
    unit: Digest32,
    predecessor: Digest32,
    offset: usize,
    selected: Digest32,
    retained: bool,
}

fn restore(frozen: &Snapshot, selection: &[u8], record: &[u8]) -> Result<Restored, Error> {
    require_stage(frozen, Stage::NextUse)?;
    restore_record(frozen, selection, record)
}

fn restore_record(frozen: &Snapshot, selection: &[u8], record: &[u8]) -> Result<Restored, Error> {
    let state = Coordinator::from_snapshot(frozen.clone()).map_err(|_| INVALID)?;
    if state.next_stage() != Some(Stage::NextUse) {
        return Err(INVALID);
    }
    let bundle = state.next_task_bundle().ok_or(INVALID)?;
    let selected = bundle.digest().map_err(|_| INVALID)?;
    let retained = bundle == &frozen.request.selected_bundle;
    let last = frozen.receipts.last().ok_or(INVALID)?;
    let Observation::Selection {
        candidate_bundle,
        selection_digest,
    } = &last.observation
    else {
        return Err(INVALID);
    };
    if record.is_empty()
        || record.len() > MAX_RECORD
        || last.evidence_digest != pin(record)
        || selected != *candidate_bundle
        || selection != selected.as_array()
        || *selection_digest != Digest32::of_bytes(selection)
    {
        return Err(INVALID);
    }
    let data: Saved = serde_json::from_slice(record).map_err(|_| INVALID)?;
    let evaluation = frozen
        .receipts
        .iter()
        .find(|r| r.observation.stage() == Stage::Evaluation)
        .ok_or(INVALID)?;
    let Observation::Evaluation { disposition, .. } = &evaluation.observation else {
        return Err(INVALID);
    };
    let run = StableId::new(data.run.as_str()).map_err(|_| INVALID)?;
    if data.evaluation_head != evaluation.predecessor.to_string()
        || data.evidence != evaluation.evidence_digest.to_string()
        || data.retained != retained
        || retained != (*disposition == Disposition::NoUpdate)
        || run == frozen.request.source_run_id
        || data.offset < 12
    {
        return Err(INVALID);
    }
    Ok(Restored {
        probe: AgentdTerminalProbeV1 {
            run,
            action: StableId::new(data.action.as_str()).map_err(|_| INVALID)?,
        },
        unit: data.unit.parse().map_err(|_| INVALID)?,
        predecessor: data.predecessor.parse().map_err(|_| INVALID)?,
        offset: data.offset,
        selected,
        retained,
    })
}

fn witnessed(
    saved: &Restored,
    frozen: &Snapshot,
    ledger: &LedgerSnapshot,
) -> Result<(Digest32, FixedQ32), Error> {
    let (before, after) = ledger
        .records()
        .split_at_checked(saved.offset)
        .ok_or(INVALID)?;
    let [decision, outcome] = after else {
        return Err(INVALID);
    };
    let LedgerEvent::AuthenticatedDecisionV2(chosen) = &decision.event else {
        return Err(INVALID);
    };
    let LedgerEvent::AuthenticatedOutcomeV2(result) = &outcome.event else {
        return Err(INVALID);
    };
    if before.last().ok_or(INVALID)?.chain_digest != saved.predecessor
        || decision.predecessor_chain_digest != saved.predecessor
        || outcome.predecessor_chain_digest != decision.chain_digest
        || ledger.head_digest != outcome.chain_digest
        || chosen.episode_id != saved.probe.run
        || chosen.selected_candidate_id != saved.probe.action
        || result.episode_id != saved.probe.run
        || result.unit_profile_digest != saved.unit
        || chosen.objective_digest != frozen.request.envelope.objective_digest
    {
        return Err(INVALID);
    }
    let score = result.value.ok_or(INVALID)?;
    if (score != FixedQ32::ZERO && score != FixedQ32::ONE)
        || result.terminality != AuthenticatedOutcomeTerminality::Terminal
        || result.observed_at.is_none()
        || result.correction_predecessor.is_some()
        || result.observer_controller_id == chosen.generator_controller_id
        || result.observer_id == chosen.generator_id
        || result.observer_signing_key_digest == chosen.generator_signing_key_digest
    {
        return Err(INVALID);
    }
    Ok((outcome.event_digest, score))
}

impl<'a> AgentdTerminalUseV1<'a> {
    /// Read a closed, fully witnessed single-segment terminal journal against
    /// either a recovered NextUse reservation or its completion. The caller
    /// supplies an independently opened file, trusted domain and current
    /// external anchor. Returns the observed run, action and binary result.
    /// Historical inspection does not dispatch, acknowledge, renew authority
    /// or replace live capture and signature validation.
    pub fn inspect_terminal_result(
        frozen: &Snapshot,
        selection: &[u8],
        record: &[u8],
        ledger: File,
        binding: Digest32,
        max_records: usize,
        anchor: LedgerAnchor,
    ) -> Result<(StableId, StableId, FixedQ32), Error> {
        let state = Coordinator::from_snapshot(frozen.clone()).map_err(|_| INVALID)?;
        let mut prefix = frozen.clone();
        let receipt = match state.next_stage() {
            Some(Stage::NextUse) => None,
            None => {
                let last = prefix.receipts.pop().ok_or(INVALID)?;
                prefix.head_digest = last.predecessor;
                Some(last)
            }
            _ => return Err(INVALID),
        };
        let saved = restore_record(&prefix, selection, record)?;
        let history = inspect_ledger(ledger, binding, max_records, anchor).map_err(|_| INVALID)?;
        let (event, score) = witnessed(&saved, &prefix, &history)?;
        if let Some(last) = receipt {
            let (committed, checkpoint, partition) = match &last.observation {
                Observation::NextUse {
                    committed_step_receipt,
                    checkpoint_digest,
                    state_partition,
                    ..
                } if !saved.retained => {
                    (committed_step_receipt, checkpoint_digest, state_partition)
                }
                Observation::RetainedModelNextUse {
                    committed_step_receipt,
                    checkpoint_digest,
                    state_partition,
                    task_owner_publication,
                    ..
                } if saved.retained && *task_owner_publication == history.head_digest => {
                    (committed_step_receipt, checkpoint_digest, state_partition)
                }
                _ => return Err(INVALID),
            };
            let mut checkpoint_bytes = saved.selected.as_array().to_vec();
            checkpoint_bytes.extend_from_slice(event.as_array());
            if *committed != event
                || last.evidence_digest != history.head_digest
                || *checkpoint != Digest32::of_bytes(&checkpoint_bytes)
                || partition.run_id != saved.probe.run
                || partition.agent_id != frozen.request.agent_id
                || partition.principal_id != frozen.request.principal_id
                || partition.cell_id != frozen.request.cell_id
            {
                return Err(INVALID);
            }
        }
        Ok((saved.probe.run, saved.probe.action, score))
    }

    /// Check a recovered, pending journal against persisted use bytes.
    /// This is a comparison target for read-back only, never a dispatch grant.
    pub fn expected_use(
        frozen: &Snapshot,
        selection: &[u8],
        record: &[u8],
    ) -> Result<(StableId, StableId), Error> {
        let restored = restore(frozen, selection, record)?;
        Ok((restored.probe.run, restored.probe.action))
    }

    /// Reattach the original terminal to a pending, owner-recovered journal.
    /// The complete C pair must already follow the sealed B prefix. An empty
    /// or partial tail cannot authorize dispatch, completion or a retry.
    pub async fn resume_observed(
        terminal: &'a SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        selection: &[u8],
        record: &[u8],
    ) -> Result<Self, Error> {
        let saved = restore(frozen, selection, record)?;
        let Reply::Snapshot(ledger) = terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        witnessed(&saved, frozen, &ledger)?;
        Ok(Self {
            terminal,
            unit: saved.unit,
            probe: saved.probe,
            offset: saved.offset,
            predecessor: saved.predecessor,
            frozen: frozen.clone(),
            selected: saved.selected,
            retained: saved.retained,
        })
    }
}
