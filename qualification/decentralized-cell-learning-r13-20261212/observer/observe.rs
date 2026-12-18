//! Unprivileged in-memory learner. The embedding host owns the authorization boundary.
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::io::{self};
const D: usize = 62;
const Q: i64 = 1 << 24;
type R<T> = Result<T, Box<dyn Error>>;
fn take<const N: usize>(r: &mut impl Read) -> io::Result<[u8; N]> {
    let mut data = [0; N];
    r.read_exact(&mut data)?;
    Ok(data)
}
fn x(bits: u64) -> Vec<i64> {
    assert!(bits >> 61 == 0);
    (0..61).map(|j| (((bits >> j) & 1) as i64) * Q).collect()
}
fn contract(enc: Digest32, lo: usize, hi: usize, g: Generation) -> R<HeadLearningContractV1> {
    Ok(HeadLearningContractV1 {
        encoder_digest: enc,
        feature_schema_digest: enc,
        normalization_digest: Digest32::of_bytes(b"lsb61.identity"),
        target_units_digest: Digest32::of_bytes(b"visible.action.onehot.q24"),
        objective_digest: Digest32::of_bytes(b"squared.error.unit"),
        prior_digest: Digest32::of_bytes(b"ridge.4.with.bias"),
        generation: g,
        feature_width: 61,
        action_ids: (lo..hi)
            .map(|i| StableId::new(format!("action:{i}")))
            .collect::<Result<_, _>>()?,
    })
}
struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}
// Solve (X'X + 4I) W = X'Y by Cholesky from the native merged Q48 integers.
fn fit(s: &HeadStatisticsV1) -> Vec<Vec<f64>> {
    let unscale = |x: i128| (x >> 48) as f64;
    let mut l = vec![0.0; D * D];
    for i in 0..D {
        for j in 0..=i {
            let mut v = unscale(s.gram_q48()[i * D + j]);
            for k in 0..j {
                v -= l[i * D + k] * l[j * D + k];
            }
            l[i * D + j] = if i == j {
                (v + 4.).sqrt()
            } else {
                v / l[j * D + j]
            };
        }
    }
    s.rhs_q48()
        .chunks_exact(D)
        .map(|row| {
            let mut w: Vec<_> = row.iter().copied().map(unscale).collect();
            for i in 0..D {
                for j in 0..i {
                    w[i] -= l[i * D + j] * w[j];
                }
                w[i] /= l[i * D + i];
            }
            for i in (0..D).rev() {
                for j in i + 1..D {
                    w[i] -= l[j * D + i] * w[j];
                }
                w[i] /= l[i * D + i];
            }
            w
        })
        .collect()
}
fn main() -> R<()> {
    let mut r = io::BufReader::new(io::stdin().lock());
    let mut out = io::stdout().lock();
    let enc = Digest32::from_array(take(&mut r)?);
    let ids = [
        StableId::new("observer:first")?,
        StableId::new("observer:last")?,
    ];
    let g = Generation::new(1)?;
    let mut shared = SharedEncoderOwnerV1::new(enc, g, Identity)?;
    let mut stats: [Option<HeadStatisticsV1>; 2] = [None, None];
    let mut heads = Vec::<CellHeadV1>::new();
    let mut event = 0u64;
    let mut query = 0u64;
    loop {
        let mut op = [0u8];
        if r.read(&mut op)? == 0 {
            break;
        }
        match op[0] {
            1 => {
                let n = u32::from_le_bytes(take(&mut r)?);
                assert!(event + u64::from(n) <= 65536);
                let mut groups = BTreeMap::<u8, Vec<_>>::new();
                for _ in 0..n {
                    let name = Digest32::from_array(take(&mut r)?);
                    let [provider] = take(&mut r)?;
                    let bits = u64::from_le_bytes(take(&mut r)?);
                    let [action] = take(&mut r)?;
                    assert!(action < 27);
                    groups
                        .entry(provider)
                        .or_default()
                        .push((name, bits, usize::from(action)));
                }
                event += u64::from(n);
                let mut result = Vec::new();
                for (h, (lo, hi)) in [(0, 14), (14, 27)].into_iter().enumerate() {
                    let c = contract(enc, lo, hi, g)?;
                    for rows in groups.values() {
                        let data = rows
                            .iter()
                            .map(|(name, bits, a)| HeadTrainingRowV1 {
                                sample_id: *name,
                                features_q24: x(*bits),
                                targets_q24: (lo..hi).map(|j| i64::from(j == *a) * Q).collect(),
                            })
                            .collect::<Vec<_>>();
                        let part = HeadStatisticsV1::from_rows(c.clone(), &data)?;
                        stats[h] = Some(match &stats[h] {
                            None => part,
                            Some(old) => old.merge_exact(&part)?,
                        });
                    }
                    if let Some(s) = &stats[h] {
                        assert_eq!(s.sample_count() as u64, event);
                        result.extend(fit(s));
                    }
                }
                heads.clear();
                let mut raw = Vec::new();
                if !result.is_empty() {
                    assert!(result.iter().flatten().all(|v| v.is_finite()));
                    let bound = result
                        .iter()
                        .map(|w| w.iter().map(|x| x.abs()).sum::<f64>())
                        .fold(0.0, f64::max);
                    let mut scale = Q as f64;
                    while scale * bound + 64. > 8. * (Q as f64) {
                        scale *= 0.5;
                    }
                    // One common positive rescaling, so that the heads can compete.
                    for (h, (lo, hi)) in [(0, 14), (14, 27)].into_iter().enumerate() {
                        let mut weights = vec![0; (hi - lo + 2) * 61];
                        let mut bias = vec![0; hi - lo + 2];
                        for (j, row) in result[lo..hi].iter().enumerate() {
                            for k in 0..61 {
                                weights[j * 61 + k] = (row[k] * scale).round() as i64;
                            }
                            bias[j] = (row[61] * scale).round() as i64;
                        }
                        let stamp = canonical_cell_head_digest_v1(
                            &ids[h],
                            g,
                            enc,
                            61,
                            hi - lo,
                            &weights,
                            &bias,
                            0,
                        );
                        let head = CellHeadV1::new(
                            ids[h].clone(),
                            g,
                            enc,
                            stamp,
                            61,
                            hi - lo,
                            weights,
                            bias,
                            0,
                        )?;
                        contract(enc, lo, hi, g)?.require_head(&head)?;
                        raw.extend(stamp.as_array());
                        heads.push(head);
                    }
                }
                out.write_all(&(event as u32).to_le_bytes())?;
                out.write_all(Digest32::of_bytes(&raw).as_array())?;
            }
            2 => {
                assert_eq!(heads.len(), 2);
                query += 1;
                let features = x(u64::from_le_bytes(take(&mut r)?));
                let req = SharedEncoderRequestV1 {
                    request_id: StableId::new(format!("request:{query}"))?,
                    generation: g,
                    encoder_digest: enc,
                    input_digest: canonical_shared_encoder_input_digest_v1(&features),
                    input_features_q24: features,
                };
                let batch = shared.encode_for_cells(&req, &ids)?;
                let mut all = Vec::new();
                for h in &heads {
                    all.extend_from_slice(&h.evaluate(&batch)?.action_logits_q24);
                }
                let best = all
                    .iter()
                    .enumerate()
                    .max_by_key(|(j, v)| (**v, std::cmp::Reverse(*j)))
                    .ok_or("empty")?
                    .0;
                out.write_all(&[best as u8])?;
            }
            _ => return Err("unknown operation".into()),
        }
        out.flush()?;
    }
    Ok(())
}
