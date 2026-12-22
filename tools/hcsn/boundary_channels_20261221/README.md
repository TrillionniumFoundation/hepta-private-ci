# Boundary-inclusive financial channels

This research executable extends R22's `x >= 0.005` financial value channels to
`x = 0`, preserving its nine physical-parameter limits and all ten derivative
coordinates. `DERIVATION.md` proves the near-boundary representation and
distinguishes equity smooth pasting from first-passage risk gradients.

## Provenance and contribution

The project already implemented the same boundary-inclusive physical domain
and ten-coordinate derivatives in
[`equity_near_boundary.rs` at 0640b7a9](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0640b7a9b7aa07a98cb56abc32f734222229cc51/tools/hcsn/native_value_channels_r22_20261102/equity_near_boundary.rs).
That implementation uses a tenth-order local ODE expansion and a C2 blend;
its independent verifier already uses the same `expm1` Green representation.
The present tool directly evaluates that representation with 16-point Gaussian
quadrature, and independently qualifies it against the original pricing formula
at 80 decimal digits. It adds a reproducible implementation to this main-line
research directory. It does not establish priority for the formula, a new
physical model, or a speed/accuracy advantage over the older implementation.
The older binary was not rerun in this comparison.

Build on a host with Rust and a compatible scalar libm ABI:

```sh
rustc --edition=2024 -O tools/hcsn/boundary_channels_20261221/main.rs -o /tmp/hcsn-boundary
python3 tools/hcsn/boundary_channels_20261221/validate.py --binary /tmp/hcsn-boundary
```

The runtime reads at most 128 newline-delimited rows of ten finite numbers and
returns five values plus their 5-by-10 Jacobian as JSON. Input order is
`r delta alpha tax coupon principal sigma liquidity maturity x`. It accepts
`--baseline` to run the imported frozen R22 evaluator for an interface check.
Python validation requires `mpmath`; the Rust runtime has no package dependency.

The retained native observations can be checked without a local Rust toolchain:

```sh
python3 tools/hcsn/boundary_channels_20261221/validate.py --replay tools/hcsn/boundary_channels_20261221/OBSERVATIONS.json.gz
```

Replay checks that the recorded inputs and compiled Rust source hashes match
the current source. The original execution used one CPU process on `desktop`,
Linux x86_64/glibc 2.39, rustc 1.95.0. All 11 checks passed: 108 value cases and
19 full ten-coordinate Jacobians against original A7 at 80 decimal digits.
The largest near-boundary equity relative error was `5.424e-16`; its gradient
relative error was `1.515e-15`. Interface mixed value/gradient errors were
`3.069e-14` and `7.221e-13`. At zero, equity and all first derivatives were
exactly zero, while the original one-sided risk slopes remained nonzero.

The validation output records source identities, measured errors and pass/fail
checks. The evaluator's scalar `erfc` interface follows the original Linux/libm
profile; numerical results on another host must name that host and toolchain.
This executable is an additive research tool and does not change the existing
HCSNQ001 or HCSNPD01 runtime formats.
