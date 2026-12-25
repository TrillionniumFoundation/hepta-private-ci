//! Private mailbox I/O. Only business files; no process or network operations.
use std::fs::{File, Metadata, OpenOptions};
use std::io::{Read, Write};
use std::os::fd::AsRawFd;
use std::os::unix::fs::{MetadataExt, OpenOptionsExt, PermissionsExt};
use std::path::{Component, Path, PathBuf};
use serde::{Deserialize, Serialize};
use codex_hepta_types::Digest32;

pub(super) const CAP: usize = 65536;
#[derive(Clone, Debug, Deserialize, Serialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub(super) struct Pin { pub bytes: u64, pub sha256: String }

pub(super) fn pin(bytes: &[u8]) -> Pin {
    Pin { bytes: bytes.len() as u64, sha256: Digest32::of_bytes(bytes).to_string() }
}
pub(super) fn json(value: &impl Serialize) -> Result<Vec<u8>, String> {
    let tree = serde_json::to_value(value).map_err(|e| e.to_string())?;
    let mut raw = serde_json::to_vec(&sorted(tree)).map_err(|e| e.to_string())?;
    raw.push(b'\n');
    Ok(raw)
}
fn sorted(value: serde_json::Value) -> serde_json::Value {
    match value {
        serde_json::Value::Object(map) => {
            let ordered: std::collections::BTreeMap<_,_> = map.into_iter().collect();
            let mut result = serde_json::Map::new();
            for (k,v) in ordered { result.insert(k,sorted(v)); }
            serde_json::Value::Object(result)
        }
        serde_json::Value::Array(xs) => serde_json::Value::Array(xs.into_iter().map(sorted).collect()),
        value => value,
    }
}
fn stamp(m: &Metadata) -> (u64,u64,u32,u32,u32,u64,u64,i64,i64,i64,i64) {
    (m.dev(),m.ino(),m.mode(),m.uid(),m.gid(),m.nlink(),m.len(),
     m.mtime(),m.mtime_nsec(),m.ctime(),m.ctime_nsec())
}
pub(super) struct Mailbox {
    root: PathBuf, dir: Option<File>, directory: (u64,u64,u32,u32),
    pub reads: u64, pub bytes: u64, pub writes: u64, pub write_bytes: u64,
}
impl Mailbox {
    pub fn open(root: &Path) -> Result<Self, String> {
        if !root.is_absolute() || root.components().any(|x| matches!(x, Component::ParentDir))
            || root.file_name().is_none_or(|x| x != "audio_control") {
            return Err("fixed absolute audio_control directory".into());
        }
        let dir = OpenOptions::new().read(true)
            .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW | libc::O_CLOEXEC)
            .open(root).map_err(|e| e.to_string())?;
        let m = dir.metadata().map_err(|e| e.to_string())?;
        if !m.is_dir() || m.uid() != rustix::process::geteuid().as_raw() || m.mode() & 0o7777 != 0o700 {
            return Err("private owner mailbox".into());
        }
        Ok(Self { root: root.to_owned(), directory: (m.dev(),m.ino(),m.uid(),m.mode()),
                  dir:Some(dir), reads:0, bytes:0, writes:0, write_bytes:0 })
    }
    fn check(&self) -> Result<(), String> {
        for m in [self.dir.as_ref().ok_or("closed mailbox")?.metadata(), std::fs::symlink_metadata(&self.root)] {
            let m = m.map_err(|e| e.to_string())?;
            if (m.dev(),m.ino(),m.uid(),m.mode()) != self.directory {
                return Err("mailbox directory identity changed".into());
            }
        }
        Ok(())
    }
    fn file(&self, name: &str, write: bool) -> Result<File, std::io::Error> {
        let directory = self.dir.as_ref().ok_or_else(|| std::io::Error::other("closed mailbox"))?;
        // Linux's self fd path anchors the lookup in our held directory. The
        // final fixed member remains O_NOFOLLOW; no foreign PID is inspected.
        let path=PathBuf::from(format!("/proc/self/fd/{}",directory.as_raw_fd())).join(name);
        let mut options=OpenOptions::new();
        if write {options.write(true).create_new(true).mode(0o600);} else {options.read(true);}
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC).open(path)
    }
    fn read_file(&mut self, name: &str, cap: usize, missing: bool) -> Result<Option<Vec<u8>>, String> {
        self.check()?;
        self.reads += 1;
        if self.reads > 20000 { return Err("mailbox read call budget".into()); }
        let mut f = match self.file(name, false) {
            Ok(f) => f,
            Err(e) if missing && e.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(e) => return Err(e.to_string()),
        };
        let outcome = (|| {
        let before = f.metadata().map_err(|e| e.to_string())?;
        if !before.is_file() || before.uid() != self.directory.2 || before.nlink() != 1
            || before.mode() & 0o7777 != 0o600 || before.len() > cap as u64 {
            return Err("ordinary private single-link business file".into());
        }
        let remaining = (4_u64 * 1024 * 1024).checked_sub(self.bytes)
            .ok_or("mailbox byte reservation")?;
        if before.len().checked_add(1).is_none_or(|n| n > remaining) {
            return Err("mailbox byte reservation".into());
        }
        let limit = ((cap + 1) as u64).min(remaining); // EOF sentinel also reserves space.
        let mut raw = Vec::new();
        let read = (&mut f).take(limit).read_to_end(&mut raw).map_err(|e| e.to_string());
        self.bytes += raw.len() as u64; // Include partial bytes even if Read failed.
        read?;
        if raw.len() > cap || raw.len() as u64 >= limit || self.bytes > 4 * 1024 * 1024 {
            return Err("mailbox byte budget".into());
        }
        let after = f.metadata().map_err(|e| e.to_string())?;
        let path_file = self.file(name, false).map_err(|e| e.to_string())?;
        let path_result=path_file.metadata().map_err(|e|e.to_string());
        drop(path_file);
        let path=path_result?;
        if stamp(&before) != stamp(&after) || stamp(&before) != stamp(&path)
            || before.len() != raw.len() as u64 {
            return Err("business file changed during read".into());
        }
        Ok(Some(raw))
        })();
        drop(f);
        outcome
    }
    pub fn read(&mut self, name: &str) -> Result<Option<(Vec<u8>, Pin)>, String> {
        if !allowed(name) { return Err("fixed business filename".into()); }
        if self.read_file(&format!("{name}.closed"), 0, true)?.is_none() { return Ok(None); }
        let raw = self.read_file(name, CAP, false)?.ok_or("missing committed body")?;
        let p = pin(&raw);
        Ok(Some((raw,p)))
    }
    pub fn write(&mut self, name: &str, value: &impl Serialize) -> Result<Pin, String> {
        if !allowed(name) || self.writes >= 3 { return Err("one-shot mailbox write budget".into()); }
        let raw = json(value)?;
        if raw.len() > CAP { return Err("mailbox member size".into()); }
        self.check()?;
        self.writes += 1; // Attempts remain consumed after any partial write or close.
        let mut f = self.file(name, true)
            .map_err(|e| e.to_string())?;
        let written = (|| {
            f.set_permissions(std::fs::Permissions::from_mode(0o600)).map_err(|e|e.to_string())?;
            let mut written=0;
            while written<raw.len() {
                let n=f.write(&raw[written..]).map_err(|e|e.to_string())?;
                if n==0 {return Err("zero progress writing request".into());}
                written+=n; self.write_bytes+=n as u64;
            }
            f.sync_all().map_err(|e| e.to_string())
        })();
        drop(f);
        written?;
        if self.read_file(name, CAP, false)?.as_deref() != Some(raw.as_slice()) {
            return Err("whole request byte readback".into());
        }
        let marker = self.file(&format!("{name}.closed"), true)
            .map_err(|e| e.to_string())?;
        let committed = marker.set_permissions(std::fs::Permissions::from_mode(0o600))
            .and_then(|_|marker.sync_all()).map_err(|e|e.to_string());
        drop(marker);
        committed?;
        self.dir.as_ref().ok_or("closed mailbox")?.sync_all().map_err(|e| e.to_string())?;
        Ok(pin(&raw))
    }
    pub fn close(&mut self)->Result<(),String> {
        let checked=self.check();
        let file=self.dir.take().ok_or("mailbox already closed")?;
        drop(file);
        checked
    }
}
fn allowed(n: &str) -> bool {
    matches!(n, "READY.json" | "OWNER_READY.json" | "ATTACH.json" | "OWNER_ATTACHED.json"
        | "REQUEST.json" | "CANCEL.json" | "OWNER_TERMINAL.json")
}
// File descriptors are released once by std RAII. Reads, writes, sync and
// readback errors propagate. std does not expose close(2) errors; no receipt
// claims an observed successful close syscall. Crate forbid(unsafe_code) stays.

