# Execute the frozen native64 boundary

This runner stage is stacked on the compiler and input freeze in #7726. It adds 415 Python lines and a scoped Actions job; the preceding compiler / input commit remains independently reviewable.

The workflow checks out the exact original Rust subject at `3d33174a7d2d50c80b666f86000c10c3aec736f3`, the already-qualified Rust caller at `115d42f85b4a8f9d5ad4312446ebf2c6fe18e2dd`, and the external HIA compiler at `f33d8da316de8fdf27b504371f1a5310997ff548`. The caller passes actual artifact bytes through the native canonical codec and evaluates actual SharedEncoderOwner / CellHead code. Its Rust source is reused byte-for-byte; no model algorithm or runtime default is changed.

Run from a fresh checkout containing this stage:

```sh
python3 qualification/hia-native64-batch-20261130/run_native64.py \
  --subject /path/to/exact-3d33174a-checkout \
  --reference /path/to/exact-115d42f8-checkout \
  --output /new/output/directory
```

The source checkout must contain the original workspace and required Rust / just / nextest tools. The output path must be new. The disposable native runner has a three-second deadline and 256 MiB address-space limit for each invocation. The workflow has a 35-minute cap. Nothing is loaded into a live runtime slot.

## Fail-closed observations

Both scalar and generic-buffer inputs pass the same frozen head / encoder / generation / layout admission before native invocation. Generic buffers are built only from the canonical artifact's exact weight and bias arrays and frozen inputs. Each batch retains the artifact, head, generation, encoder, layout, Core, ELF, argument snapshots and feature digests. The generic numeric kernel itself does not authenticate these identities; that binding is performed by the pinned research ingress.

All native raw receipts are saved before comparing them. Positive calls require exact case counts, every value / expected byte hash, unchanged read-only inputs, actual post-exit captured bytes, and confirmed termination. Repeated-call mismatch detection checks every iteration. The negative uncertainty case additionally requires that the earlier 11 outputs really were written and equal Rust before the final output traps; those partial bytes never count as a successful batch.

The frozen eight negative cases and four ingress refusals are preserved. Any refusal, timeout, mismatched count, missing output, source change or format difference leaves a failure record. The original crate tests run only after numerical execution; formatting is last and no tests follow it.

## Cost interpretation

There are 128 distinct complete Rust-head observations on the selected 64 inputs and two heads. Batches deliberately reuse prefixes, so they are not independent data. Native first-pass scalar calls total 2,520; measured scalar repeats total 12,600. The generic path makes eight first-pass calls and 40 measured repeated calls. It checks 2,520 scalar output positions in each last-observation snapshot phase and computes 12,600 positions across the measured repeated phase; the protocol's `buffer_output_values_each_phase` denotes unique observed snapshot positions.

Admission and preparation costs are recorded once per head or batch and referenced by observation context; they must not be added repeatedly. HIA FFI timings omit process startup, allocation, snapshot resets and hashing; the separate child / outer wall records include the boundary. Rust full-owner timings have a different scope. All builds, links, source setup, logs, inputs, output bytes, refusal receipts, manifests and repository gates remain available in the original artifact.

At publication of this runner, execution is pending. A syntax check is not a numerical pass. Results must cite their exact later workflow source / run, and the earlier 3D 244-test receipts are not reused as this run's validation. There is no accuracy evaluation, training, statistical speedup or whole-model claim.
