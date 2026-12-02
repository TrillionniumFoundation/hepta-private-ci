// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Research-only bounded byte planner and a closed public-fixture verifier.
//! No Runtime registration, session authority, external proof, filesystem or model loader.

pub(crate) const NEG_ONE: u64 = 0xbff0_0000_0000_0000;
pub(crate) const ONE: u64 = 0x3ff0_0000_0000_0000;
pub(crate) const SEVEN: u64 = 0x401c_0000_0000_0000;
const MAX_WORDS: usize = 1024;
const MAX_PATCH: usize = 128;
const MAX_WORK: u64 = 100_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Reason {
    Bounds,
    ParentMismatch,
    Protection,
    ParentWord,
    Overlap,
    NonFinite,
    Budget,
    CounterOverflow,
    Allocation,
    FixtureMismatch,
    ArithmeticOverflow,
    NoReplay,
    InjectedFailure,
    FinalRejected,
    Unknown,
    Invariant,
}
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(crate) struct Counts {
    pub attempted: u64,
    pub completed: u64,
    pub reads: u64,
    pub writes: u64,
    pub arithmetic: u64,
    pub evaluation_attempts: u64,
    pub evaluation_completed: u64,
    pub cleanup_writes: u64,
    pub cleanup_reads: u64,
}
pub(crate) struct Work {
    limit: u64,
    counts: Counts,
}
fn bump(x: &mut u64) -> Result<(), Reason> {
    *x = x.checked_add(1).ok_or(Reason::CounterOverflow)?;
    Ok(())
}
impl Work {
    pub fn new(limit: u64) -> Result<Self, Reason> {
        if limit > MAX_WORK {
            return Err(Reason::Bounds);
        }
        Ok(Self {
            limit,
            counts: Counts::default(),
        })
    }
    pub fn counts(&self) -> Counts {
        self.counts
    }
    fn take(&mut self) -> Result<(), Reason> {
        bump(&mut self.counts.attempted)?;
        if self.counts.completed >= self.limit {
            return Err(Reason::Budget);
        }
        bump(&mut self.counts.completed)
    }
    fn read(&mut self) -> Result<(), Reason> {
        self.take()?;
        bump(&mut self.counts.reads)
    }
    fn write(&mut self) -> Result<(), Reason> {
        self.take()?;
        bump(&mut self.counts.writes)
    }
    fn arithmetic(&mut self) -> Result<(), Reason> {
        self.take()?;
        bump(&mut self.counts.arithmetic)
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct Replacement {
    pub index: usize,
    pub before: u64,
    pub after: u64,
}
/// The envelope must authenticate this entire frozen input; matching bytes is not user authority.
pub(crate) struct Input<'a> {
    pub expected_parent: &'a [u64],
    pub observed_parent: &'a [u64],
    pub protected: &'a [bool],
    pub a: &'a [Replacement],
    pub b: &'a [Replacement],
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Arm {
    Keep,
    A,
    B,
    AB,
}
const ARMS: [Arm; 4] = [Arm::Keep, Arm::A, Arm::B, Arm::AB];
fn arm_index(a: Arm) -> usize {
    match a {
        Arm::Keep => 0,
        Arm::A => 1,
        Arm::B => 2,
        Arm::AB => 3,
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct Evaluation {
    pub arm: Arm,
    pub outputs: [i128; 2],
    pub loss_sum: i128,
}
#[derive(Clone, Debug, Default)]
pub(crate) struct Prefix {
    pub stage: &'static str,
    pub parent_verified: usize,
    pub edits_verified: usize,
    pub branches_completed: usize,
    pub current_branch_writes: usize,
    pub retained_cases: [Vec<u64>; 4],
    pub evaluations: Vec<Evaluation>,
    pub cleanup_started: bool,
    pub cleanup_complete: bool,
    pub counts: Counts,
}
#[derive(Clone, Debug)]
pub(crate) struct Failure {
    pub reason: Reason,
    pub prefix: Prefix,
}
/// Private fields, no deserializer, no model/publication/adoption capability.
pub(crate) struct Plan {
    parent: Vec<u64>,
    protected: Vec<bool>,
    prefix: Prefix,
}
impl Plan {
    pub fn case(&self, arm: Arm) -> &[u64] {
        &self.prefix.retained_cases[arm_index(arm)]
    }
    pub fn prefix(&self) -> &Prefix {
        &self.prefix
    }
}
fn finite(w: u64) -> bool {
    w & 0x7ff0_0000_0000_0000 != 0x7ff0_0000_0000_0000
}
fn copy_words(words: &[u64], work: &mut Work) -> Result<Vec<u64>, Reason> {
    let mut out = Vec::new();
    out.try_reserve_exact(words.len())
        .map_err(|_| Reason::Allocation)?;
    for &w in words {
        work.read()?;
        work.write()?;
        out.push(w);
    }
    Ok(out)
}
pub(crate) fn prepare(input: Input<'_>, work: &mut Work) -> Result<Plan, Failure> {
    let mut prefix = Prefix {
        stage: "input_bounds",
        ..Prefix::default()
    };
    let result = (|| -> Result<Plan, Reason> {
        let n = input.expected_parent.len();
        if n == 0
            || n > MAX_WORDS
            || input.observed_parent.len() != n
            || input.protected.len() != n
            || input.a.is_empty()
            || input.b.is_empty()
            || input.a.len() > MAX_PATCH
            || input.b.len() > MAX_PATCH
        {
            return Err(Reason::Bounds);
        }
        prefix.stage = "whole_parent_words";
        for i in 0..n {
            work.read()?;
            if input.expected_parent[i] != input.observed_parent[i] {
                return Err(Reason::ParentMismatch);
            }
            if !finite(input.observed_parent[i]) {
                return Err(Reason::NonFinite);
            }
            prefix.parent_verified += 1;
        }
        let mut seen = vec![false; n];
        prefix.stage = "absolute_parent_relative_replacements";
        for edit in input.a.iter().chain(input.b) {
            work.read()?;
            if edit.index >= n {
                return Err(Reason::Bounds);
            }
            if input.protected[edit.index] {
                return Err(Reason::Protection);
            }
            if seen[edit.index] {
                return Err(Reason::Overlap);
            }
            if input.expected_parent[edit.index] != edit.before {
                return Err(Reason::ParentWord);
            }
            if !finite(edit.after) {
                return Err(Reason::NonFinite);
            }
            seen[edit.index] = true;
            prefix.edits_verified += 1;
        }
        let parent = copy_words(input.expected_parent, work)?;
        for (i, arm) in ARMS.into_iter().enumerate() {
            prefix.stage = "isolated_branch_materialization";
            prefix.current_branch_writes = 0;
            prefix.retained_cases[i]
                .try_reserve_exact(n)
                .map_err(|_| Reason::Allocation)?;
            for &word in &parent {
                work.read()?;
                work.write()?;
                prefix.retained_cases[i].push(word);
                prefix.current_branch_writes += 1;
            }
            for (enabled, edits) in [
                (matches!(arm, Arm::A | Arm::AB), input.a),
                (matches!(arm, Arm::B | Arm::AB), input.b),
            ] {
                if enabled {
                    for edit in edits {
                        work.write()?;
                        prefix.retained_cases[i][edit.index] = edit.after;
                        prefix.current_branch_writes += 1;
                    }
                }
            }
            for j in 0..n {
                work.read()?;
                if input.protected[j] && prefix.retained_cases[i][j] != parent[j] {
                    return Err(Reason::Protection);
                }
            }
            prefix.branches_completed += 1;
        }
        prefix.stage = "plan_complete_no_quality_or_authority_claim";
        prefix.counts = work.counts();
        Ok(Plan {
            parent,
            protected: input.protected.to_vec(),
            prefix: std::mem::take(&mut prefix),
        })
    })();
    result.map_err(|reason| {
        prefix.counts = work.counts();
        Failure { reason, prefix }
    })
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Phase {
    Ready,
    Running,
    AcceptedRestored,
    RejectedRestored,
    FailedRestored,
    Unknown,
}
/// These fixed failure modes are part of this public qualification, not an external verifier.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum FixtureMode {
    Normal,
    RejectFinal,
    FailAfterA,
    UnknownAfterA,
}
pub(crate) struct Attempt {
    plan: Plan,
    sandbox: Vec<u64>,
    phase: Phase,
    reason: Option<Reason>,
}
impl Attempt {
    pub fn new(mut plan: Plan, work: &mut Work) -> Result<Self, Failure> {
        plan.prefix.stage = "initial_sandbox_copy";
        match copy_words(&plan.parent, work) {
            Ok(sandbox) => {
                plan.prefix.counts = work.counts();
                Ok(Self {
                    plan,
                    sandbox,
                    phase: Phase::Ready,
                    reason: None,
                })
            }
            Err(reason) => {
                plan.prefix.counts = work.counts();
                Err(Failure {
                    reason,
                    prefix: plan.prefix,
                })
            }
        }
    }
    pub fn phase(&self) -> Phase {
        self.phase
    }
    pub fn reason(&self) -> Option<Reason> {
        self.reason
    }
    pub fn prefix(&self) -> &Prefix {
        &self.plan.prefix
    }
    pub fn retained_case(&self, a: Arm) -> &[u64] {
        self.plan.case(a)
    }
    pub fn sandbox_is_parent(&self) -> bool {
        self.sandbox == self.plan.parent
    }
    /// No restart, inverse, model or provider operation is performed.
    pub fn reconcile(&self) -> (Phase, Option<Reason>, bool) {
        (self.phase, self.reason, self.plan.prefix.cleanup_complete)
    }
    pub fn run_public_fixture(&mut self, mode: FixtureMode, work: &mut Work) -> Result<(), Reason> {
        if self.phase != Phase::Ready {
            return Err(Reason::NoReplay);
        }
        self.phase = Phase::Running;
        let result = self.evaluate_fixed(mode, work);
        if result == Err(Reason::Unknown) {
            self.phase = Phase::Unknown;
            self.reason = Some(Reason::Unknown);
            self.plan.prefix.stage = "unknown_no_cleanup_or_retry_claim";
            self.plan.prefix.counts = work.counts();
            return result;
        }
        // Reserved, preallocated complete compensation does not consume the exhausted
        // scientific allowance. Its actual word operations are retained separately.
        self.plan.prefix.cleanup_started = true;
        let mut counter_failed = false;
        for i in 0..self.plan.parent.len() {
            self.sandbox[i] = self.plan.parent[i];
            counter_failed |= bump(&mut work.counts.cleanup_writes).is_err();
        }
        let mut restored = true;
        for i in 0..self.plan.parent.len() {
            counter_failed |= bump(&mut work.counts.cleanup_reads).is_err();
            restored &= self.sandbox[i] == self.plan.parent[i];
        }
        self.plan.prefix.cleanup_complete = restored && !counter_failed;
        self.plan.prefix.counts = work.counts();
        if !restored || counter_failed {
            let reason = if counter_failed {
                Reason::CounterOverflow
            } else {
                Reason::Invariant
            };
            self.phase = Phase::Unknown;
            self.reason = Some(reason);
            return Err(reason);
        }
        match result {
            Ok(()) => {
                self.phase = Phase::AcceptedRestored;
                self.plan.prefix.stage = "fixed_public_fixture_passed_and_restored";
            }
            Err(Reason::FinalRejected) => {
                self.phase = Phase::RejectedRestored;
                self.reason = Some(Reason::FinalRejected);
                self.plan.prefix.stage = "fixed_public_fixture_rejected_and_restored";
            }
            Err(reason) => {
                self.phase = Phase::FailedRestored;
                self.reason = Some(reason);
                self.plan.prefix.stage = "failed_prefix_and_whole_parent_restored";
            }
        }
        result
    }
    fn evaluate_fixed(&mut self, mode: FixtureMode, work: &mut Work) -> Result<(), Reason> {
        if self.plan.parent != [NEG_ONE, NEG_ONE, SEVEN]
            || self.plan.protected != [false, false, true]
        {
            return Err(Reason::FixtureMismatch);
        }
        for (i, arm) in ARMS.into_iter().enumerate() {
            self.plan.prefix.stage = "fixed_public_fixture";
            self.plan.prefix.current_branch_writes = 0;
            for j in 0..self.sandbox.len() {
                work.write()?;
                self.sandbox[j] = self.plan.prefix.retained_cases[i][j];
                self.plan.prefix.current_branch_writes += 1;
            }
            for j in 0..self.sandbox.len() {
                work.read()?;
                if self.plan.protected[j] && self.sandbox[j] != self.plan.parent[j] {
                    return Err(Reason::Protection);
                }
            }
            work.take()?;
            bump(&mut work.counts.evaluation_attempts)?;
            let evaluation = evaluate(&self.sandbox, arm, work)?;
            bump(&mut work.counts.evaluation_completed)?;
            self.plan.prefix.evaluations.push(evaluation);
            self.plan.prefix.counts = work.counts();
            if arm == Arm::A {
                if mode == FixtureMode::FailAfterA {
                    return Err(Reason::InjectedFailure);
                }
                if mode == FixtureMode::UnknownAfterA {
                    return Err(Reason::Unknown);
                }
            }
        }
        // AB is predeclared. No score-dependent branch selection or candidate pruning.
        work.take()?;
        let e = &self.plan.prefix.evaluations;
        if e.len() != 4 || mode == FixtureMode::RejectFinal || e[3].loss_sum >= e[0].loss_sum {
            return Err(Reason::FinalRejected);
        }
        Ok(())
    }
}
fn sign(word: u64) -> Result<i128, Reason> {
    match word {
        ONE => Ok(1),
        NEG_ONE => Ok(-1),
        _ => Err(Reason::FixtureMismatch),
    }
}
fn evaluate(words: &[u64], arm: Arm, work: &mut Work) -> Result<Evaluation, Reason> {
    if words.len() != 3 || words[2] != SEVEN {
        return Err(Reason::FixtureMismatch);
    }
    let (a, b) = (sign(words[0])?, sign(words[1])?);
    let mut outputs = [0_i128; 2];
    let mut loss_sum = 0_i128;
    for (i, x) in [1_i128, 2_i128].into_iter().enumerate() {
        work.arithmetic()?;
        let h = a.checked_mul(x).ok_or(Reason::ArithmeticOverflow)?.max(0);
        work.arithmetic()?;
        let y = b.checked_mul(h).ok_or(Reason::ArithmeticOverflow)?.max(0);
        work.arithmetic()?;
        let error = y.checked_sub(x).ok_or(Reason::ArithmeticOverflow)?;
        work.arithmetic()?;
        let loss = error.checked_mul(error).ok_or(Reason::ArithmeticOverflow)?;
        work.arithmetic()?;
        loss_sum = loss_sum
            .checked_add(loss)
            .ok_or(Reason::ArithmeticOverflow)?;
        outputs[i] = y;
    }
    Ok(Evaluation {
        arm,
        outputs,
        loss_sum,
    })
}
