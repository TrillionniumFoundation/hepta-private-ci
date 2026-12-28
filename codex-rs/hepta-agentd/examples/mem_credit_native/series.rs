//! Reproduce the N=64 overshoot on real evidence, then evaluate one isolated
//! candidate through a new signed fixture and the same quarter/trace/MEM ABI.
use std::collections::BTreeSet;
use std::path::Path;
use std::process::Command;

use codex_hepta_infer_worker_host::MemDirectParameterV1;
use codex_hepta_neuron::CellMemCreditClockV1;
use codex_hepta_neuron::CellMemCreditOutcomeV1;
use codex_hepta_neuron::CellMemCreditReadRequestV1;
use codex_hepta_neuron::CellMemCreditWindowV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use super::Fixture;
use super::Port;
use super::Q;
use super::digest;
use super::id;
use super::operation;
use super::owner;
use super::owner::Clock;
use super::owner::Outcome;
use super::owner::Owner;

fn window() -> CellMemCreditWindowV1 {
    let start = Clock.now_micros().expect("uptime");
    CellMemCreditWindowV1::new(Clock.epoch(), start, start + 60_000_000).expect("window")
}

fn observe(o: &mut Owner, port: Port<'_>) -> anyhow::Result<()> {
    let fixture = Fixture::new(Fixture::head(0))?;
    let mut p = MemDirectParameterV1::bind(fixture.loaded()?).expect("original parent");
    let (mut quarter, mut trace, mut memory) = (port, port, port);
    let origin = o
        .write(
            operation("original", 1, window()),
            &mut p,
            &mut quarter,
            &mut trace,
            &mut memory,
        )
        .expect("write");
    for i in 0..64 {
        let use_id = format!("use-{i:02}");
        let w = window();
        let read = CellMemCreditReadRequestV1::new(
            operation(&use_id, i + 2, w),
            0,
            id(&use_id),
            digest("fixed-consumer"),
            digest(&use_id),
            id("squared-loss"),
            digest("fixture-feedback"),
        )
        .expect("read");
        let used = o.read(read, &mut memory).expect("actual first slot");
        assert_eq!(used.origin(), origin.origin());
        let mut y = Outcome(
            CellMemCreditOutcomeV1::new(
                id(&use_id),
                id("squared-loss"),
                digest("fixture-feedback"),
                Clock.now_micros().expect("uptime"),
                (Q / 64) as i32,
            )
            .expect("fixed target"),
        );
        let settled = o.settle(&mut y, w, &mut trace).expect("settle once");
        assert_eq!(settled.parameters(), p.parameters());
        assert_eq!(settled.accepted_unique_use_count(), i as usize + 1);
        assert_eq!(
            o.settle(&mut y, w, &mut trace).expect("exact replay"),
            settled
        );
    }
    Ok(())
}

fn collect(o: &Owner) -> (i64, i64, Digest32) {
    let last = o
        .historical_credit(&id("use-63"))
        .expect("owner")
        .expect("all consumed");
    let parent = last.parameters();
    let mut keys = BTreeSet::new();
    let mut sum = 0i64;
    let mut credit_sum = 0i128;
    for c in o
        .consumed_credits(parent.identity())
        .expect("source-bound uses")
    {
        assert_eq!(c.parameters(), parent);
        assert_eq!(c.use_material().value_q24(), parent.bias_q24() / 4);
        assert!(
            c.captured_within_settlement_window()
                && c.use_material().captured_within_original_window()
        );
        assert!(!c.authority().grants_any());
        assert!(keys.insert(c.consumption_key()));
        sum += i64::from(c.outcome().target_q24());
        credit_sum += i128::from(c.credit_q24());
    }
    assert_eq!(keys.len(), 64);
    assert_eq!(keys, last.accepted_keys().iter().copied().collect());
    assert_eq!(credit_sum, last.accepted_cumulative_credit_q24());
    assert_eq!(credit_sum, -i128::from(Q / 2));
    let legacy: Value =
        serde_json::from_slice(last.candidate_head_bytes()).expect("original V1 candidate");
    let old = legacy["bias_q24"].as_i64().expect("bias");
    assert_eq!(old, Q / 2);
    assert_eq!((parent.bias_q24(), sum), (0, Q));
    (sum, old, parent.identity())
}

