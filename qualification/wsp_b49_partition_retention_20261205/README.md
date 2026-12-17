# B49 edits that preserve the continuation partition

On the two already disclosed fit53 worlds, four independently fixed B49 endpoints produce exactly the same repaired policy. They retain every original continuation and STOP decision, change 90 terminal directions only where both frozen laws agree, and pass all 792 native states and 5,219 complete cost contexts under both laws. A portable exact certificate extends that retention result to every real additional utility cost on the same fixed state/action graph.

This is an adaptive mechanism experiment on the old two-world domain. The separate fresh128 prospective experiment is not a result of this bundle. No live model, runtime pointer, or trading service is changed. Native qualification remains unpriced and production-ineligible.

## Why this edit class

The preceding semantic-wire probe repaired many terminal directions but changed confidence relative to continuation scores. Its zero-forward counterfactual diagnosis showed that preserving the original continuation partition could avoid added paid waiting. The present experiment freezes that mechanism before exporting native features or fitting: B49 alone is allowed to change, while the encoder and Q head are fixed within each encoder arm. Terminal targets change only when the stored-normalized and fixed-reference endpoint intervals strictly agree; eight conflicting directions retain the original action.

The original encoder and a previously fixed wire-only encoder each receive one direct linear-program proposal and one FISTA gradient proposal under the same information, 1,018 inequalities, final margin `2^-20`, and L1/L-infinity limits 128/16. The actual training-final baseline is `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`.

## Actual candidate comparison

| Encoder | Method | Changed B words | Total changed neural words from trained baseline | Optimizer wall seconds |
|---|---|---:|---:|---:|
| Original | Direct LP | 9 | 9 | 0.065061389 |
| Original | Gradient FISTA | 49 | 49 | 0.199172105 |
| Wire-only | Direct LP | 6 | 92 | 0.083585161 |
| Wire-only | Gradient FISTA | 49 | 135 | 0.198670782 |

The wire encoder itself changes 86 words. All four models have the same complete 792-state action table and therefore the same value intervals on this domain. **Direct editing did not outperform the gradient endpoints in model quality.** Its measured differences are fewer changed B coordinates and these particular optimizer timings; this is not a general speed, energy, or economic efficiency claim.

All four independently checked final-margin systems pass exactly. The direct LP's internal doubled margin has three and two tiny strict serialized-F64 violations, respectively; these original failures are retained. Final-margin acceptance and actual native qualification are separate, successful checks.

## Native value results

Eight reader invocations cover four candidates times two laws. Each invocation contains the same old IID and OOD worlds and compares to the actual trained baseline, including for the wire arms.

| Quantity, for every candidate | Stored-normalized law | Fixed reference law |
|---|---:|---:|
| IID root gain | exactly 0 | exactly 0 |
| OOD root gain interval | [0.04737105009412623, 0.047371050099264345] | [0.08868832247453273, 0.08868832247852909] |
| Uniform two-root mean interval | [0.023685525047063116, 0.023685525049632172] | [0.044344161237266366, 0.044344161239264546] |
| Strictly negative zero-cost states / all states | 0 / 792 | 0 / 792 |
| Strictly positive zero-cost states | 116 | 116 |
| Strictly negative cost contexts / all contexts | 0 / 5,219 | 0 / 5,219 |
| Strictly positive cost contexts | 716 | 716 |
| Original target-action mismatches | 0 | 0 |

The remaining states and contexts have exactly zero difference. There are no unresolved differences in these candidate comparisons. Two IID and 88 OOD terminal labels change; continuation actions, STOP decisions, and the original terminal-versus-continuation partition are unchanged. Linear future-reward-minus-fee root changes equal the NDU root changes for these policies, but the two objective definitions remain separate.

The native endpoint batch took 9.475589938 seconds wall and 6.932466774 seconds of **Python parent CPU**; that CPU number excludes native child CPU. No optimizer or new world was used during endpoint evaluation. The result, exact request/response pins, full action and linear analyses, and original stdout/stderr are retained in `ENDPOINT_RESULT.json` and `OWNER_INPUTS.json`.

## What the all-cost theorem proves

