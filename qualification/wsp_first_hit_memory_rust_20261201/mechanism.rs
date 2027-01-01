//! A finite information-structure experiment, not a current-checkpoint edit.
use crate::checked_ratio::matrix_json;
use crate::checked_ratio::quote;
use crate::checked_ratio::require;
use crate::checked_ratio::vector_json;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
use crate::event_filter as F;
use crate::independent_oracle as O;
use std::cmp::Ordering;
#[derive(Default)]
pub struct Work {
    pub joint_predictions: usize,
    pub joint_observations: usize,
    pub public_linear_head_calls: usize,
    pub declared_gross_expectations: usize,
    pub declared_cost_option_values: usize,
    pub independent_policy_expectations: usize,
    pub ordinary_atom_laws: usize,
    pub physical_reset_operations: usize,
    pub sensor_repair_operations: usize,
}
impl Work {
    pub fn json(&self) -> String {
        format!(
            concat!("{{\"joint_predictions\":{},\"joint_observations\":{},",
            "\"public_linear_head_calls\":{},\"declared_gross_expectations\":{},",
            "\"declared_cost_option_values\":{},\"independent_policy_expectations\":{},",
            "\"ordinary_atom_laws\":{},\"physical_reset_operations\":{},",
            "\"sensor_repair_operations\":{},\"original_checkpoint_reads\":0,",
            "\"neural_gradients\":0,\"random_samples\":0,\"numerical_reference_calls\":0,",
            "\"old_python_mechanism_runs\":0,\"rational_primitives_individually_counted\":false}}"),
            self.joint_predictions,
            self.joint_observations,
            self.public_linear_head_calls,
            self.declared_gross_expectations,
            self.declared_cost_option_values,
            self.independent_policy_expectations,
            self.ordinary_atom_laws,
            self.physical_reset_operations,
            self.sensor_repair_operations
        )
    }
}
fn predict(p: F::Joint, j: &F::Matrix, work: &mut Work) -> Check<F::Joint> {
    let out = F::predict(p, j)?;
    work.joint_predictions += 1;
    Ok(out)
}
fn observe(p: F::Joint, x: usize, work: &mut Work) -> Check<(F::Joint, R)> {
    let out = F::observe(p, x)?;
    work.joint_observations += 1;
    Ok(out)
}
fn linear(head: &[i8], features: &[R], work: &mut Work) -> Check<i8> {
    require(head.len() == features.len(), "linear public head shape")?;
    let mut score = R::ZERO;
    for (weight, x) in head.iter().zip(features) {
        require(*weight == -1 || *weight == 1, "fixed head coefficient")?;
        score = score.add(if *weight == 1 { *x } else { x.neg()? })?;
    }
    work.public_linear_head_calls += 1;
    Ok(if score.positive() { 1 } else { -1 })
}
fn choices(p: F::Joint, work: &mut Work) -> Check<[i8; 3]> {
    let marginal = F::marginal(&p)?;
    Ok([
        linear(&[-1, 1], &marginal, work)?,
        linear(&[1, 1], &marginal, work)?,
        linear(&[-1, 1, 1], &p, work)?,
    ])
}
fn mapping_json(mapping: &[i8]) -> String {
    format!(
        "[{}]",
        mapping
            .iter()
            .map(|x| x.to_string())
            .collect::<Vec<_>>()
            .join(",")
    )
}
pub fn run(work: &mut Work, budget: &dyn Fn() -> Check<()>) -> Check<String> {
    budget()?;
    let q = [[R::NEG_ONE, R::ONE], [R::ONE, R::NEG_ONE]];
    let lifted = F::lift(q)?;
    let expected_generator = [
        [R::NEG_ONE, R::ZERO, R::ONE],
        [R::ZERO, R::NEG_ONE, R::ONE],
        [R::ZERO, R::ONE, R::NEG_ONE],
    ];
    require(
        lifted == expected_generator,
        "two-layer row-generator construction",
    )?;
    let j = F::fixed_transition(R::new(1, 2)?)?;
    let (physical, atoms) = O::ordinary_atoms()?;
    work.ordinary_atom_laws += 1;
    let expected_atoms = [
        [R::new(16, 64)?, R::new(9, 64)?],
        [R::ZERO, R::new(15, 64)?],
        [R::ZERO, R::new(9, 64)?],
        [R::ZERO, R::new(15, 64)?],
    ];
    require(
        atoms == expected_atoms,
        "independent CTMC/no-jump atom identity",
    )?;
    eprintln!(
        "{{\"stage\":\"INDEPENDENT_ATOM_LAW\",\"atoms\":{}}}",
        O::atoms_json(&atoms)
    );

    let at_s = predict(F::initial(0)?, &j, work)?;
    let at_t = predict(at_s, &j, work)?;
    let mut skip_post = [[R::ZERO; 3]; 2];
    let mut skip_probability = [R::ZERO; 2];
    let mut skip_maps = [[-1i8; 2]; 3];
    for xt in 0..2 {
        budget()?;
        let (post, evidence) = observe(at_t, xt, work)?;
        skip_post[xt] = post;
        skip_probability[xt] = evidence;
        let selected = choices(post, work)?;
        for arm in 0..3 {
            skip_maps[arm][xt] = selected[arm];
        }
    }
    let mut read_post = [[R::ZERO; 3]; 4];
    let mut read_probability = [R::ZERO; 4];
    let mut read_maps = [[-1i8; 4]; 3];
    let mut recovered_atoms = [[R::ZERO; 2]; 4];
    for xs in 0..2 {
        let (early, early_probability) = observe(at_s, xs, work)?;
        let later = predict(early, &j, work)?;
        for xt in 0..2 {
            budget()?;
            let i = 2 * xs + xt;
            let (post, late_probability) = observe(later, xt, work)?;
            let probability = early_probability.mul(late_probability)?;
            read_post[i] = post;
            read_probability[i] = probability;
            recovered_atoms[i] = [
                probability.mul(post[0])?,
                probability.mul(F::event(&post)?)?,
            ];
            let selected = choices(post, work)?;
            for arm in 0..3 {
                read_maps[arm][i] = selected[arm];
            }
        }
    }
    require(
        recovered_atoms == atoms,
        "filter atoms differ from independent oracle",
    )?;
    require(
        F::marginal(&read_post[0])? == F::marginal(&read_post[2])?,
        "current-state alias",
    )?;
    require(
        F::event(&read_post[0])? == R::new(9, 25)?,
        "history00 posterior",
    )?;
    require(F::event(&read_post[2])? == R::ONE, "history10 posterior")?;
    require(
        F::event(&skip_post[0])? == R::new(9, 17)?,
        "current0 collapsed posterior",
    )?;
    eprintln!(
        "{{\"stage\":\"FILTER_AND_HEADS_COMPLETE\",\"work\":{}}}",
        work.json()
    );

    let names = [
        "ENDPOINT_READOUT",
        "COLLAPSED_READOUT_EDIT",
        "JOINT_EVENT_LINEAR",
    ];
    let mut skip_gross = [R::ZERO; 3];
    let mut read_gross = [R::ZERO; 3];
    for arm in 0..3 {
        skip_gross[arm] = O::expectation(&atoms, false, &skip_maps[arm], R::ZERO)?;
        work.declared_gross_expectations += 1;
        read_gross[arm] = O::expectation(&atoms, true, &read_maps[arm], R::ZERO)?;
        work.declared_gross_expectations += 1;
    }
    require(
        skip_gross == [R::new(7, 16)?, R::new(1, 2)?, R::new(1, 2)?],
        "three SKIP gross values",
    )?;
    require(
        read_gross == [R::new(7, 16)?, R::new(1, 2)?, R::new(23, 32)?],
        "three READ gross values",
    )?;
    let information_gap = read_gross[2].sub(skip_gross[2])?;
    require(
        information_gap == R::new(7, 32)?,
        "full-history information value",
    )?;
    let costs = [R::new(1, 8)?, R::new(1, 4)?];
    let mut cost_results = Vec::<String>::new();
    for (cost_index, cost) in costs.iter().copied().enumerate() {
        budget()?;
        let mut observed = |policy: &O::Policy| -> Check<()> {
            work.independent_policy_expectations += 1;
            eprintln!(
                "{{\"stage\":\"ORACLE_POLICY\",\"ordinal\":{},\"policy\":{}}}",
                work.independent_policy_expectations,
                policy.json()
            );
            Ok(())
        };
        let policies = O::enumerate(&atoms, cost, budget, &mut observed)?;
        let best = O::first_best(&policies, false)?;
        let collapsed_upper = O::first_best(&policies, true)?.value;
        require(
            collapsed_upper == R::new(1, 2)?,
            "all collapsed SKIP maps upper bound",
        )?;
        let expected_best = if cost_index == 0 {
            R::new(19, 32)?
        } else {
            R::new(1, 2)?
        };
        require(
            best.value == expected_best,
            "complete deterministic information-policy optimum",
        )?;
        let mut arm_results = Vec::new();
        for arm in 0..3 {
            let skip = skip_gross[arm];
            let read = read_gross[arm].sub(cost)?;
            work.declared_cost_option_values += 2;
            let selected_read = read.cmp(skip)? == Ordering::Greater;
            let selected_value = if selected_read { read } else { skip };
            if arm == 2 {
                require(
                    selected_value == best.value,
                    "joint linear arm failed oracle attainment",
                )?;
            }
            arm_results.push(format!(
                concat!(
                    "{{\"arm\":{},\"SKIP_mapping\":{},\"READ_mapping\":{},",
                    "\"SKIP_gross\":{},\"READ_gross\":{},\"SKIP_net\":{},\"READ_net\":{},",
                    "\"selected_action\":\"{}\",\"selected_value\":{}}}"
                ),
                quote(names[arm]),
                mapping_json(&skip_maps[arm]),
                mapping_json(&read_maps[arm]),
                skip_gross[arm].json(),
                read_gross[arm].json(),
                skip.json(),
                read.json(),
                if selected_read { "READ" } else { "SKIP" },
                selected_value.json()
            ));
        }
        cost_results.push(format!(
            concat!(
                "{{\"cost\":{},\"all_deterministic_policies\":[{}],",
                "\"first_best_policy\":{},\"collapsed_information_upper\":{},\"arms\":[{}]}}"
            ),
            cost.json(),
            policies
                .iter()
                .map(|p| p.json())
                .collect::<Vec<_>>()
                .join(","),
            best.json(),
            collapsed_upper.json(),
            arm_results.join(",")
        ));
    }

    // Physical and sensor resets preserve the event flag; only a newly defined episode restarts it.
    budget()?;
    let once_hit = F::initial(1)?;
    let after_physical_motion = predict(once_hit, &j, work)?;
    require(
        F::event(&after_physical_motion)? == R::ONE,
        "ordinary physical return forgot event",
    )?;
    require(
        after_physical_motion == [R::ZERO, R::new(3, 8)?, R::new(5, 8)?],
        "hit-layer physical dynamics",
    )?;
    let after_reset = F::physical_reset_to_zero(after_physical_motion)?;
    work.physical_reset_operations += 1;
    require(
        after_reset == [R::ZERO, R::ONE, R::ZERO],
        "physical reset retaining hit0",
    )?;
    let mut broken = true;
    let after_repair = F::sensor_repair(read_post[0], &mut broken)?;
    work.sensor_repair_operations += 1;
    require(
        !broken && after_repair == read_post[0],
        "sensor-only repair changes event history",
    )?;
    let new_episode_zero = F::initial(0)?;
    let new_episode_one = F::initial(1)?;
    require(
        F::event(&new_episode_zero)? == R::ZERO && F::event(&new_episode_one)? == R::ONE,
        "new episode must include initial event membership",
    )?;
    require(
        work.joint_predictions == 5
            && work.joint_observations == 8
            && work.public_linear_head_calls == 18
            && work.declared_gross_expectations == 6
            && work.declared_cost_option_values == 12
            && work.independent_policy_expectations == 40
            && work.ordinary_atom_laws == 1
            && work.physical_reset_operations == 1
            && work.sensor_repair_operations == 1,
        "fixed complete scientific work cover",
    )?;
    budget()?;
    let reset = format!(
        concat!(
            "{{\"once_hit_after_interval\":{},\"physical_reset_to0\":{},",
            "\"sensor_repair_event_state\":{},\"sensor_broken_after\":false,",
            "\"new_episode_at0\":{},\"new_episode_at1\":{},",
            "\"sensor_repair_is_original_hepta_action\":false}}"
        ),
        vector_json(&after_physical_motion),
        vector_json(&after_reset),
        vector_json(&after_repair),
        vector_json(&new_episode_zero),
        vector_json(&new_episode_one)
    );
    Ok(format!(
        concat!(
            "{{\"schema\":\"hepta-first-hit-memory-rust-mechanism-v1\",\"status\":\"COMPLETE\",",
            "\"physical_generator\":{},\"joint_generator\":{},\"physical_transition\":{},",
            "\"joint_transition\":{},\"independent_event_history_atoms\":{},",
            "\"filter_event_history_atoms\":{},\"SKIP_posteriors\":{},\"SKIP_probabilities\":{},",
            "\"READ_posteriors\":{},\"READ_probabilities\":{},\"information_gap\":{},",
            "\"cost_results\":[{}],\"reset_semantics\":{},\"work\":{},",
            "\"new_joint_schema\":true,\"existing85_H49_weight_edit\":false,",
            "\"actual_checkpoint_alias_claim\":false,\"production_adoption\":false,",
            "\"numerical_exponential_reconciliation_performed\":false}}"
        ),
        matrix_json(&q),
        matrix_json(&lifted),
        matrix_json(&physical),
        matrix_json(&j),
        O::atoms_json(&atoms),
        O::atoms_json(&recovered_atoms),
        matrix_json(&skip_post),
        vector_json(&skip_probability),
        matrix_json(&read_post),
        vector_json(&read_probability),
        information_gap.json(),
        cost_results.join(","),
        reset,
        work.json()
    ))
}
