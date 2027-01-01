# Gaussian 33×33 fixed-pairwise profile R1 — source candidate

This directory is a new explicit closed Core v9 specialization based on Hepta
`4959d90065628ef211531e7272e74d4f980d11b3`. It is **not installed or qualified**.
The already frozen Gaussian `math.fsum` host experiment is unchanged.

The 16-function complete graph has two borrowed-buffer entries: `gp_seed` and
`gp_step`. It retains the original six-function R50 scalar closure. Only the
existing exact `add64` and `mul64` native leaves receive the original SSE2 ABI
adapter. Division is a new 52-round integer Core routine restricted to positive
normal operands with a normal RNE result, including the exact below-normal midpoint that rounds to minimum-normal. There is no new floating opcode, DIVSD,
FMA, generic float lowering, or silently changed service option.

Files for a future isolated compiler checkout:

- `hia_binary64_gaussian_pairwise.py`: new explicit profile module.
- `hia_binary64_gaussian_pairwise_reference.hepta`: complete pinned graph.
- `BINARY64_DISPATCH_R1.patch`: only adds the new selection to the original
  `hepta/hia_binary64_profile_dispatch.py`; both existing selections are retained.
- `hia_binary64_profile_dispatch.py`: full candidate only for byte comparison,
  not permission to overwrite a moving upstream file.

`generate_reference.py` renders source text from the exact original scalar
reference; its actual source-only result is in `MATERIALIZATION.json`.
`static_step_bound.py` counts source blocks and combines proved loop bounds;
`STATIC_STEP_BOUND.json` is its actual static result, not a VM measurement.
The conditional bounds are 2,606,801 ticks for seed and 7,328,998 for a step,
with one 43,560-byte local scratch allocation. The numerical and ownership
assumptions are spelled out in the two accompanying Chinese specifications.

`pack_model.py` is an authored, **unexecuted** literal-packing helper for the six
original rule files and three allowed prior pairs. It performs no filtering or
weight renormalization; actual input preparation still needs a frozen protocol.
Its identity is a content binding, not owner authority.

R0 remains unchanged. R1 adds one pre-rounding minimum-normal boundary branch,
keeps the other 15 functions byte-for-byte, and changes the explicit selection.
Observed R1 checks so far: Python AST, source materialization and static block
count arithmetic. Original scalar bytes are unchanged. The original R0 2,363
shape assertions and rule checks are prior static evidence, not a rerun of R1. These checks do not substitute for the official HIA parser,
ownership checker, compiler, VM, native refinement or a complete returned frame.
All those new execution counters are **0**.

The fixed 4959 AgentService does not forward `binary64_sse2`. This candidate
therefore does not claim that a service/context flag is already usable. First
freeze and review a new direct compiler-only envelope; future service support
requires an explicit separately reviewed contract/installation change. HIA
code ownership and current business state/observation authorization remain
different contracts.
