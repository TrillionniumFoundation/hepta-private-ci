//! One live, isolated MP1 owner. Only current payload hashes and forecasts are sent.
//! MAC profile fixed by SessionV1, separate from the utility fee ledger.
#![forbid(unsafe_code)]
mod modality_portfolio;
use codex_hepta_bellman_operator::{
    FrozenJointEntropicTargetV1, WorkControlV1, WorldModelSampleV1,
    evaluate_joint_action_table_controlled_v1, fit_joint_transition_model,
};
use codex_hepta_types::{AuthorityPosture, Digest32, FixedQ32, StableId};
use modality_portfolio::{
    ActionV1, ActionValueV1, ConfigV1, ModalityV1, PhaseV1, PolicyV1, SessionV1,
};
use std::error::Error;
use std::io::{self, BufRead, Read, Write};
type Result<T> = std::result::Result<T, Box<dyn Error>>;
const MODES: [ModalityV1; 4] = [
    ModalityV1::Text,
    ModalityV1::Audio,
    ModalityV1::Image,
    ModalityV1::Video,
];
const ORDER: [usize; 4] = [0, 2, 1, 3];
const PRICE: [u32; 4] = [4, 8, 8, 16];

fn packet(input: &mut impl BufRead, label: &str, n: usize) -> Result<Vec<String>> {
    let mut buf = String::new();
    let size = input.take(2049).read_line(&mut buf)?;
    if size > 2048 || !buf.ends_with('\n') {
        return Err("incomplete frame".into());
    }
    let x: Vec<_> = buf.split_ascii_whitespace().map(str::to_owned).collect();
    if x.len() != n + 1 || x[0] != label {
        return Err("unexpected phase".into());
    }
    Ok(x)
}

fn digests(s: &[String]) -> Result<[Digest32; 4]> {
    if s.len() != 4 {
        return Err("cache length".into());
    }
    let mut d = [Digest32::ZERO; 4];
    for i in 0..4 {
        d[i] = s[ORDER[i]].parse()?;
        if d[i].is_zero() {
            return Err("zero cache".into());
        }
    }
    Ok(d)
}

fn forecast(
    f: &[String],
    depth: u32,
    quarter: u32,
    contract: Digest32,
    snap: Digest32,
    control: &WorkControlV1,
    used: &mut u64,
) -> Result<[f64; 5]> {
    if depth >= 2 || f[1].parse::<Digest32>()? != snap {
        return Err("wrong forecast state".into());
    }
    let data = Digest32::of_parts(&[contract.as_array(), snap.as_array(), f.join(" ").as_bytes()]);
    let pay = f[2..]
        .iter()
        .map(|s| s.parse::<f64>())
        .collect::<std::result::Result<Vec<_>, _>>()?;
    if pay.len() != 9 || pay.iter().any(|v| !(-1.0..=1.0).contains(v)) {
        return Err("invalid payoff vector".into());
    }
    let state = StableId::new(&format!("s-{snap}"))?;
    let mut actions = vec![];
    let mut samples = vec![];
    let mut outcomes = vec![];
    for a in ORDER {
        let id = StableId::new(&format!("head-{a}"))?;
        actions.push(id.clone());
        let fee = (PRICE[a] + if depth == 0 { 8 } else { 0 }) * quarter;
        for sign in 0..2 {
            let pos = 2 * a + sign;
            let tail = StableId::new(&format!("atom-{pos}"))?;
            outcomes.push((tail.clone(), pay[1 + pos]));
            samples.push(WorldModelSampleV1 {
                sample_id: StableId::new(&format!("sample-{pos}"))?,
                state_id: state.clone(),
                action_id: id.clone(),
                next_state_id: tail,
                outcome: FixedQ32::from_raw(-i64::from(fee) * (1_i64 << 22)),
                evidence_digest: Digest32::of_parts(&[data.as_array(), &[pos as u8]]),
            });
        }
    }
    control.checkpoint(*used + 24)?;
    let model = fit_joint_transition_model(StableId::new("forecast")?, data, samples)?;
    let target =
        FrozenJointEntropicTargetV1::new(StableId::new("predicted")?, contract, 1., outcomes)?;
    let estimates =
        evaluate_joint_action_table_controlled_v1(&model, &state, &actions, &target, control)?;
    if estimates.authority() != AuthorityPosture::DENY_ALL {
        return Err("authority".into());
    }
    *used += estimates.structural_work_units();
    control.checkpoint(*used)?;
    let mut q = [pay[0] - f64::from(quarter) / 1024.; 5];
    for i in 0..4 {
        q[i + 1] = estimates.estimates()[i].value_f64
    }
    Ok(q)
}

