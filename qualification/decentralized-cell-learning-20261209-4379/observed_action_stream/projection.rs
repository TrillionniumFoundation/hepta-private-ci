//! Standalone shadow test. The immutable input is a vetted fixture catalog.
//! No production grant, signed owner, IPS conversion, tool or reward path.
#![forbid(unsafe_code)]
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Proposal {
    episode: &'static str,
    state: &'static str,
    decision: &'static str,
    output: &'static str,
    selected: u8,
    support: u8,
    committed_pre_action: u64,
    observed: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Behavior {
    Unknown,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct PublicLabel {
    origin: Proposal,
    revision: u8,
    after: u64,
    choice: u8,
    checks: [bool; 2],
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Rule {
    ImitateFirst,
    VerifiedFirst,
    WithRepair,
    LastProbe,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct FixedRow {
    claim: Proposal,
    probes: &'static [PublicLabel],
}

// Generated before compilation from the exact eight sealed fit identities.
// Public outcomes here come from shadow replay, never a signed task result.
include!("observations.inc");

const RULES: [Rule; 4] = [
    Rule::ImitateFirst,
    Rule::VerifiedFirst,
    Rule::WithRepair,
    Rule::LastProbe,
];
mod projection {
    use super::*;
    type Id = &'static str;
    #[derive(Clone, Debug, PartialEq, Eq)]
    pub(super) struct State {
        rule: Rule,
        rows: BTreeMap<Id, u8>,
        removed: BTreeSet<Id>,
    }

    impl State {
        pub(super) fn new(rule: Rule) -> Self {
            Self {
                rule,
                rows: BTreeMap::new(),
                removed: BTreeSet::new(),
            }
        }
        pub(super) fn admit(
            &mut self,
            p: Proposal,
            probes: &[PublicLabel],
        ) -> Result<Behavior, &'static str> {
            let canonical = FIXED
                .iter()
                .find(|x| x.claim.decision == p.decision)
                .ok_or("unknown source")?;
            if p.committed_pre_action >= p.observed
                || p.selected >= 4
                || p.support != 15
                || p != canonical.claim
            {
                return Err("proposal");
            }
            let id = p.decision;
            if self.removed.contains(id) {
                return Err("withdrawn");
            }
            let choice = if self.rule == Rule::ImitateFirst {
                if !probes.is_empty() {
                    return Err("unexpected feedback");
                }
                p.selected
            } else {
                let cap = match self.rule {
                    Rule::VerifiedFirst => 1,
                    Rule::WithRepair => 2,
                    Rule::LastProbe => 3,
                    _ => unreachable!(),
                };
                if probes.len() > cap || probes.is_empty() || !canonical.probes.starts_with(probes)
                {
                    return Err("probe history");
                }
                let mut seen = 0u8;
                let mut previous = p.observed;
                for (j, s) in probes.iter().enumerate() {
                    if s.origin != p
                        || s.after <= previous
                        || s.revision as usize != j + 1
                        || s.choice >= 4
                        || (j == 0 && s.choice != p.selected)
                        || seen & (1 << s.choice) != 0
                        || (j + 1 < probes.len() && s.checks == [true, true])
                    {
                        return Err("order");
                    }
                    previous = s.after;
                    seen |= 1 << s.choice;
                }
                let last = probes.last().ok_or("empty")?;
                if last.checks != [true, true] {
                    return Err("unverified");
                }
                last.choice
            };
            if self.rows.get(id).is_some_and(|x| *x != choice) {
                return Err("conflicting event");
            }
            self.rows.insert(id, choice);
            Ok(Behavior::Unknown)
        }

        pub(super) fn merge(&mut self, other: &Self) -> Result<(), &'static str> {
            if self.rule != other.rule {
                return Err("profile");
            }
            for (&id, x) in &other.rows {
                if self.rows.get(id).is_some_and(|v| v != x) {
                    return Err("conflict");
                }
            }
            self.rows.extend(other.rows.clone());
            self.removed.extend(&other.removed);
            self.rows.retain(|k, _| !self.removed.contains(k));
            Ok(())
        }
        pub(super) fn withdraw(&mut self, id: Id) -> Result<(), &'static str> {
            if !FIXED.iter().any(|r| r.claim.decision == id) {
                return Err("unknown source");
            }
            self.removed.insert(id);
            self.rows.remove(id);
            Ok(())
        }
        pub(super) fn counts(&self) -> BTreeMap<Id, u32> {
            let mut map = BTreeMap::new();
            for (i, r) in FIXED.iter().enumerate() {
                if let Some(&a) = self.rows.get(r.claim.decision) {
                    for &key in ATOMS[4 * i + a as usize] {
                        *map.entry(key).or_default() += 1;
                    }
                }
            }
            map
        }
        pub(super) fn len(&self) -> usize {
            self.rows.len()
        }
    }
}
use projection::State;

fn row(rule: Rule, i: usize) -> State {
    let r = FIXED[i];
    let n = match rule {
        Rule::ImitateFirst => 0,
        Rule::VerifiedFirst => 1,
        Rule::WithRepair => 2,
        Rule::LastProbe => 3,
    }
    .min(r.probes.len());
    let mut s = State::new(rule);
    let result = s.admit(r.claim, &r.probes[..n]);
    if n == 0 || r.probes[n - 1].checks == [true, true] {
        assert_eq!(result, Ok(Behavior::Unknown));
    } else {
        assert_eq!(result, Err("unverified"));
        assert_eq!(s.len(), 0);
    }
    s
}

#[test]
fn exact_four_profiles_agree_with_independent_projection() {
    for (j, rule) in RULES.into_iter().enumerate() {
        let mut state = State::new(rule);
        for i in 0..8 {
            state.merge(&row(rule, i)).unwrap();
        }
        assert_eq!(state.len(), [8, 4, 7, 8][j]);
        assert_eq!(state.counts(), EXPECTED[j].iter().copied().collect());
    }
}
#[test]
fn all_three_peer_placements_duplicate_delivery_and_late_revocations() {
    let rule = Rule::LastProbe;
    let inputs: Vec<_> = (0..8).map(|i| row(rule, i)).collect();
    let mut target = State::new(rule);
    for x in &inputs {
        target.merge(x).unwrap();
    }
    for placement in 0..3usize.pow(8) {
        let mut ix = placement;
        let mut peers = [State::new(rule), State::new(rule), State::new(rule)];
        for x in &inputs {
            let p = &mut peers[ix % 3];
            ix /= 3;
            p.merge(x).unwrap();
            p.merge(x).unwrap();
        }
        for order in [
            [0, 1, 2],
            [1, 2, 0],
            [2, 0, 1],
            [2, 1, 0],
            [0, 2, 1],
            [1, 0, 2],
        ] {
            let mut combined = State::new(rule);
            for i in order {
                combined.merge(&peers[i]).unwrap();
            }
            assert_eq!(combined, target);
        }
    }
    for erase in 0..256 {
        let mut withdrawn = State::new(rule);
        let mut rebuilt = State::new(rule);
        for (i, r) in FIXED.iter().enumerate() {
            if erase & (1 << i) != 0 {
                withdrawn.withdraw(r.claim.decision).unwrap();
                withdrawn.withdraw(r.claim.decision).unwrap();
                assert_eq!(withdrawn.admit(r.claim, r.probes), Err("withdrawn"));
            } else {
                rebuilt.merge(&inputs[i]).unwrap();
            }
        }
        let mut combined = target.clone();
        combined.merge(&withdrawn).unwrap();
        withdrawn.merge(&target).unwrap();
        withdrawn.merge(&target).unwrap();
        assert_eq!(withdrawn, combined);
        assert_eq!(withdrawn.counts(), rebuilt.counts());
        assert_eq!(withdrawn.len(), rebuilt.len());
    }
}
#[test]
fn source_counterparts_profile_and_pending_outcome_fail_closed() {
    let mut s = State::new(Rule::LastProbe);
    let r = FIXED[0];
    let alt = FIXED[1];
    for p in [
        Proposal {
            selected: 4,
            ..r.claim
        },
        Proposal {
            support: 7,
            ..r.claim
        },
        Proposal {
            output: alt.claim.output,
            ..r.claim
        },
        Proposal {
            state: alt.claim.state,
            ..r.claim
        },
        Proposal {
            episode: alt.claim.episode,
            ..r.claim
        },
        Proposal {
            observed: 0,
            ..r.claim
        },
    ] {
        assert!(s.admit(p, r.probes).is_err());
    }
    assert!(s.admit(r.claim, alt.probes).is_err());
    assert!(s.admit(r.claim, &[]).is_err());
    assert!(s.merge(&row(Rule::ImitateFirst, 0)).is_err());
    let mut chain = FIXED[2].probes.to_vec();
    chain.swap(0, 1);
    assert!(s.admit(FIXED[2].claim, &chain).is_err());
    assert_eq!(s, State::new(Rule::LastProbe));
}
