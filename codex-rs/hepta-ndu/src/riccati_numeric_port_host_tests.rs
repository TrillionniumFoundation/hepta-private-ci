//! Ignored real-host integration: six NEW counted/DAG rows, not old scalar cases.
//! Ordinary unit tests do not start a host, load a target, or run this test.
use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::test_fixture as fixture;
use super::*;
use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkAccountV1;
use crate::RiccatiGraphProgressV1;

#[path = "riccati_numeric_port_socket_client.rs"]
mod client;

fn quoted(text: &str) -> String {
    let mut out = String::from("\"");
    for ch in text.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            ch if ch < ' ' => out.push_str(&format!("\\u{:04x}", u32::from(ch))),
            ch => out.push(ch),
        }
    }
    out.push('"');
    out
}

fn save(root: &Path, name: &str, raw: &[u8]) -> Result<(), String> {
    if raw.len() > 1_048_576 {
        return Err("fixed Rust artifact byte cap".into());
    }
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(name))
        .map_err(|e| format!("create {name}: {e}"))?;
    file.write_all(raw)
        .map_err(|e| format!("write {name}: {e}"))?;
    file.sync_all().map_err(|e| format!("sync {name}: {e}"))
}

fn maps(root: &Path, name: &str) -> Result<(), String> {
    let raw = fs::read("/proc/self/maps").map_err(|e| format!("maps: {e}"))?;
    if raw.len() > 131_072 {
        return Err("fixed Rust maps byte cap".into());
    }
    save(root, name, &raw)
}

fn progress_json(
    p: &RiccatiGraphProgressV1,
    account: &EpisodeWorkAccountV1,
    local_spent: u64,
) -> String {
    let nodes = p.nodes().iter().enumerate().map(|(i, value)| match value {
        Some(n) => format!(
            "{{\"index\":{i},\"lo\":\"{}\",\"hi\":\"{}\",\"choice\":{},\"strict\":{},\"evidence\":\"{}\"}}",
            n.value.lower.raw(), n.value.upper.raw(),
            n.selected_catalog_index.map_or("null".into(), |x| x.to_string()),
            n.strict_first_action, client::hex(n.evidence_digest.as_array()),
        ),
        None => format!("{{\"index\":{i},\"pending\":true}}"),
    }).collect::<Vec<_>>().join(",");
    let rows = p.rows().iter().map(|r| format!(
        "{{\"node\":{},\"action\":{},\"state_id\":{},\"action_id\":{},\"law\":\"{}\",\"charged\":\"{}\",\"cumulative\":\"{}\",\"numeric\":{}}}",
        r.node_index, r.action_index, quoted(r.request.state_id.as_str()),
        quoted(r.request.action_id.as_str()),
        client::hex(r.request.context.conditional_law_digest.as_array()),
        r.receipt.charged_work_units, r.receipt.cumulative_work_units,
        client::reference_json(&r.receipt.numeric),
    )).collect::<Vec<_>>().join(",");
    let active = p
        .active_row()
        .map_or("null".into(), |(n, a)| format!("[{n},{a}]"));
    let error = p
        .first_error()
        .map_or("null".into(), |e| quoted(&format!("{e:?}")));
    let a = account.snapshot();
    let failure = a
        .first_failure
        .map_or("null".into(), |e| quoted(&format!("{e:?}")));
    format!(
        concat!(
            "{{\"complete\":{},\"cumulative_work\":\"{}\",",
            "\"active_row\":{},\"first_error\":{},\"nodes\":[{}],\"rows\":[{}],",
            "\"episode\":{{\"spent_units\":\"{}\",\"issued_counters\":\"{}\",",
            "\"maximum_units\":\"{}\",\"first_failure\":{},\"local_spent_units\":\"{}\"}}}}\n"
        ),
        p.completed(),
        p.cumulative_work_units(),
        active,
        error,
        nodes,
        rows,
        a.spent_units,
        a.issued_counters,
        a.maximum_units,
        failure,
        local_spent,
    )
}

