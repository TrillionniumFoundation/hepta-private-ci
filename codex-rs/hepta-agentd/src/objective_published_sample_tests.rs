//! Test-only handshake. B and C each emit their frozen forecast before
//! accepting a single outcome. The caller owns the task stream.
use super::Case;
use super::Digest32;
use codex_hepta_types::FixedQ32;
use std::io::BufRead;
use std::io::Read;
use std::io::Write;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) struct Sample {
    pub(super) ticket: Digest32,
    a: bool,
    local: Option<(bool, bool)>,
}

pub(super) fn value(one: bool) -> FixedQ32 {
    if one { FixedQ32::ONE } else { FixedQ32::ZERO }
}

impl Case {
    pub(super) fn training_value(self) -> FixedQ32 {
        match self {
            Self::Sample(data) => value(data.a),
            _ => FixedQ32::ONE,
        }
    }
}

impl Sample {
    pub(super) fn outcome(
        self,
        stage: &str,
        run: &str,
        key: Digest32,
        pred: u64,
        parent: u64,
        kept: bool,
    ) -> FixedQ32 {
        assert!(matches!(stage, "B" | "C"));
        if let Some((b, c)) = self.local {
            return value(if stage == "B" { b } else { c });
        }
        let ticket = self.ticket;
        println!("SAMPLE {ticket} {stage} {run} {key} {pred} {parent} {kept}");
        std::io::stdout().flush().unwrap();
        let mut line = String::new();
        std::io::stdin()
            .lock()
            .take(320)
            .read_line(&mut line)
            .unwrap();
        let prefix = format!("VALUE {ticket} {stage} {key} ");
        match line.strip_prefix(&prefix) {
            Some("0\n") => FixedQ32::ZERO,
            Some("1\n") => FixedQ32::ONE,
            _ => panic!("unbound observation"),
        }
    }

    pub(super) fn inputs() -> Vec<Self> {
        match std::env::var("HEPTA_PUBLISHED_TEST_SAMPLE") {
            Ok(s) => {
                let (ticket, a) = s.split_once(' ').unwrap();
                let ticket: Digest32 = ticket.parse().unwrap();
                assert!(!ticket.is_zero() && matches!(a, "0" | "1"));
                vec![Self {
                    ticket,
                    a: a == "1",
                    local: None,
                }]
            }
            Err(std::env::VarError::NotPresent) => [
                (false, false, false),
                (false, true, true),
                (true, true, false),
                (true, false, true),
            ]
            .into_iter()
            .enumerate()
            .map(|(i, (a, b, c))| Self {
                ticket: Digest32::of_bytes(&[i as u8]),
                a,
                local: Some((b, c)),
            })
            .collect(),
            Err(_) => panic!("invalid sample"),
        }
    }
}
