use codex_hepta_bellman_operator::ProgressTailNduChoiceV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::solve_progress_tail_table_ndu_tsv_controlled_v1;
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
    let solved = solve_progress_tail_table_ndu_tsv_controlled_v1(&bytes, &control)?;
    let stats = solved.table_stats;
    let cold_start = stats.cold_setup_started_at.ok_or("missing cold start")?;
    let cold_work = stats.cold_setup_operations.ok_or("incomplete cold setup")?;
    eprintln!(
        "COLD_TABLE_V1\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{:.17e}\t{:.17e}\t{:.17e}",
        u8::from(stats.table_enabled),
        stats.cold_grid_roots,
        stats.exact_zero_nodes,
        stats.coefficient_windows,
        stats.interpolated_backups,
        stats.fallback_backups,
        stats.window_rejections,
        stats.geometric_rows,
        stats.cached_tail_lookups,
        cold_start,
        cold_work,
        stats.value_domain_bound_f64,
        stats.grid_first_f64,
        stats.remainder_upper_f64,
    );
    let plan = solved.plan;
    if plan.authority != AuthorityPosture::DENY_ALL {
        return Err("unexpected authority".into());
    }
    let mut out = String::new();
    writeln!(out, "HEPTA_PROGRESS_TAIL_TABLE_NDU_RESULT_V1")?;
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
        "COUNTS\t{}\t{}\t{}",
        plan.layer_count,
        plan.choices.len(),
        plan.edge_count_including_macros
    )?;
    let initial = plan.initial_state;
    let (value, policy) = (
        plan.optimal_value_intervals_f64[initial],
        plan.policy_value_intervals_f64[initial],
    );
    writeln!(
        out,
        "ROOT\t{initial}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}\t{}\t{}",
        value[0],
        value[1],
        policy[0],
        policy[1],
        plan.root_policy_gap_upper_f64,
        plan.completed_operations,
        u8::from(plan.root_gate_met)
    )?;
    let stats = plan.numeric_stats;
    writeln!(
        out,
        "NUMERIC\t{}\t{}\t{}\t{}\t{}\t{}",
        stats.center_point_calls,
        stats.linear_backups,
        stats.cosh_terms,
        stats.log_terms,
        stats.geometric_nodes,
        stats.tail_scalar_steps
    )?;
    let table = solved.table_stats;
    writeln!(
        out,
        "TABLE\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{:.17e}\t{:.17e}\t{:.17e}",
        u8::from(table.table_enabled),
        table.cold_grid_roots,
        table.exact_zero_nodes,
        table.coefficient_windows,
        table.interpolated_backups,
        table.fallback_backups,
        table.window_rejections,
        table.geometric_rows,
        table.cached_tail_lookups,
        cold_start,
        cold_work,
        table.value_domain_bound_f64,
        table.grid_first_f64,
        table.remainder_upper_f64,
    )?;
    writeln!(out, "AUTHORITY\tDENY_ALL")?;
    for (id, choice) in plan.choices.iter().enumerate() {
        let selected = match choice {
            ProgressTailNduChoiceV1::Terminal => "-".to_owned(),
            ProgressTailNduChoiceV1::Action(index) => index.to_string(),
            ProgressTailNduChoiceV1::WaitToDeadline => "TAIL".to_owned(),
        };
        let layer = plan.state_layers[id];
        let (value, policy) = (
            plan.optimal_value_intervals_f64[id],
            plan.policy_value_intervals_f64[id],
        );
        writeln!(
            out,
            "STATE\t{id}\t{layer}\t{selected}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}",
            value[0], value[1], policy[0], policy[1]
        )?;
        if !matches!(choice, ProgressTailNduChoiceV1::Terminal) {
            let (tail, services) = plan.action_intervals_f64[id]
                .split_last()
                .ok_or("missing macro")?;
            for (index, interval) in services.iter().enumerate() {
                writeln!(
                    out,
                    "ACTION\t{id}\t{index}\t{:.17e}\t{:.17e}",
                    interval[0], interval[1]
                )?;
            }
            let remaining = plan.layer_count - 1 - layer;
            writeln!(
                out,
                "TAIL\t{id}\t{remaining}\t{:.17e}\t{:.17e}\t{}\t{}",
                tail[0],
                tail[1],
                u8::from(plan.tail_pruned_by_service[id]),
                u8::from(plan.tail_refined[id])
            )?;
        }
    }
    if out.len() > 8_388_608 {
        return Err("output size bound".into());
    }
    std::io::stdout().lock().write_all(out.as_bytes())?;
    Ok(())
}
