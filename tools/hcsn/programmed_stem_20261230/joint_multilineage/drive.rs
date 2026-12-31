use crate::{Input, Q, hash};
use codex_hepta_types::Digest32;
use serde_json::{Value, json};
use std::io::Read;

const FIELDS: [(&str, usize, usize); 10] = [
    ("legacy", 0, 25248),
    ("voice_second", 25248, 32736),
    ("symbol", 35840, 44336),
    ("temporal", 44336, 50336),
    ("vision", 50336, 56296),
    ("language", 56296, 60184),
    ("chain", 60184, 61464),
    ("voice_first", 61464, 68488),
    ("math", 68488, 70328),
    ("control", 70328, 70816),
];
fn pack(data: &[u8]) -> Vec<u8> {
    assert_eq!(data.len() % 8, 0);
    data.chunks(8)
        .map(|r| r.iter().enumerate().map(|(b, x)| x << b).sum())
        .collect()
}
pub struct Page {
    pub model: Digest32,
    pub duration: u64,
    pub sweep: Vec<Input>,
    pub spans: Value,
    limit: i64,
    cut: [i64; 32],
    life: [i32; 32],
    heads: [[i64; 7]; 7],
}
pub struct Board {
    pub rows: Vec<Input>,
    pub answers: Vec<Vec<(usize, i64)>>,
    pub diagnostics: Value,
}
impl Page {
    pub fn read() -> Self {
        let mut b = vec![];
        std::io::stdin().take(71681).read_to_end(&mut b).unwrap();
        let model = hash(&b);
        assert_eq!(
            model.to_string(),
            "95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6"
        );
        assert_eq!(b.len(), 71680);
        assert!(b.iter().all(|&j| j <= 1));
        assert!(
            b[32736..35840]
                .iter()
                .chain(b[70816..].iter())
                .all(|&x| x == 0)
        );
        let mut joined = vec![];
        let mut spans = json!({});
        for (name, start, end) in FIELDS {
            let seq = &b[start..end];
            joined.extend_from_slice(seq);
            spans[name] = json!([start, end, seq.iter().filter(|&&x| x != 0).count()]);
        }
        assert_eq!(joined.len(), 67712);
        let sweep = joined
            .chunks_exact(64)
            .map(|r| std::array::from_fn(|j| if r[j] > 0 { Q } else { -Q }))
            .collect();
        let raw = pack(&b[44336..50336]);
        assert_eq!(&raw[..8], b"HXTEMP01");
        let cut = std::array::from_fn(|i| {
            let j = 654 + 3 * i;
            raw[j] as i64 + 256 * raw[j + 1] as i64 + 65536 * raw[j + 2] as i64
        });
        let life = std::array::from_fn(|i| (0..16).find(|j| cut[i] == 3_i64 << (18 - j)).unwrap());
        let control = pack(&b[70328..70816]);
        assert_eq!(
            hash(&control).to_string(),
            "d046d387b4754ca79009be45e20ba848813351af5a2b7aff8cb00eaa02583e86"
        );
        assert_eq!(&control[..4], b"JRC1");
        assert_eq!(
            u32::from_le_bytes(control[4..8].try_into().unwrap()),
            1_000_000
        );
        let duration = u16::from_le_bytes(control[8..10].try_into().unwrap()) as u64;
        let limit = u16::from_le_bytes(control[10..12].try_into().unwrap()) as i64;
        let heads = std::array::from_fn(|j| {
            let a: [i64; 7] = std::array::from_fn(|i| control[12 + 7 * j + i] as i8 as i64);
            assert_eq!(a, [1 << j, (j % 2) as i64, 1, -1, -1, 1, 1]);
            a
        });
        assert_eq!((duration, limit), (512, 999));
        Self {
            model,
            duration,
            spans,
            sweep,
            cut,
            life,
            heads,
            limit,
        }
    }
    pub fn tasks(&self) -> Board {
        let mut rows = vec![];
        let mut answers = vec![];
        let (
            mut eligible,
            mut without_guard,
            mut without_time,
            mut stale_schedule,
            mut ungrouped,
            mut selected,
            mut empty,
        ) = (0, 0, 0, 0, 0, 0, 0);
        for t in 0..512 {
            let batch = t / 16;
            let age = t % 16;
            let mut drive = [0; 64];
            let mut labels = vec![];
            for i in 0..32 {
                let j = (i + batch) % 7;
                let [n, sum, a0, a1, a2, a3, guard] = self.heads[j];
                let a = 1 + ((13 * i + 7 * batch) % 67) as i64;
                let d = ((5 * i + batch) % 9) as i64 - 3;
                let value = if sum == 1 {
                    n * (2 * a + (n - 1) * d) / 2
                } else {
                    a + (n - 1) * d
                };
                let offset = i64::from((3 * i + batch) % 11 == 0);
                let routed = value + offset;
                let second = value;
                let consistent =
                    guard == 0 || (a0 * routed + a1 * value == 0 && a2 * second + a3 * value == 0);
                let fresh = (1_i64 << (20 - age)) > self.cut[i];
                let within = (1..=self.limit).contains(&routed);
                if consistent && fresh && within {
                    drive[i] = routed * 65536;
                    drive[i + 32] = drive[i];
                }
                without_guard += usize::from(fresh && within && !consistent);
                without_time += usize::from(!fresh && within && consistent);
                stale_schedule +=
                    usize::from(consistent && within && fresh != (age <= (5 * i + 3) % 16));
                // Independent iterative contract. Do not recover expected values by dividing the drive.
                let terms = (0..(1 << j)).map(|s| a + s * d);
                let ref_value = if j % 2 == 0 {
                    terms.last().unwrap()
                } else {
                    terms.sum()
                };
                if age as i32 <= self.life[i] && offset == 0 && (1..=999).contains(&ref_value) {
                    labels.push((i, ref_value));
                }
            }
            labels.sort_by_key(|&(i, v)| (-v, i));
            eligible += labels.len();
            let mut counts = [0; 4];
            let mut keep = vec![];
            for &(i, v) in &labels {
                if counts[i / 8] < 2 && keep.len() < 5 {
                    keep.push((i, v));
                    counts[i / 8] += 1;
                }
            }
            selected += keep.len();
            empty += usize::from(keep.is_empty());
            ungrouped += usize::from(keep != labels[..labels.len().min(5)]);
            rows.push(drive);
            answers.push(keep);
        }
        let diagnostics = json!({"eligibility_windows":self.life,"requests":512*32,"admitted":eligible,"served":selected,
  "empty":empty,"admitted_without_consistency_extra":without_guard,"admitted_without_time_extra":without_time,
  "old_schedule_admission_changes":stale_schedule,"ungrouped_different_rounds":ungrouped});
        Board {
            rows,
            answers,
            diagnostics,
        }
    }
}
