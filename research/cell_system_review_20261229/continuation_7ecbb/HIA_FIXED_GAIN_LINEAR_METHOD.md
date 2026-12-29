# Fixed-gain linear candidate: equivalence and local checks

This 53-operation candidate preserves the six-word `cell_fixed_gain_step` ABI.
Its module is `cell_fixed_gain_linear_v1`. It changes Core expression structure;
native lowering and return/trap equivalence still require the full HIA pipeline.
The original 52-operation candidate and its unsuccessful qualification remain intact.

## Complete input-domain equivalence

The argument order remains `(x, y, qx, qy, mode, noise)`, all unsigned 64-bit words.
Write `Q = 2^29 - 1`, `X = 2^32 - 1`, and `N = 2^30 - 1`.
Both programs retain the same checked guards, in the same order, for
`x,y <= X`, `qx,qy <= Q`, `mode <= 1`, and `noise <= N`.

Only after these guards do they compute `8*qx` and `8*qy`.
Their maxima are `2^32 - 8`, so the wrapping multiplies are exact.
Checked subtraction and the residual guards require
`rx = x - 8*qx` and `ry = y - 8*qy` to lie in `[0,7]`.
These conditions hold exactly when `qx=floor(x/8)` and `qy=floor(y/8)`.
Too-large witnesses underflow the subtraction; too-small witnesses exceed 7.
The quotient bounds reject `2^61` wrap aliases before multiplication.

Thus the two programs accept exactly the same tuples in the full u64 domain.
Any tuple outside those constraints traps before the replaced arithmetic.
The removed coefficient constructions `4+mode` and `2-mode` cannot trap after
the unchanged mode guard, so removing them introduces no additional accepted input.

## Arithmetic identity and absence of new traps

Define, for a mode already checked to be 0 or 1,

`L_mode(u,v) = 4*u + v + select(mode > 0, u, v)`.

For mode 0 this equals `4*u + 2*v`; for mode 1 it equals `5*u + v`.
The new program applies this same expression to `(qx,qy)` and `(rx,ry)`.
Its mode predicate uses the original interpreter's `compare.gt` operation.

| Intermediate | Maximum on the accepted domain |
| --- | ---: |
| `4*qx` | 2,147,483,644 |
| `4*qx + qy` | 2,684,354,555 |
| Selected quotient | 536,870,911 |
| Complete quotient base | 3,221,225,466 |
| `4*rx + ry` | 35 |
| Selected residual | 7 |
| Complete residual numerator | 42 |

Every new multiplication therefore has a constant factor and cannot wrap on
accepted input. Both new checked additions are below the u64 limit. The select
arms are already validated values, with no hidden branch computation or trap.

The unchanged six strict comparisons count `numerator > 0,8,16,24,32,40`.
For every integer numerator in `[0,42]`, their sum is exactly `ceil(numerator/8)`,
including zero and exact multiples of eight. The carry is at most 6.
The complete result is bounded by

`6*(2^29 - 1) + 6 + (2^30 - 1) = 2^32 - 1`.

Writing `a=4+mode`, `b=2-mode`, the returned value in both programs is

`a*qx + b*qy + ceil((a*rx+b*ry)/8) + noise`

`= ceil((a*x+b*y)/8) + noise`.

Hence all accepted outputs and all rejected u64 inputs have identical semantics.
This is an argument about the specified Core operations, not an x86-64 proof.
The graph experiment's disturbance `R=9` and radius `S=36` continue to apply only
to its noise in `0..8`, not the entire larger noise domain of this ABI.

## Frozen data and actual local checks

The builder verifies the original builder and input-manifest identities, then
copies `workload.json`, `objective.json`, `cost_policy.json` and `CONTRACT.json`
byte for byte. It does not regenerate the 512 cases or change the required claims.
The operation count is `52 - 2 - 6 + 8 + 1 = 53`, within the original 64-op limit.

The seven new tests actually passed. They compare all 512 frozen cases against
both programs, check 1,280 residue/extreme-quotient/noise combinations against an
independent integer formula, preserve rejection for 104 targeted invalid tuples,
and detect removed quotient guards and reversed mode-select arms.
They also check constant-factor products and exact copied input bytes.

Command:

```bash
python3 -B -m unittest discover -s tools/hcsn/cell_graph_20261229 -p 'test_hia_fixed_gain_linear.py' -v
```

Evidence: [local validation](graph_gain/hia_fixed_gain_linear_local_validation.json),
[frozen inputs](graph_gain/hia_fixed_gain_linear_inputs/SOURCE_MANIFEST.json).
No native job, validator change, budget change, Git write or Rust test was performed
by this implementation task.
