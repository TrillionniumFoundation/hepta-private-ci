//! Linux qualification host: one bounded result slot, explicit directory sync,
//! original native bytes, and separate producer/readback processes.

use super::*;
use std::io::Read;

pub enum Publication {
    Durable,
    LostBeforeSync,
}

const RESULT_FILE: &str = "MEM_RESULT.bin";

fn private_directory(root: &Path) -> Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new().mode(0o700).create(root)?;
        File::open(root.parent().ok_or("result parent directory")?)?.sync_all()?;
        Ok(())
    }
    #[cfg(not(unix))]
    {
        let _ = root;
        Err("directory-sync qualification is explicitly Linux-only".into())
    }
}

fn replace_body(material: &CellMemResultMaterialV1, input: &[u8], commit: &[u8]) -> Vec<u8> {
    let mut bytes = material.as_bytes()[..80].to_vec();
    bytes.extend_from_slice(&(input.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&(commit.len() as u32).to_be_bytes());
    bytes.extend_from_slice(input);
    bytes.extend_from_slice(commit);
    let digest = Digest32::of_bytes(&bytes);
    bytes.extend_from_slice(digest.as_array());
    bytes
}

pub fn reject(root: &Path) -> Result<Value> {
    let mut journal = open(root, false)?;
    let material = read_material(root)?;
    let bytes = material.as_bytes();
    let input_size = u32::from_be_bytes(bytes[80..84].try_into()?) as usize;
    let input = &bytes[88..88 + input_size];
    let commit = &bytes[88 + input_size..bytes.len() - 32];
    let mut corrupt = bytes.to_vec();
    let last = corrupt.len() - 1;
    corrupt[last] ^= 1;
    let text = std::str::from_utf8(input)?;
    if !text.contains("\"epoch\":1") {
        return Err("frozen writer epoch fixture".into());
    }
    let wrong_input = text.replacen("\"epoch\":1", "\"epoch\":2", 1);
    let bad_status = std::str::from_utf8(commit)?.replacen("\"status\":88", "\"status\":0", 1);
    let mut other_header = bytes.to_vec();
    other_header[16] ^= 1;
    let end = other_header.len() - 32;
    let digest = Digest32::of_bytes(&other_header[..end]);
    other_header[end..].copy_from_slice(digest.as_array());
    let before = disk_state(root, &journal)?;
    let mut errors = Vec::new();
    for (label, bytes) in [
        ("damaged_material", corrupt),
        (
            "changed_complete_input",
            replace_body(&material, wrong_input.as_bytes(), commit),
        ),
        (
            "changed_original_status",
            replace_body(&material, input, bad_status.as_bytes()),
        ),
        ("other_header", other_header),
    ] {
        let result = CellMemResultMaterialV1::decode(&bytes)
            .and_then(|candidate| journal.commit_mem_readback(&candidate));
        let Err(error) = result else {
            return Err("invalid retained material committed".into());
        };
        if disk_state(root, &journal)? != before {
            return Err("rejected material wrote owner state".into());
        }
        errors.push(json!({"case": label, "error": format!("{error:?}"), "writes": 0}));
    }
    let other_root = root.join("OTHER_OWNER");
    private_directory(&other_root)?;
    let file = |name| -> std::io::Result<File> {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(other_root.join(name))
    };
    let witness = FileAnchorWitnessStore::open(
        file("witness")?,
        JournalScope {
            scope_digest: d("other-result-owner"),
            objective_digest: d("functional-qualification"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 64,
    )?;
    let mut other = CellOwnerJournalV1::open_heterogeneous(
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
                source_frontier: d("other-mem-frontier"),
                writer_epoch: 1,
            }),
        ],
        /*max_records*/ 64,
    )?;
    let other_before = disk_state(&other_root, &other)?;
    let Err(error) = other.commit_mem_readback(&material) else {
        return Err("cross-owner material committed".into());
    };
    if disk_state(&other_root, &other)? != other_before || disk_state(root, &journal)? != before {
        return Err("cross-owner rejection changed state".into());
    }
    errors.push(json!({"case": "other_logical_owner", "error": format!("{error:?}"), "writes": 0}));
    let result = json!({"status": "PASS", "phase": "result-reject", "native_calls": 0,
        "model_acquire_calls": 0, "mem_commits": 0, "rejections": errors, "state": state(&journal)?});
    save(root, "RESULT_REJECT.json", &result)?;
    Ok(result)
}

