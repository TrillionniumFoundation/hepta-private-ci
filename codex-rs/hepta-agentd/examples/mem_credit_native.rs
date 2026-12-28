//! Linux x86-64 research harness for three frozen HIA ABIs and the real CJ04 owner.
//! Reuses signed fixture publications. No production keys, effects or adoption.
use std::cell::Cell;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_infer_worker_host::MemDirectParameterV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemCreditCandidateV1;
use codex_hepta_neuron::CellMemCreditClockV1;
use codex_hepta_neuron::CellMemCreditOutcomeV1;
use codex_hepta_neuron::CellMemCreditParameterSourceV1;
use codex_hepta_neuron::CellMemCreditWindowV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;

#[path = "../tests/sequence_parameters/artifacts.rs"]
mod artifacts;
#[path = "../tests/mem_direct_parameters/fixture.rs"]
mod fixture;
#[path = "mem_credit_native/owner.rs"]
mod owner;
#[path = "mem_credit_native/ports.rs"]
mod ports;
#[path = "mem_credit_native/series.rs"]
mod series;

use fixture::Fixture;
use owner::Clock;
use owner::Outcome;
use owner::Owner;
use owner::operation;
use owner::read;
use ports::Port;

const Q: i64 = 1 << 24;
const CELL: &str = "direct-parameter-fixture";

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identifier")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn generation(value: u64) -> Generation {
    Generation::new(value).expect("fixture generation")
}

fn live(o: &mut Owner, port: Port<'_>) -> anyhow::Result<()> {
    let start = Clock.now_micros().expect("uptime");
    let w =
        CellMemCreditWindowV1::new(Clock.epoch(), start, start + 60_000_000).expect("fixed window");
    let first = Fixture::new(Fixture::head(0))?;
    let last = Fixture::new(Fixture::head(Q))?;
    let mut a = MemDirectParameterV1::bind(first.loaded()?).expect("signed A");
    let mut b = MemDirectParameterV1::bind(last.loaded()?).expect("signed B");
    for (fixture, bound) in [(&first, &a), (&last, &b)] {
        assert_eq!(fixture.head_bytes, bound.parameters().head_bytes());
        assert_eq!(
            fixture.bundle.bundle_digest,
            bound.parameters().bundle_digest()
        );
    }
    assert_ne!(a.parameters().identity(), b.parameters().identity());
    let (mut quarter, mut trace, mut mem) = (port, port, port);
    let wa = o
        .write(
            operation("write-a", 1, w),
            &mut a,
            &mut quarter,
            &mut trace,
            &mut mem,
        )
        .expect("write A");
    assert_eq!(port.index.get(), 8);
    let wb = o
        .write(
            operation("write-b", 2, w),
            &mut b,
            &mut quarter,
            &mut trace,
            &mut mem,
        )
        .expect("write B");
    assert_eq!(port.index.get(), 15);
    let ra = o.read(read("first", 0, w), &mut mem).expect("first");
    let rb = o.read(read("latest", 1, w), &mut mem).expect("latest");
    assert_eq!(ra.origin(), wa.origin());
    assert_eq!(rb.origin(), wb.origin());
    assert_eq!((ra.value_q24(), rb.value_q24()), (0, (Q / 4) as i32));
    assert_eq!(port.index.get(), 19);

    // Make both live parameter bindings stale before delivering either label.
    first.published.advance_current()?;
    last.published.advance_current()?;
    for parent in [&mut a, &mut b] {
        assert_eq!(
            parent.require_current(),
            Err(CellExecutionError::ModelBindingMismatch)
        );
    }
    // Reverse feedback order. The source and target are fixed fixtures.
    for (receipt, parent, target) in [(rb, &b, 0), (ra, &a, (Q / 4) as i32)] {
        let at = Clock.now_micros().expect("feedback time");
        let mut y = Outcome(
            CellMemCreditOutcomeV1::new(
                receipt.use_id().clone(),
                id("squared-loss"),
                digest("fixture-feedback"),
                at,
                target,
            )
            .expect("feedback"),
        );
        let accepted = o.settle(&mut y, w, &mut trace).expect("settlement");
        assert_eq!(accepted.parameters(), parent.parameters());
        assert_eq!(accepted.use_material(), receipt.as_ref());
        assert_eq!(
            o.settle(&mut y, w, &mut trace).expect("live replay"),
            accepted
        );
    }
    assert_eq!(port.index.get(), 21);
    assert_eq!(
        o.write(
            operation("write-a", 1, w),
            &mut a,
            &mut quarter,
            &mut trace,
            &mut mem
        )
        .expect("duplicate write"),
        wa
    );
    Ok(())
}

