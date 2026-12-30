#![allow(dead_code)]
extern crate self as codex_hepta_types;
mod digest;
pub use digest::Digest32;
mod hcsn_pen_phase;
use hcsn_pen_phase::HcsnPenPhaseV1;
use std::io::{self, Read, Write};

fn main() {
    let data = std::fs::read(std::env::args_os().nth(1).unwrap()).unwrap();
    let expected = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74".parse().unwrap();
    let model = HcsnPenPhaseV1::load(&data, expected).unwrap();
    let mut raw = Vec::new();
    io::stdin().read_to_end(&mut raw).unwrap();
    assert_eq!(raw.len() % 16, 0);
    let mut writer = io::BufWriter::new(io::stdout().lock());
    for row in raw.chunks_exact(16) {
        let prediction = model.predict(row).unwrap();
        writer.write_all(&[prediction.class()]).unwrap();
        writer.write_all(&prediction.spike_count.to_le_bytes()).unwrap();
        for logit in prediction.logits {
            writer.write_all(&logit.to_le_bytes()).unwrap();
        }
    }
}
