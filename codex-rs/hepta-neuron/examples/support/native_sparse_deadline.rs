//! Bounded receive-deadline research over frozen native CellHead artifacts.
//! Changing the receive horizon is a new task contract, not an old-SLA speedup.
use super::head;
use super::schema::*;
use super::transport;
use codex_hepta_neuron::SparseMemoryDeadlineReceiverV1;
use codex_hepta_neuron::SparseMemorySourceV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Serialize;
use std::time::Instant;

#[derive(Serialize)]
pub struct DeadlineView {
    candidate_index: usize,
    pair: [u8; 2],
    policy: u8,
    delay: u16,
    drop_first_event: bool,
    deadline: u16,
    prediction_q24: Vec<i64>,
    receiver_q24: Vec<[i64; 4]>,
    both_sources_observed: Vec<bool>,
    actual_last_arrival: Vec<u16>,
    receive_contracts: Vec<String>,
    wire: WireCost,
    elapsed_nanos: u128,
}

pub fn predict(model: &Model, source: &Source) -> Result<Vec<DeadlineView>> {
    source.validate(&model.task, &mut std::collections::BTreeSet::new())?;
    if model.schema != MODEL_SCHEMA
        || model.candidates.len() != 84
        || model.selected >= 84
        || model.per_policy.iter().any(|i| *i >= 84)
        || !model.authority_deny_all
        || !model.uncertainty_and_abstention_frozen
    {
        return Err("frozen model schema".into());
    }
    let mut indices = vec![model.selected, model.per_policy[0]];
    indices.sort_unstable();
    indices.dedup();
    let mut views = Vec::new();
    for index in indices {
        let candidate = &model.candidates[index];
        let heads = [
            head::decode(
                &candidate.heads[0],
                &model.task,
                candidate.pair,
                candidate.policy,
                /*query*/ -1,
            )?,
            head::decode(
                &candidate.heads[1],
                &model.task,
                candidate.pair,
                candidate.policy,
                /*query*/ 1,
            )?,
        ];
        for (slot, head) in heads.iter().enumerate() {
            if candidate.fit_costs[slot].head_digest != head.head_digest().to_string() {
                return Err("frozen head receipt".into());
            }
        }
        for delay in [0, 3] {
            for drop_first_event in [false, true] {
                for deadline in [39, 40, 41] {
                    let started = Instant::now();
                    let mut view = DeadlineView {
                        candidate_index: index,
                        pair: candidate.pair,
                        policy: candidate.policy,
                        delay,
                        drop_first_event,
                        deadline,
                        prediction_q24: Vec::new(),
                        receiver_q24: Vec::new(),
                        both_sources_observed: Vec::new(),
                        actual_last_arrival: Vec::new(),
                        receive_contracts: Vec::new(),
                        wire: WireCost::default(),
                        elapsed_nanos: 0,
                    };
                    for row in &source.episodes {
                        let pair = candidate.pair;
                        let profile = transport::profile(pair, candidate.policy)?;
                        let domain: Digest32 = row.episode_id.parse()?;
                        let keys = [transport::key(pair[0]), transport::key(pair[1])];
                        let policy = transport::policy(candidate.policy)?;
                        let mut senders = [
                            SparseMemorySourceV1::new(pair[0], policy)?,
                            SparseMemorySourceV1::new(pair[1], policy)?,
                        ];
                        let mut receiver = SparseMemoryDeadlineReceiverV1::new(
                            pair, domain, profile, keys, deadline,
                        )?;
                        let mut queue = Vec::new();
                        let mut cost = WireCost::default();
                        let wire_start = Instant::now();
                        for (tick, incoming) in row.ticks.iter().enumerate() {
                            for slot in 0..2 {
                                if let Some(frame) =
                                    senders[slot].advance(incoming[usize::from(pair[slot])])?
                                {
                                    let raw = frame.encode(domain, profile, &keys[slot])?;
                                    cost.sent += 1;
                                    cost.bytes += raw.len() as u64;
                                    let arrival = u16::try_from(tick)? + delay;
                                    if drop_first_event && frame.flags() & 2 != 0 {
                                        cost.lost += 1;
                                    } else if arrival > deadline {
                                        cost.late += 1;
                                    } else {
                                        queue.push((arrival, pair[slot], raw));
                                    }
                                }
                            }
                        }
                        queue.sort_by_key(|(arrival, source, _)| (*arrival, *source));
                        for (arrival, _, packet) in queue {
                            receiver.accept(&packet, arrival)?;
                            cost.delivered += 1;
                        }
                        cost.elapsed_nanos = wire_start.elapsed().as_nanos();
                        let observed = receiver.observation();
                        if observed.received.authority != AuthorityPosture::DENY_ALL
                            || u64::from(observed.received.accepted_packets) != cost.delivered
                            || cost.delivered + cost.lost + cost.late != cost.sent
                        {
                            return Err("native deadline packet/authority accounting".into());
                        }
                        view.prediction_q24.push(head::predict(
                            &heads[usize::from(row.query == 1)],
                            &row.episode_id,
                            observed.received.features_q24,
                        )?);
                        view.receiver_q24.push(observed.received.features_q24);
                        view.both_sources_observed
                            .push(observed.both_sources_observed);
                        view.actual_last_arrival.push(observed.last_arrival);
                        view.receive_contracts
                            .push(observed.contract_digest.to_string());
                        view.wire.accumulate(&cost);
                    }
                    view.elapsed_nanos = started.elapsed().as_nanos();
                    views.push(view);
                }
            }
        }
    }
    Ok(views)
}
