# HeptaTorch

## Checkout build with the Int64 argument-order correction

`make unified3397-runtime` reconstructs the current 3,397-function HIA candidate
and builds two fresh native images with the fixed compiler and linker.
Both actual builds pass: all 29 compilation units and all 94 compared products,
including executable modes, match. The source is `a38b5f15071959f8b092a04730012ce0266d1ab084c535908c036c7749305569`;
the native image is `37a0ae3f3efbc56c7343628eefe16fc4e7feaa8ba4e0c40f97f25c65c7bd95b3`.
The [build guide](docs/building-joint3397.md) gives the source-only command,
required tool identities, output locations and the exact verification scope.

The change restores the original Int64 argument handler for ranks zero through
four while retaining the existing descriptor route for higher ranks.
The complete source inverse preserves the other 3,396 function bodies.
Numerical regression for this new image is tracked separately from the
[earlier 64-case qualification](reports/combined3397_original64_scoped_r150_v2/qualification.json),
which belongs to source `dd5b20e3…` and native image `e60c66ed…`.
Function counts describe HIA implementation size; upstream PyTorch operator
and subsystem acceptance remains recorded in
[the full acceptance ledger](compatibility/full-acceptance.json).

## Checkout-only 3395-function candidate

`make unified3395-runtime` reconstructs the integrated HIA source from the
checkout and builds two fresh native images with the fixed compiler and linker.
The complete 825-input source chain and both 29-unit builds have executed;
all 94 native products and modes match between the two builds. See the
[build guide](docs/building-joint3395.md) for tool identities, output paths and
source-only use.

The original 16-case F32 check has four tanh-backward rounding failures on this
image. The [complete failed execution and exact diagnosis](tools/reviews/f32_tanh_backward_rounding_v1/README.md)
are preserved while its corrected successor is implemented and tested.
This candidate has a separate build entry; full upstream and subsystem
qualification remains open.

## Reproducible current training build (2026-12-17)

Build the integrated native runtime with
`make rankn-runtime RANKN_PROFILE=typed_training2971` and the pinned stack
compiler and Image16 linker. The [complete source profile](tools/current_runtime/typed_training2971_v1/README.md)
reconstructs all HIA source from the checkout, compiles 56 units and links native
machine code. Two actual cold builds reproduce all 174 compared source/native
products. The 28 earlier explicit profiles retain their exact identities.

This successor adds F64 partial backward to the corrected Half/BFloat16,
typed-view and F64 matmul-input runtime. The existing command58 commits gradients
from completed nodes before returning an error result; it now matches the
observed Torch error-time effects for its supported F64 graphs. Command57
retains its existing atomic rollback contract.

| Same-image execution | Population | Frames | Complete Owner endpoints |
| --- | --- | ---: | ---: |
| Partial backward, strict actual Torch state comparison | 44 original + 20 error/retry/shared-input cases | 5,896 | 11,792 |
| Atomic backward regression | 44 cases | 4,288 | 8,576 |
| Admission, suffix, rollback and F32 controls | 6 cases | 55 | 110 |
| F32 two-layer network and SGD | 3 backwards, 6 updates, 18 forward stages | 234 | 468 |

All observed fields and byte comparisons in those scopes pass. The three F32
losses are 8, 3.082275390625 and 1.2521471977233887 in both the native process
and the fresh fixed-Torch process. The [qualification record](reports/typed_training2971_v1/qualification.json)
contains exact identities, complete compressed reports, unchanged-test inverses
and source refusal controls. The previous [2962 qualification](reports/typed_training2962_v1/qualification.json)
retains its separately executed 326-case combined-image matrix.

Work continues on the true typed-view to ordinary clone/backward bridge,
retained gradients on views, expanded-view gradients and a one-ULP F64 tanh
numerical difference found in a new 92-case nontrivial-value population.
Full upstream and subsystem acceptance remains incomplete; the default profile
remains `integrated1409` until its complete promotion gates pass.

## Combined native triangular writes and true views (2026-12-15)

The **2350-function HIA candidate** now cold-builds twice from the exact retained
2330 parent. Every one of the 133 products in each build is identical. Its source
is `2b48bb6dfd8b71a9f0bb8eea3e2b19c95aed34873c42d9a8db4618193688cf2a`;
its native executable is
`f9e3001839932a2938efe893b2e62e23e7bfc0fcaa99dc8d042f2a80fc26896e`.
The composition adds native overlap-aware triangular writes and the unchanged
three-function true-view constructor, preserving every inherited non-router
function. Full source inversion recovers the complete original2330 source.

A separate [complete default-parent reconstruction](reports/triangle_write_with_views2350_v1/default-ancestor-build.json)
has now passed. The original historical coordinators rebuilt the full2330
ancestry and both2350 cold images; the unchanged final reader checks all
1,351 bound files and31 original reports at the outer level, together with the
complete recursive parent records. Across the declared ancestor and current
builds, 11 native builds retain467 compile/link processes and1,445 products.
The final source and executable match the identities above exactly. This
build result preserves the first environment-warning failure separately and
does not claim a new numerical execution.

The same executable has passed all **48 original public-write protocol cases**:
241 frames, 240 complete Owner observations, 48 stale-handle rollbacks, exact
returned destination identity, shared Version changes, and no additional public
retain. The [initial local record](reports/triangle_write_with_views_v1/initial-local2350.json)
binds those observations and the complete355-file paired-build readback. This
public protocol gate contains no numerical oracle. The unchanged full **6660-case
actual-reference differential** has now passed: 6,588 successful writes and72
reference-matched refusals, with zero bounded or diagnostic differences. All1,008
previously open successful diagnostic cases now match. The
[complete native review](reports/triangle_write_with_views_v1/native6660-complete-review.json)
reinvokes the original comparator for every row, independently recounts every
outcome, and binds 52,942 frames, 46,753 Owner observations and13,375 rollback
frames to this same image. The complete pure reader now passes all 69,069
original files and reconstructs 32,681,469,072 logical Owner bytes. Both complete
private-copy integrity controls reject their single changed physical-data or
counter file, with the other 69,068 files unchanged. Final source/product
readback is identical to the pre-execution proof. The
[complete local qualification](reports/triangle_write_with_views_v1/local-qualification.json)
binds every actual phase and all five byte-verified saved evidence files.

The same executable also passes the
[complete original strided216 gates](tests/triangle_write_with_views_strided_v1/README.md):
216 actual constructions, 42 geometry/lifetime controls, 12 explicit AD refusals,
2,912 frames and 3,269 whole-Owner observations. Its separate pure reader consumes
all 5,476 original files and 2,285,109,456 logical Owner bytes. The
[original results](reports/triangle_write_with_views_v1/strided216-local-qualification.json)
and [complete archive verification](reports/triangle_write_with_views_v1/strided216-library-verification.json)
retain the original comparison and lifetime predicates on this exact image.

The same 2350 executable has also completed these original regression groups.
Every row below records a new execution and complete reading of its retained
evidence; prior image results are not transferred.

| Original group | New same-image execution | Complete qualification |
| --- | --- | --- |
| Original76 | 76 cases, 82,503 frames and 481,580 original assertions; all 2,589 captured complete Owner files read | [Original76](reports/triangle_write_views_original35_v1/original76-index.json) |
| F32 | 17 original numerical cases and all original/extension controls; 33 sessions, 8,194 frames and 2,624 complete Owner files | [F32](reports/triangle_write_views_original_f32_v1/index.json) |
| Sum32 | 32 cases, 626 events, 64,415 frames and 460,075 original assertions; every two-endpoint Owner predicate replayed | [Sum32](reports/triangle_write_views_original35_v1/sum32-index.json) |
| Live32 | All 32 original historical trajectories, 2,132 frames and 4,264 complete Owner comparisons | [Live32](tests/triangle_write_views_live32_v1/observed-local2350.json) |
| Bool27 | 27 original numerical cases, 36 native sessions, 6,099 frames and 12,198 full Owner endpoints | [Bool27](reports/triangle_write_views_original_historical_v2/bool27-index.json) |
| Integral24 | 24 original numerical cases, 260 reference events, 29 native sessions and 29,008 full Owner endpoints | [Integral24](reports/triangle_write_views_original_historical_v2/integral24-index.json) |
| Resource7 | Seven original resource cases, three actual OOM recoveries, 378 frames and every original captured Owner/resource predicate | [Resource7](reports/triangle_write_views_original_resource7_v1/local-index.json) |
| Base270 | 270 fresh actual PyTorch cases and 270 native sessions; 13,076 compared values, 284 frames and 568 complete Owner snapshots | [Base270](reports/triangle_write_views_base270_v1/observed-original270.json) |
| Logical147 | 147 original cases, 150 native sessions, 3,141 frames, 6,396 assertions and 273 complete captured Owners; includes two actual OOM recoveries | [Logical147](reports/triangle_write_views_original_logical147_v1/local-index.json) |
| AsStrided16 | All 16 original cases, 1,920 frames, 10,272 assertions and 176 complete captured Owners | [AsStrided16](reports/triangle_write_views_original_asstrided16_v1/local-index.json) |
| Cat4 | Four original packets, three complete successes and one retained expanded-capacity control; all eight complete Owner endpoints read | [Cat4](reports/triangle_write_views_original_cat4_v1/local-index.json) |
| Current35 | 35 fresh actual PyTorch cases, 6,344 native frames and 2,590,274 numerical comparisons; all 6,322 recorded structures and complete wire replayed | [Current35 replay](reports/triangle_write_views_current35_replay_v1/observed-complete-journal-replay.json) |
| Metadata10 | All ten original metadata recipes, 791 frames, 814 assertions and 176 complete captured Owner archives | [Metadata10](reports/triangle_write_views_original_metadata10_v1/local-index.json) |
| HalfLogical264 | All 264 original cases, 5,484 frames, 23,260 assertions, 52 packet controls and six actual allocation recoveries | [HalfLogical264](reports/triangle_write_views_original_half_logical_v1/local-index.json) |
| HalfTransactions12 | All 12 original cases, 180 frames, 666 assertions and 12 complete mapping snapshots across six refused transactions | [HalfTransactions12](reports/triangle_write_views_original_half_logical_v1/local-index.json) |
| Generator131 | All 24 actual reference, 11 native, 59 ABI and 37 dispatch cases; 4,035 persistent frames; independent replay of all 49,487 original files | [Generator131](reports/triangle_write_views_original_generator131_v1/actual-qualification.json) |

Sum32's independent reader consumes 19,247 complete Owner files and
13,419,163,248 logical Owner bytes, including all 128,830 frame endpoints and
2,621 ordinary error rollbacks. Live32's complete source, historical inputs,
actual native captures and initial pre-native CLI failure are preserved in
[the byte-verified Library archive](reports/triangle_write_views_live32_v1/library-preservation.json).
These numerical executions retain the explicit provided2330 parent route.
The separate complete default-parent reconstruction above has now verified the
same source and executable. Bool27 and Integral24 preserve their exact historical
dtype-refusal failures under the unchanged original outer contract. The complete
original35 corpus and default-runtime promotion remain unfinished. The separate
[current35 execution](reports/triangle_write_views_current35_v1/observed-current35.json)
has also passed all35 fresh actual PyTorch cases,6,344 frames,2,590,274 numerical
comparisons and its unchanged original report and Owner checks. Its additional
[independent journal reader](tests/triangle_write_views_current35_replay_v1/README.md)
now passes all6,322 recorded structures,12,688 endpoints and every original
request/response byte; both complete private-copy integrity controls are rejected.
This replay reconstructs the saved84-word structures and identity projections;
it does not reconstruct heap payload bytes absent from the original journal.
The original283 absolute optimizer-state Version differences and graph-retention
OPEN observation remain preserved. The
[Resource7/Logical147 raw archive](reports/triangle_write_views_original_resource7_v1/resource-logical-library-readback.json)
and [current35 raw archive](reports/triangle_write_views_current35_v1/complete-library-receipt.json)
have completed full Library byte readback.

The [independent combined-image workflow](.github/workflows/hia-triangle-write-overlap.yml)
rebuilds the pinned toolchain and entire2330 historical parent, cold-builds2350
twice, creates a fresh private PyTorch reference, and requires all6660 original
native comparisons, raw replay, both private-copy integrity controls, all48
public probes, the complete original216 strided-construction and lifetime gates,
and complete final source/product readback. The added stages retain their actual
command EOFs and bind all original6660 and216 inputs to one image through
[the combined CI reader](tests/triangle_write_with_views_strided_ci_v1/README.md).
Its complete [official run49639938635](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49639938635)
has now succeeded at source commit`149e5750bbce0688dfd258a80c75b8a23d48116a`.
Every build, actual-reference, native, pure-readback, integrity-control, combined
binder and artifact-upload step succeeded. Complete artifact preservation is a
separate ongoing task. The first failed native compile and every bound input were
retained; the corrected layout removes only proven-unreachable blocks while
preserving all reachable rank, dtype and shape predicates.

The separate **2326 true-view image** has completed
[independent CI49615497333](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49615497333).
All216 actual constructions, original lifetime controls, 2,912 frames and 3,269
Owner observations pass; its pure reader checks 5,451 files and 2,285,109,456
logical Owner bytes. [The official record](reports/rankn_strided_view2326_v1/independent-complete-ci.json)
keeps this construction qualification separate from triangular-write execution.
The [complete official archive closure](reports/rankn_strided_view2326_v1/independent-ci-library-closure.json)
checks all 26,666 original archive members and all 7,393 explicitly bound inputs,
including the recorded system-Node copy mapping, after saving all 13 parts.
Whole-PyTorch acceptance and full original35 promotion remain **HOLD**.

## HIA strided gradient layout and Version fixes (2026-12-15)

The **2398-function HIA successor** fixes two observed direct-strided-autograd
gaps: first-gradient layout for zero-stride singleton axes, and backward through
a geometry-only view after a shared Version mutation. Four new native HIA
functions implement the layout check and compact gradient copy. Every other
parent function and the original numerical and Owner predicates remain bound
through complete source inverses.

[The full qualification](reports/rankn_strided_autograd_fix_v1/local-qualification.json)
passes all 2,260 fixed actual-reference cases and 9,040 backward calls:
the original 2,088 cases across ranks 5–64, 112 singleton-layout cases, and
60 detached-alias mutation cases. Complete raw replay and six independent
changed-evidence controls pass. The runs retain 63,863 frames, 93,436 complete
Owner observations and 24,945 rollback frames; the pure readers consume
122,465 original files and 65,314,006,464 logical Owner bytes. The eight original
2394 layout mismatches and its 240 mutation-related backward refusals stay in
their original diagnostic records.

Both cold builds reproduce all 136 products across 43 units. The complete
reader binds 357 files, nine reports, 272 products and 88 native processes to
source `99e4dcf62a115bd1fc757d97c4250f712562e8f523f0a11d7cdb93724412bb5d`
and ELF `28239c489fee5664dc6d66b98a3b5a4641585228ca3787ede28e8fa8bb8aab95`.
This local qualification uses the explicit `provided_exact_2394` build route.

The [independent default2398 CI](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49742668118)
has now succeeded at source commit `e4ea73b4a6227f464f04b61dcf9303f30f861630`.
All 36 official steps completed successfully, including the full historical
parent and tool reconstruction, both cold images, all 2,260 fresh actual cases
and 9,040 backward calls, every original complete Owner reader, six integrity
controls and both resource gates. The final default-build reader checks 2,043
files and 51 reports; the joint qualification binds 4,038 complete files.
[The official observation](reports/rankn_strided_autograd_fix_ci_v1/independent-complete-ci.json)
and [complete reference preservation](reports/rankn_strided_autograd_fix_ci_v1/complete-reference-library-receipt.json)
record the actual results. Full native/build/control archive preservation is
tracked separately by the 33-part workflow.


The same image passes [four original allocation recoveries](reports/rankn_strided_autograd_resources_v4/local-qualification.json).
A separate [matched clone resource contrast](reports/rankn_strided_autograd_resources_v5/local-qualification.json)
also passes: with three free Storage rows, the canonical control succeeds;
the otherwise matching zero-singleton-stride case reports real allocation
status 3, preserves the entire committed Owner and pointer, and recovers from
the identical request after its original kernel limit is restored and pressure
released. Complete replay checks all 79 frames, 71 Owner observations and
24 retained kernel process files. This tests the changed clone allocation
context; the exact intermediate failure instruction is not instrumented.

[Implementation and scope](tools/current_runtime/rankn_strided_autograd_fix_v1/README.md)
remain F32 direct contiguous leaves at ranks 5–64 with the explicit finite
shape limits. Chained differentiable views, other dtypes, higher-order graphs,
full inherited runtime integration and whole-PyTorch acceptance remain open.

## HIA direct-leaf strided autograd (2026-12-15)

The new **2394-function HIA candidate** implements F32 direct-contiguous-leaf
strided autograd through native opcode60015. Both cold builds contain all136
products with identical bytes across43 compilation units. The
[complete image admission](tests/rankn_strided_autograd_build_v1/README.md)
checks356 bound files, nine reports,272 paired products and88 native compile/link
processes for source `896cacbabece358c5d29f19b4e779f5ec45877cacedd846ca1c3dcbd419f00b3`
and executable `7e9295ced3f48f46d6d7dcb6c18749dbc0b2904c9063403fac5d919aa3329b4c`.
The unextended2350 image is rejected by this admission. The new native implementation
has now completed all2,088 fixed cases and8,352 actual backward calls with zero
differential mismatches. Its original132 processes produce58,635 frames,
85,664 complete Owner observations and22,993 full rollback checks. The independent
reader consumes all113,381 original files and59,881,191,936 logical Owner bytes;
both deliberately changed evidence copies are rejected by the unchanged reader.
The [complete native qualification](reports/rankn_strided_autograd_v1/local-qualification.json)
retains the exact population, raw process EOFs and all original predicates.
This qualifies canonical contiguous F32 leaves at ranks5–64. Chained differentiable
views, noncanonical singleton-axis gradient layouts, shared-Version mutation
compatibility, additional dtypes and the inherited full-runtime regression remain
open for this2394 image. Separate fixed
[leaf-layout112](tests/rankn_strided_leaf_layout_v1/cases.py) and
[shared-Version60](tests/rankn_strided_version_v1/cases.py) populations retain the
new reference investigations for a separately qualified successor.

The [complete local raw archive](reports/rankn_strided_autograd_v1/library-verification.json)
has now completed whole-file Library readback, retaining341,185 original paths,
all native and pure observations, both changed private copies, complete cold
builds and the actual2088 reference. Its explicit private interpreter dependency
remains separately saved.

The same2394 image also passes four actual allocation refusals under a recorded
child address-space limit, complete Owner and pointer rollback, restoration of
the original kernel limit, and byte-identical request recovery on the same child.
The recovered gradient state equals the retained actual PyTorch result. The
[resource qualification](reports/rankn_strided_autograd_resources_v3/local-qualification.json)
and [complete preserved raw attempts](reports/rankn_strided_autograd_resources_v3/library-preservation.json)
retain both earlier harness failures and every final process, kernel record and
Owner. A fifth case documents this image's explicit changed-Version refusal and
successful view reconstruction; it does not establish PyTorch mutation equivalence.

The new [fixed F32 rank5–64 reference](tests/rankn_strided_autograd_v1/REFERENCE.md)
has completed2,088 actual PyTorch view constructions,8,352 backward calls and
2,088 gradient clears. All actual calls succeed, including the fourth backward
after a third call with `retain_graph=False`. Complete raw replay and private
environment checks pass before and after execution. The population retains
overlap, zero strides, empty tensors and views outside the leaf's logical span.
These actual reference observations are compared against the separately executed
native HIA gate above; neither side uses host-computed substitute gradients.
The [complete saved reference and Library readback](reports/rankn_strided_autograd_v1/reference-library-preservation.json)
retain all actual observations and processes, with an explicit pinned dependency
on the separately saved full private PyTorch environment.

## Common native forward, autograd and training (2026-12-15)

The common **2322-function HIA image** now passes actual-reference comparisons
for all 4,944 triangular-forward cases, 1,318 triangular-index cases plus 50
separate mathematical boundaries, and 906 triangular-autograd cases with 3,624
backward calls. Complete raw replay binds every frame and whole-Owner state to
this exact executable. The same image also passes all 492 original training
cases, 422 original backward/family cases and the 56-case public optimizer
`step()` gate. The original atomic mode-0 comparison still records 36 open
namespace differences.

[The common-image qualification](reports/triangle_integrated2322_v1/README.md)
binds the complete original reports, actual allocation-failure recovery,
changed-evidence controls and final full build recheck. Both cold builds have
all 133 products identical. The source is
`c557f392d5e0c56e37fe03296dc1d8cbe579f54ab4a15e1106dafd7283fea60e`;
the executable is
`e478f549d4523d93fb04b4aaaad94e8a47d3e9551a2bc57d717583cc9971a44d`.

