# Executing a packed feedback policy in native HIA

[The executable](native_compact.py) loads a 360-byte controller, the trained
seed-11 checkpoint and the same decoder bundle used by [portable.py](portable.py).
It reads the serialized digit layers and anchors directly. Online initialization
builds neither a Bellman graph nor a table of quotes. The packed action bytes
and the model bundle are pinned to their certified digests. The deployment
path with `--serve --blob` has no dependency on the reference results in
`compact.json`.

## Division of work

The host computes the posterior once from four potentially missing inputs.
It extracts the 45-bit word of the most probable code from at most seven
bytes. The native HIA function receives six signed 64-bit integers in order.

| Input | Meaning |
|---|---|
| word | 15 three-bit action slots of one tree |
| pos | Current heap index from 0 to 14 |
| left | Remaining attempts from 1 to 4, including this attempt |
| mask | Four available streams in the low four bits |
| mass | Posterior maximum rounded down in units of 2⁻⁵² |
| ready | One if a posterior-specific replacement tree has been supplied |

For the [regret bound](COMPACT.md), write \(a=\exp(-2)\),
\(D=4H/2^{32}\), \(H=4\), and \(T=10^{-4}\). Solving \(B(r)\le T\)
for the modal probability \(r\) gives the threshold

\[
r_* = \frac{1-a-a(\exp(2T)-1)}{1-a-D}.
\]

Using 80-digit decimal arithmetic and rounding up yields the integer
4,503,458,654,114,727. The HIA program compares the supplied mass with
this constant. Below it, the program returns 5 at the root to request one
new plan. The host then constructs the DAG on first use, computes terminal
losses for the proposed code only, integrates its 64 possible targets and
runs the floating-point Bellman backup for that request. The replacement
tree fits in another 45-bit word and the host resubmits the root with
`ready=1`. The replan signal spends no media slot. Replanning, setup,
posterior evaluation and I/O are outside the four-attempt media budget.

For a ready or accepted tree the native function validates the depth
against the remaining budget, shifts by three times the heap position,
masks the low three bits, checks the stream against the live mask and
returns 0 for STOP or 1 through 4 for a stream. It returns −1 for invalid
state or action. Invalid shift operands are replaced by safe values before
checked arithmetic. The host owns the state, supplies the mask, dispatches
only the selected stream and advances the heap by the observed success bit.
A failure consumes the attempt and preserves the previous media. The native
program trusts the host to provide the correct posterior mass, tree,
readiness flag and progress. The deployment requires the same frozen model,
service law and action semantics used by the offline certificate.

The 360 bytes cover the persistent one-hot decisions. The decoder also
uses 39,936 digit bytes and 106,496 anchor bytes. The trained network,
native code and runtime require additional memory. A hard request computes
an 81 × 64 terminal moment array (41,472 bytes for that array alone) and
one request's Bellman values and actions. Only the structural graph is
retained for subsequent hard requests. No peak memory or latency claim
follows from these payload sizes.

## Verification

[The verification record](native_compact.json) contains digests of the
source, lowered core and linked binary. The pinned compiler produced
2,243 bytes of x86-64 machine text. The build checks direct code generation,
standalone core reverification, the absence of compiler fallback and the
binary digest. A Python oracle checked 7,680 combinations spanning every
valid heap position, mask and three-bit code at four confidence/readiness
settings. Another 78 boundary cases agreed with the oracle and HIA
interpreter, including signed 64-bit extremes.

Verification reconstructs the original Q32 quotes **one code at a time**,
discards them, and keeps all reference computation outside `--serve`.
All 64 × 16 completion strings ran against native HIA. The 4,096 actions
and 4,096 media arrays agreed with the references. The serving object still
had no planning graph at this point. Its CLI also reproduced the complete
archived response for `request.jsonl` using the raw 360 bytes.

The second test replayed the archived 4,096 inputs as individual requests
and drew one persistent service regime per request. Completion RNG seeds
were 47492540 and 47492541. Every machine result was checked against a
Python bit and eligibility calculation. Every generated array matched
the purchased layers. After generation, the verifier integrated the two
regimes and all 16 completion strings for each selected tree. Both exact
CE values matched the archived guarded values with zero measured difference.

| Cohort | Reuse | Replan | HIA calls | Failed attempts | Joint correct | Sampled CE | Integrated CE |
|---|---:|---:|---:|---:|---:|---:|---:|
| IID | 1,927 | 121 | 8,313 | 2,671 | 2,031 / 2,048 | 0.98402703 | 0.98393742 |
| Held out | 1,887 | 161 | 8,353 | 2,744 | 2,027 / 2,048 | 0.98271965 | 0.98284426 |

The path and request tests together issued 20,762 checked machine calls.
These comprise 4,096 one-hot decisions, 16,384 online decisions and 282
replanning signals. The request cohorts reuse the compact study, so these
are deployment checks with synthetic failures. The gate guarantees model
regret under the stated assumptions. It provides no out-of-sample
calibration or hardware performance guarantee.

## Reproduce

Run each invocation in a fresh Python process on x86-64 Linux with ld,
NumPy, SciPy and CPU PyTorch. Set `BACKEND` to the Hepta checkout containing
the [pinned compiler sources](../../v7/runtime/hia_blobs.json). Run from
the current experiment directory.

```sh
out=$(mktemp -d)
python3 -B ../joint/repair.py > "$out/positive_arm.py"
python3 -B ../joint/repair.py --stop > "$out/positive_policy.py"
export PYTHONPATH="$out:${PYTHONPATH:-}" OPENBLAS_NUM_THREADS=1
python3 -B native_compact.py --export > "$out/actions.bin"
wc -c "$out/actions.bin"
python3 -B native_compact.py "$BACKEND" --serve --blob "$out/actions.bin" < request.jsonl
python3 -B native_compact.py "$BACKEND" --blob "$out/actions.bin" > "$out/check.json"
cmp "$out/check.json" native_compact.json
```

The last comparison assumes matching compiler and numerical environments.
The serving interface accepts one JSON object per line. The `inputs` field
has four arrays in text, audio, image and video order with widths 32, 32,
36 and 108. A missing stream may be null. The harness supplies four Boolean
`completed` flags, consumed one at a time. Applications can instead use
`model(inputs, attempt)` on an initialized `Live` instance and return a Boolean
only after the requested stream finishes or expires.
