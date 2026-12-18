# HX sufficient-domain map v2 with numerical margins

This package defines a new sufficient parameter family by adding
chi=sqrt(1+n_C^2)/1024 to both positive numerator coefficients and multiplying
alpha by 1023/1024. It supplies P, alpha, b, R and their full three-coordinate
Jacobian/JVP at fixed physical shape and smoothing epsilon.

The preserved v1 composed map passed its finite gates but had a 7.91% worst
error when its separate float64 P was reinserted into the original financial
formula. V2 changes the family to bound that sensitivity. It does not reproduce
the identical v1 financial parameters losslessly.

Read `THEORY.md`, `PROTOCOL.md` and `ROSTER.json`. After independent source
review and manifest freeze, run:

```sh
python hx_admissible_map_v2/qualify.py --output hx_admissible_map_v2/result_v2.json
```

The sibling `../hx_exact_reference.py` is hash-pinned. Candidate derivatives
are explicit algebra; the independent 80-digit contour oracle is used only
for qualification. No remote resource, model fitting or network benchmark is
part of this package. All outputs are create-only. No numerical result is
claimed by this README before the frozen run occurs.