The [genuine backward-to-owned-SGD population](tests/triangle_owned_training_v1/README.md)
now passes all 48 actual four-update trajectories: 192 genuine backward calls,
192 native updates and 240 no-gradient steps. Every parameter, gradient and
momentum snapshot matches actual private PyTorch. The
[F32 public step entry](tests/triangle_owned_training_public_v1/README.md) also
passes all 432 successful Python `None` returns, full original raw replay and
a changed-return-claim control. The common image's [independent default-history CI](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49600664481)
has completed successfully. Full-runtime promotion remains open.
Whole-PyTorch acceptance remains HOLD; native function counts are composition
identifiers rather than a coverage percentage.

## Native triangular indices and common-image CI (2026-12-15)

The new **2313-function HIA image** adds CPU Int64 `tril_indices` and
`triu_indices` with constant-time counting and output-proportional coordinate
generation. On this exact image, all 1,368 declared local index cases, all
4,944 inherited triangular comparisons and all 492 original training cases
complete successfully, with full recorded Owner and transport replay. Index
allocation pressure includes six actual failures and same-child recovery.
[The complete local record](reports/rankn_triangle_indices2313_v1/README.md)
preserves every original report and distinguishes mathematical index expectations
from retained actual references for inherited operations.

[Independent index CI 49585335016](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49585335016)
has completed successfully with fresh private PyTorch references and full
historical reconstruction. All 1,318 actual index comparisons and 50 separately
classified mathematical boundaries pass, as do complete native replay, real
resource recovery, private-environment checks and the complete build reader.
Its [official record](reports/rankn_triangle_indices2313_v1/independent-ci.json)
also binds 906 freshly collected autograd reference recipes. Native autograd
qualification remains a separate execution requirement.

The **2305-function shared triangular/captured-training image** now passes
[independent CI 49580304161](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49580304161).
The workflow rebuilds the pinned HIA compiler and both linkers, reconstructs
the complete historical parent, cold-builds the application twice, and runs
fresh private-PyTorch references for all 4,944 triangular, 120 functional SGD
and 96 captured-exception cases. Native execution, full raw replay, twelve
allocation/recovery sessions, negative controls, complete private-environment
rechecks and all ancestor build records pass. Its source and ELF exactly match
the qualified local image. The [independent record](reports/triangle_captured2305_v1/independent-ci.json)
retains official job/artifact identities and the full original job log.

The same 2305 image also passes the original owned momentum/maximize/view276
local gate. The [public owned optimizer step entry](tests/typed_owned_sgd_pytorch_v1/README.md)
automatically returns None or raises the captured RuntimeError while preserving
the native partial state. All 56 declared frontend cases and 224 actual-reference
events match. The low-level atomic-mode0 contract and its 36 historical state
differences remain explicitly recorded. [Shared-image results](reports/triangle_captured2305_v1/README.md)
bind those separate native executions and their complete Owner observations.

The earlier **triangular2275** independent CI remains
[successful](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49565876832),
with all 77,193 original archive members preserved in its
[byte-exact evidence record](reports/rankn_triangle2275_v1/independent-ci.json).
Function counts identify native compositions; whole-PyTorch acceptance remains
HOLD under the full contract ledger.

## Native rank-N triangular operators (2026-12-15)

The new HIA `tril`/`triu` extension passes all **4,944 frozen actual-Torch
comparisons** on its exact newly built native image: 4,836 successful outputs
and 108 rank refusals. Its six-dtype, rank2–64 scope includes strided, aliased
and empty inputs and both signed64 diagonal extremes. Every result has
independent contiguous Storage and Version state.

The complete execution includes 36,145 frames, 34,367 whole-Owner observations
and 4,978 rollback frames. The separate pure reader checks all 74,604 retained
files and reconstructs 24,023,357,808 logical Owner bytes. Two application cold
builds have all 130 artifacts identical; every bound build input is rechecked
after execution. The first CI exposed a real noncanonical-Bool normalization
bug. Its original failure is retained, and the correction passes the unchanged
population and predicates.

[The qualification and original reports](reports/rankn_triangle2275_v1/README.md)
bind the complete HIA source to `b7e8290af670f764eadc12eb4359f164e88edb7b1e4eedce4bd90d1809e3f611`
and the executable to `31c78c6eaf7506bf0b3b5e3e7422d4aa7ecafa2ae0445dd36d1033a66d508e32`.
This **triangular2275** image differs from the **SGD weight-decay2275** image
below. It is an opt-in extension of the complete2269 training source; its
ancestor training regression, backward/out/in-place variants and default
promotion have separate gates. Whole-PyTorch acceptance remains HOLD.

## Current HIA training integration (2026-12-15)

The combined **2269-function HIA application** passes complete declared typed
training integration in [GitHub Actions run 49540029378](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49540029378).
The independent workflow rebuilt the application and its pinned compiler/linker
variants, executed the fixed Torch references in a private environment, and
qualified every required gate on one exact native image. Its
[CI record](tests/typed_owned_training_v1/observed-ci2269.json) retains 11,299
bound records; all 11 private reference wheels and all 12,567 immutable official
Torch members were checked before and after execution. The complete downloaded
artifact is retained, with all 25,168 files fully read and hashed.

| Image | Completed scoped execution | Retained qualification |
| --- | --- | --- |
| 2210 | Typed functional training/backward integration and all 32 original Sum32 cases | [Training integration](tools/current_runtime/typed_training_v1/complete-integration2210.json), [Sum32 result](tests/typed_training_sum32_v1/observed2210.json) |
| 2269 | Private-reference training CI; owned momentum/maximize and views; F32 owned SGD21; complete original Sum32 and Live32 | [Combined gate](tests/typed_owned_training_v1/README.md), [F32 result](tests/unified_owned_sgd_image16_v1/observed-2269-complete.json), [Sum32](tests/typed_owned_training_sum32_v1/README.md), [Live32](tests/legacy_live32_training_v1/README.md) |
| 2275 | All 216 frozen weight-decay cases and six grouped/duplicate-parameter cases | [Weight-decay scope](tests/typed_owned_sgd_weight_decay_v1/README.md), [Grouped cases](tests/typed_owned_sgd_weight_decay_groups_v1/README.md) |
| 2278 | Strict scalar-range checks before Half/BFloat16 narrowing, complete 216 weight-decay cases and boundary observations | [Implementation and retained boundaries](tools/current_runtime/typed_sgd_alpha_checked_v1/README.md) |
| 2299 | All 96 independently captured exception/state cases; 556 targeted ancestor executions, with 36 historical mode0 state gaps retained | [Captured results](tests/typed_owned_sgd_captured_v1/records/native2299-complete96.json), [Ancestor scope](tests/typed_owned_sgd_captured_v1/records/ancestor2299-regressions.json) |

The 2269 integration includes 120 functional SGD cases, 168 owned momentum
cases, 96 maximize cases, 12 genuine momentum-view lifetimes and the original
backward/family regressions. The owned populations perform 1,320 updates,
792 None steps and 5,016 exact transaction rollbacks, with 38,544 complete Owner
observations. Same-image F32 owned-SGD16 and long5 execution includes 288 long
schedule steps and both state expansions. The new complete Sum32 execution
passes all 32 original cases, 626 retained actual reference events, 64,415
frames and 460,075 assertions. Original Live32 passes all 2,132 frames and
exactly matches 2,958,269,568 bytes of historical committed Owner state.

The [cold-build coordinator](tools/current_runtime/typed_owned_training_v1/README.md)
also completed its default source reconstruction through the 2019, 2071, 2077,
2191 and 2269 stages, with 122 fresh compile/link processes across the three
native builds. The final image has 41 compilation units. Every reported input
was rechecked. A subsequent [source2019 input-binding change](tools/current_runtime/source2019_v1/README.md)
binds 751 complete input files and 17 package inventories, including all 507
inputs reported by the inherited source pipeline; four isolated mutation controls
reject changed, missing, added and rebound files. That change has its own fresh
source-construction result and does not retroactively change the CI inputs.

The 2299 captured-step mode preserves PyTorch's observable partial effects on
optimizer exceptions and its distinction between absent, empty and populated
state. Its complete 96-case run has 384 step outcomes, 72 caught errors, 13,206
frames and 23,596 complete Owner observations, with no raw-value, metadata or
state differences. The original atomic mode0 behavior remains available; its
36 observed state-equivalence gaps remain explicit in the ancestor record.
Dampening and Nesterov numeric HIA implementation is now in
[development](tools/current_runtime/typed_owned_sgd_options_v1/); its independent
actual-reference population and integrated native execution are separate work.

Whole-PyTorch acceptance remains [HOLD](compatibility/full-acceptance.json),
with 0 complete closures across 2,590 native declarations, 688 derivative
contracts and 17 full subsystems. Full original35 qualification, successor-image
CI, remaining operators/backends and repository default promotion retain their
own completion requirements.

## Unified HIA autograd and actual Torch layout regression (2026-12-15)

The [unified 2,191-function native application](reports/unified2191_v1/README.md)
now passes all declared integration populations on one freshly compiled ELF:
12 shared-leaf cases, 52 IEEE cases, the complete 284 original finite backward
successor cases, eight session-isolation cases, six live layout/backward cases,
44 original Add/view-chain native children, 2,814 expand cases, 2,004 repeat/tile
cases, 432 signed-factor boundary cases, 1,800 unfold cases and 36 combined
layout cases.

Fresh actual fixed PyTorch execution supplies the declared numerical references.
It exposed a real empty-dimension repeat difference in 24 original cases;
the native correction passes that unchanged full population and the separate
432-case boundary matrix. A second correction keeps no-binding gradient
queries from selecting an autograd session family.

The completed expand run losslessly stored and reconstructed all 21,951
complete Owner observations, including their entire lengths and hashes.
An executor reset later cleared those raw local captures; the committed
result summaries and whole-report identities remain available.
The [aggregate record](reports/unified2191_v1/local-integration.json) binds
every gate to source and executable identities. Local shared dependency scope,
per-family graph restrictions and remaining full-PyTorch work are explicit.
The [unified CI](.github/workflows/hia-autograd.yml) reconstructs the source,
collects fresh references in a complete private environment and repeats the
same required gates.

## Complete original logical and view regression on HIA2019 (2026-12-15)

The unchanged common2019 executable now passes the complete original
[logical147 gate](reports/common2019_logical147_v1/qualification-2019-original-logical147.md)
and [four-suite original76 gate](reports/common2019_original76_gradfn_v1/qualification-2019-original76-gradfn.md).
The first covers 147 cases, 150 sessions, 3,141 frames and 6,396 original
assertions. The second covers 76 cases, 82,503 frames and 481,580 original
assertions, including 987 frozen reference events and four partial backward
responses.

Both results retain their first failed attempts and precise recovery:
the missing strict-reader import for logical147, and the existing explicit
grad_fn observer adapter for original76. The native HIA program, original
case populations, references and numerical/identity predicates are unchanged.
All complete raw files, source copies, process output and Owner observations
are now published alongside both the failed and corrected records.
These are finite qualifications of the exact 2019 image. Independent CI,
the complete 35-group corpus and newer unified images have separate gates;
full PyTorch contract closure remains 0 / 2,590 native declarations,
0 / 688 derivative contracts and 0 / 17 complete subsystems.

## Combined typed backward and layout candidate (2026-12-15)

The [2,154-function HIA candidate](tools/current_runtime/dual_autograd_v1/README.md)
combines both typed backward engines with expand, repeat/tile and unfold in
one freshly compiled executable. On this exact image, **128 native children
and 3,246 frames** pass the original typed-chain, branching, IEEE, mixed-Owner
and shared-leaf gradient gates. The complete original44 capture replay is
also preserved. The [execution records and accepted boundaries](tests/dual_autograd_v1/README.md)
cover cross-entry gradient clear/rebind, retained public gradients, complete
reference release and whole-Owner transaction rollback.

The same executable now also passes the [complete 284-case original backward
regression](tests/dual_autograd_regression_v1/README.md): 1,174 backward calls,
2,026 complete-Owner rollbacks and 12,362 frames. The [32 original training
trajectories](tests/legacy_live32_successor_v1/README.md) were freshly rerun as
well: all 2,132 responses and 2,958,269,568 bytes of committed Owner state
match the archived fixed-Torch-qualified golden records exactly. These seven
gates total **444 actual native children and 17,740 frames** on this ELF.
Historical Torch records and independent raw16 expectations remain explicit;
these regressions do not claim a fresh Torch execution or full legacy-corpus
qualification. Per-engine restrictions and default selection remain unchanged.

The [source-built 16 MiB linker](reports/linker_image16_v1/README.md) passes
complete two-build comparison of 440 artifacts. It reproduces the existing
2,154 image byte for byte and successfully links a genuinely compiled
9,084,928-byte HIA capacity application that the old 8 MiB tool refuses.
That larger application passes 36 numerical/layout cases and 180 Owner checks;
38 linker processes cover the declared protocol and capacity controls.

## Native typed backward integration (2026-12-15)

The [complete autograd build](tools/current_runtime/autograd_v1/README.md) now
reconstructs and cold-builds a 2,071-function HIA application, retaining all
2019 VJP routes and the corrected leaf/multilevel backward implementation.
The new [IEEE extension](tools/current_runtime/typed_backward_ieee_v1/README.md)
adds Half/BFloat16 NaN and infinity seeds and gradient accumulation.

Fresh local execution passed 12 shared-leaf scenarios, 84 backward calls,
108 complete Owner rollback checks and 798 native frames. The
[execution receipt and remaining integration work](reports/autograd2071_v1/README.md)
separate these native checks from the fixed-Torch differential run in
[`hia-autograd.yml`](.github/workflows/hia-autograd.yml). The default runtime
and whole-PyTorch acceptance are still tracked by the existing project gates.

## Layout operations and typed-chain integration (2026-12-15)

Native HIA now implements opt-in rank-N `expand`, `expand_as`, `repeat`,
`tile` and sliding-window `unfold` for six CPU dtypes. The newest layout
program has 2,102 functions in 38 freshly compiled units. Its complete
1,800-case unfold population passes, together with inherited expand, raw-Bool
interaction and actual allocation/recovery controls: **13,998 frames and
12,807 complete Owner observations**. The [implementation and protocol](tools/current_runtime/rankn_unfold_v1/README.md)
and [same-image execution scope](reports/unfold2102_v1/README.md) record the exact domains.

The [2,096-function parent](tools/current_runtime/layout_chain2096_v1/README.md)
combines expand/repeat with the exact recovered typed-autograd chain. It
passes the entire 2,004-case repeat population, all 44 original typed-chain
native children, and an [independent complete raw capture replay](tests/typed_chain2077_recovery_v1/README-replay.md).
A subsequent compiler/linker rebuild from pinned HIA source reproduced all
[120 complete application artifacts](reports/layout2096_v1/source-toolchain-rebuild.json)
byte for byte. These per-image results retain their own source and ELF pins.

Local new-operator comparisons use analytic expectations. The original
typed-chain gate uses its complete frozen historical Torch observations.
Fresh pinned-Torch comparison remains a separate CI gate; neither source
composition nor older-image acceptance supplies that result. Whole-PyTorch
closure and default runtime selection remain recorded in
`compatibility/full-acceptance.json`.

## Qualified complete original Live32 regression on HIA2019 (2026-12-15)

The same 2,019-function image passes all **32 original training sessions /
2,132 frames / 17,455 exact binary32 comparisons**, including all four
partial backward prefixes and the original uniform refusal. The full original
numeric, structural Owner and transport reader passed; the complete private
Torch installation remained byte-identical before and after execution.

The [qualification](reports/common2019_live32_v1/qualification-2019-original-live32.md)
and [complete raw archive](evidence/common2019-live32-complete/complete.tar.xz)
retain 21,806 original files / 122,205,155 bytes. All 21,807 tar members
were read back, with actual native, archive and publication authorities.
Independent CI run [49500408061](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49500408061)
is still running. This finite result binds the 2019 image; newer layout and
automatic-backward images require their own original-suite execution.

## Qualified complete original270 regression on HIA2019 (2026-12-15)

The same current2019 image now passes all **270 original cases / 284 frames /
13,076 numerical comparisons**, including all14 paired refusal paths and11 live
Torch provenance checks. The complete original report and raw transport reader
passes unchanged; the entire private reference is identical before and after.

The [qualification and exact scope](reports/common2019_base270_v1/qualification-2019-original270.md)
and [complete raw evidence](evidence/common2019-original270-complete/complete.tar.xz)
are committed:2,865 original files /35,771,345 bytes, all2,866 tar members read
back, with the actual execution and publication authorities retained. The first
independent CI failed its Torch import because a support dependency was absent.
The corrected hashed dependency installation is running in
[49500385955](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49500385955)
and is not yet marked qualified.

Original35 and original270 are now qualified on this exact image. The full
35-group /16,365-case corpus and separate F64 views remain open. The default
runtime and full PyTorch contract closure counts remain unchanged.

## Qualified original training and lifecycle regression on HIA2019 (2026-12-15)

The same qualified2019 native image now also passes the complete original35-case
training/lifecycle gate: **6,344 frames,2,590,274 numerical comparisons,11 provenance
checks,4 positive and18 negative controls**. The original strict reader and all
original numerical, Owner and lifecycle predicates execute unchanged. Complete
private-reference custody checks17,482 installed files and12,567 wheel members
before and after execution.

The [qualification and exact scope](reports/common2019_original35_v1/qualification-2019-original35.md)
and [complete raw archive](evidence/common2019-original35-complete/complete.tar.xz)
are committed. All187 native evidence files are retained with preparation,
source and earlier failure records:236 original files /44,100,060 bytes, with
all237 tar members read back. Remote Git object identities and the actual
successful archive/publication processes were independently checked.

This is the original35-case group. The complete35-group /16,365-case corpus,
its separate F64 views and canonical promotion remain open. The full PyTorch
contract closure counts below remain unchanged.

## Qualified finite checkpoint: HIA2019 combined live-view VJP (2026-12-14)

The **2,019-function,37-unit** combined native image passes the complete dedicated
[independent CI run49340149596](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49340149596).
The run rebuilt the fixed compiler and every ancestor, cold-built the children
and combined image twice, and compared all117 actual native artifacts before
and after the finite numerical gates.

Combined216 now produces all22 successful fixed-Torch results in the unchanged
original24 corpus, retaining the two seed-shape refusals. The four original
212/213/214/215 entries also run their entire24-case populations on this same
ELF: **120 complete entry/case executions**, each followed by full raw Owner
replay. Their respective output/refusal splits remain12/12,16/8,16/8 and14/10.

The same image passes all8,460 scalar fills,942 canonical flips,4,586 raw-Bool
flips,1,310 materialized-VJP cases,7,646 further VJP cases, the original48-case
fill union, fixed3 data-alias cases and the full decimal parser/control gate.
All original numerical, ownership, lifecycle and rollback predicates are retained.
The [qualified scope](reports/typed_view_vjp_combined_v1/qualification-2019.md)
states exactly which suites include independent complete physical replay and
which retain live Owner checks only.

The finalized complete artifact has ID16792684467,1,259,803,808 bytes and SHA256
`dd1b6f8f2b532f5707ea6a814636201b81e7b36bd5c8657ee59a5af494a19cc2`.
Its inner original-evidence archive contains105,974 members. Full fetched CI
logs and metadata, complete source proofs and separate desktop cold-build
records are committed. The integrator has not independently downloaded and
replayed the entire hosted ZIP.

This image implements explicit typed live-view VJP for its declared domains.
Automatic graph traversal and leaf-gradient accumulation are separate work;
the original35-group corpus and full PyTorch contract closure remain open.
The fixed target remains2,590 native declarations,688 derivative contracts
and17 complete subsystems, with complete-contract closure **0 /0 /0**.
Function count is not operator coverage.

## Qualified finite extension: HIA1999 length-two expanded-view VJP (2026-12-14)

The corrected opcode215 now passes the complete original24 population with
**14 numerical exports and10 retained implementation refusals**. Its separate
same-image original212 regression retains the full12/12 split. Both complete
native gates and independent raw replays passed; two cold builds have114
byte-identical artifacts with complete source and ancestry binding.

This adds actual Half/BF16 length-two zero-stride VJP, including the corrected
first-NaN input choice and preserved Half payload. All original recipes and
reference bytes remain unchanged. The [exact scope and qualification](reports/typed_view_vjp_zero_stride_v1/qualification-1999.md)
records330 frames,1148 complete Owner observations,272 full Tensor17 snapshots
and367 raw files for215, plus the entire separate original212 population.