fn next_use(port: Port<'_>, root: &Path, sum: i64, parent: Digest32) -> anyhow::Result<()> {
    let out = Command::new("python3")
        .arg("-B")
        .arg(port.bridge.with_file_name("shadow.py"))
        .arg(port.libraries.join("credit.so"))
        .arg(root)
        .arg(parent.to_string())
        .arg(sum.to_string())
        .output()
        .expect("shadow dispatch");
    assert!(
        out.status.success(),
        "{}",
        String::from_utf8_lossy(&out.stderr)
    );
    let k: i64 = std::str::from_utf8(&out.stdout)
        .expect("reply")
        .trim()
        .parse()
        .expect("shadow bias");
    assert_eq!(k, Q / 16);
    let candidate = Fixture::new(Fixture::head(k))?;
    let mut current =
        MemDirectParameterV1::bind(candidate.loaded()?).expect("shadow artifact replay");
    let dir = root.join("shadow");
    std::fs::create_dir(&dir).expect("fresh shadow");
    std::fs::create_dir(dir.join("materials")).expect("fresh sidecar");
    let mut trial = owner::open(&dir, 10);
    let (mut quarter, mut trace, mut memory) = (port, port, port);
    let w = window();
    let write = trial
        .write(
            operation("shadow-write", 1, w),
            &mut current,
            &mut quarter,
            &mut trace,
            &mut memory,
        )
        .expect("next write");
    assert_ne!(write.origin().parameters().identity(), parent);
    let read = trial
        .read(owner::read("shadow-first", 0, w), &mut memory)
        .expect("next-use");
    assert_eq!(read.origin(), write.origin());
    assert_eq!(i64::from(read.value_q24()), k / 4);
    Ok(())
}

pub(super) fn run(root: &Path, port: Port<'_>, running: bool) -> anyhow::Result<Value> {
    let mut o = owner::open(root, 200);
    if running {
        observe(&mut o, port)?;
    }
    assert!(!o.has_pending().expect("closed"));
    let (sum, old, parent) = collect(&o);
    let usage = o.usage().expect("owner usage");
    assert_eq!(
        (
            usage.native_call_lower_bound(),
            usage.native_call_upper_bound()
        ),
        (200, 200)
    );
    if running {
        next_use(port, root, sum, parent)?;
    }
    let shadow = owner::open(&root.join("shadow"), 10);
    let checkpoint = shadow.snapshot().expect("cold shadow").checkpoint;
    let slots = checkpoint.registers().expect("both slots");
    assert!(
        slots
            .iter()
            .all(|s| s.present && i64::from(s.value_q24) == Q / 64)
    );
    let shadow_usage = shadow.usage().expect("shadow usage");
    assert_eq!(
        (
            shadow_usage.native_call_lower_bound(),
            shadow_usage.native_call_upper_bound()
        ),
        (10, 10)
    );
    assert!(!shadow.has_pending().expect("shadow cold closure"));
    assert_eq!(port.index.get(), if running { 210 } else { 0 });
    Ok(
        json!({"signed_parent":parent.to_string(),"uses":64,"target_sum_q24":sum,"v1_bias_q24":old,
        "next_read_q24":slots[0].value_q24,"calls":200,"shadow_calls":10,
        "journal_bytes":usage.journal_bytes(),"material_bytes":usage.material_bytes(),
        "shadow_journal_bytes":shadow_usage.journal_bytes(),"shadow_material_bytes":shadow_usage.material_bytes(),
        "transport_ns":usage.returned_transport_wall_nanos()+shadow_usage.returned_transport_wall_nanos(),
        "production_adoption":false}),
    )
}
