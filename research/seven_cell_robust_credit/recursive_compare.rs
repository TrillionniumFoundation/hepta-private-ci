//! Read a sequence of independent valid scalar paths. Exercise the actual workspace crate.
#![forbid(unsafe_code)]
use codex_hepta_ndu::{
    RecursiveUtilityError, RecursiveUtilityPath, UtilityEvent, evaluate_recursive_utility,
};
use codex_hepta_types::{AuthorityPosture, Digest32, FixedQ32};
use std::io::{self, BufRead, Write};

fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    let context = Digest32::of_bytes(b"seven-recursive-fixed-comparison");
    let mut count = 0;
    for line in io::stdin().lock().lines() {
        let data = line?;
        let mut inputs = data.split_whitespace().map(|s| s.parse::<i64>().unwrap());
        let mut next = || FixedQ32::from_raw(inputs.next().unwrap());
        let terminal = next();
        let lower = next();
        let upper = next();
        let mut events = Vec::new();
        while let Some(raw) = inputs.next() {
            let sequence = 1 + events.len() as u64;
            events.push(UtilityEvent {
                sequence,
                event_digest: Digest32::of_bytes(&sequence.to_be_bytes()),
                preference_digest: context,
                instant: FixedQ32::from_raw(raw),
                discount: FixedQ32::from_raw(inputs.next().unwrap()),
            });
        }
        let path = RecursiveUtilityPath {
            objective_digest: Digest32::of_bytes(b"objective"),
            episode_digest: Digest32::of_bytes(b"episode"),
            coefficient_digest: Digest32::of_bytes(b"coefficients"),
            units_digest: Digest32::of_bytes(b"units"),
            terminal_outcome_digest: Digest32::of_bytes(b"terminal"),
            terminal,
            lower,
            upper,
            events,
        };
        let result = evaluate_recursive_utility(&path).unwrap();
        assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
        assert!(!result.evidence_digest.is_zero());
        if count == 0 {
            let mut test = path.clone();
            test.events[0].sequence = 0;
            assert_eq!(
                evaluate_recursive_utility(&test),
                Err(RecursiveUtilityError::Sequence)
            );
            test = path.clone();
            test.events[0].discount = FixedQ32::from_raw(-1);
            assert_eq!(
                evaluate_recursive_utility(&test),
                Err(RecursiveUtilityError::InvalidDiscount)
            );
            test = path.clone();
            test.events = vec![path.events[0].clone(); 513];
            assert_eq!(
                evaluate_recursive_utility(&test),
                Err(RecursiveUtilityError::Horizon)
            );
        }
        if count % 113 == 0 {
            assert_eq!(evaluate_recursive_utility(&path).unwrap(), result);
        }
        write!(out, "{}", result.projection_count)?;
        for v in result.values {
            write!(out, " {}", v.raw())?;
        }
        writeln!(out)?;
        count += 1;
    }
    assert!(count > 0);
    out.flush()
}