The complete47,226,159-byte original archive is committed, retaining the first
failed preflight, all four old/new cold builds and both corrected native runs.
The separate29,920-row reference/model study has zero word mismatches and
[complete original evidence](reports/zero_stride_length2_reference_v1/actual-private-v1/README.md).
Its full native boundary run remains a separate gate. Automatic typed backward
and full PyTorch compatibility remain open.

## Prior fully qualified finite checkpoint: HIA 1988 (2026-12-14)

The 1,988-function native successor now passes the complete original 24-case
explicit typed-view VJP gate on the actual desktop runtime: **12 numerical
exports and 12 explicitly retained implementation refusals**. Fresh fixed Torch
reports 22 successes and two seed-shape errors, so ten valid Torch calculations
remain outside opcode212. Every native case keeps its original recipe and label.

The complete physical replay consumes all 363 original record files, including
324 wire frames, 1,128 complete Owner observations and 264 seventeen-field
snapshots. The inherited four-case typed AD-view gate also passes with all 68
raw files replayed. Two independent cold builds have all 114 native artifacts
byte-identical. The full new [execution and cold-build archives](reports/typed_view_vjp_common_v1/desktop-actual-20261214/README.md)
are committed, with every original member read back and verified.

The same1988 image separately passes the fixed three-case data-alias gate,
all13,206 valid decimal inputs and all272 invalid integer inputs plus control
cases, and the unchanged original44-case fill gate. Together with the four
AD-view cases above, this executes the complete original48-case fill union on
one image. All corresponding semantic/physical replays and1,671 complete
original evidence files are retained in the [inherited-gate archive](reports/common1988_runtime_regressions_v1/native1988/README.md).

[Independent CI run 49316921545](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49316921545)
has completed successfully on exact code checkpoint `49412a8cbdf0e9f54e391ec48cb85e2c09f6bd2d`,
including every declared inherited matrix on this same image, both complete
cold-build bindings and the final artifact identity gate. The complete hosted
artifact has ID16776295098, size1,167,017,007 bytes and SHA-256
`f43f667e03b4cd6880c51acf5a24adb0531d27e37d44ec048b985c2df2a9b524`.
The integrator has not independently downloaded and replayed the whole hosted
ZIP. See the [qualified scope and complete evidence index](reports/typed_view_vjp_common_v1/qualification-1988.md).
The [scope analysis](tools/current_runtime/typed_view_vjp_common_v1/SCOPE.md)
separates actual AD-view ownership from already existing numerical VJP kernels.
Automatic backward, leaf-gradient accumulation, multi-edge graphs and
stale-Version derivative qualification remain open.

## Prior fully qualified common checkpoint: HIA 1972 (2026-12-14)

The **1,972-function, 36-unit native image** passed its full declared finite
qualification in [independent CI run 49299799258](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49299799258),
including pinned compiler/linker reconstruction, two cold builds, byte equality
of all 114 build artifacts, fresh private Torch references, native execution,
raw-record replay and the finalized evidence-upload gate.

This checkpoint integrates the original typed AD-view lifecycle with the
1,952-function parent. The original rank-N fill **48-case union (44 + 4)** now
passes on one common image, along with the fixed three-case data-alias gate,
the full scalar/flip/VJP matrices and decimal parser controls. The previously
held four Half/BFloat16 AD-view fill cases are qualified in this checkpoint.
See the [current scope, limits and complete evidence index](reports/rankn_adview_common_v1/qualification-1972.md).

**The full PyTorch rewrite remains incomplete.** The fixed target is 2,590
native declarations, 688 derivative contracts and 17 complete subsystems;
complete-contract closure remains 0 / 0 / 0. HIA function count is not a count
of completely implemented PyTorch operators. The fully qualified finite 2,019-function combined
live-view VJP checkpoint and its complete inherited CI are reported above.

The sections below retain historical checkpoints. Their per-image holds and
claims describe those earlier native images.

## HIA 1907: native tagged scalar fill and rank-N flip (2026-12-14)

The additive scalar204 and flip205 implementation is now compiled and executed
in one native image containing **1,907 HIA functions in 35 units**. Two cold
builds have 111 byte-identical native artifacts, including ELF SHA256
`fc04e7a34a97d38a03beb647a0c6bae6783f6234ac33704d9f648297c6f8aaf9`.
Scalar conversion, data mutation, dimension reversal and allocation execute in
HIA; the native application uses no host numerical fallback.

The actual fixed CPU Torch 2.15.0 / AVX2 comparison passes all **8,460 scalar
fill cases**, with 7,830 additional conversion observations, and all **942 flip
cases**, including their expected refusals. The private reference installation
is checked before and after collection. Flip's complete raw wire and Owner
archive is replayed, including six real allocation failures and recovery in
the same native children. The inherited decimal parser also passes its
13,206 valid inputs and complete refusal/physical-replay controls on this
new ELF. Independent reviews add 858 scalar and 192 flip boundary cases.

These are explicit CPU operator qualifications. Scalar's live complete Owner
checks do not claim an independent raw-Owner archive replay. The original four
Half/BFloat16 differentiable-view fill cases remain on hold, and earlier broad
parent numerical acceptance is not transferred to this new image. Whole
declaration, derivative and subsystem closure counts remain unchanged.

See the [implementation](tools/current_runtime/native_extensions_v1/README.md),
[qualified scope and original evidence](validation/native-extensions1907/README.md),
and [dedicated CI workflow](.github/workflows/hia1907-extensions.yml).
The workflow has been added; the local reports do not claim a hosted CI result.

## HIA scalar1893: original decimal int64 conversion and overflow-safe fill (2026-12-13)

A separately qualified successor now parses original decimal scalar bytes in
HIA before int64 `fill`. This closes the distinction between the valid value
`-9223372036854775808` and the invalid positive value `9223372036854775808`,
which cannot be recovered from an already encoded 64-bit destination word.
The new opcode 203 handles conversion and mutation in the native HIA image.

Two actual cold builds produce 112 byte-identical native products, including
the 7,376,896-byte executable, SHA-256
`36fa20d5b1f1a3bc883bfebee66c4b2b887c8804cfa03fcf81cc3b968e38ce43`.
The complete source contains 1,893 functions in 35 units. Its full inverse
recovers frozen clone1888 byte for byte; all 1,887 non-dispatch functions remain
unchanged. The frozen image and its broader numerical qualifications remain
separate.

The actual scalar gate passes 13,206 valid decimal parses, 272 invalid or
overflowing inputs, 12 malformed requests, late-error transaction rollback,
stale-handle refusal and wrong-dtype refusal. It also passes **44 of the complete
48 original fill cases**, with 108 original fill calls and 1,480 complete
seventeen-field snapshots. Nineteen calls use the new decimal route, including
the original positive-overflow refusal. All 1,516 wire frames and 2,302 complete
Owner observations undergo physical replay. The four differentiable Half/BF16
view cases remain HOLD.

The complete raw archive retains 3,042 originals / 206,850,582 bytes, both cold
builds, both successful full executions, and the available raw records from
the initial failed smoke harness. That smoke failure was an incorrect outer
Owner-pointer equality assertion; its child terminal receipt was not collected,
and it is explicitly unqualified. No production HIA changed between that
failure and the successful complete runs. The compressed archive is 8,682,932
bytes, SHA-256
`904452f69532e8be3f44ad12d58716590fd4bf273d07bf00ce68e6bec1c59689`.
See [implementation and exact scope](tools/current_runtime/scalar_i64_decimal_v1/README.md),
[complete original records](evidence/scalar1893-v1/README.md), and
[actual qualification](tools/current_runtime/scalar_i64_decimal_v1/reports/qualification.json).

GitHub-hosted [run 49204689946](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49204689946)
also completed every step of the earlier clone1888 workflow: fresh references,
two native cold builds, complete clone and Bool populations, the 5,082 inherited
recipes, and full raw artifact upload. The checked job log and artifact metadata
are retained in [the hosted CI receipt](evidence/clone1888-hosted-ci-success-v1/report.json).
This earlier run does not include the later extended-float, where, fill or
scalar1893 additions. Its complete artifact ZIP has not been independently
downloaded and replayed here. The new workflow adds two scalar1893 cold builds
and the complete scalar matrix; no hosted result for that addition is claimed.

Full PyTorch compatibility remains HOLD. These bounded native results do not
complete any whole PyTorch declaration, derivative contract or subsystem. The
audited broad denominator remains 2,590 declarations, 688 derivative contracts
and 17 subsystems. The historical extended-float raw-upload loss and the new
remote rerun are tracked separately in
[the evidence availability notice](tests/rankn_clone_float_extended_v1/EVIDENCE_AVAILABILITY.md).

## Common HIA clone1888: preserve-format clone and complete selected parent regressions (2026-12-13)

The current common-image successor adds native rank-N `clone(preserve_format)`
for F32, Bool, I64, F64, F16 and BF16, ranks 0 through 64, roots and retained
views, without autograd. Its 1,888 HIA functions compile into 35 objects and a
7,360,512-byte native ELF, SHA-256
`d39f5c06df064e300fc11ddf31fa150cc3c2f330d8fdc4c4f6d732618c05433d`.
Two separate cold builds have 112 byte-identical products. Every inherited
non-dispatcher function is unchanged, and the complete source inverse restores
the exact common1877 parent.

The following full populations have actually executed and passed on this
corrected image. Every original frame and complete Owner observation is
consumed by its corresponding physical replay.

| Population | Recipes | Calls | Output values | Native frames | Owner observations |
| --- | ---: | ---: | ---: | ---: | ---: |
| Six-dtype preserve-format clone | 2,817 | 2,817 | 324,060 | 14,262 | 14,085 |
| Separate noncanonical Bool clone probe | 244 | 244 | 13,854 | 1,236 | 1,220 |
| Original ReLU, Half arithmetic and four F32/F64 arithmetic families | 5,082 | 10,722 | 2,548,052 | 31,369 | 31,050 |
| Original F32/F64 unary, comparisons, classifications and copysign | 3,074 | 11,602 | 105,628 | 24,093 | 23,898 |

The clone and selected parent controls add 1,233 frames and 1,436 complete Owner observations. They retain
464 refusal/rollback transactions, 130 retained-view calls, 20 real allocation
failures followed by 20 recoveries in the same child processes, and the original
two mixed-dtype rollbacks. The parent regression completes all eighteen serial
native/control/replay/comparison processes with exit zero, complete stdout and
stderr EOF, and empty stderr.

The four extended float families complete all seventeen original native,
control, physical-replay and reference-comparison stages. Their complete fresh
Torch references retain 3,080 recipes and 11,620 calls: the six additional unary
constructor cases and their eighteen calls execute through the original core
controls. The unchanged numerical populations are not reduced. The separate
Half comparison/classification/unary migration remains pending.

Two imported closure routes also have current-image results:

| Route | Original reference cases | Actual native cases / operation calls | Complete frames / Owner observations |
| --- | ---: | ---: | ---: |
| `where`, current opcode 200 | 48 | 47 / 47 | 1,516 / 4,309 |
| Strict-leaf-aware encoded `fill`, current opcode 201 | 48 | 43 / 107 | 1,099 / 1,489 |

The where result includes 45 numerical successes, two broadcast refusals,
83 separate protocol transactions and 1,953 complete seventeen-field snapshot
comparisons. Its original case 40 is a reference-only constructor overflow.
The fill result includes 105 successful fills, two strict-leaf refusals,
172 stale-handle rollbacks and 1,458 complete seventeen-field snapshots.
All four original strict-leaf cases 32–35 pass. AD-view cases 36–39 and Python
scalar-overflow case 42 remain explicitly held, with the full 48-case denominator
retained. Both routes pass complete retained-frame and Owner replay.

The closure fill protocol returns scalar acknowledgment `1`; it does not
publish another Tensor handle. Its original full protocol document and scope
are retained. The separate inherited float-line fill protocol returns the input
handle. The first new fill test confused these contracts; that failure and the
earlier alias-action error remain preserved. The corrected gate uses the
original acknowledgment contract and complete Tensor/Storage/Version identity
and lifetime checks. No production-image change was needed.

Actual Torch exposed a concrete bug in the first clone candidate: noncanonical
Bool bytes were copied literally instead of normalized to zero or one. The
original mismatch and old source/build records are preserved. A separate
244-case actual-Torch probe established the behavior across scalar, vector,
tail, broadcast, overlap and permutation paths. The correction changes only
the new Bool clone store; all original byte comparisons and both complete
reference populations remain unchanged.

Clone reference populations were freshly collected under complete private
interpreter/wheel custody. Parent regressions revalidate and reuse their
original actual references; they do not claim another Torch collection or
transfer predecessor native acceptance. Each report identifies its exact
image, source, reference provenance and semantic-checker scope.

See [clone production and exact cold construction](tools/current_runtime/rankn_clone_common_v1/README.md),
[clone qualification and preserved failure](tests/rankn_clone_common_v1/README.md),
and [complete selected parent regression](tests/rankn_clone_parent_v1/README.md).
The new results are in [extended float qualification](tests/rankn_clone_float_extended_v1/README.md),
[closure where qualification](tests/rankn_closure_common_v1/README.md), and
[closure fill qualification](tests/rankn_clone_fill_v1/README.md).
The [hosted workflow](.github/workflows/combined-native.yml) now reconstructs
the toolchain and both common images, collects fresh reference populations,
and runs both complete clone populations plus all selected parent gates.
Hosted outcomes remain separate from local qualification.

The full predecessor common1877 hosted run
[49200609883](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49200609883)
completed successfully, including all six fresh reference populations,
native/control/replay gates and the complete raw-evidence upload. Its full job
log and artifact identity are retained in
`tests/rankn_combined_v1/reports/hosted-ci-complete-arithmetic-49200609883.json`.
That hosted result is not transferred to clone1888; the successor hosted run
still requires its own observed outcome.

This finite CPU scope does not close the whole runtime or a complete PyTorch
declaration. Remaining Half and integer families, the other ten audited closure
routes, the full original35/F64 gate, general autograd, frontends, accelerators and complete
subsystem contracts still require their own current-image qualification.
The [Original35 source audit](tools/current_runtime/rankn_original35_common_v1/README.md)
accounts for all fourteen changed historical functions. Three original `.data`
refusal slots require explicit successor contracts; source inverses alone do
not establish their runtime behavior. Complete reference recovery can use the
separately validated [compressed CAS reader](tools/reference_cas_stream_v1/README.md)
without materializing every historical file, under its explicit carrier scope.
Canonical/default targets and broad completion accounting remain unchanged:
**0/2,590 complete native declarations, 0/688 complete derivative contracts and
0/17 complete subsystems; full rewrite remains HOLD**.

## Common HIA runtime1877: Half, ReLU and inherited arithmetic (2026-12-13)

The float1660 and closure1524 source lines now coexist with the new reduced-float
arithmetic and four-dtype ReLU implementations in one **1,877-function,
34-unit native HIA image**. Two independent original cold builds produce the
same 7,335,936-byte ELF, SHA-256
`b0a77fd61837e66d1d20a2dfcdb9aaed347256801c3dc10193b3bde2f76cd239`.
Six complete source inverses preserve the explicit ancestry and unchanged
implementation bodies. The closure import includes its exact source; it does
not assert that every divergent branch has been merged.

The following complete fixed populations have been freshly executed against
actual official Torch 2.15.0+cpu and this same common image:

| Population | Recipes | Calls | Output values | Native frames | Owner observations |
| --- | ---: | ---: | ---: | ---: | ---: |
| F16/BF16 add, sub, mul, true_divide | 1,208 | 4,832 | 2,186,480 | 9,740 | 9,664 |
| F32/F64/F16/BF16 ReLU | 1,706 | 1,706 | 324,916 | 8,637 | 8,530 |
| Original F32/F64 add, sub, mul and division | 2,168 | 4,184 | 36,656 | 12,992 | 12,856 |

Every population passes its complete physical replay. The separate controls
also pass **314 refusal transactions, 70 retained-view calls and 14 actual
allocation failures with recovery in the same child process**, plus the
original mixed-dtype rollback checks. The arithmetic and ReLU adapters retain
the original numerical and ownership predicates. F64 binary uses an explicitly
identified private-lock entry and one reversible reader-metadata adaptation;
its historical fixed-path failure is retained separately.

Reference collection checks all 12,567 immutable official wheel members and
the complete actual private CPython/support installation before and after.
The local accepted prefix contains 17,525 files. Physical replay preserves
complete wire and Owner evidence; it is not described as another independent
numerical oracle when it shares a semantic checker.

The native linker now accepts a 32 MiB input stream, resolving the real
9,164,812-byte common-image link request. Its application output, workspace,
stack and ABI budgets remain unchanged. The original source ancestry can be
rebuilt through 35 original composer executions with invocation-local memoization,
whose entire result equals the separately executed original reconstruction.

Exact source/build instructions are in
[the common runtime](tools/current_runtime/rankn_combined_v1/README.md) and
[source reconstruction](tools/current_runtime/rankn_source_pipeline_v1/README.md).
Actual qualifications and preserved failures are in
[Half](tests/rankn_combined_v1/HALF.md),
[ReLU](tests/rankn_combined_v1/README.md),
[F32/F64 arithmetic](tests/rankn_combined_float_v1/README.md), and
[linker controls](tests/linker_input32_v1/README.md).

These are finite CPU qualifications on the exact common image. The canonical
runtime/default target, full-contract registry and broad completion flags are
unchanged: **0/2,590 native declarations, 0/688 derivative declarations and
0/17 complete subsystems; full rewrite remains HOLD**. Remaining common-image
regressions, general autograd, frontends, accelerators and the
other complete subsystem contracts require their own implementation and
actual acceptance. Hosted CI reexecutes from source; its observed runs retain
their own results and do not inherit local PASS records.

## Genuine-view gather sharing and lifetime qualification (2026-12-13)

The exact standalone1660 image now passes a new **1,312-case** genuine-view
interoperability population, with freshly collected fixed Torch references:
**5,248 gather calls**, **7,872 fill_ calls**, **3,520 real view creations** and
**11,376 stale-public refusals with complete rollback**. The actual run covers
**42,082 frames**, **53,376 Owner observations**, and **128,560 eleven-field
Tensor snapshots** (**1,414,160 field comparisons**) in 82 native children.

Source-only, index-only and both-input views retain their actual roots after
public-parent releases. Later mutations must affect subsequent gathers while
all four earlier outputs retain independent Storage and Version state. Sixteen
I64 cases make source and indices share the same root. The fixed population
includes 682 index-mutation-sensitive and 820 source-mutation-sensitive cases.
All native traffic and whole Owner evidence are physically replayed.

The unchanged environment verifier checks 12,567 official wheel members and
8,399 Python/support files before and after actual Torch collection under the
same private installation lock. All four stages passed with one unchanged
source freeze; no production HIA change was required. The numerical oracle is
the independently executed fixed Torch run. The physical replayer shares the
event semantic checker and is not claimed as another numerical oracle.

See `tests/rankn_gather_view_interop_v1/README.md` and
`tests/rankn_gather_view_interop_v1/qualification.json`. This finite CPU/noAD
scope does not qualify invalid index domains, OOM, autograd, accelerators,
out variants, original35, or the full public API. The full rewrite remains
**HOLD**; canonical800/default1409, registry23 and full closure counters remain
unchanged.

## All ten original float families reexecuted on runtime1660 (2026-12-13)

All **37 original float native/reference/replay stages** now pass on the exact
standalone 1,660-function image: **7,850 recipes**, **31,434 selected calls**,
**65,342 total frames**, **65,328 Owner observations**, and **522 native children**.
The ten matrices retain their full original numerical populations. Six control
groups include **792 refusal transactions**, **two cross-dtype rollbacks**,
**320 retained-view calls**, and **62 real allocation failures with recovery**.
No predecessor native acceptance is transferred.

Only strict build selection, source inventory and provenance functions are
delegated. All original numerical, physical Owner, lifecycle and allocation
predicates execute unchanged, with 174 fixed source files checked before and
after. Exact original Torch collections and their original readers are reused;
this run does not recollect Torch or broaden historical environment provenance.
Independent wire/physical replay is qualified, without claiming a second
independent numerical oracle where semantic checkers or literals are shared.

See `tests/rankn_half_unary_regression_v1/README.md` and
`tests/rankn_half_unary_regression_v1/reports/qualification.json`. The package
retains complete original reports, process/provenance receipts, source pins and
authoritative terminal logs; raw traffic, Owner CAS, reference and cold-build
trees remain at the exact external paths recorded there.

