//! Standalone verification of the quote-aware host. It links no HIA library.
#[allow(dead_code)]
mod engine;
mod pricing;
use engine::{rust_step, Reader, D, N};
use pricing::PriceGate;
use std::hint::black_box;
use std::io::{self, Result, Write};
use std::time::Instant;

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let controller = PriceGate::load(&std::fs::read(&args[1])?)?;
    let data = std::fs::read(&args[2])?;
    let premium: f64 = args[3].parse().unwrap();
    let batch: usize = args[4].parse().unwrap();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut r = Reader(&data);
    let mut index = 0;
    let uniform = [1. / 64.; N];
    assert!(controller.needs_solve(&uniform, 0, f64::NAN).is_err());
    assert!(controller.needs_solve(&[0.; N], 0, premium).is_err());
    assert!(controller.needs_solve(&uniform, 0, 0.)?);
    while !r.0.is_empty() {
        let pending = batch - 1 - index % batch;
        let mut x = [0.; D];
        for v in &mut x {
            *v = f32::from_le_bytes(r.bytes()?);
        }
        let bits = r.bytes::<4>()?;
        let mut tape = bits.iter();
        let p = controller.model.posterior(&x)?;
        let start = Instant::now();
        let decision = black_box(controller.needs_solve(black_box(&p), pending, premium)?);
        let gate_time = start.elapsed().as_nanos() as u64;
        let y = controller.run(&x, pending, premium, rust_step, |m| {
            (*tape.next().unwrap() & (1 << m)) != 0
        })?;
        assert_eq!(decision, y.selected.solved);
        black_box(y);
        out.write_all(&[u8::from(decision)])?;
        out.write_all(&gate_time.to_le_bytes())?;
        index += 1;
    }
    assert_eq!(index % batch, 0);
    out.flush()
}
