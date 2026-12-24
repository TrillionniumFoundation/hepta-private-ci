//! Cold observation of a pinned, private, research-only CJ04 copy.
//! Does not open any forward, trace or memory port. No selection authority.
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::collections::BTreeMap;
use std::fs;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;

#[path = "../../hepta-agentd/examples/mem_credit_native/owner.rs"]
mod owner;
#[path = "../../hepta-agentd/examples/mem_credit_native/ports.rs"]
mod ports;

const Q: i64 = 1 << 24;
const JOURNAL: &str = "37c3cf20b5a96c1e70e67ae97169d20869309a1ed883358281e9ebaeae33aba4";
const LIB: &str = "b8dd14e5190c007c8235befba933ff9f8c1b161a9b960765700751b4eaffdd83";
const DOMAIN: &[u8] = b"hepta.mem.direct-quarter.exact-loss.frame.v1\0";
fn id(s: &str) -> StableId {
    StableId::new(s).expect("fixture identifier")
}
fn generation(n: u64) -> Generation {
    Generation::new(n).expect("fixture generation")
}
fn digest(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}

fn write(root: &Path, name: &str, bytes: &[u8]) {
    let mut f = fs::File::create_new(root.join(name)).expect("no retry or replacement");
    f.write_all(bytes).expect("retention");
    f.sync_all().expect("flush");
}

fn frame(context: Digest32, count: i64, old: i64, new: i64, sum: i64) -> [u8; 192] {
    let mut input = [0_u8; 192];
    input[..8].copy_from_slice(b"HPMCLI01");
    for (chunk, v) in input[8..48]
        .chunks_exact_mut(8)
        .zip([1, count, old, new, sum])
    {
        chunk.copy_from_slice(&v.to_le_bytes());
    }
    input[48..80].copy_from_slice(context.as_array());
    let binding = Digest32::of_bytes(&[DOMAIN, input.as_slice()].concat());
    input[80..112].copy_from_slice(binding.as_array());
    input
}

