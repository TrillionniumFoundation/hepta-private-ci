//! The original CJ04 owner, material codec and witnessed receipt APIs.

use super::Result;
use super::protocol::hex;
use super::transport::save;
use super::transport::save_json;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::fs::OpenOptions;
use std::path::Path;

pub type Journal = CellOwnerJournalV1<FileAnchorWitnessStore>;
pub const LIBRARY_SHA: &str = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8";
pub const BRIDGE_SHA: &str = "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38";

pub fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
pub fn id(text: &str) -> Result<StableId> {
    Ok(StableId::new(text)?)
}
pub fn library_digest() -> Result<Digest32> {
    Ok(Digest32::from_array(
        super::protocol::unhex(LIBRARY_SHA)?
            .try_into()
            .map_err(|_| "library identity extent")?,
    ))
}
pub fn scope() -> Result<CellScopeV1> {
    Ok(CellScopeV1 {
        agent_id: id("h12-mem-research-host")?,
        cell_id: id("pair")?,
        run_id: id("three-stage-frozen-v1")?,
        principal_digest: digest("numerical-research-not-effect-authority"),
    })
}

pub enum OpenMode {
    Fresh,
    Existing,
}
pub fn open(root: &Path, mode: OpenMode) -> Result<Journal> {
    let create = matches!(mode, OpenMode::Fresh);
    let file = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(create)
            .open(root.join(name))
    };
    let witness = FileAnchorWitnessStore::open(
        file("witness")?,
        JournalScope {
            scope_digest: digest("h12-real-mem-sequential-v1"),
            objective_digest: digest("three-stage-error-plus-microcalls"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 64,
    )?;
    Ok(CellOwnerJournalV1::open_heterogeneous(
        file("journal")?,
        witness,
        vec![CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
            scope: scope()?,
            definition: CellMemDefinitionV1 {
                cell_id: id("pair")?,
                library_digest: library_digest()?,
                generations: [7, 9],
            },
            source_frontier: digest("frozen-model-and-visible-prefix-v1"),
            writer_epoch: 1,
        })],
        /*max_records*/ 64,
    )?)
}

pub fn snapshot(value: &CellMemSnapshotV1) -> Value {
    json!({"scope": format!("{:?}", value.scope), "definition": hex(value.definition_digest.as_array()),
        "frontier": hex(value.source_frontier.as_array()), "writer_epoch": value.writer_epoch,
        "revision": value.revision, "checkpoint_hex": hex(&value.checkpoint.encode())})
}
pub fn receipt(value: &CellMemReceiptV1) -> Value {
    json!({"operation_id": value.operation_id.as_str(), "operation_digest": hex(value.operation_digest.as_array()),
        "before": snapshot(&value.before), "after": snapshot(&value.after), "native_calls": value.native_calls,
        "dispatch_wall_nanos": value.dispatch_wall_nanos})
}
pub fn witnessed(value: &CellMemWitnessedCheckpointV1) -> Value {
    json!({"header_digest": hex(value.journal_header_digest.as_array()),
        "shared_frame_anchor": {"sequence": value.shared_frame_anchor.sequence,
            "checkpoint_digest": hex(value.shared_frame_anchor.checkpoint_digest.as_array())},
        "snapshot": snapshot(&value.partition_snapshot), "receipt": receipt(&value.receipt)})
}
pub fn state(journal: &Journal) -> Result<Value> {
    Ok(
        json!({"snapshot": snapshot(&journal.mem_snapshot(&scope()?)?),
        "pending": format!("{:?}", journal.pending_mem(&scope()?)?)}),
    )
}

