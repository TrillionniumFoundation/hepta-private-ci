# Fixed-H history representation probe — frozen protocol

This is an exploratory representation diagnostic. It asks whether a linear
readout can use information in the complete sequence of eight observations that
is absent from, or difficult to decode from, the last observation alone.

The protocol was reviewed and sealed before any real-data fitting for this
probe. The runner requires status sealed_before_new_fitting, the exact
protocol SHA256 and the frozen publication commit. Cloud execution begins
only after the sealed source has been published and its identity verified.

## What is fixed

The five seeds, 128 fit rows, 256 development rows and original eight-by-five
PenDigits inputs are the same as the frozen fixed-H pilot. No observation is
repeated or resampled. The scalar, temporal and closed-loop implementations,
pilot loader, initializer and CE/Newton solver are unchanged and checked
against their original eight source hashes.

The HCSN body is initialized by importing and calling the frozen pilot's
initialize function. Its random readout is discarded. The reservoir uses the
same seed+10000 PCG64 matrix and recurrence as that pilot. Both feature
generators remain fixed. This probe has no body update and no body BP.

The previous development data have already been exposed. Pilot seed 11 and
29 outcome tables are recorded in the protocol; the saved-data audits for
seeds 47 and 71 also became available during drafting. The approximate endpoint Call/Risk
correlation motivating the question is exploratory prior information. It is
not an admission, stopping, seed-selection or model-selection criterion.

## The five fixed arms

| Arm | Feature layout | Features | Trained head parameters |
| --- | --- | ---: | ---: |
| hcsn_last6 | Last actual-boundary Call/Risk observation, cell-major | 6 | 70 |
| hcsn_history48 | All eight observations, time then cell then channel | 48 | 490 |
| reservoir_last6 | Last six-dimensional reservoir state | 6 | 70 |
| reservoir_history48 | All eight reservoir states, time then coordinate | 48 | 490 |
| input_flat40 | Original input, time then input coordinate | 40 | 410 |

Every head includes a regularized intercept. Each arm uses its own fit mean
and population standard deviation, with a 1e-4 scale floor. Those statistics
remain fixed for development evaluation.

Every head starts at the all-zero prior and minimizes

    sum_fit CE(Z W, y) + 0.5 * ||W||_F^2.

The frozen solver uses the exact finite-dimensional Hessian and Cholesky,
30 maximum updates, stationarity threshold
1e-10 * (1 + initial_gradient_infinity_norm), Armijo coefficient 1e-4,
halving, and at most 21 candidates per update. Returned iteration-limit and
line-search-failure endpoints are retained; a raised exception ends that seed.
No development observation selects an endpoint.

HCSN48 versus reservoir48 is the primary comparison with equal feature
dimension and equal head parameter count. Comparing six versus 48 features
also increases the head from 70 to 490 parameters. Such a result cannot by
itself separate the value of temporal information from the value of increased
readout capacity. Equal feature width does not make the frozen feature
generators or their computational costs identical. The input40 control also
has a different parameter count.

## Execution order and budget

Each seed extracts the complete HCSN and reservoir fit histories once,
constructs all five fit designs, and finishes all five fixed head fits.
Only after those endpoints are locked does it extract development histories,
construct development designs or compute development logits. Loading input
identities for manifest verification is separate from development evaluation.

The same extraction is shared by the last-observation and full-history heads;
feature cost must not be silently charged twice. Phase wall and process CPU
times are retained separately from the total compute envelope. The explicit
lock and first-development timestamps are recorded assertions, not independent
attestation of execution order.

The fixed budget is 555 science seconds and 45 packaging seconds on a
single-thread Colab CPU profile, with a 16 MiB artifact bound. This is a bounded
diagnostic, not a long-running placeholder experiment. All five seeds and all
failures are retained; no silent retry is permitted.

After root review, protocol sealing and publication, one seed is run as:

    python run_seed.py --seed 11 --data /path/to/frozen/data \
      --out /fresh/output/directory \
      --protocol-sha256 <published-protocol-sha256> \
      --frozen-commit <published-40-character-commit>

