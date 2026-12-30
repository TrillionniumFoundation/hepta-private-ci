// Literal offline-only drafts. The data codec below calls the existing
// AV_REDO parser, per-slot domain tag, native frame chain and separate
// FileAnchorWitnessStore. No inference, device or commerce API is involved.
use super::{
    E_OFFSET, HALF, REDO_MAGIC, SLOT_FILE, UNWRITTEN, frame, next_anchor, rd_tag, rd_unpack,
};
use crate::{AnchorWitnessStore, FileAnchorWitnessStore, JournalAnchor, JournalScope};
use codex_hepta_types::{Digest32, Generation};
use serde_json::{Value, json};
use std::fs::{File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};

type ResultD<T> = Result<T, &'static str>;
type Tag = [u8; 32];
const ROWS: usize = 120;
const EVENT: usize = 74; // op, stage, generation, commitment, chained event digest
const MAX_GEN: u64 = 32;
const DATA: u8 = 0xd7;
const MAGIC: &[u8] = b"hepta.fixture.local-draft/fashion-class-and-count-class/r1";
fn check(x: bool, why: &'static str) -> ResultD<()> {
    if x { Ok(()) } else { Err(why) }
}
fn io<T>(r: std::io::Result<T>) -> ResultD<T> {
    r.map_err(|_| "io_failure")
}
fn tag(kind: &[u8], g: u64, data: &[u8]) -> Tag {
    let mut b = MAGIC.to_vec();
    b.extend(kind);
    b.extend(g.to_be_bytes());
    b.extend(data);
    *Digest32::of_bytes(&b).as_array()
}
fn literal(rows: &[[u8; 2]]) -> ResultD<Vec<u8>> {
    check(
        rows.len() == ROWS && rows.iter().flatten().all(|&x| x < 10),
        "shape_or_range",
    )?;
    let mut v = vec![DATA, ROWS as u8, 2];
    for row in rows {
        v.extend(row)
    }
    Ok(v)
}
fn private() -> ResultD<()> {
    let dir = io(std::env::current_dir())?;
    let tmp = io(std::env::temp_dir().canonicalize())?;
    check(
        dir.parent() == Some(&tmp)
            && dir
                .file_name()
                .is_some_and(|v| v.to_string_lossy().starts_with("av-local-draft-"))
            && io(dir.metadata())?.mode() & 0o077 == 0,
        "private_directory_only",
    )?;
    for e in io(std::fs::read_dir("."))? {
        let f = io(e)?;
        let name = f.file_name();
        let s = name.to_str().ok_or("invalid_file")?;
        check(
            io(f.file_type())?.is_file()
                && io(f.metadata())?.nlink() == 1
                && (s == "owner"
                    || (1..=MAX_GEN)
                        .any(|n| s == format!("g{n}.pair") || s == format!("g{n}.witness"))),
            "invalid_file",
        )?;
    }
    Ok(())
}
fn open(name: &str, fresh: bool) -> ResultD<File> {
    let f = io(OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(fresh)
        .mode(0o600)
        .truncate(false)
        .open(name))?;
    check(
        io(f.metadata())?.nlink() == 1 && io(f.metadata())?.mode() & 0o077 == 0,
        "invalid_file",
    )?;
    Ok(f)
}
fn hold(f: &File) -> ResultD<()> {
    f.try_lock().map_err(|_| "writer_busy")
}
fn sync_dir() -> ResultD<()> {
    io(io(File::open("."))?.sync_all())
}
fn pause(name: &str, op: &str) {
    if op == name {
        println!("{}", json!({"barrier":name,"external_actions":0}));
        let _ = std::io::stdout().flush();
        loop {
            std::thread::park()
        }
    }
}
#[derive(Clone, Copy)]
struct Epoch {
    generation: u64,
    hash: Tag,
    phase: u8,
    snapshot: u8,
}
impl Epoch {
    fn ended(self) -> bool {
        matches!(self.phase, b'D' | b'X')
    }
    fn label(self) -> &'static str {
        match self.phase {
            b'P' => "Pending",
            b'A' => "Approved",
            b'C' => "Draft",
            b'D' => "Declined",
            b'X' => "Withdrawn",
            _ => "Invalid",
        }
    }
    fn matches(self, stage: u8) -> ResultD<()> {
        check(
            match self.phase {
                b'P' | b'D' => stage == 0,
                b'A' => stage <= 3,
                b'C' => stage == 3,
                b'X' => self.snapshot == stage,
                _ => false,
            },
            "owner_storage_disagreement",
        )
    }
}
struct Ledger {
    file: File,
    epochs: Vec<Epoch>,
    tip: Tag,
    count: usize,
}
impl Ledger {
    fn open(fresh: bool) -> ResultD<Self> {
        let mut file = open("owner", fresh)?;
        hold(&file)?;
        let n = io(file.metadata())?.len() as usize;
        check(
            n <= 4 * MAX_GEN as usize * EVENT && n % EVENT == 0 && fresh == (n == 0),
            "owner_shape",
        )?;
        let mut bytes = vec![0; n];
        io(file.read_exact(&mut bytes))?;
        let mut l = Self {
            file,
            epochs: vec![],
            tip: [0; 32],
            count: 0,
        };
        for row in bytes.chunks_exact(EVENT) {
            let ev = Epoch {
                generation: u64::from_be_bytes(row[2..10].try_into().map_err(|_| "owner_shape")?),
                hash: row[10..42].try_into().map_err(|_| "owner_shape")?,
                phase: row[0],
                snapshot: row[1],
            };
            let canon = l.append_state(ev)?;
            check(canon == row, "owner_digest")?;
        }
        // A complete owner frame may have reached the page cache before
        // its writer died. Reestablish durability before acting on it.
        if !fresh {
            io(l.file.sync_all())?;
        }
        Ok(l)
    }
    fn append_state(&mut self, ev: Epoch) -> ResultD<Vec<u8>> {
        let g = ev.generation;
        check((1..=MAX_GEN).contains(&g), "generation_range")?;
        if ev.phase == b'P' {
            check(
                ev.snapshot == 0
                    && g == 1 + self.epochs.len() as u64
                    && self.epochs.last().is_none_or(|e| e.ended()),
                "generation_held",
            )?;
            self.epochs.push(ev);
        } else {
            let prev = self.epochs.last_mut().ok_or("unknown_generation")?;
            check(
                prev.hash == ev.hash && prev.generation == g,
                "binding_mismatch",
            )?;
            check(
                match (prev.phase, ev.phase) {
                    (b'P', b'A' | b'D') => ev.snapshot == 0,
                    (b'A', b'C') => ev.snapshot == 3,
                    (b'A', b'X') => ev.snapshot <= 3,
                    (b'C', b'X') => ev.snapshot == 3,
                    _ => false,
                },
                "transition_denied",
            )?;
            *prev = ev;
        }
        let mut bytes = vec![ev.phase, ev.snapshot];
        bytes.extend(g.to_be_bytes());
        bytes.extend(ev.hash);
        let mut chain = self.tip.to_vec();
        chain.extend(&bytes);
        self.tip = tag(b"owner", g, &chain);
        bytes.extend(self.tip);
        self.count += 1;
        Ok(bytes)
    }
    fn record(&mut self, ev: Epoch) -> ResultD<()> {
        check(
            io(self.file.seek(SeekFrom::End(0)))? == self.count as u64 * EVENT as u64,
            "owner_changed",
        )?;
        let bytes = self.append_state(ev)?;
        io(self.file.write_all(&bytes))?;
        io(self.file.sync_all())?;
        io(self.file.seek(SeekFrom::End(-(EVENT as i64))))?;
        let mut a = [0; EVENT];
        io(self.file.read_exact(&mut a))?;
        check(a.as_slice() == bytes, "owner_readback")
    }
}
struct Pair {
    file: File,
    witness: FileAnchorWitnessStore,
    scope: JournalScope,
    gen_id: Generation,
    epoch: Epoch,
    header: Vec<u8>,
}
struct Observed {
    stage: u8,
    copy: Option<Vec<u8>>,
    head: Option<JournalAnchor>,
}
impl Pair {
    fn open(epoch: Epoch, fresh: bool) -> ResultD<Self> {
        let g = epoch.generation;
        let gen_id = Generation::new(g).map_err(|_| "generation_range")?;
        let scope = JournalScope {
            scope_digest: Digest32::of_bytes(&tag(b"scope", g, &epoch.hash)),
            objective_digest: Digest32::of_bytes(&tag(b"batch", g, &epoch.hash)),
        };
        let mut header = REDO_MAGIC.to_vec();
        header.extend(tag(b"header", g, &epoch.hash));
        let mut file = open(&format!("g{g}.pair"), fresh)?;
        hold(&file)?;
        let w = open(&format!("g{g}.witness"), fresh)?;
        if fresh {
            let mut bytes = header.clone();
            bytes.resize(SLOT_FILE, UNWRITTEN);
            io(file.write_all(&bytes))?;
            io(file.sync_all())?;
        } else {
            check(
                io(file.metadata())?.len() == SLOT_FILE as u64 && io(w.metadata())?.len() == 560,
                "storage_size",
            )?;
            io(file.sync_all())?;
        }
        let witness = FileAnchorWitnessStore::open_numeric_slots_fixture(w, scope, gen_id, fresh)
            .map_err(|_| "bad_witness")?;
        if fresh {
            sync_dir()?;
        }
        Ok(Self {
            file,
            witness,
            scope,
            gen_id,
            epoch,
            header,
        })
    }
    fn scan(&mut self, expected: Option<&[u8]>) -> ResultD<Observed> {
        check(
            io(self.file.metadata())?.len() == SLOT_FILE as u64,
            "storage_size",
        )?;
        let mut bytes = vec![0; SLOT_FILE];
        io(self.file.rewind())?;
        io(self.file.read_exact(&mut bytes))?;
        check(bytes.starts_with(&self.header), "wrong_header")?;
        let r = rd_unpack(&bytes).map_err(|_| "damaged_pair")?;
        let w = self
            .witness
            .bridge_history_fixture(self.scope, self.gen_id)
            .map_err(|_| "bad_witness")?;
        check(
            r.history.len() <= 1 && r.history.starts_with(&w) && r.primary_count >= w.len(),
            "wrong_prefix",
        )?;
        let Some(head) = r.history.first().copied() else {
            return Ok(Observed {
                stage: 0,
                copy: None,
                head: None,
            });
        };
        let mut src = &r.packed[40..];
        let (body, tip) = frame(&mut src, &self.header, None).map_err(|_| "wrong_frame")?;
        check(
            src.is_empty()
                && tip == head
                && body.len() == 3 + ROWS * 2
                && body[..3] == [DATA, ROWS as u8, 2]
                && body[3..].iter().all(|&v| v < 10)
                && tag(b"payload", self.epoch.generation, body) == self.epoch.hash
                && expected.is_none_or(|x| x == body),
            "literal_mismatch",
        )?;
        let stage = if !w.is_empty() {
            3
        } else if r.primary_count == 1 {
            2
        } else {
            1
        };
        Ok(Observed {
            stage,
            copy: r.missing,
            head: Some(head),
        })
    }
    fn publish(&mut self, body: &[u8], writing: bool, op: &str) -> ResultD<u8> {
        let mut view = self.scan(Some(body))?;
        let before = view.stage;
        if writing {
            check(before == 0, "recovery_required")?;
            let head = next_anchor(&self.header, None, body).map_err(|_| "bad_frame")?;
            let mut raw = (body.len() as u32).to_be_bytes().to_vec();
            raw.extend(body);
            raw.extend(head.checkpoint_digest.as_array());
            check(raw.len() + 32 <= HALF, "row_capacity")?;
            let mut copy = rd_tag(&self.header, 0, &raw).as_array().to_vec();
            copy.extend(&raw);
            io(self.file.seek(SeekFrom::Start(E_OFFSET as u64)))?;
            io(self.file.write_all(&copy))?;
            if op == "stop_e" {
                io(self.file.sync_all())?;
                pause("stop_e", op)
            }
            view = self.scan(Some(body))?;
            check(view.stage == 1 && view.head == Some(head), "copy_readback")?;
        } else {
            check(before > 0, "missing_original")?;
        }
        if view.stage == 1 {
            let raw = view.copy.ok_or("missing_copy")?;
            let mut h = [0; HALF];
            io(self.file.seek(SeekFrom::Start(40)))?;
            io(self.file.read_exact(&mut h))?;
            check(h.iter().all(|&x| x == UNWRITTEN), "dirty_primary")?;
            io(self.file.seek(SeekFrom::Start(40)))?;
            io(self.file.write_all(&raw))?;
            io(self.file.sync_all())?;
            pause("stop_h", op);
            pause("stop_fill", op);
            view = self.scan(Some(body))?;
            check(view.stage == 2, "primary_readback")?;
        }
        if view.stage == 2 {
            self.witness
                .compare_and_swap(None, view.head.ok_or("missing_copy")?)
                .map_err(|_| "witness_uncertain")?;
            pause("stop_w", op);
        }
        check(self.scan(Some(body))?.stage == 3, "witness_readback")?;
        Ok(before)
    }
}