fn attempts_json<E: std::fmt::Debug>(attempts: &[HiaCountedAttemptV1<E>]) -> String {
    let rows = attempts.iter().enumerate().map(|(seq, a)| {
        let observed = match &a.observation {
            Some(HiaRiccatiObservationV1::Returned { attempt, validation }) => format!(
                "{{\"returned\":true,\"status\":\"{}\",\"before_hex\":\"{}\",\"after_hex\":\"{}\",\"validation\":{}}}",
                attempt.status, client::hex(&attempt.before), client::hex(&attempt.after),
                quoted(&format!("{validation:?}")),
            ),
            Some(HiaRiccatiObservationV1::NotReturned { before, after, error, .. }) => format!(
                "{{\"returned\":false,\"before_hex\":\"{}\",\"after_hex\":\"{}\",\"error\":{}}}",
                client::hex(before), client::hex(after), quoted(&format!("{error:?}")),
            ),
            None => "null".into(),
        };
        let frame = a.frame.as_ref().map_or("null".into(), |frame| format!(
            "{{\"before_hex\":\"{}\",\"after_hex\":\"{}\"}}",
            client::hex(&frame.before), client::hex(&frame.after),
        ));
        format!(
            "{{\"seq\":{seq},\"reference\":{},\"frame\":{frame},\"observation\":{observed},\"failure\":{}}}",
            client::reference_json(&a.reference),
            a.failure.map_or("null".into(), |e| quoted(&format!("{e:?}"))),
        )
    }).collect::<Vec<_>>().join(",");
    format!("{{\"attempts\":[{rows}]}}\n")
}

