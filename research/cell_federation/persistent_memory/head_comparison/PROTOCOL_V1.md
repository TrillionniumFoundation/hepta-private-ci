# Frozen protocol V1: integer Memory head QR editing versus fixed-feature gradient training

Status: prospective protocol only. No feature extraction, QR solve, gradient step, quantization experiment, model port call, timing trial or numerical control has been executed for this comparison.

Base implementation: 23d4fa4a5917475272c445976a004580cb9823a5. Independent checkout: /Users/qianqi/hepta-f83-continuation-20261227/work-memory-head-comparison. Initial HEAD and clean status are bound by WORKTREE_BINDING.json. The existing 28 Memory/affine API controls are prior API evidence, not observations in this comparison.

## 1. Question and permitted conclusion

For the same frozen HMCELL3 feature map, same raw Q12 inputs, same complete logit targets, exact preservation constraints, same float and integer gates, how much actual work does the existing QR head editor require compared with a specified full-batch gradient algorithm?

The comparison is between direct affine readout editing and gradient training of that same fixed readout. The gradient arm does not backpropagate through the hard-tanh first layer, train an encoder, update representations or train a foundation model. No conclusion may be labeled a comparison with full-network BP. Arm G is one specified untuned gradient baseline; this experiment does not bound the best tuned, preconditioned, accelerated or second-order training method. This finite synthetic experiment does not establish real task utility, source authorization, future-user performance, circuit emergence, adoption or useful-work rewards.

Four cases have an explicit feasible integer head witness. Four expose distinct impossibilities or admission failures. They are fixed in CASES_V1.json before executing either arm. A failure cannot be dropped, repaired, relabeled as a successful negative training result or rerun with a tuned budget.

## 2. Source semantics and common problem

The baseline Memory model computes a valid hidden vector using its actual private hidden_q12 implementation. The first-layer integer words, input encoder/profile, dimensions and source artifact remain unchanged. Hidden coordinates are integers h_ij in [-4096,4096], with an appended bias coordinate 4096.

For each input i, let a_i = (h_i/4096, 1), with p = H+1. Let W0 be the original K-by-p head in output-major real units, each integer head word divided by 4096. A raw requested logit t_ik in Q24 units becomes y_ik = t_ik/2^24. The same original real logit is a_i W0_k, exactly consistent with the source integer product for these bounded dyadic inputs. Define R_i = y_i - a_i W0.

The target system is A Delta^T = R. Every PreserveLogits row uses the exact original integer logit vector as its target; its accepted integer residual is zero. In this protocol every ReplaceLogitsQ24 tolerance is also zero. The raw nonnegative-bit decoder is logit >= 0, including zero; it is not a probability or sign with a different tie convention.

All K genuine output heads, every hidden weight and every bias are included. Padding from output_width is not an editable head. The common complete-head bound is B_k = 4096 sum_{j=0}^H |new_word_jk - old_word_jk|, using the actual MemoryCellArtifactV1::head_edit_bound on the complete decoded candidate. A small average norm or a subset of heads cannot replace this bound.

The common request validation preserves the actual editor's shape/input/target limits, nonzero identity pins, finite nonnegative L2 budget and bounded integer budgets. Cases are within the existing D/H/K/row limits. No arm receives hidden rows supplied by a caller in place of executing the actual first layer.

## 3. Arm Q: existing twice-reorthogonalized row QR

Arm Q invokes the current compile_affine_weight_edit_v1 from the actual memory-head path, including its declared event/decoder semantics, finite checks, exact duplicate-feature target conflict check, twice-reorthogonalized row basis, rank floor 1e-12, orthogonality audit, represented parameter L2 check and per-output floating residual gate.

Its real-arithmetic minimum-norm interpretation remains conditional on feasibility: Delta = C^T Q lies in row(A). Any other feasible change differs by a null-space matrix orthogonal to it, so its Frobenius norm is no smaller. This statement does not promise exact floating arithmetic, integer optimality or source/task usefulness.

Do not replace this arm with a Python inverse, a different linear solver, precomputed witness parameters or a shortcut for the fixed cases. Rejection from the real compiler is an observed outcome, even on an analytically reachable case.

## 4. Arm G: frozen full-batch fixed-feature gradient algorithm

