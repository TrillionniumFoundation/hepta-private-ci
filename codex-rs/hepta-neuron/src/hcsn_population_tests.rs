use super::*;
use pretty_assertions::assert_eq;

#[test]
fn rejects_invalid_states_rates_and_open_upper_boundary() {
    for value in [-1.0, f32::NAN, f32::INFINITY, 2.1] {
        let mut values = [0.0; 28];
        values[0] = value;
        assert_eq!(
            HcsnPopulationStateV1::new(values),
            Err(HcsnPopulationErrorV1::StateDomain)
        );
    }
    let mut too_much_mass = [0.0; 28];
    too_much_mass[..2].copy_from_slice(&[1.1, 1.1]);
    assert_eq!(
        HcsnPopulationStateV1::new(too_much_mass),
        Err(HcsnPopulationErrorV1::StateDomain)
    );
    for value in [-1.0, f32::NAN, f32::INFINITY, 4097.0] {
        let mut up = [0.0; 26];
        up[0] = value;
        assert_eq!(
            HcsnPopulationRatesV1::new(up, /*down*/ [0.0; 26]),
            Err(HcsnPopulationErrorV1::RateDomain)
        );
    }
    let mut up = [0.0; 26];
    up[25] = 1.0;
    assert_eq!(
        HcsnPopulationRatesV1::new(up, /*down*/ [0.0; 26]),
        Err(HcsnPopulationErrorV1::UpperBoundary)
    );
}

#[test]
fn age_directions_retain_the_exact_one_step_tv_counterexample() -> Result<(), HcsnPopulationErrorV1>
{
    let rates = HcsnPopulationRatesV1::new(/*up*/ [0.0; 26], /*down*/ [1.0; 26])?;
    let mut a0 = [0.0; 28];
    a0[26] = 1.0;
    let mut a1 = [0.0; 28];
    a1[27] = 1.0;
    let first = step_hcsn_population_v1(&HcsnPopulationStateV1::new(a0)?, &rates)?;
    let second = step_hcsn_population_v1(&HcsnPopulationStateV1::new(a1)?, &rates)?;
    assert_eq!(first.state, HcsnPopulationStateV1::reset());
    assert_eq!(second.state.values(), &a0);
    let tv = 0.5
        * first
            .state
            .values()
            .iter()
            .zip(second.state.values())
            .map(|(a, b)| f64::from((a - b).abs()))
            .sum::<f64>();
    assert_eq!(tv, 1.0);
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(second.authority, AuthorityPosture::DENY_ALL);
    Ok(())
}

#[test]
fn killed_solve_and_escape_keep_the_actual_native_rounding() -> Result<(), HcsnPopulationErrorV1> {
    let mut values = [0.0; 28];
    values[0] = 1.0;
    let state = HcsnPopulationStateV1::new(values)?;
    let mut down = [0.0; 26];
    down[0] = 4.0;
    let rates = HcsnPopulationRatesV1::new(/*up*/ [0.0; 26], down)?;
    let result = step_hcsn_population_v1(&state, &rates)?;
    assert!(result.state.values()[0] > 0.0 && result.state.values()[0] < 1.0);
    assert!(result.state.values()[27] > 0.0);
    assert_eq!(state.values(), &values);
    assert_eq!(result, step_hcsn_population_v1(&state, &rates)?);
    let residual = 1.0 - (1.0 + f64::from(DT) * 4.0) * f64::from(result.trace.solved[0]);
    let event_error = f64::from(result.state.values()[27])
        - f64::from(DT) * 4.0 * f64::from(result.trace.solved[0]);
    let actual_mass_error = result
        .state
        .values()
        .iter()
        .map(|x| f64::from(*x))
        .sum::<f64>()
        - 1.0;
    assert!((actual_mass_error + residual - event_error).abs() < 1e-15);
    Ok(())
}
