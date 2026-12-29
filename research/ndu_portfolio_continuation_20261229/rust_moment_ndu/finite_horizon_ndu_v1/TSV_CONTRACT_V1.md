# Finite deterministic NDU DAG: bounded TSV contract V1

This is a new interface, not an extension of the stationary probe. No scientific
execution has occurred. The native planner covers generation slots only. Its final
WorkControl count W is returned before the caller freezes the setup fee. A later
offline setup/value audit has separate experimental cost and cannot change choices.

## Input framing

UTF-8 ASCII subset, LF endings, exactly one final LF, no CR, blank lines, spaces,
or trailing tabs. Fields are separated by one TAB. Input is at most 2,097,152 bytes;
each line is at most 512 bytes. Unsigned integers use canonical decimal, without
leading zeros except `0`. Signed terminal ticks are `0` or a minus followed by a
strictly positive canonical decimal. Hex words use lowercase characters only.

The first four lines are:

| Line | Fields, in exact order |
|---|---|
| 1 | `HEPTA_FINITE_NDU_DAG_V1` |
| 2 | `BIND`, objective SHA, model-generation SHA, cost-schema SHA, state-map SHA |
| 3 | `PROFILE`, delta bits, rho bits, lambda bits, beta bits, M bits, R bits |
| 4 | `GRAPH`, number of layers L, number of states N, number of action edges E, initial global state id, `10000000000` |

Each SHA is exactly 64 lowercase hex characters. Each profile word is exactly 16
lowercase hex characters encoding the actual IEEE binary64 bits, not a decimal
approximation. The existing V2 profile guards and M<=4 domain are reapplied.

States follow in global-id order, exactly 0 through N-1. Layer numbers are
nondecreasing; every layer 0 through L-1 must be nonempty. For each state, write:

`NODE <id> <layer> <number-of-actions>` (the separators shown here are TABs).

For a terminal state, the layer must be L-1 and number-of-actions must be zero;
the immediately following line is `TERMINAL <id> <signed-terminal-ticks>`.
For a nonterminal state, number-of-actions is between 1 and 16; immediately follow
it with that many lines `ACTION <state-id> <local-order> <fee-ticks> <next-global-id>`.
Local orders are exactly 0 through number-of-actions-1. The target must be in the
next layer, never the same layer or a skipped layer. Each action is exactly one
deterministic count=1 successor. No probability or implicit missing outcome exists.

Bounds: 1<=L<=40 including terminal; 1<=N<=4096 including terminal; at most128
states per layer; E<=16384 and exactly equal to the actual action-record count.
The initial state belongs to layer0. Completion's 36 decisions require 37 layers.
Tick denominator is fixed at 10^10. Both fee ticks and absolute terminal ticks
are at most40,000,000,000; exact integer-to-binary64 domain comparisons establish
fee/10^10<=R and terminal-loss/10^10<=M before outward conversion and intersection.
No raw tensors, future token, model RNG state, or reference values are input.

## Native behavior

One public entry parses, validates, binds and solves this entire input under one
shared WorkControl: 30,000ms and10,000,000 checkpoint units in the frozen probe.
The counter is never reset between records, endpoints, actions, states or layers.
These are declared implementation units, not physical CPU instructions. Input read,
output transport, model-graph construction and host costs must be disclosed by the
caller; an outer process deadline still covers blocking I/O. Size admission does
not promise that every maximally sized graph completes inside the work budget.

Ticks are converted to containing F64 intervals, and monotonicity propagates both
reward and successor endpoints through the unchanged point/scalar-enclosure kernels.
For each action this yields an optimal-continuation interval. The optimal state
interval is [max lower,max upper]. Choose the largest lower bound; exact ties keep
the first local action. Propagate the value interval of the entire selected policy
separately, using its actual selected successor policy interval, not optimal value.
At the initial state, up(optimal upper-policy lower), clipped to[0,M], bounds the
finite-graph policy loss. No stationary residual formula is used.

The input digest is SHA256 of the exact original TSV bytes. Four supplied binding
words are echoed and retained; their semantic truth and the phase/budget quotient
remain the caller's independently checked responsibility. In this count=1 profile,
the true variance is zero. Beta does not create risk diversification; interval
widths for beta0 and beta0.1 need not be bitwise identical.

## Output framing

No success records are emitted until the complete result is available. A process
failure, partial output or malformed result is not a usable policy. Output uses
the same canonical integer/hex framing; F64 endpoints use17 digits after the
decimal point in scientific notation. The first seven lines are:

| Line | Fields |
|---|---|
| 1 | `HEPTA_FINITE_NDU_DAG_RESULT_V1` |
| 2 | `BIND` and the same four SHA words |
| 3 | `INPUT` and the digest of exact input bytes |
| 4 | `PROFILE` and the same six 16-digit words |
| 5 | `COUNTS`, L, N, E |
| 6 | `ROOT`, initial id, optimal lower, optimal upper, policy lower, policy upper, gap upper, final W |
| 7 | `AUTHORITY`, `DENY_ALL` |

Then for each global state in order emit
`STATE <id> <layer> <choice> <optimal-lo> <optimal-hi> <policy-lo> <policy-hi>`.
Choice is `-` for a terminal, otherwise the selected unsigned local action order.
Immediately after a nonterminal STATE, emit each local action in order as
`ACTION <state-id> <local-order> <optimal-continuation-lo> <optimal-continuation-hi>`.
There are exactly N STATE records and E ACTION records. The native wrapper returns
all intervals and choices even when the caller's numerical-gap admission fails;
it never raises the caller's gap threshold or grants execution authority.