Preparation computes the same actual hidden rows and original logits once per input. Each arm retains them within that one request and may reuse them for every later readout/gradient/validation stage after exact feature-map equality. The gradient arm must not recompute the first layer each iteration.

For each row define s_i = ||a_i||_2 using the same left-to-right hypot convention, B_i = a_i/s_i and C_i = R_i/s_i. This is the same row normalization used by the QR compiler. The gradient objective is

    L(Delta) = (1/(2n)) || B Delta^T - C ||_F^2.

The frozen update is

    Delta_0 = 0,
    G_t = (1/n) (B^T (B Delta_t^T - C))^T,
    Delta_(t+1) = Delta_t - G_t.

Thus the step size is exactly 1. No momentum, Adam, minibatches, line search, learning-rate decay, regularization, warm start, projection onto an oracle solution, QR-based preconditioner or hyperparameter search is allowed. Rows are traversed in their declared order; parameters are output-major. Binary64 products and sums are separate and accumulated left-to-right; no explicit fused multiply-add.

In exact arithmetic, trace(B^T B/n) = 1, because every normalized row has unit norm and the appended bias prevents a zero row. Hence ||B||_2^2/n is at most trace(B^T B/n)=1. Step 1 is in the stable interval (0,2/lambda_max), and the exact quadratic satisfies L(Delta-G) <= L(Delta) - ||G||_F^2/2. Starting at zero keeps every iterate in row(B), and on a consistent system it converges to the same minimum-Frobenius-norm feasible delta as QR. The smallest positive singular value controls the convergence rate; a finite budget need not resolve an ill-conditioned system.

This is a real-arithmetic derivation. The actual binary64 implementation remains subject to finite/residual validation and may fail. It does not turn the finite gradient run into a proof of a global optimum.

Frozen stopping rules:

1. Check a fully represented W_t = W0 + Delta_t, preserving original bits when delta is exactly zero, at t=0 and after each update.
2. The same unnormalized per-row/output criterion as QR must hold: abs(a_i W_t,k - y_ik) <= 1e-10 (1 + abs(y_ik)). All outputs and all preserve/replace rows are checked. A small loss or small gradient norm alone is insufficient.
3. At the first iterate meeting that criterion, stop gradient iteration and run the common represented pre-quantization L2 and integer candidate pipeline exactly once. If a downstream gate refuses, retain that refusal; do not search subsequent quantized candidates.
4. If a nonfinite value is encountered, stop with that failure. If every binary64 delta component is bitwise unchanged by an update while the full residual criterion is unmet, stop as numerical stagnation without acceptance. This is not automatically a proof of infeasibility.
5. Otherwise stop after exactly at most 4096 gradient updates and 4097 residual-check opportunities. An unmet criterion is finite_iteration_budget_exhausted. It does not imply the problem is mathematically impossible.
6. Exact identical-hidden-row/unequal-target conflicts are rejected before gradient work, just as in the QR preflight. Use the same ordered complete data, not only raw input equality: different raw inputs can share a saturated hidden row.

No finite 4096-step guarantee follows for the strict preserve constraints or integer feasibility; measured feasibility/quality is reported before any time comparison.

The gradient result is its own typed experiment result. It must not manufacture CompiledAffineEditV1, a QR rank certificate or a public production receipt from a caller-created parameter vector.

## 5. Shared acceptance and cache opportunities

The experiment requires a minimally factored private preparation/finalization path. The public QR API keeps its existing signature, behavior, binding bytes and result type. The gradient implementation and experiment entry point remain test/experiment-only. No public optimizer hook or new serving permission is introduced.

Preparation contains actual validation, artifact identity, head layout conversion, original feature extraction, original integer readout, raw-input/goal/budget bindings and cached rows. The two arms get the same opportunity to reuse these rows, but their end-to-end requests each pay their own actual preparation cost. No arm gets features, an inverse, a basis or targets computed by the other arm. Shared here means the same implementation opportunity, not a physically free cache shared between timed arms. Each arm owns a separately prepared request cache and is charged its full measured feature/cache construction cost; there is no cross-arm amortization or cost division. A solver-only phase may be displayed alongside, never substituted for the complete method cost.

