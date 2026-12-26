#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct FixedQ32(i64);
impl FixedQ32 {
    pub const fn raw(self) -> i64 {
        self.0
    }
}
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct ProbabilityQ32(u64);
impl ProbabilityQ32 {
    pub const fn raw(self) -> u64 {
        self.0
    }
}
pub struct CandidateUnionEntryV1 {
    weighted_score: FixedQ32,
    maximum_ood: ProbabilityQ32,
}
pub struct RetrievalPolicyV1 {
    minimum_total_score: FixedQ32,
    maximum_ood: ProbabilityQ32,
}

pub(crate) fn score_admitted_entries<'a>(
    entries: &'a [CandidateUnionEntryV1],
    policy: &RetrievalPolicyV1,
) -> Vec<&'a CandidateUnionEntryV1> {
    entries
        .iter()
        .filter(|entry| entry.weighted_score >= policy.minimum_total_score)
        .collect()
}

pub(crate) fn risk_admitted_entries<'a>(
    entries: &[&'a CandidateUnionEntryV1],
    policy: &RetrievalPolicyV1,
) -> Vec<&'a CandidateUnionEntryV1> {
    entries
        .iter()
        .copied()
        .filter(|entry| entry.maximum_ood <= policy.maximum_ood)
        .collect()
}
fn main() {
    use std::io::BufRead;
    use std::io::Write;
    use std::io::{self};
    let input = io::stdin();
    let mut output = io::BufWriter::new(io::stdout().lock());
    for line in input.lock().lines() {
        let words = line
            .unwrap()
            .split_whitespace()
            .map(|word| word.parse::<u64>().unwrap())
            .collect::<Vec<_>>();
        assert_eq!(words[0], 1);
        assert!(words[1] <= 512);
        assert_eq!(words.len(), 4 + words[1] as usize * 2);
        let policy = RetrievalPolicyV1 {
            minimum_total_score: FixedQ32(words[2] as i64),
            maximum_ood: ProbabilityQ32(words[3]),
        };
        let entries = words[4..]
            .chunks_exact(2)
            .map(|row| CandidateUnionEntryV1 {
                weighted_score: FixedQ32(row[0] as i64),
                maximum_ood: ProbabilityQ32(row[1]),
            })
            .collect::<Vec<_>>();
        let score = score_admitted_entries(&entries, &policy);
        let risk = risk_admitted_entries(&score, &policy);
        write!(output, "1 {} {} {}", entries.len(), score.len(), risk.len()).unwrap();
        for entry in &entries {
            let first = score.iter().any(|value| std::ptr::eq(*value, entry));
            let second = risk.iter().any(|value| std::ptr::eq(*value, entry));
            write!(output, " {}", u64::from(first) + 2 * u64::from(second)).unwrap();
        }
        writeln!(output).unwrap();
    }
}
