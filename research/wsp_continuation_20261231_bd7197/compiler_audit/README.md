# WSP compiler: pinned implementation audit

This directory contains an executed, small CPU audit of the official implementation of **Weight-Space Programming as Compilation**. It is a method audit with exact scalar oracles, not a replication of the full paper benchmark, a HeptaTrader checkpoint experiment, or evidence of improved trading performance.

## Provenance

- Paper: <https://arxiv.org/abs/2612.46094> (submitted 2026-12-29).
- Official repository: <https://github.com/ahmedehabb/wsp-compiler>.
- Pinned commit: `90f9f4aa60c087e9e13657a148a26fc40fb9c918`, committed 2026-12-30 07:50:44 UTC.
- The three Python modules and upstream LICENSE under `official/` are byte-identical to the Git blobs recorded in `source_manifest.json`. Every execution checks all four Git blob hashes before tests.
- The source subset supports the PyTorch Sequential API used by these tests. It is not a complete install of every optional upstream feature.

## Run without downloads

An environment with Python, NumPy, and PyTorch already installed needs only one file:

```bash
python run_compiler_audit_standalone.py --output-dir /tmp/wsp_compiler_audit
```

The runner embeds the source snapshot, license, manifest, and audit script. It uses no network, downloads no models, runs no installer, and reads no private checkpoint. It extracts the audited source to the requested output directory, verifies its identity, executes the test script, and writes `compiler_boundary_results.json` there.

For the unpacked source tree:

```bash
python reproduce_compiler_boundary.py
```

If dependencies are installed in a separate directory, `WSP_AUDIT_DEPS` can point to that directory. This is optional and not required in Colab with NumPy/PyTorch available. `build_standalone.py` regenerates the one-file runner deterministically from the manifest, source snapshot, and test.

## Observed results

Local execution used Python 3.12.16, NumPy 2.3.5, PyTorch 2.16.0+cpu, CPU, one Torch thread, and float64. There were zero backward passes and zero optimizer steps. Test execution after imports took approximately 0.013 seconds; this excludes environment setup and import time. Independent execution of the packaged single-file runner reproduced the same numeric results. Remote Colab results, if run later, should be retained separately.

The raw result includes 11 threshold inputs evaluated for each of two comparisons, 18 conditional-value inputs, and 10 splice inputs split between a counterexample and a true-dead-slot control.

| Probe | Exact Python/algebraic oracle | Official compiled result | Interpretation |
|---|---:|---:|---|
| `x > 0`, x=0 | 0 | 0.5 | Strict threshold is softened |
| `x >= 0`, x=0 | 1 | 0.5 | Inclusive threshold uses identical weights |
| `x > 0`, x=-1e-6 | 0 | 0.49996 | Boundary error is not limited to exact equality |
| `x > 0`, x=1e-6 | 1 | 0.50004 | Small positive margin remains approximate |
| Return v only if trigger>0; trigger=-1, v=100 | 0 | 50 | Inactive branch leaks outside the implicit M=50 bound |
| Same conditional; trigger=-1, v=-100 | 0 | -50 | Leakage is symmetric |
| Splice an identically zero patch; non-dead smallest-norm slot; x=1 | base+patch=2 | 1 | Existing function is lost even though patch itself is zero |
| Same splice with a genuinely dead outgoing slot | base+patch | Exact on all five probes | The necessary preservation condition matters |

The compiler produces exactly identical parameter tensors for the strict and inclusive functions. The conditional-value test detects four false-branch leakage cases (v=-100,-51,51,100) and a maximum absolute leakage of 50. All tested cases with |v|<=50 are exact. The splice changes a decision based on output>1.5 from true to false at x=1.

## Exact mechanisms and corrected contracts

### 1. Comparison semantics

`python_mlp.py` lowers both `ast.Gt` and `ast.GtE` to the same `step`. The backend implements

\[
s_k(x)=\operatorname{clip}(kx+1/2,0,1).
\]

