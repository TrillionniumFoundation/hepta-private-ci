//! Separate Linux processes, one same-boot private CJ04 qualification owner.
//! Reuses signed fixture publications. No production keys, effects or adoption.
use std::cell::Cell;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_infer_worker_host::MemDirectLossInputV1;
use codex_hepta_infer_worker_host::MemDirectParameterV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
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

const LIB: &str = "b8dd14e5190c007c8235befba933ff9f8c1b161a9b960765700751b4eaffdd83";
const NAMES: [&str; 2] = ["first", "latest"];
const TARGETS: [i32; 2] = [(Q / 4) as i32, 0];

fn now() -> u64 {
    Clock.now_micros().expect("same boot")
}
fn window(start: u64, len: u64) -> CellMemCreditWindowV1 {
    CellMemCreditWindowV1::new(Clock.epoch(), start, start + len).expect("window")
}

fn publish(o: &mut Owner, port: Port<'_>, slot: usize) -> Value {
    let bias = [0, Q][slot];
    let fixture = Fixture::new(Fixture::head(bias));
    let mut params = MemDirectParameterV1::bind(fixture.loaded()).expect("binding");
    assert_eq!(params.parameters().head_bytes(), fixture.head_bytes);
    let op = operation(
        ["write-a", "write-b"][slot],
        1 + slot as u64,
        window(now(), 60_000_000),
    );
    let mut forward = port;
    let mut trace = port;
    let mut mem = port;
    let r = o
        .write(op, &mut params, &mut forward, &mut trace, &mut mem)
        .expect("write");
    let parent = r.origin().parameters();
    assert_eq!(parent, params.parameters());
    assert_eq!(i64::from(r.origin().value_q24()), bias / 4);
    json!({"parent":parent.identity().to_string(),"head":Digest32::of_bytes(parent.head_bytes()).to_string(),
        "origin":r.origin().identity().to_string(),"bias":bias})
}

fn observe(o: &mut Owner, mut port: Port<'_>, w: CellMemCreditWindowV1) -> Value {
    let mut uses = Vec::new();
    for (i, name) in NAMES.iter().enumerate() {
        let r = o.read(read(name, i, w), &mut port).expect("original use");
        let origin = r.origin();
        assert!(r.captured_within_original_window());
        assert_eq!(i64::from(r.value_q24()), [0, Q / 4][i]);
        assert_eq!(r.value_q24(), origin.value_q24());
        assert_eq!(
            o.release_origin(origin.identity()),
            Err(CellExecutionError::InferencePending)
        );
        let counts = o
            .consumption_counts(origin.parameters().identity())
            .expect("counts");
        assert_eq!((counts.open(), counts.accepted()), (1, 0));
        uses.push(json!({"parent":origin.parameters().identity().to_string(),"origin":origin.identity().to_string(),
            "observed":r.observed_at_micros(),"value":r.value_q24(),"head":Digest32::of_bytes(origin.parameters().head_bytes()).to_string()}));
    }
    json!({"uses":uses})
}

