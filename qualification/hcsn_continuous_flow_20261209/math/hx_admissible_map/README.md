# HX sufficient-domain map

This is a mathematical implementation and finite numerical qualification of
a smooth sufficient family. It produces P, alpha, the full HX smooth-fit
boundary b and per-bond recovery R. It provides the complete Jacobian/JVP for
**C, zeta and z_alpha at fixed physical shape and epsilon**.

It does not implement a full physical-parameter Jacobian, train a neuron or
network, establish every floating-point input as valid, or relabel the seven historical
financial cases. It uses neither autodiff nor finite differences for the
candidate derivative. Independent high-precision contour derivatives are
used only for qualification.

The map evaluates its positive numerator as a composed expression. The fixed
qualification separately records what happens if P and alpha are stored in
float64 and then reinserted into the original financial formula. These two
numerical contracts can differ when numerator cancellation amplifies rounding.
The integration diagnostic is reported even if every main map gate passes.

Read `PROTOCOL.md` and `ROSTER.json` before execution. The candidate uses the
existing math sibling `../hx_exact_reference.py`, whose exact hash is pinned.
All added source paths are relative. The planned public location is
`math/hx_admissible_map/`.

After the independent review and source-manifest freeze, the qualification
entry is:

```sh
python hx_admissible_map/qualify.py --output hx_admissible_map/result.json
```

Outputs are create-only; every original failure is retained. No numerical
qualification result is claimed by this README before that command runs.
