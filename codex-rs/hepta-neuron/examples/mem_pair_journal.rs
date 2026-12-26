//! Real mixed-owner qualification exit. MEM uses the frozen HIA shared library;
//! Sparse uses its real transition and an explicitly declared model fixture.
//! Run live, cold, reject, reject-cold in separate processes and fresh run dirs.

#[path = "mem_pair_journal/native_port.rs"]
mod native_port;
#[path = "mem_pair_journal/result_readback.rs"]
mod result_readback;
#[path = "mem_pair_journal/sparse_fixture.rs"]
mod sparse_fixture;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use native_port::NativePort;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::Path;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const LIBRARY_SHA: &str = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8";

fn d(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn id(text: &str) -> Result<StableId> {
    Ok(StableId::new(text)?)
}
fn scope(run: &str) -> Result<CellScopeV1> {
    Ok(CellScopeV1 {
        agent_id: id("qualification-agent")?,
        cell_id: id("cell")?,
        run_id: id(run)?,
        principal_digest: d("qualification-principal"),
    })
}
fn library_digest() -> Result<Digest32> {
    let mut bytes = [0; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&LIBRARY_SHA[2 * index..2 * index + 2], 16)?;
    }
    Ok(Digest32::from_array(bytes))
}
fn mem_definition() -> Result<CellMemDefinitionV1> {
    Ok(CellMemDefinitionV1 {
        cell_id: id("cell")?,
        library_digest: library_digest()?,
        generations: [7, 9],
    })
}
fn open(root: &Path, create: bool) -> Result<CellOwnerJournalV1<FileAnchorWitnessStore>> {
    let file = |name| -> std::io::Result<File> {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(create)
            .open(root.join(name))
    };
    let witness = FileAnchorWitnessStore::open(
        file("witness")?,
        JournalScope {
            scope_digest: d("mixed-native-owner"),
            objective_digest: d("functional-qualification"),
        },
        Generation::new(1)?,
        64,
    )?;
    Ok(CellOwnerJournalV1::open_heterogeneous(
        file("journal")?,
        witness,
        vec![
            CellJournalPartitionV2::Sparse(CellJournalPartitionV1 {
                scope: scope("sparse")?,
                definition: sparse_fixture::definition()?,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }),
            CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
                scope: scope("mem")?,
                definition: mem_definition()?,
                source_frontier: d("mem-frontier"),
                writer_epoch: 1,
            }),
        ],
        64,
    )?)
}
fn save(root: &Path, name: &str, value: &Value) -> Result<()> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(name))?;
    file.write_all(&serde_json::to_vec_pretty(value)?)?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    Ok(())
}
fn state(journal: &CellOwnerJournalV1<FileAnchorWitnessStore>) -> Result<Value> {
    let mem = journal.mem_snapshot(&scope("mem")?)?;
    let registers = mem.checkpoint.registers()?;
    Ok(json!({
        "mem_checkpoint": mem.checkpoint.encode().as_slice(),
        "mem_snapshot": format!("{mem:?}"),
        "registers": registers.map(|r| json!({"generation": r.generation, "epoch": r.memory_epoch,
            "revision": r.revision, "sequence": r.request_sequence, "present": r.present, "value_q24": r.value_q24})),
        "pending": format!("{:?}", journal.pending_mem(&scope("mem")?)?),
        "sparse_snapshot": format!("{:?}", journal.snapshot(&scope("sparse")?)?),
    }))
}
fn request(
    journal: &CellOwnerJournalV1<FileAnchorWitnessStore>,
    op: &str,
    action: CellMemActionV1,
) -> Result<CellMemStepInputV1> {
    let snapshot = journal.mem_snapshot(&scope("mem")?)?;
    Ok(CellMemStepInputV1 {
        operation_id: id(op)?,
        macro_sequence: snapshot.checkpoint.macro_sequence() + 1,
        snapshot,
        action,
    })
}
fn sparse(
    journal: &mut CellOwnerJournalV1<FileAnchorWitnessStore>,
    op: &str,
    now: u64,
) -> Result<CellDecisionReceiptV1> {
    let ready = prepare_cell_step(
        &sparse_fixture::definition()?,
        journal,
        &sparse_fixture::Encoder,
        sparse_fixture::input(op, now)?,
        now,
    )?;
    let inferred = infer_cell(ready, journal, &mut sparse_fixture::Model, now + 1)?;
    Ok(commit_cell_step(
        journal,
        decide_cell(inferred, now + 2)?,
        now + 3,
    )?)
}

