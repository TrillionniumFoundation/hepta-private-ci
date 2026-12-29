//! Offline deterministic replay. Only the independently retained frontier is read on stdin.
//! No caller-supplied decisions, logits, hidden features or state values.
mod dense;
mod guard;
mod record;
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation};
use dense::{Dense, EVENTS, Q, REST, floats};
use guard::Guard;
use record::{Package, RELEASE};
use serde_json::{Value, json};
use std::fs::{self, File, OpenOptions};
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
fn id(v: &Value) -> Digest32 {
    from_s(v.as_str().unwrap())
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
fn scope() -> JournalScope {
    JournalScope {
        scope_digest: digest(b"fixture.native-composition"),
        objective_digest: digest(b"fixture.no_dispatched_objective"),
    }
}
fn config(model: Digest32) -> SparseConfig {
    SparseConfig {
        model_digest: model,
        normalization_digest: digest(b"fixture.PERC_MEM.lag_PRED_MEM.Q24"),
        generation: Generation::new(1).unwrap(),
        width: 8,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 8,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    }
}
fn tick(p: &Value) -> SparseTick {
    let sequence = p["frame"].as_u64().unwrap() + 1;
    SparseTick {
        scope_digest: scope().scope_digest,
        objective_digest: scope().objective_digest,
        ndu_digest: digest(b"fixture.no_ndu"),
        body_digest: id(&p["model"]),
        input_digest: digest(&bytes(p)),
        sequence,
        monotonic_micros: sequence * 1_000_000,
        drive_q24: serde_json::from_value(p["drive_q24"].clone()).unwrap(),
        prediction_q24: serde_json::from_value(p["previous_q24"].clone()).unwrap(),
    }
}

struct State {
    pair: Vec<[i64; 2]>,
    prev: [i64; 8],
}
impl State {
    fn encode(&self, model: Digest32, seq: u64) -> Vec<u8> {
        let mut block = b"HCSNCS01".to_vec();
        block.extend(model.as_array());
        block.extend(1u64.to_le_bytes());
        block.extend(seq.to_le_bytes());
        for x in self.pair.iter().flatten().chain(&self.prev) {
            block.extend(x.to_le_bytes());
        }
        block
    }
    fn load(pkg: &Package, seq: u64, hash: Digest32) -> Self {
        let b = fs::read(format!("state/{hash}.bin")).expect("missing sidecar");
        let n = pkg.layers * pkg.width;
        assert!(
            digest(&b) == hash && b.len() == 56 + n * 16 + 64,
            "sidecar bytes"
        );
        let mut vs = b[56..]
            .chunks_exact(8)
            .map(|a| i64::from_le_bytes(a.try_into().unwrap()));
        let pair = (0..n)
            .map(|_| [vs.next().unwrap(), vs.next().unwrap()])
            .collect();
        let s = Self {
            pair,
            prev: vs.collect::<Vec<_>>().try_into().unwrap(),
        };
        assert!(s.encode(pkg.model, seq) == b, "sidecar header");
        assert!(
            s.pair.iter().flatten().all(|v| (0..=Q).contains(v))
                && s.prev.iter().all(|v| (-8 * Q..=8 * Q).contains(v))
        );
        s
    }
}
fn prior(pkg: &Package, seq: u64, ack: &Value) -> (State, SparseJournal, Value) {
    let mut open = OpenOptions::new();
    open.read(true).write(true);
    let cfg = config(pkg.model);
    if seq == 0 {
        assert!(ack.is_null(), "genesis");
        let f = open
            .create_new(true)
            .open("state/journal")
            .expect("genesis file");
        let j = SparseJournal::open(f, cfg, scope(), 8).unwrap();
        assert_eq!(j.current_anchor().unwrap(), None);
        return (
            State {
                pair: vec![REST; pkg.width * pkg.layers],
                prev: [0; 8],
            },
            j,
            json!(null),
        );
    }
    assert!(
        ack["model"] == pkg.model.to_string()
            && ack["release"] == RELEASE
            && ack["generation"] == 1
            && ack["sequence"] == seq,
        "frontier version"
    );
    let ch = id(&ack["checkpoint"]);
    let anchor = JournalAnchor {
        sequence: seq,
        checkpoint_digest: ch,
    };
    let f = open.open("state/journal").expect("reopen");
    let mut j = SparseJournal::open_anchored(f, cfg, scope(), 8, anchor).expect("frontier anchor");
    assert!(
        j.current_anchor().unwrap() == Some(anchor),
        "stale frontier"
    );
    let p_hash = id(&ack["payload"]);
    let s_hash = id(&ack["state"]);
    let s = State::load(pkg, seq, s_hash);
    let raw = fs::read(format!("state/{p_hash}.json")).expect("missing payload");
    assert!(digest(&raw) == p_hash, "payload bytes");
    let p: Value = serde_json::from_slice(&raw).unwrap();
    assert!(
        p["model"] == ack["model"]
            && p["after_state"] == ack["state"]
            && p["next_q24"] == json!(s.prev),
        "state binding"
    );
    let mut k = tick(&p);
    assert!(
        k.sequence == seq && k.input_digest == p_hash,
        "sequence binding"
    );
    let pre = id(&p["before_checkpoint"]);
    let r = j.commit(pre, &k).expect("native replay");
    assert!(r.checkpoint_after == ch && r.authority == AuthorityPosture::DENY_ALL);
    k.input_digest = digest(b"fixture.wrong-payload");
    assert!(matches!(j.commit(pre, &k), Err(JournalError::Conflict)));
    let receipt = json!({"recovered_sequence":seq,"native_replay":true,"changed_payload_conflict":true,
 "checkpoint":ch.to_string(),"state":s_hash.to_string(),"temporal":j.current().unwrap().unwrap().temporal_state_digest().to_string()});
    (s, j, receipt)
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let tag = &a[1];
    let pkg = Package::check(tag);
    if a[2] == "stage" {
        pkg.stage();
        println!(
            "{}",
            json!({"release":RELEASE,"generation":1,"model":pkg.model.to_string(),"graph":pkg.graph.to_string(),"full":pkg.full.to_string()})
        );
        return;
    }
    assert!(!Path::new("staging").exists(), "producer data in consumer");
    let start: u64 = a[2].parse().unwrap();
    let count: u64 = a[3].parse().unwrap();
    assert!(start <= 4 && count <= 4 - start);
    let mut ack: Value = serde_json::from_reader(std::io::stdin().lock()).unwrap();
    let dense = Dense::load(&pkg);
    let guard = Guard::from_dense(pkg.model, pkg.width, &dense.head).unwrap();
    let (mut state, mut j, recovery) = prior(&pkg, start, &ack);
    let mut rows = Vec::new();
    for t in start..start + count {
        let sequence = t + 1;
        let pre = j
            .current_anchor()
            .unwrap()
            .map_or(Digest32::ZERO, |a| a.checkpoint_digest);
        let before = digest(&state.encode(pkg.model, t));
        let event = EVENTS[t as usize];
        let mut mask = 0u8;
        for (i, x) in event[16..20].iter().enumerate() {
            assert!(*x == 0 || *x == Q);
            if *x == Q {
                mask |= 1 << i;
            }
        }
        let (key, scores) = dense.advance(&event, &mut state.pair);
        let g = guard.observe(&key, mask).unwrap();
        let y = scores.map(|v| (v * Q as f32).round() as i64);
        let prev = state.prev;
        for i in 0..4 {
            state.prev[i] = 2 * y[8 + i] - Q;
            state.prev[i + 4] = y[4 + i];
        }
        assert!(state.prev.iter().all(|v| (-8 * Q..=8 * Q).contains(v)));
        let block = state.encode(pkg.model, sequence);
        let after = digest(&block);
        let p = json!({"size":tag,"frame":t,"mask":mask,"raw_q24":g.raw,"routed_q24":g.routed,"v_q24":g.v,"u_q24":g.u,
   "selected":g.selected,"route":g.stamp.to_string(),"release":RELEASE,"model":pkg.model.to_string(),
   "before_state":before.to_string(),"after_state":after.to_string(),"before_checkpoint":pre.to_string(),
   "event_sha256":digest(&event.iter().flat_map(|v|v.to_le_bytes()).collect::<Vec<_>>()).to_string(),
   "key_sha256":digest(&floats(&key)).to_string(),"scores_sha256":digest(&floats(&scores)).to_string(),
   "pairs_sha256":digest(&block[56..block.len()-64]).to_string(),
   "drive_q24":&y[..8],"previous_q24":prev,"next_q24":state.prev});
        let k = tick(&p);
        write_new(&format!("state/{after}.bin"), &block);
        write_new(&format!("state/{}.json", k.input_digest), &bytes(&p));
        let r = j.commit(pre, &k).unwrap();
        assert!(r.authority == AuthorityPosture::DENY_ALL && r.checkpoint_before == pre);
        assert_eq!(j.commit(pre, &k).unwrap(), r);
        let cp = j.current().unwrap().unwrap();
        assert!(
            cp.digest() == r.checkpoint_after
                && cp.sequence() == sequence
                && cp.body_digest() == pkg.model
        );
        ack = json!({"release":RELEASE,"model":pkg.model.to_string(),"generation":1,"sequence":sequence,
   "payload":k.input_digest.to_string(),"state":after.to_string(),"checkpoint":r.checkpoint_after.to_string()});
        rows.push(json!({"payload":p,"ack":ack,"authority_deny_all":true,"duplicate_idempotent":true,
   "temporal":cp.temporal_state_digest().to_string(),"activation":cp.activation_digest().to_string()}));
    }
    println!("{}", json!({"steps":rows,"ack":ack,"recovery":recovery}));
}
