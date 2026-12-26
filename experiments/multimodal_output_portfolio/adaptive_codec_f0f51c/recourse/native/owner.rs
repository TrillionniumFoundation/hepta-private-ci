// The unmodified mainline FeedbackGenerationSessionV1 owns the dense MAC account.
// The bridge also tracks non-fungible grants, content sources and explicit charges.
use codex_hepta_types::Digest32;
use hepta_feedback::FeedbackActionV1 as Act;
use hepta_feedback::FeedbackActionValueV1 as Value;
use hepta_feedback::FeedbackGenerationConfigV1 as Config;
use hepta_feedback::FeedbackGenerationSessionV1 as Session;
use hepta_feedback::FeedbackPhaseV1 as Phase;

const EMIT: u64 = 64 * (9 + 64 + 320);
const REFINE: u64 = 265 * 96 + 96 * 64 + 64 * 5 + 72 * 64 + EMIT;
const BEGIN: u64 = REFINE + 8 * 5;
const DOM: &[u8] = b"hepta.ordered.forecast.v1\0";

fn byte(input: &mut impl Read) -> Outcome<u8> {
    let mut b = [0; 1];
    input.read_exact(&mut b)?;
    Ok(b[0])
}

fn write_values(output: &mut impl Write, values: &[f64]) -> Outcome<()> {
    if values.iter().any(|x| !x.is_finite()) {
        return Err("nonfinite candidate".into());
    }
    for x in values {
        output.write_all(&x.to_le_bytes())?;
    }
    Ok(())
}

fn dense_rows(layer: &Layer, x: &[f64], first: usize, end: usize) -> Vec<f64> {
    Layer {
        w: &layer.w[64 * first..64 * end],
        b: &layer.b[first..end],
    }
    .apply(x)
}

fn heads(net: &Network, hidden: [&[f64]; 4]) -> Vec<f64> {
    let mut words = Vec::with_capacity(393);
    words.extend(net.text.apply(hidden[0]));
    words.extend(net.audio.apply(hidden[2]).into_iter().map(|v| {
        if v > 20.0 {
            v
        } else {
            v.exp().ln_1p()
        }
    }));
    words.extend(
        dense_rows(&net.visual, hidden[1], 0, 64)
            .into_iter()
            .map(|v| 0.12 * v.tanh()),
    );
    words.extend(
        dense_rows(&net.visual, hidden[3], 64, 320)
            .into_iter()
            .map(|v| 0.12 * v.tanh()),
    );
    words
}

fn proposal(
    net: &Network,
    mut memory: Vec<f64>,
    state: &State,
    channel: u8,
    previous: Digest32,
    output: &mut impl Write,
) -> Outcome<(Vec<f64>, Digest32)> {
    memory.extend(normalized(state));
    let hidden: Vec<_> = net.predict.apply(&memory).into_iter().map(silu).collect();
    let words = heads(net, [&hidden; 4]);
    let mut payload = Vec::with_capacity(464 * 8);
    write_values(&mut payload, &hidden)?;
    write_values(&mut payload, &state.boundary)?;
    for block in state.active {
        write_values(&mut payload, &block)?;
    }
    for block in state.age {
        write_values(&mut payload, &block)?;
    }
    write_values(&mut payload, &state.escape)?;
    let digest = Digest32::of_parts(&[DOM, previous.as_array(), &[channel], &payload]);
    write_values(output, &words)?;
    Ok((hidden, digest))
}