The 23-profile registry, canonical800/default1409 targets, and full public
closure counters (**0/2,590 declarations, 0/688 derivative contracts, 0/17
subsystems**) remain unchanged. Full PyTorch rewrite status remains **HOLD**.
Genuine-view gather interoperability, remaining current-image regressions,
the original35 gate, and new half arithmetic have separate acceptance work.

## Complete original integer regressions on runtime1660 (2026-12-13)

Ten original integer populations now pass on the same standalone 1,660-function
native image. All 30 native/control/reader stages completed successfully, with
**18,760 recipe executions, 208,541 selected operations and 81,075 native
frames**. This includes the previously unexecuted all-axis reduction gate.

| Original population | Recipes | Selected operations |
| --- | ---: | ---: |
| All-axis I64 reduction | 1,263 | 5,052 |
| I64 unary | 1,295 | 5,180 |
| I64 bitwise | 2,559 | 7,677 |
| Explicit-layout I64 binary | 2,401 | 7,203 |
| Default-layout I64 binary | 2,559 | 7,677 |
| I64 comparison | 2,566 | 15,396 |
| Index select and its original supplement | 4,294 | 4,294 |
| Single-axis I64 reduction | 1,334 | 108,368 |
| Dimension-list I64 reduction | 489 | 47,694 |

The programs retain another 1,140 invalid-axis selections. Their 80,816
matrix frames and 259 separate control frames are replayed with the original
independent readers. Physical coverage preserves each historical archive's
scope; these suites do not retain a complete Owner for every numerical case.
The all-axis gate alone verifies 250 rejected transactions, 15 read-only
transactions and 174,756,000 rollback bytes.

[Exact qualification, source inverses and reproduction](tests/rankn_integer_half_unary_v1/README.md)
bind all 91 original Git source blobs, frozen admission/custody helpers, the
complete 31-object build and all original reference collections. Full-controller
inverse checks preserve numerical, resource, lifecycle and ownership predicates.
These are fresh executions on runtime1660; earlier runtime1646 acceptance is
not transferred. The historical1396 and separate runtime1646 focused empty
gates retain their own image scope and verdicts. Whole-PyTorch closure remains
HOLD.

## Fresh gather qualification on runtime1660 (2026-12-13)

The new 1,660-function image independently passes all **4,710 original
six-dtype gather cases**, followed by complete physical replay of **23,624
frames and 28,260 Owner observations across 74 native children**. The
original numerical, ownership, storage and lifetime predicates are unchanged;
the standalone complete build reader binds the exact source and all 31 objects.

[Source bindings, actual receipts and reproduction](tests/rankn_gather_half_unary_v1/README.md)
retain the seven original actual Torch reference files byte-for-byte.
Their original reader checks the official wheel and three loaded-member
identities; no new Torch sampling or complete historical dependency-inventory
claim is made. This matrix uses detached input roots. Genuine view inputs,
additional OOM coverage and autograd remain separate contracts, and the
runtime1646 qualification is not inherited by this run.

## Native F16/BF16 unary operations on runtime1660 (2026-12-13)

A new complete native HIA image adds same-dtype CPU `neg`, `abs` and
`sign` for F16 and BF16. Fourteen functions are appended; the outer
dispatcher retains its entire predecessor as a fallback, and all other
1,645 parent functions are byte-identical. The complete parent byte inverse
and default reconstruction of the entire source ancestry pass.

Actual fixed Torch and native execution agree on **1,136 recipes,
3,408 calls and 958,440 half-width values**, including all 65,536 encodings
of each dtype through both vector and scalar paths, ranks 0–64, non-contiguous
layouts and extreme empty shapes. The eleven literal output snapshot fields
match. The independent integer value oracle uses actual observed output
strides for geometry; independent output-layout prediction is not claimed.

The full matrix and separate controls pass **8,233 frames and 8,190 complete
Owner observations from 75 native children**, including 76 refusals, 30
retained-view calls and six real allocation failures with same-process
recoveries. Every original frame and Owner block is replayed. The separate
wire decoder shares the native semantic checker, so this is not represented
as a second independent numerical oracle.

Two standard cold builds compile all 31 objects independently and produce
the identical 6,647,808-byte ELF. The unchanged cold-pair reader verifies
100 identical files and 32 separate compiler/linker process records. An
earlier cold1/cold2 pairing failed its original-source-directory check;
that failure remains recorded, and cold2/cold3 provide the successful pair.

[Implementation, exact scope and reproduction](tools/current_runtime/rankn_half_unary_v1/README.md)
and [test qualification](tests/rankn_half_unary_v1/README.md) record all
actual process receipts. The fixed AVX2, single-thread Torch collector verifies
the complete wheel and copied Python/support installation before and after
while holding its existing exclusive lock.

This 1,660-function count is not a public-API completion count. Other operator
qualifications on runtime1646 are not transferred to this new image.
Canonical800, default integrated1409 and the existing 23-profile registry
remain unchanged; runtime1660 currently has a standalone build entry point.
Full PyTorch closure remains HOLD.

### Separate runtime1646 constructor-domain closure

The new [explicit constructor-domain gate](tests/rankn_integer_extended_v1/focused_empty/domain_v2/README.md)
passes 92 frames, all 153 archived Owners and 362 physical Tensor observations.
Cases A–E preserve their original arithmetic and ownership predicates.
Case F now explicitly requires the constructor rejection observed in fixed
Torch, verifies all 699,024 committed Owner bytes remain unchanged and issues
no arithmetic after the refusal. The historical1396 111-frame gate remains
FAIL; its original 78-file package and verdict are unchanged.

## Extended integer populations on runtime1646 (2026-12-13)

Seven more original numerical populations now pass on the same fixed
1,646-function HIA image, together with their original independent replayers
and separate resource, lifecycle, protocol and reader controls.

| Original population | Recipe executions | Selected operations |
| --- | ---: | ---: |
| I64 C-layout binary | 2,401 | 7,203 |
| I64 default-layout binary | 2,559 | 7,677 |
| I64 comparisons | 2,566 | 15,396 |
| Index select | 3,948 | 3,948 |
| Index-select supplement | 346 | 346 |
| Single-axis reductions | 1,334 | 108,368 |
| Multi-axis reductions | 489 | 47,694 |
| Total | 13,643 | 190,632 |

All 24 original execution/reader stages pass. The matrices also retain 1,140
additional invalid-axis selections. Their 64,515 native frames and 259 separate
resource/protocol frames total 64,774 passed frames. Every original retained
frame and archived Owner scope is replayed; these older suites do not archive
a complete Owner for every matrix case, and no broader physical coverage is
claimed. Full-controller inverse checks preserve the original numerical,
resource and ownership predicates.

[Exact qualification and reproduction](tests/rankn_integer_extended_v1/README.md)
retain original archived references and the freshly recollected 3,948 + 346
index-select reference populations. The new collection verifies the complete
private wheel/Python installation before and after under its sole lock.

A separately attempted historical 1396 huge-empty gate remains **FAIL**:
case F's constructor now returns status 2, matching the fixed Torch rejection,
while that old gate requires the historical native acceptance. Its failed
streams and observations are retained separately; its intended 111 frames and
unexecuted replay add no PASS credit. The separately named constructor-domain gate is now qualified as described
above, without editing that historical predicate. The recovered
all-reduce1353 reference alone is also not counted as a native execution.

Canonical800, default integrated1409 and the 23-profile registry are unchanged.
These results apply to the stated populations on runtime1646; full original35,
public F64 and whole-PyTorch acceptance remain separate gates.

## Indexing and shape operations on runtime1646 (2026-12-13)

The same 1,646-function HIA image now passes all three original indexing
populations with their unchanged numerical, ownership and replay predicates.

| Original population | Inputs | Primary calls |
| --- | ---: | ---: |
| Six-dtype fill | 168 | 672 |
| Six-dtype gather | 4,710 | 4,710 |
| Shape and view operations | 1,642 | 159,598 |
| Total | 6,520 | 164,980 |

The shape population includes 136,966 successful calls and 22,632 original
domain refusals; another 1,642 stale-handle refusals remain separate controls.
Fill additionally performs 336 retained-view calls. Complete independent wire
and physical replay consumes all 56,764 frames and 85,560 Owner observations
from 188 native children. A separate direct join checks 1,680 fill snapshots,
including all 18,480 literal output fields, against the original actual Torch
records.

[Exact source bindings, reports and reproduction](tests/rankn_indexing_float_v1/README.md)
preserve all eight successful execution stages and all 27 exact original
reference/producer files. The original reference readers verify the fixed
official wheel and their three loaded-member anchors; this does not claim a
complete historical installed-dependency inventory. The complete source inverse
recovers indexing1511 by removing 135 floating additions and restoring only the
dispatcher and two repaired empty-geometry helpers. Its other 1,508 original
function bodies are unchanged.

This qualifies the stated finite CPU/no-AD populations on runtime1646. Gather's
original population uses detached roots; genuine-view input interoperation is
being tested separately. These original suites contain no separate OOM gate.
Full original35/F64, canonical promotion and the complete PyTorch contracts
continue to require their own acceptance.

## I64 unary and bitwise on runtime1646 (2026-12-13)

Both original integer populations now pass fresh execution on the same
1,646-function HIA image: 1,295 unary inputs / 5,180 requested operations and
2,559 bitwise pairs / 7,677 requested operations. Expected-error cases remain
in the original populations. The unchanged independent replayers consume all
12,115 frames and 1,800 retained Owner observations from 125 native children,
including 470 refused transactions and seven actual allocation failures with
same-process recovery. Structural physical checks retain the original 80 unary
and 172 bitwise matrix cases and 12 additional bitwise alias lifetimes.

The unchanged Torch producers were recollected under one private lock, with
all 12,567 immutable wheel members and 8,399 Python/support files verified
before and after. [Exact bindings, original reports and reproduction](tests/rankn_integer_complete_v1/README.md)
retain the full source identities and finite qualification. The unary gate
delegates its build reader; the bitwise gate changes only two build-admission
spans and proves the entire original controller byte inverse. HIA code,
canonical800 and the default profile remain unchanged.

## Combined floating and half runtime1646: actual finite acceptance (2026-12-13)

The same complete 1,646-function / 31-object HIA image now passes the seven
original floating families and all three new copysign/half families. Two
independent cold builds emit the exact same ELF.

| Same-image numerical population | Inputs | Established calls | Output values |
| --- | ---: | ---: | ---: |
| F32/F64 arithmetic, unary, comparison and classification | 4,212 | 14,756 | 128,948 |
| F32/F64 copysign; F16/BF16 comparison and classification | 3,638 | 16,678 | 23,682,280 |
| Total declared finite populations | 7,850 | 31,434 | 23,811,228 |

All original fixed-Torch snapshot fields agree. Complete physical replay of
the numerical matrices and six control groups consumes 65,342 frames and
65,328 Owner observations from 522 native children. Controls retain 794 refused
transactions including the two mixed-dtype rollbacks, 320 retained-view calls,
and 62 real allocation failures with subsequent same-process recovery. The six
previously excluded huge-empty constructors and their 18 unary calls pass as
explicit additional controls; they are not silently added to the table.

The original empty150 gate separately passes 90 accepted constructions, 60
refusals, 84 retained views, 523 frames and 666 complete Owner observations.
Finite legacy comparison across the fixed 1317 baseline and the two 1646
contexts passes 423 frames, 1,494 original assertions and 85 independent whole
Owner rollback observations. All 23 registered source profiles and their
original negative controls also pass the source-only CLI gate.

[Complete HIA source](tools/current_runtime/rankn_float_half_complete_v1/README.md),
[new-family qualification](tests/rankn_float_half_complete_v1/README.md),
[old-family and legacy qualification](tests/rankn_float_half_regression_v1/README.md), and
[original source/empty records](validation/rankn-float-half-complete1646/processes.json) retain the exact inputs and results.
The old classification bridge changes only two registry-identity literals and
has a complete four-file inverse. Original numerical and ownership predicates
remain unchanged. Remaining integer/indexing populations, full original35/F64, canonical
promotion and the complete PyTorch contracts continue to require their own
acceptance. Canonical800 and default integrated1409 remain unchanged.

## Native F16/BF16 comparisons1613 (2026-12-13)

The complete 1,613-function HIA image now passes all six comparisons for both
16-bit floating dtypes. The actual fixed-Torch matrix covers 1,894 input pairs,
11,364 calls and 22,849,896 Bool values; all eleven output fields agree. Every
16-bit encoding appears on both sides in the stated sweeps, including all NaN
encodings. This does not claim the entire Cartesian pair product.

Two independent 30-object cold builds emit the same ELF. All 19,059 frames
and 18,940 complete Owner observations from 119 native children are replayed.
Additional controls pass 172 atomic refusals, 60 retained-view calls and
12 actual OOM failures with 12 smaller same-process recoveries; their 346
frames and 474 Owner observations also pass complete replay.

[HIA implementation](tools/current_runtime/rankn_half_compare_v1/README.md) and [exact finite qualification](tests/rankn_half_compare_v1/README.md)
retain the complete source identities, original small reports and durable
execution receipts. The 20 added functions preserve 1,592 other parent bodies
and use the correct two-byte layout ordering. These results qualify the stated
operations on image1613. Combined-image regressions and full original35/F64
acceptance are separate gates; canonical800 and default integrated1409 remain
unchanged.

## Native F16/BF16 classifications1616 (2026-12-13)

The new 1,616-function HIA image passes all six classifications for both
16-bit floating dtypes: 714 inputs / 4,284 calls / 819,048 Bool values, including
every scalar bit pattern per dtype and rank 0–64 layouts. Actual fixed Torch
matches all eleven output fields. Two fresh 31-object cold builds agree, and
all 7,185 frames / 7,140 Owner observations from 45 native children are replayed.
Controls pass 106 refusals, 60 retained-view calls and 12 real OOM failures with
12 smaller same-process recoveries, including full control replay.

[Complete HIA implementation](tools/current_runtime/rankn_half_classify_v1/README.md)
and [exact finite qualification](tests/rankn_half_classify_v1/README.md)
retain the source, build and execution evidence. The 23 added functions use
native 16-bit classification and two-byte stride ordering; 1,592 other parent
bodies are unchanged. This is acceptance of the stated operations on image1616.
Combined-image, full original35/F64 and whole-PyTorch contracts remain separate.

## Native copysign1603: actual finite acceptance (2026-12-13)

The complete floating/empty1593 HIA source now has a separately qualified
F32/F64 tensor/tensor copysign successor. Commands 175/176 support same-dtype
rank-N broadcasting and independent output ownership. The native leaf copies
only the sign bit, preserving the left operand's complete exponent and payload.

The complete source contains 1,603 functions: ten additions, a new outer
dispatcher and 1,592 other parent functions unchanged. Two actual independent
cold builds each compile 30 objects and emit the same ELF. The new image passes
1,030 input pairs / 13,336 elements, including 18 huge-empty broadcasts, with
all eleven fixed-Torch output fields and full 5,215-frame / 5,150-Owner replay.
Additional controls pass 94 refused transactions, 40 retained-view calls and
six actual allocation failures followed by six smaller same-process successes;
all 280 control frames and 324 Owner observations are replayed.

[Complete HIA implementation](tools/current_runtime/rankn_float_copysign_v1/README.md)
and [actual qualification and retained failures](tests/rankn_float_copysign_v1/README.md)
record the exact source, native image, fixed reference and durable execution
identities. The reference uses an independent fixed-wheel installation whose
complete immutable members, installed modes and Python/support files are
verified before and after collection. These results apply to copysign1603;
parent-image qualification is not transferred. Other operators on this image,
full original35/F64, canonical promotion and the complete PyTorch contracts
continue to require their own acceptance.

## Combined floating runtime1593: actual finite acceptance (2026-12-13)

F32/F64 arithmetic, unary, comparison and classification operations now pass
fresh execution on the same 1,593-function / 30-object HIA image, including the
two-function empty-geometry repair. Two independent cold builds emitted the
same native executable. Source: 33b011029198fe8d4101315839be541b3e21343d5e3315472c4220249f5ce3cf.
ELF: 80a620e5c8270e3d5577106617f619f1b82f5b62bce4c269c436e2833af5024c.

| Same-image population | Actual result |
| --- | --- |
| F32/F64 add/sub/mul/div and neg/abs/sign | 2,732 recipes / 5,876 calls; all eleven fixed-Torch output fields and complete physical replay PASS |
| Six F32/F64 comparisons | 916 pairs / 5,496 calls / 43,368 Bool values; full comparison and replay PASS |
| Six F32/F64 classifications | 564 inputs / 3,384 calls / 32,616 Bool values; full comparison and replay PASS |
| Empty construction | 150 cases: 90 accepted, 60 transaction refusals, 84 retained-root views; the six original huge-empty differences and 18 unary calls PASS |
| Finite legacy coexistence | 423 frames / 1,494 checks / 3 sessions and complete independent rollback replay PASS |
| Registered source profiles | All 19 complete source profiles and existing-output, unknown-profile and wrong-tool controls PASS |

The three floating rows total 14,756 established calls. Their ordinary matrices
and additional controls consume 32,969 frames and 32,954 complete Owner
observations across 281 native processes. Controls retain 420 original refusals,
two additional mixed-dtype rollback transactions, 160 retained-view calls and
32 actual allocation failures with later smaller same-process successes.
The empty150 controller separately checks all complete Owner observations;
no extra independent empty-replay program is claimed.

[Same-image adapters and reports](tests/rankn_float_complete_v1/README.md),
[classification qualification](tests/rankn_float_complete_classify_v1/README.md),
and [combined identity and remaining gates](tools/current_runtime/rankn_float_complete_v1/README.md)
retain the exact populations, source pins, durable exits and replay records.
Interrupted local attempts remain unverified; the results above are new ai395
executions with retained evidence. Full original35 (35 groups / 16,365 cases)
and separate public F64 (1,124 cases / 1,175 sessions) require their own actual
successor acceptance. Preparations are in progress and are not counted as PASS.
Canonical800 and default integrated1409 remain unchanged. The fixed complete
PyTorch target remains 2,590 native declarations / 688 derivative declarations /
17 subsystem contracts, with full-contract closure 0 / 0 / 0.

## Native floating comparisons and empty geometry (2026-12-13)

The comparison1577 successor implements F32/F64 eq/ne/lt/le/gt/ge with native
IEEE bit comparisons and independent Bool outputs. Its own two 30-object cold
builds, 916 input pairs, 5,496 calls and 43,368 results pass fixed actual Torch
comparison of all output fields. Complete native replay covers 9,218 frames and
9,160 Owner observations; 172 refusals, 60 retained-view comparisons and
12 actual allocation failures with same-process recovery also pass.

The separate two-function empty-geometry repair passes 150 boundary cases on
its core1563 parent: 90 accepted constructions, 60 complete transaction
refusals, 84 retained-root views and the original six large-empty inputs'
18 unary operations. Its geometry scan preserves left-to-right unsigned64
numel-prefix overflow behavior and the existing nonempty resource limits.
18 other fixed-Torch/native resource-domain differences remain explicit.

These are independently tested increments. Their final combined image and the
full original35/F64 acceptance gates require their own actual executions.

[Comparison source and actual results](tools/current_runtime/rankn_float_compare_v1/README.md); [empty-geometry repair](tools/current_runtime/rankn_empty_tensor_v1/README.md).

## Shared floating core1563 (2026-12-13, America/New_York)

F32/F64 add, sub, mul, true division, neg, abs and sign now execute on the same
complete 1,563-function / 30-object HIA image. Both full parent byte inverses and
two independent cold builds pass. All five unchanged families pass 2,732 inputs,
5,876 calls, 52,964 result words and the fixed actual Torch comparison of all
eleven output fields; 16,976 native frames and 16,804 complete Owner observations
were independently replayed. Mixed dispatch, protocol refusal, retained views
and real allocation failure/recovery controls also pass.

The unchanged finite legacy scenarios separately pass 423 frames / 1,494 checks
and complete independent rollback replay against the fixed 1317 baseline. This
finite regression does not replace original35 or the mandatory public-F64 gate.
The six large-empty unary construction differences, general promotion, AD,
out/in-place, accelerators and complete upstream contracts remain open.

[Complete HIA implementation and actual qualification](tools/current_runtime/rankn_float_core_v1/README.md).

## 同一映像的 F32/F64 算术（2026-12-12）

新增完整 **1,551 函数／29 对象 HIA 算术候选**，F32/F64 `add/sub/mul/div` 已在同一 ELF 上实际执行。两次真实冷构建一致；原四组 **2,168 例／4,184 次调用／36,656 个结果字**与固定实际 Torch 的全部十一项输出字段相同，12,992 帧及 12,856 次完整 Owner 观察均完成回读。另通过两 dtype 的拒绝、保留根、真实分配失败恢复，以及单事务交错八种运算和跨 dtype 错误的完整回滚。[源码、双父逆像、完整原件和复现](tools/current_runtime/rankn_float_arithmetic_v1/README.md)。原 35 组、默认应用晋升、AD 和全量 PyTorch 契约继续独立验收。


