#[path = "../../shared/wire.rs"]
mod wire;
use std::collections::BTreeSet;
use codex_hepta_agentd::{
    JointPortfolioContextV1, joint_portfolio_action_id_v1, joint_portfolio_state_id_v1,
};
use codex_hepta_ndu::{
    ModalityPortfolioActionV1 as Action, ModalityPortfolioConfigV1 as Config,
    ModalityPortfolioPhaseV1 as Phase, ModalityPortfolioPolicyV1 as Policy,
    ModalityPortfolioSessionV1 as Session, ModalityPortfolioSnapshotV1 as Snapshot,
    PortfolioModalityV1 as Modality,
};
use wire::{Reader, Result, ensure};

fn modality(name: &str) -> Result<Modality> {
    match name {
        "Text" => Ok(Modality::Text), "Audio" => Ok(Modality::Audio),
        "Image" => Ok(Modality::Image), "Video" => Ok(Modality::Video),
        _ => Err("UNKNOWN_MODALITY".into()),
    }
}
fn run() -> Result<()> {
    let mut input = Reader::stdin("HEPTA_NATIVE_STATE_ID_READBACK_V1")?;
    let case = input.id()?;
    let producer = input.digest()?;
    let graph = input.digest()?;
    input.expect("CONFIG")?;
    let mut config = Config {
        session_id: input.number()?, q_index: input.number()?, q_digest: input.digest()?,
        budget_macs: input.number()?, init_macs: input.number()?, max_refinements: input.number()?,
        decoder_macs: input.u64s4()?, refine_macs: input.u64s4()?,
        latent_digests: input.digests4()?, policy: Policy::Adaptive,
    };
    input.expect("POLICY")?;
    let kind = input.take()?;
    let plan_count: usize = input.number()?;
    ensure(plan_count <= 2, "PLAN_LIMIT")?;
    let mut plan = Vec::new();
    for _ in 0..plan_count { plan.push(modality(&input.take()?)?); }
    config.policy = match kind.as_str() {
        "Adaptive" if plan.is_empty() => Policy::Adaptive,
        "Clean" if plan.is_empty() => Policy::Clean,
        "Committed" => Policy::Committed(plan),
        _ => return Err("POLICY_SHAPE".into()),
    };
    input.expect("CONTEXT")?;
    let context = JointPortfolioContextV1 {
        objective_digest: input.digest()?, body_generation_digest: input.digest()?,
        reward_contract_digest: input.digest()?,
    };
    input.expect("ROOT")?;
    let expected_root = input.id()?;
    input.expect("STATES")?;
    let count: usize = input.number()?;
    ensure((1..=128).contains(&count), "STATE_LIMIT")?;
    let mut snapshots = Vec::with_capacity(count);
    for _ in 0..count {
        input.expect("STATE")?;
        let expected = input.id()?;
        let state = Snapshot {
            session_id: input.number()?, version: input.number()?, remaining_macs: input.number()?,
            counts: input.u16s4()?, latent_digests: input.digests4()?, phase: Phase::Ready,
        };
        snapshots.push((expected, state));
    }
    input.end()?;
    println!("BIND\t{case}\t{producer}\t{graph}");
    let owner = Session::new(config.clone())?;
    let root = joint_portfolio_state_id_v1(&config, owner.snapshot(), context)?;
    println!("ROOT\t{root}");
    ensure(root == expected_root, "NATIVE_INITIAL_STATE_ID_MISMATCH")?;
    let mut unique = BTreeSet::new();
    for (expected, state) in snapshots {
        let actual = joint_portfolio_state_id_v1(&config, state, context)?;
        println!("STATE\t{expected}\t{actual}");
        ensure(actual == expected && unique.insert(actual), "NATIVE_STATE_ID_OR_DUPLICATE_MISMATCH")?;
    }
    ensure(unique.contains(&root), "INITIAL_STATE_NOT_LISTED")?;
    for (action, expected) in [
        (Action::Emit, "mp1.emit"),
        (Action::Refine(Modality::Text), "mp1.refine-text"),
        (Action::Refine(Modality::Audio), "mp1.refine-audio"),
        (Action::Refine(Modality::Image), "mp1.refine-image"),
        (Action::Refine(Modality::Video), "mp1.refine-video"),
    ] {
        let actual = joint_portfolio_action_id_v1(action)?;
        println!("ACTION\t{actual}");
        ensure(actual.as_str() == expected, "NATIVE_ACTION_ID_MISMATCH")?;
    }
    println!("DONE\t{count}");
    Ok(())
}
fn main() { wire::main_result(run()); }
