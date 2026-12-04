# Replaying the evidence

## Complete read-only arithmetic replay

Run `python verify_bundle.py /absolute/bundle/root`. Only Python's standard
library is needed. This checks the archive manifest, all 117 original source
members in each source archive, the three original-checksummed dependency
archives, the failed v1 preparation, the successful durable v2 execution, and
the exact 534-word/ten-digest readback. The latter runs from byte-identical
frozen inputs in a temporary directory so the archived report is never replaced.

The verifier deliberately does not assert full CI, actual market data,
authenticated external outcomes, a live model pointer operation, or a new
stochastic native interface.

## Native rebuild

The successful original ROG directory remains
`/home/qian-qi/work/wsp-ndu-path-qualification-20261204-v2`.
Its driver binary is retained under `target/debug/wsp-ndu-path-driver`; source,
compiler, lock and binary digests are in NATIVE_EXECUTION.json. Do not rerun the
exclusive-marker runner in that evidence directory.

For a separate replay, make a fresh copy of the successor sources and generated
workspace manifests. Extract ORIGINAL_SOURCE.zip using materialize_sources.py;
it validates archive and every member against the sealed plan/manifest. The
three official crate archives are retained under vendor/archives. Extract their
regular members under vendor only after checking the original plan checksums
and the complete DEPENDENCY_RECEIPT.json member hashes. Preserve the archived
workspace/Cargo.lock and build with Rust 1.95.0:

```bash
cargo +1.95.0 build --manifest-path /absolute/fresh-copy/workspace/Cargo.toml \
  --offline --locked --jobs 1 -p wsp-ndu-path-driver
/absolute/fresh-copy/workspace/target/debug/wsp-ndu-path-driver \
  /absolute/fresh-copy/fixtures.json
```

Run the resulting driver once with the byte-identical fixtures.json. It emits
all raw values, projection counts and receipt digests. The frozen verify.py
shows the independent complete arithmetic and digest reconstruction. A replay
must record its own compiler/binary/execution identity; never overwrite or reuse
the historical receipt as if it described a new run.

The isolated manifests retain direct original dependency versions/features
but omit dev-only dependencies and unrelated production workspace members.
The original complete crate files and original workspace Cargo manifest/lock
remain available for review in the source archive. Whole-workspace tests and
production CI are outside this qualification.

## Timing and dependency failure

Do not delete native_attempt_v1 from a reproduced report. It is the actual
pre-compilation failure that motivated the narrowly documented successor.
Offline cache contents can differ on another host, so reproducing that failure
is not a required semantic test. V2 fetched only the three fixed original
official archives into its own directory and left the global Cargo cache
unchanged. All other transitive versions used in the observed successful build
are recorded in the retained resolved lock.
