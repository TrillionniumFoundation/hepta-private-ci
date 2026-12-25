//! Single-worker replay. The controller receives only the purchased completion bit.
mod engine;
use engine::{rust_step, Controller, Mode, Reader, Step, D, N};
use std::hint::black_box;
use std::io::{self, Result, Write};
use std::time::Instant;

#[link(name = "decision")]
extern "C" {
    fn step(word: i64, pos: i64, left: i64, mask: i64, mass: i64, ready: i64) -> i64;
}

fn hia([word, pos, left, mask, mass, ready]: [i64; 6]) -> i64 {
    // SAFETY: step is the digest-checked HIA export, six i64 -> i64, no pointers.
    unsafe { step(word, pos, left, mask, mass, ready) }
}

// In the same order as run.py.
const ARMS: [(Mode, Step); 8] = [
    (Mode::Queue, rust_step),
    (Mode::Retry, rust_step),
    (Mode::CertifiedRetry, rust_step),
    (Mode::Static, rust_step),
    (Mode::Exact, rust_step),
    (Mode::Legacy, hia),
    (Mode::Certified, hia),
    (Mode::Certified, rust_step),
];

struct Request {
    x: [f32; D],
    bits: [u8; 4],
}

impl Request {
    fn attempt(&self) -> impl FnMut(usize) -> bool + '_ {
        let mut tape = self.bits.iter();
        move |m| (*tape.next().unwrap() & (1 << m)) != 0
    }
}

fn read_requests(mut reader: Reader) -> Result<Vec<Request>> {
    let mut rows = vec![];
    while !reader.0.is_empty() {
        let mut x = [0.; D];
        for v in &mut x {
            *v = f32::from_le_bytes(reader.bytes()?);
        }
        let bits = reader.bytes::<4>()?;
        assert!(bits.iter().all(|v| *v < 16));
        rows.push(Request { x, bits });
    }
    Ok(rows)
}

fn validate(c: &Controller) -> Result<()> {
    let gate = 4_503_458_654_114_727;
    for pos in 0i64..15 {
        for mask in 0..16 {
            for action in 0..8 {
                for (mass, ready) in [(gate - 1, 0), (gate - 1, 1), (gate, 0), (gate + 1, 0)] {
                    let left = 4 - (pos + 1).ilog2() as i64;
                    let a = [action << (3 * pos), pos, left, mask, mass, ready];
                    assert_eq!(hia(a), rust_step(a));
                }
            }
        }
    }
    for i in 0..6 {
        for v in [
            i64::MIN,
            -1,
            0,
            1,
            2,
            4,
            8,
            15,
            gate - 1,
            gate,
            1 << 52,
            (1 << 52) + 1,
            i64::MAX,
        ] {
            let mut a = [4, 0, 4, 15, gate, 0];
            a[i] = v;
            assert_eq!(hia(a), rust_step(a));
        }
    }
    for v in [f32::INFINITY, f32::NEG_INFINITY, f32::NAN] {
        assert!(c.posterior(&[v; D]).is_err());
    }
    for v in [0., -1., 1., f64::NAN, f64::INFINITY] {
        assert!(c.plan(&[v; N], Mode::Certified, hia).is_err());
    }
    assert_eq!(c.posterior(&[0.; D])?, [1. / 64.; N]);
    // A complete all-timeout response, and an explicit STOP, consume 4 and 0 bits.
    let p = c.posterior(&[0.; D])?;
    let s = c.plan(&p, Mode::Static, hia)?;
    let response = c.deliver(s, hia, |_| false)?;
    assert_eq!(response.expired.iter().sum::<u8>(), 4);
    assert_eq!(response.success, [0; 4]);
    let s = c.plan(&p, Mode::Static, |_| 0)?;
    let stop = c.deliver(s, hia, |_| panic!("purchase after STOP"))?;
    assert_eq!(stop.media, response.media);
    assert!(c.plan(&p, Mode::Static, |_| -1).is_err());
    Ok(())
}

fn trace(c: &Controller, rows: &[Request], out: &mut impl Write) -> Result<()> {
    validate(c)?;
    for row in rows {
        let p = c.posterior(&row.x)?;
        for v in p {
            out.write_all(&v.to_le_bytes())?;
        }
        for (mode, f) in ARMS {
            let r = c.run(&row.x, mode, f, row.attempt())?;
            out.write_all(&[r.selected.code as u8, r.selected.solved as u8])?;
            out.write_all(&r.selected.word.to_le_bytes())?;
            out.write_all(&r.actions)?;
            out.write_all(&r.success)?;
            out.write_all(&r.expired)?;
            for v in r.media {
                out.write_all(&v.to_le_bytes())?;
            }
        }
    }
    Ok(())
}

fn ns(start: Instant) -> u64 {
    start.elapsed().as_nanos() as u64
}

fn timing(c: &Controller, rows: &[Request], out: &mut impl Write, rounds: usize) -> Result<()> {
    // Offline inputs and pre-encoded p for the separate planning-only measurement.
    let p: Vec<_> = rows
        .iter()
        .map(|r| c.posterior(&r.x))
        .collect::<Result<_>>()?;
    assert_eq!(rows.len() % 32, 0);
    let mut stats = vec![[0u64; 4]; rows.len()];
    for &(mode, step) in &ARMS {
        for row in rows {
            black_box(c.run(&row.x, mode, step, row.attempt())?);
        }
    }
    for k in 0..rounds {
        for j in 0..ARMS.len() {
            let (mode, step) = ARMS[(j + k) % ARMS.len()];
            // No queues in this loop. Durations include all native stages.
            for (v, row) in stats.iter_mut().zip(rows) {
                let start = Instant::now();
                black_box(c.run(&row.x, mode, step, row.attempt())?);
                v[0] = ns(start);
            }
            for (v, posterior) in stats.iter_mut().zip(&p) {
                let start = Instant::now();
                black_box(c.plan(black_box(posterior), mode, step)?);
                v[1] = ns(start);
            }
            // A simultaneous burst of 32 arrivals, one FCFS worker. No
            // artificial sleep. The following burst starts after this one drains.
            for (chunk, block) in stats.chunks_exact_mut(32).zip(rows.chunks_exact(32)) {
                let arrival = Instant::now();
                for (v, row) in chunk.iter_mut().zip(block) {
                    v[2] = ns(arrival);
                    black_box(c.run(&row.x, mode, step, row.attempt())?);
                    v[3] = ns(arrival);
                }
            }
            for v in stats.iter().flatten() {
                out.write_all(&v.to_le_bytes())?;
            }
        }
    }
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    let c = Controller::load(&std::fs::read(&args[1])?)?;
    let rows = read_requests(Reader(&std::fs::read(&args[2])?))?;
    let mut out = io::BufWriter::new(io::stdout().lock());
    match args[3].as_str() {
        "trace" => trace(&c, &rows, &mut out)?,
        "time" => timing(&c, &rows, &mut out, args[4].parse().unwrap())?,
        _ => panic!("expected trace or time"),
    }
    out.flush()
}
