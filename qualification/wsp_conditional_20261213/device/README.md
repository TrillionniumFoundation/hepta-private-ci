# Offline reproduction of the two-layer interventions

These programs require authorized local historical archives. The public tree contains code and aggregate results. Keep raw tapes, model replicas, local configuration, caches and native requests outside any checkout. No code here submits a trading order, mutates a source checkpoint or contacts a market provider.

## Data

Use the same 312 historical hours as the [R16 archive protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/48ae491fbd72ae09909427e41e15c8f55b80ebfc/qualification/wsp_gauge_replay_20261212/r16/device). The `cache` directory contains the original and supplementary panel manifests, raw input digests and batch arrays. Its merged child has the pinned archive driver, contract and local tick files. `settle.py` verifies these program digests before importing them and checks every history against reconstruction. Inputs and weights remain local. The historical observations were previously examined. These are retrospective tests.

Use the matching Python environment with NumPy, CPU PyTorch 2.11, and safetensors. Create a local JSON configuration outside the checkout with absolute paths for these fields.

| Field | Purpose |
|---|---|
| cache | Original 917-row cache with a merged subdirectory containing 18 additional rows |
| workspace | Fresh directory for private arrays. Choose a path outside the source tree |
| base | Original model.safetensors, SHA-256 beginning 9d628fd971b7 |
| adapter | Original 9988-byte six-tensor adapter, SHA-256 beginning 94a8a2275e92 |
| settled | SHA-256 printed by the settlement step and independently checked against the captured run |

The captured private.npz digest is 0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25. Different compression libraries may serialize identical arrays differently. Check disagreements before use. The on-device replay uses original per-row F32 ordering. The historical scorer's GELU response and all 935 original seven-way scores agree with the cache.

## Run

Set D to this directory, CFG to the configuration file, and OUT to a new private directory. Run with normal assertions enabled. The snippets below assume Bash and the configured Python environment. The three banks use exclusive creates, so each complete rerun should use a fresh workspace.

```bash
set -eu
umask 077
mkdir -p "$OUT"
python3 -B "$D/compose.py" "$OUT"
python3 -B "$D/settle.py" < "$CFG"
python3 -B "$D/intervene.py" < "$CFG"
python3 -B "$OUT/refine.py" < "$CFG"
python3 -B "$OUT/timing.py" < "$CFG"
python3 -B "$OUT/bound.py" < "$CFG" > "$OUT/bounds.log"
python3 -B "$D/calibrate.py" < "$CFG" > "$OUT/calibrate.json"
python3 -B "$D/switch.py" < "$CFG" > "$OUT/routing.json"
for bank in experiments refine timing
do
  python3 -c 'import sys,json; c=json.load(open(sys.argv[1])); c["experiment"]=sys.argv[2]+".npz"; print(json.dumps(c))' "$CFG" "$bank" |
    python3 -B "$D/evaluate.py" > "$OUT/$bank.log"
  python3 -B "$D/unpack.py" "$OUT/$bank.log" "$OUT/$bank.json"
done
python3 -B "$D/export.py" "$OUT" "$OUT/experiments.json" "$OUT/refine.json" "$OUT/timing.json"
python3 -B "$D/envelope.py" < "$CFG" > "$OUT/envelope.log"
python3 -B "$D/conditional.py" < "$CFG" > "$OUT/conditional.log"
python3 -c 'import sys,json; c=json.load(open(sys.argv[1])); c["expanded"]=True; print(json.dumps(c))' "$CFG" |
  python3 -B "$D/conditional.py" > "$OUT/expanded.log"
for item in envelope conditional expanded
do
  python3 -B "$D/unpack.py" "$OUT/$item.log" "$OUT/$item.json"
done
python3 -B "$D/mix.py" "$OUT/envelope.json" "$OUT/mixture.json"
```

