# Native equity and aggregate-debt contact

This implements the repository's [existing dual-contact contract](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1936e7e39c4f7ad82e2cb064086b5a04b290747d/experiments/hcsn_rollover_flow/theory/DERIVATION.md) as a bounded Linux FP64 process with forward-mode derivatives. The financial starting point is [He–Xiong (2012)](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf). Aggregate-debt contact is an additional modeling condition; it determines the recovery rate along with the boundary.

Input rows have nine coordinates: `r, delta, tax, coupon, principal, sigma, liquidity, maturity, x`. Here `x=log(V/B)` and `liquidity=xi*k`. Output rows contain `[B, alpha, A, R]` and a `4x9` Jacobian at fixed `x`, with `A=E/B` and `R=1-M/M_infinity`. Recovery `alpha` is endogenous. The existing R22 interface and its physical domain are unchanged.

| Coordinate | Admitted interval |
|---|---:|
| r | [0.0795, 0.0805] |
| delta | [0.0198, 0.0202] |
| tax | [0.268, 0.272] |
| coupon | [6.36, 6.42] |
| principal | [61.5, 61.86] |
| sigma | [0.228, 0.232] |
| liquidity | [0.0345, 0.0355] |
| maturity | [0.995, 1.005] |
| x | [-0.1, 0.3] |

## Matching and numerical method

Write `s=alpha*B`, `q=r+liquidity`, `p=P/m`, `w=C/(m*q)`, `D=exp(-q*m)*(p-w)`, and `S=C+p-w-D`. The aggregate equation is `(q-L)M=S+D*F+(w-s/m)*G`, with `M_infinity=S/q`. The implementation first solves the linear aggregate contact equation for `s`, then the equity contact equation for `B`, and sets `alpha=s/B`. Every derivative includes these dependencies.

For `x<=0`, `E=0` and `M=s*exp(x)`. On the positive side, the two ODE solutions have initial data `E(0)=E_x(0)=0`, `M(0)=M_x(0)=s`. Consequently both normalized channels and their first derivatives match across zero. Their second derivatives generally do not match. At the reference point, `B=57.825647061334`, `alpha=0.9396171355663526`, and `R_x(0)=-0.8857619966383501`, so the risk channel retains a nonzero boundary gradient.

The native evaluator uses **16-point Gauss–Legendre quadrature** for removable divided differences and local Green integrals, with `expm1` for small exponential differences. This is numerical evaluation of the mathematical kernels; floating-point rounding and quadrature error remain. It does not execute an ODE time step or use finite differences for its Jacobian. The shared forward-mode number type is imported from R22.

Each input must satisfy strict, scale-aware checks on `B>s>0`, `min(p,w)>s/m`, positive normalization, and both stopping-region inequalities from the existing contact contract. Inputs outside this domain fail before any batch output. A corner sweep supports this local profile but does not prove inequalities or accuracy uniformly at every point in the box.

## Reproduce

```sh
rustc --edition=2024 -O tools/hcsn/native_contact_20261213/main.rs -o /tmp/hcsn-contact
python tools/hcsn/native_contact_20261213/verify.py --binary /tmp/hcsn-contact --output /tmp/hcsn-contact-check.json
```

The verifier compares all 256 physical-box corners and signed margins with a 65-digit closed resolvent, checks all nine derivative directions at selected points, and cross-checks equity by a separate ODE Green integral and aggregate debt by integrating individual bond maturities. It also verifies two-sided gradient convergence at zero and rejects out-of-domain input. Receipts record measured errors, exact source/binary hashes and the tested domain. The qualified object is this local scalar operator; whole-oscillator trajectories, GPU/HIA execution, multimodal accuracy and speed advantages require their own evidence.

## First-order autograd

`torch_bridge.contact_values` exposes the same nine-coordinate contract to CPU float64 PyTorch. `asset_values` instead takes eight physical parameters and positive assets, differentiating `x=log(V/B)` through endogenous B. It includes the `-f_x*B_theta/B` term required at fixed assets, plus the native dependencies of endogenous alpha and both normalized channels. Batches broadcast and the process transport uses bounded chunks. Requests for derivative graphs (`create_graph=True`) are explicitly rejected; this is not a Hessian implementation.

```sh
python tools/hcsn/native_contact_20261213/verify_torch_bridge.py --binary /tmp/hcsn-contact --output /tmp/hcsn-contact-autograd.json
```

The check covers both regions and zero, fixed-asset gradients, strict dtype handling, and a four-parameter synthetic fit initialized with every margin equal to zero. Risk provides the initial upstream gradient; the tanh coordinate keeps training inside the registered domain. Its loss reduction establishes integration, not generalization or a training-speed advantage. Numerical qualification receipts precede the repository's mechanical `just fmt`; `research/hcsn_free_boundary_20261213/contact_format_identity.json` preserves exact pre/post-format source hashes and diffs without rewriting the original results.

## Batched tensor implementation

`tensor_kernel.contact_values` and `tensor_kernel.asset_values` implement the same bounded contract using ordinary PyTorch tensor operations. Pricing, endogenous B/alpha, normalization, and differentiation stay on the input device; there is no subprocess bridge, NumPy conversion, or substituted gradient. Shared physical parameters are evaluated once before broadcasting assets. The numerical method remains 16-point quadrature.

The executed qualification is **CPU float64 only**. The code accepts CUDA float64 tensors, but CUDA execution has not been qualified; data-dependent guards synchronize device status. FP32 is rejected. The pure tensor graph supports differentiation within smooth regions, but the mathematical channels are only C1 at zero, so a branch-computed Hessian there is not a two-sided second derivative. No GPU, compilation, throughput, or network-quality advantage is claimed.

```sh
python tools/hcsn/native_contact_20261213/verify_tensor.py --binary /tmp/hcsn-contact --output /tmp/hcsn-contact-tensor.json
```

The recorded CPU check compares 776 value rows and 27,936 Jacobian entries against the qualified native implementation, checks shared parameter/asset broadcasting against the explicit fixed-asset chain rule, and includes `V=B` in gradcheck. At this C1 boundary, central differences of equity with respect to a boundary-moving parameter have first-order truncation error. The verifier records its independently derived coefficient and three-step convergence before using a smaller finite-difference step; it does not omit the boundary or relax tolerances. The four-parameter native-target fit again starts with all margins at zero. See `research/hcsn_free_boundary_20261213/contact_tensor_verification.json` for exact source identities and results.