Both arms start from the identical source parameter increment zero. Both retain all original rows and multiplicities in the declared order, with the same duplicate-target conflict check; neither receives an externally merged dataset. The current eight fixtures contain no consistent duplicate hidden rows (C05 deliberately has an inconsistent alias). QR's internal rank compression is its solver behavior, not free preprocessing supplied to it. If a later implementation merges compatible rows, that must be a symmetric separately reviewed change preserving the full original constraint/identity audit, not an optimization allowed to one arm only.

The actual shared finalization must retain:

- finite represented float parameters and the actual difference W_t - W0, including rounding of addition;
- the same floating L2 budget before quantization;
- the actual quantize_head_word rule: scaled = value*4096, range [-32768.5,32767.5), compare with floor(scaled)+0.5, reject overflow;
- the same post-quantization L2 norm from actual integer word differences divided by 4096;
- complete HMCELL3 serialization, full from_bytes decode, identical first-layer/dimension checks, and the whole-head B gate;
- exact integer readout on every cached real feature row and the complete Q24 target vector, with zero preservation/replacement residual in this protocol;
- actual NonnegativeBit decoding and complete input/candidate/source identities.

Use real existing integer APIs; do not duplicate a “similar” quantizer or bound in the gradient fixture. QR-specific basis/rank checks remain specific to Q; gradient-specific update counters remain specific to G. Common safety/quality checks are identical.

After a candidate is accepted by the common path, perform an independent full predict_q12 on the source and candidate for every declared row and compare it with the cached readouts and targets. This confirms actual complete model evaluation and bit values, not just a solver vector or registry ACK. These full forward checks deliberately cost additional work, apply equally to both arms, and are included in validation and total costs. They grant no adoption permission. Failed candidates are retained only as diagnostic partial artifacts when the stage actually produced them.

The private factoring and instrumentation are themselves subject to review before execution. If preserving the current QR semantics or sharing actual integer gates proves infeasible with the planned small changes, stop before numerical trials, preserve this protocol, and publish an explicit amendment. Do not silently give one arm a cheaper or weaker gate.

## 6. Eight fixed cases and analytic classifications

All cases use maximum_delta_l2 = 0.015625 (exactly 1/64) and maximum_constraint_residual_q24 = 0. Encoders/objectives are fixed synthetic experiment declarations, never authenticated user sources. Matrix order is the actual HMCELL3 row-major order with bias as the final row. CASES_V1.json is the complete machine-readable definition; integers below are raw words/logits.

| Case | D,H,K; rows | Fixed content | Classification before experiment |
| --- | --- | --- | --- |
| C01 bias replacement | 1,1,1; 1 | Identity first layer; source hidden head 0, bias -1. Input 0, replace logit with +4096. B budget 16384. | Feasible witness head [0,+1]; gradient step 1 solves the exact ideal scalar problem. This case prevents assuming QR must always dominate. |
| C02 retain and change | 1,1,1; 2 | Preserve input -4096; input +4096 target +12288. Source head [0,-1], identity features. B budget 16384. | Feasible witness [2,+1]; old negative-input logit -4096 is exact. |
| C03 taller multi-output | 8,8,4; 17 | Identity features; zero row preserved, then ordered +4096 e_j and -4096 e_j for j=0..7. Source hidden head zero, four biases -8. Targets are the declared diagonal 8-word witness, first four hidden coordinates only. B budget 32768. | Integer feasible; four outputs, rank-rich repeated constraints. Some actual bits cross the zero boundary; all heads are checked. |
| C04 nearly dependent features | 2,2,1; 2 | Identity features; preserve [4096,0]; target for [4096,1] is -4080. Source head [0,0,-1]. B budget 65536. | Integer witness [0,16,-1]. The difference of the two augmented rows is only 1/4096 in one coordinate; no post-result iteration increase is allowed. |
| C05 hidden alias conflict | 1,1,1; 2 | First-layer word 8192 with zero bias. Preserve raw input 2048; raw input 4096 target +4096. Source head [0,-1]. B budget 16384. | Both actual hidden rows saturate to 4096 but demand different logits. No fixed head can meet both. |
| C06 affine representation conflict | 1,1,1; 3 | Identity features; preserve both endpoints -4096 and +4096; center 0 targets +4096. Source head [0,-1]. B budget 16384. | Different hidden rows, but an affine center is the average of endpoint logits. The requested center conflicts with exact retained endpoints. |
| C07 integer lattice conflict | 1,1,1; 1 | Identity features; input 0 targets raw logit 1; source head [0,-1]. B budget 8192. | A real affine solution exists, but every integer head at input 0 produces a multiple of 4096. With zero integer tolerance no accepted candidate exists. |
| C08 whole-head budget conflict | 1,1,1; 2 | Exact same source/rows/targets as C02, but B budget 12288. | The two constraints uniquely require hidden and bias changes of two words each, so B=16384 is necessary and exceeds the frozen gate. |

