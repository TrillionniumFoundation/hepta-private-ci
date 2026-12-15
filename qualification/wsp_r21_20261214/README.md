# WSP R21: continue the frozen comparison without reusing test outcomes

This work continues CI commit `400501833932358d7e0cc523370f11fe6945bd86`
and Runtime commit `6fa5bc7f8052848bf4fecc19539f465134bc6811`.
The R20 experiment definitions and results remain unchanged. Current work is
on a separate research branch; it does not activate an edited trading model.

## What is new

1. `october/collect.py` reconstructs each predeclared 8/4/8 historical stage
   with the pinned R20 BI5 decoder. Recovery of the first eight days must match
   every published raw-hour commitment, input/payment commitment and NPZ hash.
   Later stages require previously frozen study artifacts. Missing or changed
   data never authorizes replacement dates. A rate or access refusal stops
   collection without switching origin to evade the refusal.
2. `october/missing_targets.py` measures how unavailable fitting payments could
   affect the fitted direction. This diagnostic does not change zero
   imputation, the fitting objective, thresholds, or final evaluation.
3. The independent tests in `october/test_diagnostics.py` enumerate all eight
   completions of three missing targets and compare the claimed extrema with
   an augmented least-squares solve. They also check exact-data binding,
   freeze invalidation, and stopping after HTTP 429.
4. `checkpoint/` contains this turn's actual pocket4 model, trainer, activation
   and lineage audit. Replaying the source and parent on 32 already-used
   training rows reproduced the old cached probabilities exactly. Those rows
   are a forward-consistency diagnostic, not a new held-out quality test.
5. `october/stage_gate.py` recomputes prior data, ridge decisions and the pinned
   native fit/veto before exposing another stage. Immutable attempts bind the
   fit, code and data at first exposure. Durable source cooldowns, atomic
   publication, failure receipts and one nonblocking process lock protect
   collection across retries. Detailed independent regression evidence is in
   `scan_audit/collector_review.md`.
6. `literature/README.md` reviews the current primary WSP papers and code.
   `scan_audit/` verifies the inherited 48/64-candidate SCAN comparison and
   the exact conditions required to resume its missing two shards.

The corresponding Runtime continuation is commit
`1709dee22860b6f79de7fd03931922ccaeab6bca`, under `examples/wsp20/ternary`.
It implements the previously locked finite HIA controller experiment and
private parameter preview/restore. Native arithmetic, ABI and phase-separation
evidence is separate from actual market quality and production adoption.
The comprehensive Chinese discussion is in [REPORT_ZH.md](REPORT_ZH.md).

## Why missing targets matter

The published October fit contains **297 valid input histories, 247 known
nominal payments and 50 missing payments**. The frozen protocol assigns zero
to the missing fitting targets. Thus 297 is not the number of observed labels.
The counts follow directly from R20 `october/data/stage0.json`: Y has 320
planned slots and 50 missing payments at the nominal 250 ms delay. No new
market data were needed to verify this distinction.

Let `X` contain the fixed fitting features, `y0` the frozen zero-imputed
targets, and `M` select the missing targets. With the locked ridge penalty,

\[
H=X^\top X+16I,\qquad w_0=H^{-1}X^\top y_0.
\]

The target is half the difference between the two individually clipped
directional utilities, so every unknown target lies in `[-4,4]`. For any
completion `u` of the missing targets,

\[
w(u)=w_0+H^{-1}X_M^\top u.
\]

For one query feature vector `phi`, the sharp extrema over that independent
box are

\[
\phi^\top w_0\;\pm\;4\sum_{j\in M}
   \left|\phi^\top H^{-1}x_j\right|.
\]

The proof is linearity: each independent missing target is set to the
endpoint having the sign of its coefficient for the upper extremum, and
the opposite endpoint for the lower extremum. Strong positive definiteness
of `H` gives a unique solution. Different query states can require different
extremizing completions; the formula does not assert one completion attains
all displayed endpoints at once. Real market paths can constrain which box
completions are attainable, so this is a conservative market sensitivity
analysis. The code evaluates the formula in binary64 and reports residuals;
it does not implement outward-rounded interval arithmetic. Near-zero
endpoints must not be interpreted as a numerical proof of a strict sign.

This provides a direct way to distinguish a cheap, identifiable head repair
from uncertainty in its target. It does not establish that missing payments
caused the prior model's observed weakness.

## Verification and current access boundary

The five new diagnostic tests passed. R20 `october/test_match.py` also passed
its split-isolation, seven independent ridge solves, strict threshold,
two-right limit, deletion sensitivity, altered-outcome and lock-rejection
checks. These are generated-data tests, not October performance measurements.

The initial transport failures remain in `ACCESS.json`. Access subsequently
recovered: actual source/parent bytes, the complete base digest, trainer source,
114 candidate manifests and authenticated activations were inspected on pocket4.
The observed training source remains blocked by freshness and coverage.
See [checkpoint/README.md](checkpoint/README.md) and `ACCESS_FOLLOWUP.json`.

Public-history availability is intermittent. The first recovered hour matches
the old digest. Subsequent local requests received HTTP 503 and collection
stopped with an immutable failure record. A single request for the same next
hour on pocket4 returned HTTP 200 and matched the published digest. This is
input recovery, not a new fitting or profitability result; the full phase
receipts govern whether later dates may be used.

## Run

From `qualification/wsp_r21_20261214/october`:

```sh
python -B -m unittest -v test_diagnostics
python -B collect.py /absolute/private/october 0
python -B missing_targets.py /absolute/private/october
```

The recovery command is appropriate only when the provider is available and
its retry conditions allow a request. Raw quotes, checkpoint weights and
derived private NPZ files belong outside the source repository. Publish
aggregate receipts, pinned executable identities and the complete comparison,
including failed methods. The source of an unsuccessful edit remains retained.
