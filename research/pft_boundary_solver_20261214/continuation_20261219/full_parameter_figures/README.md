# Registered six-arm full-parameter figure

`make_figure.py` renders only the original completed result with SHA256
`ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d`
(1,338,443 bytes). It verifies all six arm identities, recorded restoration,
raw vector norms and the residual decomposition before producing PNG, SVG,
plot data, a detailed Chinese caption and a hash manifest.

The figure uses **observed forward remainder**. The parent output was evaluated
with a gradient graph; candidate outputs used inference mode. No same-parent,
same-row inference zero-step baseline was logged in this result. The plot does
not infer or subtract that unobserved baseline, and does not label the remainder
as pure Taylor curvature. Any later precision diagnostic remains separate.

Rebuild in an environment with NumPy and Matplotlib, choosing a new output
directory (existing directories are rejected):

```sh
python -B make_figure.py \
  --result /absolute/path/to/FULL_PARAMETER_INVERSE_RESULT.json \
  --out /absolute/path/to/a-new-figure-directory
```

Rendering is local and does not load the model, private calibration inputs or
old final data. Matplotlib caches use `/tmp`. Model-wide optimum, historical
weight recovery, BP training speedup, fresh holdout and generalization claims
are outside the scope of this six-arm experiment. Recorded arm timing excludes
the shared Jacobian and is a single observation in the original fixed order.

The exact raw input is stored in the repository as
`../evidence/FULL_PARAMETER_INVERSE_RESULT.json.gz`. Decompress this archive to
a new local file before invoking the script; the renderer independently checks
the uncompressed size and SHA256 above.
