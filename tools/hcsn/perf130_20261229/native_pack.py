"""Create a one-file, offline Linux transport probe with no private paths or test data."""
from pathlib import Path
import hashlib
import sys

from history import HERE, PINS, raw


def sha(data):
    return hashlib.sha256(data.encode()).hexdigest()


def pack(root):
    digest = raw(root, "codex-rs/hepta-types/src/digest.rs").decode()
    module = (HERE / "batch130.rs").read_text()
    prefix, emission = module.split("    #[tokio::test]\n")
    body = emission.split("if let Some(spec) = tx {\n", 1)[1].split("                } else {\n", 1)[0]
    snippet = r'''#![allow(dead_code)]
use std::fs::{File, OpenOptions};
use std::io::Write;
mod digest {
''' + digest.split("#[cfg(test)]")[0] + r'''}
use digest::Digest32;
struct Templates { memory: Vec<u8>, evidence: Vec<u8>, frontier: Digest32 }
''' + prefix + r'''
    pub(super) fn send(pair: &Templates, spec: std::ffi::OsString) {
''' + body + r'''
    }
}
fn main() {
    let pair = Templates {
        memory: std::fs::read("mem").unwrap(),
        evidence: std::fs::read("ev").unwrap(),
        frontier: Digest32::of_bytes(b"probe only"),
    };
    if let Some(tx) = std::env::var_os("HEPTA_REG130_TX") {
        reg130::send(&pair, tx);
    } else {
        let got = reg130::receive().unwrap();
        assert_eq!(got.memory, pair.memory);
        assert_eq!(got.evidence, pair.evidence);
        assert_eq!(got.frontier, pair.frontier);
    }
}
'''
    meta = dict(commit=PINS["commit"], digest_rs=sha(digest), batch130_rs=sha(module),
                probe_rs=sha(snippet))
    return ((HERE / "native_probe.in").read_text().replace("@@SOURCE@@", repr(snippet))
            .replace("@@ORIGIN@@", repr(meta)))


if __name__ == "__main__":
    print(pack(Path(sys.argv[1])), end="")
