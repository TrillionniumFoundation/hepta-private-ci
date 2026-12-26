//! Fixed two-parent episode. Every numerical transition uses the actual ports.
use super::Q;
use super::Result;
use super::checked;
use super::digest;
use super::evidence;
use super::files;
use super::files::Clock;
use super::files::Config;
use super::id;
use super::outcome::Outcome;
use super::owner_setup::Owner;
use super::owner_setup::Store;
use super::parameters::Chain;
use super::ports::Ports;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use serde_json::Value;
use serde_json::json;
use std::path::Path;

fn owner(value: &mut Option<Owner>) -> Result<&mut Owner> {
    value
        .as_mut()
        .ok_or_else(|| "original owner is not open".into())
}
fn calls(ports: &Ports) -> (u32, u32) {
    ports.shared.borrow().counts()
}
fn expect_calls(ports: &Ports, n: u32) -> Result<()> {
    if calls(ports) != (n, n) {
        return Err("actual complete call prefix differs".into());
    }
    Ok(())
}
fn marker(
    root: &Path,
    name: &str,
    clock: &Clock,
    ports: &Ports,
    held: &mut Option<Owner>,
) -> Result<()> {
    files::save_json(
        &root.join(format!("{name}.json")),
        &json!({
        "observed_monotonic_ns":files::monotonic_ns()?,
        "original_window":evidence::window(clock.window()?),
        "host_call_counts":calls(ports),"owner_usage":evidence::usage(owner(held)?)?}),
    )
}
fn cold(
    root: &Path,
    label: &str,
    store: &Store,
    held: &mut Option<Owner>,
    ports: &Ports,
) -> Result<()> {
    let counts = calls(ports);
    let before_snapshot = checked(owner(held)?.snapshot())?;
    let before_usage = checked(owner(held)?.usage())?;
    let before = evidence::tree(&store.root)?;
    evidence::save_tree(&root.join(format!("{label}-original")), &before)?;
    drop(held.take());
    *held = Some(store.open()?);
    let after = evidence::tree(&store.root)?;
    if before != after
        || checked(owner(held)?.snapshot())? != before_snapshot
        || checked(owner(held)?.usage())? != before_usage
        || calls(ports) != counts
    {
        return Err("cold replay changed original bytes/state/cost or dispatched".into());
    }
    files::save_json(
        &root.join(format!("{label}.json")),
        &json!({
        "native_before":counts,"native_after":calls(ports),"new_native_calls":0,
        "complete_tree_bytes_equal":true,"after_originals":evidence::tree_identity(&after),
        "snapshot":evidence::snapshot(&before_snapshot)?,"usage":evidence::usage(owner(held)?)?}),
    )
}
pub fn run(
    root: &Path,
    config: &Config,
    clock: &Clock,
    store: &Store,
    held: &mut Option<Owner>,
    ports: &mut Ports,
) -> Result<Value> {
    let window = clock.window()?;
    let mut chain = Chain::new(&root.join("parameters"))?;
    let mut a = chain.publish(1, Q / 2)?;
    let a_parent = a.parameters().identity();
    let op_a = checked(CellMemCreditOperationV1::new(id("write-a"), 1, window))?;
    marker(root, "01-write-a-BEGIN", clock, ports, held)?;
    let wa = checked(owner(held)?.write(
        op_a.clone(),
        &mut a,
        &mut ports.quarter,
        &mut ports.trace,
        &mut ports.memory,
    ))?;
    evidence::write_result(&root.join("write-a"), &wa)?;
    expect_calls(ports, 8)?;
    if wa.origin().value_q24() != Q as i32 / 8
        || wa.origin().parameters() != a.parameters()
        || wa.receipt().native_calls != 5
        || wa.origin().advance().state_after().eligibility_q24() != [Q / 4, 0, 0, 0, 0, 0, 0, 0]
    {
        return Err("actual A publication/forward/trace/MEM mismatch".into());
    }
    marker(root, "01-write-a-END", clock, ports, held)?;
    let mut b = chain.publish(2, -Q / 2)?;
    let b_parent = b.parameters().identity();
    if a_parent == b_parent || chain.original_record_count()? != 2 {
        return Err("two distinct original sequential parents".into());
    }
    let op_b = checked(CellMemCreditOperationV1::new(id("write-b"), 2, window))?;
    marker(root, "02-write-b-BEGIN", clock, ports, held)?;
    let wb = checked(owner(held)?.write(
        op_b.clone(),
        &mut b,
        &mut ports.quarter,
        &mut ports.trace,
        &mut ports.memory,
    ))?;
    evidence::write_result(&root.join("write-b"), &wb)?;
    expect_calls(ports, 15)?;
    if wb.origin().value_q24() != -(Q as i32 / 8)
        || wb.origin().parameters() != b.parameters()
        || wb.receipt().native_calls != 4
        || wb.origin().advance().state_after().eligibility_q24() != [Q / 4, 0, 0, 0, 0, 0, 0, 0]
    {
        return Err("actual B publication/forward/trace/MEM mismatch".into());
    }
    marker(root, "02-write-b-END", clock, ports, held)?;
    let outcome_source = files::field(&config.value["outcomes"], "sha256")?.parse()?;
    let request = |name: &str, sequence: u64, slot: usize| -> Result<CellMemCreditReadRequestV1> {
        checked(CellMemCreditReadRequestV1::new(
            checked(CellMemCreditOperationV1::new(id(name), sequence, window))?,
            slot,
            id(name),
            digest("literal-credit-consumer"),
            digest("two-parent-vertical-context"),
            id("squared-loss"),
            outcome_source,
        ))
    };
    let read_a = request("read-first-a", 3, 0)?;
    marker(root, "03-read-first-BEGIN", clock, ports, held)?;
    let ra = checked(owner(held)?.read(read_a.clone(), &mut ports.memory))?;
    evidence::read_result(&root.join("read-first-a"), &ra)?;
    expect_calls(ports, 17)?;
    if ra.origin() != wa.origin()
        || ra.value_q24() != Q as i32 / 8
        || ra.receipt().native_calls != 2
        || !ra.captured_within_original_window()
    {
        return Err("first slot lost actual A origin".into());
    }
    marker(root, "03-read-first-END", clock, ports, held)?;
    let read_b = request("read-latest-b", 4, 1)?;
    marker(root, "04-read-latest-BEGIN", clock, ports, held)?;
    let rb = checked(owner(held)?.read(read_b.clone(), &mut ports.memory))?;
    evidence::read_result(&root.join("read-latest-b"), &rb)?;
    expect_calls(ports, 19)?;
    if rb.origin() != wb.origin()
        || rb.value_q24() != -(Q as i32 / 8)
        || rb.receipt().native_calls != 2
        || !rb.captured_within_original_window()
    {
        return Err("latest slot lost actual B origin".into());
    }
    marker(root, "04-read-latest-END", clock, ports, held)?;
    let mut oa = Outcome::bind(config, &ra, clock)?;
    let mut ob = Outcome::bind(config, &rb, clock)?;
    let current = chain.current_head()?;
    let parameter_bytes = evidence::tree(&root.join("parameters"))?;
    evidence::save_tree(&root.join("parameters-before-credit"), &parameter_bytes)?;
    cold(root, "cold-before-credit", store, held, ports)?;
    marker(root, "05-credit-a-BEGIN", clock, ports, held)?;
    let ca = checked(owner(held)?.settle(&mut oa, window, &mut ports.trace))?;
    evidence::candidate(&root.join("credit-a"), &ca)?;
    expect_calls(ports, 20)?;
    check_candidate(
        &root.join("credit-a/CANDIDATE_HEAD.raw"),
        &ca,
        a_parent,
        15 * Q / 32,
        Q / 16,
    )?;
    marker(root, "05-credit-a-END", clock, ports, held)?;
    marker(root, "06-credit-b-BEGIN", clock, ports, held)?;
    let cb = checked(owner(held)?.settle(&mut ob, window, &mut ports.trace))?;
    evidence::candidate(&root.join("credit-b"), &cb)?;
    expect_calls(ports, 21)?;
    check_candidate(
        &root.join("credit-b/CANDIDATE_HEAD.raw"),
        &cb,
        b_parent,
        -29 * Q / 64,
        -3 * Q / 32,
    )?;
    marker(root, "06-credit-b-END", clock, ports, held)?;
    cold(root, "cold-after-credit", store, held, ports)?;
    let before = evidence::tree(&store.root)?;
    let before_usage = checked(owner(held)?.usage())?;
    let before_snapshot = checked(owner(held)?.snapshot())?;
    clock.check()?;
    let da = checked(owner(held)?.write(
        op_a,
        &mut a,
        &mut ports.quarter,
        &mut ports.trace,
        &mut ports.memory,
    ))?;
    let db = checked(owner(held)?.write(
        op_b,
        &mut b,
        &mut ports.quarter,
        &mut ports.trace,
        &mut ports.memory,
    ))?;
    let dra = checked(owner(held)?.read(read_a, &mut ports.memory))?;
    let drb = checked(owner(held)?.read(read_b, &mut ports.memory))?;
    let dca = checked(owner(held)?.settle(&mut oa, window, &mut ports.trace))?;
    let dcb = checked(owner(held)?.settle(&mut ob, window, &mut ports.trace))?;
    if da != wa
        || db != wb
        || dra != ra
        || drb != rb
        || dca != ca
        || dcb != cb
        || evidence::tree(&store.root)? != before
        || checked(owner(held)?.usage())? != before_usage
        || checked(owner(held)?.snapshot())? != before_snapshot
    {
        return Err("exact cold duplicates changed original material/state/cost".into());
    }
    expect_calls(ports, 21)?;
    if chain.current_head()? != current
        || chain.original_record_count()? != 2
        || evidence::tree(&root.join("parameters"))? != parameter_bytes
    {
        return Err("numerical candidate changed original parameter publication".into());
    }
    for parent in [a_parent, b_parent] {
        let c = checked(owner(held)?.consumption_counts(parent))?;
        if (c.accepted(), c.expired(), c.abandoned(), c.open()) != (1, 0, 0, 0)
            || checked(owner(held)?.consumed_credits(parent))?.count() != 1
        {
            return Err("exact unique use consumption count".into());
        }
    }
    clock.check()?;
    Ok(json!({"status":"PASS","actual_call_counts":calls(ports),
        "expected_kind_counts":{"quarter":2,"trace":6,"memory":13},
        "owner_usage":evidence::usage(owner(held)?)?,
        "snapshot":evidence::snapshot(&checked(owner(held)?.snapshot())?)?,
        "original_parameter_records":2,"original_parameter_head":current.to_string(),
        "parameter_frontier_unchanged":true,"duplicates":6,
        "cold_reopens":2,"cold_and_duplicate_new_native_calls":0,
        "a_parent":a_parent.to_string(),"b_parent":b_parent.to_string(),
        "candidate_adoptions":0,"independent_task_benefit_evaluation":false}))
}
fn check_candidate(
    candidate_path: &Path,
    c: &CellMemCreditCandidateV1,
    parent: codex_hepta_types::Digest32,
    bias: i64,
    credit: i64,
) -> Result<()> {
    if c.parameters().identity() != parent
        || c.credit_q24() != credit
        || c.cumulative_credit_q24() != i128::from(credit)
        || c.accepted_cumulative_credit_q24() != i128::from(credit)
        || c.consumed_unique_use_count() != 1
        || c.accepted_unique_use_count() != 1
        || c.expired_unique_use_count() != 0
        || c.abandoned_at_capture_count() != 0
        || !c.captured_within_settlement_window()
        || c.authority() != AuthorityPosture::DENY_ALL
        || c.trace_receipt().state_after() != c.use_material().origin().advance().state_after()
        || c.trace_receipt().credits_q24()[1..] != [0; 7]
    {
        return Err("actual native credit/closed unique use/parent candidate".into());
    }
    let mut expected: Value = serde_json::from_slice(c.parameters().head_bytes())?;
    expected["bias_q24"] = json!(bias);
    let actual: Value = serde_json::from_slice(c.candidate_head_bytes())?;
    if actual != expected {
        return Err("real candidate codec changed another decoded field".into());
    }
    checked(codex_hepta_infer_worker_host::LoadedSequenceHeadV1::load(
        std::fs::File::open(candidate_path)?,
        codex_hepta_types::Digest32::of_bytes(c.candidate_head_bytes()),
    ))?;
    Ok(())
}