fn live(root: &Path, script: &Path, library: &Path) -> Result<Value> {
    fs::create_dir(root)?;
    let mut journal = open(root, true)?;
    let first_sparse = sparse(&mut journal, "shared-operation", 10)?;
    let mut native = NativePort::new(
        script,
        library,
        &root.join("NATIVE.jsonl"),
        library_digest()?,
        false,
    )?;
    let mut receipts = Vec::new();
    for (op, action, expected_values, expected_present, expected_calls) in [
        ("shared-operation", CellMemActionV1::Hold, [0, 0], false, 2),
        ("write-zero", CellMemActionV1::Write(0), [0, 0], true, 5),
        (
            "write-negative",
            CellMemActionV1::Write(-(8 << 24)),
            [0, -(8 << 24)],
            true,
            4,
        ),
        ("hold", CellMemActionV1::Hold, [0, -(8 << 24)], true, 2),
        ("reset", CellMemActionV1::Reset, [0, 0], false, 4),
        (
            "write-positive",
            CellMemActionV1::Write(8 << 24),
            [8 << 24, 8 << 24],
            true,
            5,
        ),
    ] {
        let before_calls = native.calls;
        let input = request(&journal, op, action)?;
        let CellMemStepEntryV1::Ready(ready) = journal.prepare_mem(input)? else {
            return Err("unexpected replay".into());
        };
        let admitted = journal.admit_mem(*ready)?;
        let receipt = journal.commit_mem(run_cell_mem(admitted, &mut native)?)?;
        if receipt
            .after
            .checkpoint
            .registers()?
            .map(|r| (r.value_q24, r.present))
            != expected_values.map(|v| (v, expected_present))
            || native.calls - before_calls != expected_calls
        {
            return Err("actual native MEM result differs from the literal action oracle".into());
        }
        receipts.push(json!({"operation": op, "digest": receipt.operation_digest.as_array(), "receipt": format!("{receipt:?}")}));
    }
    let last_sparse = sparse(&mut journal, "later-sparse", 20)?;
    let result = json!({"schema": "hepta.cell.mixed-owner-native.v1", "status": "PASS",
        "phase": "live", "state": state(&journal)?, "mem_receipts": receipts,
        "sparse_receipts": [format!("{first_sparse:?}"), format!("{last_sparse:?}")],
        "native_calls": native.calls, "native_ns": native.native_ns, "library_sha256": LIBRARY_SHA,
        "sparse_model": "declared bounded fixture; not a native inference call"});
    save(root, "LIVE_RESULT.json", &result)?;
    Ok(result)
}

fn cold(root: &Path) -> Result<Value> {
    let journal = open(root, false)?;
    let live: Value = serde_json::from_slice(&fs::read(root.join("LIVE_RESULT.json"))?)?;
    if state(&journal)? != live["state"] {
        return Err("cold state differs from live state".into());
    }
    for binding in live["mem_receipts"]
        .as_array()
        .ok_or("missing receipt bindings")?
    {
        let operation = id(binding["operation"].as_str().ok_or("operation type")?)?;
        let digest = Digest32::from_array(serde_json::from_value(binding["digest"].clone())?);
        let receipt = journal
            .lookup_mem(&scope("mem")?, &operation, digest)?
            .ok_or("missing cold MEM receipt")?;
        if json!(format!("{receipt:?}")) != binding["receipt"] {
            return Err("cold MEM receipt differs".into());
        }
    }
    for (index, (op, now)) in [("shared-operation", 10), ("later-sparse", 20)]
        .into_iter()
        .enumerate()
    {
        let entry = enter_cell_step(
            &sparse_fixture::definition()?,
            &journal,
            &sparse_fixture::Encoder,
            sparse_fixture::input(op, now)?,
            1000,
        )?;
        let CellStepEntryV1::Replayed(receipt) = entry else {
            return Err("cold Sparse was prepared again".into());
        };
        if json!(format!("{receipt:?}")) != live["sparse_receipts"][index] {
            return Err("cold Sparse receipt differs".into());
        }
    }
    let result = json!({"status": "PASS", "phase": "cold", "native_calls": 0, "state": state(&journal)?,
        "checked_mem_receipts": 6, "checked_sparse_receipts": 2});
    save(root, "COLD_RESULT.json", &result)?;
    Ok(result)
}

