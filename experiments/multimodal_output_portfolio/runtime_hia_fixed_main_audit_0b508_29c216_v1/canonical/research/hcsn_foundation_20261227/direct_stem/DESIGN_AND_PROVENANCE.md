# Analytically programmed HCSN event stem

## Scope and provenance

This profile fills every real tensor in the existing `HCSNStem` using deterministic analytic values. It preserves the original input-conditioned two-state renewal dynamics and four dense matrices per layer. It uses no padding, labels, loss, optimizer, gradients, random weight values, model forwards or GPU during construction. It is a bounded numeric event stem. Parameter count does not establish language competence, learned knowledge or foundation-model generalization.

Source repository: `TrillionniumFoundation/hepta-private-ci`; branch: `research/hcsn-rsi-stem-20261227-49878`; revision: `143a05e75e0c2bc3bb2b7d23196316dff5968eb0`; original directory: `tools/hcsn/rsi_stem_20261227`.

| File | Original Git blob | Normalized SHA-256 |
|---|---|---|
| config.py | 2d8cece354840fc1aa952d3d54ea67e97fe9d892 | 82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e |
| model.py | 978240b3aeb21d5bc2149ae051bc70ab84251bb5 | ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26 |

Config is unchanged. Model normalization only removes the future-annotations import to follow repository policy. Copies in `tools/hcsn/direct_stem_20261227/upstream` are hash checked during construction and loading. [Original source directory](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227).

The source identifies earlier Erlang ancestry at revision `12ef25af15e40b53b44b277e61d799f670127b4a`: `tools/hcsn/erlang_flow_20261224/cell.py` (blob `9555bd0babd982f1d894c2437f3e5f63d753bcc0`) and `continuous.py` (blob `fceee125d239b35616499cd8426c688385523828`). This specialization removes same-layer previous-boundary feedback from channel rates, enabling its exact affine map and associative scan. We preserve that restriction.

## Materialized architecture

Input is `[batch,time,32]`; seven heads each emit four raw Float32 coordinates. Every layer contains `drive`, `time`, `gate`, `out`, each a dense square matrix plus bias. There are no learned normalization parameters or unused reserves. Scalar count is `4*L*D*(D+1)+61*D+28`; tensor count is `8*L+16`.

| Profile | Layers | Width | Tensors | Parameter scalars | F32 payload bytes | Ideal hidden bound |
|---|---:|---:|---:|---:|---:|---:|
| 0.1B | 24 | 1024 | 208 | 100824092 | 403296368 | 6.244731788 |
| 0.5B | 30 | 2048 | 256 | 503687196 | 2014748784 | 6.586370253 |
| 1B | 38 | 2560 | 320 | 996692508 | 3986770032 | 6.826469571 |

Payload excludes headers, manifest and evaluation artifacts. Actual nonzero counts and stored bytes are measured by the writer. Natural analytic zeros remain zero. All names and shapes match the original manifest and module.

## Analytic weights

Use the orthonormal synthesis basis `C[j,0]=1/sqrt(D)` and `C[j,k]=sqrt(2/D)*cos(pi*(j+0.5)*k/D)` for `k>0`. Compute in Float64, set exact cosine zeros explicitly, then cast each slice to little-endian Float32. Platform math libraries may differ in last bits; actual artifact hashes identify each build.

Input projection is `sqrt(D)/8*C[:,:32]`, with zero bias. For zero-based layer `l`:

| Site | Matrix entry |
|---|---|
| drive | `0.25*C[(row+17*l+1)%D,(col+31*l+3)%D]` |
| time | `0.125*C[(row+29*l+5)%D,(D-1-col+11*l)%D]` |
| gate | `0.125*C[(row+37*l+7)%D,(col+23*l+9)%D]` |
| out | `0.001*C[col,row]` |

Drive bias is `0.25*sin(2*pi*(j+0.5+13*l)/D)`; gate bias is `-2+0.5*cos(2*pi*(j+17*l)/D)`; output bias is zero. Time biases are logits for log-spaced bias-only durations in `(0.075,0.9)`, cyclically shifted by `37*l`. Actual duration includes the input-dependent time matrix and is bounded to `(0.05,1)` by the original sigmoid. Units are model time, not seconds.

All matrices are correlated analytic transforms of a shared basis. Real stored scalar counts are not counts of independently learned facts or trained knowledge.

## Typed numerical heads

Input domain is `[-1,1]^32`. Family slices are PERC 0–3, MEM 4–7, PRED 8–11, CTRL 12–15, VERIFY 16–19, ACT 20–23 and LEARN 24–27. Coordinates 28–31 are shared. They are caller-supplied normalized coordinates, not inferred language semantics. For the family starting at `s`, define:

| Probe | Formula |
|---|---|
| 0 | `0.75*x[s]+0.25*x[28]` |
| 1 | `0.5*x[s+1]-0.5*x[s+2]` |
| 2 | `0.5*x[s+2]+0.25*x[29]+0.25*x[30]` |
| 3 | `0.5*x[s+3]+0.5*x[31]` |

Let `A` be this 4×32 matrix, `U=C[:,:32]` and `P=sqrt(D)/8*U`. The head is `W=(8/sqrt(D))*A*U.T` with zero bias. Thus `W*P=A` in exact arithmetic. The recurrent stem adds a bounded history-dependent perturbation to these coordinate probes. Units are dimensionless. Names such as PRED, VERIFY and ACT do not establish calibrated prediction, verification or executable action semantics. Actual RSI adapters require a separate task schema, validation set and decision policy.

