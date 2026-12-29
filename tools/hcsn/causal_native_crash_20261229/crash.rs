//! Crash injection for a single-writer research fixture. Only an independent frontier enters stdin.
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

fn crash(label: &str, point: &str) {
    if label == point {
        std::process::exit(86)
    }
}
fn put(path: &str, raw: &[u8], strict: bool, label: &str, point: &str) {
    let draft = format!("{path}.part");
    if Path::new(path).exists() {
        assert!(
            fs::read(path).unwrap() == raw && !Path::new(&draft).exists(),
            "immutable mismatch"
        );
        return;
    }
    assert!(!strict, "missing prepared file");
    let mut f;
    let end;
    if Path::new(&draft).exists() {
        let old = fs::read(&draft).unwrap();
        assert!(raw.starts_with(&old), "partial conflict");
        end = old.len();
        f = OpenOptions::new().append(true).open(&draft).unwrap();
    } else {
        f = File::create_new(&draft).unwrap();
        end = 0;
    }
    let mid = end + (raw.len() - end) / 2;
    f.write_all(&raw[end..mid]).unwrap();
    f.sync_data().unwrap();
    crash(&format!("partial-{label}"), point);
    f.write_all(&raw[mid..]).unwrap();
    f.sync_all().unwrap();
    drop(f);
    // The native journal and witness locks serialize writers in this private fixture.
    assert!(!Path::new(path).exists());
    fs::rename(&draft, path).unwrap();
    File::open("state").unwrap().sync_all().unwrap();
    crash(&format!("ready-{label}"), point);
}
fn intent(p: &Value) -> Vec<u8> {
    bytes(
        &json!({"format":"HCSN-TX-1","sequence":p["frame"].as_u64().unwrap()+1,
  "model":p["model"],"release":p["release"],"event":p["event_sha256"],
  "pre":p["before_checkpoint"],"before_state":p["before_state"],"after_state":p["after_state"],
  "payload":digest(&bytes(p)).to_string()}),
    )
}
fn target(ack: &Value) -> JournalAnchor {
    JournalAnchor {
        sequence: ack["sequence"].as_u64().unwrap(),
        checkpoint_digest: id(&ack["checkpoint"]),
    }
}
fn witnessed(w: &FileAnchorWitnessStore) -> Option<JournalAnchor> {
    w.current().unwrap()
}
fn verify_prior(pkg: &Package, j: &mut SparseJournal, ack: &Value) -> State {
    let n = target(ack);
    assert!(j.contains_anchor(n).unwrap(), "external anchor");
    let seq = n.sequence;
    let p_hash = id(&ack["payload"]);
    let s_hash = id(&ack["state"]);
    let s = State::load(pkg, seq, s_hash);
    let raw = fs::read(format!("state/{p_hash}.json")).expect("missing payload");
    assert!(digest(&raw) == p_hash, "payload mismatch");
    let p: Value = serde_json::from_slice(&raw).unwrap();
    assert!(
        p["model"] == ack["model"]
            && p["after_state"] == ack["state"]
            && p["release"] == RELEASE
            && p["next_q24"] == json!(s.prev),
        "state binding"
    );
    assert!(
        fs::read(format!("state/txn-{seq}")).expect("missing intent") == intent(&p),
        "intent mismatch"
    );
    let mut k = tick(&p);
    assert!(
        k.sequence == seq && k.input_digest == p_hash,
        "sequence binding"
    );
    let pre = id(&p["before_checkpoint"]);
    let r = j.commit(pre, &k).expect("prior replay");
    assert!(r.checkpoint_after == n.checkpoint_digest && r.authority == AuthorityPosture::DENY_ALL);
    k.input_digest = digest(b"fixture.wrong-payload");
    assert!(matches!(j.commit(pre, &k), Err(JournalError::Conflict)));
    s
}
fn main() {
    let a = std::env::args().collect::<Vec<_>>();
    let tag = &a[1];
    let cmd = a[2].as_str();
    let pkg = Package::check(tag);
    if cmd == "stage" {
        pkg.stage();
        println!(
            "{}",
            json!({"release":RELEASE,"generation":1,"model":pkg.model.to_string(),"graph":pkg.graph.to_string(),"full":pkg.full.to_string()})
        );
        return;
    }
    assert!(!Path::new("staging").exists());
    let ack: Value = serde_json::from_reader(std::io::stdin().lock()).unwrap();
    let seed = cmd == "seed";
    let check = cmd == "check";
    let point = &a[3];
    assert!(matches!(cmd, "seed" | "check" | "retry"));
    let prior = if seed {
        assert!(ack.is_null());
        None
    } else {
        assert!(
            ack["release"] == RELEASE
                && ack["model"] == pkg.model.to_string()
                && ack["generation"] == 1,
            "wrong release"
        );
        let n = target(&ack);
        assert!((1..=2).contains(&n.sequence) && (check || n.sequence == 1));
        Some(n)
    };
    let dense = Dense::load(&pkg);
    let guard = Guard::from_dense(pkg.model, pkg.width, &dense.head).unwrap();
    let file = |name: &str| {
        OpenOptions::new()
            .create_new(seed)
            .read(true)
            .write(true)
            .open(name)
            .expect("existing file")
    };
    let wf = file("witness/anchors");
    if !seed {
        assert!(wf.metadata().unwrap().len() > 0, "empty witness");
    }
    let mut w = FileAnchorWitnessStore::open(wf, scope(), Generation::new(1).unwrap(), 8)
        .expect("witness open");
    let initial_w = witnessed(&w);
    let jf = file("state/journal");
    let before_len = jf.metadata().unwrap().len();
    let mut j = if let Some(prev) = prior {
        let seen = initial_w.expect("empty chain");
        assert!(
            seen == prev || (!check && seen.sequence == prev.sequence + 1),
            "witness frontier"
        );
        SparseJournal::open_anchored(jf, config(pkg.model), scope(), 8, seen)
            .expect("journal anchor")
    } else {
        assert!(initial_w.is_none());
        let owner = SparseJournal::open(jf, config(pkg.model), scope(), 8).unwrap();
        for dir in ["state", "witness"] {
            File::open(dir).unwrap().sync_all().unwrap();
        }
        owner
    };
    let opened_len = fs::metadata("state/journal").unwrap().len();
    let initial_j = j.current_anchor().unwrap();
    let t = prior.map_or(0, |n| n.sequence);
    let last = initial_j.map_or(0, |n| n.sequence);
    assert!(
        last == t || (!check && !seed && last == t + 1),
        "unexpected journal tail"
    );
    let mut state = if seed {
        State {
            pair: vec![REST; pkg.width * pkg.layers],
            prev: [0; 8],
        }
    } else {
        verify_prior(&pkg, &mut j, &ack)
    };
    if check {
        assert!(initial_j == prior && initial_w == prior);
        println!("{}", json!({"confirmed":ack,"no_new_frame":true}));
        return;
    }
    let sequence = t + 1;
    let pre = prior.map_or(Digest32::ZERO, |anchor| anchor.checkpoint_digest);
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

    let replay = last == sequence;
    put(
        &format!("state/{after}.bin"),
        &block,
        replay,
        "state",
        point,
    );
    put(
        &format!("state/{}.json", k.input_digest),
        &bytes(&p),
        replay,
        "payload",
        point,
    );
    put(
        &format!("state/txn-{sequence}"),
        &intent(&p),
        replay,
        "intent",
        point,
    );
    let r = j.commit(pre, &k).expect("journal commit");
    assert!(r.authority == AuthorityPosture::DENY_ALL && r.checkpoint_before == pre);
    assert_eq!(j.commit(pre, &k).unwrap(), r);
    let committed = JournalAnchor {
        sequence,
        checkpoint_digest: r.checkpoint_after,
    };
    assert!(j.current_anchor().unwrap() == Some(committed));
    crash("journal", point);
    let advanced = initial_w == prior;
    if advanced {
        w.compare_and_swap(prior, committed)
            .expect("witness append");
    }
    assert!(witnessed(&w) == Some(committed), "witness conflict");
    assert!(matches!(
        w.compare_and_swap(prior, committed),
        Err(WitnessStoreError::Conflict)
    ));
    crash("witness", point);
    let ack = json!({"release":RELEASE,"model":pkg.model.to_string(),"generation":1,"sequence":sequence,
   "payload":k.input_digest.to_string(),"state":after.to_string(),"checkpoint":r.checkpoint_after.to_string()});
    println!(
        "{}",
        json!({"ack":ack,"payload":p,"journal_replayed":replay,"witness_appended":advanced,
 "trimmed":before_len.saturating_sub(opened_len),"deny_all":true,"stale_cas_refused":true})
    );
}
