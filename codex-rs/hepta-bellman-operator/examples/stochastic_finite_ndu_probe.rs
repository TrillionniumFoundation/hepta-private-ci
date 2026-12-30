use codex_hepta_bellman_operator::StochasticFiniteNduChoiceV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::solve_stochastic_finite_ndu_tsv_controlled_v1;
use codex_hepta_types::AuthorityPosture;
use std::error::Error;
use std::fmt::Write as _;
use std::io::Read;
use std::io::Write as _;

fn main() -> Result<(), Box<dyn Error>> {
    if std::env::args_os().len() != 1 {
        return Err("this probe accepts no arguments".into());
    }
    let mut bytes = Vec::new();
    std::io::stdin()
        .lock()
        .take(2_097_153)
        .read_to_end(&mut bytes)?;
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 30_000, /*max_operations*/ 10_000_000,
    )?;
    let plan = solve_stochastic_finite_ndu_tsv_controlled_v1(&bytes, &control)?;
    if plan.authority != AuthorityPosture::DENY_ALL {
        return Err("unexpected authority".into());
    }
    let mut out = String::new();
    writeln!(out, "HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1")?;
    writeln!(
        out,
        "BIND\t{}\t{}\t{}\t{}",
        plan.binding_digests[0],
        plan.binding_digests[1],
        plan.binding_digests[2],
        plan.binding_digests[3]
    )?;
    writeln!(out, "INPUT\t{}", plan.input_digest)?;
    write!(out, "PROFILE")?;
    for word in plan.profile_words {
        write!(out, "\t{word:016x}")?;
    }
    writeln!(out)?;
    writeln!(
        out,
        "COUNTS\t{}\t{}\t{}\t{}",
        plan.layer_count,
        plan.choices.len(),
        plan.action_count,
        plan.outcome_count
    )?;
    let i = plan.initial_state;
    let (v, p) = (
        plan.optimal_value_intervals_f64[i],
        plan.policy_value_intervals_f64[i],
    );
    writeln!(
        out,
        "ROOT\t{i}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}\t{}",
        v[0], v[1], p[0], p[1], plan.root_policy_gap_upper_f64, plan.completed_operations
    )?;
    writeln!(out, "AUTHORITY\tDENY_ALL")?;
    for (id, choice) in plan.choices.iter().enumerate() {
        let selected = match choice {
            StochasticFiniteNduChoiceV1::Terminal => "-".to_owned(),
            StochasticFiniteNduChoiceV1::Action(a) => a.to_string(),
        };
        let (v, p) = (
            plan.optimal_value_intervals_f64[id],
            plan.policy_value_intervals_f64[id],
        );
        writeln!(
            out,
            "STATE\t{id}\t{}\t{selected}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}",
            plan.state_layers[id], v[0], v[1], p[0], p[1]
        )?;
        for (a, interval) in plan.action_intervals_f64[id].iter().enumerate() {
            writeln!(
                out,
                "ACTION\t{id}\t{a}\t{:.17e}\t{:.17e}",
                interval[0], interval[1]
            )?;
        }
    }
    if out.len() > 8_388_608 {
        return Err("output size bound".into());
    }
    std::io::stdout().lock().write_all(out.as_bytes())?;
    Ok(())
}