fn exercise(root: &Path, socket: &Path) -> Result<Vec<(&'static str, bool)>, String> {
    let started = Instant::now();
    let control = fixture::control();
    // Bind actual mapped Rust files before fixture construction or numeric work.
    maps(root, "RUST_MAPS_BEFORE.txt")?;
    let mut client = client::Client::connect(
        socket,
        &root.join("IPC_WIRE.jsonl"),
        started + Duration::from_secs(40),
    )
    .map_err(|e| format!("host connect: {e:?}"))?;
    let (model, graph) = fixture::graph();
    save(
        root,
        "RUST_GRAPH_SOURCE.txt",
        format!("{graph:#?}\n").as_bytes(),
    )?;
    // BOTH actual computations consume one private account and absolute deadline.
    let account = EpisodeWorkAccountV1::new(control);
    let mut reference_run = EpisodeRiccatiGraphV1::new(&account)
        .map_err(|e| format!("reference account handle: {e:?}"))?;
    let before = reference_run.solve(&model, &graph).cloned();
    let reference = reference_run.progress();
    let reference_spend = account.snapshot();
    save(
        root,
        "RUST_REFERENCE.json",
        progress_json(reference, &account, reference_run.local_spent_units()).as_bytes(),
    )?;
    save(
        root,
        "RUST_REFERENCE_RECEIPTS.txt",
        format!("{:#?}\n", reference.rows()).as_bytes(),
    )?;
    let before = before.map_err(|e| format!("original reference: {e:?}"))?;
    let mut port = HiaCountedNumericPortV1::new(
        client::CALLS as u32,
        |reference: &CountedRiccatiReceiptV1, frame: &mut [u8; 104]| client.call(reference, frame),
    )
    .map_err(|e| format!("port setup: {e:?}"))?;
    let mut verified_run = EpisodeRiccatiGraphV1::new(&account)
        .map_err(|e| format!("verified account handle: {e:?}"))?;
    let after = verified_run
        .solve_with_numeric_port(&model, &graph, &mut port)
        .cloned();
    let verified = verified_run.progress();
    let final_spend = account.snapshot();
    // Retain the complete graph, private-account report and port prefix first.
    save(
        root,
        "RUST_VERIFIED.json",
        progress_json(verified, &account, verified_run.local_spent_units()).as_bytes(),
    )?;
    save(
        root,
        "RUST_VERIFIED_RECEIPTS.txt",
        format!("{:#?}\n", verified.rows()).as_bytes(),
    )?;
    save(
        root,
        "RUST_PORT_ATTEMPTS.json",
        attempts_json(port.attempts()).as_bytes(),
    )?;
    let attempts = port.callback_attempts();
    let returns = port.callback_returns();
    let accepted = port.attempts().iter().all(|a| a.failure.is_none());
    let nonzero = port
        .attempts()
        .iter()
        .filter(|a| a.reference.exponent_numerator_q38 != 0)
        .count();
    drop(port);
    let finished = client.finish();
    maps(root, "RUST_MAPS_AFTER.txt")?;
    let after = after.map_err(|e| format!("verified graph: {e:?}"))?;
    finished.map_err(|e| format!("host final protocol: {e:?}"))?;
    let old_rows = reference.rows();
    let new_rows = verified.rows();
    let same_rows = old_rows.len() == new_rows.len()
        && old_rows.iter().zip(new_rows).all(|(a, b)| {
            a.node_index == b.node_index
                && a.action_index == b.action_index
                && a.request == b.request
                && a.receipt.numeric == b.receipt.numeric
                && a.receipt.service == b.receipt.service
                && a.receipt.prediction == b.receipt.prediction
        });
    Ok(vec![
        (
            "same_graph_digest",
            before.graph_digest == after.graph_digest,
        ),
        (
            "same_root_interval_choice_and_evidence",
            before.root == after.root,
        ),
        (
            "all_seven_node_results_identical",
            reference.nodes() == verified.nodes(),
        ),
        (
            "all_six_full_rows_identical",
            same_rows && new_rows.len() == fixture::ROWS,
        ),
        ("six_callback_entries", attempts == 6),
        ("six_callback_returns", returns == 6),
        ("all_port_results_accepted", accepted),
        ("five_nonzero_one_zero_exponents", nonzero == 5),
        (
            "bridge_work_is_additional",
            after.charged_work_units == before.charged_work_units + 6 * HIA_RICCATI_BRIDGE_WORK_V1,
        ),
        (
            "same_private_account_retains_both_computations",
            reference_spend.issued_counters == 1
                && final_spend.issued_counters == 2
                && reference_spend.spent_units == reference_run.local_spent_units()
                && reference_spend.first_failure.is_none()
                && final_spend.first_failure.is_none()
                && reference_run
                    .local_spent_units()
                    .checked_add(verified_run.local_spent_units())
                    == Some(final_spend.spent_units),
        ),
        (
            "both_graphs_completed",
            reference.completed() && verified.completed(),
        ),
        (
            "counted_mass3_has_retained_mean_rounding",
            new_rows.iter().any(|r| {
                r.receipt.numeric.sample_count == 3
                    && r.receipt.numeric.mean_rounding_extra_raw_numerator > 0
            }),
        ),
        (
            "mass65_is_original_law_not_native_mass",
            new_rows
                .iter()
                .any(|r| r.receipt.numeric.sample_count == 65),
        ),
        (
            "mass129_is_original_law_not_native_mass",
            new_rows
                .iter()
                .any(|r| r.receipt.numeric.sample_count == 129),
        ),
    ])
}

#[test]
#[ignore = "requires source-pinned private HIA host, qualified test ELF and fresh output"]
fn counted_graph_calls_qualified_hia_host_once() {
    let root_text = fixture::checked(std::env::var("HEPTA_HIA_PORT_OUTPUT"));
    let socket_text = fixture::checked(std::env::var("HEPTA_HIA_PORT_SOCKET"));
    let root = Path::new(&root_text);
    let socket = Path::new(&socket_text);
    assert!(root.is_absolute() && socket.is_absolute() && root.is_dir());
    assert_eq!(fixture::checked(root.canonicalize()), root);
    let outcome = exercise(root, socket);
    let passed = outcome
        .as_ref()
        .is_ok_and(|checks| checks.iter().all(|(_, ok)| *ok));
    let checks = outcome.as_ref().map_or("[]".into(), |checks| {
        format!(
            "[{}]",
            checks
                .iter()
                .map(|(name, ok)| format!("{{\"name\":{},\"passed\":{ok}}}", quoted(name)))
                .collect::<Vec<_>>()
                .join(",")
        )
    });
    let error = outcome.as_ref().err().map_or("null".into(), |e| quoted(e));
    let result = format!(
        concat!(
            "{{\"schema\":\"hepta.ndu.hia-counted-host-test.v1\",\"complete\":{},",
            "\"checks\":{},\"first_error\":{},\"fixture_nodes\":7,\"fixture_rows\":6,",
            "\"fixture_source_samples\":202,\"immutable_fixture_builder_calls\":1,",
            "\"model_predict_calls_on_success\":18,\"Rust_numeric_rows_on_success\":12,",
            "\"callback_calls_on_success\":6,\"native_calls_verified_by_host_journal\":false,",
            "\"natural_law_admitted\":false,\"owner_adopted\":false}}\n"
        ),
        passed, checks, error,
    );
    fixture::checked(save(root, "RUST_RESULT.json", result.as_bytes()));
    assert!(passed, "retained counted host gate failed: {error}");
}