The request ID template is
hcsn-c0011f66-fixedh-history-probe-20261222-s{seed}-v2.
It is distinct from every original pilot request.
The output artifact is HISTORY_SEED_{seed}.zip.

## Retained evidence

Each scientific archive contains exactly four members:

- RESULTS.json: source/protocol/commit/data identities; all endpoint metrics,
  statuses and exceptions; body/head parameter counts; phase and work records.
- TRACE.json: every Newton state, attempted line-search candidate, solve record,
  scalar loss, gradient norm, threshold, count and timing.
- PARAMETERS.npz: fixed initialized body and reservoir matrix; all-zero priors,
  standardizers and final heads; lossless binary64 dense optimizer matrices.
- OUTPUTS.npz: selected row IDs and labels, original inputs as evaluated,
  HCSN and reservoir histories at every original observation time, and all
  fit/development endpoint logits.

Dense optimizer arrays are referenced from TRACE.json as objects with
npz="PARAMETERS.npz", key, shape and dtype fields. This avoids large JSON
matrix payloads without dropping any state, gradient, direction or candidate.
The maximum declared dense trace matrix payload across all arms is 8,837,280
bytes before compression; NPZ and JSON metadata are separately included in
the actual 16 MiB packaging check. Packaging never truncates an optimizer
trajectory.

If a sample loop fails, the full history of each completed sample is retained
as a prefix, with attempted/completed row counts. A reservoir failure retains
completed time columns and its timestep counts. An incomplete seed cannot be
presented as a complete five-seed result.

The corpus of five results should be summarized with descriptive means,
sample standard deviations (ddof=1), and same-seed paired differences.
Missing or failed seeds must remain visible and are never imputed as zero.
This experiment provides no independent test, end-to-end training replacement,
energy comparison, or large-model speed/quality conclusion.

## Synthetic checks before freezing

The following mode reads no PenDigits arrays, creates no physical network,
runs no Newton optimization, and performs no BP:

    python run_seed.py --synthetic-check

It verifies the five feature layouts, time/cell/channel ordering, zero-head
sizes, intercept and standardization floor. It then checks a CE directional
gradient and Hessian-vector product for each readout shape using synthetic
arrays, and verifies exact roundtrip of the dense trace representation.
This is a small structural/algebra check, not an additional training protocol.

## Root review before first fitting

The full-history design contains the standardized last-step design exactly:
its last six feature columns have the same fit means and scales, and both
have one intercept. Embedding a last-step head into the full-history head
by zero-filling earlier columns preserves logits and the L2 penalty. Thus
the exact optimum of the full-history training objective cannot exceed the
last-step optimum. This is a useful optimization check, not a development
accuracy guarantee. Comparing their development scores still mixes additional
information with a larger readout class.

The input40 representation, standardizer, all-zero prior and solver are
identical across seeds. Its repeated result is one common baseline evaluated
under the same workflow, not five independent data replications. Seed
variation describes initialized feature generators on this fixed split;
it does not estimate sampling uncertainty across datasets or splits.

Root inspected the complete protocol and runner, including the source/data
checks, initialization, five arm layouts, endpoint lock, trace encoding,
failure retention and packaging limit. The unchanged frozen pilot solver
is reused; the subsequent auditor independently recomputes head algebra.

## Transport generation amendment before first fitting

The original Colab request for seed 11 returned ACCOUNT_OR_REQUEST_BUSY.
Inspection of that same request confirmed PLANNED with empty effects and
receipts, no adapter job, no allocation and no scientific submit. That
request is retained and will not be executed again. New request IDs use v2.
This amendment changes only transport identity and its record; the Colab CPU
route, all algorithms, data, seeds, arms, objectives and budgets stay fixed.
All five original pilot outcomes were available by this transport amendment,
but none changed the history probe's scientific design. No history result
had been produced. The new protocol identity must again be published before
its first fit, and the package must match that publication.