The last three lines of the bounds log are JSON. Aggregate checks in results/validate.py require no private archives. For native preview choose rows 453 through 934 of experiments.npz and candidate indices 37, 38, 39, 42, 43. The initial row has index 0. Use the [standalone runtime](https://github.com/TrillionniumFoundation/hepta-runtime/tree/cf1c9f1d39b6b019ca61f25dd639900af294088a/examples/wsp17) with a 2304-word budget and both writable A tensors.

## Columns and assumptions

Each named run has a canonical name determined by equality of all adapter bytes. Prefixes 0, 1 and 2 mean the two-layer bank, optimizer controls, and time-only controls. Timing-bank suffixes constrain the new effective row norm, with a separate cap of 2 on displacement. Other suffixes denote maximum joint displacement. The source is included in each bank. Zero seconds on component-only probes indicates a reused edit. The warm-start cost excludes its initial direct fit. None of these timings covers upstream feature extraction, all diagnostics or cloud time.

The raw score is the softmax of seven logits. The v8 rule applies a fixed affine map. The sym10 and sym25 rules symmetrize its intercept and set the raw contribution to 0.10 or 0.25. Four 15-minute slots have two rights per hour. Positions, action costs, discount 15/16 and clipping to ±4 follow R16. The decision calculation includes 0.10 bp in addition to the observed spread. Settlement uses actual bid/ask cost plus the specified extra fee. Actions are recomputed on the corresponding trajectory.

In actions.csv the counts, known cash sum and interval refer to 250 ms and 0.10 bp extra. Unknown trades count as missing and contribute the full interval at that step. Known cash is a partial sum. The absolute column counts passes over 3 lags and 4 extra fees. Every pass requires no missing traded quotes and strictly positive aggregate cash and lower recursive utility under every deletion of zero, one or two dates. The relative column additionally compares against the original upper utility on the same readout. The worst_deletion column reports the smallest lower value over all cells and deletions. min_upper is the smallest full-sample upper value among the 12 cells. Results from overlapping scenarios are dependent.

The switch experiment uses the largest fee only, because both cash and the clipped recurrence are nonincreasing in fees on fixed actions. It also requires both action directions. Its score of −1e6 marks exclusion for incomplete pricing. F was already known when choosing the three readouts. The experiment can establish retrospective expressibility only.

## Sibling exchange, relaxed bound, action feasibility and scalar search

The sibling run expects the original directory structure and the same ordered snapshot of 114 adapters. It checks the aggregate digest as well as each manifest. Output quantiles are minimum, tenth percentile, median, ninetieth percentile and maximum. Effective distances follow scorer.1, scorer.3 and act_head.2 order. The last block is inspected for parameter distances only. The score computation holds upstream inputs fixed. Rank diagnostics use uncentered differences from the latest artifact. Columns are the fraction of squared norm in one and two leading modes, the participation ratio and directions needed for 99% of squared norm. The second diagnostic subtracts each seven-logit mean.

Run these after the banks above. alpha.py writes alpha_summary.json into the configured workspace, denoted by WS below. That full table remains private.

```bash
python3 -B "$OUT/siblings.py" < "$CFG" > "$OUT/siblings.log"
python3 -c 'import sys,json; c=json.load(open(sys.argv[1])); c["free_front"]=True; print(json.dumps(c))' "$CFG" |
  python3 -B "$OUT/bound.py" > "$OUT/free_front.log"
python3 -B "$D/reach.py" < "$CFG" > "$OUT/reach.json"
python3 -B "$D/alpha.py" < "$CFG"
python3 -B "$D/alpha_report.py" "$WS/alpha_summary.json" "$OUT/alpha.json"
```

For a fixed prior and a candidate distribution, mix the latter with scalar weight a in [0,1]. Each state has three affine scores, including waiting with score zero. Take upper-envelope intersections, endpoints, and a midpoint in each interval. Within an open cell all local orderings of winning actions, hence every sequential choice and settlement, are constant. The solver uses float64 and a 2e−13 tie tolerance with waiting first and Call next. Observed root separation is recorded. This is a numerical sweep. Each model is held fixed throughout the panel. It includes duplicate action sequences and shares observations across all settings. The C choice maximizes the smaller of worst remaining cash and utility at the highest extra fee across all three lags. Missing prices disqualify a path. BC uses the minimum over the two earlier panels separately. Counts for two directions in BC concern C, subject to both panels passing. Action tuples give Call, Put, missing, minimum cash and minimum utility. Null denotes an incomplete path. A setting maximizing F is retrospective only. Since action selection holds the decision cost fixed, any decrease in settlement fees can only improve both scores.

For any possible raw seven-way probability vector, reach.py computes the extremal expected advantage over the closed simplex. Its first two columns refer to one and two remaining rights. It then uses hindsight dynamic programming on all fully priced slots. For each separate objective the first three entries optimize with a fixed lag of 1, 250 or 1000 ms. The last entry optimizes under a per-trade adversarial lag with fee 0.50 bp. All may use future payments. The latter is more conservative than a single fixed lag across the full panel. No candidate is fitted from these tables.

## Additional native arm

Use the packet format in [wsp17_generate](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e2dd3ca6d06a605945240106e16a8b014b5866a2/examples/wsp17_generate). Build arrays from the prefix of intervene.py before clock=time.perf_counter. The generator verifies the source and restores its in-memory candidate. For the external check, reconstruct the selected adapter using the 768 F32 values from the private oracle output, starting at byte 6,912. Verify SHA-256 of the full result against the selected digest before use. Recompute every row using the original F32 readout on h. Stack original and candidate arrays into native.npz with fields weights, z, names, y, day and a JSON summary of names and SHA-256 hashes. Run evaluate.py exactly as for the other banks. The dedicated script native_readout.py accepts an output Python filename. It produces the version of the scalar sweep restricted to this pair, with a digest check on the exact archive. The additional candidate is reported separately in native.json, including counts from its own F sweep and comparisons against the original. The arrays raw and v8 follow the same order as the other banks. The trades fields contain Call, Put, missing, known cash, lower and upper utility, absolute and relative stress counts, worst deletion and minimum upper utility.

With native.npz present, run compare.py using the same configuration on standard input. Each entry in paired.json reports the difference of equally weighted date means, lower and upper paired bootstrap percentiles from 30,000 draws, two family-adjusted p values from exact sign flips and the smallest and largest individual date effects. Flip units are dates or consecutive pairs of dates, keeping a final odd date as one unit. These calculations assume joint sign symmetry under the null across the 36 entries within a panel. The bootstrap intervals are marginal. Mean centered true-class logit and accuracy favor larger values. NLL favors smaller values.
