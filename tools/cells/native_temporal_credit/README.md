# Bounded native temporal credit

This slice implements a two-state, two-parameter temporal learner in HIA v9.
The forward recurrence, eligibility matrix, residual, loss, batch gradient,
box projection and parameter update all execute in the direct x86-64 image.
The Python campaign supplies frozen observations and carries returned weights
to the next call. The independent oracle runs only during qualification and
after the scientific execution.

The implementation is a numerical component for PRED/LEARN development. Its
two learned coefficients and known linear teacher do not constitute an HCSN
foundation model or an ordinary agent's deployed learning loop.

## Contract

`CELL_V9_MATH_AND_PROTOCOL.md` defines the exact byte format, five controls,
operation order, legal ranges, reset semantics, stability and rounding bounds.
`cell_v9_frozen_tasks.json` freezes 12 training and 12 heldout sequences of
eight observations each. The experiment uses 64 batch updates with eta=1/4.
Seven deterministic replays measure timing variation; they do not increase
the number of independent scientific tasks.

Mode 0 freezes weights; mode 1 uses a full vector eligibility matrix; mode 2
uses a diagonal approximation; mode 3 broadcasts raw residuals; mode 4
projects the true batch gradient onto a common parameter direction. All modes
receive the same rows and update opportunities. Their instruction/time costs
differ because the frozen and raw-error controls skip trace computation.

## Build and verify

Use the real Hepta HIA checkout on `PYTHONPATH`. The recorded compiler identity
is in the build receipt. The output path must be new: the native builder
deliberately refuses to overwrite an existing artifact.

```sh
PYTHONPATH="$HEPTA_HIA_SOURCE" python3 build_native.py --output build/temporal_credit_q16.so --receipt build/BUILD_RECEIPT.json
python3 -m unittest -v test_cell_v9_oracle
python3 proof_checks.py --fixtures cell_v9_frozen_tasks.json --output build/FRACTION_CHECKS.json
python3 qualify_native.py --artifact build/temporal_credit_q16.so --output build/QUALIFICATION.json
```

The first native qualification passed 255 complete-output comparisons, 37
rejection cases and two reset witnesses: 294 actual native calls. Invalid
requests, including a late invalid row, preserve all output bytes. The runner
uses live owned buffers and an immutable sealed ELF. These are finite checks,
alongside Core admission and a range argument, rather than a universal proof
of the compiler or arbitrary foreign pointers.

## Scientific execution

`run_campaign.py` imports only `native_runner.py`, never the Python numerical
oracle. `prepare_cloud.py` creates a small self-contained source for a bounded
HeptaRuntime Colab CPU request. No downloads or network access are needed by
the scientific code. Full output words and input/output digests are retained.

```sh
python3 prepare_cloud.py --artifact build/temporal_credit_q16.so --source build/cloud_v9.py --manifest build/CLOUD_INPUT_MANIFEST.json
python3 run_campaign.py --artifact build/temporal_credit_q16.so --output build/CAMPAIGN.json
python3 verify_campaign.py --campaign build/CAMPAIGN.json --artifact build/temporal_credit_q16.so --output build/POST_AUDIT.json
```

The campaign is pinned to the qualified artifact and frozen fixture digests.
If the compiler changes, requalify and record a new explicit protocol revision
instead of silently changing those identities. Read the actual execution
receipt before claiming that the cloud campaign ran.

## Interpretation

The Colab native execution and independent post-audit agree that both full and
diagonal traces reach a Q16 reported heldout loss of zero. The exact-real
reference loss is smaller for the diagonal control at the fixed 64-update budget.
Preserve this control result. Zero Q16 reported loss is a resolution limit,
not an exact fit. The post-audit retains the mathematical real-relaxation loss
at the native returned weights, labelled separately from native loss.

Runtime persistence, authenticated outcome/credit, independent proposal
selection, adoption and cold next-use remain separate integration obligations.
In particular, the host copying weights between experiment calls is not a
production journal or a crash-recovery implementation.

The actual 2,345-call campaign, provider completion/release, complete compressed
records and scientific figure are retained under
`research/cell_system_review_20261227/native_temporal_credit/`. The cloud audit
additionally takes `--source-manifest CLOUD_INPUT_MANIFEST.json --cloud-source
cloud_v9.py`; both are retained there. `RESULTS_ZH.md` reports the full controls,
timing scope and observed limits.