For the default k=40, exact binary outputs require x<=-0.0125 or x>=0.0125. At x=0 both comparisons return 0.5. The backend documents a sharp approximate indicator; the problem is treating this compilation as exact Python comparison semantics without a domain/margin contract.

A finite feedforward ReLU network is continuous. A strict or inclusive threshold is discontinuous on a domain that contains values approaching zero from both sides. No choice of finite ReLU weights can implement that threshold exactly on all real inputs. An exact First-Passage/Reset boundary therefore needs an explicit discrete comparison primitive or a restricted reachable domain with a proven nonzero margin and a separately defined equality rule. Increasing sharpness alone does not distinguish `>` from `>=` at equality.

### 2. Value-domain guard

The documented backend gate is

\[
g_M(f,v)=\operatorname{ReLU}(v+Mf-M)-\operatorname{ReLU}(-v+Mf-M).
\]

For f=1 it equals v. For f=0 it equals sign(v) max(|v|-M,0), and therefore equals zero only when |v|<=M. The Python lowering hard-codes M=50 without deriving or checking a bound on the value expression. This is a missing front-end domain contract, not a counterexample to the backend's explicitly bounded statement.

The corrected contract requires a sound interval for every gated value, an M covering that interval, and an actually binary flag. A non-binary flag near a threshold needs a distinct approximation/error contract. First-Passage probabilities, monetary values, continuation targets, and normalized state channels must not share a hard-coded amplitude bound without verification.

### 3. Splice preservation

The counterexample uses

\[
f(x)=0.001\operatorname{ReLU}(1000x)+\operatorname{ReLU}(x)=2\operatorname{ReLU}(x).
\]

The selected outgoing coefficient 0.001 is small, but its contribution is ReLU(x). Replacing that neuron by a zero-output patch changes f to ReLU(x). A zero patch should leave the original function unchanged under an additive-preservation contract.

This is structural: positive rescaling of incoming weights by c and outgoing weights by 1/c leaves a ReLU neuron's function unchanged while making its outgoing norm arbitrarily small. Outgoing norm is therefore a coordinate-dependent importance heuristic, not a proof of deadness. In deeper networks, zeroing cross-block connections can also remove pathways that previously contributed to the retained computation.

Preservation requires proven available capacity over the declared input/reachable-state domain, or an explicit bounded-ablation allowance tested against held-out behavior. A rejected or unverified splice must retain the unmodified checkpoint. The true-dead-slot control shows that an appropriate special case works.

## Implications for a HeptaRuntime WSP subsystem

These findings justify three promotion gates before applying this public compiler to Hepta Neuron: (1) comparison semantics and boundary probes, (2) value-domain and floating-point contracts, and (3) preservation evidence for every overwritten subcircuit. They do not identify a defect in any particular Hepta checkpoint.

In an agent loop, a useful patch proposal should carry the original checkpoint identity, declared edited tensor slices, the exact target contract, domain assumptions, and a causal probe showing the intended local effect. A no-op candidate, independent holdout evaluation, and rollback on any failed gate must remain available. Local operator agreement does not establish end-to-end NDU improvement or trading profitability.

## Artifact index

- `compiler_boundary_results.json`: complete local raw numerical results and environment.
- `reproduce_compiler_boundary.py`: readable executed test and exact oracles.
- `run_compiler_audit_standalone.py`: portable offline Colab/Kaggle runner.
- `build_standalone.py`: deterministic packager.
- `source_manifest.json`: immutable provenance and source blob identities.
- `official/`: unmodified official source subset and upstream license.

No source repair has been applied in this experiment. The audit intentionally preserves the official code so the failing examples remain reproducible.

## Delivery organization

The literature review is consolidated in the parent `LITERATURE_REVIEW.md`. Scientific scripts, official source snapshots, source pins, standalone runner and the original raw numerical result remain unchanged. This delivery manifest records the organized package.