pub enum DuplicateState {
    Completed,
    NewPending,
}

pub fn commit(root: &Path) -> Result<Value> {
    let mut journal = open(root, false)?;
    let material = read_material(root)?;
    let producer: Value = serde_json::from_slice(&fs::read(root.join("RESULT_PRODUCER.json"))?)?;
    if journal.pending_mem(&scope("mem")?)?.is_none() {
        return Err("first readback requires original pending".into());
    }
    let before = fs::read(root.join("journal"))?;
    let receipt = journal.commit_mem_readback(&material)?;
    let after = fs::read(root.join("journal"))?;
    let payload_size = u32::from_be_bytes(material.as_bytes()[84..88].try_into()?) as usize;
    if receipt_value(&receipt) != producer["expected_receipt"]
        || journal.mem_snapshot(&scope("mem")?)? != receipt.after
        || journal.pending_mem(&scope("mem")?)?.is_some()
        || !after.starts_with(&before)
        || after.len() != before.len() + payload_size + 36
    {
        return Err("cold readback did not consume exactly the retained result".into());
    }
    let result = json!({"status": "PASS", "phase": "result-commit", "native_calls": 0,
        "model_acquire_calls": 0, "mem_commits": 1, "receipt": receipt_value(&receipt), "state": state(&journal)?});
    save(root, "RESULT_COMMIT.json", &result)?;
    Ok(result)
}

pub fn duplicate(root: &Path, expected: DuplicateState) -> Result<Value> {
    let mut journal = open(root, false)?;
    let material = read_material(root)?;
    let original: Value = serde_json::from_slice(&fs::read(root.join("RESULT_COMMIT.json"))?)?;
    let pending = journal.pending_mem(&scope("mem")?)?;
    let (phase, filename) = match expected {
        DuplicateState::Completed if pending.is_none() => {
            ("result-duplicate", "RESULT_DUPLICATE.json")
        }
        DuplicateState::NewPending
            if pending
                .as_ref()
                .is_some_and(|p| p.operation_id.as_str() == "retained-next-pending") =>
        {
            ("result-duplicate-pending", "RESULT_DUPLICATE_PENDING.json")
        }
        DuplicateState::Completed | DuplicateState::NewPending => {
            return Err("duplicate pending fixture mismatch".into());
        }
    };
    let before = disk_state(root, &journal)?;
    let receipt = journal.commit_mem_readback(&material)?;
    if receipt_value(&receipt) != original["receipt"] || disk_state(root, &journal)? != before {
        return Err(
            "duplicate changed original receipt/current state/pending/witness/journal".into(),
        );
    }
    let result = json!({"status": "PASS", "phase": phase, "native_calls": 0, "model_acquire_calls": 0,
        "mem_commits": 0, "receipt": receipt_value(&receipt), "state": state(&journal)?,
        "current_state_pending_witness_journal_unchanged": true});
    save(root, filename, &result)?;
    Ok(result)
}

pub fn advance(root: &Path) -> Result<Value> {
    let mut journal = open(root, false)?;
    let sparse_receipt = sparse(&mut journal, "after-result", /*now*/ 20)?;
    let input = request(&journal, "retained-next-pending", CellMemActionV1::Hold)?;
    let CellMemStepEntryV1::Ready(ready) = journal.prepare_mem(input)? else {
        return Err("next pending replay".into());
    };
    let _never_dispatched = journal.admit_mem(*ready)?;
    let result = json!({"status": "PASS", "phase": "result-advance", "native_calls": 0,
        "mem_commits": 0, "fixture_inference_calls": 1,
        "sparse_fixture_receipt": format!("{sparse_receipt:?}"), "state": state(&journal)?});
    save(root, "RESULT_ADVANCE.json", &result)?;
    Ok(result)
}

