# Native-return readback: bounded prefix and final path identity

This is a later defensive change to NativeReturnPrefix._verify. It was not used
in the fixed-N scale experiment sealed at df59c26e39bee16b12d2e9fc351a082228ffc18e.
That experiment retains its original runtime source, all journals and all results.

The original runtime SHA256 is
48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf.
Before changing that source, two real-file regressions were executed against it.
The original implementation followed a correctly linked, continually extended
file until the finite test harness stopped at read 9. It also accepted a path
replacement performed after opening the reader when the replacement contained
identical bytes. The actual original unittest exit code was 1, with two failures;
the surrounding receipt job succeeded only after verifying those expected
baseline failures and retaining their original files.

The repair freezes the acknowledged record and byte budgets before readback.
Every nonempty read is rejected immediately if it exceeds either frozen budget
or the fixed maximum. Readback can consume at most the acknowledged number of
records plus one bounded read that discovers excess data. This is a bound on
work and bytes; it does not promise a wall-clock bound on operating-system I/O.

The reader also verifies that the final filesystem path still names the same
single-link inode, size and modification time that it verified through the open
descriptor. An identical-content replacement is therefore refused. Existing
request/outcome ordering, canonical byte checks, checksum verification, poison
semantics, and explicit caller-owned descriptor release remain unchanged.

The tests use real writes, truncation and replacement on the same filesystem.
They include normal completion, a retained reference exception, continuous
growth, an oversized read, truncation, and replacement before and after opening.
Controlled read hooks provide deterministic scheduling and finite harness
bounds. They do not replace the filesystem with fabricated byte responses.
Every callback in these regression tests is labeled as a reference fixture;
these tests invoke no native ELF.

With an existing source checkout, preserve fresh fixtures by setting a new path:

    HEPTA_NATIVE_READBACK_EVIDENCE=NEW_PATH python3 -m unittest \
      tools.hcsn.direct_stem_20261227.hia_renewal.test_native_readback_bounds -v

## Separate post-repair Linux check

After source review, the same seven file regressions will run in a fresh Linux
directory. A separately labeled interoperability smoke will then use the
unchanged renewal ELF for one two-state update from (3Q/8, 5Q/8), with coefficients
from the existing prepare(0.01, 0.0) and quantize path. Both scalar results must
match exact_integer_step, with two complete native requests and returns and no
pending request. New source hashes, outputs, costs and process receipts are
required. This does not rerun or relabel the prior scale experiment, generate
a new native kernel, edit weights, or establish distributed/concurrent writers.
