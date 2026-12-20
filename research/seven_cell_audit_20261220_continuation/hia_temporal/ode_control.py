"""Separate fixed-point error from BE discretization, using an 80-digit ODE control."""

from fractions import Fraction as F

import mpmath as mp

from build import require
from reference import STATE_SCALE as S, check_step


def refinement(native, fixture):
    mp.mp.dps = fixture["decimal_precision"]
    lam, omega, ux, uy = fixture["parameters"]
    generator = mp.mpc(-mp.mpf(lam)/256, mp.mpf(omega)/256)
    drive = mp.mpc(mp.mpf(ux)/4096, mp.mpf(uy)/4096)
    initial = mp.mpc(*(mp.mpf(value)/S for value in fixture["state"]))
    equilibrium = -drive / generator
    horizon = mp.mpf(fixture["horizon_ticks"])/256
    exact_ode = equilibrium + (initial-equilibrium)*mp.exp(generator*horizon)
    rows, exact_errors = [], []
    for count in fixture["step_counts"]:
        require(fixture["horizon_ticks"] % count == 0, "exact refinement time grid")
        ticks = fixture["horizon_ticks"] // count
        state = [list(fixture["state"])]
        for index in range(count):
            state = check_step(native, state, ticks, [fixture["parameters"]], f"ode-n{count}-i{index}")
        dt = mp.mpf(ticks)/256
        exact_be = equilibrium + (initial-equilibrium)*(1-generator*dt)**(-count)
        actual = mp.mpc(*(mp.mpf(value)/S for value in state[0]))
        qbar = 1 / (1 + F(lam, 256)*F(ticks, 256))
        bound = F(1, S)*(1-qbar**count)/(1-qbar)
        numeric_error = abs(actual-exact_be)
        bound_mp = mp.mpf(bound.numerator)/bound.denominator
        require(numeric_error <= bound_mp + mp.mpf("1e-65"), "native-versus-BE rounding bound")
        discretization = abs(exact_be-exact_ode)
        exact_errors.append(discretization)
        rows.append(dict(steps=count, ticks=ticks, native_end=state[0],
                         exact_be=[mp.nstr(exact_be.real, 60), mp.nstr(exact_be.imag, 60)],
                         native_vs_be=mp.nstr(numeric_error, 50), rounding_bound=str(bound),
                         be_vs_ode=mp.nstr(discretization, 50), native_vs_ode=mp.nstr(abs(actual-exact_ode), 50)))
    ratios = [exact_errors[j-1]/exact_errors[j] for j in range(len(exact_errors)-3, len(exact_errors))]
    require(all(mp.mpf("1.8") < value < mp.mpf("2.2") for value in ratios), "preset fine-grid first-order control")
    return dict(rows=rows, mpmath_version=mp.__version__, decimal_precision=mp.mp.dps,
                exact_ode=[mp.nstr(exact_ode.real, 60), mp.nstr(exact_ode.imag, 60)],
                final_three_error_ratios=[mp.nstr(value, 40) for value in ratios],
                scope="one prescribed constant-coefficient ODE; native executes every BE step; no exact-flow claim")
