//! Exactly two public controls. No private data or original checkpoint APIs.
use crate::Compiler;
use crate::Completion;
use crate::Error;
use crate::Evaluation;
use crate::Model;
use crate::Rat;
use crate::State;
use crate::Trace;
use crate::Work;
use crate::reference::Oracle;
use std::fmt::Debug;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::PathBuf;

fn r(n: i128, d: i128) -> Rat {
    Rat::new(n, d).expect("public rational literal")
}
fn model_one() -> Model {
    Model {
        transition: vec![[[r(3, 4), r(1, 4)], [r(1, 4), r(3, 4)]]],
        emission: vec![[[r(3, 4), r(1, 4)], [r(1, 4), r(3, 4)]]],
        delay: vec![1],
        read_fee: vec![r(1, 16)],
        duration: vec![Rat::ONE],
        latency_price: r(1, 32),
        repair_price: r(1, 8),
        failure: r(1, 4),
    }
}
fn model_two() -> Model {
    Model {
        transition: vec![
            [[Rat::ONE, Rat::ZERO], [Rat::ZERO, r(1, 2)]],
            [[Rat::ZERO, Rat::ONE], [Rat::ONE, Rat::ZERO]],
        ],
        emission: vec![
            [[Rat::ONE, Rat::ZERO], [Rat::ZERO, Rat::ONE]],
            [[Rat::ONE, Rat::ZERO], [Rat::ZERO, Rat::ONE]],
        ],
        delay: vec![2, 2],
        read_fee: vec![r(1, 16); 2],
        duration: vec![Rat::ONE; 2],
        latency_price: r(1, 32),
        repair_price: r(1, 8),
        failure: Rat::ZERO,
    }
}
struct Evidence {
    root: PathBuf,
}
impl Evidence {
    fn new(name: &str) -> Self {
        let parent = PathBuf::from(
            std::env::var("HOMOGENEOUS_EVIDENCE_DIR")
                .expect("explicit public-control evidence directory required"),
        );
        assert!(parent.is_absolute() && parent.is_dir());
        let root = parent.join(name);
        fs::create_dir(&root).expect("exclusive control directory; never overwrite/retry");
        let e = Self { root };
        e.write(
            "00_STARTED.txt",
            &"public control started; not a pass receipt",
        );
        e
    }
    fn write(&self, name: &str, value: &impl Debug) {
        assert!(!name.contains('/') && name != "." && name != "..");
        let bytes = format!("{value:#?}\n").into_bytes();
        assert!(bytes.len() <= 2 << 20);
        let mut f = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(self.root.join(name))
            .expect("create-only evidence");
        f.write_all(&bytes).expect("full evidence bytes");
        f.sync_all().expect("evidence fsync");
    }
}
fn compiled(model: Model, state: State, tag: &str, e: &Evidence) -> Compiler {
    e.write(&format!("{tag}_INPUT.txt"), &(&model, &state));
    let mut compiler = Compiler::new(model);
    let mut work = Work::new(200_000);
    let result = compiler.compile_once(state, &mut work);
    e.write(
        &format!("{tag}_COMPILE.txt"),
        &(&result, &work, &compiler.program),
    );
    assert_eq!(result, Ok(()));
    assert!(compiler.program.complete);
    compiler
}
fn enumerated(model: &Model, state: &State, expected: usize, tag: &str, e: &Evidence) -> Oracle {
    let mut work = Work::new(200_000);
    let result = Oracle::enumerate(model, state, &mut work);
    e.write(&format!("{tag}_ENUMERATION.txt"), &(&result, &work));
    let oracle = result.expect("bounded independent policy enumeration");
    assert_eq!(oracle.plans.len(), expected);
    oracle
}
fn compare_case(
    compiler: &Compiler,
    oracle: &Oracle,
    point: [Rat; 3],
    tag: &str,
    reference_work: &mut Work,
    e: &Evidence,
) -> (Evaluation, Trace) {
    let mut work = Work::new(100_000);
    let mut trace = Trace::default();
    let actual = compiler.program.evaluate_once(point, &mut work, &mut trace);
    // Save actual returned values/work before reference comparison or assertions.
    e.write(
        &format!("{tag}_CIRCUIT.txt"),
        &(point, &actual, &trace, &work),
    );
    let reference = oracle.evaluate_all(point, reference_work);
    e.write(
        &format!("{tag}_REFERENCE.txt"),
        &(&reference, &*reference_work),
    );
    let actual = actual.expect("exact circuit evaluation");
    let reference = reference.expect("independent policy evaluation");
    assert_eq!(actual, reference.output); // Full legal-Q mask, all Q values, value and lowest-ID action.
    assert!(trace.complete);
    (actual, trace)
}