fn check_record(record: &CellMemCreditCandidateV1, expected: i64, credit: i64) -> Value {
    assert_eq!(i64::from(record.parameters().bias_q24()), expected);
    assert_eq!(record.credit_q24(), credit);
    assert_eq!(record.accepted_cumulative_credit_q24(), i128::from(credit));
    assert_eq!(record.accepted_keys(), &[record.consumption_key()]);
    assert!(record.expired_keys().is_empty());
    assert!(!record.authority().grants_any());
    let mut original: Value =
        serde_json::from_slice(record.parameters().head_bytes()).expect("original head");
    original["bias_q24"] = json!(expected - credit);
    let returned: Value =
        serde_json::from_slice(record.candidate_head_bytes()).expect("complete candidate");
    assert_eq!(returned, original);
    json!({
        "parent": record.parameters().identity().to_string(),
        "origin": record.use_material().origin().identity().to_string(),
        "consumption_key": record.consumption_key().to_string(),
        "parent_bias":expected, "credit":credit, "target":record.outcome().target_q24(),
        "read": record.use_material().value_q24(),
        "candidate_bias":returned["bias_q24"],
        "candidate_digest":Digest32::of_bytes(record.candidate_head_bytes()).to_string()
    })
}

fn verify(o: &mut Owner, mut port: Port<'_>) -> Value {
    let mut rows = vec![];
    let before = o.usage().expect("usage");
    for (name, slot, expected, credit) in [("first", 0, 0, -Q / 8), ("latest", 1, Q, Q / 8)] {
        let r = o
            .historical_credit(&id(name))
            .expect("read journal")
            .expect("settled use");
        let window = r.settlement_window();
        let mut y = Outcome(r.outcome().clone());
        assert_eq!(o.settle(&mut y, window, &mut port).expect("duplicate"), r);
        let mut changed = Outcome(
            CellMemCreditOutcomeV1::new(
                id(name),
                id("squared-loss"),
                digest("fixture-feedback"),
                y.0.observed_at_micros(),
                1,
            )
            .expect("conflicting fixture"),
        );
        assert!(matches!(
            o.settle(&mut changed, window, &mut port),
            Err(CellExecutionError::OperationConflict)
        ));
        assert_eq!(
            o.consumed_credits(r.parameters().identity())
                .expect("parent data")
                .count(),
            1
        );
        assert_eq!(r.use_material().request(), &read(name, slot, window));
        rows.push(check_record(&r, expected, credit));
    }
    assert_ne!(rows[0]["parent"], rows[1]["parent"]);
    assert_ne!(rows[0]["origin"], rows[1]["origin"]);
    assert!(!o.has_pending().expect("pending"));
    let usage = o.usage().expect("usage");
    assert_eq!(usage, before);
    assert_eq!(
        (
            usage.native_call_lower_bound(),
            usage.native_call_upper_bound(),
            usage.unresolved_call_upper_bound()
        ),
        (21, 21, 0)
    );
    json!({"parents":rows, "calls":usage.native_call_lower_bound(),"unresolved":usage.unresolved_call_upper_bound(),
        "journal_bytes":usage.journal_bytes(), "material_bytes":usage.material_bytes(),
        "transport_ns":usage.returned_transport_wall_nanos(), "adoption":false})
}

fn main() -> anyhow::Result<()> {
    let args: Vec<_> = std::env::args_os().collect();
    assert_eq!(
        args.len(),
        5,
        "live|cold|series|reopen RUN_DIR BRIDGE LIB_DIR"
    );
    let root = Path::new(&args[2]);
    let calls = root.join("calls");
    let index = Cell::new(0);
    let port = Port {
        bridge: Path::new(&args[3]),
        libraries: Path::new(&args[4]),
        calls: &calls,
        index: &index,
    };
    let dual = args[1] == "live" || args[1] == "cold";
    let running = args[1] == "live" || args[1] == "series";
    if running {
        std::fs::create_dir(root).expect("fresh run");
        std::fs::create_dir(&calls).expect("call custody");
        std::fs::create_dir(root.join("materials")).expect("sidecar");
    } else {
        assert!((args[1] == "cold" || args[1] == "reopen") && root.join("credit").is_file());
        assert!(!port.bridge.exists() && !port.libraries.exists());
    }
    if !dual {
        let report = series::run(root, port, running)?;
        println!("{report}");
        return Ok(());
    }
    let mut o = owner::open(root, 21);
    if args[1] == "live" {
        live(&mut o, port)?;
    }
    let report = verify(&mut o, port);
    assert_eq!(index.get(), if args[1] == "live" { 21 } else { 0 });
    println!("{report}");
    Ok(())
}