## 最新 rank-N HIA 实现（2026-12-12）

直接机器码 F32/F64 `add/sub/mul` 已完成本轮完整资格验证：1,525 与 1,539 函数映像各做两次独立 29 对象冷构建，分别通过 496 组／1,488 次与 512 组／1,536 次实际运算、固定官方 PyTorch 对照及全部 11 项输出字段联比。新 1539 映像另通过原 F32 496 组回归、53 项拒绝、15 次保留视图运算与 3 次真实 OOM 后恢复；[完整控制器、报告及 35,217 份可恢复原件](tools/current_runtime/rankn_runtime/README.md)已发布。数值、广播、布局和所有权由 HIA 实现。

六 dtype 的 `gather1505` 已通过 4,710 个实际 PyTorch 对照输出；`fill1504` 已通过 168 组／672 次原地填充及完整独立参考回读；共同 `indexing1511` 已完成双父源码逆像与 29 对象冷构建，同一映像的组合数值验收仍独立进行。1466 的 V9 全 35 门实际为 32 PASS／3 FAIL；V10 的修正、针对性 Sum32 结果和三个查询的原始字节复核已发布，完整后继门不由这些局部结果替代。各映像的精确范围见下表和[当前审计](docs/current-audit.md)。


HeptaTorch 使用 **HIA 原生源码**实现张量数值、对象分配、梯度传播、随机数和参数更新，直接生成 Linux x86-64 静态可执行文件。唯一默认应用源码位于 [`tools/current_runtime/source/`](tools/current_runtime/source/)；[manifest](tools/current_runtime/source/manifest.json)给出完整源码、编译分区和映像身份。

**整个 PyTorch 的全量重写尚未完成。** 固定目标为 PyTorch **2.15.0**：**2,590 条原生声明、688 条导数声明、17 项完整系统验收要求**。完整声明和整项系统验收的闭合数均为 0。有限案例的实际结果及剩余实现见[当前审计](docs/current-audit.md)。

## 当前实现与验证状态

下面按实际候选身份记录最新结果；文件名中的日期保留各证据原有的 UTC 命名。内部 HIA 函数数只描述源码规模，不计入完整声明闭合数。

新增 [rank-N 统一构建入口](tools/current_runtime/rankn_current/README.md)：`make rankn-runtime` 一次完成完整源码组合、分区、全新对象编译和链接；`make rankn-source` 只做源码检查。默认 800 的原 35 组资格与扩展候选仍各自绑定实际映像。

