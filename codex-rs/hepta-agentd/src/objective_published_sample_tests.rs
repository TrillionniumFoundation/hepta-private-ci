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
    pub(super) replica: Option<Replica>,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Replica {
    Local(FixedQ32),
    External,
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
        assert!(matches!(stage, "B" | "B2" | "C"));
        if let Some((b, c)) = self.local {
            assert_ne!(stage, "B2");
            return value(if stage == "B" { b } else { c });
        }
        account(stage);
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

    // Cover every A/B1/B2 triple. These cases never use external labels.
    pub(super) fn pairs() -> [Self; 8] {
        std::array::from_fn(|i| Self {
            ticket: Digest32::of_bytes(&[0xb2, i as u8]),
            a: i & 4 != 0,
            local: Some((i & 2 != 0, i & 4 == 0)),
            replica: Some(Replica::Local(value(i & 1 != 0))),
        })
    }

    pub(super) fn inputs() -> Vec<Self> {
        let replica = match std::env::var("HEPTA_PUBLISHED_TEST_PAIR") {
            Ok(flag) if flag == "1" => Some(Replica::External),
            Err(std::env::VarError::NotPresent) => None,
            _ => panic!("invalid sample pair option"),
        };
        match std::env::var("HEPTA_PUBLISHED_TEST_SAMPLE") {
            Ok(s) => {
                let (ticket, a) = s.split_once(' ').unwrap();
                let ticket: Digest32 = ticket.parse().unwrap();
                assert!(!ticket.is_zero() && matches!(a, "0" | "1"));
                vec![Self {
                    ticket,
                    a: a == "1",
                    local: None,
                    replica,
                }]
            }
            Err(std::env::VarError::NotPresent) if replica.is_none() => [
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
                replica: None,
            })
            .collect(),
            Err(_) => panic!("invalid or missing sample"),
        }
    }
}

// Optional process accounting for a single externally driven sample and its reader.
// Fields 14..17 are user and system ticks for the process and waited-for children.
pub(super) fn account(stage: &str) {
    if !cfg!(target_os = "linux") || std::env::var_os("HEPTA_PUBLISHED_TEST_TICKS").is_none() {
        return;
    }
    let line = std::fs::read_to_string("/proc/self/stat").expect("test process accounting");
    let mut data = line
        .rsplit_once(") ")
        .unwrap()
        .1
        .split_ascii_whitespace()
        .skip(11);
    let ticks: [u64; 4] = std::array::from_fn(|_| data.next().unwrap().parse().unwrap());
    let [u, s, child_u, child_s] = ticks;
    println!("ACCOUNT {stage} {u} {s} {child_u} {child_s}");
}