pub fn commit(
    journal: &mut Journal,
    root: &Path,
    input: CellMemStepInputV1,
    native: &mut impl CellMemNativePortV1,
) -> Result<CellMemReceiptV1> {
    let (action_tag, value_q24) = match input.action {
        CellMemActionV1::Hold => (0, 0),
        CellMemActionV1::Write(value) => (1, value),
        CellMemActionV1::Reset => (2, 0),
    };
    save_json(
        &root.join("MEM_INPUT.json"),
        &json!({"operation_id": input.operation_id.as_str(),
        "operation_digest": hex(input.digest().as_array()), "snapshot": snapshot(&input.snapshot),
        "macro_sequence": input.macro_sequence, "action_tag": action_tag, "value_q24": value_q24}),
    )?;
    let CellMemStepEntryV1::Ready(prepared) = journal.prepare_mem(input)? else {
        return Err("fresh closed-loop operation unexpectedly replayed".into());
    };
    let admitted = journal.admit_mem(*prepared)?;
    save_json(&root.join("ADMITTED.json"), &state(journal)?)?;
    let owner_root = root.parent().ok_or("phase parent")?;
    for name in ["journal", "witness"] {
        save(
            &root.join(format!("ADMITTED.{name}")),
            &std::fs::read(owner_root.join(name))?,
        )?;
    }
    let proposal = run_cell_mem(admitted, native)?;
    let material = journal.seal_mem_result(&proposal)?;
    save(&root.join("MEM_RESULT.bin"), material.as_bytes())?;
    let committed = journal.commit_mem(proposal)?;
    // Exact retained-result replay must be read-only and byte-identical.
    let before = [
        std::fs::read(owner_root.join("journal"))?,
        std::fs::read(owner_root.join("witness"))?,
    ];
    let replay = journal.commit_mem_readback(&material)?;
    if replay != committed
        || before
            != [
                std::fs::read(owner_root.join("journal"))?,
                std::fs::read(owner_root.join("witness"))?,
            ]
    {
        return Err("exact readback changed receipt or durable bytes".into());
    }
    for (name, bytes) in ["journal", "witness"].into_iter().zip(before) {
        save(&root.join(format!("COMMITTED.{name}")), &bytes)?;
    }
    let observed = journal.witnessed_mem_checkpoint(
        &scope()?,
        &committed.operation_id,
        committed.operation_digest,
    )?;
    save_json(
        &root.join("COMMITTED.json"),
        &json!({"receipt": receipt(&committed),
        "witnessed": witnessed(&observed), "readback_native_calls": 0}),
    )?;
    Ok(committed)
}

pub fn cold(root: &Path) -> Result<Value> {
    let before = [
        std::fs::read(root.join("journal"))?,
        std::fs::read(root.join("witness"))?,
    ];
    let journal = open(root, OpenMode::Existing)?;
    let actual = state(&journal)?;
    let expected: Value = serde_json::from_slice(&std::fs::read(root.join("FINAL_STATE.json"))?)?;
    if actual != expected {
        return Err("cold complete owner state differs".into());
    }
    let mut receipts = 0;
    for phase in ["setup", "stage-0", "stage-1", "stage-2"] {
        let path = root.join(phase).join("COMMITTED.json");
        if !path.is_file() {
            continue;
        }
        let prior: Value = serde_json::from_slice(&std::fs::read(path)?)?;
        let r = &prior["receipt"];
        let operation = id(r["operation_id"].as_str().ok_or("retained operation")?)?;
        let digest = Digest32::from_array(
            super::protocol::unhex(r["operation_digest"].as_str().ok_or("digest")?)?
                .try_into()
                .map_err(|_| "digest extent")?,
        );
        let found = journal
            .lookup_mem(&scope()?, &operation, digest)?
            .ok_or("cold receipt absent")?;
        if receipt(&found) != *r {
            return Err("cold full receipt differs".into());
        }
        if found.after == journal.mem_snapshot(&scope()?)?
            && journal.pending_mem(&scope()?)?.is_none()
        {
            let observed = journal.witnessed_mem_checkpoint(&scope()?, &operation, digest)?;
            if witnessed(&observed) != prior["witnessed"] {
                return Err("cold witness differs".into());
            }
        }
        receipts += 1;
    }
    if before
        != [
            std::fs::read(root.join("journal"))?,
            std::fs::read(root.join("witness"))?,
        ]
    {
        return Err("cold read wrote durable state".into());
    }
    Ok(json!({"status": "PASS", "state": actual, "receipts": receipts, "new_native_calls": 0}))
}