| 实现或候选 | 已完成的实际工作 | 剩余验收 |
| --- | --- | --- |
| HIA rank-N F64 true division / 1545 | 588 组／8,562 个结果字；固定 Torch 全 11 字段一致、双冷构建、33 项拒绝、保留视图与真实 OOM 恢复通过；原 F32 496 组及 F64 512 组加减乘在同映像回归通过 | [完整 HIA、30,819 份原件和复现](tools/current_runtime/rankn_f64_division_v1/README.md)；CPU 同 dtype、rank 0–64、无 AD；原 35 门和完整 API 另行验收 |
| HIA rank-N F32 true division / 1531 | 572 组／7,538 个结果字，与固定 Torch 全 11 字段一致；双冷构建、33 项拒绝、5 次保留视图运算、真实 OOM 恢复和原 496 组加减乘回归全部通过 | [完整 HIA、原件与复现](tools/current_runtime/rankn_f32_division_v1/README.md)；限定 CPU 同 dtype、rank 0–64、无 AD；尚未与独立 F64 后继合为同一候选 |
| HIA rank-N F64 binary / 1539 | 512 组／1,536 次 add/sub/mul，rank 0–64；双冷构建、原生执行、固定 Torch 全 11 字段联比、53 项拒绝、15 次保留视图运算与 3 次真实 OOM 恢复均通过；原 F32 496 组在同映像回归通过 | [完整源码与原件](tools/current_runtime/rankn_f64_binary_v1/README.md)；限定有限输入／CPU／alpha=1／无 AD；原 35 门与全 API 合同仍开放 |
| HIA rank-N F32 binary / 1525 | 496 组／1,488 次 add/sub/mul，rank 0–64；双冷构建、固定 Torch 全 11 字段联比、3,503 帧及完整物理回读通过 | [本轮完整资格与可恢复原件](tools/current_runtime/rankn_runtime/README.md)；无 dtype promotion 或 AD 资格，本映像全 35 门分别验收 |
| HIA common indexing / 1511 | 合并 shape1498、gather1505 与 fill1504；完整双父源码逆像、29 对象／30 真实编译链接进程及固定 ELF 已验证 | [共同源码与冷构建](tools/current_runtime/rankn_indexing1511_v1/README.md)；组合数值执行进行中，未继承三个独立父映像的资格 |
| HIA rank-N gather / 1505 | 4,710 个实际 Torch 输出逐字节一致；74 原生子进程、23,624 帧、28,260 份完整 Owner 和全部独立输出生命周期检查通过 | [源码、实际执行与独立联比](tools/current_runtime/rankn_gather_v1/README.md)；源码和小报告已发布，完整大体积原件仍为独立外部保存项 |
| HIA rank-N fill / 1504 | 六 dtype，168 组／672 次填充；共享 Version、336 个视图、输出身份及最终释放检查通过；实际 Torch 的完整七原件和独立读回已发布 | [源码和实际结果](evidence/rankn-fill1504-native-20261212/README.md)；完整冷构建／原生大体积档案仍在独立保存位置；全原生声明和 AD 合同继续开放 |
| HIA rank-N shape views / 1498 | 1,642 输入／159,598 请求，136,966 成功结果、103 子进程、30,945 帧与完整独立回读通过 | [源码及当前检查点](tools/current_runtime/rankn_shape_views_v1/README.md)；大体积原件另存，完整 API 及后继映像集成分别验收 |
| Original35 on kernels1466 / V10 source and focused checks | 完整六 adapter 逆像与实际三阶段准备通过；Sum32 32 例／626 事件及原 qualifier 纯读通过；三个完整 Owner 查询字节验证修正后的地址条件 | [原始失败、源码和针对性证据](evidence/kernels1466-original35-v10-source-focused-20261212/README.md)；V9 全 35 门为 32 PASS／3 FAIL，V10 完整执行结果仍独立验收 |
| HIA rank-N I64 unary / 1440 | `neg/abs/sign/bitwise_not`：1,295 个固定 Torch 输入、5,180 次调用，4,006 帧原生执行与独立回读；两次完整 28 对象冷构建一致，4 次真实分配失败与同进程恢复通过 | [完整源码、原始资格与恢复记录](evidence/rankn-integer-kernels-20261212/README.md)；限定 CPU I64、无梯度；完整原 35 组、F64 后继门和全量 PyTorch 合同仍开放 |
| HIA rank-N I64 bitwise / 1440 | `and/or/xor` 与 rank-N 广播：2,559 对输入、7,677 次固定 Torch 调用，8,109 帧原生执行与独立回读；两次完整 28 对象冷构建一致，3 次真实分配失败与同进程恢复通过 | [独立映像、完整 1,946 份保留原件](evidence/rankn-integer-kernels-20261212/README.md)；与 unary 分别绑定各自映像；分片精确保留原 gzip 字节，不代表完整声明闭合 |
| HIA rank-N `index_select` / 1434 | 两次完整 27 对象冷构建一致；4,294 个固定 Torch 案例、156 帧控制与真实内存拒绝／恢复、15,396 次继承比较和 423 帧旧功能共存均通过原生执行及独立回读 | [完整 HIA、测试和实际报告](evidence/rankn-index-select-native-20261212/README.md)；限定六 dtype／CPU／rank 0–64／I64 索引／无梯度；完整原 35 组与 F64 门仍须在本映像执行，完整声明和系统合同仍开放 |
| HIA rank-N I64 comparisons / 1421 | 六种 I64 比较输出独立 Bool Tensor；2,566 对输入、15,396 次固定 Torch 调用，8,491 帧独立回读；新增真实内存拒绝门覆盖六动作及同进程小操作恢复 | [HIA、完整原件及复现](evidence/rankn-i64-compare-recovered-20261212/README.md)；旧矩阵为恢复并独立复核，新资源门为本轮实际执行；完整 dtype、设备及系统契约继续推进 |
| HIA rank-N integrated reductions / 1409 | 完整组合多轴归约与空输出步长修复；本轮 27 对象冷构建复现固定映像，66 帧控制和 423 帧有限旧功能回归及独立回读通过 | [完整源码、统一构建与新原件](tools/current_runtime/rankn_i64_integrated1409_v1/README.md)；有限旧功能回归不等于原 35 组全部通过 |
| HIA rank-N I64 dimension-list reductions / 1407 | 新增 `sum/amin/amax` 多轴归约；489 个固定 Torch 输入、47,694 次归约选择、45,342 个精确输出及 3,012 个预期拒绝通过；16,247 帧独立回读，另含真实 OOM 后小操作恢复 | [HIA 实现](tools/current_runtime/rankn_i64_multi_reduce_v1/README.md)与[完整验证和可恢复原件](tests/rankn_i64_multi_reduce/README.md)；限定 CPU I64、rank 0–64、无梯度，完整声明与系统合同仍未闭合 |
| [HIA broadcast shape source and cold build](evidence/broadcast-shape-native-source-cold-20261212/README.md) | Complete HIA module, native ELF and strict-reader source admission | 119,182 original cases + 61 controls; all 119,243 result schemas and 25 damaged-reader controls verified in source-only checks. Original native launch is retired_unobserved; native numerical qualification and Tensor integration remain open. |
| [Rank-N candidate original 143–146 regressions](evidence/rankn1347-original143-146-code-native-20261212/README.md) | Four original native gates and complete independent replay on exact b89a/5817 | 1,190 clone; 2,730 is_contiguous; 1,428 contiguous; 4,717 is_set_to cases. All 170 validation sources and selected reference/index archive published; large native/Owner payloads remain external dependencies. |
| HIA huge-empty output layout / 1396 | 修复超大空张量的 6 次默认输出布局差异；固定 Torch 对照、完整 2,559 对布局／1,334 个单轴输入／1,656 个 Tensor 及旧功能回归通过；实际 OOM／恢复和独立回放通过 | [完整 HIA 修复与原始记录](tools/current_runtime/rankn_i64_empty_layout_v1/README.md)；保留 1 项已明确的输入构造边界差异；全量 PyTorch 合同继续推进 |
| HIA rank-N I64 single-axis reductions / 1394 | 两次完整冷构建一致；1,334 个固定 Torch 输入、108,368 次归约选择及 480 次非法轴请求通过；11,052 帧独立回放、16 次真实 OOM／64 次恢复与原 Tensor／有限旧功能回归通过 | [完整实现、原件与复现](tests/rankn_i64_dim_reduce/README.md)；15,423 份原件完整归档并恢复校验；仅闭合所列 CPU I64 单轴接口，完整 API 与系统合同继续推进 |
| [Rank-N Tensor first execution](evidence/scope-rankn1347-first-execution-code-results-20261212/README.md) | Native core, alias and protocol gates plus independent complete replay | Exact b89a/5817 candidate: 1,998 core + 2,268 alias + 115 protocol cases, 276,312 native frames; 38 complete source files and results. Owner33 is HIA-model-only; full raw archive publication, legacy/resource and full PyTorch qualification remain open. |
| [HIA broadcast offset native gate](evidence/broadcast-offset-native-and-pure-20261212/README.md) | Direct machine-code execution and strict fixed-case readback | 109,076 frozen cases + 49 controls; all 109,125 frames independently read back; all 837 originals restored. Standalone helper only; Tensor and full PyTorch qualification remain open. |
| [Rank-N broadcast shape reference](evidence/scope-broadcast-shapes-reference119182-20261212/README.md) | Complete fixed PyTorch shape comparison | 119,182 original cases; 119,178 comparable cases agree, four rank ABI boundaries retained; all 191 originals restored. Shape arithmetic only; Tensor and full PyTorch qualification remain open. |
| HIA rank-N I64 default output layout / 1383 actual native | 2,559 对真实 PyTorch 输入、7,677 次请求；7,485 个成功输出的默认 shape／stride／物理字节一致；8,109 帧独立回放及完整归档恢复通过；新映像通过原 Tensor 与旧功能共存回归 | [完整实现、原件和回归](evidence/rankn-i64-default-native-20261212/README.md)；超大空张量仍有 6 次操作接受域差异及 1 项输入构造差异，完整保留并继续闭合 |
| [Rank-N geometry 1347 source](tools/current_runtime/tensor_rankn_geometry_v1/PROTOCOL.md) | Complete source and one independent cold build | Wire 147 v1, CPU dtype 0/1/2/4/5/6, rank 0..64; 53 production files, 26 compiled units and one link; 933 originals fully restored. Runtime and full PyTorch qualification remain separate. |
| HIA rank-N I64 broadcast add/sub/mul / 1365 actual native | 2,401 对真实 PyTorch 输入、7,203 次请求及实际 OOM／恢复通过；新映像另行通过原 1,656 个 Tensor 案例和旧功能共存 | [完整实现、独立回放和回归](evidence/rankn-i64-binary-native-20261212/README.md)；149 明确输出 C-contiguous，4,602 项默认 Torch stride 差异完整保留；默认布局由 150 后继独立验证 |
| HIA rank-N I64 sum/prod/amin/amax / 1353 actual native | 新增四个 rank 0–64 全轴归约；1,263 个真实 PyTorch 输入、5,052 次请求通过；新映像另行通过原 1,656 个 Tensor 案例与旧功能共存回归 | [实现、独立回放及新映像回归](evidence/rankn-i64-reduce-native-20261212/README.md)；限定 I64／CPU／无梯度，全 API 和按轴归约仍另行实现 |
| HIA checked rank-N broadcast iterator / native | 原 109,076 个算术案例和 43 个协议控制全部机器码通过；109,119 帧、54,247,105 原始传输字节独立回放通过 | [可重建源码、完整原件及恢复回放](evidence/rankn-broadcast-native-20261212/README.md)；广播 Tensor 算子另行接入 |
| HIA checked rank-N broadcast shape planning | New source; 119,182 guarded arithmetic cases and 20 semantic mutation controls passed; refusals preserve all memory; complete original results archived; native integration pending | [`evidence/rankn-checked-broadcast-shape-model-20261212`](evidence/rankn-checked-broadcast-shape-model-20261212) |
| HIA rank-N Tensor / 1347 actual native | 修复真实编译失败；两次完整 26-object 冷构建逐字节一致；1,656 个 PyTorch 对照案例、实际 OOM／释放恢复、旧算子共存和完整回滚通过 | [完整实现与实际证据](evidence/rankn-native-tensor-20261212/README.md)；覆盖 rank 0–64 的六 dtype 存储／几何／生命周期，高维通用算子、AD 和完整原 35 组仍独立验收 |
| HIA checked rank-N iterator / native | 原 42,218 个算术案例及 29 个协议控制全部通过机器码执行；完整 42,247 帧独立回放通过 | [可重建源码与完整原件](evidence/rankn-native-iterator-20261212/README.md)；此项为独立迭代器验证，Tensor ABI 另行验收 |
| HIA checked rank-N broadcast iterator | New source; 109,076 independent arithmetic cases and 15 semantic mutation controls passed; all original model records archived; native Tensor integration pending | [`evidence/rankn-checked-broadcast-iterator-model-20261212`](evidence/rankn-checked-broadcast-iterator-model-20261212) |
| HIA `is_contiguous(memory_format)` / 1317 actual native | All 2,730 cases / 5,460 queries plus 20 extra queries and 32 packet refusals passed native and complete replay; 44,183 frames / 96,577 Owner observations | [`evidence/is-contiguous144-is-set-to1317-code-native-20261212`](evidence/is-contiguous144-is-set-to1317-code-native-20261212) |
| HIA `contiguous(memory_format)` / 1317 actual native | All 1,428 cases / 214 backward cases passed native, full replay and HIA model; 36,630 frames / 87,725 Owner observations; selected archive restored | [`evidence/contiguous145-is-set-to1317-code-native-20261212`](evidence/contiguous145-is-set-to1317-code-native-20261212) |
| HIA checked rank-N strided iterator | New source; 42,218 independent arithmetic model cases and 12 semantic mutation controls passed; complete original model records archived; native Tensor integration pending | [`evidence/rankn-checked-iterator-model-20261212`](evidence/rankn-checked-iterator-model-20261212) |
| HIA `clone(memory_format)` / 1317 actual native | Original 1,190 cases + 10 protocol controls; 240 backward calls; all 26,097 frames / 8,382 Owner records passed complete replay | [`evidence/clone143-is-set-to1317-native-pure-20261212`](evidence/clone143-is-set-to1317-native-pure-20261212) |
| Final 1300 mathematical gates: selected archive complete | All three actual Git volumes available; 2,380 originals / 165,352,458 bytes restored with original modes; large Owner corpus remains external | [`evidence/softmin-final1300-original-native-pure-20261211/archive`](evidence/softmin-final1300-original-native-pure-20261211/archive) |
| HIA `Tensor.is_set_to` / 1317 actual native | 4,717 cases / 18,868 queries; native, full physical replay and HIA predicate model passed; 15 fields per Tensor, 259,168 Owner observations | [`evidence/is-set-to1317-code-native-20261212`](evidence/is-set-to1317-code-native-20261212) |
| HIA `Tensor.is_set_to` / 1317 | Complete source admission and own 26-object cold build passed; relocated objects and full image match; runtime qualification separate | [`evidence/is-set-to1317-source-cold-portable-20261212`](evidence/is-set-to1317-source-cold-portable-20261212) |
| Original 35-group preparation / v2 | Original declaration gate preserved; 24 declarations; 47 contract and 43 source refusals passed; numerical tail separate | [`evidence/original35-declaration-domain-source-20261212`](evidence/original35-declaration-domain-source-20261212) |
| `contiguous(memory_format)` / combined 1313 | 1,428 cases passed model, native and pure; 214 backward observations; 36,630 native frames | [`evidence/contiguous145-composed1313-code-native-20261212`](evidence/contiguous145-composed1313-code-native-20261212) |
| `clone(memory_format)` / combined 1313 | 1,190 original cases retained; 10 protocol controls and complete 26,101-frame replay passed; original failure preserved | [`evidence/clone143-combined1313-native-pure-20261212`](evidence/clone143-combined1313-native-pure-20261212) |
| [Typed detach and is_contiguous native/pure](evidence/typed-detach-is-contiguous-20261212/ROOT_REVIEW.md) | Typed21 +21 lifecycle on506b; query2730 /5460 original queries on95b; all actual records replayed | 30 production/reference/reader files and small results included; three large archive volumes and external raw index remain pending. |
| [Combined HIA memory formats: 1,313 functions](tools/current_runtime/integrated_memory_formats1313_v1/README.md) | Complete source plus own and relocated native builds | 143/144/145 kernels and typed detach; 26 full objects and executable reproduce exactly; numerical qualifications remain separate. |
| Final1300 original mathematical native and pure gates | [Actual completed 1,576 main +40 Saved-alias +110 lifecycle cases](evidence/softmin-final1300-original-native-pure-20261211/ROOT_REVIEW.md); two fresh original800 source admissions and complete 73,099-frame replay | Exact 3b747a45 source /1d2a9172 image. Code and small reports included; three selected archive volumes and larger raw frames remain external. Full API/system closure is unchanged. |
| Completed Expm1 exact1247 / LogSoftmax1257 replay | [Full execution source and actual results](evidence/expm1247-and-log1257-complete-native-pure-20261211/README.md): Expm1 original6394 +42 lifecycle +4 resources; LogSoftmax462 /465 sessions complete post-native pure | Candidate-specific results. Original failed LogSoftmax integrated gate remains failed; all selected large reports restored from included metadata archive. Raw frame/Owner contents remain external. |
| Relocatable final1300 build + own second cold | [Portable build commands](tools/current_runtime/integrated_retaintrue_math1300_v1/BUILD.md) and [actual complete evidence](evidence/final1300-portable-build-and-second-cold-20261211/README.md) | Fresh directory reproduces all 26 object files and full ELF byte for byte; separate second cold also passed. Build-only scope; compiler/linker supplied separately. |
| Integrated retained-gradient + exact math1300 | [Complete HIA and actual original250/new60 native](evidence/integrated-retaintrue-math1300-code-native-20261211/ROOT_REVIEW.md): 310 native processes; 15,820 frames; own 26-unit cold image | Complete original models/Owners match. Full800, mathematical pure qualification, further cold builds and raw supplement are separate records. |
| Exact Softmax/Softmin backward1300 | [Complete HIA source and original1576 main](evidence/softmax-backward1300-code-native-main-20261211/README.md) | Own image passes all 1,576 original main cases / 2,592 backward calls; historical171/428 failures preserved. Full raw archive external; pure/full800/two-cold and later composition remain separate. |
| Exact1247 fixed36 axis native and pure | 36 original Softmax/Softmin forwards; 603 frames; 308 complete Owners; independent physical archive restoration. Main backward/alias/lifecycle and full contracts remain separate. | [Code](tools/current_runtime/softmax_axis36_qualification_exact1247_v1) · [Actual evidence](evidence/softmax-axis36-exact1247-native-and-pure-20261211/README.md) |
| Scoped input verification for unchanged 1257 HIA functions | Two complete source profiles passed in 837.095s; 117 refusals + 3 positives; original budgets retained | SOURCE only; later 462-case native run has 459 pass / 3 rollback-control failures, fully disclosed |
| retain=True Saved-error correction (1271 internal functions) | Own 25-unit cold build; original250 and new60 models/native passed, 15820 native frames | Bounded retained-gradient effects; complete baseline and twelve-field new60 comparisons preserved |
| Scalar Softmax NaN correction (1295 internal functions) | One independent 26-unit cold build; all 24 original scalar native cases, 946 frames | Full-main attempt fails vector case 99; complete scalar bytes and failure disclosed |
| Integrated math + targeted gradients (1295 internal functions) | SOURCE and all 26 compiler units; original 250-case / 1000-round model passed | Three whole-parent inverses; no linked/native qualification or API completion credit |
| Exact1247 actual two-cold products / source reports | Two independent 25-unit builds; 52 tool processes and complete file comparisons; all 50 objects and 2 ELF files archived | Actual source/cold passed; no Tensor/autograd runtime qualification; 5,046 transitive originals explicitly outside this bounded packet |
| Retained intermediate gradients bb89 / 1,271 functions | 25 production files; fixed 250 cases / 1,000 rounds; own native 13,084 full frames, 221 rollbacks and 24 semantic commits | Fixed domain passed; new retainTrue baseline has 29 differing cases / 60; one cold only, no full800/two-cold transfer |
| LogSoftmax1257 runtime source / exact1247 original35 binding | 7 production files; actual full800 source admission, 47 refusal controls, 1,758 input identities; genuine cold9992 binding | Source admission passed; runtime ancestry cost exceeds unchanged 1,800s budget; original35 numerical outcome pending |
| 中间目标传播与 Saved 错误状态修复 | [75 份实现文件及实际原生记录](evidence/targeted-grad-saved-exception1270-code-native-20261211/ROOT_REVIEW.md)：`caff4abb…` 原四条失败已修复；250 案例／1,000 轮有界模型与 12,854 帧真实 native 回放通过，406 次完整回滚及 4 次语义错误提交均匹配 | 包含完整 HIA 与 664 份选定原件；200 轮 retained-intermediate 仍明确不支持；全量逐帧归档、完整 800／两冷及 API 合同另行验收 |
| LogSoftmax 的 NaN 字节修复 | [完整 HIA 层及实际机器码证据](evidence/logsoftmax-private-nan1257-complete-v1/ROOT_REVIEW.md)：`7b29179f…` 原 345 例逐位一致，45 有限值回归保留；25 单元重新编译和链接通过 | 本次执行实际 70 函数算术闭包；完整 runtime 只完成构建，Tensor／Owner／自动求导及完整 800 来源仍需同源验证 |
| 原 35 组的完整 SOURCE 恢复 | [87 份生产文件与实际 9bb8 原件](evidence/exact1247-original35-source-completion-v1/ROOT_REVIEW.md)：完整 56 文件逆像、800 来源及原 dtype／资源／执行控制均通过；497 份声明原件恢复核验 | 原 35 组／16,365 例、76 控制、F64 视图和资源矩阵保持原要求；SOURCE 通过不等于这些原生数值门通过 |
| RReLU／Rsqrt 来源准入 | [89 份生产文件与原控制](evidence/exact1247-rrelu-rsqrt-source-completions-v1/ROOT_REVIEW.md)：`241f48b0…` 原 99d9／99da SOURCE 和完整 800 来源恢复通过 | 143 份声明原件已恢复；传递输入未全部入包；同源数值、RNG 和资源门仍待执行 |
| Neg／Softmax 四组模型的完整原件 | [可恢复归档与实际报告](evidence/negative-softmax1251-four-models-20261211/README.md)：`c5e448bb…` 原 1,576 主案例、40 别名＋110 生命周期、205 几何帧及 36 轴案例；136,826 份原件逐份恢复核验 | 完整逻辑数据约 47 GB，实际逐份恢复而非同时展开；模型未授原生或 OS 回滚资格，140 条无独立原始前后态的调用保留边界 |
| Neg／Softmax 的目标梯度入口后继 | [完整 14 个新增 HIA 函数与实际原 290 例](tools/current_runtime/negative_softmax1265_targeted_entry_v1/README.md)：`5706715a…` 的来源、25 单元编译和 290 案例／870 轮模型全部通过 | 独立候选；原生、OS 事务及完整 800 仍待验证；本增量包含完整代码与实际报告，较大原始帧集未包含在本包 |
| 目标梯度的单 Owner ABI 修复 | [6 个实际 HIA 函数与原始证据](tools/current_runtime/targeted_grad_single_owner_1251_v1/README.md)：`5bc91c0c…` 原 25 单元编译、一次独立冷构建和完整 250 案例／1,000 轮原生回放通过；12,713 帧响应及完整 Owner 逐字节一致，503 次错误回滚通过 | 原模型 507 数值对照、153 异常匹配、340 明确不支持保留；原生错误帧观察器失败及完整修正逆像保留；中间目标、完整 800 来源封存、两冷构建资格及完整 API 验收仍待闭合 |
| 冻结 1247 数学候选的完整 SOURCE 恢复 | [实际 9794 完成证据与全部原件](tools/current_runtime/softmax_exact1247_source_protocol_bridge_v2/evidence/actual9794-v1/ROOT_REVIEW.md)：46 项局部控制、25 个物理编译单元、1,548 份来源到原始 800 的完整逆向通过；桥的 26／14／11 项原拒绝全部通过，20 份完成记录及共 183 份原件已恢复核对 | 来源仍为 `241f48b0…`；同源冷构建和原始数值／资源门分别验收，历史 9428 未知终态继续保留；归档列明全部 1,548 来源身份，但只收录明确声明的完整文档与编译目录 |
| 冻结 1247 的 Expm1 三项来源门 | [58 份完整生产源码及 86 份原件](evidence/exact1247-expm-source-binding-recovery-v2/ROOT_REVIEW.md)：99／38／40／11 项来源控制、1,704 份来源到原 800 的完整逆向通过；原打包失败与修正逆像保留 | 绑定 `241f48b0…`；原 6,394 主例、42 生命周期、4,080–4,095 批次及四项 C/F 资源场景仍须在同源实际映像执行 |
| 冻结 F32 Softmax／LogSoftmax 的云端原生门 | [GitHub 运行 48819346729](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/48819346729)在 `8c41313c…` 实际通过 146 份输入绑定、隔离重编译／链接及两映像 1,404 帧；690 官方前向例＋12 继承控制全部通过，[完整日志与收据](docs/native-softmax-ci.md)已发布 | 只绑定 `d2ec127b…` 冻结前向来源；后继整镜像、反向、完整原始组及系统合同须各自实际验收 |
| Neg 与反向修复的 1257 来源合流 | [完整可逆生产组件](tools/current_runtime/integrated_softmax_negative1257/README.md)及恢复包已发布：3 个原函数替换、4 个原 Neg 辅助函数，1,250 个选定函数体不变；完整父源双逆向、原解析器、SSA 和损坏拒绝通过 | `d624a5b5…` 为源码资格；后续标量／非末轴合流及完整 800 来源链、冷构建和原生数值验收分别绑定 |
| F32 Neg 与精确 Softmax 合并 | [40 项完整源码与证据](evidence/negative-softmax1251-source-20261211/ROOT_REVIEW.md)：3 个整函数替换、4 个 HIA 辅助函数；其余 1,244 个父函数原字节不变，原解析器／全函数 SSA／完整父源码逆向及 18／36 来源控制通过；135 份原件已恢复核对 | 来源 `c5e448bb…` 与 `241f48b0…`、独立 backward 合并候选分别绑定；四组模型结果另列，whole-800、编译、冷构建和原生验收仍须完成 |
| 冻结 1247 候选的原始数值门接入 | [完整来源恢复与接入源码](evidence/exact1247-recovery-qualification-source-20261210/RESULTS.md)：18 份证明桥源码与 21 项准备拒绝；17 份 Softmin 接入源码与 94 项拒绝／10 项正控；Rsqrt、RReLU 和冷构建控制器完整逆向核对 | 原 SOURCE9428 未知终态保留；SOURCE9794 已完成并见上方证据，同源冷构建与原始数值／资源门仍分别验收，独立跨边梯度返回元数据仍未实现 |
| F32 Neg 输出与传入梯度布局 | [29 份完整生产文件与实际来源终态](evidence/negative-f32-preserve-format-source-20261210/CURRENT_RESULTS.md)已发布；18／36 来源控制、18 项框架拒绝、24 个编译单元及 1,528 份来源到 800 的完整还原通过；全量证明、36 份终态原件已恢复核对 | 独立来源 `d2e8dac7…`；290 例／870 轮模型在单独 `ea34c83e…` 观察候选上执行，保留旧 38 例失败和未观测字段；该独立来源的冷构建与原生总体仍待完成；1247 合流另见上方 `c5e448bb…` 候选 |
| 1247 函数 Softmax／Softmin 来源增量 | [91 份完整生产文件、58 项配套证据与三个验收控制器](evidence/exact1247-source-models-20261210/README.md)已发布；四组纯模型结果、46 项局部控制、92 次拒绝、25 个物理编译单元通过；323 份选定原件已恢复核对 | 冻结来源 `241f48b0…`；历史来源作业 9428 的监督进程未确认终态；恢复 9794 已实际完成，完整证据见上方；冷构建、原始原生总体和独立修复合流仍待完成，不能转移其它候选的资格 |
| 共同来源组合与输入遍历修复 | [92 份完整生产文件和实际 SOURCE 终态](evidence/common1217-source-and-input-sharing-20261210/README.md)已发布：65／130 来源控制、32 次验收记录拒绝、24 个编译单元、1,388 份来源到原始 800 的完整还原通过；独立差分确认原 1,363 份完整字节相同，恰增加 22 份核验器文件 | 冻结来源 `00c1e41e…` 的多元素 Saved 别名和 softmax 舍入问题保留真实失败，由独立后继修复；此父来源尚未启动冷构建或原生验收，继承的 861 项控制仍在最终共同冷构建执行 |
| 输入梯度 preserve 缓存修复 | [13 份完整生产源码与实际源码验收](evidence/incoming-cache1179-source-v2-20261210/README.md)：31 项反例／62 次拒绝、5 项合同拒绝、24 个实际编译单元，以及 1,137 份来源到原始 800 的完整逆向全部通过；只改一处原函数并新增两个 HIA 函数 | [1,443 份完整原件归档](evidence/incoming1179-complete-source-raw-20261210/README.md)已恢复核对并发布；绑定独立源码 `2f97263d…`，原反例构造失败保留。该候选的原生映像验收仍待完成，结果不转移到共同候选 |
| Expm1 共同来源验收接入 | [44 份完整生产文件与实际 SOURCE 结果](tools/current_runtime/integrated_activation1217_expm1_binding_v3/evidence/source-only-v3/README.md)已发布；1,474 份来源到 800 的完整逆向、原 99／38 项来源控制、11 项协议拒绝及 14 项证明适配拒绝通过，108 份声明原件全部恢复核对 | 绑定 `00c1e41e…`／`7867c67d…` 的来源验收；保留原 6,394 例、42 项生命周期、固定 4,080–4,095 批次及 4 项资源场景，仍须在后继实际新映像执行。小归档列明 1,293 份外部来源捕获文件的身份，不声称包含其全部物理文件 |
| Expm1 在最终 1177 上的独立组合 | [32 份生产文件和实际源码门](evidence/expm1186-controls-v2-source-20261210/README.md)已发布：79 项反例／158 次拒绝、24 个实际编译单元、1,220 份完整来源到 800 的逆向均通过；保留全部原数值代码、参数上限和预算 | 此结果绑定 `7ecf8c44…`；尚未执行该候选的原生映像，继承的 861 项反例在共同冷构建中执行一次 |
| Rsqrt 共同来源验收接入 | [50 份完整生产文件与实际 SOURCE 结果](evidence/rsqrt-common1217-source-binding-v2-20261210/README.md)已发布；77／99 项原来源控制、16 项元数据、11 项协议、13 项证明适配及 2 项原 profile 拒绝通过，1,421 份来源到 800 的完整逆向通过 | 三个原阶段均保持 7,200 秒预算；旧超时失败完整保留。绑定 `00c1e41e…` 的来源资格，原 13,276 例、13,203 梯度例、42 项生命周期和 4 项资源场景仍须在后继新映像实际执行 |
| Rsqrt F32 源码与参考验收 | [98 项完整发布](evidence/rsqrt-f32-source-reference-model-20261210/README.md)包含 68 份实现／验证文件及三卷原件归档；1,719 份原始文件经独立恢复逐字节核验。13,276 项参考、42 项生命周期和 4 项资源用例分母保持原样 | 当前为源码、参考与描述符模型证据；Rsqrt 原生映像验收仍须完成，参考结果不转移到新源码身份 |
| 默认 800 运行时 | [完整托管产物独立回读](validation/current-runtime800/native-execution-20261208/README.md)通过原 35 组／16,365 例，以及独立 F64 视图 1,124 例／1,175 会话 | 默认入口继续保留；后继候选须在自己的映像上重新执行所需完整门 |
| 共同候选的原 35／76 组接入 | [42 份完整验收接入源码](evidence/common1217-original35-source-20261210/README.md)及[14 份执行控制器和资源读回源码](evidence/common1217-original35-execution-source-20261211/README.md)已发布；88 项控制器拒绝、资源 32 项继承／64 项新增拒绝通过，79 份完整原件已还原核对，保留原 35 组／16,365 例、F64 1,124 例／1,175 会话和 7 个资源场景 | 当前控制器绑定冻结的 `00c1e41e…` 与来源核验器 `7867c67d…`；缺少真实冷构建、映像或计数绑定时先拒绝。该父来源的 Saved 别名和数值缺陷由独立后继修复；原 76、模式及全部原生组仍须在新映像实际执行 |
| Owned 视图梯度修复 | [固定原批 64–71 的实际执行](evidence/owned1177-original-batch64-71-executed-20261211/README.md)通过 8 例、16 次反向、1,404 帧和 328 份完整 Owner 回读；案例 71 的持有别名与梯度在同一 Storage／Version 上从版本 0 更新到 1 | 该结果绑定源码 `3d93d169…` 和 ELF `b2c63649…`；原完整 4,014 例和最终后继映像的验收仍须完成 |
| grad_fn／模式与最终视图／Saved 修复 | [grad_fn 完整源码和观察器](evidence/gradfn-mode1177-source-and-observers-20261210/README.md)及[最终组合源码证据](tools/current_runtime/integrated_activation1177_view_saved/evidence/source-only-v1/RESULTS.md)全部发布，共 43 份生产文件、35 份证据文件；最终源码 `9e65a4c2…` 通过 24 个编译单元、54 项本层破坏控制／108 次拒绝与 1,124 份来源到 800 的完整逆向 | 后继仍须在自己的实际映像上完成原始组及所有依赖验收；旧映像通过记录不能转移。RReLU 创建次序和梯度缓存后续修复按各自源码身份另行验证 |
| Expm1 非连续种子反向修复 | [实际原生与完整纯读结果](evidence/expm1104-actual-native-summaries-20261210/README.md)：源码 `649ecc98…`／ELF `4c79b883…` 的两次独立冷构建、原批 4,080–4,095、完整 6,394 例＋42 项生命周期，以及另列的 4 项 C/F 资源用例均通过；完整终态与纯读报告已发布 | 全部原件归档已通过恢复核验，49 个原始分卷及 2 个目录分卷待上传；结果只绑定该独立源码／映像，后继共同候选仍须重新执行原门 |
| RReLU 共同来源验收接入 | [47 份完整来源文件与实际 SOURCE 结果](evidence/rrelu-common1217-source-binding-v2-20261210/README.md)已发布；原 41 份验证输入与远端完整 Git blob 相同，5,452 项来源拒绝、完整还原到 800、原 11 项协议拒绝及 19 项新增证明适配拒绝通过 | 绑定 `00c1e41e…` 的来源验收；1,754 例及其首次／重复反向、100 项拒绝、116 项生命周期、4 项资源和完整 RNG 状态仍须在后继的实际新映像上执行，旧映像结果不转移 |
| RReLU Saved 创建次序修复 | [完整生产源码与实际预检终态](evidence/rrelu-saved-order1177-source-20261210/README.md)：私有 noise 先于输出分配；其余 1,176 个函数保持原字节。7 帧原始 Owner 复现、两个 Saved getter、三次审计、8 项语义反例／16 次生产拒绝及 1,145 份完整来源到 800 的逆向通过 | [两个完整归档分卷与恢复程序](evidence/rrelu-saved-order1177-complete-raw-20261210/README.md)已发布，2,835 份原件均已恢复核对；修复后原生映像验收仍待完成，默认 800 入口不变 |
| F64 sqrt EXHA 后继 | [packet 后继](tools/current_runtime/f64_packet_exha_amd/README.md)通过原严格 55 例数值检查及后继独立读回，保留原 CI 读回失败；[公开 tensor 后继](tools/current_runtime/f64_tensor_exha_current/README.md)通过 279 例／620,524 元素及完整回读；最终 `9e65a4c2…` 已逐体继承全部 31 个 EXHA 函数 | 旧 RNE 与固定 Torch 路径差异的失败记录保留；已继承的源码仍需最终新映像验收，CPU 路径约束保持原合同 |

Owned 回归的完整发布包保存 4,163 份逻辑记录、378,167,253 字节，恢复后逐件核对原始内容和模式。固定官方 wheel 与 12,567 个安装成员是明确声明的外部依赖；全部 960,808,039 字节已再次按原参考读取规则验证。它们不计作包内的原始归档字节。

最终候选的 PReLU 与 nan_to_num 源码接入已通过，分别保留原 23／20 份来源文件及全部原谓词。完整执行控制器仍要求 PReLU 的 11,152 例、57 项拒绝、103 项生命周期和 2 项资源场景，以及 nan_to_num 的 9,872 例、204 项拒绝、43 项生命周期和 2 项资源场景。当前新实现继续补 F32 `rsqrt` 前向、Saved result 和一阶反向；这项工作在独立目录进行，尚未获得原生运行资格。

固定 1009 候选的[托管运行 48644810491](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/48644810491)已结束且结果为成功，绑定提交 `138401f2702333247e2cf610e37011d8838fcf6d`。该托管产物的完整独立回读仍待完成，不能作为最终 1177 候选的资格。下一步依赖与完整目标见[继续执行计划](docs/continuation-plan.md)。

## original35 资源验收的后继源码

[1173 资源准入源码](tools/current_runtime/original35_activation1173_resources_templates/README.md)及[完整源码证据](tools/current_runtime/original35_activation1173_resources_templates/evidence/source-only-v1/README.md)已提供 17 份实现文件。原有 10 项拒绝检查、52 项新增图域检查、32 项完整 Owner／实际请求检查，以及 53 项绑定拒绝检查均已实际通过。发布的 35 份文件包括可逐字恢复的 34 份原始输入和输出，共 6,926,084 字节。

这一层从完整 Owner 字节解析公共 Tensor 句柄的代次、存活状态和反向根节点，核对全部 84 字描述符及完整可达关系；源码绑定器要求实际成功的 1173 冷构建与重新生成的全部 206 份观察器逆像。当前发布的是尚未填入实际 ELF 与适配器身份的源码模板。原始 35 组／16,365 例、额外 F64 1,124 例／1,175 会话及资源预算均保持原要求；后继原生执行和新增 Owner 记录的最终独立读取仍需完成。这些源码检查没有授予数值或资源运行资格。

## 各组件发布时的实现与验证记录（2026-12-10）

以下保留各组件当时的范围和原始状态；当前后继候选的状态以上表及其固定身份证据为准。

