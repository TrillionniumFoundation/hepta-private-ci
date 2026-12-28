# A 360-byte feedback policy for four generated streams

The strongest compact option in this experiment uses one stored policy and
replans on uncertain requests. It reproduced the full posterior certainty
equivalent (CE) to the reported precision while reusing a tree on 3,814 of
4,096 fresh synthetic requests. Fitting the action tree to the training
targets improved training CE and hurt fresh IID CE.

## What is fitted

Freeze the seed-11 checkpoint, learned spectral anchors, six-bit progressive
decoder from `bundle.json`, and the persistent two-regime interruption law
in `plan.py`. The four streams receive a draft each. Each of four attempts
can add one layer to one stream, with at most two successful increments per
stream. A failed attempt spends its slot. The predicted code stays fixed.

For terminal progress \(x\), candidate code \(k\) and target \(y\), let
\(q_m=\exp(-\ell_m)\) using the four losses in `../structure/model.py`.
The terminal exponential moment is

\[
L(x,k,y)=\exp[-2(0.55\,\mathrm{mean}_m\, q_m+0.45\prod_m q_m)].
\]

CE is \(-\log E[L]/2\). Higher is better. We average over both requests and
interruptions before taking the logarithm. Policies differ in the terminal
moment used to plan.

* **One-hot** uses the learned anchor of \(k\) as the sole possible target.
  It reuses the action selected by the existing rounded Q32 backup.
* **Empirical** averages \(L(x,k,y_i)\) over all training requests whose
  predicted code equals \(k\). This includes incorrect predictions. The
  implementation groups equal target arrays after checking exact equality.
  The 4,096 requests yield 4,069 correct codes. Codes 60 through 63 have
  zero predicted support and inherit the one-hot policy at every node.
* **Posterior** integrates over all 64 learned anchors with the request's
  complete softmax distribution, then solves the floating-point Bellman
  recursion separately for each request.
* **Guarded** reuses the compact one-hot policy if its model regret bound is
  at most \(10^{-4}\). It solves the same full posterior recursion for the rest.

The empirical policy observes only \(k\) and the completion history. Given
the history, the success probability \(p_m\) follows from the posterior over
the two service regimes. Interruptions are independent of target identity.
For successes \(x\), failures \(f\), and terminal moment \(T_k(x)\), the
recursion therefore minimizes

\[
 V_k(x,f)=\min\Bigl\{T_k(x),\min_{m:x_m<2}
 [p_m V_k(x+e_m,f)+(1-p_m)V_k(x,f+e_m)]\Bigr\}.
\]

At four attempts only the first term remains. Conditioning on the first
action and applying backward induction proves optimality for each training
group. Every group enters the global moment with its nonnegative empirical
frequency. Thus minimizing independently per supported code also minimizes
the empirical joint moment over all policies with this information. Random
mixing of actions cannot lower the minimum. The argument uses the supplied
service law and a frozen decoder. It provides no guarantee for unseen data.

## Compilation and verification

For a deterministic policy and known code, earlier completion bits fix the
entire earlier sequence of actions by induction. At depth \(d<4\) there
are at most \(2^d\) such prefixes. Each code needs at most 15 action slots.
At position \(i\) a failed attempt moves to \(2i+1\), a success to \(2i+2\).
The initial position is zero. The fifth level contains only terminal states
and requires no action. STOP and the four stream indices use values 0 to 4.
Unused slots are zero. Slot \(i\) of code \(k\) starts at bit \(3(15k+i)\)
with low bits first. Each table therefore takes \(64\times15\times3=2880\)
bits, or 360 bytes, including failures and retries.

The prior action quotes occupy 459 × 5 × 64 × 8 = 1,175,040 bytes. Each
packed table replaces the decisions of one such lookup. It discards quote
magnitudes and off-policy nodes. The byte count excludes the encoder,
decoder, branch costs, digest, serialization, and working memory.
`portable.load` still constructs the quotes at initialization here.
`compact.run` discards them after extracting the one-hot decisions and
keeps separate reference policies for the checks. The guarded arm requires
the full planning model and incurs additional Bellman work on uncertain
requests. Replanning consumes no simulated media slots. No latency or
peak-memory inference follows from the storage comparison.

