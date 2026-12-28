//! A separate test process consumes only previously published trial files.
use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;

fn identity(val: &serde_json::Value) -> Digest32 {
    val.as_str().expect("identity").parse().expect("digest")
}

#[test]
#[ignore = "run after the producer has completed, with a fresh replay directory"]
fn forecast_cold_qualification() {
    let root = PathBuf::from(std::env::var_os("HEPTA_FORECAST_LAB").expect("lab"));
    let report: serde_json::Value =
        serde_json::from_slice(&std::fs::read(root.join("PREPARED.json")).expect("producer"))
            .expect("report");
    let bytes = |key: &str| std::fs::read(root.join(format!("{key}.bin"))).expect("checkpoint");
    let witness = |i: usize| identity(&report["checkpoints"][i]);
    let load = |i: usize, key: &str| recover(&bytes(key), witness(i)).expect("cold read");
    let mut kernel = Arithmetic {
        calls: 0,
        bridge: Some(root.join("cold/forecast_native.py")),
    };
    let feedback = |i: usize, label: &str, outcome: Outcome| Feedback {
        prediction_digest: identity(&report["predictions"][i]),
        evidence_digest: digest(label),
        outcome,
    };
    let a = feedback(0, "independent-test-negative", Outcome::Negative);
    let c = feedback(2, "independent-test-positive", Outcome::Positive);
    let first = identity(&report["heads"][0]);
    let second = identity(&report["heads"][1]);
    let mut waiting = load(0, "waiting-a");
    assert_eq!(
        waiting.pending_receipt(),
        Some(identity(&report["evaluation_receipts"][0]))
    );
    assert_eq!(waiting.settle(c, &mut Invalid), Err(Error::Binding));
    assert_eq!(waiting.settle(a, &mut kernel), Ok(first));
    assert_eq!(waiting, load(1, "after-a"));
    assert_eq!(waiting.settle(a, &mut Invalid), Ok(first));
    assert_eq!(recover(&bytes("after-a"), witness(2)), Err(Error::Binding));
    let mut next = load(2, "waiting-c");
    assert_eq!(
        next.pending_receipt(),
        Some(identity(&report["evaluation_receipts"][2]))
    );
    assert_eq!(next.settle(a, &mut Invalid), Ok(first));
    assert_eq!(next.checkpoint_bytes(), bytes("waiting-c"));
    assert_eq!(next.settle(c, &mut kernel), Ok(second));
    assert_eq!(next, load(3, "after-c"));
    assert_eq!(next.settle(c, &mut Invalid), Ok(second));
    assert_eq!(next.settle(a, &mut Invalid), Err(Error::Stale));
    assert_eq!(kernel.calls, 2);
    assert_eq!(next.checkpoint_bytes(), bytes("after-c"));
    let mut owner = disk::open(&root, identity(&report["owner_objective"]));
    assert_eq!(owner.history().expect("available"), &next);
    let anchor = owner.anchor().expect("tip");
    assert_eq!(anchor.sequence, 5);
    assert_eq!(owner.settle(c, &mut Invalid), Ok(anchor));
    let value = serde_json::json!({
        "owner_tip":anchor.checkpoint_digest.to_string(),
        "checkpoints":report["checkpoints"],
        "updates":kernel.calls,
        "heads":([waiting.head(),next.head()].map(|v|v.to_string())),
        "final_pin":Digest32::of_bytes(&next.checkpoint_bytes()).to_string()
    });
    let mut f = std::fs::File::create_new(root.join("cold/REPLAY.json")).expect("unused");
    f.write_all(&serde_json::to_vec(&value).expect("encode"))
        .expect("record");
    f.sync_all().expect("sync");
}