fn main() -> Result<()> {
    let mut input = io::stdin().lock();
    let start = packet(&mut input, "OPEN", 8)?;
    let sid: u64 = start[1].parse()?;
    let quarter: u32 = start[2].parse()?;
    let spec = start[3].parse::<Digest32>()?;
    if spec.is_zero() || !matches!(quarter, 0 | 1 | 2 | 4 | 8) {
        return Err("contract".into());
    }
    let mut plan = vec![];
    let adaptive = start[4] == "A";
    if !adaptive && start[4] != "E" {
        for c in start[4].bytes() {
            if !(b'0'..=b'3').contains(&c) || plan.len() >= 2 {
                return Err("plan".into());
            }
            plan.push(MODES[ORDER[(c - b'0') as usize]]);
        }
    }
    let contract = Digest32::of_bytes(start.join(" ").as_bytes());
    let mut owner = SessionV1::new(ConfigV1 {
        session_id: sid,
        q_index: 0,
        q_digest: contract,
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: digests(&start[5..])?,
        policy: if adaptive {
            PolicyV1::Adaptive
        } else {
            PolicyV1::Committed(plan)
        },
    })?;
    let (control, _cancel) = WorkControlV1::new(30_000, 48)?;
    let mut used = 0;
    let mut spent = 32u32;
    for depth in 0..=2u32 {
        let state = owner.snapshot();
        if state.phase != PhaseV1::Ready
            || u32::from(state.total_refinements()) != depth
            || state.remaining_macs != 347_648 - 8704 * u64::from(depth)
        {
            return Err("state".into());
        }
        let snap = state.joint_digest();
        let q = if adaptive && depth < 2 {
            println!("ASK {sid} {} {snap}", state.version);
            io::stdout().flush()?;
            let f = packet(&mut input, "FORECAST", 10)?;
            forecast(&f, depth, quarter, contract, snap, &control, &mut used)?
        } else {
            [0.; 5]
        };
        let table: [ActionValueV1; 5] = std::array::from_fn(|k| ActionValueV1 {
            action: if k == 0 {
                ActionV1::Emit
            } else {
                ActionV1::Refine(MODES[k - 1])
            },
            value: q[k],
            cost_macs: if k == 0 { 330_240 } else { 8704 },
        });
        control.checkpoint(used)?;
        let act = owner.choose(sid, state.version, snap, &table)?;
        let pending = owner.snapshot();
        let key = pending.joint_digest();
        let index = match act.action {
            ActionV1::Emit => 4,
            ActionV1::Refine(m) => ORDER[m as usize],
        };
        println!(
            "DO {sid} {} {key} {index} {:.17} {used}",
            pending.version, act.value
        );
        io::stdout().flush()?;
        let ack = packet(&mut input, "ACK", 8)?;
        if ack[1].parse::<u64>()? != sid
            || ack[2].parse::<u64>()? != pending.version
            || ack[3].parse::<Digest32>()? != key
            || ack[4].parse::<usize>()? != index
        {
            return Err("unbound confirmation".into());
        }
        let hashes = digests(&ack[5..])?;
        control.checkpoint(used)?;
        match act.action {
            ActionV1::Emit => {
                if hashes != pending.latent_digests {
                    return Err("emission mismatch".into());
                }
                owner.confirm_emission(sid, pending.version, key, hashes)?;
                if depth < 2 {
                    spent += 1
                }
                let end = owner.snapshot();
                if end.phase != PhaseV1::Sealed
                    || owner.output_digests() != Some(hashes)
                    || end.remaining_macs != 8704 * u64::from(2 - depth)
                {
                    return Err("seal".into());
                }
                println!(
                    "DONE {sid} {} {} {spent} {used}",
                    end.version, end.remaining_macs
                );
                return Ok(());
            }
            ActionV1::Refine(m) => {
                spent += PRICE[index] + if depth == 0 { 8 } else { 0 };
                owner.confirm_refinement(sid, pending.version, m, hashes)?;
            }
        }
    }
    Err("missing delivery".into())
}
