// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Three predeclared public qualification controls. DRAFT: not yet compiled or executed.
#[path = "bundle.rs"]
mod bundle;
use bundle::prepare;
use bundle::Arm;
use bundle::Attempt;
use bundle::Failure;
use bundle::FixtureMode;
use bundle::Input;
use bundle::Phase;
use bundle::Plan;
use bundle::Reason;
use bundle::Replacement;
use bundle::Work;
use bundle::NEG_ONE;
use bundle::ONE;
use bundle::SEVEN;

const PARENT: [u64; 3] = [NEG_ONE, NEG_ONE, SEVEN];
const PROTECTED: [bool; 3] = [false, false, true];
const A: [Replacement; 1] = [Replacement {
    index: 0,
    before: NEG_ONE,
    after: ONE,
}];
const B: [Replacement; 1] = [Replacement {
    index: 1,
    before: NEG_ONE,
    after: ONE,
}];
type TestResult = Result<(), String>;
fn need(ok: bool, why: &str) -> TestResult {
    if ok {
        Ok(())
    } else {
        Err(why.to_owned())
    }
}
fn input<'a>(observed: &'a [u64], a: &'a [Replacement], b: &'a [Replacement]) -> Input<'a> {
    Input {
        expected_parent: &PARENT,
        observed_parent: observed,
        protected: &PROTECTED,
        a,
        b,
    }
}
fn work(limit: u64) -> Result<Work, String> {
    Work::new(limit).map_err(|e| format!("{e:?}"))
}
fn attempt(w: &mut Work) -> Result<Attempt, String> {
    let plan = prepare(input(&PARENT, &A, &B), w).map_err(|f| format!("{f:?}"))?;
    println!(
        "RETAINED C3_prepared prefix={:?} work={:?}",
        plan.prefix(),
        w.counts()
    );
    Attempt::new(plan, w).map_err(|f| format!("{f:?}"))
}
fn rejection(result: Result<Plan, Failure>, reason: Reason) -> Result<Failure, String> {
    match result {
        Ok(plan) => {
            println!(
                "RETAINED unexpected_plan expected={reason:?} prefix={:?}",
                plan.prefix()
            );
            Err(format!("expected refusal {reason:?}, got a plan"))
        }
        Err(f) => {
            println!("RETAINED prepare_return expected={reason:?} failure={f:?}");
            if f.reason == reason {
                Ok(f)
            } else {
                Err(format!("expected {reason:?}, got {f:?}"))
            }
        }
    }
}
fn print_attempt(label: &str, a: &Attempt) {
    println!(
        "RETAINED {label} phase={:?} reason={:?} prefix={:?}",
        a.phase(),
        a.reason(),
        a.prefix()
    );
}
fn complementarity() -> TestResult {
    let mut w = work(100_000)?;
    let plan = prepare(input(&PARENT, &A, &B), &mut w).map_err(|f| format!("{f:?}"))?;
    println!(
        "RETAINED C1_prepared prefix={:?} work={:?}",
        plan.prefix(),
        w.counts()
    );
    need(
        plan.prefix().branches_completed == 4,
        "four images must exist before scoring",
    )?;
    need(plan.case(Arm::Keep) == PARENT, "KEEP changed")?;
    need(
        plan.case(Arm::A) == [ONE, NEG_ONE, SEVEN],
        "A is not a parent-relative copy",
    )?;
    need(
        plan.case(Arm::B) == [NEG_ONE, ONE, SEVEN],
        "B contains A or changed protected word",
    )?;
    need(plan.case(Arm::AB) == [ONE, ONE, SEVEN], "AB union differs")?;
    let mut a = Attempt::new(plan, &mut w).map_err(|f| format!("{f:?}"))?;
    let result = a.run_public_fixture(FixtureMode::Normal, &mut w);
    println!("RETURNED C1 result={result:?} work={:?}", w.counts());
    print_attempt("C1", &a);
    result.map_err(|e| format!("normal qualification: {e:?}"))?;
    need(
        a.phase() == Phase::AcceptedRestored && a.sandbox_is_parent(),
        "success must also compensate",
    )?;
    let e = &a.prefix().evaluations;
    need(e.len() == 4, "no branch may be pruned by a singleton score")?;
    // Independent analytic table on x=1,2: three zero functions and the identity.
    need(
        e[0].outputs == [0, 0]
            && e[1].outputs == [0, 0]
            && e[2].outputs == [0, 0]
            && e[3].outputs == [1, 2],
        "independent output oracle",
    )?;
    need(
        e.iter().map(|x| x.loss_sum).collect::<Vec<_>>() == [5, 5, 5, 0],
        "independent loss oracle",
    )?;
    // J=-loss_sum/2; I_AB=(5+5-0-5)/2 = 5/2.
    need(
        e[1].loss_sum + e[2].loss_sum - e[3].loss_sum - e[0].loss_sum == 5,
        "interaction numerator",
    )?;
    need(
        a.retained_case(Arm::A) == [ONE, NEG_ONE, SEVEN],
        "neutral A evidence was discarded",
    )?;
    let before = w.counts();
    let replay = a.run_public_fixture(FixtureMode::Normal, &mut w);
    println!(
        "RETURNED C1_replay result={replay:?} before={before:?} after={:?}",
        w.counts()
    );
    print_attempt("C1_replay", &a);
    need(replay == Err(Reason::NoReplay), "completed replay")?;
    need(w.counts() == before, "replay must not execute work")?;
    Ok(())
}
fn input_gates() -> TestResult {
    let changed_parent = [ONE, NEG_ONE, SEVEN];
    let protected_edit = [Replacement {
        index: 2,
        before: SEVEN,
        after: ONE,
    }];
    let overlap = [Replacement {
        index: 0,
        before: NEG_ONE,
        after: ONE,
    }];
    let inf = [Replacement {
        index: 0,
        before: NEG_ONE,
        after: 0x7ff0_0000_0000_0000,
    }];
    let wrong_before = [Replacement {
        index: 0,
        before: ONE,
        after: ONE,
    }];
    let cases = [
        (input(&changed_parent, &A, &B), Reason::ParentMismatch),
        (input(&PARENT, &protected_edit, &B), Reason::Protection),
        (input(&PARENT, &A, &overlap), Reason::Overlap),
        (input(&PARENT, &inf, &B), Reason::NonFinite),
        (input(&PARENT, &wrong_before, &B), Reason::ParentWord),
    ];
    for (i, (data, reason)) in cases.into_iter().enumerate() {
        let mut w = work(100_000)?;
        let f = rejection(prepare(data, &mut w), reason)?;
        println!("RETAINED C2_{i} {f:?}");
        need(
            f.prefix.branches_completed == 0 && f.prefix.evaluations.is_empty(),
            "rejected inputs evaluated",
        )?;
    }
    // Budget 20 is a fixed symbolic prefix: parent check/copy plus complete KEEP.
    let mut w = work(20)?;
    let f = rejection(prepare(input(&PARENT, &A, &B), &mut w), Reason::Budget)?;
    println!("RETAINED C2_budget {f:?}");
    need(
        f.prefix.branches_completed == 1 && f.prefix.retained_cases[0] == PARENT,
        "completed KEEP prefix must survive failed plan construction",
    )?;
    need(
        f.prefix.retained_cases[1].is_empty() && f.prefix.evaluations.is_empty(),
        "no false A completion or evaluation",
    )?;
    need(
        w.counts().attempted == 21 && w.counts().completed == 20,
        "budget prefix census",
    )?;
    Ok(())
}
fn compensation_and_unknown() -> TestResult {
    for (mode, phase, reason, evaluations) in [
        (
            FixtureMode::RejectFinal,
            Phase::RejectedRestored,
            Reason::FinalRejected,
            4,
        ),
        (
            FixtureMode::FailAfterA,
            Phase::FailedRestored,
            Reason::InjectedFailure,
            2,
        ),
    ] {
        let mut w = work(100_000)?;
        let mut a = attempt(&mut w)?;
        let result = a.run_public_fixture(mode, &mut w);
        println!(
            "RETURNED C3_known_failure mode={mode:?} result={result:?} work={:?}",
            w.counts()
        );
        print_attempt("C3_known_failure", &a);
        need(result == Err(reason), "declared failure path")?;
        need(
            a.phase() == phase && a.sandbox_is_parent() && a.prefix().cleanup_complete,
            "known failure must restore the entire original parent",
        )?;
        need(
            a.prefix().evaluations.len() == evaluations,
            "evaluated prefix lost",
        )?;
        need(
            a.retained_case(Arm::A) == [ONE, NEG_ONE, SEVEN],
            "failed bundle discarded A hypothesis",
        )?;
        let before = w.counts();
        let replay = a.run_public_fixture(FixtureMode::Normal, &mut w);
        println!(
            "RETURNED C3_failure_replay result={replay:?} before={before:?} after={:?}",
            w.counts()
        );
        print_attempt("C3_failure_replay", &a);
        need(replay == Err(Reason::NoReplay), "failure replay")?;
        need(w.counts() == before, "failure replay did work")?;
    }
    let mut w = work(100_000)?;
    let mut unknown = attempt(&mut w)?;
    let result = unknown.run_public_fixture(FixtureMode::UnknownAfterA, &mut w);
    println!(
        "RETURNED C3_unknown result={result:?} work={:?}",
        w.counts()
    );
    print_attempt("C3_unknown", &unknown);
    need(result == Err(Reason::Unknown), "unknown fixture")?;
    need(
        unknown.reconcile() == (Phase::Unknown, Some(Reason::Unknown), false),
        "unknown may not be promoted to restoration",
    )?;
    need(
        !unknown.sandbox_is_parent() && !unknown.prefix().cleanup_started,
        "fixture must actually leave the isolated A image",
    )?;
    let before = w.counts();
    let replay = unknown.run_public_fixture(FixtureMode::Normal, &mut w);
    println!(
        "RETURNED C3_unknown_replay result={replay:?} before={before:?} after={:?}",
        w.counts()
    );
    print_attempt("C3_unknown_replay", &unknown);
    need(replay == Err(Reason::NoReplay), "unknown replay")?;
    need(w.counts() == before, "unknown replay did work")?;
    // 57 preparation + 2*17 evaluation work = 91; next write must refuse.
    let mut w = work(91)?;
    let mut a = attempt(&mut w)?;
    let result = a.run_public_fixture(FixtureMode::Normal, &mut w);
    println!("RETURNED C3_budget result={result:?} work={:?}", w.counts());
    print_attempt("C3_budget", &a);
    need(result == Err(Reason::Budget), "fixed mid-trial budget")?;
    need(
        a.phase() == Phase::FailedRestored
            && a.prefix().evaluations.len() == 2
            && a.sandbox_is_parent(),
        "budget failure prefix/whole compensation",
    )?;
    need(
        w.counts().attempted == 92
            && w.counts().completed == 91
            && w.counts().cleanup_writes == 3
            && w.counts().cleanup_reads == 3,
        "cleanup must not use or refund exhausted computation budget",
    )?;
    Ok(())
}
fn main() {
    if std::env::args_os().len() != 1 {
        eprintln!("No arguments accepted; this binary contains only the fixed public controls.");
        std::process::exit(2);
    }
    let controls: [(&str, fn() -> TestResult); 3] = [
        ("complementarity_and_retention", complementarity),
        ("frozen_input_and_budget_gates", input_gates),
        ("compensation_and_unknown", compensation_and_unknown),
    ];
    let mut failed = 0;
    for (name, control) in controls {
        match control() {
            Ok(()) => println!("CONTROL {name} PASS"),
            Err(error) => {
                eprintln!("CONTROL {name} FAIL {error}");
                failed += 1;
            }
        }
    }
    println!("SUMMARY controls=3 failed={failed} production_adoption=false private_models=0");
    if failed != 0 {
        std::process::exit(1);
    }
}