`deliver` reads a packed action and asks the existing guard to validate an
ordinal choice against the current mask and budget. The check uses the
Python oracle in `../runtime/check_native.py`. Native HIA execution is
outside this test. For each packed policy all 64 × 16 bit strings ran
through live progressive generation. All 4,096 action calls and all 4,096
returned arrays per policy agreed with the uncompressed table and the
corresponding terminal tiers. Neither stored policy stopped early in this
sample. Separate tests exercise STOP and a disallowed third increment.

## Why the gate can reuse a tree

Let \(a=e^{-2}\), \(H=4\), \(S=2^{32}\). Rounding a stop quote up and
continuation quotes down can lose at most \(2/S\) in CE per step in exact
arithmetic. The log moment backup is monotone and translation equivariant
in child CE values, so an error bounded by \(b\) at all children propagates
by at most \(b\). Over the horizon this gives \(2H/S\) in CE, hence at most
\(D=1-\exp(-4H/S)\le 4H/S\) in moment since moments are at most one.
The implementation takes the larger bound \(4H/S\) and verifies it once by
direct replay against each of the 64 diagonal optima. The measured maximum
excess is \(2.78\times10^{-17}\) in binary64. Recheck the certificate when
either the table or model changes.

If \(r\) is the mass of the predicted code, compare the cached policy with
the full posterior optimum. On that code the latter cannot beat its
diagonal optimum. On every other code the moment difference is at most
\(1-a\). Since every moment is at least \(a\), the conditional CE loss is
bounded by

\[
 B(r)=\tfrac12\log\left(1+
          \frac{r(4H/S)+(1-r)(1-a)}{a}\right).
\]

This is a bound under the learned posterior, conditional on the same
predicted code and decoder. It does not cover calibration or model error.

## Results on fresh requests

The synthetic generator used seeds 47492520 and 47492521 for fresh IID and
held-out draws. Both tables were fixed before loading the scoring dictionary.
The external targets are checked against each test request. For each arm
the evaluation sums both persistent regimes and all 16 bit strings per
request, using a fair filler bit after STOP. The resulting moments agree
with an independent DAG recursion within \(1.12\times10^{-16}\).

| Group | Requests | Joint correct | One-hot CE | Empirical CE | Posterior CE | Guarded CE | Reused | Replanned |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| IID | 2,048 | 2,031 | 0.98390712 | 0.98372687 | 0.98393742 | 0.98393742 | 1,927 | 121 |
| Held out | 2,048 | 2,027 | 0.98118810 | 0.98118810 | 0.98284426 | 0.98284426 | 1,887 | 161 |

All arms use four media slots on average. The decoder preserves the
predicted code at every exit, so the semantic counts are shared. The guarded
trees differed from full planning on 75 IID and 30 held-out requests. Their
largest measured model CE loss was \(2.23\times10^{-16}\) or less. The
largest accepted bounds were 0.00009497 and 0.00009426. Unconditional
one-hot reuse had worst model losses of 0.00477 and 0.12495 respectively.

The empirical table changed 19 of 960 slots, all on codes 18, 24, 40, 55.
Its training CE rose from 0.98556602 to 0.98565385. On fresh IID requests
the empirical minus one-hot CE was −0.00018025, with a paired 95% percentile
interval of [−0.00022124, −0.00014141]. Empirical minus posterior was
−0.00021056 [−0.00029716, −0.00014702]. On held-out requests 2,047 of
2,048 predictions used the unseen-code fallback, and the remaining one
also used an unchanged tree. Empirical tied one-hot and trailed posterior
by 0.00165616, with difference interval [−0.00317556, −0.00039312].
Each interval uses 4,000 paired request resamples conditional on the frozen
training run. No inference across training seeds or real media is implied.

## Reproduce

From this directory with NumPy, SciPy and CPU PyTorch installed, generate
the positive-coordinate modules in a temporary directory and run the checks.

```sh
out=$(mktemp -d)
python3 -B ../joint/repair.py > "$out/positive_arm.py"
python3 -B ../joint/repair.py --stop > "$out/positive_policy.py"
export PYTHONPATH="$out:${PYTHONPATH:-}" OPENBLAS_NUM_THREADS=1
python3 -B -m unittest -v test_compact
python3 -B compact.py > "$out/replay.json"
cmp "$out/replay.json" compact.json
```

The last comparison assumes the same numerical environment. The JSON
contains both packed policies and their SHA-256 digests. For a single
known predicted code, `restore(record["controllers"]["one_hot"])` returns
the bytes consumed by `deliver(decoder, blob, code, attempt)`. The callback
receives only the selected stream index and returns a Python boolean.
