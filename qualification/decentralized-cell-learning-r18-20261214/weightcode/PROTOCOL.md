# R18 independent WeightCode SCAN replay and mechanism audit

Frozen before this task runs the released program or scores its checkpoint.
Date: 2026-12-14. This is a separate experiment from the R18 ridge gates.

## Question and fixed material

Does the released, executable weight program reproduce its claimed model and
held-out SCAN predictions in an independently operated environment? Which
changes and structural assumptions explain the gain? This is a reproduction
of a public checkpoint and a supplied rule, not a new discovery run, an online
user trial, a model trained from scratch, or a universal replacement for BP.

Pin Gen-Verse/WeightCode commit
`297c24db4b63c09a78d3552ac5f90865eaf95c9a`, tree
`554c809685c73b0fad6467cc3ec28968e4b3ca67`. Verify every fetched package file
against this Git tree before importing. Keep the upstream MIT notice.
Do not rewrite upstream sources, including their historical future imports.

The upstream example pins Hugging Face Boom5426/WeightCode revision
`4c27541829737b8a4c438634d12792043409706d` and SHA256SUMS SHA256
`31edb7a83866bb9950e527a8f2d7d55826089a75552f1a34efa6a8247faba0e4`.
Use instance `ncc5c260f`, session `s9be29c2c302e4daa`, and the original SCAN
raw files and split reconstruction. No new random split or example filtering.
The held-out array identity is
`32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`:
2,568 new commands and 1,000 old commands. These are the authors' published
test rows, already reported in a paper; they are not a new blind test for us.

Published program SHA256:
`b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`.
Base canonical parameter identity:
`9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc`.
Claimed child canonical identity:
`6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`.
Array identity is the upstream sorted-name/dtype/shape/C-bytes hash, distinct
from a ZIP file hash. Preserve both where applicable.

## Fixed execution and controls

1. Read and hash-check the released program before execution. It reads public
   weights, the supplied grammar and allowed experience, then returns three
   tensor deltas. It enumerates grammar inputs and runs forward probes. Those
   computations are real construction cost; the three external score checks
   in its historical session do not count all internal probes.
2. Run the upstream SCAN reproduction once, without a language-model call.
   Preserve the original program's 300-second child wall limit and recorded
   edit constraints. The upstream hash-pinned published-program runner may
   be used in an isolated task-owned cloud runtime; report its actual isolation
   field. Do not claim a hash check proves arbitrary external code safe.
3. Record exact child identity, scalar changed-weight count, array names,
   shapes and dtypes, and the complete original output. Compare new/old
   exact-match counts and retention to the paper. Any mismatch remains a
   result, not grounds to alter the code, the split or the tolerance.
4. A separately frozen diagnostic driver may save every original and edited
   prediction and add three component controls: embedding row only; output
   weight row plus bias only; and embedding plus output weight row with the
   original output bias. The full program is never rerun to tune a control.
   All controls use the same 3,568 rows. They are mechanism diagnostics, not
   independently selected models or additional independent samples.
5. For jump-free inputs the changed input embedding cannot affect the hidden
   representation; the changed output row can still overtake an old winner.
   Derive and check the exact finite-row margin condition, including the
   actual first-index tie rule, rather than assert unconditional retention.
   A grammar-wide or counterfactual check is reported separately from the
   held-out paper test, and cannot become a new generalization denominator.

## Accounting, resources and failure handling

Use HeptaRuntime Colab/Kaggle CPU with a fresh evaluate/plan and a distinct
request identity. Do not resubmit any earlier unresolved R17 request. Cap
the complete initial replay at 900 seconds and 128 MiB of retained output;
record setup/download, program construction, evaluation, serialization, total
parent/child CPU and wall separately. If the available provider cannot meet
this contract, retain that observation before selecting another documented
execution route. Do not silently loosen original numerical or edit guards.

The initial experiment is a correctness reproduction, not a speed comparison
with BP. The authors' original discovery time, API calls and pretraining are
not performed here and are not zero costs. A later matched BP experiment
would need another protocol, matched information, architecture, quality and
retention, plus full construction/search accounting.

Freeze the driver and exact dependency manifest before any numerical run.
Use create-only run outputs; retain failures, refusals, timeouts, raw logs and
partial results. Do not select a successful repetition or hide a lost run.
No paid API call, production model adoption or Chain reward is part of this
experiment. Publish the proof, source references and actual observations to
the existing research branch, with upstream attribution.