#[cfg(test)]
#[test]
fn audio_owner_io_reserves_remaining_before_payload_read() {
    let temporary = tempfile::tempdir().unwrap();
    let root = temporary.path().join("audio_control");
    std::fs::create_dir(&root).unwrap();
    std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700)).unwrap();
    let path = root.join("READY.json");
    std::fs::write(&path, [b'x'; 64]).unwrap();
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600)).unwrap();
    let mut mailbox = Mailbox::open(&root).unwrap();
    for remaining in [32_u64, 64] {
        mailbox.bytes = 4 * 1024 * 1024 - remaining;
        let before = mailbox.bytes;
        assert_eq!(mailbox.read_file("READY.json", CAP, false),
                   Err("mailbox byte reservation".into()));
        assert_eq!(mailbox.bytes, before); // Metadata/open occurred; no payload was read.
    }
    mailbox.bytes = 4 * 1024 * 1024 - 65;
    assert_eq!(mailbox.read_file("READY.json", CAP, false).unwrap(),
               Some(vec![b'x'; 64]));
    assert_eq!(mailbox.bytes, 4 * 1024 * 1024 - 1);
    assert_eq!(mailbox.reads, 3);
    assert_eq!(std::fs::read(path).unwrap(), vec![b'x'; 64]);
    mailbox.close().unwrap();
}
