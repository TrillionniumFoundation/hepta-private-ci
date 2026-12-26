//! Replay the existing multimodal stem -> shared Encoder -> two Cells and a readout.
//! Host arguments are paths to local test fixtures and their expected digests.
#![forbid(unsafe_code)]
use std::error::Error;
use std::io::Read;
use std::io::Write;

use codex_hepta_neuron::ModalityInputV1;
use codex_hepta_neuron::ModalityProjectorV1;
use codex_hepta_neuron::MultimodalStemProjectionV1;
use codex_hepta_neuron::MultimodalStemRequestV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_modality_projector_digest_v1;
use codex_hepta_neuron::canonical_multimodal_source_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::hcsn_rollover::RolloverEncoder;
use codex_hepta_neuron::hcsn_rollover::RolloverHead;
use codex_hepta_neuron::hcsn_rollover::Window;
use codex_hepta_neuron::hcsn_rollover::memory::Reset;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

fn identity(
    id: StableId,
    generation: Generation,
    width: usize,
) -> Result<ModalityProjectorV1, Box<dyn Error>> {
    let mut weights = vec![0; width * width];
    for j in 0..width {
        weights[j * width + j] = 1 << 24;
    }
    let bias = vec![0; width];
    let digest =
        canonical_modality_projector_digest_v1(&id, generation, width, width, &weights, &bias);
    Ok(ModalityProjectorV1::new(
        id, generation, digest, width, width, weights, bias,
    )?)
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if let [mode, table] = args.as_slice()
        && mode == "--memory"
    {
        return memory(table, Reset::Proportional);
    }
    if let [mode, table] = args.as_slice()
        && mode == "--fast-memory"
    {
        return memory(table, Reset::Observer);
    }
    if let [mode, table] = args.as_slice()
        && mode == "--planned-memory"
    {
        return memory(table, Reset::Planned);
    }
    if let [mode, table] = args.as_slice()
        && mode == "--onset"
    {
        return onset(table);
    }
    if args == ["--relay"] {
        return relay();
    }
    let [model, pin, head, head_pin] = args.as_slice() else {
        return Err("expected model, digest, head and digest".into());
    };
    let encoder_digest = pin.parse::<Digest32>()?;
    let generation = Generation::new(/*value*/ 1)?;
    let driver = RolloverEncoder::load(&std::fs::read(model)?, encoder_digest, generation)?;
    let classifier = RolloverHead::load(&std::fs::read(head)?, head_pin.parse()?, &driver)?;
    let (ids, width) = match driver.window() {
        Window::AudioVideo => (
            vec![
                StableId::new("modality:audio")?,
                StableId::new("modality:video")?,
            ],
            120,
        ),
        Window::Motion => (vec![StableId::new("modality:motion")?], 96),
    };
    let mut owner = SharedEncoderOwnerV1::new(encoder_digest, generation, driver)?;
    let projectors = ids
        .iter()
        .map(|id| identity(id.clone(), generation, width))
        .collect::<Result<Vec<_>, _>>()?;
    let stem = MultimodalStemProjectionV1::new(generation, projectors)?;
    let cells = [StableId::new("cell:a")?, StableId::new("cell:b")?];
    let mut raw = Vec::new();
    const LIMIT: u64 = 16_000_000;
    std::io::stdin().take(LIMIT + 1).read_to_end(&mut raw)?;
    let size = 1 + ids.len() * width * 8;
    if raw.len() as u64 > LIMIT || raw.is_empty() || !raw.len().is_multiple_of(size) {
        return Err("bad window record".into());
    }
    let mut output = Vec::new();
    for (i, row) in raw.chunks_exact(size).enumerate() {
        let present = row[0];
        if present == 0 || present >= 1 << ids.len() {
            return Err("bad modality mask".into());
        }
        let mut inputs = Vec::new();
        for (slot, (part, id)) in row[1..].chunks_exact(width * 8).zip(&ids).enumerate() {
            if present & (1 << slot) == 0 {
                if part.iter().any(|b| *b != 0) {
                    return Err("unexpected data in missing slot".into());
                }
                continue;
            }
            let mut values = Vec::with_capacity(width);
            for bytes in part.chunks_exact(8) {
                values.push(i64::from_le_bytes(bytes.try_into()?));
            }
            inputs.push(ModalityInputV1 {
                modality_id: id.clone(),
                features_q24: values,
            });
        }
        let projected = stem.project(&MultimodalStemRequestV1 {
            generation,
            source_digest: canonical_multimodal_source_digest_v1(&inputs),
            modality_manifest_digest: stem.manifest_digest(),
            inputs,
        })?;
        let vector = projected.feature_vector_q24();
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("example:hx:{i}"))?,
            generation,
            encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(vector),
            input_features_q24: vector.to_vec(),
        };
        let batch = owner.encode_for_cells(&request, &cells)?;
        let a = batch.features_for_cell(&cells[0]).ok_or("first cell")?;
        let b = batch.features_for_cell(&cells[1]).ok_or("second cell")?;
        if !std::ptr::eq(a, b) {
            return Err("not shared".into());
        }
        for x in a {
            output.extend_from_slice(&x.to_le_bytes())
        }
        for score in classifier.predict(&batch)? {
            output.extend_from_slice(&score.to_le_bytes())
        }
    }
    std::io::stdout().lock().write_all(&output)?;
    Ok(())
}
fn relay() -> Result<(), Box<dyn Error>> {
    use codex_hepta_neuron::hcsn_rollover::relay::Receiver;
    use codex_hepta_neuron::hcsn_rollover::relay::quote;
    // Four floats per row: two sender margins, two relative read errors.
    const LIMIT: u64 = 8_000_000;
    let mut buf = Vec::new();
    std::io::stdin().take(LIMIT + 1).read_to_end(&mut buf)?;
    if buf.is_empty() || buf.len() as u64 > LIMIT || !buf.len().is_multiple_of(32) {
        return Err("bad relay record size".into());
    }
    let mut out = Vec::new();
    for row in buf.chunks_exact(32) {
        let mut values = [0.0; 4];
        for (v, data) in values.iter_mut().zip(row.chunks_exact(8)) {
            *v = f64::from_le_bytes(data.try_into()?);
        }
        let [a, b, u, v] = values;
        let q = [quote(a)? * (1.0 + u), quote(b)? * (1.0 + v)];
        for x in q {
            out.extend_from_slice(&x.to_le_bytes())
        }
        for receiver in [Receiver::Eighth, Receiver::Twelfth] {
            let y = receiver.write(q)?;
            for x in [y.amplitude, y.gradient[0], y.gradient[1]] {
                out.extend_from_slice(&x.to_le_bytes());
            }
        }
    }
    std::io::stdout().lock().write_all(&out)?;
    Ok(())
}
fn memory(table: &str, policy: Reset) -> Result<(), Box<dyn Error>> {
    use codex_hepta_neuron::hcsn_rollover::memory::Calibration;
    use codex_hepta_neuron::hcsn_rollover::memory::receive;
    let model = Calibration::load(&std::fs::read(table)?)?;
    let mut slot = model.quiet()?;
    const LIMIT: u64 = 9 * 65_536;
    let mut buf = Vec::new();
    std::io::stdin().take(LIMIT + 1).read_to_end(&mut buf)?;
    if buf.is_empty() || buf.len() as u64 > LIMIT || !buf.len().is_multiple_of(9) {
        return Err("expected a sequence of (f64 write, u8 read lag)".into());
    }
    let mut output = Vec::new();
    for row in buf.chunks_exact(9) {
        slot.replace_with(f64::from_le_bytes(row[..8].try_into()?), policy)?;
        let pair = slot.read(usize::from(row[8]))?;
        let pulse = receive(pair)?;
        for x in [
            pair[0],
            pair[1],
            pulse.drive,
            pulse.gradient[0],
            pulse.gradient[1],
        ] {
            output.extend_from_slice(&x.to_le_bytes());
        }
    }
    std::io::stdout().lock().write_all(&output)?;
    Ok(())
}
fn onset(table: &str) -> Result<(), Box<dyn Error>> {
    use codex_hepta_neuron::hcsn_rollover::memory::Calibration;
    use codex_hepta_neuron::hcsn_rollover::memory::Onset;

    let cells = Calibration::load(&std::fs::read(table)?)?;
    let mut buf = Vec::new();
    const LIMIT: u64 = 8 + 8192 * 4096;
    std::io::stdin().take(LIMIT + 1).read_to_end(&mut buf)?;
    if buf.len() < 8200 || buf.len() as u64 > LIMIT || !(buf.len() - 8).is_multiple_of(8192) {
        return Err("expected one scale and up to 4096 chains of 1024 contributions".into());
    }
    let scale = f64::from_le_bytes(buf[..8].try_into()?);
    let sender = Onset::new(&cells, scale)?;
    let receiver = Onset::new(&cells, scale)?;
    let mut output = Vec::new();
    for row in buf[8..].chunks_exact(8192) {
        let mut score = 0.0;
        let mut peak = 0.0_f64;
        for data in row.chunks_exact(8) {
            let input = score + f64::from_le_bytes(data.try_into()?);
            score = receiver.decode(sender.encode(input)?)?;
            peak = peak.max((score - input).abs() * scale);
        }
        output.extend_from_slice(&score.to_le_bytes());
        output.extend_from_slice(&peak.to_le_bytes());
    }
    std::io::stdout().lock().write_all(&output)?;
    Ok(())
}