fn reject(root: &Path, script: &Path, library: &Path) -> Result<Value> {
    fs::create_dir(root)?;
    let mut journal = open(root, true)?;
    let input = request(&journal, "bad-return", CellMemActionV1::Write(7))?;
    let before = input.snapshot.clone();
    let CellMemStepEntryV1::Ready(ready) = journal.prepare_mem(input.clone())? else {
        return Err("unexpected replay".into());
    };
    let admitted = journal.admit_mem(*ready)?;
    let admitted_bytes = fs::read(root.join("journal"))?;
    let mut native = NativePort::new(
        script,
        library,
        &root.join("NATIVE.jsonl"),
        library_digest()?,
        true,
    )?;
    if !matches!(
        run_cell_mem(admitted, &mut native),
        Err(CellExecutionError::StateTransitionRejected)
    ) || native.calls != 1
        || journal.mem_snapshot(&scope("mem")?)? != before
        || journal.pending_mem(&scope("mem")?)? != Some(input)
        || fs::read(root.join("journal"))? != admitted_bytes
    {
        return Err("native error did not leave exactly one unchanged pending intent".into());
    }
    let result = json!({"status": "PASS", "phase": "reject", "native_calls": native.calls,
        "native_ns": native.native_ns, "state": state(&journal)?, "commits": 0,
        "fault": "after recording actual HIA output, flip byte 0 before owner validation"});
    save(root, "REJECT_RESULT.json", &result)?;
    Ok(result)
}

fn reject_cold(root: &Path) -> Result<Value> {
    let mut journal = open(root, false)?;
    let old: Value = serde_json::from_slice(&fs::read(root.join("REJECT_RESULT.json"))?)?;
    let before = fs::read(root.join("journal"))?;
    if state(&journal)? != old["state"] {
        return Err("cold pending state differs".into());
    }
    let pending = journal
        .pending_mem(&scope("mem")?)?
        .ok_or("missing pending intent")?;
    if !matches!(
        journal.prepare_mem(pending),
        Err(CellExecutionError::InferencePending)
    ) || journal.reset_mem_at_frontier(&scope("mem")?, d("replacement"), 2)
        != Err(CellExecutionError::InferencePending)
        || fs::read(root.join("journal"))? != before
    {
        return Err("cold failure reconstructed unauthorized dispatch permission".into());
    }
    let result = json!({"status": "PASS", "phase": "reject-cold", "native_calls": 0,
        "state": state(&journal)?, "commits": 0, "recovery": "retained pending intent; no abort or redispatch"});
    save(root, "REJECT_COLD_RESULT.json", &result)?;
    Ok(result)
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 5 {
        return Err("usage: mem_pair_journal PHASE RUN_DIR PYTHON_BRIDGE FROZEN_LIBRARY".into());
    }
    let root = Path::new(&args[2]);
    let result = match args[1].as_str() {
        "result-produce" => result_readback::produce(
            root,
            Path::new(&args[3]),
            Path::new(&args[4]),
            result_readback::Publication::Durable,
        )?,
        "result-reject" => result_readback::reject(root)?,
        "result-commit" => result_readback::commit(root)?,
        "result-duplicate" => {
            result_readback::duplicate(root, result_readback::DuplicateState::Completed)?
        }
        "result-advance" => result_readback::advance(root)?,
        "result-duplicate-pending" => {
            result_readback::duplicate(root, result_readback::DuplicateState::NewPending)?
        }
        "result-loss-produce" => result_readback::produce(
            root,
            Path::new(&args[3]),
            Path::new(&args[4]),
            result_readback::Publication::LostBeforeSync,
        )?,
        "result-loss-cold" => result_readback::loss_cold(root)?,
        "live" => live(root, Path::new(&args[3]), Path::new(&args[4]))?,
        "cold" => cold(root)?,
        "reject" => reject(root, Path::new(&args[3]), Path::new(&args[4]))?,
        "reject-cold" => reject_cold(root)?,
        _ => return Err("unknown qualification phase".into()),
    };
    println!(
        "{}",
        serde_json::to_string(
            &json!({"phase": result["phase"], "status": result["status"],
        "native_calls": result["native_calls"], "result_directory": root})
        )?
    );
    Ok(())
}