These are analytic classifications, not pass predictions for a floating implementation. Feasible cases may still fail numerical or implementation checks; every such failure is retained. Conversely, a claimed accepted result on C05–C08 is a semantic/conformance problem to investigate, not a beneficial training result.

The source and witness heads in the case definition are declared synthetic data. Witness heads are not supplied to either solver, used to initialize gradient parameters, used as a basis, or searched after seeing results. They establish a pre-experiment feasibility explanation. All target arrays are frozen before actual feature extraction.

## 7. Work and cost accounting

Let n be rows, p=H+1, k=K and r the numerical row rank. Both arms pay actual feature extraction O(n D H), original readout/data preparation, and complete candidate/verification costs. Row normalization, hashing, raw-input binding, layout conversion and allocations are not free.

The existing QR path additionally performs row-key duplicate checks, approximately O(n p log(n+1)) in the comparison model; twice-reorthogonalized basis work O(n r (p+k)); basis orthogonality O(r^2 p); and synthesis O(r p k), plus validation. The gradient solver uses O(n p k) work per gradient update and per complete residual sweep, for an actually observed count t <=4096. Neither formula alone demonstrates an empirical time advantage.

Each arm invocation records non-overlapping actual wall phases:

1. source artifact decode and immutable identity;
2. request validation, row/goal identity and parameter layout;
3. real hidden-feature extraction and original readout, including actual allocation;
4. optimizer preparation (row normalization, duplicate checks, hashes as executed);
5. QR solve/audit or all gradient iterations and residual sweeps;
6. represented float validation and pre-quantization L2;
7. integer quantization and post-quantization L2;
8. full candidate serialization, decode and whole-head bound;
9. cached integer constraint evaluation and bit decoding;
10. independent full source/candidate predict_q12 verification for every row;
11. result/diagnostic serialization and create-only durable evidence publication.

Instrumentation must not claim a phase was executed when an earlier failure prevented it. Use not_attempted/null with a reason, actual event counts and the first failure stage. Failed attempts retain elapsed time, update/check counts, original error, existing raw results and any actual partial artifacts. No zero-cost imputation, exclusion of failed rows, or successful-only dataset is permitted.

Actual total inner elapsed time includes phase clocks and orchestration. Report phase elapsed values as measured rather than forcing their sum to match the enclosing interval. Report an overhead/residual interval only if it is a directly defined timing scope, not as invented CPU. Avoid subtracting unrelated process runs to infer a “pure” stage.

The outer sequential driver records each complete child command, PID, executable/source/build identity, exit status, complete stdout/stderr, wall time and actual child user/system CPU. Those totals include startup and all work for that invocation. Per-phase clocks measure wall time only unless an actual reviewed CPU clock is added. Total child CPU must never be called “solver CPU.” Include an actual byte accounting/peak-RSS observation if the runtime provides it; otherwise leave it unavailable, not estimated from arrays.

Costs include every attempted feature extraction, solve/update, quantization, full gate, serialization, verification and durable output. The complete invocation and computational phase totals are distinct scopes. Compilation and dependency preparation are separately reported one-time setup, never silently amortized into a favorable training unit.

## 8. Frozen repetition and ordering budget

Primary finite campaign: 8 cases x 2 arms x 6 repetitions = 96 fresh child invocations. No numerical warmup or tuning run is authorized by this protocol. A child receives one case and one arm, constructs its own source/request and cache, and produces one create-only receipt. No cache or solution is transferred between arms or repetitions.