已经完成两次实际冷构建及有限范围运行验收的激活函数组合包含 **1,083 个 HIA 函数**。后续 PReLU／nan_to_num 组合包含 1,119 个函数，首次冷构建发现跨 block 重复 SSA 名，真实编译失败，依赖的数值验证没有启动。新的 [SSA 修复层](tools/current_runtime/integrated_activation1119_ssa/README.md) 对 11 个函数中的 12 处局部绑定进行确定性重命名，完整逆向恢复原源码，所有 23 个物理编译单元实际编译通过；原失败与全部诊断均已完整发布。后续实际运行暴露了 PReLU 公共 Tensor 句柄被当作内部节点的问题；修复已纳入后续组合，修复后 1154 的两次独立冷构建已完成；严格机器码数值验收及完整回读继续执行。此处的函数数是实现规模，完整 PyTorch 声明和系统合同仍按上面的独立账本计数。当前默认 800 源码入口继续保留；新候选尚未完成替换默认入口所需的完整验收。

| 已发布证据 | 本次实际范围 |
| --- | --- |
| [1083 冷构建与 Mish](tools/current_runtime/integrated_activation1083/evidence/cold-mish-pass-v1/README.md) | 两次实际冷构建及同一映像上的 Mish 专项与完整物理回读 |
| [GLU](evidence/glu1083-private-scalar-fixtures-20261210/README.md) | 6,346 个主例、3,389 个反向、55 项拒绝、35 项生命周期及前后向真实内存不足／恢复；完整机器码执行与回读通过 |
| [继承的同视图案例](tools/current_runtime/integrated_activation1083_inherited_same_view/RESULTS_V1.md) | 72 项实际执行及独立回读，含 60 项激活函数与 12 项 Softmax／LogSoftmax |
| [元数据](tools/current_runtime/integrated_activation1083_metadata_v2/RESULTS_V3.md) | 804 项实际执行及独立回读，保留原失败及明确的观察器修正 |
| [原始混合图](tools/current_runtime/integrated_activation1052_mixed_ownership1083/evidence/executed-v3/RESULTS.md) | 1,092 项：732 项图矩阵、264 项修改、72 项释放及 24 项错误；实际执行和完整物理回读均通过 |
| [补充混合图](tools/current_runtime/integrated_activation1083_additional_mixed/RESULTS_V2.md) | 844 项 Mish／SELU 混合图及独立回读；不包含 GLU 混合图或修改案例 |
| [混合图反向的内存不足与恢复](tools/current_runtime/integrated_activation1083_mixed_resource_v4/evidence/executed-v4/RESULTS.md) | 2 例、4 次成功反向、6 次真实资源拒绝；375 帧、115 份完整 Owner 和 11,010,048 次数值比较经完整回读 |
| [SELU 与 24 项同视图检查](tools/current_runtime/evidence/selu1083-same-view24-qualification-20261210/README.md) | SELU 2,680 项主例、1,344 项反向、26 项生命周期和真实前向内存不足恢复，以及另行记录的 24 项同视图回读 |

这些运行证据仅绑定 1083 的源码 SHA256 `c17b578ffcb56e2895efc4e54c88226499d9a4ce3c2fdc5a525b8240696ff214` 和 ELF SHA256 `672d7d3bfafa29f4a470e81a9babef62951c59635219ef1f545376c6470d5289`，不会自动转移到后续组合。报告归档与原始逐帧、Owner 字节的保存范围由各证据说明明确列出。

[F32 nan_to_num v4](tools/current_runtime/nan_to_num_f32_v4/README.md) 已新增原生前向、一阶反向与布局逻辑，完成完整 800 来源逆向验证、62 项源码破坏控制、冻结工具链解析与分区。实际 HIA 解释器通过 20,160 次数值字比较及 7,505 项布局输入的 22,515 次布局比较；这是源码模型证据，尚未赋予机器码运行资格。早期两次布局失败与源码封存入口失败均随证据保存。

[F32 CELU](tools/current_runtime/celu_f32/README.md) 已发布完整组件源码及原始参考／模型证据。独立组件在固定 1083 来源上包含 1,095 个函数，完整源码逆向与 197 项本地破坏控制通过。修复负 NaN alpha 的符号／载荷后，整数 HIA 模型的 1,600 个案例、32,730 个原始 F32 数值字及前后向布局全部通过；最初的 685 个数值字差异和两次源码驱动记录均完整保留。两份可恢复归档合计保存 393 个成员条目、224,926,830 字节，包含重复封存的来源；每个条目的大小、模式与哈希已经核验。该结果是源码／模型资格，尚非 CELU 机器码运行资格。

SSA 修复的独立源码复核覆盖全部 1,119 个函数及完整 ABI；822 个来源文件还原至原始 800 源码，61 项新增完整源码破坏分别被两条生产检查拒绝，共 122 次拒绝。原始 1,092 项混合图及其纯回读、Mish 专项均已完成新身份的源码接入，原数值谓词没有变更。完整归档保存 3,090 个原始成员、291,817,366 字节，另含一份内嵌目录；源码资格与冷构建、运行资格分别记录。

CELU 的[完整验收源码及严格参考](tools/current_runtime/celu_f32_qualification_v1/RESULTS_SOURCE_V1.md)已发布：原 1,600 项矩阵包含 1,224 个完整成功、336 个前向参数拒绝，以及 40 个前向成功后的反向系数拒绝；另保留 12 个 SavedVersion／错误优先级案例。全部四份原始研究观测保持一致，成功案例均增加首次和重复叶梯度、完整物理状态及梯度对象别名检查。359 项来源控制已通过拒绝验收，完整来源还原至 800 源码；1,020 份原件、99,833,616 字节已完整归档并恢复核对。两次冷构建、101 个原生子进程和完整物理回放仍须在新映像上执行，资源压力门由下述补充包接续验收；这些结果仍属源码和严格参考资格。

CELU 的[生命周期与资源补充源码及严格参考](tools/current_runtime/celu_f32_lifecycle_resources_v2/evidence/source-reference-v1/RESULTS.md)已发布。alpha 1.0 与 0.5 分别覆盖原 43 种生命周期场景；固定参考实际通过 86 个场景、92 次成功反向、20 次 SavedVersion 拒绝、10 次已释放 SavedTensor 拒绝及 4 项资源恢复参考。原 1,612 项矩阵及预期值保持不变，补充输入使用 F32 的 -0.5 覆盖非线性分支。153 项源码拒绝控制、31 项资源压力与 Owner 检查器控制，以及最终 1173 的完整 800 来源绑定和 11 项协议拒绝均已通过；参考进程前后均核对 12,567 个安装成员和全部 11 项来源条件。

该补充包包含 105 份发布文件，完整归档保存 1,170 份原件、98,286,642 字节，按 1,007 个内容对象去重并提供实际二进制分卷。原来源路径错误导致的失败、修正后的原始进程和所有参考观测均逐字保留。这里通过的是源码与严格参考；86 个原生生命周期案例、4 项真实内存不足／恢复及完整物理回放仍须在最终共同映像上实际通过。

[RReLU 算术与随机状态的完整原始证据](evidence/rrelu-f32-math-and-rng-20261210/README.md)已封存：保留原来的 1,826 个参考案例，其中 1,754 个成功、72 个参数拒绝。新增 14 个 HIA 算术/RNG 函数构成 1,097 函数的源码模型；前向和反向分别 107,766 个 F32 原始字、54,693 个训练噪声字以及每个成功案例完整的 5,056 字节 RNG 状态均与固定参考一致。独立回读还核对了完整原始记录、四个 RNG 函数的逐字节还原，以及参考 CPU 函数全部 3,733 字节机器码。

这一结果只证明所列算术与 RNG 源码模型。Tensor 分配、输出物理布局、梯度累积、SavedTensor 生命周期和内存不足恢复仍需由对应的 HIA 原生候选单独通过。包内完整保存 111 份原始文件、296,605,495 字节数据，提供可还原原始路径、模式和全部字节的 CAS 分卷；另行声明并锁定参考动态库。这里的 1,097 是内部函数数，完整 PyTorch API 验收分母与完成计数保持原有口径。

[RReLU 原生组件与冻结验收源码](evidence/rrelu-native-qualification-source-20261210/README.md)已发布：16 份完整组件文件在固定 1,083 函数来源上实现前向、反向、Saved noise、Generator 更新和布局分派，形成 1,102 函数的源码候选；23 个物理编译单元预检通过，首次 support ABI 准入失败完整保留。41 份冻结验收输入覆盖 1,754 个主例的首次与重复反向、100 个拒绝、116 项生命周期和 4 项资源场景。5,452 项源码破坏控制已全部拒绝，另行保留 14 项生命周期／资源源码拒绝控制。

完整归档保存 346 份原件、244,948,197 字节，包括扩展严格参考、Generator 专项探针、独立 Tensor 相位检查和编译记录；全部原件已按完整路径、字节和模式恢复核对。Generator 探针通过不代表 RReLU 原生运行通过。最终组合的来源绑定、两次冷构建、实际 RReLU 执行与完整纯回放仍须完成，完整 PyTorch 声明及系统合同闭合数保持不变。

[1173 RReLU 整合候选](tools/current_runtime/integrated_activation1173/RESULTS.md)的完整源码已发布：在修复后的 1154 来源上新增 19 个函数并接入 6 处共享分派，形成 **1,173 个函数、16,119 个 block、24 个物理编译单元**。原 RReLU 算术、Generator、Tensor 和布局函数保持完整字节一致；检查器同时还原整个 1154 父来源、独立的 1102 RReLU 组件以及原始 800 来源。935 份完整来源输入、107 个本层源码破坏案例／214 次拒绝、2,158 项类型成员检查、332 项梯度路由检查及全部 24 个实际编译单元已通过源码准入。

本次包含 14 份生产源码、31 份发布文件，归档逐件保留 318 份原始记录、118,020,045 字节，包括完整编译输入和对象、来源证明、控制记录、日志及先前预组合状态。额外的 735 个完整来源反例／1,470 次拒绝与两次独立 24 单元编译、链接由单独冷构建记录确认。1173 的机器码数值、完整 RNG、SavedTensor、真实资源耗尽／恢复及原始 35 组与 F64 全量回放仍须实际执行；源码函数数不增加完整 PyTorch 声明或系统合同的闭合数。

[1154 集成与 PReLU 公共句柄修复](tools/current_runtime/integrated_activation1154_prelu_handle/RESULTS.md)的完整源码已发布。集成层保留 CELU、GELU 的原始 HIA 数值函数，152 个源码破坏案例产生 304 次拒绝。PReLU 修复将权重参数的查询从 `resolve_handle` 改为 `public_node`，将公共 Tensor 句柄正确解析为内部节点；两个修复层各保留 19 个源码反例和 38 次拒绝。修复后的 1154 源码已通过全部 23 个物理编译单元及完整 800 来源逆链检查。

四个模块共 37 份生产源码、56 份发布文件，同时保存 1,449 份完整原件、236,770,146 字节的来源与编译记录。Mish 接入保留原 2,632 个主例、26 项生命周期和资源检查，并通过原 27 项源码控制及 30 项完整文件还原控制。该包记录源码资格；新的冷构建和实际数值结果由各自执行记录单独确认。SSA1119 的完整原生执行证据另包继续发布，活动中的冷构建及数值输出没有混入这份已冻结归档。

[PReLU 与 nan_to_num 的 SSA1119 验收源码](evidence/activation1119-ssa-qualification-source-20261210/README.md)已完成新候选身份绑定并发布。43 份原始输入文件逐字节保留，两份生成合同及两个等待控制器绑定修复后的候选；完整 800 来源逆链一并保存。PReLU 的 11,152 个案例、57 项拒绝、103 项生命周期及 2 项资源案例，以及 nan_to_num 的 9,872 个案例、204 项拒绝、43 项生命周期及 2 项资源案例，仍须在新的共同映像上实际执行。此次 103 份发布文件及完整原始来源归档只确立源码接入资格，未转移旧映像结果。

[F32 GELU](tools/current_runtime/gelu_f32/README.md) 已发布完整 HIA 组件、数学来源及[完整参考和验收源码](evidence/gelu-source-model-and-qualification-20261210/README.md)。固定 1083 来源上新增 23 个函数，完整组件包含 1,106 个函数；精确与 tanh 两种模式的 5,430 个成功案例、97,004 个原始 F32 数值字和 10,860 项布局在整数 HIA 源码模型中全部一致。新的严格参考完整重跑原始成功观测，并记录首次／重复反向、86 项生命周期、4 项资源参考及 34 项拒绝边界。原生验收源码通过 357 项破坏控制、16 份完整框架逆向及 48 项实际篡改拒绝；两次冷构建及完整机器码执行／回读仍待完成。原数学模型失败、末尾换行来源修正和 MKLDNN 标签纠正均保留在原始证据中，435 份原件、251,400,914 字节已按完整内容对象归档并逐项核验。该结果是源码／模型及参考资格，尚非 GELU 机器码运行资格。

PReLU、nan_to_num、CELU 和 GELU 的后续组合仍须完成新的冷构建、严格参考、机器码执行和完整回读。后续组合的资源压力验收、完整继承组、通用前端与 dispatcher、完整 dtype／布局、加速器、分布式和其他系统合同继续按实际缺口推进。

## 本分支新增的原生实现（2026-12-08）

本分支新增了 [F16/BFloat16 原生 log](tools/current_runtime/half_log/README.md) 和 [F32 LeakyReLU 及一阶反向](tools/current_runtime/leaky_relu_f32/README.md)，并修复了非重叠跨步视图反向传播的二次复杂度。Half log 的独立 901 函数映像通过 844 例、968,310 元素及六次完整 16 位编码检查；LeakyReLU 的独立 906 函数映像通过 2,220 例、1,110 个反向案例和 45 项控制，包括原先超时的 8192 元素内存拒绝后恢复场景。原始数值、接口冲突及超时失败均完整保留。

两者的[完整组合候选](tools/current_runtime/native_extension_integration/README.md)包含 **909 个 HIA 函数、17 个原生对象**，两次冷构建源码、全部对象和 ELF 一致。[新增工作流](.github/workflows/native-extensions.yml)要求原有 27 组与新增两组在同一映像上全部重新执行；**本次 909 的完整 29 组结果仍须以该工作流的实际完成结果为准**。独立组件通过不转移为组合映像的运行资格。默认源码及其下面所述 35 组验收仍单独保留，尚未由本投影替代。

## 当前运行时

当前候选包含 **800 个核心函数、15 个独立编译单元**。每次构建使用固定 HIA ABI3 编译器重新生成全部应用对象，再由原生 HIA 链接器生成 ELF。运行时接口是有界原生二进制命令协议。默认 800 的完整托管产物已经独立回读通过：原 35 组／16,365 例及额外 F64 视图 1,124 例／1,175 会话均绑定同一实际来源与映像；见[完整执行证据](validation/current-runtime800/native-execution-20261208/README.md)。下表列出实现范围，前驱的专项结果不转移为本候选的运行资格。

| 能力 | 当前实现 |
| --- | --- |
| CPU 张量 | F32 算术与一阶反向 AD；选定 Bool/I64 路径；受限无梯度 F64，以及 F64 与 F32/Bool/I64 的混合加减乘除；F16/BF16 存储、复制、填充及 F32 转换；含 Half 操作数的 20 种公开 dtype 有序组合的无梯度乘法，F16/BF16 原生取负，固定 alpha=1 的无梯度加法／减法，以及原生真除法 |
| 对象与生命周期 | 独立 Storage/Version、Saved 张量、可微视图、公开梯度、所有权转移和失败事务回滚 |
| 公开 F64 视图 | 无梯度 `as_strided`，rank 0–4；共享 Storage/Version、根对象生命周期、重叠／零步长与空视图，含固定参考接受的有符号空形状和高元素偏移。独立 1,124 例／1,175 会话严格门及完整托管产物回读已通过 |
| 逻辑与分类 | `any`、`all`、显式 Bool/F32 `sum`；`isnan`、`isinf`、`isfinite`、`isposinf`、`isneginf`、`signbit` |
| 原生索引 | F32／Bool／I64／F64／F16／BF16 `index_select`，标量、非连续步长和独立输出；修复 F32 无梯度取错行，保留原 F32 一阶 AD |
| 前向修复 | 无梯度 matmul、softmax/log_softmax、卷积、池化、按轴归约和 cat/stack 使用显式输入；linear 匹配原生输出 Version，归一化匹配实际连续／channels-last 布局，原反向函数保留 |
| 训练 | 选定 NN 算子、反向传播、SGD/momentum、Adam/AdamW、CPU Generator 和部分随机分布 |
| Half 乘法 | rank 相关类型提升、广播、可达布局、原始右侧标量精度，以及固定 AVX2／单线程 NaN 位模式；结果具有独立所有权 |
| Half 真除法 | 保留原始右侧标量的 F32 运算精度，按固定 Torch 提升、广播和布局规则执行；1,196 项真实对照逐位检查 NaN、尾段和独立所有权 |
| Half 加减法 | rank 相关类型提升、广播、可达布局及固定 AVX2／单线程位模式；保留 Bool 减法的实际错误和两条原始同帧 FE 加法 |
| 混合 F64 算术 | F64 与 F32/Bool/I64 双向组合，rank 相关提升、广播与可达布局；I64 直接按最近偶数转换到 F64，2,541 项实际对照及原 23 个请求后继已通过专项验证 |
| 同类型 F64 算术 | F64/F64 加减乘除使用原生内核；单元素广播按实际维度排序选择 NaN 载荷。5,088 例保留原 3,288 例并追加 1,800 例维数、步长和特殊值组合，必须在当前映像上完整验证 |
| I64／F64／F16／BF16 ReLU | 命令 3／操作 5 原生执行无梯度 ReLU；保留负零，按固定 AVX2 路径匹配 NaN 位模式。776 例与原两套取负共 1,552 例已完成同构建、共用参考的专项验证 |
| I64／F64 取负 | I64 环绕取负及 F64 符号位翻转；保留 NaN payload、输入字节、布局及独立所有权，真实 OOM／恢复已验证 |
| Half 取负 | 保留 dtype、形状及输出布局；精确处理完整 32 元素向量组与标量尾段的不同 NaN 位模式 |
| BF16 转换 | 根据源和目标布局选择原生 NaN 转换路径，逐位匹配固定 Torch AVX2/AVX512 的标量／向量结果；有限值沿用原舍入实现 |
| 平台与规模 | Linux x86-64 CPU，rank 0–4；各命令独立检查形状、存储、工作量及资源限制 |

完整 Python/C++ 前端、通用 dispatcher、完整 dtype/layout/promotion、前向及高阶 AD、序列化、加速器、分布式、compile/export、数据管线及跨平台支持仍需完成。精确边界见[能力清单](compatibility/capabilities.json)及对应测试说明。

## 构建与测试

按[当前构建说明](docs/current-runtime.md)准备固定工具链和独立参考环境，然后运行：

```sh
make HEPTA_SOURCE_ROOT=/absolute/path/to/fixed-hepta-source \
     HEPTA_STACK_BUILD=/absolute/path/to/stack-budget-tools \
     HEPTA_ENTROPY_BUILD=/absolute/path/to/current-entropy-tools

make test HEPTA_SOURCE_ROOT=/absolute/path/to/fixed-hepta-source \
          HEPTA_STACK_BUILD=/absolute/path/to/stack-budget-tools \
          HEPTA_ENTROPY_BUILD=/absolute/path/to/current-entropy-tools \
          HEPTA_TORCH_PYTHON=/absolute/path/to/pinned-env/bin/python
```

产物为 `build/current-runtime/heptatorch`。`build.json` 绑定完整源码、全部新对象、工具、ELF、栈检查以及真实编译／链接退出和双流 EOF。

参考环境固定为 CPython 3.12、Linux x86-64、官方 CPU Torch 2.15.0 wheel，以及 [SHA 固定的 NumPy 依赖](compatibility/pytorch-reference-requirements.txt)。Python 组织构建和独立验收，PyTorch/NumPy 用于参考；原生应用无需这些宿主库，也无需 libm/libc。编译器首次 bootstrap 的宿主依赖见[工具链构建](docs/build.md)。

## 一个当前验收入口

