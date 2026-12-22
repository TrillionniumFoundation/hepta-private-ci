# Saved-results comparison figure

The plot implementation is prepared before receiving the matched-comparison
results. It has not been run on real or invented observations during preparation.
It does not import a network implementation, execute a binary, solve a regression
or generate model predictions.

## Inputs and invocation

After the actual result archive has been collected and audited:

```sh
python plot_comparison_results.py \
  --records-audit RECORDS_AUDIT_DIR/RESULTS.json \
  --direct-audit DIRECT_AUDIT_DIR/REPORT.json \
  --paired RECORDS_AUDIT_DIR/PAIRED.csv \
  --execution RAW_EXECUTION_DIR \
  --output NEW_PLOT_DIR
```

The separate Direct algebra audit currently writes `REPORT.json`; the record
audit writes `RESULTS.json`. These are different inputs. Native data access is
limited to each stage's original `SUMMARY.json` and `TIMING.json`. Source files
are read only to bind the plot implementation's identity.

The output directory must be new and outside the raw execution directory.
The default outputs are `HCSN_REFLECTED_COMPARISON_20261221.png` at 300 DPI,
the corresponding vector PDF, and `COMPARISON_PLOT_MANIFEST.json`. The manifest
contains exact inputs and output hashes, source identities, displayed values,
unverified reported values, plotting environment, timing and all input issues.
No prior figure or scientific result is overwritten.

## Four panels

The final layout separates the time and work categories of the figure plan:

1. **Endpoint quality:** fit/development CE changes from the common initializer,
   with initial/final correct counts. All three registered arms are retained.
2. **Training and full-stage time:** nested intervals drawn side by side, never
   stacked or added. Shared preflight/initial evaluation and archival time are
   separately labeled when available.
3. **Actual work:** retained/omitted forwards, VJP and candidate probes, plus
   Direct's forced law/phase calls, head/ridge solves and four-cell row counts.
   Unlike operations and nested categories are not combined into one total.
4. **Paired development changes:** correct-to-wrong, wrong-to-correct and other
   changed labels on the same 1495 examples. The saved paired rows are checked
   against audited counts and native endpoint CE/accuracy summaries.

The 24 per-round search selections remain in the manifest. They are not connected
into a loss curve across changing batches. Plain BP has no per-candidate
quality queries, and none are invented for it.

## Missing, failed or mismatched evidence

Native files must match the record audit's saved SHA256/size identities. The
Direct audit must bind to the same preflight and Direct stage summaries.
Endpoint points and paired bars require validated records; otherwise their rows
say unavailable/unverified. Known timing or counter prefixes may remain visible
with an explicit reported/prefix mark. Unknown values remain `null`/`n/a`.

An incomplete or failed audit causes a prominent figure banner,
`publication_ready=false` and process exit 1. This remains true even if a PNG/PDF
was successfully rendered to document the missing evidence. Unexpected parsing
or rendering failure is preserved in the manifest. No synthetic measurements
are substituted and no scientific run is triggered.

The figure states its warm start, fixed physics, upper 32 effective support,
134 frozen parameters, single run, exposed development and different no-search
query budget. It supplies no quality-matched speedup ratio, performance ranking,
confidence interval or independent-test claim.
