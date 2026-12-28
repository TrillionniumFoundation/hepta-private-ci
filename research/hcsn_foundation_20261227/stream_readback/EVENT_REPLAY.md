# Local event replay

Use a little-endian host with Python 3.11+, NumPy and CPU PyTorch. From the
repository root in a POSIX shell, run

```sh
export PYTHONPATH="$PWD"
python3 -B research/hcsn_foundation_20261227/stream_readback/test_event_replay.py -v
```

The smoke case builds a private 37,212-scalar checkpoint using the existing
compiler. It retains only the manifest in the reader's input directory, sends
ordered NPY v1 frames through a short-read stream, and checks all five possible
cuts of the six-event fixture. The final case loads a fresh copy with the
official CPU consumer and checks an ACT edit and rollback.

## Host contract

Only use a trusted, stable local directory with the exact direct-stem profile.
Obtain the manifest, projected index and concatenated F32 payload SHA-256
digests plus the NPY byte count from an independently retained inventory.
A digest computed from the incoming stream does not establish approval.
The caller owns authorization, time and resource limits, stream shutdown,
request identity and atomic release selection.

Use `frame_inference.consume(stream, directory, pins, inputs)` with a blocking
binary stream implementing readinto and read. Send all NPY headers and payloads
in tensor and chunk order as listed in the manifest, then EOF. Do not include
the manifest itself, packed-file boundaries or other metadata. The flat digest
excludes NPY headers. A frame can span any number of reads. The receiver
allocates a single linear map plus its bias and intermediate arrays. It
performs tentative arithmetic before EOF and returns results only after the
final validation. Discard the entire private workspace on any failure.

The optional mirror path must be absent and private. It incurs disk writes
and a separate full checkpoint verification. For parity tests only, supply
the returned output, that mirror, its pinned manifest digest, the original
4 by 6 by 32 frozen inputs and an absent private patch directory to
`event_replay.replay`. Keep the unmodified model and all patch material
local. `archival_checks` separately accepts a retained numerical archive and
its independently pinned digest.

## Interpretation

The independently expressed NumPy recurrence and the upstream CPU consumer
use the same checkpoint contract and frozen inputs. The per-coordinate test
uses absolute tolerance 0.0002 and relative tolerance 0.00002. The ACT edit
is constrained at two anchors and one target. Untouched coordinates and
rollback use byte identity. The tolerance test does not establish bitwise
identity between different numeric profiles. This experiment does not measure
model utility, distributed availability, authenticated computation or admission.
