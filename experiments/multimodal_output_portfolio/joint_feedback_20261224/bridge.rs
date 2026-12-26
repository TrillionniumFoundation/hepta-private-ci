//! Replay on an enumerated generated tree. All 9 action tables are evaluated
//! before opening an MP1 session. No agent dispatch or production authority.
#![forbid(unsafe_code)]
mod modality_portfolio;
use codex_hepta_bellman_operator::{
    FrozenJointEntropicTargetV1, JointWorldModelV1, WorkControlV1, WorldModelSampleV1,
    evaluate_joint_action_table_controlled_v1, fit_joint_transition_model,
};
use codex_hepta_types::{AuthorityPosture, Digest32, FixedQ32, StableId};
use modality_portfolio::{
    ActionV1, ActionValueV1, ConfigV1, ModalityV1, PhaseV1, PolicyV1, SessionV1,
};
use std::collections::BTreeMap;
use std::error::Error;
use std::io::{self, Read};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const MODES: [ModalityV1; 4] = [
    ModalityV1::Text,
    ModalityV1::Audio,
    ModalityV1::Image,
    ModalityV1::Video,
];
const NAMES: [&str; 4] = ["text", "audio", "image", "video"];
const E64: [usize; 4] = [0, 2, 1, 3];
const PRICE_256: [i64; 4] = [4, 8, 8, 16];
const LIVE: usize = 9;
const SIZE: usize = 73;
const STOP: f64 = 1.0 / 256.0;

#[derive(Clone, PartialEq)]
struct Node {
    state: StableId,
    cache: [Digest32; 4],
    gross: f64,
}

fn child(parent: usize, mp: usize, atom: usize) -> usize {
    1 + 8 * parent + 2 * E64[mp] + atom
}

fn read_tree(data: &str) -> Result<Vec<Node>> {
    let mut rows = Vec::new();
    for line in data.lines() {
        let fields: Vec<_> = line.split_ascii_whitespace().collect();
        if fields.len() != 6 || rows.len() >= SIZE {
            return Err("tree shape".into());
        }
        let state = fields[0].parse::<Digest32>()?;
        let gross: f64 = fields[1].parse()?;
        let mut cache = [Digest32::ZERO; 4];
        for m in 0..4 {
            cache[m] = fields[2 + E64[m]].parse()?;
        }
        if state.is_zero() || cache.iter().any(|x| x.is_zero()) || !(0.0..=1.0).contains(&gross) {
            return Err("state, emit value or cache".into());
        }
        rows.push(Node {
            state: StableId::new(&format!("s-{state}"))?,
            cache,
            gross,
        });
    }
    if rows.len() != SIZE {
        return Err("incomplete tree".into());
    }
    // A public-history alias must describe the same kernel and terminal.
    let mut seen = BTreeMap::new();
    for (i, row) in rows.iter().enumerate() {
        if let Some(j) = seen.insert(&row.state, i) {
            if row != &rows[j]
                || (i < LIVE) != (j < LIVE)
                || j == 0
                || (i < LIVE && rows[1 + 8 * i..9 + 8 * i] != rows[1 + 8 * j..9 + 8 * j])
            {
                return Err("public alias".into());
            }
        }
        if i != 0 {
            let prev = &rows[(i - 1) / 8];
            let m = E64[((i - 1) % 8) / 2];
            if (0..4).any(|k| k != m && row.cache[k] != prev.cache[k]) {
                return Err("changed unrelated modality".into());
            }
        }
    }
    Ok(rows)
}

fn model_for(rows: &[Node], data: Digest32, actions: &[StableId]) -> Result<JointWorldModelV1> {
    let mut samples = Vec::new();
    for i in 0..LIVE {
        if rows[..i].iter().any(|r| r.state == rows[i].state) {
            continue;
        }
        for (m, action) in actions.iter().enumerate() {
            for j in 0..2 {
                let k = child(i, m, j);
                // The first refinement advances the phase. The last does not.
                let price = PRICE_256[m] + if i == 0 { 8 } else { 0 };
                samples.push(WorldModelSampleV1 {
                    sample_id: StableId::new(&format!("edge-{k}"))?,
                    state_id: rows[i].state.clone(),
                    action_id: action.clone(),
                    next_state_id: rows[k].state.clone(),
                    outcome: FixedQ32::from_raw(-price * (1_i64 << 24)),
                    evidence_digest: Digest32::of_parts(&[
                        data.as_array(),
                        &(k as u64).to_be_bytes(),
                    ]),
                });
            }
        }
    }
    Ok(fit_joint_transition_model(
        StableId::new("actual-tree")?,
        data,
        samples,
    )?)
}

