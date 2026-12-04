# Replaying the fixed certificate

## 1. Verify this archive without external features

Use Python with NumPy and run, without `-O`:

```bash
python verify_evidence.py .
```

The verifier checks every file in `MANIFEST.json`, the original source/plan
seals, all 24 nested NPZ identities, the selected F64 W/b and int64 Q payloads,
each exact Q row/column constraint, the v1/v2 primary candidate/lambda chain,
the primary gap calculation and complete independent interval containment.
The class counts used here are the independent audit's retained counts;
checking them against the actual labels is part of full replay below.

This is an offline evidence-integrity check, **not** a fresh evaluation of
XW or P/D. It imports neither executed checker. It opens no feature,
validation/test or encoder arrays.

## 2. Required external inputs

`evidence/INPUT_READ_MANIFEST.json` lists the exact 54 files read by the
independent checker, with byte lengths and SHA256. The complete inventory
includes the independent JSON plan read through the IO helper (executed
source/narrative hashes are checked separately), primary documents/sources,
v1/v2 fit/selection metadata, the shared fit-input
manifest, twelve feature NPYs, three label NPY identities, twelve model NPZs
and twelve Q NPZs. Count paths from the inventory rather than assuming that
equal payloads always have one original pathname.

For each selected head, `primary/WITNESSES.json` and
`evidence/FROZEN_BINARY_INDEX.json` bind:

- 1845 × native-dimension finite F64 training features;
- 1845 int64 training labels and the prior fit-ID identity;
- the original serialized v2 model NPZ and chosen `<candidate>_W`, `<candidate>_b`;
- the exact positive binary64 lambda as numerator/denominator;
- the actual int64 `Q` in its original witness NPZ.

`FROZEN_HEADS_AND_Q.zip` stores the original bytes of the last two archive
types. It does not include the training feature/label caches or full prior
FIT_RESULT metadata. The retained ROG paths and hashes are part of the
provenance contract; there is no claim of a fully self-contained feature-data
release. The prior fit metadata remains available in the original experiment
directories referenced by `prior_identity/` and the input manifest. Existing
PR #8002 preserves the methods, selection seals and summary evidence.

Do not regenerate missing features with another encoder and call them the
same certificate. Do not silently rewrite absolute paths inside a sealed
JSON. On another machine, either reproduce the original path layout in an
isolated filesystem using verified bytes, or declare a separately hashed
relocation adapter and a new replay identity. Never overwrite live or
authoritative files to recreate this layout.

## 3. Primary checker at the retained ROG layout

Create a fresh, empty output directory. Copy the seven byte-exact primary
source/plan files (`THEOREM.md`, `PLAN.json`, `outward.py`, `io_contract.py`,
`build_witness.py`, `verify_gap.py`, `controls.py`) and `WITNESSES.json` into
it. Do not copy `CERTIFIED_GAPS.json` or failure/output files into this new
directory. Existing absolute input paths must resolve to their expected
bytes. The original verifier can then run unchanged:

```bash
python /absolute/fresh-primary/verify_gap.py \
  /absolute/fresh-primary \
  bda0bd982213e8cfe369f71561a6a8f09c0ed2ab2718f02f29687b3f1f15e4ec \
  ea4750422343f4cebbcd3bb4e6842e4b5cff10396d4950c5b9cbfd09703f5587
```

Keep the original 240-second internal and 300-second supervisor limits,
one CPU and 2 GiB. The original run used
`/home/qian-qi/.venvs/rocm10/bin/python`. New output has fresh runtime fields;
its result-file hash need not match the archived result. Compare exact
`primal_grid`, `dual_grid`, `gap_upper_grid`, source/input bindings and all
twelve rows instead. Output publication is exclusive; do not repeatedly run
into the original completed directory.

There is no need to rerun `build_witness.py`: the actual Q witnesses are
archived, and the checker independently validates them. Rebuilding Q would
be a new construction experiment and is not required to replay this proof.

## 4. Independent checker

Create a second fresh output directory and copy the four unchanged files
`PLAN.json`, `PLAN.md`, `audit_ce_dual.py`, `decimal_bounds.py` from
`independent/`. The original primary result/source paths and all input pins
must remain accessible at their retained identities. Run:

```bash
python /absolute/fresh-independent/audit_ce_dual.py \
  /absolute/fresh-independent \
  f1f8bd005aac4080e69d9bfc0599509a6a2bd8a5ee94d2667e1a617c1bc211d9
```

Keep 150 digits, all twelve heads, exact whole-interval containment, 180
seconds internal and 210 seconds supervisor, one CPU and 2 GiB. The actual
run used `/usr/bin/python3`, Python 3.14.4 and libmpdec 2.5.1. The checker
imports its own Decimal helper, not the primary checker. It uses the official
exp/ln correctly-rounded HALF_EVEN contract plus adjacent representable
enlargement; see its unchanged plan for the pinned documentation.

The finite budgets are historical qualification limits, not a promise about
arbitrary slower machines. An exhausted replay budget must be recorded as
such; it is not permission to alter the original result, target or scope.

## 5. Timing and output identity

`primary/EXECUTION_RECEIPTS.json` retains the original stage/build/verify
requests, immutable plan/source receipts and durable terminal states.
`independent/SUPERVISOR_RECEIPTS.json` retains the independent durable
completion and complete logs; its repeated hexadecimal copy of stdout was
removed from this receipt projection, while the full text and byte counts
remain. `evidence/PACKAGING_RECEIPT.json` is a later archival operation,
not another scientific evaluation. File timestamps and packaging times
must not be substituted for the original source-seal sequence.

No stage here establishes generalization, native F32 inference correctness,
NDU improvement, live-model authorization or repository CI success.
