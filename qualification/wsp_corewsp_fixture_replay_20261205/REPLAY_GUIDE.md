# Readback and replay materials

## Offline byte and retained-result verification

Run `python verify_archive.py` from this directory with a standard Python
interpreter. It imports no scientific package or producer program. It checks
the publication manifest, decompresses each frozen original in memory, verifies
every raw identity, checks the complete call journal and bindings, and compares
saved checkpoint values. The retained exact AUC counts are checked for internal
consistency. The external feature, label and fold files are not reconstructed
or synthesized by this command.

`python reconstruct_artifacts.py --output /an/empty/destination` restores the
125 original files at their recorded relative paths. The destination must not
exist; partial restoration is preserved on failure. Frozen scientific outputs
are not overwritten. This is a restoration operation with zero model calls.

## External official data

The small official release asset is:

https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/releases/download/v1.0.0/test-fixtures-v1.tar.gz

It is exactly 102,006 bytes with SHA256
`2517f7035e06ee6b42f914e48fb37c38ccfe469e51699c1bd7f47e5ead531e2a`.
The final replay plan and original collection manifest give all 12 member
names, sizes and SHA256 identities: three development feature tables, their
labels, folds and metadata. They contain 149,812 expanded bytes. The 353 MB
full-paper archive was not downloaded. No original table rows are stored in
this Git qualification directory.

## Actual dependency

The isolated Arrow wheel used by the observed Python 3.14 environment was:

https://files.pythonhosted.org/packages/f3/57/755a1b54d37c2a9e2c283d8bc648a50aa4ce57f977ce6a4b1d65eba29f51/pyarrow-26.0.1-cp314-cp314-manylinux_2_28_x86_64.whl

It is 55,063,542 bytes with SHA256
`7ae48ab53610b85e004b03bccff593fbdf22186d0ab48ed42c90797915dac814`.
The retained manifest identifies all 752 expanded members and their hashes.
The original failed prefix has its own retained identity. These binaries are
external; the Git bundle is not a standalone replacement for the environment.

## Author execution interface

The unchanged author source and fixture programs are restored under `author/`.
For an independently prepared working directory, the author's existing entry
point is:

```python
from corewsp.rounds import evaluate
result = evaluate(program_path, task_dir, full=True)
```

The fixed programs, original network NPZ files and summaries are all restored.
The author fixture test documents its portable tolerance and exact dependency
condition. Review the retained `REPLAY_PROTOCOL.md`, `REPLAY_PLAN.json`,
`replay.py` and `verify_replay.py` before executing anything. The replay harness
expects create-only output directories and all pinned inputs, including the
original public asset and dependency manifest. The retained output directories
already exist after restoration and are evidence, not scratch output to reuse.

A new reproduction must use a fresh working scope, keep its new receipts and
report any environment differences. Do not erase the captured outputs or
rewrite the original sealed plan to make a new run look like this execution.
The 406-check independent scientific audit requires the original label and fold
files as well as saved scores; the offline publication verifier intentionally
does not make that unavailable-input claim.

## License

The captured author source is MIT licensed. The exact original license is
provided in `AUTHOR_LICENSE.txt` and among the restored originals. Data and
dependency distribution remain through their original official providers.
