# Reproduce the two native norm operators

The actual execution used the six frozen source files identified by
`SOURCE_FREEZE_V1.json`. It produced two new HIA-compiled ELF objects and shared
libraries, then invoked the libraries from `check.py`. Python integers and
Fractions were independent comparators. There was no replacement native
implementation, new training, confirmation-data access or Rust/product gate.

`RESULT_V1.jsonl` is the compact publication record. Complete `BUILD_RESULT.json`,
`CHECK_RESULT.json`, compiler receipts, original stdout/stderr, exact new
objects/libraries, prior MEM libraries, and the actual B3 compiler image are in
`Hepta_HIA_MEM_Norm_Qualification_Evidence_20261219.tar.xz`. Its nested
`NATIVE_PAYLOAD_V1.tar.xz` has a full member size/SHA manifest. Check both archive
and member identities before use. The machine code targets Linux x86_64 GNU.

## Commands

Use a clean full checkout of `TrillionniumFoundation/Hepta` at
`ef784f65c50bcc3c72ffffbb715caadcf0f96b44`, plus the retained native payload.
The compiler image must have the fixed SHA in the plan. No compiler build or
83-module rebuild is required. Replace the first three paths below:

```sh
hepta_norm_source=/absolute/path/to/this/directory
hepta_norm_compiler=/absolute/path/to/Hepta-ef784
hepta_norm_payload=/absolute/path/to/extracted/native-payload
hepta_norm_run=$(mktemp -d)
python3 -B "$hepta_norm_source/build.py" \
  --compiler-root "$hepta_norm_compiler" \
  --compiler-image "$hepta_norm_payload/prior-toolchain/B3.image.bin" \
  --freeze "$hepta_norm_source/SOURCE_FREEZE_V1.json" \
  --output "$hepta_norm_run/build"
python3 -B "$hepta_norm_source/check.py" \
  --build "$hepta_norm_run/build" \
  --memory-libraries "$hepta_norm_payload/prior-memory" \
  --freeze "$hepta_norm_source/SOURCE_FREEZE_V1.json" \
  --output "$hepta_norm_run/check"
```

Output directories must be new and outside the frozen source/compiler trees.
The existing compiler child retains its 256 MiB address-space, 8 MiB stack,
10 CPU-second and 20 wall-second invocation limits. The checker sets 512 MiB
address-space and 30 CPU-second limits. The recorded operator jobs additionally
requested a single-CPU quota, 512 MiB memory maximum, nice 10 and 90-second
outer timeout. Reproduction should respect its host's existing resource owners.
Exact linked-library hashes describe GNU ld 2.46 on this recorded host; another
linker version may lay out a shared library differently. Paths/times in new
receipts will differ and are not evidence of rerunning the original job.

## Scope and retained failures

The first actual build and first arithmetic run passed. An earlier upload-only
shell task remains unknown; it contained no build command and was not replayed.
The successful transfer used a different directory, create-only file writes,
and complete byte/SHA readback. A relative executable name was rejected before
launch and corrected to an absolute path. SSH failures and incomplete archive
reads are retained as transport history, not renamed to zero cost or success.
Only the selected artifact's owner can establish immutable same-artifact
custody. The phase packet and its range check do not establish that fact.
Integrating these bounds into a production gate and selecting the gate's actual
loss/reference remain separate work; arithmetic qualification is not learning
benefit, native-to-floating checkpoint equivalence, or RSI evidence.
