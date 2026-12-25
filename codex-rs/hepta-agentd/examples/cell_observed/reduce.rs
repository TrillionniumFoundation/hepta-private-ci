//! Independent integer reconstruction of the HIA trial, including its stopping time.
//! Inputs are fixed-size observer files, never arbitrary model or service requests.
use super::read;
use std::path::Path;

const SCALE: i64 = 1 << 14;
const S: i64 = 1 << 32;
const LIMIT: i64 = 200 * S;
const STAKES: [i64; 5] = [1, 2, 4, 8, 12];

pub fn words(path: &Path) -> Vec<i64> {
    let bytes = read(path);
    assert_eq!(bytes.len() % 8, 0);
    bytes
        .chunks_exact(8)
        .map(|chunk| i64::from_le_bytes(chunk.try_into().expect("word")))
        .collect()
}

fn counts(word: i64) -> [i64; 10] {
    assert!((0..1 << 33).contains(&word));
    let values = std::array::from_fn(|i| (word >> (3 * i)) & 7);
    assert_eq!(values.iter().sum::<i64>(), 7);
    assert_eq!(values.iter().copied().max(), Some(word >> 30));
    values
}

fn index(view: i64, word: i64) -> usize {
    assert!((0..4).contains(&view));
    let hist = counts(word);
    let high = word >> 30;
    let first = hist.iter().position(|&n| n == high).expect("maximum");
    usize::try_from(view * 80 + high * 10).expect("vote index") + first
}

fn loss(word: i64, label: i64) -> i64 {
    assert!((0..10).contains(&label));
    let mut v = counts(word);
    v[usize::try_from(label).expect("class")] -= 7;
    v.into_iter().map(|x| x * x).sum()
}

fn round(delta: i64, n: i64) -> i64 {
    if n == 0 {
        return 0;
    }
    delta.signum() * ((delta.abs() + (n - 1) / 2) / n)
}

pub fn training(root: &Path, g: i64, proposal: &[i64]) {
    let samples = words(&root.join("dataset.bin"));
    let episode = words(&root.join("experience.bin"));
    assert_eq!(samples.len(), 2048 * 5);
    assert_eq!(episode.len(), 2048 * 7);
    let mut sums = [0_i64; 320];
    let mut mass = [0_i64; 320];
    for (r, a) in samples.chunks_exact(5).zip(episode.chunks_exact(7)) {
        assert_eq!(&r[..3], &a[..3]);
        assert_eq!(r[4], a[5]);
        if a[3] == 59 {
            assert_eq!(a[4], r[3]);
        }
        let idx = index(r[1], r[2]);
        sums[idx] += loss(r[2], r[4]) - loss(r[3], r[4]);
        mass[idx] += 1;
    }
    let mut table = [0_i64; 320];
    for v in 0..4 {
        let mut best = 0;
        let mut total = 0;
        let mut cutoff = 0;
        for t in 0..8 {
            let start = v * 80 + t * 10;
            let sum = sums[start..start + 10].iter().sum::<i64>();
            let n = mass[start..start + 10].iter().sum::<i64>();
            total += sum - 7 * n;
            if total > best {
                best = total;
                cutoff = t;
            }
            if g == 2 {
                for j in start..start + 10 {
                    let prior = round((sum - sums[j]) * SCALE, n - mass[j]);
                    table[j] = prior + round(sums[j] * SCALE - mass[j] * prior, mass[j] + 16);
                }
            }
        }
        if g == 1 {
            table[v * 80..v * 80 + (cutoff + 1) * 10].fill(8 * SCALE);
        }
    }
    assert_eq!(proposal, table);
}

pub fn usage(root: &Path, stem: &str, policy: &[i64], start: i64, size: usize) -> (i64, i64) {
    assert_eq!(words(&root.join(format!("{stem}.readback"))), policy);
    let rows = words(&root.join(stem));
    assert_eq!(rows.len(), size * 7);
    let mut reads = 0;
    let mut bill = 0;
    for (id, row) in (start..).zip(rows.chunks_exact(7)) {
        assert_eq!(id, row[0]);
        let buy = policy[index(row[1], row[2])] > 7 * SCALE;
        assert_eq!(row[3], if buy { 59 } else { 0 });
        if !buy {
            assert_eq!(row[4], row[2]);
        }
        let charged = loss(row[4], row[5]) + 7 * i64::from(buy);
        assert_eq!(charged, row[6]);
        reads += i64::from(buy);
        bill += charged;
    }
    (reads, bill)
}

pub fn evaluation(root: &Path, parent: &[i64], child: &[i64]) -> (i64, usize) {
    let cheap = words(&root.join("cheap.bin"));
    let paid = words(&root.join("purchases.bin"));
    let verdict = words(&root.join("verdict.bin"));
    assert_eq!(cheap.len(), 48000);
    assert_eq!(paid.len() % 3, 0);
    assert_eq!(verdict.len(), 12);
    let mut observed = paid.chunks_exact(3);
    let mut taken = 0;
    let mut weights = [[S; 5]; 2];
    let mut decision = 0;
    let mut done = false;
    for (i, row) in (0_i64..).zip(cheap.chunks_exact(2)) {
        let j = index(row[0], row[1]);
        let old = parent[j] > 7 * SCALE;
        let new = child[j] > 7 * SCALE;
        if old == new || done {
            continue;
        }
        let event = observed.next().expect("missing disagreement observation");
        assert_eq!(event[0], i);
        let gross = loss(row[1], event[2]) - loss(event[1], event[2]) - 7;
        let delta = if new { gross } else { -gross };
        assert!(delta.abs() <= 105);
        for (vector, sign) in weights.iter_mut().zip([1, -1]) {
            for (w, k) in vector.iter_mut().zip(STAKES) {
                let added = (*w * sign * k * delta).div_euclid(16 * 105);
                *w = (*w + added).min(LIMIT);
            }
        }
        taken += 1;
        let [yes, no] = weights.map(|v| v.into_iter().sum::<i64>() >= LIMIT);
        decision = match (yes, no) {
            (true, false) => 1,
            (false, true) => 2,
            _ => 0,
        };
        done = yes || no || taken == 4096;
    }
    assert_eq!(observed.len(), 0);
    assert_eq!(&verdict[..5], &weights[0]);
    assert_eq!(&verdict[5..10], &weights[1]);
    assert_eq!(verdict[10], decision);
    assert_eq!(usize::try_from(verdict[11]), Ok(taken));
    (decision, taken)
}
