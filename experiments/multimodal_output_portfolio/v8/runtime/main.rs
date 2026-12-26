//! Single-writer, restartable controller. One journal directory per run.
#![forbid(unsafe_code)]
mod decision;
use decision::{Fallible, PHASES, State, digest};
use sha2::{Digest, Sha256};
use std::env;
use std::fs::{self, File};
use std::io::{self, BufRead, Read, Write};
use std::path::{Path, PathBuf};

const MAX: usize = 65536;
fn hash(request: &str, action: &str) -> String {
    let mut h = Sha256::new();
    h.update(b"hepta-v8-controller-1\n");
    h.update(request.as_bytes());
    h.update(b"\n");
    h.update(action.as_bytes());
    format!("{:x}", h.finalize())
}

#[derive(Default)]
struct Log {
    state: State,
    history: Vec<(String, String)>,
}

fn seq_path(dir: &Path, sid: &str, n: usize) -> PathBuf {
    dir.join(format!("{sid}.{n}"))
}

fn install(dir: &Path, file: &Path, record: &[u8]) -> io::Result<()> {
    // Exactly one writer owns the directory. A leftover scratch file only
    // represents an event that has not yet been acknowledged.
    let tmp = dir.join("pending");
    match fs::remove_file(&tmp) {
        Ok(()) => (),
        Err(e) if e.kind() == io::ErrorKind::NotFound => (),
        Err(e) => return Err(e),
    }
    let mut f = File::create_new(&tmp)?;
    f.write_all(record)?;
    f.sync_all()?;
    fs::hard_link(&tmp, file)?;
    fs::remove_file(tmp)?;
    File::open(dir)?.sync_all()
}

fn accepted(state: &mut State, sid: &str, request: &str) -> Fallible<String> {
    let action = state.step(sid, request)?;
    state.receipt = hash(request, &action);
    Ok(format!("{} {action}", state.receipt))
}

fn load(dir: &Path, sid: &str) -> io::Result<Log> {
    let mut log = Log::default();
    let invalid = || io::Error::other("journal integrity failure");
    for i in 0..4 {
        let path = seq_path(dir, sid, i);
        if !path.try_exists()? {
            continue;
        }
        if log.state.count != i {
            return Err(invalid());
        }
        let mut record = String::new();
        File::open(path)?
            .take((MAX + 1024) as u64)
            .read_to_string(&mut record)?;
        let (input, output) = record.split_once('\n').ok_or_else(invalid)?;
        if record.len() >= MAX + 1024
            || input.len() > MAX
            || accepted(&mut log.state, sid, input).map_err(|_| invalid())? != output
        {
            return Err(invalid());
        }
        log.history.push((input.to_string(), output.to_string()));
    }
    Ok(log)
}

fn respond(dir: &Path, request: &str) -> io::Result<Fallible<String>> {
    if request.len() > MAX || !request.bytes().all(|c| c.is_ascii_graphic() || c == b' ') {
        return Ok(Err("format"));
    }
    let mut h = request.split_whitespace();
    let (Some(op), Some(sid)) = (h.next(), h.next()) else {
        return Ok(Err("header"));
    };
    if digest(sid).is_err() {
        return Ok(Err("session"));
    }
    let mut log = load(dir, sid)?;
    if op == "R" {
        if let Some((_, action)) = log.history.last()
            && h.next() == Some(&log.state.receipt)
            && h.next().is_none()
        {
            return Ok(Ok(action.clone()));
        }
        return Ok(Err("pin"));
    }
    let Some(i) = PHASES.iter().position(|&p| op.as_bytes() == [p]) else {
        return Ok(Err("operation"));
    };
    if let Some((before, action)) = log.history.get(i) {
        if before == request {
            return Ok(Ok(action.clone()));
        }
        return Ok(Err("conflict"));
    }
    let result = accepted(&mut log.state, sid, request);
    if let Ok(action) = &result {
        let record = format!("{request}\n{action}");
        install(dir, &seq_path(dir, sid, i), record.as_bytes())?;
    }
    Ok(result)
}

fn main() -> io::Result<()> {
    let args: Vec<_> = env::args_os().collect();
    if args.len() != 2 {
        return Err(io::Error::other("provide private journal directory"));
    }
    let dir = Path::new(&args[1]);
    let guard = File::open(dir)?;
    guard.try_lock().map_err(io::Error::other)?;
    // Sync any visible hard link left by a writer interrupted before its reply.
    guard.sync_all()?;
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    loop {
        let mut line = String::new();
        let n = input.by_ref().take((MAX + 2) as u64).read_line(&mut line)?;
        if n == 0 {
            break;
        }
        if n > MAX + 1 || !line.ends_with('\n') {
            return Err(io::Error::other("bad frame"));
        }
        let request = &line[..n - 1];
        match respond(dir, request)? {
            Ok(msg) => writeln!(output, "OK {msg}")?,
            Err(reason) => writeln!(output, "ERR {reason}")?,
        }
        output.flush()?;
    }
    Ok(())
}
