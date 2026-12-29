# Pinned HCSN service replay of conditional allocations

This is a pre-run package. No success is claimed. The original 296-row flow receipt covers raw and gated-refined policies only. The new run will retain those controls, reproduce the conditional policies and use the same frozen upstream service, seven-dimensional NDU innovation and finite-event utility equation. No new training, external actions, GPU or new observations are involved.

The 993 continuous policies comprise 61 cold decisions, 148 warm, 148 forced SLSQP, 244 late-only, 244 raw and 148 gated-refined. Six groups times 148 aligned observations at each of K12 and K24 add 1,776 integer policies. The first 24 contexts are training observations, 36 are previously seen development points and the last is known. Repeated cold decisions on the integer grid are aligned comparisons only.

[PRE_RUN.json](PRE_RUN.json) fixes row counts, controls and numerical gates. [FREEZE.json](FREEZE.json) binds all inputs and code. [SOURCES.json](SOURCES.json) gives original paths, Git blob IDs and commits. [TRANSPORT.json](TRANSPORT.json) identifies the generated source bundle. The 20-coordinate gradients use the actual Torch output and implicit weights solved from those outputs, with four finite-difference checks on each of the six predeclared continuous cases. The check is for a fixed homogeneous four-process service flow. It does not test general Cell service wiring, transfer to new tasks, production permissions or RSI.

## Reproduction

Use Python 3.12, Linux, CPU-only Torch, NumPy and SciPy. The builder and receipt verifier use the standard library. The three positional roots correspond to source commits in SOURCES.json. The independent verifier also reads historical comparison and qualification files from the same three snapshots. It requires the separately pinned cell_review_independent_20261229 package.

```sh
python3 -BS tools/hcsn/cell_condition_flow_20261229/build.py COMPARISON_ROOT ORIGINAL_ROOT PHYSICAL_ROOT > job.py
sha256sum job.py
python3.12 -B job.py > receipt.json
python3 -BS tools/hcsn/cell_condition_flow_20261229/review.py receipt.json COMPARISON_ROOT ORIGINAL_ROOT PHYSICAL_ROOT
```

Check the job hash against TRANSPORT.json before launch. Use an isolated working directory and the site's preconfigured absolute PYTHONPATH for CPU libraries if necessary. The generated script creates a private temporary directory, pins one available CPU, enforces a 2 GiB address-space limit and starts a child with a 120-second timeout. It emits a JSON receipt carrying the lossless compressed arrays and checksums. If that line would exceed 249,990 characters, the script saves a file named cell-receipt-overflow.json exclusively in the working directory and emits a short receipt. Preserve any failure or overflow before retrying.
