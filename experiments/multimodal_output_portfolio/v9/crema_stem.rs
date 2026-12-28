//! Streamed fixed-size CREMA-D observation adapter for the original Hepta stem.
//! One missing mask, 4 prompt bits, 4x40 spectral bytes and two 10x10 frames.
//! Byte-valued channels use the exactly representable input scale 1/256.

use std::error::Error;
use std::io::{self, Read, Write};

use codex_hepta_neuron::{
    ModalityInputV1, ModalityProjectorV1, MultimodalStemProjectionV1, MultimodalStemRequestV1,
    canonical_modality_projector_digest_v1, canonical_multimodal_source_digest_v1,
};
use codex_hepta_types::{Generation, StableId};

const Q: i64 = 1 << 24;
const SHAPE: [(&str, usize, usize); 4] = [
    ("text", 4, 4),
    ("audio", 160, 40),
    ("image", 100, 100),
    ("video", 100, 100),
];

fn build(g: Generation) -> Result<MultimodalStemProjectionV1, Box<dyn Error>> {
    let mut projectors = Vec::new();
    for (name, n, m) in SHAPE {
        let id = StableId::new(format!("modality:crema-{name}"))?;
        let mut w = vec![0; m * n];
        for j in 0..n {
            w[(j % m) * n + j] = Q / i64::try_from(n / m)?;
        }
        let b = vec![0; m];
        let digest = canonical_modality_projector_digest_v1(&id, g, n, m, &w, &b);
        projectors.push(ModalityProjectorV1::new(id, g, digest, n, m, w, b)?);
    }
    Ok(MultimodalStemProjectionV1::new(g, projectors)?)
}

fn main() -> Result<(), Box<dyn Error>> {
    let g = Generation::new(1)?;
    let stem = build(g)?;
    let mut reader = io::stdin().lock();
    let mut writer = io::BufWriter::new(io::stdout().lock());
    let mut packet = [0_u8; 365];
    while reader.read(&mut packet[..1])? != 0 {
        reader.read_exact(&mut packet[1..])?;
        let missing = packet[0];
        if missing > 15 {
            return Err("invalid modality mask".into());
        }
        let mut offset = 1;
        let mut inputs = Vec::new();
        for (i, projector) in stem.projectors().iter().enumerate() {
            let bytes = &packet[offset..offset + projector.input_width()];
            offset += bytes.len();
            if missing & (1 << i) != 0 {
                if bytes.iter().any(|&x| x != 0) {
                    return Err("unexpected missing payload".into());
                }
                continue;
            }
            if i == 0 && bytes.iter().copied().map(u32::from).sum::<u32>() != 1 {
                return Err("invalid prompt".into());
            }
            let unit = if i == 0 { Q } else { Q / 256 };
            inputs.push(ModalityInputV1 {
                modality_id: projector.modality_id().clone(),
                features_q24: bytes.iter().map(|&v| i64::from(v) * unit).collect(),
            });
        }
        let result = stem.project(&MultimodalStemRequestV1 {
            generation: g,
            source_digest: canonical_multimodal_source_digest_v1(&inputs),
            modality_manifest_digest: stem.manifest_digest(),
            inputs,
        })?;
        writer.write_all(&[u8::try_from(result.missing_mask())?])?;
        writer.write_all(result.source_digest().as_array())?;
        writer.write_all(result.manifest_digest().as_array())?;
        writer.write_all(result.stem_digest().as_array())?;
        for &q in result.feature_vector_q24() {
            writer.write_all(&i32::try_from(q)?.to_le_bytes())?;
        }
        writer.flush()?;
    }
    Ok(())
}
