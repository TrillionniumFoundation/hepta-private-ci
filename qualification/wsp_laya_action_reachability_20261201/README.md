# Actual Laya ACT reachability and a compiled policy control

This qualification uses the current pocket4 adapter, independently re-read on
2026-12-01, and 42 retained original RAW forward captures. It does not run new
encoder forwards, train neural weights, or modify the deployed model.

## What is proved

The parent checkpoint is pinned by SHA256 in PROTOCOL.json. Its ACT network is
`Linear(772,256) -> GELU -> Linear(256,2)`. The first 768 inputs, the first
linear layer, and both biases remain fixed. The four probability-derived
auxiliary inputs may each take any value in [0,2], a superset of their valid
range. An arbitrary *effective physical* last-layer weight edit is allowed
inside the parent-centered Frobenius ball of radius `0.005 * ||W2||_F`.

For every scalar z, `ReLU(z)-0.4 <= GELU(z) <= ReLU(z)`. This follows from
the Gaussian tail bound `t(1-Phi(t)) < phi(t) <= phi(0) < 0.4`, for t>0,
and symmetry. The resulting hidden intervals bound the parent logit margin.
Any two-row edit changes that margin by at most `sqrt(2)*R*||h_mask||_2`.
If the lower margin exceeds this upper perturbation, no admitted effective
edit can flip ACT to ESCALATE. Removing the rank-one restriction only enlarges
the domain, so the negative result covers the original rank-one domain too.

| Editable last-layer columns | Certified rows | Minimum final margin lower bound | Minimum required radius / allowed radius |
|---|---:|---:|---:|
| Original first 64 | 42/42 | 2455.612395336 | 182.936184740 |
| Relaxed all 256 | 42/42 | 2442.188976003 | 91.662062267 |

The first implementation rounds binary64 operations outward. A second
implementation uses independent exact dyadic integer products and Fraction
arithmetic, checking all 8,257,536 pooled linear coordinates and all 84
squared Cauchy certificates. All pass. Original F32 captured logits and
independent F64 head reconstruction differ by at most 0.000297507.

This is a real-arithmetic effective-matrix statement. It does not certify
arbitrarily ill-conditioned factorized FP32 LoRA, every hardware GELU kernel,
encoder edits, first-layer edits, bias edits, or a ball centered on a different
checkpoint. The existing global norm restriction can only shrink this domain.

## Constructive weight programming control

The installed profile declares wrong-ACT cost 3 and ESCALATE cost 0.5.
If the top PRICE probability were calibrated correctness, the cost rule
would ACT when `pmax > 5/6`. Calibration is not assumed or proved here.

We compile `u=3*pmax-2.5` into two hidden neurons using
`GELU(u)-GELU(-u)=u`, and directly write native F32 component weights.
The reloaded component reproduces the saved component's outputs exactly;
the identity's maximum F64 discrepancy is 2.22e-16. This control changes
2,060 coordinates, including the first layer and biases. It violates the
original location and norm constraints and is not an eligible deployment.

| Population | KEEP diagnostic cost | Always ESCALATE | External rule | Compiled rule |
|---|---:|---:|---:|---:|
| 32 training rows | 2.90625 | 0.5 | 0.5 | 0.5 |
| 10 purged historical rows | 3.0 | 0.5 | 0.5 | 0.5 |

All compiled decisions are ESCALATE. This matches a trivial constant policy
and demonstrates compilation, not a new predictive capability. The diagnostic
cost scores correctness of the retained current PRICE prediction. It is not
the original balanced ACT training loss, a broker execution result, or profit.
Temperature scaling preserves raw argmax but need not preserve a deployment
threshold, so raw ACT classification is not asserted to equal live trading.

## Reproduce

Private inputs are supplied explicitly; no private weights, states, labels,
features, or exact row certificates are committed here.

```sh
python -m unittest -v test_reachability.py
python reachability.py --act-block /private/act_head_block.bin --adapter /private/adapter.safetensors --original-audit /private/audit --retained-study /private/study --output /private/new_run
python exact_verify.py --act-block /private/act_head_block.bin --run /private/new_run --study /private/study
```

The private bundle preserves the original 42 feature artifacts and their
journal SHA256, exact parent row-ID recipe and split, raw pinned ACT bytes,
current adapter, protocol, results, code, and exact certificates. A run refuses
an existing output directory. Dependencies: Python 3, NumPy, SciPy.

Five numerical/semantic tests pass. Actual interval run: 3.106 CPU seconds;
independent exact verification: 0.972 CPU seconds. These exclude prior encoder
capture, source recovery, and agent reasoning. There is no fresh independent
population and no positive adoption conclusion.
