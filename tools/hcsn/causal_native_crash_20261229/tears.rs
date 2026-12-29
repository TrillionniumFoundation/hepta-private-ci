//! Separate byte-level journal test. Consumes explicitly archived SparseTick inputs only.
//! Does not compute or evaluate model predictions.
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation};
use serde_json::{Value, json};
use std::fs::{self, File, OpenOptions};
const Q: i64 = 1 << 24;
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

fn scratch(path: &str, b: &[u8]) -> File {
    fs::write(path, b).unwrap();
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .unwrap()
}
fn anchors(b: &[u8]) -> Result<FileAnchorWitnessStore, WitnessStoreError> {
    FileAnchorWitnessStore::open(
        scratch("scratch.w", b),
        scope(),
        Generation::new(1).unwrap(),
        8,
    )
}
fn main() {
    assert!(
        fs::read_dir(".").unwrap().next().is_none(),
        "empty disposable directory required"
    );
    let raw = fs::read(std::env::args_os().nth(1).unwrap()).unwrap();
    assert_eq!(
        digest(&raw),
        from_s("4a7f7b177f2ef2d5171504c013c9b568c189b2eaf9c9828d7f1aaff4e5735352")
    );
    let result: Value = serde_json::from_slice(&raw).unwrap();
    let mut rows = Vec::new();
    for row in result["rows"].as_array().unwrap() {
        let p = &row["steps"][0];
        let q = &row["steps"][1];
        let t1 = tick(&p["payload"]);
        let t2 = tick(&q["payload"]);
        let m = t1.body_digest;
        let a1 = JournalAnchor {
            sequence: 1,
            checkpoint_digest: id(&p["ack"]["checkpoint"]),
        };
        let a2 = JournalAnchor {
            sequence: 2,
            checkpoint_digest: id(&q["ack"]["checkpoint"]),
        };
        let mut j = SparseJournal::open(scratch("scratch.j", &[]), config(m), scope(), 8).unwrap();
        let mut w = anchors(&[]).unwrap();
        let first = j.commit(Digest32::ZERO, &t1).unwrap();
        assert_eq!(first.checkpoint_after, a1.checkpoint_digest);
        w.compare_and_swap(None, a1).unwrap();
        let j1 = fs::read("scratch.j").unwrap();
        let w1 = fs::read("scratch.w").unwrap();
        let second = j.commit(a1.checkpoint_digest, &t2).unwrap();
        assert_eq!(second.checkpoint_after, a2.checkpoint_digest);
        assert_eq!(second.authority, AuthorityPosture::DENY_ALL);
        w.compare_and_swap(Some(a1), a2).unwrap();
        drop(j);
        drop(w);
        let j2 = fs::read("scratch.j").unwrap();
        let w2 = fs::read("scratch.w").unwrap();
        let n = j2.len() - j1.len();
        let k = w2.len() - w1.len();
        assert!(j2.starts_with(&j1) && w2.starts_with(&w1));
        let open = |data: &[u8], a| {
            SparseJournal::open_anchored(scratch("scratch.j", data), config(m), scope(), 8, a)
        };
        for cut in 0..n {
            let torn = &j2[..j1.len() + cut];
            assert!(matches!(
                open(torn, a2),
                Err(JournalError::AcknowledgedHistoryMissing)
            ));
            assert!(fs::read("scratch.j").unwrap() == torn);
            let mut owner = open(torn, a1).unwrap();
            assert_eq!(owner.current_anchor().unwrap(), Some(a1));
            assert!(fs::read("scratch.j").unwrap() == j1);
            assert_eq!(owner.commit(a1.checkpoint_digest, &t2).unwrap(), second);
            assert!(fs::read("scratch.j").unwrap() == j2);
            drop(owner);
            let mut broken = j2.clone();
            broken[j1.len() + cut] ^= 1;
            assert!(matches!(open(&broken, a1), Err(JournalError::Corrupt)));
            assert!(fs::read("scratch.j").unwrap() == broken);
        }
        for cut in 0..k {
            let torn = &w2[..w1.len() + cut];
            if cut > 0 {
                assert!(matches!(anchors(torn), Err(WitnessStoreError::Corrupt)));
                assert!(fs::read("scratch.w").unwrap() == torn);
            } else {
                let mut old = anchors(torn).unwrap();
                assert_eq!(old.current().unwrap(), Some(a1));
                old.compare_and_swap(Some(a1), a2).unwrap();
                assert!(fs::read("scratch.w").unwrap() == w2);
            }
            let mut broken = w2.clone();
            broken[w1.len() + cut] ^= 1;
            assert!(matches!(anchors(&broken), Err(WitnessStoreError::Corrupt)));
            assert!(fs::read("scratch.w").unwrap() == broken);
        }
        rows.push(json!({"size":row["size"],"journal":digest(&j2).to_string(),"witness":digest(&w2).to_string(),
   "prior_anchor_recommit":n,"latest_anchor_refusal":n,"journal_low_bit_refusal":n,
   "witness_incomplete_refusal":k-1,"witness_low_bit_refusal":k,"witness_missing_last_observes_prefix":true}));
    }
    println!("{}", Value::Array(rows));
}