`make test` 和 [Current HIA Runtime CI](.github/workflows/current-runtime.yml)先以同一实际 `build.json` 的 SHA 运行 [`f64_view/run.py`](tests/f64_view/run.py) 和 [`f64_view/qualify.py`](tests/f64_view/qualify.py)，再把 `--f64-view-directory` 交给共用的 [`tests/qualify_current_runtime.py`](tests/qualify_current_runtime.py)。协调器重新纯读完整视图证据后才执行原 35 组。当前必需范围为 **35 组、16,365 个有限案例**：保留全部前 29 组／13,851 项及原控制或明确验证的成功后继，保留 `signbit` 97 项、`index_select` 866 项及 F32 gather/scatter_add/index_add 331 项，并追加前向462项、cat/stack414项及空间／归一化344项（原320项加24个单例维度回归）。原 F64 入口 87 个请求继续完整执行：61 个保留拒绝，24 个既有数值后继（1 个取负、22 个混合算术单命令、1 个原始同帧 FE 算术事务），另加 2 个原字节不变的视图后继；两条 Bool 减法拒绝继续保留。原 Half 入口的 239 个请求完整执行：22 个乘法、2 个取负、40 个单命令加减法、2 个原始同帧 FE 加法及 22 个真除法要求实际数值和所有权验证，其余 151 个保留原拒绝行为。Half47、乘法312、加减1006和除法1196共享同一份实际1196参考及其原始进程、输入和输出。F6448与混合算术2541共享同一份实际2541参考；两条Bool减法错误仍保留。新同类型 F64 组保留两次真实数值失败记录，并要求全部 88 项协议控制和四次真实 OOM／同请求恢复。ReLU776、Half取负371与宽类型取负405必须共享同一份新 ReLU 参考及实际进程收据；原取负中的四条 ReLU 请求保持原字节，改用完整数值、布局与所有权验收。组表、额外控制和独立执行命令见[当前构建说明](docs/current-runtime.md)。

生产案例绑定本次冷构建的同一主映像；Generator 的 ABI／重排探针由当前对象另行链接并执行。每次源码或映像变化都需要新的完整运行。新的来源检查还要求固定官方 wheel 全文件身份、实际安装库与进程映射、执行前后不变，以及原始 pip／PEP610 记录。新增 F64 视图门独立要求 **1,124 例、1,175 会话、852 个接受、272 个错误、55,530 帧、391,786 项断言和 30,180 次完整 Owner 读取**，不改变原 35 组／16,365 例分母。`f64_48` 的预期为 3,285 帧／18,069 项断言／631 个 Owner blob。默认 800 的完整执行和独立产物回读已按原门通过；详见[固定执行证据](validation/current-runtime800/native-execution-20261208/README.md)、[视图合同](docs/native-public-f64-views.md)和[800 计划](validation/current-runtime800/qualification-plan.json)。历史 PR 状态只表示其原快照，不再作为当前候选的运行状态。

`make acceptance-status` 检查完整目标账本及已注册的完整契约证据。`make full-acceptance` 只有在全部声明和 17 项系统契约通过独立验收后才能返回成功。目前生产注册表为空，完整闭合数仍为 0；[完整契约验收机制](docs/full-contract-qualification.md)要求当前 HIA 源码、映像、真实构建与执行、独立参考和物理读回全部绑定，账本文字或有限案例的 PASS 不能增加闭合数。

## 仓库组织

默认生产目录保留一份完整当前源码及一组有序分区。已退休的过程源码和约 177 MB 的额外历史验证文件已移出当前目录；[历史索引](docs/history.md)指向固定 Git 提交。仍被原比较器、参考包或 bootstrap 读取的内容保留，后续按实际依赖迁移。800 的[清理摘要](validation/current-runtime800/retirement.json)仅记录已移除的未发布 799 过程计划及可恢复的原字节／模式；旧独立 F64 工作流、Native/Make 所需历史来源及历史证据仍保留。

| 文档 | 内容 |
| --- | --- |
| [当前构建](docs/current-runtime.md) | 唯一源码、固定工具、参考环境及完整当前验收 |
| [当前审计](docs/current-audit.md) | 实际结果、修复及 17 项完整系统要求 |
| [继续执行](docs/continuation-plan.md) | 后续实现依赖及完成条件 |
| [上游审计](docs/upstream-audit.md) | 固定上游目标及完整声明分母 |
| [Half 乘法](docs/native-half-multiplication.md) | 公开 dtype 提升、固定内核语义、312 项验证及边界 |
| [Half 真除法](docs/native-half-division.md) | 原生运算精度、1,196 项实际对照、原请求继承及物理回放 |
| [Half 加减法](docs/native-half-addsub.md) | 固定内核语义、1,006 项验证、同帧所有权及原 239 请求继承 |
| [混合 F64 算术](docs/native-public-f64-arithmetic.md) | 直接 I64 转换、2,541 项实际对照、原 87 请求继承和同帧所有权 |
| [公开 F64 视图](docs/native-public-f64-views.md) | 有界别名、空形状、高元素偏移、1,124 例独立门及旧请求继承 |
| [同类型 F64 算术](docs/native-same-f64-arithmetic.md) | 维度排序与 NaN 载荷修复、原失败保留、5,088 项实际对照及独立物理回放 |
| [原生前向与元数据修复](docs/native-forward.md) | 显式无梯度输入、归一化布局、linear Version、1196项新增对照及严格来源核验 |
| [原生 signbit 与 index_select](docs/native-index-signbit.md) | 准确范围、F32 缺陷修复、963 项对照及严格 CI 要求 |
| [原生 ReLU](docs/native-typed-relu.md) | 四种 dtype 的位模式、776 例、四条原请求的数值后继及共用参考验证 |
| [I64／F64 取负](docs/native-wide-negation.md) | 405 项实际对照、原 F64 请求继承及完整物理回放 |
| [Half 取负](docs/native-half-negation.md) | NaN、布局、371 项验证及真实 OOM／恢复控制 |
| [BF16 转换](tests/bf16_copy/README.md) | 布局语义、逐位对照及适用 CPU 路径 |
| [保留依赖](docs/runtime-dependencies.md) | 当前构建、35组及旧CI仍读取的文件与迁移要求 |
| [完整契约验收](docs/full-contract-qualification.md) | 固定完整目标、独立验证器、证据约束和真实闭合条件 |
| [历史记录](docs/history.md) | 已退休过程文件的固定历史位置 |

许可证与上游通知见 [LICENSE](LICENSE)、[NOTICE](NOTICE) 和 [`third_party/pytorch/`](third_party/pytorch/)。

RNG 原 74／76／10／25 项消费者已迁到[当前实际 RNG 对象](tools/current_rng_consumer/README.md)，不再恢复旧143应用源码；这条迁移仍需本次严格CI。完整PyTorch的2,590条声明、688条导数和17项系统合同仍未闭合，详见当前审计。

## Complete guarded unified2191 layout qualification

The exact freshly built guarded2191 image now has complete original-gate evidence for **7,050 repeat/expand/unfold matrix cases against 6,912 fresh actual Torch observations**, all repeat refusal/allocation-recovery controls, **8 session-isolation cases**, and **36 expand-to-repeat integration cases**. All 21,951 expand Owner observations were fully replayed (102,845,845,872 logical bytes, without sampling). The complete archive retains 93,624 original files and all process streams; its interrupted HTTP 408 publication and successful unchanged two-part recovery are both preserved. See [the qualification and exact scope](reports/unified2191_layout_complete_v1/README.md), [machine-readable result](reports/unified2191_layout_complete_v1/qualification.json), and [complete raw archive](evidence/unified2191-layout-complete). The canonical default runtime is unchanged; mixed-family shared-leaf autograd and independent CI qualification of this exact combined image remain open. This batch does not add cases to the separate original35 ledger or claim full PyTorch closure.

## Original reductions on the qualified current2019 image

The original Sum F32 17, Bool27 and Integral24 gates now have complete native and raw replay qualification on source `0fe1797f90f92ea68f64faf1b635b0972cf518cc8cb9cf1981cb370df2fb4eb6` / ELF `babf7da52f792343832492dd0e0134bf879a04d29e268cc67dcc3d630268584c`. Their separate original denominators remain 17, 27 and 24: 68 original cases, 98 native sessions and 28,797 frames. Sum17 also preserves two independently observed Bool extensions. These results do not qualify a later runtime image or measure PyTorch API coverage.

The [three-suite index](reports/common2019_reductions68_v1/qualification.json) links the [Sum17 qualification](reports/common2019_sum17_v1/README.md) and [Bool27/Integral24 qualification](reports/common2019_bool_integral_v1/README.md). Every original numerical, Owner, refusal and resource assertion remains in its inverse-checked source. The historical dtype FAIL records and both Sum adapter/coordinator failures remain unchanged. Sum17 has a separate successful read-only recovery; Bool27 and Integral24 each have a separate successful pure reader. Complete raw archives, all source dependencies, actual build files and publication authority are retained in [Sum17 evidence](evidence/common2019-sum17-complete) and [Bool/Integral evidence](evidence/common2019-bool-integral-complete). These gates use the fixed historical observed references; they do not claim a fresh Torch collection or independent CI success.

### Guarded2191 complete layout — independent CI passed

[Official run 49546739070](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49546739070) succeeded on `a597432953ba9bbc162b9f19ee2729b184806814`: two complete cold builds, 7050 native matrix cases, 6912 fresh actual Torch references, full Owner replay, original controls, isolation8 and integration36. Both new builds reproduce ELF `7e9d7b59fb7c4da0d5eba593da4ee8758b85cac98f495a202c88d4cfce443c18`. The finalized artifact is `16885238581` (1255686067 bytes), with its exact official digest and complete job log retained in [the independent CI record](reports/unified2191_layout_ci_v1/README.md). This bounded gate adds no original35 cases and leaves mixed 217/220 autograd and full PyTorch parity as separate gates.

## Original Cat4, metadata10 and AsStrided16 on current2019

All **30 original cases across three groups** passed on the exact 2019-function image `babf7da52f792343832492dd0e0134bf879a04d29e268cc67dcc3d630268584c`: 2,715 native frames, complete original numerical/metadata/Owner readers and all 117 build artifacts rechecked before and after. The original 16 AsStrided cases include 10,272 assertions and 21,892 exact words. [The qualification](reports/common2019_original30_v1/README.md) retains all six inverse-checked admission adaptations and [1,939 original evidence files](evidence/common2019-original30-complete), including the actual Git publication streams and preparation failures. These original35 groups use fixed historical observed references; fresh Torch and independent CI are separate gates.


## Complete original Generator131 on common2019

The full original Generator131 group now passes on the fixed common2019 source `0fe1797f90f92ea68f64faf1b635b0972cf518cc8cb9cf1981cb370df2fb4eb6` / ELF `babf7da52f792343832492dd0e0134bf879a04d29e268cc67dcc3d630268584c`: 24 actual Torch cases, 11 native cases, 59 actual compile/relink/execute ABI cases and 37 dispatcher controls. The original pure reader passes all numerical, Owner, lifetime and raw-process predicates; the run retains 37 persistent children and 4,035 frames, with complete current build and private-reference custody before and after.

[The exact qualification](reports/common2019_generator131_v1/README.md) and [complete raw archive](evidence/common2019-generator131-complete) preserve 101,736 original files / 949,240,949 bytes, including every prior failure. Both raw Git phases and all 324 publication streams are retained. This adds one original35 group / 131 finite cases on this exact image; independent CI, later runtime images and full PyTorch API qualification remain separate.


## Complete original numeric predicates on common2019

The original 485-case numeric-predicate group now passes on the exact common2019 source `0fe1797f90f92ea68f64faf1b635b0972cf518cc8cb9cf1981cb370df2fb4eb6` / ELF `babf7da52f792343832492dd0e0134bf879a04d29e268cc67dcc3d630268584c`: 496 native sessions, 11,244 frames, 42,645 assertions and 3,615 complete Owner snapshots. All 56 packet controls, five successful and five failed same-frame transactions, and five real allocation-refusal/recovery pairs passed the original and independent pure readers. Full 117-artifact/source ancestry and 17,482-file private custody match before and after.

[The qualification](reports/common2019_numeric485_v1/README.md) explicitly records the single unknown-control location change from opcode125 to 65535, with the original error4 and complete rollback predicates retained. [All 14,042 original files / 261,830,505 bytes](evidence/common2019-numeric485-complete), both earlier failed attempts and every Git publication stream are preserved. This adds one original35 group / 485 cases on this image; it does not qualify a later runtime or independent CI.


## Complete terminal Add2281 and inherited mixed88

The HIA family224 runtime now passes the full Add92 gate and the unchanged inherited88 gate on the same independently rebuilt 2281-function image. The shared-tail GC admission fix preserves all other 2279 original bodies and the entire original enqueue under an explicit alias. Add92 completes 452 backwards and 452 late rollbacks; inherited88 completes 500 and 500. Both original pure readers consumed all 3,075 and 2,675 raw files respectively.

[The exact qualification](reports/cross_family_add_v2/README.md) includes two current cold builds, complete parent ancestry and [all 10,990 original raw files](evidence/cross-family-add2281-complete). Independent [CI run 49600747196](https://github.com/TrillionniumFoundation/HeptaTorch/actions/runs/49600747196) has completed successfully: eight cold builds, both complete fresh92/88 reference cohorts, all original native and raw-replay predicates, final rebinding, and the finalized 1,313,209,533-byte evidence artifact. [The official completion receipt and full log](reports/cross_family_add_v2/independent-ci-20261215/README.md) retain the exact workflow and artifact identities. Real allocator-failure qualification and broader autograd domains remain open. This separate runtime gate adds no original35 cases and does not close a complete PyTorch contract.


## Correct Saved source-domain supplement for four original groups

The additional source-applicability scan for Sum17, Bool27, Integral24 and Generator131 now has an independently recorded correction: Tensor offsets are kind1/word4 and Saved offsets are kind5/word5; kind4 is Weak. All four complete original readers have rerun on the fixed common2019 image, consuming 62,468 original Owner observations and 64 live Saved rows. The original numerical predicates, full Owner checks, prior FAIL records and frozen producers remain unchanged. Integral24 and Generator131 observed no live Saved rows, which is explicitly recorded as an empty finite set.

[The corrected qualification](reports/common2019_saved_domain_v1/README.md) supersedes only the earlier additional Saved-offset coverage claim. All 117 build artifacts and complete source ancestry match before and after each replay. [The complete evidence](evidence/common2019-saved-domain-complete) retains 51,771 original files / 964,621,408 bytes, both cancelled archive attempts, the Generator import failure, and the actual two-phase Git publication proof. This supplement adds no original35 groups or cases, performs no new native or Torch run, and does not establish an unobserved or universal source domain.


## Original same-F64 5,088 on common2019

The complete original 5,088-case same-F64 arithmetic group passed fresh Torch collection, actual native execution and both complete original physical replays on source `0fe1797f...` / ELF `babf7da5...`: 5,088 sessions, 155,576 frames, 601,692 assertions, 769,644 exact element comparisons, 46,048 Owner snapshots, 88 protocol controls and four actual allocation refusals with identical-request recovery. All 117 build artifacts, source ancestry, 508 staged files and the full 17,482-file private reference installation matched before and after.

[The qualification and explicit scope](reports/common2019_same_f64_5088_v1/README.md) bind the complete 65,091-file / 933,956,437-byte evidence archive and all 42 recorded publication Git steps with their 84 raw streams. Original failures remain preserved; the correct Tensor kind 1 / Saved kind 5 offset scan was in place before this execution. This adds one original group / 5,088 finite cases only on the fixed common2019 image. Independent CI, other images and full PyTorch API coverage remain separate obligations.


## Original Signbit97 on common2019

The complete original **97-case / 106-session** Signbit group passed fresh fixed-Torch comparison, native execution and complete original physical replay on the fixed 2,019-function image: **2,347 frames, 8,843 assertions, 774 Owner captures, 12 mapping reads, 13 packet controls, six successful and six failed FE transactions, and two actual allocation refusals with recovery**. All 117 build artifacts and complete ancestry, 504 source inputs, 17,482 private files and 12,567 official wheel members matched before and after.

[The qualification and exact scope](reports/common2019_signbit97_v1/README.md) also bind an independent full replay of all eight role tables: 1,411 Tensor rows and 90 Saved rows, with maximum observed offsets 16/0. Only two retired negative-opcode inputs and their labels were explicitly rebound; original error 4, check/require AST, numerical and Owner predicates remain unchanged. The original reference budget remains 300 seconds; the outer native phase was configured for 18,000 seconds and actually completed in 796.574334 seconds.

[The complete raw archive](evidence/common2019-signbit97-complete) retains 3,619 files / 453,523,584 bytes, with all 3,620 tar members read back. Its 234,548,044-byte XZ and all selected transport pieces are verified; the official remote tree matches all 66 published files. The final publication proof retains 271 actual Git commands and 542 complete command streams, the original HTTP408 failure, its exact prepared-commit recovery, and the separately fenced unknown request. This adds one original35 group / 97 finite cases on common2019 only; canonical defaults, independent CI, later images and the full PyTorch contract counters remain unchanged.


## Original Half arithmetic 2,514 on common2019

The complete original multiplication312, add/subtraction1006 and division1196 groups passed actual native execution and both complete original physical replays on source `0fe1797f...` / ELF `babf7da5...`: **2,514 sessions, 79,576 frames, 302,102 assertions, 6,463,516 exact element comparisons and 22,880 Owner observations**. Six real allocation refusals and six recoveries passed under the unchanged original budgets. All 117 build artifacts, complete ancestry, 554 current sources, 542 reference-producer sources and 17,482 private reference files matched before and after.

[The qualification and exact scope](reports/common2019_half_arithmetic2514_v1/README.md) retain all three original denominators and the complete shared 4,066-expression actual reference. Only retired unknown-opcode fault sites were explicitly rebound to 65535; all original numerical, Owner, lifetime, FE and status-4 rollback assertions remain. [The complete arithmetic raw evidence](evidence/common2019-half-arithmetic2514-complete) contains 37,293 original files / 421,845,446 bytes; the separate full shared-reference archive and all 30 recorded publication commands / 60 streams are also retained. This adds three original35 groups / 2,514 finite cases on common2019 only. Half47 and the unary sibling groups remain separate pending gates; independent CI and complete PyTorch API coverage are not claimed.


### Original Forward462 qualification on the fixed current2019 image

The original `forward_nograd` group is now fully published and qualified for HIA source `0fe1797f90f92ea68f64faf1b635b0972cf518cc8cb9cf1981cb370df2fb4eb6` and native image `babf7da52f792343832492dd0e0134bf879a04d29e268cc67dcc3d630268584c`: 462 cases, 465 native sessions, 12,108 frames, 48,630 assertions, 3,609 complete Owner snapshots, 243 autograd cases, 37 protocol controls and 3 real allocation recoveries. Original native, independent physical replay and Tensor/Saved offset gates passed within their original budgets. All 83 remote evidence files (226,419,384 bytes) were read completely through 477 actual HTTP responses. The 36 XZ parts rejoin exactly; all 6,561 decoded TAR members and the 6,560 original file payloads (442,868,473 bytes), modes and physical identities were verified. [Qualification and complete remote-byte proof](reports/common2019_forward462_v1/publication-proof-v2/qualification.json) records this one original-35 group on this exact image. Qualifications of other HIA images remain separate; the full PyTorch contract denominator is unchanged.

### Add2281: actual entry allocation refusal and complete remote recovery

The fixed 2,281-function image `57329d5a9792f9823943f136e8727f89ba7fa26723f5ccf741c324f1e3c0e10a`
passes all 92 original Add cases with the unchanged original gate and an independent
pure replay. Its 64 supported cases add 128 actual operating-system allocation
refusals and 128 identical-command recoveries. All 6,796 frames, 22,568 complete
Owner observations and 164,152 observed fields are retained, including the original
452 backward checks and 452 late rollback checks. Both original phase budgets
remain 3,600 seconds.

The 23 remote raw files (21,886,220 bytes) were read completely through 61 actual
HTTP responses. The recovered archive reconstructs 7,029 original paths
(972,601,066 bytes), verifies all 4,052 content-addressed payloads and all 17,498
declared external inputs, and decodes to the original 633,569,280-byte TAR.
The 1,570,424-byte readback proof was also read back completely after publication.
The [entry-allocation qualification](reports/cross_family_add_v2/allocation-entry-v1/publication-proof-v1/qualification.json)
records this closed transaction-entry-or-Owner-clone scope.

A separate [growth mechanism probe](reports/cross_family_add_v2/allocation-growth-probe-v1/qualification.json)
passes one complete original case with a successful old-size clone followed by an
actual `ENOMEM` at the larger `make_trial` allocation. It verifies complete Owner
rollback and identical-command recovery. A metadata-only export build has exactly
the same code bytes and original relocations, identifying caller offset 190 and
the actual syscall return address. The complete 92-case internal-growth matrix
and its independent pure replay remain pending.

These additions credit zero groups or cases toward the original 35-group
regression matrix. Full PyTorch contract denominators remain 2,590 declarations,
688 derivatives and 17 subsystems; no complete contract is closed by this supplement.
