# Counted Riccati Rust candidate

This four-file candidate is based on the frozen Riccati source bundle
4e4372366471b4106139ea3f6cbd6ee2912fb7c3, itself based on the qualified F32 integration.
It is not applied to the currently running Riccati checkout and has no compile, test or fmt result.

The new private child module reuses the parent's pure exp_bounds, ceil and flow_endpoint.
Removing exactly the supplied child-module registration and eight lib re-exports restores
the original parent implementation and lib bytes. No old tests, old domain or old world masks change.

The counted profile has an independent identity, up to 1024 positive atoms and 16384 samples.
The declared original sample_count must equal the sum of all positive atom counts.
Missing or excess observed mass, duplicate atom/evidence identities and child clock/cost mismatch
are refused. Observed empirical support is not claimed to be complete population support.

The exact weighted sums are retained. Their Q32 outward mean interval is a numeric intermediate;
mass=1 at the private flow call never constructs a world or replaces the original probability law.
The receipt retains original sample_count, atom count, sums, mean interval and exact excess width.
All digests, counts, child values, preferences, clock and costs bind the returned evidence digest.

Eight authored sibling tests cover the 65-atom case, full empirical caps, fractional raw means,
fixed points and zero clock, nonpoint uncertainty, count/identity/clock/cost rejects,
resource caps and source-identity binding. Numeric expected values come from the separately
frozen and completed mathematical reference ca238325 / 9d8465a4, not an actual Rust run.

The admission check for declared sample_count is additional to the mathematical reference,
whose M was defined directly as the exact supplied count sum. This check prevents a caller
from silently renormalizing a missing part of its declared empirical law.

The new module is pure and has no model, I/O, authorization or owner transition.
Actual physical costs and statistical/abstraction errors remain external obligations.
Next execution uses a new isolated derivative of the finally qualified Riccati source,
with normal Bazel lock, crate tests, fix and fmt; no tests after fix/fmt.
