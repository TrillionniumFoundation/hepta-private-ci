# Frozen CPU portability comparison

Request: ce99-theta-retention-portability-20261229-v1.
Profile: public-ml-600s-work1g-art32m-v1. CPU, timeout600 seconds, maximum
artifact33,554,432 bytes. Recover with the same request identity; release
only this run's runtime after complete collection.

Execute the unchanged revision4 baseline, six new unit tests, and revision5
full scalar qualifier in two environments:

1. Existing runtime NumPy/SciPy, recording actual versions and BLAS details.
2. NumPy2.2.6/SciPy1.15.3 installed into the task's private directory, matching
   failing CI library versions. Fresh subprocesses use PYTHONPATH; do not
   modify global packages or another task's environment.

Embedded source hashes are verified before execution. FROZEN_SOURCE.json
binds memory.py, both qualifiers, tests, derivation and this protocol.
memory.py must retain SHA-256
e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b.

Baseline exit0 or1 is preserved verbatim, including original rounding
predicates. Its result is not selected or rewritten. Every candidate run
must pass all45 checks and all6 unit tests. Missing environment, install,
test or result is an explicit failure; create the complete artifact on
failure too. No random candidate/seed selection, new holdout, model download,
training run, changed production threshold or workflow change is allowed.

Retain source, result JSON, stdout/stderr, install logs, environment and BLAS
configuration. Include install/qualification wall time. No speed claim.