pub fn loss_cold(root: &Path) -> Result<Value> {
    let mut journal = open(root, false)?;
    let original: Value =
        serde_json::from_slice(&fs::read(root.join("RESULT_LOSS_PRODUCER.json"))?)?;
    let before = disk_state(root, &journal)?;
    let pending = journal
        .pending_mem(&scope("mem")?)?
        .ok_or("lost result has no pending")?;
    if read_material(root).is_ok()
        || state(&journal)? != original["state"]
        || !matches!(
            journal.prepare_mem(pending),
            Err(CellExecutionError::InferencePending)
        )
        || journal.reset_mem_at_frontier(&scope("mem")?, d("replacement"), /*epoch*/ 2)
            != Err(CellExecutionError::InferencePending)
        || disk_state(root, &journal)? != before
    {
        return Err("missing material incorrectly authorized recovery or redispatch".into());
    }
    let result = json!({"status": "PASS", "phase": "result-loss-cold", "native_calls": 0,
        "model_acquire_calls": 0, "mem_commits": 0, "state": state(&journal)?,
        "recovery": "durable pending only; no admitted complete result; no redispatch"});
    save(root, "RESULT_LOSS_COLD.json", &result)?;
    Ok(result)
}

fn snapshot_value(snapshot: &CellMemSnapshotV1) -> Value {
    json!({"scope": {"agent": snapshot.scope.agent_id.as_str(), "cell": snapshot.scope.cell_id.as_str(),
        "run": snapshot.scope.run_id.as_str(), "principal": snapshot.scope.principal_digest.as_array()},
        "definition": snapshot.definition_digest.as_array(), "frontier": snapshot.source_frontier.as_array(),
        "writer_epoch": snapshot.writer_epoch, "revision": snapshot.revision,
        "checkpoint": snapshot.checkpoint.encode().as_slice()})
}

fn receipt_value(receipt: &CellMemReceiptV1) -> Value {
    json!({"operation": receipt.operation_id.as_str(), "digest": receipt.operation_digest.as_array(),
        "before": snapshot_value(&receipt.before), "after": snapshot_value(&receipt.after),
        "native_calls": receipt.native_calls, "dispatch_wall_nanos": receipt.dispatch_wall_nanos})
}

fn disk_state(
    root: &Path,
    journal: &CellOwnerJournalV1<FileAnchorWitnessStore>,
) -> Result<(Value, Vec<u8>, Vec<u8>)> {
    Ok((
        state(journal)?,
        fs::read(root.join("journal"))?,
        fs::read(root.join("witness"))?,
    ))
}

fn read_material(root: &Path) -> Result<CellMemResultMaterialV1> {
    let mut bytes = Vec::new();
    File::open(root.join(RESULT_FILE))?
        .take(MAX_CELL_MEM_RESULT_BYTES_V1 as u64 + 1)
        .read_to_end(&mut bytes)?;
    Ok(CellMemResultMaterialV1::decode(&bytes)?)
}

