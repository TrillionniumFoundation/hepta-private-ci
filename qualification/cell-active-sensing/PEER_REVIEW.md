# Independent review of the frozen information-value arithmetic

**No blocking mathematical or arithmetic implementation discrepancy was found.**
This review covers the nine source files frozen at
`4c787224a132021b9cfc37b9e62cea517f36ef39`, the actual formal product and joint ELF
artifacts, and their recorded case corpora. It adds a separate deterministic
qualification check; it adds no trained model, task confirmation, probe execution,
architecture comparison, or RSI evidence. The frozen source files were not changed.

## Independent executable check

`peer_review_arithmetic.py` uses a direct four-latent-state utility calculation.
It explicitly sums each action's reward mass before observing and after each
sensor outcome. It imports none of `native_voi.reference`, `enumerate_value`,
`joint_belief.formula`, `enumerate_joint`, or `association_bounds` as its oracle.
It loads the two actual formal shared objects through their distinct scalar ABIs.

Before executing, the checker verifies every formal source snapshot against the
pinned Git commit and the live source; verifies the shared-object hashes; and
checks each uncompressed formal corpus against its recorded SHA256 and row count.
It then recomputes the represented-input answers and original-probability errors
with exact rational arithmetic. The existing native results are checked against
the newly executed values, not accepted solely because the reports say PASS.

| Check | Cases or calls |
| --- | ---: |
| Product formal corpus, re-executed once per native case | 3,593 |
| Joint formal corpus, re-executed once per native case | 5,709 |
| Additional product grid, denominator 16 | 13,005 |
| Additional normalized joint-simplex grid, denominator 16 | 24,225 |
| Product half ties with odd integer cost | 3 |
| Total actual native calls | **46,535** |
| Formal sharp association bounds independently checked | 1,215 |
| Arithmetic mismatches | **0** |

The additional grids use deterministic coverage, not a new statistical sample.
They cover every product pair on a 17-by-17 grid and every four-mass normalized
table on the denominator-16 simplex, with several noise and cost levels.
The check consumed 11.420190 wall seconds and 7.406102 process CPU seconds.
All actual input/output pairs are retained in `evidence/peer_review_01/CASES.jsonl.gz`.
The uncompressed case SHA256 is
`476e87d2194c7ff9d9066364e6059e743a6f705a3d6747513756b0b0de82bf9e`.

| Executed artifact | SHA256 |
| --- | --- |
| Product `voi.so` | `d7128ff3157daf0a6550d190b885190ea74025dca2e322bba53ec6a3eb9cbb3a` |
| Joint `joint_voi.so` | `84a14957ec8573a32e3ba4c22f666f36303f61ae9545995c81513132ee888b9e` |

## Mathematical findings

For the independent model, write the goal confidence as `A=|2q-1|`. Terminal
success is `1/2+A|p-1/2|`. A mode-only binary symmetric observation leaves the
goal marginal independent of the mode posterior. The expected best mode
classification probability is `max(1-e,p,1-p)`. Subtracting current value yields
the product expression in DERIVATION.md, including the negative-value cost term.

For a joint table, set `D0=w00-w10` and `D1=w11-w01`. The two observed signed
action advantages have sum `D0+D1=2s-1` and difference
`(1-2e)(D0-D1)=(1-2e)(1-2q)`. The identity
`|x+y|+|x-y|=2 max(|x|,|y|)` proves the joint expression. No independence
assumption is needed in this step. Its specialization to product tables is exact
in real arithmetic; an independently rounded product-to-joint conversion would
need its own input-quantization accounting before claiming bitwise equivalence.

The Fréchet interval for `w11` is both necessary and sufficient. Agreement
advantage is affine over that interval, so its maximum absolute value occurs at
an endpoint and its minimum occurs at an endpoint or its zero. Those points are
feasible tables, proving attainment of both stated bounds. The code and formal
corpus use those cases correctly. A sign that varies across the interval is
not determined by the two marginals alone.

As a separate exact example, use `q=p=9/10`, a perfect sensor and cost `1/20`.
The independent table gives net value `3/100`; the table with `w11=9/10` gives
`-1/20`; and the table with `w11=4/5` gives `1/20`. The same marginal values
therefore admit opposite decisions. A learned joint model must bind its masses
to a coherent data cohort; the native calculation supplies no such estimator.

## Native safety and quantization reasoning

The product function rejects invalid domains before derived arithmetic. Its
largest admitted product is `Q^2/2`. The joint function checks individual weights
before their sum, then requires that sum to equal `Q`; its intermediate sums are
at most `4Q` and products at most `Q^2`. The eager absolute-value negations receive
values between `-Q` and `Q`, not arbitrary signed-64 inputs. Both denominators
are positive constants. Valid output and the `INT64_MIN` refusal are disjoint.

The quotient/remainder implementations perform ties-to-even on nonnegative gross
gain, followed by subtraction of represented cost. Their represented-input error
is bounded by half a quantum. Separate coordinate Lipschitz bounds give the
product `5/(2Q)` input-plus-arithmetic bound. For the joint quantizer, each mass
changes by less than `1/Q`, so the supplied conservative `11/(2Q)` bound also
follows. The bounds limit the binary acquisition choice under the specified model,
assuming optimal terminal actions; they do not bound calibration error or regret
of an arbitrary subsequent neural controller.

One minor documentation ambiguity remains in the frozen `native_voi.reference`
docstring: "rounded only at output" could be read as rounding the signed net.
At `q=Q/2+1`, `p=Q/2`, `e=Q/4`, `c=1`, scaled gross gain is exactly `1/2`.
The declared contract returns `round_even(1/2)-1=-1`; rounding signed net would
return `round_even(-1/2)=0`. The derivation and both implementations use the
declared order correctly. This is a docstring clarification for a later source
revision, not a reason to alter the frozen protocol or reinterpret its results.

## Scope needed for subsequent task work

The one-query result does not establish greedy optimality when additional probes
can be combined. With independent uniform goal and mode, a perfect goal probe and
a perfect mode probe costing `1/10` each have individual net values `-1/10`.
Buying both improves success from `1/2` to `1`, giving joint net value `3/10`.
That complementarity is outside this deliberately one-mode-probe model.

A task evaluation still needs actual observation receipts, charged costs,
noise-model validation, coherent accepted beliefs and held-out utility comparison
against always-query, never-query, supplied-model and equivalent flat controls.
The formal native checks and this peer check are necessary arithmetic evidence
for such a study; they do not substitute for it.
