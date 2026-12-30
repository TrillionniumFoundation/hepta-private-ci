//! Read complete NPY frames from a trusted local producer.
//! Metadata and independent reference hashes are supplied out of band.
use codex_hepta_learning_artifacts::HcsnStreamPinsV2;
use codex_hepta_learning_artifacts::verify_hcsn_sequence_v2;
use std::error::Error;
use std::fs::File;
use std::io;
use std::io::Read;

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(/*n*/ 1).collect();
    let [index, manifest_pin, index_pin, budget] = args.as_slice() else {
        return Err("expected binary index, manifest pin, index pin and physical budget".into());
    };
    let pins = HcsnStreamPinsV2 {
        manifest: manifest_pin.parse()?,
        index: index_pin.parse()?,
    };
    let mut wire = Vec::new();
    File::open(index)?
        .take(/*limit*/ (32 << 20) + 1)
        .read_to_end(&mut wire)?;
    let r = verify_hcsn_sequence_v2(&wire, pins, budget.parse()?, io::stdin().lock())?;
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
