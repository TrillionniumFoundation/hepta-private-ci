# Continuous first-passage renewal reference

This increment extends the existing full He–Xiong kernel with an exact
repeated-event expectation for constant drift/volatility, an affine log boundary,
and deterministic refractory time. It preserves the existing financial
parameterization rather than substituting a generic activation.

`first_passage.py` evaluates the first-hit probability, discounted first-hit
value, log probability, analytic first derivatives, and the finite renewal
sum. `THEORY.md` states the process, proof, derivative coordinates, count moments,
and conditions under which the formula applies.

From the repository root, with Python, NumPy and SciPy installed:

```sh
python -B -m unittest discover -s research/hcsn_free_boundary_20261214/renewal -p 'test_*.py' -v
python -B research/hcsn_free_boundary_20261214/renewal/validate.py --output /tmp/new-renewal-run
```

The output is an expected event count/rate. It is not a sampled hard spike,
a complete feedback-network transition, or a trained multimodal encoder.
The existing R12 Erlang recovery model and dual-contact bounded-clock model
retain their separate definitions. See the parent research index for those
implementations and their empirical results.

Numerical qualification uses binary64 over explicitly sampled parameter boxes.
Unrepresentable intermediate quantities raise an error; rare probability
underflow can coexist with a finite log probability and log derivative.
The exact real-valued theorem does not assert uniform binary64 accuracy at
singular parameter limits. Complex input is rejected before conversion.

`validate.py` requires the existing pinned R11 financial kernel in this
repository. Choose a new output directory: prior observations are preserved.
The final recorded run is `evidence/validation_run03.json.gz`; compressed JSON
can be read with Python's standard `gzip` module. Development runs 01/02 are
retained as earlier versions, not extra independent samples.

## Evidence and interpretation

- [Results and scope](RESULTS_ZH.md): finite accuracy, sampled controls,
  parameter calibration, full physical-coordinate chain rule and measured cost.
- [Independent numerical review](NUMERICAL_REVIEW.md): 110-digit reference,
  original failures and successive fixes, including discounted contact.
- [Editing and information retention](EDIT_REVIEW.md): exact compatibility,
  minimum-norm proof, rank/conditioning, and the distributional nonclosure result.
- [Repository and scientific audit](AUDIT_ZH.md): existing implementation,
  model interpretation, literature, HIA role and remaining acceptance gates.

`precision_review.py` additionally requires mpmath; `verify_edit_exact.py`
requires SymPy. Each writes a separate evidence file when invoked with
`--output`. The exact edit diagnostic is deliberately limited to 32
features/constraints/outputs; it is a correctness oracle, not a scalable editor.

`render_results.py` requires Matplotlib and takes `--results`, `--edits`, and
`--output` paths. The saved figure draws the specified analytic renewal curves
and the recorded moment/edit examples.

![Renewal and editing findings](renewal_findings.png)