For each repetition r=0..5, traverse C01 through C08 in order. For case index c=0..7, use Q then G when (r+c) is even, G then Q when it is odd. This gives balanced first/second arm positions. Run sequentially on one declared host/toolchain/build profile. No concurrent QR/GD benchmark child and no multi-threaded kernel are permitted. Record the actual runtime and available compute conditions before the campaign; do not terminate another agent's Rust process.

The source/fixture/commands are reviewed and frozen before the first numerical invocation. Host/resource unavailability before any invocation postpones the campaign without producing a timing result. Unexpected contention, interruption or failure after starting is retained with the actual run; it is not grounds for silent rerun or cherry-picked exclusion. A revised campaign needs a separately named protocol and cannot erase the original.

Maximum gradient updates in the entire campaign are 8 x 6 x 4096 =196608; actual counts are recorded, and early stops reduce the observed count. Maximum optimizer invocations are 48 QR and 48 gradient. This is a finite diagnostic budget, not a 20-hour duration target. It does not authorize unrelated native circuits, model training or production use.

The exact build/test entry point is frozen with the later source package. Preferred placement is an experiment-only module inside the real crate, so it can reuse private actual hidden/readout/finalization functions without exporting a fake production optimizer API. A child-facing harness must select exactly one case/arm and make result publication part of that invocation. If the repo's just/nextest path requires a different orchestration shape, preserve this protocol and publish a command/measurement amendment before running anything. Do not substitute cargo test for the required just test gate or silently run only a subset.

## 9. Analysis fixed before results

First report the complete per-case/per-arm result matrix: accepted, specific preflight/solver/quantization/gate refusal, stagnation, finite-iteration budget, process failure or interrupted/indeterminate. Keep analytical feasibility separate from observed numerical acceptance. A semantically expected refusal is not a trained candidate.

For a case where both arms produce accepted candidates with the identical declared gate in every relevant compared invocation, report every actual elapsed/CPU observation and the six paired time ratios G/Q. Report their median without discarding extremes. Separately show inner end-to-end compute and whole child invocation costs, with scope labels. Six technical repetitions on synthetic fixed problems are not independent utility samples or a proof of a general population advantage.

If only one arm meets the gate within the frozen iteration/resource budget, state that fact and the other arm's actual residual, steps and failure/censoring. Do not turn missing success into an infinite speedup, claim a finite successful latency for the failed arm, or compare its faster refusal with successful training. If both arms fail, report refusal cost only; no training speed ratio is claimed.

Report actual logits and bit changes from full integer prediction for accepted candidates. Exact preservation covers only the declared rows; whole-head B gives the separate uniform same-feature bound. Neither fact implies preserving every bit globally, preserving a changed feature map, meeting the Memory-to-router origin/authority contract or producing useful task outcomes.

No hypothesis-driven case removal, new tolerance, learning rate, row weights, step count, ordering, cache policy or norm/drift budget may be selected after results. A necessary implementation correction preserves its original source and failures, receives a new source freeze, and is explicitly distinguished from tuning. Controls V1 and all raw attempts stay intact.

## 10. Pre-execution acceptance gate and delivery

This protocol authorizes design work only at present. The next stage is reviewable Rust implementation of the private sharing/instrumentation and the experiment-only gradient arm, with complete fixture and command binding. No numerical work is performed while drafting or freezing this document.

Before the 96-invocation campaign:

- review the actual full diff, especially that QR behavior/hash inputs and actual integer gates remain unchanged;
- bind the exact source tree, original base, fixtures, protocol, toolchain, dependency lockfile, release/debug profile, executable and driver;
- run only the separately agreed meaningful conformance controls through the repository just test interface, retaining all failures and explicit scope; prior 28 API cases remain prior evidence;
- sequence the required scoped fix/fmt workflow after the agreed test/experiment executions if the experiment is hosted as a Rust test; do not re-run tests after fix/fmt. Retain exact tested versus final source differences. If a distinct bench executor is used, freeze that command/profile and its gate ordering first;
- freeze the exact campaign source/commands before any invocation and validate that measurement phases include preparation, all failure paths, serialization and actual full integer prediction.

Root must independently review the complete design and later implementation/commands before numerical execution. If a semantic unfairness is found during design or review, correct it before numerical execution while preserving this V1. The goal is a comparable real implementation measurement, not a predetermined favorable result.