#[test]
fn control_policy_enumeration_and_homogeneity() {
    let e = Evidence::new("control_one");
    let state = State::initial();
    let compiler = compiled(model_one(), state.clone(), "01", &e);
    let oracle = enumerated(&compiler.model, &state, 33, "02", &e);
    let mut reference_work = Work::new(1_000_000);
    let points = [
        [Rat::ONE, Rat::ZERO, Rat::ONE],
        [r(3, 4), r(1, 4), Rat::ONE],
        [r(1, 2), r(1, 2), Rat::ONE],
        [r(1, 4), r(3, 4), Rat::ONE],
        [Rat::ZERO, Rat::ONE, Rat::ONE],
        [Rat::ONE, Rat::ONE, r(2, 1)],
    ];
    let expected_values = [r(1, 2), r(11, 32), r(9, 32), r(11, 32), r(1, 2), r(9, 16)];
    let expected_actions = [4, 2, 2, 2, 5, 2];
    let mut results = Vec::new();
    for index in 0..points.len() {
        let (actual, _) = compare_case(
            &compiler,
            &oracle,
            points[index],
            &format!("1{index}"),
            &mut reference_work,
            &e,
        );
        assert_eq!(actual.value, expected_values[index]);
        assert_eq!(actual.action, expected_actions[index]);
        results.push(actual);
    }
    let mut check_work = Work::new(1000);
    for action in 0..6 {
        assert_eq!(
            results[5].q[action],
            results[2].q[action].map(|v| v
                .mul(r(2, 1), &mut check_work)
                .expect("public scalar check"))
        );
    }
    let mut zero_work = Work::new(100_000);
    let mut zero_trace = Trace::default();
    let zero = compiler
        .program
        .evaluate_once([Rat::ZERO; 3], &mut zero_work, &mut zero_trace);
    e.write("20_ZERO_CONE.txt", &(&zero, &zero_trace, &zero_work));
    let zero = zero.expect("zero cone point has a defined value");
    assert_eq!(zero.value, Rat::ZERO);
    assert_eq!(zero.action, 0);
    assert!(zero.q.iter().flatten().all(|value| *value == Rat::ZERO));
    assert_eq!(
        reference_work
            .counts
            .get("reference_complete_policy_evaluations"),
        Some(&198)
    );
    // All actual maps/parameters and policy values have already been retained.
    e.write(
        "99_RESULT.txt",
        &(
            "PASS",
            "exact public circuit, not hardware F32/F64",
            &reference_work,
            &check_work,
            7usize,
            198usize,
        ),
    );
    println!(
        "{{\"control\":1,\"status\":\"PASS\",\"programs\":1,\"circuit_forwards\":7,\"complete_policy_evaluations\":198,\"private_model_calls\":0}}"
    );
}