/// Only this opt-in, full-policy entry is public. It does not return rows.
pub fn run_private_draft_fixture(op: &str, g: u64, flag: &str, rows: &[[u8; 2]]) -> ResultD<Value> {
    check((1..=MAX_GEN).contains(&g), "generation_range")?;
    let body = literal(rows)?;
    let hash = tag(b"payload", g, &body);
    private()?;
    let fresh = op == "stage" && g == 1 && io(std::fs::read_dir("."))?.next().is_none();
    check(
        match op {
            "stage" => flag == "--stage-literal",
            "approve" | "stop_approve" => flag == "--approve-private-draft",
            "decline" => flag == "--decline",
            "withdraw" | "stop_withdraw" => flag == "--withdraw",
            "write" | "stop_e" | "stop_h" | "stop_w" | "stop_commit" => {
                flag == "--write-approved-private-draft"
            }
            "recover" | "stop_fill" => flag == "--recover-approved-private-draft",
            "verify" | "status" => flag.is_empty(),
            _ => false,
        },
        "explicit_command_required",
    )?;
    let mut owner = Ledger::open(fresh)?;
    if op == "stage" {
        check(
            g == 1 + owner.epochs.len() as u64 && owner.epochs.last().is_none_or(|x| x.ended()),
            "generation_held",
        )?;
        for old in &owner.epochs {
            let mut previous = Pair::open(*old, false)?;
            old.matches(previous.scan(None)?.stage)?;
        }
        let next = Epoch {
            generation: g,
            hash,
            phase: b'P',
            snapshot: 0,
        };
        let mut pair = Pair::open(next, true)?;
        check(pair.scan(None)?.stage == 0, "nonempty_pair")?;
        owner.record(next)?;
        return Ok(json!({"phase":"Pending","stored_rows":0,"approval":false}));
    }
    let mut curr = *owner.epochs.last().ok_or("unknown_generation")?;
    check(curr.generation == g, "stale_generation")?;
    check(curr.hash == hash, "binding_mismatch")?;
    let mut pair = Pair::open(curr, false)?;
    let mut stage = pair.scan(Some(&body))?.stage;
    curr.matches(stage)?;
    let initial = stage;
    let before = curr.phase;
    match op {
        "status" => {}
        "verify" => check(curr.phase == b'C' && stage == 3, "not_visible")?,
        "approve" | "stop_approve" => {
            check(curr.phase == b'P', "not_pending")?;
            curr.phase = b'A';
        }
        "decline" => {
            check(curr.phase == b'P', "not_pending")?;
            curr.phase = b'D';
        }
        "withdraw" | "stop_withdraw" => {
            check(matches!(curr.phase, b'A' | b'C'), "not_active")?;
            curr.phase = b'X';
        }
        "recover" | "stop_fill" if curr.phase == b'C' => {}
        "write" | "stop_e" | "stop_h" | "stop_w" | "stop_commit" | "recover" | "stop_fill" => {
            check(curr.phase == b'A', "not_approved")?;
            let writing = !matches!(op, "recover" | "stop_fill");
            check(
                pair.publish(&body, writing, op)? == initial,
                "unexpected_progress",
            )?;
            stage = 3;
            curr.phase = b'C';
        }
        _ => return Err("unknown_request"),
    }
    if curr.phase != before {
        curr.snapshot = stage;
        owner.record(curr)?;
        for k in ["stop_approve", "stop_commit", "stop_withdraw"] {
            pause(k, op);
        }
    }
    let visible = curr.phase == b'C' && stage == 3;
    Ok(
        json!({"phase":curr.label(),"generation":g,"stage":stage,"from":initial,"changed":curr.phase!=before,
        "visible_rows":if visible{ROWS}else{0},"verified_rows":if visible&&op=="verify"{ROWS}else{0},
        "verified_fields":if visible&&op=="verify"{2*ROWS}else{0},"approval":matches!(curr.phase,b'A'|b'C')}),
    )
}
