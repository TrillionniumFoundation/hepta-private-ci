# Joint Gaussian validation evidence

`run_v1/` contains the original completed validation. Its source identity records
refer to the byte-for-byte archived entry point:

`frozen_source/validate.py`

That file has SHA-256
`04d994e41b4ef2587adb9fefe7187c54c3c74f3d59bb6a07812afe8c1909525e`,
matching the `validate.py` entry in both `run_v1/started.json` and
`run_v1/summary.json`. It retains the original execution host's absolute module
path and fixed output location for provenance; use the portable entry point for
new runs.
Do not edit or format the archived file: its exact bytes are part of the evidence.

The frozen protocol is `protocol.json`, with SHA-256
`ccbf153b6977e3fd0ed3c3c199bc30316ed73d5c063092dfa6646ef63698ef88`.
The original case files, summary, protocol and source identity records have not
been rewritten to refer to the newer entry point.

## Portable entry point

The current `validate.py` derives the module directory from its own file location
and requires an explicit fresh output directory. An existing output path raises
`FileExistsError`, including the archived `run_v1` directory. For example, from
the repository root:

```bash
python research/hcsn_moving_boundary_20261218/joint_gaussian_validation/validate.py \
  --output /tmp/hcsn-joint-validation-new
```

The command needs NumPy and SciPy. `run_v1/summary.json` records the versions used
for the original execution. Every new run records its current source hashes and
environment in its own output directory.

Only module/output path selection and argument parsing changed in the portable
entry point; the numerical calculation, random streams, sampling, confidence
intervals, protocol, and acceptance checks remain the same. Formatting also
changed. Static AST comparison verifies that the statistical function and the
experiment body after output setup are unchanged.

This portability edit was checked by compilation and static comparison only.
No Monte Carlo experiment or test suite was rerun as part of the edit. The
portable file therefore has its own source hash and must not be described as the
exact entry-point bytes that produced `run_v1`.
