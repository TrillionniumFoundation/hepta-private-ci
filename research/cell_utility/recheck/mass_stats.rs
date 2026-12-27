//! Research example for exact grouped moments. No network or authority.
use codex_hepta_neuron::{
    HeadLearningContractV1 as Spec, HeadLearningErrorV1 as Error, HeadStatisticsV1 as Stats,
    HeadTrainingRowV1 as Row,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use std::io::{self, Read, Write};

const Q: i64 = 1 << 24;
struct Event {
    id: u16,
    peer: u8,
    label: u8,
    x: Vec<i64>,
}

fn spec(group: u8, rev: bool) -> Spec {
    let mut ids: Vec<_> = (0..15)
        .map(|k| StableId::new(format!("intent:{}", group * 15 + k)).unwrap())
        .collect();
    if rev {
        ids.reverse();
    }
    Spec {
        encoder_digest: Digest32::of_bytes(b"archived:unit-M"),
        feature_schema_digest: Digest32::of_bytes(b"massive:m:63/31,+1"),
        normalization_digest: Digest32::of_bytes(b"l2:64:then-q24"),
        target_units_digest: Digest32::of_bytes(b"binary:one-hot-global:60"),
        objective_digest: Digest32::of_bytes(b"global-count^-0.5;ridge=0.25;bias=0"),
        prior_digest: Digest32::of_bytes(b"zero"),
        generation: Generation::new(1).unwrap(),
        feature_width: 64,
        action_ids: ids,
    }
}

fn row(e: &Event, group: u8, rev: bool) -> Row {
    let mut y: Vec<i64> = (0..15)
        .map(|k| if e.label == group * 15 + k { Q } else { 0 })
        .collect();
    if rev {
        y.reverse();
    }
    Row {
        sample_id: Digest32::of_bytes(format!("pinned-m:train:{}", e.id).as_bytes()),
        features_q24: e.x.clone(),
        targets_q24: y,
    }
}

fn make(data: &[Event], mask: u8, group: u8, rev: bool) -> Stats {
    let rows: Vec<_> = data
        .iter()
        .filter(|e| mask & (1 << e.peer) != 0)
        .map(|e| row(e, group, rev))
        .collect();
    Stats::from_rows(spec(group, rev), &rows).unwrap()
}

fn compare_orders(
    prev: Option<&Stats>,
    seen: usize,
    local: &[(Stats, Stats)],
    all: &[Stats],
) -> usize {
    let mut checked = 0;
    for (j, (direct, rev)) in local.iter().enumerate() {
        let bit = 1 << j;
        if bit & seen != 0 {
            continue;
        }
        let next = match prev {
            None => direct.clone(),
            Some(p) => {
                let aligned = p
                    .merge_permuted(rev, &(0..15).rev().collect::<Vec<_>>())
                    .unwrap();
                assert_eq!(aligned, p.merge_exact(direct).unwrap());
                aligned
            }
        };
        let mask = seen | bit;
        assert_eq!(all[mask - 1], next);
        checked += 1 + compare_orders(Some(&next), mask, local, all);
    }
    checked
}

fn negatives(data: &[Event], g: u8, local: &[(Stats, Stats)]) {
    let a = &local[0].0;
    let b = &local[1].1;
    assert_eq!(a.merge_exact(a), Err(Error::DuplicateSample));
    assert_eq!(a.merge_exact(b), Err(Error::ContractMismatch));
    assert_eq!(
        a.merge_permuted(b, &(0..15).collect::<Vec<_>>()),
        Err(Error::InvalidPermutation)
    );
    assert_eq!(
        a.merge_permuted(b, &[0; 15]),
        Err(Error::InvalidPermutation)
    );
    let e = data.iter().find(|e| e.peer == 1).unwrap();
    for kind in 0..2 {
        let mut changed = spec(g, false);
        if kind == 0 {
            changed.target_units_digest = Digest32::of_bytes(b"foreign");
        } else {
            changed.generation = Generation::new(2).unwrap();
        }
        let wrong = Stats::from_rows(changed, &[row(e, g, false)]).unwrap();
        assert_eq!(a.merge_exact(&wrong), Err(Error::ContractMismatch));
    }
}

fn cross_check(e: &Event) {
    // A different group emits an extra one. Every group has legal moments,
    // identical sample, count and Gram, but the global target has two ones.
    let foreign = (e.label / 15 + 1) % 4;
    let mut count = 0;
    let mut reference = None;
    for g in 0..4 {
        let mut r = row(e, g, false);
        if g == foreign {
            r.targets_q24[0] = Q;
        }
        let part = Stats::from_rows(spec(g, false), &[r]).unwrap();
        if let Some(prior) = &reference {
            assert_eq!(part.gram_q48(), prior);
        }
        reference = Some(part.gram_q48().to_vec());
        count += part.rhs_q48().chunks_exact(65).map(|r| r[64]).sum::<i128>();
    }
    assert_eq!(count, 2 * i128::from(Q).pow(2));
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut magic = [0; 8];
    input.read_exact(&mut magic)?;
    assert_eq!(&magic, b"MSTAT001");
    let mut data = Vec::new();
    for _ in 0..114 {
        let mut bytes = [0; 516];
        input.read_exact(&mut bytes)?;
        let e = Event {
            id: u16::from_le_bytes([bytes[0], bytes[1]]),
            peer: bytes[2],
            label: bytes[3],
            x: bytes[4..]
                .chunks_exact(8)
                .map(|r| i64::from_le_bytes(r.try_into().unwrap()))
                .collect(),
        };
        assert!(e.id < 712 && e.peer < 4 && e.label < 60);
        data.push(e);
    }
    assert_eq!(input.read(&mut [0; 1])?, 0);
    cross_check(&data[0]);
    for g in 0..4 {
        let local: Vec<_> = (0..4)
            .map(|j| (make(&data, 1 << j, g, false), make(&data, 1 << j, g, true)))
            .collect();
        negatives(&data, g, &local);
        let all: Vec<_> = (1..16).map(|m| make(&data, m, g, false)).collect();
        assert_eq!(compare_orders(None, 0, &local, &all), 64);
        for a in all {
            for value in a.gram_q48().iter().chain(a.rhs_q48()) {
                out.write_all(&value.to_le_bytes())?;
            }
        }
    }
    out.flush()
}