/// Optional observation of the actual normal-gate library executable.
/// The normal gate fixes this fresh destination; ordinary runs without it do
/// no filesystem observation. This does not execute or qualify a native target.
pub(super) fn capture_normal_test_executable() -> Result<(), String> {
    use std::os::unix::fs::MetadataExt;
    let Some(root) = std::env::var_os("HEPTA_RICCATI_NORMAL_CAPTURE") else {
        return Ok(());
    };
    let root = std::path::PathBuf::from(root);
    let expected = Path::new(
        "/home/qian-qi/.cache/ndu-hia-counted-rust-f607-282018-v1/normal_artifact_capture_v1",
    );
    if root != expected || root.canonicalize().map_err(|e| e.to_string())? != root {
        return Err("normal capture destination identity".into());
    }
    let executable = std::env::current_exe().map_err(|e| e.to_string())?;
    let canonical = executable.canonicalize().map_err(|e| e.to_string())?;
    let target = expected
        .parent()
        .ok_or("normal capture parent")?
        .join("target");
    if canonical != executable || !canonical.starts_with(&target) {
        return Err("normal test executable must be in this private target".into());
    }
    fn metadata(m: &fs::Metadata) -> [String; 9] {
        [
            m.dev().to_string(),
            m.ino().to_string(),
            m.mode().to_string(),
            m.uid().to_string(),
            m.gid().to_string(),
            m.nlink().to_string(),
            m.len().to_string(),
            (i128::from(m.mtime()) * 1_000_000_000 + i128::from(m.mtime_nsec())).to_string(),
            (i128::from(m.ctime()) * 1_000_000_000 + i128::from(m.ctime_nsec())).to_string(),
        ]
    }
    let named = fs::symlink_metadata(&canonical).map_err(|e| e.to_string())?;
    if !named.is_file() || named.len() > 64 * 1024 * 1024 || named.mode() & 0o111 == 0 {
        return Err("normal test executable file bound".into());
    }
    let mut file = fs::File::open(&canonical).map_err(|e| e.to_string())?;
    let before = metadata(&file.metadata().map_err(|e| e.to_string())?);
    if before != metadata(&named) {
        return Err("normal test executable changed at open".into());
    }
    let digest = codex_hepta_types::Digest32::of_reader(&mut file, 64 * 1024 * 1024)
        .map_err(|e| format!("normal test executable digest: {e}"))?;
    if before != metadata(&file.metadata().map_err(|e| e.to_string())?)
        || before != metadata(&fs::symlink_metadata(&canonical).map_err(|e| e.to_string())?)
    {
        return Err("normal test executable changed during read".into());
    }
    let raw = format!(
        "{{\"schema\":\"hepta.ndu.hia-counted.normal-test-executable.v1\",\"path\":{},\"bytes\":{},\"sha256\":\"{}\",\"metadata_decimal\":[{}],\"pid\":{},\"test\":\"riccati_numeric_port::tests::counted_port_preserves_full_rows_mean_extra_and_shared_work\"}}\n",
        quoted(
            canonical
                .to_str()
                .ok_or("non-UTF8 normal test executable")?
        ),
        named.len(),
        digest,
        before
            .iter()
            .map(|s| quoted(s))
            .collect::<Vec<_>>()
            .join(","),
        std::process::id(),
    );
    save(&root, "TEST_EXECUTABLE_WITNESS.json", raw.as_bytes())
}