## Bounds and assumptions

Each coordinate retains `(b,a)`, where `a` is ready state. The upstream channels Call, Put and Hit are clipped to `[0,1]`. On a frozen-input interval the retained continuous equations are:

```text
da/dt = 0.5 - (0.5 + Hit)*a
db/dt = 0.75*((3*Call + 9*Put + 4*a*Hit)/16 - b)
```

At `a=0` its derivative is positive; at `a=1` it is nonpositive. With `a` in `[0,1]`, the forcing of `b` lies in `[0,1]`. Both state derivatives therefore point inward on the box boundaries. The exact flow preserves `[0,1]^2`. The original model evaluates the triangular affine solution and composes it sequentially or via an associative scan. Its near-equal-rate branch uses a short stable analytic series; Float32 roundoff still requires numerical qualification.

Physical boundary is `6*(b-0.375)`, hence in `[-2.25,3.75]`. Sigmoid gating gives `abs(mix)<=3.75`. This does not require a bound on RMS-normalized coordinates.

Every input projection entry has magnitude at most `sqrt(2)/8`, so `max(abs(P*x))<=sqrt(32)`. Each row of `C.T` has L2 norm one, giving L1 norm at most `sqrt(D)`. With residual scale `1/sqrt(L)`, each layer contributes at most `0.00375*sqrt(D/L)` in maximum norm. Consequently:

```text
max(abs(final_hidden)) <= sqrt(32) + 0.00375*sqrt(L*D) < 8
```

This holds in ideal real arithmetic for the input box, all admitted initial states and every finite sequence length. Metadata also records a bound using actual assigned Float32 matrix row norms. The independent qualifier recomputes those norms from loaded weights. Neither bound silently includes arbitrary floating-point accumulation error; execution qualification records measured discrepancies and tolerances.

For each head row, orthonormality gives `abs(output-probe)<=0.03*sqrt(L)*L2_norm(A_row)`, at most `0.03*sqrt(L)*sqrt(0.625)`. This bounds departure from a programmed numeric probe, not prediction error on an external task.

## Relationship to the native HIA phase

These are separate model profiles with separate evidence:

| Property | Direct event stem here | Native HIA moving phase |
|---|---|---|
| State | two renewal states `(b,ready)` per coordinate | physical `(x,v,b)` |
| Channels | pinned Erlang Call/Put/Hit formulas | real fixed-upper Call/reset-corrected Risk table |
| Step | input-conditioned affine renewal solution | moving-boundary implicit solve plus recovery |
| Execution | frozen Torch model, Float32/Float64 | bounded native fixed-Q24 Core kernel |
| Matrix body | four dense matrices per layer | no three-scale dense matrix body |
| Evidence | this directory and full-scale receipts | `../hia_phase/` |

The native phase's 1792-step trajectory comparison does not validate the event stem. Event-stem GPU forwards do not validate native HIA execution of its body. A complete HIA implementation of this event stem remains separate work. Neither profile activates a global HIA slot.

## Serialization, admission and tests

From repository root:

```bash
python -m tools.hcsn.direct_stem_20261227.program --preset 0.1B --output /absolute/new/checkpoint --chunk-mib 8
```

Use `0.5B` or `1B` for other layouts. Destination must be absent. The artifact V2 writer stores physical NPY Float32 chunks, independently checks counts and hashes, and atomically commits a new directory. The artifact contains every tensor, not just a seed or a deferred recipe.

Frozen compiler SHA-256: `3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562`.

Frozen consumer SHA-256: `a8cc904e3520a1fffb47b15395ff68b2b6f5d1c5a0456cd61110fe530455a0db`.

Loading verifies every byte, exact metadata keys, source and compiler identity, config, typed contract, analytic declarations, parameter names, shapes, categories, assignment tags and counts. Meta construction allocates no actual weight values; CPU `to_empty` storage is completely overwritten before returning a model. The report records source identities, Torch version, complete assignment count, CPU device, unchanged CPU RNG, disabled parameter gradients and zero forwards.

Metadata is not an authenticated history of execution. A separate process receipt supports observed CPU-only construction. The loader does not independently regenerate every formula. The independent qualifier adds actual matrix-bound, numerical and behavioral checks.

`CONSTRUCTION_QUALIFICATION.json` records three passing local tests: DCT orthogonality through width 96 (maximum error `1.0880185641326534e-14`), assigned Float32 head/input inverse relation (maximum error `3.105840717942954e-08`), all 32 smoke tensors identical across chunk partitions, unchanged NumPy RNG, actual physical checkpoint roundtrip and independent matrix-row bound. The smoke artifact has 37212 parameter scalars, 36992 nonzeros, zero buffers and 66 deliberately small chunks. This is construction evidence, not full-scale or semantic evaluation.

Full-scale receipts and independent functional qualification are separate. They cover actual module counts, dense-site execution, state bounds, sequential/parallel/streamed agreement, causal-history sensitivity, protected head editing, cold reload, rollback and read-only GPU execution where available. Numerical success still leaves semantic generalization, real RSI port calibration and full HIA-body execution open.
