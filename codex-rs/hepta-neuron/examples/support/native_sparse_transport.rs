//! Actual encode/queue/decode; no source value is copied directly into a sink.
use super::schema::Episode;
use super::schema::Q;
use super::schema::Result;
use super::schema::WireCost;
use codex_hepta_neuron::SPARSE_MEMORY_HOLD_PROFILE_V1;
use codex_hepta_neuron::SparseMemoryPolicyV1;
use codex_hepta_neuron::SparseMemoryReceiverV1;
use codex_hepta_neuron::SparseMemorySourceV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

pub fn policy(code: u8) -> Result<SparseMemoryPolicyV1> {
    Ok(match code {
        0 => SparseMemoryPolicyV1::EveryTick,
        1 => SparseMemoryPolicyV1::Heartbeat,
        2 => SparseMemoryPolicyV1::FirstEvent,
        3 => SparseMemoryPolicyV1::FirstEventRetry,
        _ => return Err("unfrozen policy".into()),
    })
}
pub fn profile(pair: [u8; 2], code: u8) -> Result<Digest32> {
    policy(code)?;
    if pair[0] >= pair[1] || pair[1] >= 7 {
        return Err("selected pair".into());
    }
    let mut value = SPARSE_MEMORY_HOLD_PROFILE_V1.as_bytes().to_vec();
    value.extend_from_slice(&[code, pair[0], pair[1]]);
    Ok(Digest32::of_bytes(&value))
}
pub fn key(source: u8) -> [u8; 32] {
    let mut bytes = b"public-native-sparse-message-key-v1/".to_vec();
    bytes.push(source);
    *Digest32::of_bytes(&bytes).as_array()
}

pub struct WireObservation {
    pub values: [i64; 4],
    pub cost: WireCost,
    pub packets: Vec<Vec<u8>>,
}
pub fn observe(row: &Episode, pair: [u8; 2], code: u8, fault: u8) -> Result<WireObservation> {
    let started = Instant::now();
    if row.ticks.len() != 40 || fault > 2 {
        return Err("wire episode or fault".into());
    }
    let selected = policy(code)?;
    let domain: Digest32 = row.episode_id.parse()?;
    let profile = profile(pair, code)?;
    let keys = [key(pair[0]), key(pair[1])];
    let mut source = [
        SparseMemorySourceV1::new(pair[0], selected)?,
        SparseMemorySourceV1::new(pair[1], selected)?,
    ];
    let mut receiver = SparseMemoryReceiverV1::new(pair, domain, profile, keys)?;
    let mut queue = Vec::new();
    let mut packets = Vec::new();
    let mut cost = WireCost::default();
    for (tick, incoming) in row.ticks.iter().enumerate() {
        for slot in 0..2 {
            if let Some(frame) = source[slot].advance(incoming[usize::from(pair[slot])])? {
                if usize::from(frame.tick()) != tick {
                    return Err("source tick correspondence".into());
                }
                let raw = frame.encode(domain, profile, &keys[slot])?;
                cost.sent += 1;
                cost.bytes += raw.len() as u64;
                packets.push(raw.to_vec());
                if fault == 1 && frame.flags() & 2 != 0 {
                    cost.lost += 1;
                    continue;
                }
                let arrive = tick + if fault == 2 { 3 } else { 0 };
                if arrive >= 40 {
                    cost.late += 1;
                    continue;
                }
                queue.push((arrive, pair[slot], raw));
            }
        }
    }
    queue.sort_by_key(|(arrive, source, _)| (*arrive, *source));
    for (arrive, _, raw) in queue {
        receiver.accept(&raw, u8::try_from(arrive)?)?;
        cost.delivered += 1;
    }
    let observation = receiver.observation();
    if observation.authority != AuthorityPosture::DENY_ALL
        || cost.delivered != u64::from(observation.accepted_packets)
        || cost.delivered + cost.lost + cost.late != cost.sent
        || observation.features_q24.iter().any(|x| x.abs() > 3 * Q / 2)
    {
        return Err("native packet accounting or authority".into());
    }
    cost.elapsed_nanos = started.elapsed().as_nanos();
    Ok(WireObservation {
        values: observation.features_q24,
        cost,
        packets,
    })
}