fn expected_receipt(
    input: &CellMemStepInputV1,
    material: &CellMemResultMaterialV1,
) -> Result<CellMemReceiptV1> {
    // Qualification oracle consumes the last two actual READ frames, without
    // generating expected native output or calling the owner's private decoder.
    let bytes = material.as_bytes();
    let input_size = u32::from_be_bytes(bytes[80..84].try_into()?) as usize;
    let commit: Value = serde_json::from_slice(&bytes[89 + input_size..bytes.len() - 32])?;
    let returns = commit["returns"].as_array().ok_or("result frames")?;
    if returns.len() != 5 {
        return Err("empty-first WRITE must return five frames".into());
    }
    let mut pair = input.snapshot.checkpoint.encode();
    let revision = u64::from_le_bytes(pair[8..16].try_into()?)
        .checked_add(1)
        .ok_or("macro overflow")?;
    pair[8..16].copy_from_slice(&revision.to_le_bytes());
    pair[16..24].copy_from_slice(&input.macro_sequence.to_le_bytes());
    for (slot, frame) in returns[returns.len() - 2..].iter().enumerate() {
        let output: Vec<u8> = serde_json::from_value(frame["output"].clone())?;
        if frame["status"] != 88 || output.len() != 88 {
            return Err("actual READ frame".into());
        }
        pair[24 + 68 * slot..92 + 68 * slot].copy_from_slice(&output[16..84]);
    }
    let mut after = input.snapshot.clone();
    after.revision += 1;
    after.checkpoint = CellMemPairStateV1::decode(&pair, &mem_definition()?)?;
    Ok(CellMemReceiptV1 {
        operation_id: input.operation_id.clone(),
        operation_digest: input.digest(),
        before: input.snapshot.clone(),
        after,
        native_calls: returns.len(),
        dispatch_wall_nanos: commit["elapsed"]
            .as_u64()
            .ok_or("original host wall time")?,
    })
}

pub fn produce(
    root: &Path,
    script: &Path,
    library: &Path,
    publication: Publication,
) -> Result<Value> {
    if !cfg!(target_os = "linux") {
        return Err("directory-sync qualification is explicitly Linux-only".into());
    }
    private_directory(root)?;
    let mut journal = open(root, true)?;
    // This new run owns exactly one sidecar slot with a 16 KiB logical budget.
    // There is no overwrite/reuse path or unbounded result-retention directory.
    let mut slot = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(RESULT_FILE))?;
    let mut native = NativePort::new(
        script,
        library,
        &root.join("NATIVE.jsonl"),
        library_digest()?,
        /*fault*/ false,
    )?;
    slot.sync_all()?;
    File::open(root)?.sync_all()?;
    let sparse_receipt = sparse(&mut journal, "before-result", /*now*/ 10)?;
    let input = request(&journal, "retained-native-write", CellMemActionV1::Write(0))?;
    let CellMemStepEntryV1::Ready(ready) = journal.prepare_mem(input.clone())? else {
        return Err("unexpected replay".into());
    };
    let admitted = journal.admit_mem(*ready)?;
    let before = disk_state(root, &journal)?;
    let proposal = run_cell_mem(admitted, &mut native)?;
    let material = journal.seal_mem_result(&proposal)?;
    if native.calls != 5 || disk_state(root, &journal)? != before {
        return Err("native/seal changed committed owner state".into());
    }
    let (phase, filename, expected, persisted) = match publication {
        Publication::Durable => {
            if material.as_bytes().len() > MAX_CELL_MEM_RESULT_BYTES_V1 {
                return Err("result slot capacity".into());
            }
            slot.write_all(material.as_bytes())?;
            slot.sync_all()?;
            let expected = receipt_value(&expected_receipt(&input, &material)?);
            ("result-produce", "RESULT_PRODUCER.json", expected, true)
        }
        Publication::LostBeforeSync => {
            // Do not retain the original host wall time or result bytes anywhere
            // else. Raw f0 trace is audit evidence, not an admitted result codec.
            (
                "result-loss-produce",
                "RESULT_LOSS_PRODUCER.json",
                Value::Null,
                false,
            )
        }
    };
    let result = json!({"status": "PASS", "phase": phase, "native_calls": native.calls,
        "native_ns": native.native_ns, "state": state(&journal)?, "expected_receipt": expected,
        "result_persisted": persisted, "result_bytes": slot.metadata()?.len(),
        "reserved_result_slots": 1, "reserved_result_bytes": MAX_CELL_MEM_RESULT_BYTES_V1,
        "directory_sync_completed_before_admission": true, "mem_commits": 0,
        "sparse_fixture_receipt": format!("{sparse_receipt:?}"), "library_sha256": LIBRARY_SHA});
    save(root, filename, &result)?;
    Ok(result)
}