fn main() {
    let args: Vec<_> = std::env::args_os().skip(1).map(PathBuf::from).collect();
    assert_eq!(
        args.len(),
        6,
        "prepare|compute|replay owner_copy retained python bridge library"
    );
    let [mode, root, out, python, bridge, library] = args.as_slice() else {
        unreachable!()
    };
    let mode = mode.to_str().expect("mode");
    assert!(matches!(mode, "prepare" | "compute" | "replay"));
    let journal = Digest32::of_bytes(&fs::read(root.join("credit")).expect("original"));
    assert_eq!(journal.to_string(), JOURNAL);
    let o = owner::open(root, 200);
    assert!(!o.has_pending().expect("original closure"));
    let usage = o.usage().expect("original usage");
    assert_eq!(
        (
            usage.native_call_lower_bound(),
            usage.native_call_upper_bound()
        ),
        (200, 200)
    );
    let last = o
        .historical_credit(&id("use-63"))
        .expect("historical")
        .expect("last");
    let parent = last.parameters();
    let head = parent.head_bytes();
    let candidate = last.candidate_head_bytes();
    let a: Value = serde_json::from_slice(head).expect("parent head");
    let b: Value = serde_json::from_slice(candidate).expect("candidate head");
    let old = i64::from(parent.bias_q24());
    let new = b["bias_q24"].as_i64().expect("candidate bias");
    assert_eq!(a["bias_q24"], old);
    let mut changed = a;
    changed["bias_q24"] = json!(new);
    assert_eq!(changed, b);
    assert_eq!((old, new), (0, Q / 2));
    let mut observations = BTreeMap::new();
    let mut sum = 0_i64;
    let mut square_sum = 0_i128;
    let mut before = 0_i128;
    let mut after = 0_i128;
    let mut credit = 0_i128;
    for row in o
        .consumed_credits(parent.identity())
        .expect("original consumption")
    {
        assert_eq!(row.parameters(), parent);
        assert_eq!(row.use_material().value_q24(), parent.bias_q24() / 4);
        assert!(row.captured_within_settlement_window());
        assert!(row.use_material().captured_within_original_window());
        assert!(!row.authority().grants_any());
        let y = i64::from(row.outcome().target_q24());
        assert!((-Q / 4..=Q / 4).contains(&y));
        let row_key = row.consumption_key();
        assert!(
            observations
                .insert(row_key, (y, row.outcome().source_digest()))
                .is_none()
        );
        sum += y;
        square_sum += i128::from(y).pow(2);
        before += i128::from(old / 4 - y).pow(2);
        after += i128::from(new / 4 - y).pow(2);
        credit += i128::from(row.credit_q24());
    }
    let mut keys = last.accepted_keys().to_vec();
    keys.sort();
    assert_eq!(keys, observations.keys().copied().collect::<Vec<_>>());
    assert_eq!(keys.len(), 64);
    assert_eq!(
        (
            last.expired_unique_use_count(),
            last.abandoned_at_capture_count()
        ),
        (0, 0)
    );
    assert_eq!(credit, last.accepted_cumulative_credit_q24());
    let n = i64::try_from(keys.len()).expect("N");
    let delta = i64::try_from(after - before).expect("Q48");
    assert_eq!(
        delta,
        (new / 4 - old / 4) * (n * (new / 4 + old / 4) - 2 * sum)
    );
    assert_eq!(delta, 211106232532992);
    let mut context = b"hepta.research.accepted-quarter-loss.v1\0".to_vec();
    for d in [
        journal,
        parent.identity(),
        parent.bundle_digest(),
        Digest32::of_bytes(parent.source_material()),
        Digest32::of_bytes(head),
        Digest32::of_bytes(candidate),
        LIB.parse().expect("library"),
    ] {
        context.extend_from_slice(d.as_array());
    }
    for v in [n, sum, old, new] {
        context.extend_from_slice(&v.to_le_bytes());
    }
    context.extend_from_slice(&square_sum.to_le_bytes());
    for (key, (value, src)) in &observations {
        context.extend_from_slice(key.as_array());
        context.extend_from_slice(&value.to_le_bytes());
        context.extend_from_slice(src.as_array());
    }
    let binding = Digest32::of_bytes(&context);
    let input = frame(binding, n, old, new, sum);
    if mode == "prepare" {
        fs::create_dir(out).expect("fresh qualification");
        write(out, "parent.bin", head);
        write(out, "candidate.bin", candidate);
        write(out, "context.bin", &context);
        write(out, "frame.bin", &input);
        fs::File::open(out)
            .expect("folder")
            .sync_all()
            .expect("flush folder");
    }
    assert_eq!(fs::read(out.join("parent.bin")).expect("parent"), head);
    assert_eq!(
        fs::read(out.join("candidate.bin")).expect("candidate"),
        candidate
    );
    assert_eq!(fs::read(out.join("context.bin")).expect("context"), context);
    assert_eq!(fs::read(out.join("frame.bin")).expect("input"), input);
    if mode == "compute" {
        assert_eq!(
            Digest32::of_bytes(&fs::read(library).expect("library")).to_string(),
            LIB
        );
        let status = Command::new(python)
            .arg("-B")
            .arg(bridge)
            .arg(out)
            .arg(library)
            .arg(binding.to_string())
            .status()
            .expect("single dispatch");
        assert!(status.success());
    }
    if mode != "prepare" {
        let mut expect = input;
        expect[..8].copy_from_slice(b"HPMCLO01");
        expect[112..120].copy_from_slice(&delta.to_le_bytes());
        let sign = if delta > 0 {
            2_u64
        } else {
            u64::from(delta < 0)
        };
        expect[120..128].copy_from_slice(&sign.to_le_bytes());
        let retained = fs::read(out.join("output.bin")).expect("actual output");
        assert_eq!(retained, expect);
        let guarded = fs::read(out.join("calls/prefix64/output.after.bin")).expect("actual buffer");
        assert_eq!(guarded.len(), 224);
        assert_eq!(guarded[16..208], expect);
    }
    assert_eq!(
        journal,
        Digest32::of_bytes(&fs::read(root.join("credit")).expect("original"))
    );
    println!(
        "{}",
        json!({"parent":parent.identity().to_string(),"journal_sha256":JOURNAL,
        "old_q24":old,"new_q24":new,"uses":n,"sum":sum,"sum_squares":square_sum,
        "before_q48":before,"after_q48":after,"delta_q48":delta,"context":binding.to_string(),
        "input_sha256":Digest32::of_bytes(&input).to_string(),"parent_head":Digest32::of_bytes(head).to_string(),
        "candidate_head":Digest32::of_bytes(candidate).to_string(),"old_native_count":200,
        "observed_new_output":mode!="prepare","new_native_calls":u8::from(mode=="compute"),
        "adoption":false})
    );
}
