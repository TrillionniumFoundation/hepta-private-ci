//! Offline prefix inspection for the upstream accepted-prefix API. No dispatch.
use codex_hepta_infer_worker_host::MemDirectLossInputV1;
use codex_hepta_neuron::CellMemExactLossNativeReturnV1;
use codex_hepta_neuron::CellMemExactLossRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::collections::BTreeSet;
use std::fs;
use std::path::Path;
use std::path::PathBuf;

#[path = "../../hepta-agentd/examples/mem_credit_native/owner.rs"]
mod owner;
#[path = "../../hepta-agentd/examples/mem_credit_native/ports.rs"]
mod ports;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const Q: i64 = 1 << 24;
const JOURNAL: &str = "37c3cf20b5a96c1e70e67ae97169d20869309a1ed883358281e9ebaeae33aba4";
const LIB: &str = "b8dd14e5190c007c8235befba933ff9f8c1b161a9b960765700751b4eaffdd83";

fn id(text: &str) -> StableId {
    StableId::new(text).expect("bounded fixture identity")
}
fn generation(n: u64) -> Generation {
    Generation::new(n).expect("fixture generation")
}
fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn checked<T, E: std::fmt::Debug>(value: std::result::Result<T, E>) -> Result<T> {
    value.map_err(|e| format!("upstream prefix evaluation failed {e:?}").into())
}

fn retained(
    folder: &Path,
    library: Digest32,
) -> Result<(CellMemExactLossRequestV1, CellMemExactLossNativeReturnV1)> {
    let load = |key: &str| fs::read(folder.join(key));
    let receipt: Value = serde_json::from_slice(&load("RETURN.json")?)?;
    let status = u32::try_from(receipt["status_u32"].as_u64().ok_or("retained status")?)?;
    let prior = CellMemExactLossRequestV1::decode(library, &load("input.frame.bin")?)?;
    let old = CellMemExactLossNativeReturnV1 {
        status,
        input_before: load("input.before.bin")?,
        input_after: load("input.after.bin")?,
        output_before: load("output.before.bin")?,
        output_after: load("output.after.bin")?,
        workspace_before: load("workspace.before.bin")?,
        workspace_after: load("workspace.after.bin")?,
    };
    Ok((prior, old))
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).map(PathBuf::from).collect();
    let [folder, held] = args.as_slice() else {
        return Err("expected original copy and retained frame directory".into());
    };
    let journal = Digest32::of_bytes(&fs::read(folder.join("credit"))?);
    assert_eq!(journal.to_string(), JOURNAL);
    let lib: Digest32 = checked(LIB.parse())?;
    let (old, raw) = retained(held, lib)?;
    let original = old.validate_return(&raw)?;
    assert!(!original.authority().grants_any());
    let owner = owner::open(folder, 200);
    let usage = checked(owner.usage())?;
    assert_eq!(
        (
            usage.native_call_lower_bound(),
            usage.native_call_upper_bound()
        ),
        (200, 200)
    );
    assert!(!checked(owner.has_pending())?);
    assert!(owner.capture_accepted_prefix(&id("use-64")).is_err());
    let mut identities = BTreeSet::new();
    let mut trend = Vec::new();
    for index in 0..64 {
        let prefix = checked(owner.capture_accepted_prefix(&id(&format!("use-{index:02}"))))?;
        assert!(!prefix.authority().grants_any());
        assert!(identities.insert(prefix.identity()));
        assert_eq!(prefix.use_count(), index + 1);
        let input = MemDirectLossInputV1::from_accepted_prefix(prefix, lib)?;
        let cohort = input.prefix();
        let f = cohort.candidate();
        let candidate: Value = serde_json::from_slice(f.candidate_head_bytes())?;
        let k = candidate["bias_q24"].as_i64().ok_or("candidate head")?;
        let parent = i64::from(f.parameters().bias_q24());
        let mut before = 0_i128;
        let mut after = 0_i128;
        for (i, row) in cohort.rows().iter().enumerate() {
            assert_eq!(row.outcome().use_id(), &id(&format!("use-{i:02}")));
            let target = i64::from(row.outcome().target_q24());
            assert_eq!(target, Q / 64);
            before += i128::from(parent / 4 - target).pow(2);
            after += i128::from(k / 4 - target).pow(2);
        }
        assert_eq!(before, input.before_loss_numerator_q48());
        assert_eq!(after, input.after_loss_numerator_q48());
        let n = i64::try_from(index + 1)?;
        assert_eq!(k, n * (Q / 128));
        assert_eq!(64 * after, i128::from(n - 8).pow(2) * before);
        assert_ne!(input.request().context(), old.context());
        assert!(input.validate_return(&raw).is_err());
        checked(owner.require_accepted_prefix_current(cohort))?;
        if n == 64 {
            assert_eq!(&input.request().input()[..48], &old.input()[..48]);
            assert_eq!(i128::from(original.numerator_q48()), after - before);
        }
        trend.push(json!([n, k, before, after]));
    }
    assert_eq!(checked(owner.usage())?, usage);
    let report = json!({
        "journal":journal.to_string(),"prefixes":identities.len(),"history":trend,
        "authority":false,"prior_return_reaccepted_as_new":false,
        "retained_delta":original.numerator_q48(),"new_native_calls":0,
        "old_native_count":200,"missing_id_refused":true,
        "contexts_differ":true,"numerical_payload_at_64_equal":true
    });
    println!("{report}");
    Ok(())
}
