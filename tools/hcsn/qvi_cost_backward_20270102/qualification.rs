//! Native finite qualification; no checkpoint, training or feedback solve.
mod cost;
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
use cost::dot;
use cost::Error;
use cost::FrozenPath;
use cost::Kernel;
use cost::Scope;
use cost::StepCost;
use cost::Vector;
use cost::ESCAPE;
use cost::STATES;
use std::fs::File;
use std::io::Write;
use std::path::Path;

struct Audit {
    file: File,
    checks: usize,
    failed: usize,
}
impl Audit {
    fn check(&mut self, name: &str, passed: bool, value: f64) -> std::io::Result<()> {
        self.checks += 1;
        self.failed += usize::from(!passed);
        writeln!(self.file, "{name},{passed},{value:.17e}")
    }
}
fn close(a: f64, b: f64) -> bool {
    a.is_finite() && b.is_finite() && (a - b).abs() <= 2e-12 * (1.0 + a.abs() + b.abs())
}
fn basis(index: usize) -> Vector {
    let mut result = [0.0; STATES];
    result[index] = 1.0;
    result
}
fn mixed() -> Vector {
    let mut result = [0.0; STATES];
    for (index, mass) in [(0, 0.125), (39, 0.125), (40, 0.25), (47, 0.25), (48, 0.25)] {
        result[index] = mass;
    }
    result
}
fn prices(steps: usize) -> Vec<StepCost> {
    (0..steps)
        .map(|n| StepCost {
            running_present: std::array::from_fn(|i| {
                ((i % 7) as f64 - 3.0) * (n + 1) as f64 / 64.0
            }),
            lower_hit_end: (n + 2) as f64 / 8.0,
            escape_entry_end: -((n + 1) as f64) / 16.0,
        })
        .collect()
}
fn terminal() -> Vector {
    std::array::from_fn(|i| ((i * 3 % 11) as f64 - 5.0) / 16.0)
}
fn vectors(file: &mut File, name: &str, kind: &str, values: &Vector) -> std::io::Result<()> {
    for (index, value) in values.iter().enumerate() {
        writeln!(file, "{name},{kind},{index},{value:.17e}")?;
    }
    Ok(())
}
fn reachable(kernel: &Kernel, support: [bool; STATES], steps: usize) -> (usize, usize) {
    let mut current = vec![[false; STATES]; 10];
    current[0] = support;
    let mut first = 0;
    for n in 1..=steps {
        let mut next = vec![[false; STATES]; 10];
        for count in 0..10 {
            for source in 0..STATES {
                if current[count][source] {
                    for target in 0..STATES {
                        if kernel.columns()[source][target] > 0.0 {
                            let new_count = count + usize::from(source == 0 && target == 47);
                            if new_count >= 10 {
                                panic!("event-counter support exceeded");
                            }
                            next[new_count][target] = true;
                        }
                    }
                }
            }
        }
        current = next;
        if first == 0 && current.iter().skip(1).any(|row| row.iter().any(|v| *v)) {
            first = n;
        }
    }
    let maximum = current
        .iter()
        .rposition(|row| row.iter().any(|v| *v))
        .unwrap_or(0);
    (first, maximum)
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let argument = std::env::args()
        .nth(1)
        .ok_or("new output directory required")?;
    let root = Path::new(&argument);
    std::fs::create_dir(root)?;
    let mut audit = Audit {
        file: File::create_new(root.join("checks.csv"))?,
        checks: 0,
        failed: 0,
    };
    writeln!(audit.file, "check,passed,value")?;
    let mut columns = File::create_new(root.join("columns.csv"))?;
    writeln!(
        columns,
        "case,source,target,probability,lower_mark,escape_mark"
    )?;
    let mut scalar = File::create_new(root.join("scalars.csv"))?;
    writeln!(scalar, "case,value")?;
    let mut values = File::create_new(root.join("vectors.csv"))?;
    writeln!(values, "case,kind,index,value")?;
    let mut cost_rows = File::create_new(root.join("costs.csv"))?;
    writeln!(
        cost_rows,
        "case,steps,forward,backward,lower_hits,escape_entries"
    )?;
    let matrix_cases = [
        ("center", -0.25, 0.0),
        ("speed_plus", -0.40, 0.6),
        ("speed_minus", -0.06, -0.6),
        ("lower", -0.45, 0.0),
        ("upper", -0.05, 0.0),
        ("b3_knot", -0.225, 0.0),
        ("new_frame", -0.23, 0.4),
    ];
    for (name, boundary, velocity) in matrix_cases {
        let kernel = Kernel::new(boundary, velocity)?;
        for source in 0..STATES {
            let forward = kernel.forward(&basis(source))?;
            audit.check(
                &format!("{name}_basis_{source}"),
                forward.mass == kernel.columns()[source],
                0.0,
            )?;
            for target in 0..STATES {
                writeln!(
                    columns,
                    "{name},{source},{target},{:.17e},{:.17e},{:.17e}",
                    forward.mass[target],
                    kernel.lower_marks()[source],
                    kernel.escape_marks()[source]
                )?;
            }
        }
        for target in 0..STATES {
            let transpose = kernel.continuation_values(&basis(target))?;
            audit.check(
                &format!("{name}_transpose_{target}"),
                (0..STATES).all(|source| transpose[source] == kernel.columns()[source][target]),
                0.0,
            )?;
        }
        let payoff = std::array::from_fn(|i| {
            if i % 2 == 0 {
                (i + 1) as f64 / 32.0
            } else {
                -((i + 1) as f64) / 32.0
            }
        });
        let forward = kernel.forward(&mixed())?;
        let lhs = dot(&forward.mass, &payoff);
        let rhs = dot(&mixed(), &kernel.continuation_values(&payoff)?);
        audit.check(&format!("{name}_mixed_dual"), close(lhs, rhs), lhs - rhs)?;
        let minimum_reset = kernel.columns()[40]
            .iter()
            .position(|p| *p > 0.0)
            .ok_or("empty reset")?;
        audit.check(
            &format!("{name}_reset_corridor"),
            minimum_reset >= 3,
            minimum_reset as f64,
        )?;
    }
    let cases = [
        ("a0_short", -0.25, vec![0.0; 4], 0.75, basis(0)),
        ("q0_short", -0.25, vec![0.0; 4], 0.75, basis(40)),
        ("mixed_short", -0.25, vec![0.0; 4], 0.75, mixed()),
        (
            "moving_mix",
            -0.25,
            vec![0.2, -0.2, 0.4, -0.4, 0.2, -0.2, 0.4, -0.4],
            0.75,
            mixed(),
        ),
        ("hit_release", -0.05, vec![0.0; 13], 0.75, basis(0)),
        ("long80", -0.05, vec![0.0; 80], 1.0, basis(0)),
        ("terminal_only", -0.25, vec![], 1.0, mixed()),
    ];
    for (name, boundary, velocities, beta, initial) in cases {
        let path = FrozenPath::new(boundary, &velocities, Scope::FrozenPath)?;
        let fees = prices(velocities.len());
        let backward = path.backward(&fees, terminal(), beta)?;
        let forward = path.forward_cost(initial, &fees, &terminal(), beta)?;
        let value = dot(&initial, &backward[0]);
        audit.check(
            &format!("{name}_cost_pairing"),
            close(forward.value, value),
            forward.value - value,
        )?;
        let mass: f64 = forward.final_mass.iter().sum();
        audit.check(&format!("{name}_mass"), close(mass, 1.0), mass)?;
        writeln!(
            cost_rows,
            "{name},{},{:.17e},{value:.17e},{:.17e},{:.17e}",
            velocities.len(),
            forward.value,
            forward.total_lower_hits,
            forward.total_escape_entries
        )?;
        vectors(&mut values, name, "u0", &backward[0])?;
        vectors(&mut values, name, "final_mass", &forward.final_mass)?;
        if name == "long80" {
            audit.check(
                "long80_expected_count_bound",
                forward.total_lower_hits <= 7.0,
                forward.total_lower_hits,
            )?;
        }
    }
    let boundary = -0.25;
    let mut phase_observation_calls = 0;
    let legacy_risk: Vector = std::array::from_fn(|i| {
        phase_observation_calls += 1;
        let mass = basis(i);
        let state = hcsn_qvi::State {
            boundary: [boundary; hcsn_qvi::CELLS],
            active: [std::array::from_fn(|j| mass[j]); hcsn_qvi::CELLS],
            age: [std::array::from_fn(|j| mass[40 + j]); hcsn_qvi::CELLS],
            escape: [mass[48]; hcsn_qvi::CELLS],
        };
        hcsn_qvi::phase_observations(&state, 0).expect("valid legacy basis")[1]
    });
    let kernel = Kernel::new(boundary, 0.0)?;
    let beta = (-hcsn_qvi::R * hcsn_qvi::DT).exp();
    let matched = kernel.backward(&StepCost::zero(), &legacy_risk, beta)?[40];
    let residual = legacy_risk[40] - matched;
    audit.check("q0_legacy_not_cost_value", residual > 0.0, residual)?;
    writeln!(
        scalar,
        "q0_legacy,{:.17e}\nq0_matched,{matched:.17e}\nq0_residual,{residual:.17e}",
        legacy_risk[40]
    )?;
    let top = kernel.forward(&basis(39))?;
    let escape_value = kernel.backward(&StepCost::zero(), &basis(ESCAPE), 1.0)?[39];
    audit.check(
        "upper_escape_5_over_16",
        close(top.mass[ESCAPE], 5.0 / 16.0),
        top.mass[ESCAPE],
    )?;
    audit.check(
        "escape_terminal_pair",
        close(escape_value, top.mass[ESCAPE]),
        escape_value,
    )?;
    writeln!(scalar, "escape_one_step,{escape_value:.17e}")?;
    let fastest = Kernel::new(-0.05, 0.0)?;
    let (after_hit, _) = reachable(&fastest, basis(47).map(|v| v > 0.0), 20);
    let (first_active, maximum) = reachable(&fastest, basis(0).map(|v| v > 0.0), 80);
    let (first_reset, _) = reachable(&fastest, fastest.columns()[40].map(|v| v > 0.0), 80);
    audit.check("fifo_repeat_12", after_hit == 12, after_hit as f64)?;
    audit.check("first_active_1", first_active == 1, first_active as f64)?;
    audit.check("first_reset_4", first_reset == 4, first_reset as f64)?;
    audit.check("reachable_max_80_7", maximum == 7, maximum as f64)?;
    writeln!(scalar, "fifo_repeat,{after_hit}\nfirst_active,{first_active}\nfirst_reset,{first_reset}\nmax_events80,{maximum}")?;
    let before = cost::law_counters();
    for scope in [Scope::FeedbackBellman, Scope::ParameterGradient] {
        audit.check(
            &format!("reject_{scope:?}"),
            matches!(
                FrozenPath::new(-0.25, &[0.0], scope),
                Err(Error::UnsupportedScope)
            ),
            0.0,
        )?;
    }
    audit.check(
        "scope_reject_before_law",
        before == cost::law_counters(),
        0.0,
    )?;
    audit.check(
        "reject_horizon",
        matches!(
            FrozenPath::new(-0.25, &[0.0; cost::MAX_COST_STEPS + 1], Scope::FrozenPath),
            Err(Error::Horizon)
        ),
        0.0,
    )?;
    let path = FrozenPath::new(-0.25, &[0.0], Scope::FrozenPath)?;
    audit.check(
        "reject_cost_length",
        matches!(path.backward(&[], terminal(), 1.0), Err(Error::Length)),
        0.0,
    )?;
    audit.check(
        "reject_discount",
        matches!(
            path.backward(&[StepCost::zero()], terminal(), 0.0),
            Err(Error::Discount)
        ),
        0.0,
    )?;
    let mut bad_terminal = terminal();
    bad_terminal[0] = f64::NAN;
    audit.check(
        "reject_nonfinite_terminal",
        matches!(
            path.backward(&[StepCost::zero()], bad_terminal, 1.0),
            Err(Error::Nonfinite)
        ),
        0.0,
    )?;
    let mut bad_price = StepCost::zero();
    bad_price.escape_entry_end = f64::INFINITY;
    audit.check(
        "reject_nonfinite_fee",
        matches!(
            path.backward(&[bad_price], terminal(), 1.0),
            Err(Error::Nonfinite)
        ),
        0.0,
    )?;
    let mut negative = basis(0);
    negative[1] = -1e-15;
    audit.check(
        "reject_negative_mass",
        matches!(kernel.forward(&negative), Err(Error::Probability)),
        0.0,
    )?;
    audit.check(
        "reject_mass_total",
        matches!(kernel.forward(&[0.0; STATES]), Err(Error::Probability)),
        0.0,
    )?;
    audit.check(
        "reject_velocity",
        matches!(
            Kernel::new(-0.25, 0.7),
            Err(Error::Primal(hcsn_qvi::Error::InvalidVelocity))
        ),
        0.0,
    )?;
    audit.check(
        "reject_boundary_path",
        matches!(
            Kernel::new(-0.05, 0.6),
            Err(Error::Primal(hcsn_qvi::Error::InvalidBoundary))
        ),
        0.0,
    )?;
    let (attempts, successes) = cost::law_counters();
    let mut summary = File::create_new(root.join("NATIVE_SUMMARY.json"))?;
    writeln!(summary, "{{\"schema\":\"qvi_cost_native_v1\",\"scope\":\"{}\",\"primal_blob\":\"{}\",\"checks\":{},\"failed\":{},\"law_attempts\":{attempts},\"law_successes\":{successes},\"cell_updates\":{},\"phase_observation_calls\":{phase_observation_calls},\"new_training\":0,\"parameter_gradients\":0,\"feedback_bellman_solves\":0}}",
        cost::VALUE_SCOPE, cost::PRIMAL_BLOB, audit.checks, audit.failed, successes*hcsn_qvi::CELLS)?;
    if audit.failed != 0 {
        return Err("native checks failed; retain every output".into());
    }
    Ok(())
}