fn settle(o: &mut Owner, mut port: Port<'_>, slot: usize, w: CellMemCreditWindowV1) -> Value {
    // Deliver an independent delayed test outcome only after the old READ has ended.
    assert!(now() > w.deadline_micros());
    let name = NAMES[slot];
    assert!(matches!(
        o.read(read(name, slot, w), &mut port),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    let seen = now();
    let mut label = Outcome(
        CellMemCreditOutcomeV1::new(
            id(name),
            id("squared-loss"),
            digest("fixture-feedback"),
            seen,
            TARGETS[slot],
        )
        .expect("fixture outcome"),
    );
    let accepted = o
        .settle(&mut label, window(seen, 60_000_000), &mut port)
        .expect("delayed settlement");
    assert!(accepted.captured_within_settlement_window());
    assert_eq!(accepted.use_material().request(), &read(name, slot, w));
    assert_eq!(accepted.outcome().observed_at_micros(), seen);
    assert_eq!(accepted.accepted_keys(), &[accepted.consumption_key()]);
    assert!(!accepted.authority().grants_any());
    json!({"parent":accepted.parameters().identity().to_string(),"origin":accepted.use_material().origin().identity().to_string(),
          "target":TARGETS[slot],"outcome_time":seen,"key":accepted.consumption_key().to_string(),"credit":accepted.credit_q24()})
}

fn inspect(o: &mut Owner, mut port: Port<'_>, w: CellMemCreditWindowV1) -> Value {
    let mut rows = Vec::new();
    for (i, name) in NAMES.iter().enumerate() {
        let r = o
            .historical_credit(&id(name))
            .expect("healthy")
            .expect("historical credit");
        assert_eq!(r.use_material().request(), &read(name, i, w));
        assert_eq!(r.outcome().target_q24(), TARGETS[i]);
        assert!(r.outcome().observed_at_micros() > w.deadline_micros());
        let parent = r.parameters();
        let count = o.consumption_counts(parent.identity()).expect("counts");
        assert_eq!(
            (
                count.open(),
                count.accepted(),
                count.abandoned(),
                count.expired()
            ),
            (0, 1, 0, 0)
        );
        assert_eq!(
            o.release_origin(r.use_material().origin().identity()),
            Err(CellExecutionError::InferencePending)
        );
        let mut old = Outcome(r.outcome().clone());
        assert_eq!(
            o.settle(&mut old, r.settlement_window(), &mut port)
                .expect("duplicate credit"),
            r
        );
        let mut changed = Outcome(
            CellMemCreditOutcomeV1::new(
                id(name),
                id("squared-loss"),
                digest("fixture-feedback"),
                old.0.observed_at_micros(),
                1,
            )
            .expect("conflict"),
        );
        assert!(matches!(
            o.settle(&mut changed, r.settlement_window(), &mut port),
            Err(CellExecutionError::OperationConflict)
        ));
        let prefix = o.capture_accepted_prefix(&id(name)).expect("actual credit");
        assert!(!prefix.authority().grants_any());
        let input =
            MemDirectLossInputV1::from_accepted_prefix(prefix, LIB.parse().expect("library"))
                .expect("direct loss");
        o.require_accepted_prefix_current(input.prefix())
            .expect("still current");
        let before = input.before_loss_numerator_q48();
        let after = input.after_loss_numerator_q48();
        let scale = i128::from(Q).pow(2);
        assert_eq!(16 * before, scale);
        assert_eq!(1024 * after, 49 * scale);
        let k = [Q / 8, 7 * Q / 8][i];
        let mut doc: Value = serde_json::from_slice(parent.head_bytes()).expect("parent");
        assert_eq!(doc["bias_q24"].as_i64(), Some([0, Q][i]));
        doc["bias_q24"] = json!(k);
        let proposal: Value = serde_json::from_slice(r.candidate_head_bytes()).expect("candidate");
        assert_eq!(proposal, doc);
        rows.push(json!({"before":before,"after":after,"proposed_bias":k,"key":r.consumption_key().to_string(),
            "parent":parent.identity().to_string(),"origin":r.use_material().origin().identity().to_string(),
            "head":Digest32::of_bytes(parent.head_bytes()).to_string(),"candidate":Digest32::of_bytes(r.candidate_head_bytes()).to_string()}));
    }
    json!({"rows":rows,"adoption":false,"exact_loss_native_calls":0})
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(), 6);
    let phase = &args[1];
    let root = Path::new(&args[2]);
    let calls = root.join("calls");
    let elapsed: u64 = args[5].parse().expect("read timestamp");
    let (base, end) = match phase.as_str() {
        "a" => (0, 8),
        "b" => (8, 15),
        "read" => (15, 19),
        "repeat" => (19, 19),
        "late-b" => (19, 20),
        "late-a" => (20, 21),
        "verify" => (21, 21),
        "cut" => (15, 16),
        "uncertain" => (16, 16),
        _ => panic!("invalid phase"),
    };
    if base == 0 {
        std::fs::create_dir(root).expect("new journal");
        std::fs::create_dir(root.join("materials")).expect("new sidecar");
        std::fs::create_dir(&calls).expect("new calls");
    } else {
        assert!(root.join("credit").is_file());
    }
    let index = Cell::new(base);
    let mut port = Port {
        index: &index,
        bridge: Path::new(&args[3]),
        libraries: Path::new(&args[4]),
        calls: &calls,
    };
    if base == end {
        assert!(!port.bridge.exists() && !port.libraries.exists());
    }
    let mut o = owner::open(root, 21);
    let usage = o.usage().expect("initial accounting");
    assert_eq!(usage.native_call_upper_bound(), base as u64);
    let start = if elapsed == 0 { now() } else { elapsed };
    let w = window(
        start,
        if phase == "cut" || phase == "uncertain" {
            60_000_000
        } else {
            3_000_000
        },
    );
    let data = match phase.as_str() {
        "a" => publish(&mut o, port, 0),
        "b" => publish(&mut o, port, 1),
        "read" | "repeat" => observe(&mut o, port, w),
        "late-b" => settle(&mut o, port, 1, w),
        "late-a" => settle(&mut o, port, 0, w),
        "verify" => inspect(&mut o, port, w),
        "cut" => {
            assert!(o.read(read("first", 0, w), &mut port).is_err());
            json!({"return_missing":true})
        }
        "uncertain" => {
            assert!(o.has_pending().expect("pending"));
            assert!(matches!(
                o.read(read("first", 0, w), &mut port),
                Err(CellExecutionError::InferencePending)
            ));
            assert!(o.historical_credit(&id("first")).expect("lookup").is_none());
            assert!(o.capture_accepted_prefix(&id("first")).is_err());
            json!({"preserved_unknown":true})
        }
        _ => unreachable!(),
    };
    assert_eq!(index.get(), end);
    let u = o.usage().expect("usage");
    if base == end {
        assert_eq!(u, usage);
    }
    let uncertain = phase == "cut" || phase == "uncertain";
    let status = [
        u.native_call_lower_bound(),
        u.native_call_upper_bound(),
        u.unresolved_call_upper_bound(),
    ];
    assert_eq!(
        status,
        if uncertain {
            [15, 16, 1]
        } else {
            [end as u64, end as u64, 0]
        }
    );
    assert_eq!(o.has_pending().expect("status"), uncertain);
    let report = json!({"phase":phase,"start":start,"read_deadline":w.deadline_micros(),
        "calls":end-base,"usage":status,"detail":data,"revision":o.snapshot().expect("snapshot").revision});
    println!("{report}");
}
