"""Compile the exact current EventBuffer method with cursor-index event payloads."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def compile_original(work, rustc, report):
    contract = json.loads((HERE.parent / "event_buffer_batch.buffer_contract.json").read_bytes())
    fixture = HERE / "fixtures/event_buffer_batch/original_event_buffer.rs"
    raw = fixture.read_bytes()
    reference = contract["semantic_reference"]
    assert len(raw) == reference["bytes"]
    assert hashlib.sha256(raw).hexdigest() == reference["sha256"]
    driver = DRIVER.replace("ORIGINAL_SOURCE", json.dumps(str(fixture.resolve()), ensure_ascii=False))
    source = work / "event_buffer_original_driver.rs"
    binary = work / "event_buffer_original"
    source.write_text(driver)
    command = [str(rustc.resolve(strict=True)), "--edition=2024", "--crate-name",
               "event_buffer_original", str(source), "-o", str(binary)]
    with (work / "compile.stdout").open("xb") as out, (work / "compile.stderr").open("xb") as err:
        result = subprocess.run(command, stdout=out, stderr=err, timeout=60)
    report["original_compile"] = {"command": command, "returncode": result.returncode,
        "fixture_sha256": reference["sha256"], "driver": str(source),
        "driver_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
    assert result.returncode == 0, "original Rust EventBuffer failed to compile"
    report["original_compile"]["binary_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
    return binary


DRIVER = r'''
use std::collections::VecDeque;
use std::io::{self, BufRead, Write};

#[derive(Debug)]
pub enum AgentdError { Invalid(String) }
pub type AgentdEventKind = u64;
#[derive(Clone)]
pub struct AgentdEvent { pub cursor: u64, pub kind: AgentdEventKind }
pub struct EventBatch {
    pub events: Vec<AgentdEvent>, pub gap: bool,
    pub next_cursor: u64, pub latest_cursor: u64,
}

mod original {
    include!(ORIGINAL_SOURCE);
    pub fn evaluate(counter: u64, after: u64, limit: usize, cursors: &[u64])
    -> (crate::EventBatch, u64) {
        let events: std::collections::VecDeque<_> = cursors.iter().enumerate()
            .map(|(index, cursor)| crate::AgentdEvent { cursor: *cursor, kind: index as u64 })
            .collect();
        let buffer = EventBuffer {
            capacity: cursors.len().max(1), next_cursor: counter, events,
        };
        (buffer.batch(after, limit), buffer.batch(after, 0).next_cursor)
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in io::stdin().lock().lines() {
        let row = line?.split_whitespace().map(str::parse::<u64>)
            .collect::<Result<Vec<_>, _>>()?;
        if row.len() < 4 || row.len() != 4 + usize::try_from(row[3])? {
            return Err("invalid original cursor row".into());
        }
        let (batch, floor) = original::evaluate(row[0], row[1], usize::try_from(row[2])?, &row[4..]);
        write!(out, "{} {} {} {} {}", u64::from(batch.gap), floor,
               batch.next_cursor, batch.latest_cursor, batch.events.len())?;
        for event in batch.events { write!(out, " {}", event.kind)?; }
        writeln!(out)?;
    }
    out.flush()?;
    Ok(())
}
''';
