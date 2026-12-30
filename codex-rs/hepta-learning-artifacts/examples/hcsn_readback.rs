//! Read-only research example. The caller owns a stable directory throughout.
//! Inputs: directory, binary index, manifest SHA-256, index SHA-256, byte budget.
//! Optional sixth argument: local text layout (one pack per line of lengths).
#[path = "hcsn_readback/packed.rs"]
mod packed;
use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::fs::File;
use std::io;
use std::io::Read;
use std::path::Path;

use codex_hepta_learning_artifacts::HcsnStreamPinsV2;
use codex_hepta_learning_artifacts::verify_hcsn_stream_v2;
use codex_hepta_types::Digest32;

fn regular(path: &Path) -> io::Result<File> {
    if !fs::symlink_metadata(path)?.is_file() {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    File::open(path)
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(/*n*/ 1).collect();
    let [
        directory,
        index,
        manifest_pin,
        index_pin,
        budget,
        layout @ ..,
    ] = args.as_slice()
    else {
        return Err(
            "expected directory, index, manifest pin, index pin and physical budget".into(),
        );
    };
    if layout.len() > 1 {
        return Err("at most one local pack layout is supported".into());
    }
    let root = Path::new(directory);
    if !fs::symlink_metadata(root)?.is_dir() {
        return Err("expected a stable directory".into());
    }
    let pins = HcsnStreamPinsV2 {
        manifest: manifest_pin.parse()?,
        index: index_pin.parse()?,
    };
    if pins.manifest != Digest32::of_reader(regular(&root.join("manifest.json"))?, 32 << 20)? {
        return Err("manifest does not match the host pin".into());
    }
    let mut wire = Vec::new();
    regular(Path::new(index))?
        .take(/*limit*/ (32 << 20) + 1)
        .read_to_end(&mut wire)?;
    let mut seen = BTreeSet::from([std::ffi::OsString::from("manifest.json")]);
    let r = if let [plan] = layout {
        let packs = packed::Layout::read(root, Path::new(plan), &mut seen)?;
        let receipt = verify_hcsn_stream_v2(&wire, pins, budget.parse()?, |i| packs.open(i))?;
        packs.complete(receipt.counts.frames)?;
        receipt
    } else {
        verify_hcsn_stream_v2(&wire, pins, budget.parse()?, |i| {
            let member = format!("chunk_{i:08}.npy");
            seen.insert(member.clone().into());
            regular(&root.join(member))
        })?
    };
    for entry in fs::read_dir(root)? {
        if !seen.remove(&entry?.file_name()) {
            return Err("unexpected member".into());
        }
    }
    if !seen.is_empty() {
        return Err("missing member".into());
    }
    let n = r.counts;
    println!(
        "{} {} {} {} {} {} {} {} {} {} {}",
        r.pins.manifest,
        r.pins.index,
        r.flat_f32le,
        n.tensors,
        n.frames,
        n.owners,
        n.physical_bytes,
        n.parameters,
        n.buffers,
        n.nonzero_parameters,
        n.nonzero_buffers
    );
    Ok(())
}
