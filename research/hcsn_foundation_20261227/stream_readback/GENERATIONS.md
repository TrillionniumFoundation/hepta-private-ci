# Retain a CPU event consumer across a head update

Run the two local tests from a checkout with Python 3.11+, CPU PyTorch and NumPy.

```sh
export PYTHONPATH="$PWD"
python3 -B research/hcsn_foundation_20261227/stream_readback/test_event_generations.py -v
```

Use a private local filesystem supported by SQLite, external approval for both
versions and one stable verified CPU body. Pass the upstream loader result,
parent digest, complete edit directory and externally retained edit-manifest
digest to `variants`. Assignment targets copies of the heads. The input
projection and blocks are shared read-only and must never change device,
precision, parameters, mode or configuration. Retain both files and model
variants throughout all sessions. This procedure cannot replace a body, change
the input contract, migrate arbitrary state or authorize an editor.

A fresh register starts at generation zero. Each retained request reads one
committed selection using an independently expected generation and version.
Keep its state private to that request. One writer transaction checks the
current pair and appends the other version. Rollback appends a new generation
pointing at the original base. The same version can occur at multiple
generations. Never overwrite a generation or reuse its number. Each retained
reader holds its original model even after the next writer commits. There is
no forced termination of existing readers and no retirement of old files.
Reopening requires independently verified files, both versions and an expected
selection. The database is neither the model store nor an authorization source.

The fixture blocks one reader after event three, switches, finishes a new
request, then releases the older reader. It repeats this pattern on rollback.
An independent contention case submits eight writer attempts against the same
generation and expects a single append. Tests concern local model selection.
Power loss, inter-host replication, genuine model improvement, secure revocation
and simultaneous serving by multiple organizations remain outside this scope.
