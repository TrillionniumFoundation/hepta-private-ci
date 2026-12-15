# One shared Q147 candidate on two fixed development graphs

The registered native operation accepted **one shared checkpoint** on both
original graphs. It used one QR proposal, one Q147 add and one aggregate
transaction decision after both complete value gates. This closes the previous
gap between two individually improved models and a single model satisfying
both registered sufficient families.

| Development graph | Root gain | Positive / equal / negative states | Changed actions |
| --- | ---: | ---: | ---: |
| IID_000, 803 states | 0.055801573485677027 | 12 / 791 / 0 | 5 |
| IID_001, 510 states | 0.011432723008256523 | 6 / 504 / 0 | 3 |

The single candidate SHA-256 is
`d2fe28fb258cacd9f64ddc2b1cf8693fb279cca5602ab35ff13f05d58ea60770`.
Its complete serialized checkpoint has 384,677 bytes. The original parent and
norm anchor remain
`cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b`.
These are previously seen development graphs, not held-out results.

## What the operation guarantees

The native implementation prepares each original graph from its own complete
forward pass and exact parent values, derives the same deterministic safe-BFS
goal used by the separate strict operation, and preserves all 424 source rows
and 426 memberships. Joint rows are deduplicated only by their complete 148
F64 words. Ordered graph maps and every original membership remain committed.

The solver reads numerical P+: each already upward-rounded semantic P RHS is
strengthened by exact 2^-30 and rounded upward again. It proposes a single
147-coordinate update. The actual stored delta must satisfy every original P
row and the original stored norm ball. Exact P+ feasibility is diagnostic,
not an acceptance requirement.

For this result, original P has no negative row and its minimum exact stored
slack is approximately 9.313191641914697e-10. Five P+ rows have tiny negative
slack, with minimum approximately -3.4104240088313566e-15; these are retained
and do not substitute for the original semantic gate. The stored squared
distance is approximately 0.03639586139196551, against squared radius
0.383809025076494, using about 9.4828% of that budget.

Both gates use the identical materialized checkpoint. They require every
state value to be nondecreasing and each root gain to be strictly positive.
Only then is one aggregate acceptance returned. A confirmed ordinary
rejection still evaluates the other gate and restores the complete parent;
planning abstention and transport UNKNOWN are not called full transaction
rollback. Manufactured controls cover those other branches separately.

## Actual verification and cost

The single registered attempt returned `PASS_REGISTERED_MECHANICAL_QUALIFICATION`
and `ALL_GRAPHS_ACCEPTED_ONE_SHARED_CANDIDATE`. All 26 calls were retained:
six pre-NN/DP/QR native refusals, one actual shared transaction, one captured
pure-owner replay, and eighteen pure-owner semantic refusals. Each native
refusal exited normally with code 2; each semantic refusal exited normally
with code 1. No panic, signal or timeout was counted as a refusal.

Native work was 1,313 hidden rows, 2,626 complete four-output head rows, four
exact policy evaluations, one QR and one ISA. Independent integer RNE64 and
Fraction checks verified all original and candidate Q scores/actions, four
complete policy evaluations, original P, P+ strengthening, actual stored
parameters, both safe families and positive-path lower bounds. Independent
hidden, exp and QR calls were zero. Retained H/B words were required to match
the new native traces.

Complete actual cost was **2.919290 CPU seconds**: owner 2.056623 plus waited
children 0.862667; owner main wall was 5.903172268 seconds. Source staging CPU
was included in that same owner process; its pre-main wall is reported
separately. The native scientific subprocess used 0.199861 CPU seconds. The
full qualification cost also includes controls, all reference calculations,
request copies, input checks, cleanup and bulk evidence hashing/readback.

The input join was a separate pure format operation, 0.050412 CPU seconds,
preserving all original gate fields and all 24 retained input files. A fresh
remote namespace cost 0.012223 CPU seconds. Two initial source writes failed
with an absent parent directory before publication; they were retained and
did not execute science. One later stdout read encountered an SSH disconnect;
the already completed original result was read without rerunning the process.

Pure evidence extraction and complete archive verification cost another
5.465014 CPU / 5.738602342 wall seconds, with zero model, DP, QR or edits.

## Build evidence and publication revision

All source-build attempts are retained. Cumulative build CPU, including the
initial formatting operations and three failures, is 139.045058426 seconds
against the fixed 145-second allowance. The final build completed both
Clippy gates and both release links. The 172 native tests passed under the
unchanged native source binding in build v1. Thirty-four unchanged pure-owner
tests passed in v2; one refusal-order assertion was corrected and passed in
v4. These exact reused receipts are not described as a new complete test run
on the final source inventory.

The frozen qualification inventory is
`68eb241136dd3f1a780395ad0fd76f6025151ac4544632ec5b734f683ed1e016`;
the native named-source binding is
`413c22c111d0429348232bfa75715afa24bd788465ced6c6bad7edce6b5d3f6e`.
It is not a complete Runtime execution closure. Before publication, four
Rust files received only the repository-required license/module comments;
`PUBLICATION_COMMENT_ONLY.patch` and the exact suffix-equivalence record
separate this publication revision from the frozen qualification bytes.
The numerical native binding is unchanged. Natural full Runtime CI is a
separate gate; the two async durable tests are not executed by the small
pure-owner harness.

The extracted checker and manufactured tests can be replayed with the locked
Rust toolchain from `qualification/owner_bundle`. The native crate's own
tests remain under `crates/weight-program-native`. The full actual request,
checkpoint, graphs, H/action/value arrays and executables are private and are
excluded from Git. Their complete 155-member evidence archive has SHA-256
`4ba1bf2ba0358c96aac4bffe9d6740cc319d3d73a994bcda860ef3c3e0fdeb66`,
37,734,352 compressed bytes and 181,595,933 bytes of recorded members.

## Limits and stack

This change is stacked on PR #320 at
`ac368109dd8d3c178bccc53b4c2dff202ef70277`. It does not merge the separately
qualified ACT cube, NDU path crate or batch19 branches. Their later combined
source tree requires a common binding and related gates.

The objective is the fixed six-tick stored-dyadic additive graph law.
Checkpoint hashes and complete byte bindings do not establish graph/feature
producer authenticity, a physical market law, financial Call/Put semantics,
general NDU optimality or unseen-model quality. The same checkpoint is now
available for a separately registered unseen-graph comparison; that future
comparison is not included here. No model was activated, no MCP service was
deployed, no production pointer was changed, and no broker was contacted.
