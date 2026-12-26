//! Standalone, bounded development replay against the unchanged main QVI.
//! stdin: parameters, embedding, four feedback vectors, all little-endian f64.
//! stdout: five rows of 400 states, 5 finite pre-mask logits and chosen index.
//! No rewards, targets, Rust training, authorization, or service dispatch.
#![forbid(unsafe_code)]

use hcsn_qvi::Model;
use hcsn_qvi::State;
use hcsn_qvi::CELLS;
use hcsn_qvi::LOW;
use hcsn_qvi::PARAMETERS;
use hcsn_qvi::SPAN;
use std::io::Read;
use std::io::Write;
use std::io::{self};

const EMBED: usize = 4 * 768;
const WORDS: usize = 76 + 8 * 6 + 5 * EMBED + 5 + 5 * 20 + 5 + 5 * 12 + 5 + EMBED + 4 * 16;

fn linear<const I: usize, const O: usize>(x: &[f64; I], w: &[f64], b: &[f64]) -> [f64; O] {
    std::array::from_fn(|k| {
        w[k * I..(k + 1) * I]
            .iter()
            .zip(x)
            .fold(b[k], |sum, (v, value)| sum + v * value)
    })
}

fn run(words: &[f64]) -> Result<Vec<f64>, &'static str> {
    if words.len() != WORDS || words.iter().any(|v| !v.is_finite() || v.abs() > 1.0e6) {
        return Err("invalid replay word");
    }
    let mut remaining = words;
    let mut take = |n: usize| {
        let (part, rest) = remaining.split_at(n);
        remaining = rest;
        part
    };
    let mut parameters = [0.; PARAMETERS];
    parameters[..76].copy_from_slice(take(76));
    let adapter = take(48);
    let w_stem = take(5 * EMBED);
    let b_stem = take(5);
    let w_observe = take(100);
    let b_observe = take(5);
    let w_actor = take(60);
    let b_actor = take(5);
    let embedding: [f64; EMBED] = take(EMBED).try_into().map_err(|_| "embedding")?;
    let feedback = take(64);
    for row in embedding.chunks_exact(768) {
        if (row.iter().map(|x| x * x).sum::<f64>() - 1.).abs() > 1.0e-4 {
            return Err("embedding norm");
        }
    }
    if feedback.iter().any(|x| x.abs() > 1.000001) || feedback.chunks_exact(16).any(|v| v[15] != 1.)
    {
        return Err("invalid feedback");
    }
    let normalized = embedding.map(|x| x * 768.0_f64.sqrt());
    let drive = linear::<EMBED, 5>(&normalized, w_stem, b_stem).map(f64::tanh);
    // These eight coordinates are used by Model only at initial_state().
    for (cell, row) in adapter.chunks_exact(6).enumerate() {
        parameters[68 + cell] +=
            row[..5].iter().zip(drive).map(|(w, x)| w * x).sum::<f64>() + row[5];
    }
    let model = Model::from_parameters(parameters).map_err(|_| "parameters")?;
    let advance = |mut state: State, x: [f64; 5]| -> Result<State, &'static str> {
        for _ in 0..4 {
            state = model.step(&state, x).map_err(|_| "step")?.state;
        }
        Ok(state)
    };
    let root = advance(model.initial_state().map_err(|_| "initial")?, drive)?;
    let mut out = Vec::with_capacity(5 * 406);
    for previous in [None, Some(0), Some(1), Some(2), Some(3)] {
        let mut input = [0.; 12];
        let state = if let Some(a) = previous {
            input[CELLS + a] = 1.;
            let mut event = [0.; 20];
            event[..16].copy_from_slice(&feedback[16 * a..16 * a + 16]);
            event[16 + a] = 1.;
            let delta = linear::<20, 5>(&event, w_observe, b_observe);
            let held = std::array::from_fn(|i| (drive[i] + delta[i]).tanh());
            advance(root.clone(), held)?
        } else {
            root.clone()
        };
        for (z, b) in input.iter_mut().zip(state.boundary) {
            *z = 2. * (b - LOW) / SPAN - 1.;
        }
        let logits = linear::<12, 5>(&input, w_actor, b_actor);
        let mut best = 4;
        for a in (0..4).rev() {
            if Some(a) != previous && logits[a] >= logits[best] {
                best = a
            }
        }
        out.extend(state.boundary);
        out.extend(state.active.into_iter().flatten());
        out.extend(state.age.into_iter().flatten());
        out.extend(state.escape);
        out.extend(logits);
        out.push(best as f64);
    }
    if out.iter().any(|x| !x.is_finite()) {
        return Err("nonfinite result");
    }
    Ok(out)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut bytes = Vec::with_capacity(8 * WORDS + 1);
    io::stdin()
        .lock()
        .take((8 * WORDS + 1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() != 8 * WORDS {
        return Err("incorrect input length".into());
    }
    let words: Vec<_> = bytes
        .chunks_exact(8)
        .map(|b| f64::from_le_bytes(b.try_into().expect("complete chunk")))
        .collect();
    let mut output = io::BufWriter::new(io::stdout().lock());
    for value in run(&words)? {
        output.write_all(&value.to_le_bytes())?
    }
    output.flush()?;
    Ok(())
}
