# Independent exact audit of the fixed B49 L1 lower bound

**Result: PASS.** The independently reconstructed rational lower bound, actual
serialized candidate objective, mandatory box-residual correction, and gap all
equal the primary report exactly. The arithmetic run took 0.534321265 seconds
wall time; its bounded supervisor took 0.606055150 seconds and returned exit 0.
No optimizer, model forward pass, native threshold probe, parameter change, or
training step was run.

The primary result and sources had already been disclosed. This is a
retrospective independent certificate audit, with the independent source and
11 input identities sealed before executing its arithmetic. It is not a fresh
test or an independently discovered candidate.

## Verified scope

The verifier directly decodes binary64 words with integer operations. It
reconstructs all 792 domains from the retained native sigmoid boundary words,
using the original acceptance margin 2^-20 and separately the stricter internal
solver margin 2^-19. It derives the 1,018 affine inequalities from the actual
hidden vectors and original head, instead of trusting the producer's rounded
optimizer matrix. The stored exact domains and internal right-hand sides agree.
The boundary table's probe and original seal identities are checked; the native
boundary probe is not re-executed in this audit.

The 49 original and candidate coefficients match `network.w2[3]` and
`network.b2[3]` in the retained full model JSON artifacts. Their exact differences
have 12 nonzero coordinates; all 4,275 protected network words are unchanged.
The candidate satisfies every original-margin inequality, the L-infinity bound
16 and L1 bound 128. It does not satisfy every stricter internal-margin
inequality after serialization; this distinction remains explicit.

For every nonnegative retained multiplier y, the bound

    -b^T y - 16 sum_j max(0, |(A^T y)_j| - 1)

is a valid weak-duality lower bound for minimizing L1 over the fixed box and
affine inequalities. The residual penalty is necessary even though the
floating NNLS stationarity residual was displayed as zero. The audit computes
it exactly and never requires a floating dual-feasibility tolerance.

| Quantity | Display only; exact fractions are in AUDIT.json |
|---|---:|
| Rigorous lower bound L | 4.06960242138376 |
| Actual candidate L1 upper bound U | 4.0697250816335755 |
| U - L | 0.00012266024981554807 |
| (U - L) / U | 0.00003013968937830872 |

Thus the candidate's L1 cost is at most approximately 0.003014% above this
lower bound when normalized by its own cost. This does not prove minimum L0,
the globally best neural policy, or NDU/net-market optimality. The linear
envelope is a declared sufficient action constraint class, not every possible
native sigmoid decision program. The candidate's actual native 792-state
quality qualification is separate evidence and was not rerun.

## Reproduction and identity

Run `audit.py ABSOLUTE_DIRECTORY PLAN_SHA256` with the original input paths
available. The code uses only Python's standard library. All input sizes and
SHA-256 digests are pinned in PLAN.json and checked before and after evaluation.

- Plan: `06013ac5e5d31a0f751fb7ed1977561711aad930df461103f31afa1fb19e5b7d`
- Independent source: `cb7937cb8d3f58a259bdec9badb3d13ac540818b97b1801c4eee80c366327cde`
- Audit: `c9d92cda81c6d3c275b073daf63de8689b9faf443c660a3a0f5e4ae268ebbe15`
- Original mathematical producer: `wsp_belief_l1_bound_20261204/THEOREM.md`,
  PLAN.json, output/WITNESS.json and output/RESULT.json, individually pinned.
- Actual candidate source: `neuron_audit/fit53_b49_safety_20261204/`, including
  CONSTRAINT_INPUTS.json, thresholds.jsonl, LINEAR_SYSTEM.json and actual head.

The complete stdout, empty stderr and EXECUTION_RECEIPT.json retain the observed
execution rather than inferring success from the existence of a candidate file.