For each of the four fixed policies, either the terminal action is unchanged or a PUT/CALL swap has a strict correct sign under both endpoint interval laws. At a changed terminal the value difference is the appropriately signed product of `2p-1` and `U(+1,c)-U(-1,c)`, which is nonnegative for every real `c >= 0`. At a shared continuation, both policies incur the same nonnegative fee and use the same normalized branch law, so their difference is a nonnegative weighted sum of successor differences. Strict tick advance permits backward induction.

The certificate retains all native score words, legal actions, state identities, branches, both endpoint bands, represented F64 fees and Q32 conversions needed for that argument. It verifies complete graphs and the fixed action partition, not a sample of states. The original checker and a second agent's execution both pass all four candidates, both laws, 792 states per candidate, and four corruption controls. Neither execution calls a model or optimizer.

The quantifier varies **additional cost in utility on the fixed native state/action graph**. It does not write a new cost into `State.charges` and rerun the network. Native score/source authenticity remains an explicit premise. This does not certify new states, new schedules, market dynamics, a global NDU optimum, or priced evaluation/editing costs.

## Exact L1 cost bounds

A separate post-execution exact dual analysis consumes the existing LP marginals, with no new optimization or model call. Independent reconstruction checks every final-margin row, protected field and effective serialized budget.

| Fixed encoder | Certified L1 lower bound, approximate | Feasible endpoint L1 upper bound, approximate | Certified gap, approximate |
|---|---:|---:|---:|
| Original | 1.0667987028229675 | 1.0668088313008157 | 0.000010128477848127277 |
| Wire-only | 1.059870853512377 | 1.0598805730436938 | 0.000009719531316639503 |

These bound the sealed conservative **real-logit final-margin polyhedron** for B49 with the specified fixed encoder. They are not minimum neural word-count proofs, arbitrary nonlinear repair lower bounds, or proofs of universal native optimality. Exact rational/hex evidence and 12 independent corruption controls are in the two dual capsules. The independent checker's initial schema failure and its explicitly narrow correction remain preserved.

## Execution history and immutable failures

The feature phase used exactly two hidden exports and four binding comparisons. All 48 nextest tests across the two readers, locked/offline checks, strict Clippy and release builds passed after the documented setup-only dependency fetch. The first offline build's missing locked dependency and all source/lock pins remain in the source/phase capsule. Existing prior reader build records are dependencies, not new experiments counted again.

The first four local fit dispatches were lost when the temporary execution environment disappeared. Their outcomes remain `UNKNOWN_EXECUTION_ENVIRONMENT_LOSS`; no candidate or scientific result was observed. They are not treated as absent proposals or erased attempts. A separately sealed recovery batch ran all four arms on Desktop. Both NPZ files and complete compressed constraint streams matched the original pre-fit seal exactly. There were four completed recovery optimizer calls, with an upper bound of eight optimizer invocations across the original unknown attempts and recovery. The six native feature calls were preserved and never repeated. The complete experiment adds eight endpoint calls, for 14 completed native calls total.

## Reproduction and artifact boundaries

Run the standard-library portable proof check from this directory:

```sh
python3 verify_bundle.py --self-test
```

For direct access to the frozen theorem checker:

```sh
python3 verify_all_cost.py --certificate ALL_COST_CERTIFICATE.json.gz \
  --sha256 4148a801b5796216ca0d38ab038981e88740426fbe111e97e0bdab91f4f869d1 --self-test
```

`verify_bundle.py` verifies every top-level payload and every member of all semantic source/evidence capsules, then executes the unchanged all-cost checker. It checks retained dual and fit evidence integrity but does not pretend to rerun owner-input-dependent fitting, hidden export, the native network, or the independent B49/dual checkers. Full private checkpoints, hidden matrices, raw checkpoint-bearing requests and large responses stay on Desktop at their exact `OWNER_INPUTS.json` paths. The NDU and hidden-reader source/build dependency archives are included; their reference packet is the pinned synthetic reference, not a market claim. Existing full source identities and compiled binary pins make native reconstruction reviewable without activating it.

The archive manifest and Git blob size checks are delivery checks. Repository CI is a separate check on the exact published head and is not preclaimed passed. This qualification does not duplicate the exposed fresh64 failure, Q147 impossibility certificates, original TRAIN64 charge/physics experiments, or older guarded-11-word edits.
