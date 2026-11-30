# Hepta Continuous Spiking research runtime

The installed `hepta_continuous_spiking.HeptaContinuousSpikingNetwork` runs the pinned finite-volume population model, with He–Xiong equity and a separate perpetual American put issued to exercise at the same wall. Its default is `risk_channel="american_put"`. The original credit-loss and zero-risk variants remain available as `"credit_loss"` and `"off"`. Each step transports a live margin distribution, accumulates first-hit mass into a one-step refractory state, and routes the current log equilibrium-wall displacement to the next layer. Deterministic population logits are available at every time. Contract calibration and quote-table creation occur at construction. BP optimizes the native trainable parameters.

## Install and use

With PyTorch, NumPy and SciPy installed, the supplied wheel can be installed without network access. The build itself uses the Python standard library.

```bash
python build.py
python -m pip install --no-index dist/hepta_continuous_spiking-0.1.0-py3-none-any.whl
```

```python
import torch
from hepta_continuous_spiking import HeptaContinuousSpikingNetwork, edited_readout

torch.manual_seed(4572)
model = HeptaContinuousSpikingNetwork(3, 3, 2, layers=2, atoms=6, dtype=torch.float64)
frames = .8 * torch.randn(11, 6, 3, dtype=torch.float64)
early, state = model(frames[:4])
later, final_state = model(frames[4:], state)
loss = later[-1].square().mean()
loss.backward()

# Obtain edit and protection support by running independently batched examples.
with torch.no_grad():
    edit_logits, edit_state = model(frames[:, :2])
    _, protected_state = model(frames[:, 2:4])
    targets = edit_logits[-1] + frames.new_tensor([[.012, -.008], [-.007, .016]])
revised = edited_readout(model, edit_state, targets, protected_state=protected_state)
```

Frames have shape `[time, batch, input_size]`. Each state tuple contains one typed population state per layer. Passing the returned state to the next invocation maintains values and gradient history. The original checkpoint and streaming channel guards remain active. Supported floating dtypes are FP32 and FP64. Model inputs and head features must share the model dtype and device. Only CPU was qualified here. The constructor, the transport, and the structure of the returned state follow the native calling conventions. Callers choose input width, hidden width, and number of outputs explicitly.

## What the edit solves

Construct each final feature row from the last layer in the native order, $f=(\log B,\ h,\ E/20,\ P/20)$, where `log_boundary` is the log displacement from the reference boundary. Append a single constant one to include the bias. Let the edit feature rows form $A$, the protected feature rows form $C$, and combine the original head coefficients and bias into $\Theta$. Targets are absolute logits, one full output row for each edit example. Both support batches must come from the model being edited.

For $D=Y-A\Theta$, the equality constraints on the update are

$$
A\Delta=D,\qquad C\Delta=0.
$$

With $N$ an orthonormal basis of $\ker C$, write $\Delta=NZ$. If the system is consistent and the relevant directions are retained, $\Delta=N(AN)^+D$ is the unique minimizer of the Frobenius norm. This follows by separating the retained right singular subspace of $AN$ from its nullspace. Additional components in the nullspace increase the squared norm without changing any designated output. If the requests conflict, the protected batch spans all required directions, or the required displacement falls into a discarded direction, the function checks the achieved logits and raises `InfeasibleReadoutEdit` when they exceed tolerance.

The solve is computed in FP64 on the CPU. Singular values of $AN$ must exceed $\max(\mathrm{rcond},\sqrt{\epsilon_{\rm model}})\,\lVert A\rVert_2$. Referencing the original edit matrix prevents a nearly identical protected row from making its tiny projected residual appear large relative to itself. The default `rcond` is $10^{-4}$. The separate default update-norm limit is $100\max(1,\lVert\Theta\rVert_F)$. Users may set a finite `max_update_norm`, `atol` and `rtol`. Protected row rank uses a double-precision backward-error cutoff. The stored candidate is checked by executing the native affine head at the deployment dtype on both batches. Both tolerances default to 64 machine epsilons. The solver therefore enforces a numerical accuracy contract and may reject an exact-arithmetic solution with an unsafe update. A successful call returns an independent model copy. Errors leave the supplied model untouched. The edit covers the declared final states. Other rows and earlier times can change. The head edit neither fits nor identifies the hidden dynamics.

## Reproduce and inspect

Run from this directory with the upstream checkout available locally and a Python interpreter containing torch, numpy, scipy, pip and venv. The archive and source-manifest paths are recorded in `upstream.json`.

```bash
sha256sum -c SHA256SUMS
python build.py --verify-upstream /path/to/hepta-private-ci
python verify_install.py /path/to/hepta-private-ci --out /tmp/hepta-install-check.json
```

The verifier compares two independent wheel builds and the distributed wheel. It uses a separate process to generate reference outputs from the original ZIP. It then creates a new venv with system site packages disabled and explicit links to locally installed dependency distributions, establishes that the project is initially absent, and installs only the project wheel via `pip --no-index`. The site-package search path contains no checkout or build tree. Isolated Python executes the installed tests. `pip check` verifies dependency metadata. The offline setup requires an existing installation of the dependency stack. Large dependency wheels are external to the distribution.

The check records CPU, single-thread, seed 4572, one 11-frame batch, six trajectories, two layers of width three and six finite-volume nodes. The FP32 and FP64 random fixtures differ because native random generation depends on dtype. Each compares to its own pristine upstream counterpart. See `verification.json` for exact values and software versions.

| Measurement | FP64 | FP32 |
|---|---:|---:|
| Native archive versus wheel, all logits and all final-state tensors, max abs | 0 | 0 |
| Four segments versus full sequence, logits, carried state and checked BP gradients, max abs | 0 | 0 |
| Edited two-target logits, max abs | 2.22e−16 | 7.45e−9 |
| Protected two-row logits, max abs | 6.11e−16 | 1.19e−7 |
| Coefficients versus independent stacked NumPy minimum-norm solution, max abs | 1.10e−13 | 1.24e−8 |
| Unprotected two-row logits, maximum observed change | 0.024665 | 0.017045 |
| Lower-to-upper wall gradient L1 range across 11 times | 0.00882–0.93903 | 3.86816–5.70771 |

Ordinary autograd reached the input, both force columns in each of the two layers, and each layer's input projection from a final-time loss. For one selected entry per group, the largest error versus a same-dtype central difference was $7.97\times10^{-11}$ in FP64 and $1.62\times10^{-5}$ in FP32. A second check promoted the rounded FP32 coefficients to FP64 to resolve cancellation in small derivatives. Exact stage and streaming parity, deterministic checkpoint loads after a successful edit, conflicting duplicate targets, overlapping protection, saturated protection, nearly coincident rows and an explicit norm budget were checked. These measurements concern implementation and finite-support correctness on a single fixture. They do not measure training speed, task accuracy, protected generalization or a replacement for BP.

## Provenance

`upstream.json` pins the ZIP, vendor manifest, upstream Git revisions, blob IDs, original SHA-256 hashes and redistributed hashes of five modules. Three modules are byte-for-byte original. The two relocated imports carry a modification notice. `build.py --verify-upstream` checks both the pinned hashes and the exact allowed textual import changes. The wrapper and readout editor are new. Full upstream Apache-2.0 license text and the repository attribution notice are included in the wheel. The root `SHA256SUMS` is a detached manifest of the package sources, audit tools, numerical record, licenses and built wheel. The wheel also contains its own installation RECORD.
