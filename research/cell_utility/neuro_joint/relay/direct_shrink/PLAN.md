# Is the lexical correction robust to root assignment?

Use the exposed four-wave teaching streams and the [16 history bits,
4 lexical bits protocol](../direct_lexical/PLAN.md). Keep all original
task assignments at their owners. Rotate which of the eight owners is
the root, without moving tasks between owners. Score both shared and
locally edited predictions before labels, all waves and later waves,
task-equal Brier and strict .5 hits, both traversal orders, all six
teacher panels, all roots, their mean and worst cases. Overlapping
measures do not create independent users or new test data.

## Fixed comparison

For root i define Gᵢ = (n/nᵢ) Xᵢᵀ Xᵢ from its own entire prefix and
the global counts already available at each exchange. Use Dᵢ = diag(Gᵢ).
The received lexical right hand side g comes from the identical paid
messages of the earlier protocol, including quantization at the root.
Retain every legitimate g. No method may read other owners' rows when
forming the matrix estimate.

- Reproduce isotropic and diagonal controls. The root-zero diagonal
  model with local editing was the strongest earlier deployed-budget
  lexical control on average and must be replayed numerically.
- Test solving with 4I + (1−rho) Dᵢ + rho Gᵢ for rho 1/2 (primary)
  and 1. Keep the same regularizer and honest 4-bit final quantization.
- For both positive rho also conjugate Gᵢ by one fixed random diagonal
  sign matrix (seed 902173) to preserve diagonal and eigenvalues but
  disrupt orientation. Test a paired label-permutation signal in
  the half-weight method, keeping the complete history and true local
  editing data, shuffling the lexical targets of non-root owners only
  by the existing earlier wave and original owner permutation.
- Retain earlier gradient-plus-local, local-only, root-zero best lexical
  and full pooled prefix controls. These are descriptive comparisons.
  The same-root diagonal and isotropic replays are the paired controls
  under identical constraints.

## Two budget regimes

Every policy at the same root must have identical frame lengths,
accepted exchanges, delayed rows and confirmations. First, recompute
credit for each root from the seven other owners' fresh lossless
frames. Recompute exact pending history lengths for that assignment.
Only fresh rows create credit. Charge the original schedule, upload,
distribution and acknowledgement costs. Second, give all rotations a
common per-wave credit equal to the minimum over rotations, and reserve
the maximum pending cost of that wave across all roots for a common
virtual schedule. The virtual charge includes the one-byte scheduling
fields. Charge the actual model only its actual bytes and preserve
both balances. This guarantees one common feasible timing regime even
when rotations change the frame sizes. Do not top up a failed exchange
in either regime.

Report active waves, stale waves, unpaid backlog, total and unused
bytes, actual operating costs and diagnostic costs separately. Assess
the scaled root matrix error, equation residual and lexical loss gaps
against exact pooled moments, held off the training path. Include
timings for all root solves and local edits. Derive the positive
definiteness and orientation controls. Freeze code and check two
independent, offline non-clock replays. No privacy, user demand or
foundation-model capability is inferred from this comparison.