fn run_one(
    session_id: u64,
    net: &Network,
    input: &mut impl Read,
    output: &mut impl Write,
) -> Outcome<()> {
    let budget = 8u8;
    let limit = 2u16;
    let x = vector(input, 260)?;
    let cue = x[256..].to_vec();
    let (h, u) = net.encode(x, 0, 0)?;
    let physical = net.initial(u)?;
    let mut current = advance(
        &physical,
        physical.initial_state().map_err(|_| "initial")?,
        u,
    )?;
    let (base, latent_digest) = proposal(net, h, &current, 0, Digest32::ZERO, output)?;
    let mut hidden = [base, Vec::new(), Vec::new(), Vec::new(), Vec::new()];
    let mut path = 0usize;
    let mut ledger = Session::new(Config {
        session_id,
        budget_macs: EMIT + u64::from(limit) * REFINE,
        emit_macs: EMIT,
        refine_macs: REFINE,
        max_refinements: limit,
        portfolio_index: u32::from(budget),
        latent_digest,
    })?;
    let mut mask = 0u8;
    let (source, debit, version) = loop {
        if ledger.phase() != Phase::Ready {
            return Err("phase".into());
        }
        output.write_all(ledger.snapshot().latent_digest.as_array())?;
        output.write_all(&ledger.remaining_macs().to_le_bytes())?;
        output.flush()?;
        let g = byte(input)?;
        if g > 2 || g & mask != 0 || 2 * (mask | g) > budget {
            return Err("invalid grant".into());
        }
        let advantage = vector(input, 2)?;
        // Always receive the feasible fallback before deciding to read any more input.
        let mut src = [0u8; 4];
        input.read_exact(&mut src)?;
        if src
            .iter()
            .any(|s| *s > 4 || hidden[usize::from(*s)].is_empty())
        {
            return Err("source not granted".into());
        }
        let charge = src.iter().fold(2 * mask, |v, s| v + u8::from(*s != 0));
        if charge > budget {
            return Err("over budget".into());
        }
        let candidates = [
            Value {
                action: Act::Emit,
                value: advantage[0],
                cost_macs: EMIT,
            },
            Value {
                action: Act::Refine,
                value: advantage[1],
                cost_macs: REFINE,
            },
        ];
        let actions = if g == 0 {
            &candidates[..1]
        } else {
            &candidates[..]
        };
        let step = ledger.choose(ledger.snapshot(), actions)?;
        match step.action {
            Act::Emit => {
                break (src, charge, step.version);
            }
            Act::Refine => {
                if g == 0 {
                    return Err("missing grant".into());
                }
                output.write_all(&[g])?;
                output.flush()?;
                let next = vector(input, 260)?;
                if next[256..] != cue {
                    return Err("changed disclosure".into());
                }
                let (memory, drive) = net.encode(next, g, mask | g)?;
                path = match (path, g) {
                    (0, 1) => 1,
                    (0, 2) => 2,
                    (1, 2) => 3,
                    (2, 1) => 4,
                    _ => return Err("inconsistent path".into()),
                };
                current = advance(&physical, current, drive)?;
                let mut s = ledger.snapshot();
                let (candidate, digest) =
                    proposal(net, memory, &current, g, s.latent_digest, output)?;
                hidden[path] = candidate;
                s.latent_digest = digest;
                ledger.confirm_refinement(s)?;
                mask |= g;
            }
        }
    };
    let final_values = heads(net, source.map(|s| hidden[usize::from(s)].as_slice()));
    output.write_all(&[0, u8::try_from(path)?, debit])?;
    write_values(output, &final_values)?;
    output.flush()?;
    let mut digests = [Digest32::ZERO; 4];
    for item in &mut digests {
        let mut len = [0u8; 4];
        input.read_exact(&mut len)?;
        let size = u32::from_le_bytes(len);
        if !(1..=131072).contains(&size) {
            return Err("invalid output length".into());
        }
        let mut payload = vec![0u8; size as usize];
        input.read_exact(&mut payload)?;
        *item = Digest32::of_bytes(&payload);
    }
    ledger.confirm_emission(session_id, version, digests)?;
    if ledger.phase() != Phase::Sealed || ledger.output_digests() != Some(digests) {
        return Err("seal".into());
    }
    output.write_all(&version.to_le_bytes())?;
    output.write_all(&ledger.remaining_macs().to_le_bytes())?;
    let used = BEGIN + EMIT + u64::from(mask.count_ones()) * REFINE;
    output.write_all(&used.to_le_bytes())?;
    for digest in digests {
        output.write_all(digest.as_array())?;
    }
    output.flush()?;
    Ok(())
}

fn main() -> Outcome<()> {
    let mut input = io::BufReader::new(io::stdin().lock());
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut magic = [0u8; 8];
    input.read_exact(&mut magic)?;
    if magic != *b"NDU90001" {
        return Err("version".into());
    }
    let mut count = [0u8; 4];
    input.read_exact(&mut count)?;
    let n = u32::from_le_bytes(count);
    if !(1..=8192).contains(&n) {
        return Err("count".into());
    }
    let weights = vector(&mut input, COUNT)?;
    let net = Network::load(&weights);
    for i in 1..=n {
        run_one(u64::from(i), &net, &mut input, &mut output)?;
    }
    if input.read(&mut [0; 1])? != 0 {
        return Err("trailing".into());
    }
    Ok(())
}
