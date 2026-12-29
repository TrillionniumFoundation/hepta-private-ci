//! Offline typed Cell journal test. Inputs are two pinned events and compact PFT artifacts.
mod dense;
mod proposal;
mod record;
mod role;
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, CellUpdateModeV1, Digest32, Generation, StableId};
use dense::{Dense, EVENTS, Q, REST, floats};
use record::{Package, RELEASE};
use role::*;
use serde_json::{Value, json};
use std::fs::{self, File};
use std::io::Write;
use std::path::Path;
fn digest(v: &[u8]) -> Digest32 {
    Digest32::of_bytes(v)
}
fn bytes(v: &Value) -> Vec<u8> {
    serde_json::to_vec(v).unwrap()
}
fn from_s(s: &str) -> Digest32 {
    s.parse().unwrap()
}
fn write_new(path: &str, b: &[u8]) {
    let mut f = File::create_new(path).unwrap();
    f.write_all(b).unwrap();
    f.sync_all().unwrap();
    File::open(Path::new(path).parent().unwrap())
        .unwrap()
        .sync_all()
        .unwrap();
}
fn sha(path: &str) -> String {
    digest(&fs::read(path).expect("missing journal input")).to_string()
}
fn physical(b: &[[i64; 2]]) -> Vec<u8> {
    b.iter().flatten().flat_map(|x| x.to_le_bytes()).collect()
}
fn stamp(r: &CellDecisionReceiptV1) -> Value {
    assert_eq!(r.authority, AuthorityPosture::DENY_ALL);
    json!({"semantic":r.semantic_request_digest.to_string(),"operation":r.operation_digest.to_string(),
  "model_output":r.model_output_digest.to_string(),"checkpoint_before":r.checkpoint_before.to_string(),
  "checkpoint":r.checkpoint_after.to_string(),"bundle":r.bundle_digest.to_string(),
  "drive_q24":r.representation.drive_q24,"prediction_q24":r.representation.prediction_q24,"deny_all":true})
}
fn frontier(owner: &Owner, def: &Def) -> Value {
    let s = owner.snapshot(&scope("run1")).unwrap();
    let c = s.checkpoint.as_ref().unwrap();
    let trace = c
        .trace_q61()
        .iter()
        .map(ToString::to_string)
        .collect::<Vec<_>>();
    let n = c.sequence();
    json!({"definition":s.definition_digest.to_string(),"writer_epoch":s.writer_epoch,"revision":s.revision,
  "generation":def.runtime.generation.get(),"bundle":def.bundle_digest.to_string(),"head":def.runtime.head_digest.to_string(),
  "sequence":n,"checkpoint":c.digest().to_string(),"trace_q61":trace,"trace_q24":c.trace_q24().collect::<Vec<_>>(),
  "journal":sha("state/journal"),"witness":sha("state/witness"),"physical":sha(&format!("state/pairs-{n}")),
  "key":sha(&format!("state/key-{n}"))})
}
fn phase(args: &[String]) {
    let pkg = Package::check(&args[1]);
    let cmd = &args[2];
    if cmd == "stage" {
        pkg.stage();
        println!(
            "{}",
            json!({"composition_model":pkg.model.to_string(),"release":RELEASE,"graph":pkg.graph.to_string(),"full":pkg.full.to_string()})
        );
        return;
    }
    assert!(!Path::new("staging").exists());
    let enabled = match args[3].as_str() {
        "frozen" => false,
        "proposal" => true,
        _ => panic!("unknown mode"),
    };
    let mode = if enabled {
        CellUpdateModeV1::OnlineConstrained
    } else {
        CellUpdateModeV1::InferenceOnly
    };
    let new = cmd == "seed";
    assert!(new || cmd == "resume" || cmd == "verify");
    let prior: Value = serde_json::from_reader(std::io::stdin().lock()).unwrap();
    let dense = Dense::load(&pkg);
    let def = definition(&pkg, &dense, mode);
    let mut owner = open(&def, new);
    let encoder = Encoder::default();
    let role = CellRoleEncoderV1(&encoder);
    let t = match cmd.as_str() {
        "seed" => 0,
        "resume" => 1,
        "verify" => 2,
        _ => unreachable!(),
    };
    let mut previous = vec![0_i128; 4];
    let mut key = Vec::new();
    let mut pairs = vec![REST; pkg.layers * pkg.width];
    let mut replay = Value::Null;
    if new {
        assert!(prior.is_null());
    } else {
        let initial = frontier(&owner, &def);
        assert!(
            prior["frontier"] == initial && initial["sequence"] == t,
            "frontier mismatch"
        );
        let c = owner.snapshot(&scope("run1")).unwrap().checkpoint.unwrap();
        previous.copy_from_slice(c.trace_q61());
        let request = task(&def, t - 1);
        let now = request.monotonic_micros;
        let CellStepEntryV1::Replayed(r) =
            enter_cell_step(&def, &owner, &role, request, now).unwrap()
        else {
            panic!("duplicate was not replayed")
        };
        assert!(encoder.0.get() == 0 && stamp(&r) == prior["receipt"]);
        assert_eq!(frontier(&owner, &def), initial);
        replay = stamp(&r);
        key = fs::read(format!("state/key-{t}"))
            .unwrap()
            .chunks_exact(4)
            .map(|b| f32::from_le_bytes(b.try_into().unwrap()))
            .collect();
        assert_eq!(key.len(), pkg.width);
        let old = fs::read(format!("state/pairs-{t}")).unwrap();
        assert_eq!(old.len(), 16 * pairs.len());
        for (x, v) in old.chunks_exact(8).zip(pairs.iter_mut().flatten()) {
            *v = i64::from_le_bytes(x.try_into().unwrap());
            assert!((0..=Q).contains(v));
        }
    }
    let receipt = if t < 2 {
        let mut model = Port {
            dense: &dense,
            pairs,
            key: vec![],
            graph: pkg.graph,
            t,
            calls: 0,
        };
        let input = task(&def, t);
        let now = input.monotonic_micros;
        let prep = prepare_cell_step(&def, &owner, &role, input, now).unwrap();
        let inferred = infer_cell(prep, &mut owner, &mut model, now + 1).unwrap();
        let decision = decide_cell(inferred, now + 2).unwrap();
        let r = commit_cell_step(&mut owner, decision, now + 3).unwrap();
        assert_eq!((encoder.0.get(), model.calls), (1, 1));
        let cp = owner.snapshot(&scope("run1")).unwrap().checkpoint.unwrap();
        assert_eq!(cp.digest(), r.checkpoint_after);
        for i in 0..4 {
            let expected_prediction = previous[i] / (1_i128 << 37);
            assert_eq!(
                r.representation.prediction_q24[i] as i128,
                expected_prediction
            );
            let raw = (r.representation.drive_q24[i] as i128) << 37;
            let next = if t == 0 {
                raw
            } else {
                (previous[i] * (TAU as i128) + raw * (DELTA as i128))
                    / (TAU as i128 + DELTA as i128)
            };
            assert_eq!(cp.trace_q61()[i], next);
        }
        if t == 1 {
            assert!(cp.trace_q61().iter().any(|v| v % (1_i128 << 37) != 0));
        }
        key = model.key;
        write_new(&format!("state/pairs-{}", t + 1), &physical(&model.pairs));
        write_new(&format!("state/key-{}", t + 1), &floats(&key));
        stamp(&r)
    } else {
        replay.clone()
    };
    let before = frontier(&owner, &def);
    let update = proposal::exercise(&def, &owner, &key, &dense.head, cmd, enabled);
    assert_eq!(before, frontier(&owner, &def));
    println!(
        "{}",
        json!({"frontier":before,"receipt":receipt,"replayed":replay,
   "new_model_calls":encoder.0.get(),"update":update,"live_head_unchanged":true})
    );
}
fn main() {
    phase(&std::env::args().collect::<Vec<_>>())
}