fn table(emit: f64, q: [f64; 4]) -> [ActionValueV1; 5] {
    std::array::from_fn(|k| {
        if k == 0 {
            ActionValueV1 {
                action: ActionV1::Emit,
                value: emit,
                cost_macs: 330_240,
            }
        } else {
            ActionValueV1 {
                action: ActionV1::Refine(MODES[k - 1]),
                value: q[k - 1],
                cost_macs: 8_704,
            }
        }
    })
}

fn replay(data: &str, limit: u64) -> Result<()> {
    let rows = read_tree(data)?;
    let digest = Digest32::of_bytes(data.as_bytes());
    let actions = NAMES
        .map(StableId::new)
        .into_iter()
        .collect::<std::result::Result<Vec<_>, _>>()?;
    let model = model_for(&rows, digest, &actions)?;
    let contract =
        Digest32::of_parts(&[b"eta1-e64-ce8-prices-32-8-4-8-8-16-1-v1", digest.as_array()]);
    let (control, _cancel) = WorkControlV1::new(30_000, limit)?;
    let mut values = BTreeMap::new();
    let mut tables = Vec::new();
    let mut units = 0_u64;
    for i in (0..SIZE).rev() {
        let value = if i >= LIVE {
            rows[i].gross
        } else {
            // At most two atoms per action. Reserve before each full-table call.
            control.checkpoint(units + 24)?;
            let target = FrozenJointEntropicTargetV1::new(
                StableId::new(&format!("continuation-{i}"))?,
                contract,
                1.0,
                values
                    .iter()
                    .map(|(s, &v): (&StableId, &f64)| (s.clone(), v))
                    .collect(),
            )?;
            let estimates = evaluate_joint_action_table_controlled_v1(
                &model,
                &rows[i].state,
                &actions,
                &target,
                &control,
            )?;
            if estimates.authority() != AuthorityPosture::DENY_ALL {
                return Err("authority".into());
            }
            units += estimates.structural_work_units();
            control.checkpoint(units)?;
            let candidates = table(
                rows[i].gross - STOP,
                std::array::from_fn(|m| estimates.estimates()[m].value_f64),
            );
            tables.push(candidates);
            let mut best = candidates[0].value;
            for entry in &candidates[1..] {
                if entry.value > best + 1e-12 {
                    best = entry.value;
                }
            }
            best
        };
        if values
            .insert(rows[i].state.clone(), value)
            .is_some_and(|old| old != value)
        {
            return Err("inconsistent continuation".into());
        }
    }
    tables.reverse();
    let mut routes = Vec::new();
    for path in 0..4_u64 {
        let sid = path + 1;
        let mut owner = SessionV1::new(ConfigV1 {
            session_id: sid,
            q_index: 0,
            q_digest: contract,
            budget_macs: 351_232,
            init_macs: 3_584,
            max_refinements: 2,
            decoder_macs: [6_656, 69_632, 53_248, 200_704],
            refine_macs: [8_704; 4],
            latent_digests: rows[0].cache,
            policy: PolicyV1::Adaptive,
        })?;
        let mut i = 0;
        for depth in 0..=2 {
            let state = owner.snapshot();
            if state.phase != PhaseV1::Ready
                || state.latent_digests != rows[i].cache
                || state.remaining_macs != 347_648 - depth * 8_704
                || u64::from(state.total_refinements()) != depth
            {
                return Err("session state".into());
            }
            let options = if i < LIVE {
                tables[i]
            } else {
                table(rows[i].gross, [0.0; 4])
            };
            control.checkpoint(units)?;
            let choice = owner.choose(sid, state.version, state.joint_digest(), &options)?;
            let pending = owner.snapshot();
            match choice.action {
                ActionV1::Emit => {
                    owner.confirm_emission(
                        sid,
                        pending.version,
                        pending.joint_digest(),
                        rows[i].cache,
                    )?;
                    if owner.snapshot().phase != PhaseV1::Sealed
                        || owner.output_digests() != Some(rows[i].cache)
                        || owner.snapshot().remaining_macs != (2 - depth) * 8_704
                    {
                        return Err("emission reserve".into());
                    }
                    routes.push(i);
                    break;
                }
                ActionV1::Refine(mode) => {
                    i = child(i, mode as usize, ((path >> depth) & 1) as usize);
                    owner.confirm_refinement(sid, pending.version, mode, rows[i].cache)?;
                }
            }
        }
    }
    if routes.len() != 4 {
        return Err("unfinished routes".into());
    }
    println!(
        "{:.17} {units} {} {} {} {}",
        values[&rows[0].state] - 0.125,
        routes[0],
        routes[1],
        routes[2],
        routes[3]
    );
    Ok(())
}

fn main() -> Result<()> {
    let mut data = String::new();
    io::stdin().take(32769).read_to_string(&mut data)?;
    if data.len() > 32768 {
        return Err("input limit".into());
    }
    let cap = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "216".into())
        .parse()?;
    replay(&data, cap)
}
