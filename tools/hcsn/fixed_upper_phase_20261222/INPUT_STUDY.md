# Fixed-weight input threshold

This adds explicit input-driven evidence to [THEORY.md](THEORY.md).
Original source and qualification artifacts are unchanged. New executable:
[qualify_input.py](qualify_input.py); results:
[INPUT_QUALIFICATION.json](INPUT_QUALIFICATION.json) and
[INPUT_QUALIFICATION.npz](INPUT_QUALIFICATION.npz).

Hold \(B=6.2594850859985565\) fixed. At nominal \(\xi=-0.2\),
\(u_c=0.8674255121664852\). The analytic input transversality is
\(f''/[2(1/\gamma-\epsilon\gamma)]=0.11320619327109377>0\), with cubic
\(-0.14355510057537627<0\): the local input-increasing Hopf is supercritical.

The executable uses rounded binary64 constants, so it does not claim an
identically zero exact-real critical trace. All three actual equilibria
are solved independently:

| Input | Equilibrium x=v | Trace | Determinant |
|---:|---:|---:|---:|
| 0.8624255121664852 | -0.2055519914867786 | -0.00116762647587146 | 0.0901167626475872 |
| 0.8674255121664852 | -0.2000000000000000 | 1.39e-16 | 0.0900000000000000 |
| 0.8724255121664852 | -0.1944410203773207 | 0.00109673647960687 | 0.0898903263520393 |

Independent 60-digit interval formula evaluations give opposite equilibrium
residual signs at each numerical center plus/minus 1e-12. The positive
global monotonicity margin, approximately 0.5687104470, proves root
uniqueness. Below/above trace intervals are strictly negative/positive;
both determinant intervals are positive. The critical trace interval
contains zero. Full interval strings are retained in JSON.

The helper integrates physical (x,v) with the explicitly requested input.
It does not reconstruct input from the center, hence does not silently
remove the root's floating-point residual. It checks positive initial
section velocity, a positive-oriented return, one sampled winding, and a
near-Hopf period.

All three prescribed below-threshold section radii contract:

| Radius | Returned radius |
|---:|---:|
| 0.001 | 0.0009878514505604064 |
| 0.005 | 0.004938891804298268 |
| 0.010 | 0.009875537335551465 |

Above threshold the fixed bracket is one quarter to twice the local
radius estimate 0.06279293483166104. Its displacement signs are opposite.
The retained 13 unique root trials yield:

| Quantity | Value |
|---|---:|
| Section radius | 0.062310511366152975 |
| Period in model time | 20.94551493025802 |
| Return residual | 2.62e-15 |
| Divergence integral | -0.022981016514507117 |
| Nontrivial Floquet multiplier | 0.977281035797551 |
| Sampled x range | [-0.25648535, -0.13212056] |

This is numerical orbital-stability evidence, not an interval orbit proof.
The interval backend itself is not formally verified here. Sampled extrema
are not certified bounds between samples. Below-threshold local decay does
not exclude every possible large coexisting cycle.

## Reproduce

Use fresh output paths from the repository root:

~~~sh
python3 tools/hcsn/fixed_upper_phase_20261222/qualify_input.py \
  --output tools/hcsn/fixed_upper_phase_20261222/INPUT_REPRODUCTION.json
~~~

ROG job 1a2a0fd555c-d253-f194 exited 0 without stderr. Actual wall time:
0.388100 seconds, 16 return integrations, 48,287 RHS evaluations, zero
parameter updates and no dataset samples. The new helper rejects nonfinite
section parameters. The NPZ retains 513 samples for each below return and
the above cycle, plus the cycle channels.

| Artifact | SHA256 |
|---|---|
| qualify_input.py | 462561287a4743f618a4dffd0a7c709bcbc6b3380fbd6586c976ba958b3f2a4f |
| INPUT_QUALIFICATION.json | 8c720abfef9aac0ec725c08eccfe4ad3a198fe596b2fc79fb72e33af2bedecd3 |
| INPUT_QUALIFICATION.npz | 67ee0b52a308222fd294664c673024d7eef2cb59fd2f03cc388841d6251ff7e3 |

The original phase.py hash remains
7d275ca50c91f4e42291e4e054ec260c218c1afb223a1efe756faf95c3e0dc00.

This confirms decay below and a stable periodic return above a fixed-B
input threshold. It remains a smooth two-state model with fixed field
boundary: the cycle never touches b=-0.5. It makes no claim of hard reset,
actual refractory hold, multilayer stability, discrete BP, real-data
learning, or training-speed advantage.
