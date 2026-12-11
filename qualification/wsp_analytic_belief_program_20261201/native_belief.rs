//! Supplied-law interval forecast and confidence-preserving terminal permutation.
//! The input has model tables, public schedules and completed observations only.
use std::env;
use std::fs;

#[derive(Clone, Copy, Debug)]
struct Interval {
    lo: f64,
    hi: f64,
}

fn down(x: f64) -> f64 {
    assert!(x.is_finite());
    if x == 0.0 {
        -f64::from_bits(1)
    } else if x > 0.0 {
        f64::from_bits(x.to_bits() - 1)
    } else {
        f64::from_bits(x.to_bits() + 1)
    }
}
fn up(x: f64) -> f64 {
    -down(-x)
}

impl Interval {
    fn point(x: f64) -> Self {
        assert!(x.is_finite() && x >= 0.0);
        Self { lo: x, hi: x }
    }
    fn add(self, rhs: Self) -> Self {
        if self.hi == 0.0 {
            return rhs;
        }
        if rhs.hi == 0.0 {
            return self;
        }
        Self {
            lo: down(self.lo + rhs.lo).max(0.0),
            hi: up(self.hi + rhs.hi),
        }
    }
    fn mul(self, rhs: Self) -> Self {
        if self.hi == 0.0 || rhs.hi == 0.0 {
            return Self::point(0.0);
        }
        Self {
            lo: down(self.lo * rhs.lo).max(0.0),
            hi: up(self.hi * rhs.hi),
        }
    }
    fn div(self, rhs: Self) -> Self {
        assert!(rhs.lo > 0.0);
        if self.hi == 0.0 {
            return Self::point(0.0);
        }
        Self {
            lo: down(self.lo / rhs.hi).max(0.0),
            hi: up(self.hi / rhs.lo),
        }
    }
}

struct Reader<'a> {
    data: &'a [u8],
    at: usize,
}
impl<'a> Reader<'a> {
    fn bytes(&mut self, n: usize) -> &'a [u8] {
        let end = self.at.checked_add(n).expect("input overflow");
        assert!(end <= self.data.len());
        let b = &self.data[self.at..end];
        self.at = end;
        b
    }
    fn u8(&mut self) -> u8 {
        self.bytes(1)[0]
    }
    fn u32(&mut self) -> usize {
        u32::from_le_bytes(self.bytes(4).try_into().unwrap()) as usize
    }
    fn f64(&mut self) -> f64 {
        let value = f64::from_le_bytes(self.bytes(8).try_into().unwrap());
        assert!(value.is_finite());
        value
    }
}

fn forecast(
    prior: &[Interval],
    tables: &[Vec<Interval>],
    emissions: &[[[Interval; 2]; 2]],
    positive: &[bool],
    observed: &[Option<usize>; 6],
    work: &mut u64,
) -> Interval {
    let n = prior.len();
    let mut mass = prior.to_vec();
    for tick in 0..6 {
        let mut next = vec![Interval::point(0.0); n];
        for j in 0..n {
            for i in 0..n {
                next[j] = next[j].add(mass[i].mul(tables[tick][i * n + j]));
                *work += 1;
            }
        }
        if let Some(symbol) = observed[tick] {
            let mut total = Interval::point(0.0);
            for j in 0..n {
                next[j] = next[j].mul(emissions[tick][usize::from(positive[j])][symbol]);
                total = total.add(next[j]);
            }
            assert!(total.lo > 0.0);
            for value in &mut next {
                *value = value.div(total);
            }
        }
        mass = next;
    }
    mass.iter()
        .zip(positive)
        .filter(|(_, p)| **p)
        .fold(Interval::point(0.0), |s, (v, _)| s.add(*v))
}