#[test]
fn control_delay_independent_scale_and_refusal_prefix() {
    let e = Evidence::new("control_two");
    let state = State::initial();
    let compiler = compiled(model_two(), state.clone(), "01", &e);
    let oracle = enumerated(&compiler.model, &state, 39, "02", &e);
    let points = [
        [Rat::ONE, Rat::ZERO, Rat::ONE],
        [r(1, 2), r(1, 2), Rat::ONE],
        [Rat::ZERO, Rat::ONE, Rat::ONE],
    ];
    let expected_values = [Rat::ONE, r(81, 128), Rat::ONE];
    let expected_actions = [5, 2, 4];
    let mut reference_work = Work::new(1_000_000);
    let mut midpoint = None;
    for index in 0..3 {
        let (actual, trace) = compare_case(
            &compiler,
            &oracle,
            points[index],
            &format!("1{index}"),
            &mut reference_work,
            &e,
        );
        assert_eq!(actual.value, expected_values[index]);
        assert_eq!(actual.action, expected_actions[index]);
        if index == 1 {
            midpoint = Some((actual, trace));
        }
    }
    let (midpoint, trace) = midpoint.expect("fixed midpoint");
    assert_eq!(midpoint.q[4], Some(Rat::ZERO));
    assert_eq!(midpoint.q[5], Some(Rat::ZERO));
    let first = compiler
        .program
        .edges
        .iter()
        .find(|edge| edge.before == state && edge.action == 2)
        .expect("read request edge");
    assert_eq!(first.branch.completion, Completion::None);
    assert_eq!(first.branch.after.tick, 1);
    assert!(first.branch.after.history.is_empty());
    assert_eq!(
        first
            .branch
            .after
            .pending
            .as_ref()
            .map(|p| (p.source_tick, p.due_tick)),
        Some((0, 2))
    );
    assert_eq!(first.branch.fee, r(3, 32));
    assert_eq!(
        first.child_inputs.map(|i| trace.values[i]),
        [r(1, 2), r(1, 4), Rat::ONE]
    );
    assert!(
        compiler
            .program
            .edges
            .iter()
            .filter(|edge| edge.before.pending.is_some())
            .all(|edge| edge.before.tick == 1
                && edge.branch.after.tick == 2
                && edge.branch.completion != Completion::None)
    );
    assert!(
        reference_work
            .counts
            .get("reference_zero_weight_branches_skipped")
            .copied()
            .unwrap_or(0)
            > 0
    );
    assert_eq!(
        reference_work
            .counts
            .get("reference_complete_policy_evaluations"),
        Some(&117)
    );

    // Same public law, separate full broken controller state: REPAIR is sensor-only.
    let mut broken = state.clone();
    broken.broken = true;
    broken.charges = r(7, 13);
    let repair_program = compiled(model_two(), broken.clone(), "20", &e);
    let repair_oracle = enumerated(&repair_program.model, &broken, 18, "21", &e);
    let mut repair_work = Work::new(1_000_000);
    let (repair_result, repair_trace) = compare_case(
        &repair_program,
        &repair_oracle,
        points[1],
        "22",
        &mut repair_work,
        &e,
    );
    assert_eq!(repair_result.action, 0);
    assert_eq!(repair_result.value, Rat::ZERO);
    assert_eq!(repair_result.q[2], None);
    assert_eq!(repair_result.q[3], Some(r(-5, 32)));
    let repair = repair_program
        .program
        .edges
        .iter()
        .find(|edge| edge.before == broken && edge.action == 3)
        .expect("repair edge");
    assert_eq!(repair.branch.fee, r(5, 32));
    assert!(!repair.branch.after.broken && repair.branch.after.pending.is_none());
    assert_eq!(
        repair.child_inputs.map(|i| repair_trace.values[i]),
        [r(1, 2), r(1, 4), Rat::ONE]
    );
    assert_eq!(
        repair_work
            .counts
            .get("reference_complete_policy_evaluations"),
        Some(&18)
    );

    let mut overflow_work = Work::new(10);
    let overflow = r(i128::MAX, 1).mul(r(2, 1), &mut overflow_work);
    e.write("30_OVERFLOW.txt", &(&overflow, &overflow_work));
    assert_eq!(overflow, Err(Error::Overflow));
    let mut limited = Compiler::new(model_two());
    let mut limited_work = Work::new(4);
    let limited_result = limited.compile_once(state.clone(), &mut limited_work);
    e.write(
        "31_COMPILE_PREFIX.txt",
        &(&limited_result, &limited_work, &limited.program),
    );
    assert_eq!(limited_result, Err(Error::Budget));
    assert!(!limited.program.complete && limited.program.root.is_none());
    assert_eq!(limited_work.attempts, 5);
    assert_eq!(limited.program.nodes.len(), 2);
    let mut short_work = Work::new(1);
    let mut short_trace = Trace::default();
    let short = compiler
        .program
        .evaluate_once(points[1], &mut short_work, &mut short_trace);
    e.write(
        "32_FORWARD_PREFIX.txt",
        &(&short, &short_work, &short_trace),
    );
    assert_eq!(short, Err(Error::Budget));
    assert_eq!(short_trace.values, vec![r(1, 2)]);
    assert!(!short_trace.complete);
    assert_eq!(short_work.attempts, 2);
    let mut bad_model = model_two();
    bad_model.transition[0][0][0] = r(-1, 1);
    let mut bad = Compiler::new(bad_model);
    let mut bad_work = Work::new(100);
    let negative_map = bad.compile_once(state, &mut bad_work);
    e.write(
        "33_NEGATIVE_MAP.txt",
        &(&negative_map, &bad_work, &bad.program),
    );
    assert_eq!(
        negative_map,
        Err(Error::Invalid("negative map coefficient"))
    );
    assert!(!bad.program.complete && bad.program.nodes.is_empty());
    let mut cone_work = Work::new(100);
    let mut cone_trace = Trace::default();
    let cone = compiler.program.evaluate_once(
        [Rat::ONE, Rat::ZERO, Rat::ZERO],
        &mut cone_work,
        &mut cone_trace,
    );
    e.write("34_CONE_REFUSAL.txt", &(&cone, &cone_work, &cone_trace));
    assert_eq!(cone, Err(Error::Invalid("homogeneous cone")));
    assert!(cone_trace.values.is_empty() && !cone_trace.complete);
    e.write(
        "99_RESULT.txt",
        &(
            "PASS",
            &reference_work,
            &repair_work,
            "two successful programs, four forwards, explicit rejected prefixes",
        ),
    );
    println!(
        "{{\"control\":2,\"status\":\"PASS\",\"programs\":2,\"circuit_forwards\":4,\"complete_policy_evaluations\":135,\"intentional_refusals\":5,\"private_model_calls\":0}}"
    );
}
