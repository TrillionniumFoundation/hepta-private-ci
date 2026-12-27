# Seven-original build v3 lossless transport

This is a new standalone transport source, not an exact textual child of the earlier
gzip producers. No parent byte delta is asserted after the V8 cache replacement.
The fixed original H remains exit 1. This source has not been executed or Python-parsed.

## Inputs and output

Only the seven paths in INPUTS.json are read as original payloads: six members of
the original MANIFEST and that MANIFEST itself, 9,173,222 bytes total. Full pins and
all nine stat fields are checked before/opened/after each whole read. The manifest
is independently joined to the six pinned entries. Root/parent directory fds stay
open and each parent-name link is joined to its held fd before final acceptance.
Source files must remain regular, nlink 1 and exactly the frozen identities.

The independent output is ROOT/build_run_v3_transport_v1. It is create-only; existing
output causes failure. Original build directories and target/cache are never written.
The normal four outputs are ORIGINAL_OUTPUTS.json.gz, MAPPING.json, RESULT.json,
MANIFEST.json. The manifest lists the first three, not itself. A failed write is
preserved; FAILURE.json is attempted only as an additional create-only failure record.

The single gzip expands to a JSON container with all seven original files in base64.
Nested names and stderr warning bytes are retained. Metadata sidecars use decimal
strings; original JSON, including nanosecond integers, is kept as unmodified bytes.
No tar extraction, source import, Owner call, child process or scientific work occurs.

## Bounds and close semantics

H 120 seconds, work 90, finalization 110, 256 MiB memory, CPU 100%, nice 10.
Both compressed and decoded sizes are at most 16 MiB. Before content-dependent
compression, static base64 data is 12,230,972 bytes plus a small fixed JSON envelope.
Independent filesystem requested/returned read cap is 64 MiB; requested/returned
write cap is 20 MiB. Per-read/write request is at most 64 KiB; read calls at most
32,768, write calls 8,192, explicit open attempts 128, fsync attempts 32.
At most 16 explicit descriptors are allowed; this fixed path layout has at most 9
simultaneous explicit-plus-one-scandir descriptors. Output listing stops beyond five entries.
Stdin is at most 16 KiB and terminal stdout at most 64 KiB.

Two full original passes cost 18,346,444 content bytes plus EOF probes. Whole output
readbacks add at most 16 MiB + 384 KiB; total is below the separate 64 MiB read cap.
Compression/decompression/stdlib imports and transport costs are additional work,
not scientific forward work or free model operations. Counts are logical API bytes,
not a measurement of physical storage traffic or reserved RAM.

All created files receive full write, file fsync, close, directory fsync and complete
readback. Both original directory metadata snapshots and all seven payloads must
match. Reports precede the final directory closes: a late close failure still makes
terminal complete=false and exit 1. Root must require original H exit 0/full dual EOF,
terminal complete=true with no close errors, and independently accept all four output
pins and decoded originals. RESULT.complete alone is insufficient.

## Current target scope

This transport intentionally does not scan target. The previous Cargo log records
artifact filenames under build_run_v2/target; it is not a current filesystem inventory.
A current complete target/cache inventory can be produced by a separate bounded,
read-only warm-admission stage, preserving its own two content passes, alias and
metadata checks and independent byte/time caps. It cannot be silently added to
this seven-file 64 MiB/120-second transport. A directory stat alone is not that proof.

## Approval

Root changes only CONFIG.approved and CONFIG.source_publication, then replaces
request.stdin with the exact approved CONFIG raw bytes. No future success or actual
transport pin is filled here. Root alone publishes normal refs and dispatches H.