fn permute(mut scores: [f64; 6], probability: Interval) -> ([f64; 6], bool) {
    assert!(scores.iter().all(|x| x.is_finite()));
    assert!(scores[0] == 0.0 && scores[4] + scores[5] == 0.0);
    let swap = (probability.lo > 0.5 && scores[4] > scores[5])
        || (probability.hi < 0.5 && scores[5] > scores[4]);
    if swap {
        scores.swap(4, 5);
    }
    (scores, swap)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    assert_eq!(args.len(), 3, "native_belief INPUT OUTPUT");
    let data = fs::read(&args[1]).expect("read input");
    assert!(data.len() <= 32 * 1024 * 1024);
    let mut r = Reader { data: &data, at: 0 };
    assert_eq!(r.bytes(8), b"HBELIF01");
    let n = r.u32();
    let worlds = r.u32();
    assert!((2..=128).contains(&n) && (1..=4096).contains(&worlds));
    let positive: Vec<bool> = (0..n)
        .map(|_| {
            let x = r.u8();
            assert!(x <= 1);
            x == 1
        })
        .collect();
    let mut confusion = [[Interval::point(0.0); 2]; 2];
    for row in &mut confusion {
        for v in row {
            *v = Interval::point(r.f64());
            assert!(v.hi <= 1.0);
        }
    }
    let mut output = b"HBELIFO1".to_vec();
    output.extend_from_slice(&(worlds as u32).to_le_bytes());
    let mut work = 0u64;
    let mut total_keys = 0usize;
    let mut total_rows = 0usize;
    let mut swapped = 0usize;
    let mut ambiguous = 0usize;
    let mut maximum_width = 0.0f64;
    for _ in 0..worlds {
        let prior: Vec<Interval> = (0..n).map(|_| Interval::point(r.f64())).collect();
        let tables: Vec<Vec<Interval>> = (0..6)
            .map(|_| (0..n * n).map(|_| Interval::point(r.f64())).collect())
            .collect();
        let mut emissions = vec![[[Interval::point(0.0); 2]; 2]; 6];
        for emission in &mut emissions {
            let reliability = r.f64();
            assert!((0.5..=1.0).contains(&reliability));
            let rel = Interval::point(reliability);
            let noise = Interval {
                lo: down(1.0 - reliability).max(0.0),
                hi: up(1.0 - reliability),
            };
            for symbol in 0..2 {
                emission[0][symbol] = rel
                    .mul(confusion[0][symbol])
                    .add(noise.mul(confusion[1][symbol]));
                emission[1][symbol] = noise
                    .mul(confusion[0][symbol])
                    .add(rel.mul(confusion[1][symbol]));
            }
        }
        let keys = r.u32();
        let rows = r.u32();
        assert!(keys <= 20000 && rows <= 20000 && keys > 0 && rows > 0);
        total_keys += keys;
        total_rows += rows;
        assert!(total_keys <= 200000 && total_rows <= 1000000);
        let mut probabilities = Vec::with_capacity(keys);
        for _ in 0..keys {
            let tick = r.u8() as usize;
            let history = r.u8() as usize;
            assert!(tick <= 6 && history <= 3);
            let mut observed = [None; 6];
            for _ in 0..history {
                let boundary = r.u8() as usize;
                let symbol = r.u8() as usize;
                assert!(
                    boundary > 0
                        && boundary <= tick
                        && symbol <= 1
                        && observed[boundary - 1].is_none()
                );
                observed[boundary - 1] = Some(symbol);
            }
            let probability =
                forecast(&prior, &tables, &emissions, &positive, &observed, &mut work);
            maximum_width = maximum_width.max(probability.hi - probability.lo);
            probabilities.push(probability);
        }
        output.extend_from_slice(&(rows as u32).to_le_bytes());
        for _ in 0..rows {
            let key = r.u32();
            assert!(key < keys);
            let mut scores = [0.0; 6];
            for score in &mut scores {
                *score = r.f64();
            }
            let probability = probabilities[key];
            let (new_scores, changed) = permute(scores, probability);
            swapped += usize::from(changed);
            ambiguous += usize::from(probability.lo <= 0.5 && probability.hi >= 0.5);
            output.extend_from_slice(&probability.lo.to_le_bytes());
            output.extend_from_slice(&probability.hi.to_le_bytes());
            for score in new_scores {
                output.extend_from_slice(&score.to_le_bytes());
            }
            output.push(u8::from(changed));
        }
    }
    assert_eq!(r.at, data.len());
    fs::write(&args[2], output).expect("write output");
    println!("{{\"worlds\":{worlds},\"states\":{total_rows},\"physical_keys\":{total_keys},\"interval_dot_products_terms\":{work},\"swapped_score_rows\":{swapped},\"ambiguous_rows_kept\":{ambiguous},\"maximum_probability_interval_width\":{maximum_width}}}");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn preserves_continuation_words_and_terminal_multiset() {
        let scores = [0.0, 0.125, -0.0, 0.25, 0.75, -0.75];
        let (new, changed) = permute(scores, Interval { lo: 0.7, hi: 0.8 });
        assert!(changed);
        for i in 0..4 {
            assert_eq!(scores[i].to_bits(), new[i].to_bits());
        }
        assert_eq!(new[4].to_bits(), scores[5].to_bits());
        assert_eq!(new[5].to_bits(), scores[4].to_bits());
    }

    #[test]
    fn ambiguity_and_terminal_ties_keep_original_words() {
        let scores = [0.0, 0.1, 0.2, 0.3, 0.4, -0.4];
        let (new, changed) = permute(scores, Interval { lo: 0.49, hi: 0.51 });
        assert!(!changed);
        assert_eq!(new, scores);
        let signed = [0.0, 0.1, 0.2, 0.3, -0.0, 0.0];
        let (same, changed) = permute(signed, Interval { lo: 0.8, hi: 0.9 });
        assert!(!changed);
        assert_eq!(same[4].to_bits(), signed[4].to_bits());
        assert_eq!(same[5].to_bits(), signed[5].to_bits());
    }

    #[test]
    fn forecast_conditions_only_on_completed_observations() {
        let prior = [Interval::point(0.5), Interval::point(0.5)];
        let identity = vec![
            Interval::point(1.0),
            Interval::point(0.0),
            Interval::point(0.0),
            Interval::point(1.0),
        ];
        let tables = vec![identity; 6];
        let observation = [
            [Interval::point(0.75), Interval::point(0.25)],
            [Interval::point(0.25), Interval::point(0.75)],
        ];
        let emissions = vec![observation; 6];
        let mut work = 0;
        let none = forecast(
            &prior,
            &tables,
            &emissions,
            &[false, true],
            &[None; 6],
            &mut work,
        );
        assert!(none.lo <= 0.5 && none.hi >= 0.5);
        let known = forecast(
            &prior,
            &tables,
            &emissions,
            &[false, true],
            &[None, Some(1), None, None, None, None],
            &mut work,
        );
        assert!(known.lo <= 0.75 && known.hi >= 0.75 && known.lo > 0.5);
    }
}
